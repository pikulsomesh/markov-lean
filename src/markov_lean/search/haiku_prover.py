"""Tactic proposals from Claude Haiku through the Anthropic Messages API, for the research-project search.

One request per expansion returns up to ``n`` distinct next tactics, best first. The API gives no
log-probabilities, so the best-first search scores the i-th tactic (0-based) by its rank:
``log((1 / (i + 1)) / H_n)``, H_n the n-th harmonic number. The area prior mixes into this the same way it
mixes into DeepSeek's log-probabilities.

Spending is metered from the ``usage`` block of every answer at the configured prices, and a request that
would start with the meter at or over ``max_usd`` raises :class:`BudgetExceeded` instead of being sent. The
meter is kept in ``cost.json`` next to the cache, so a resumed run continues the same total.

Answers are cached by (theorem, goal state, proof so far) in ``proposals.jsonl``: the steered and unsteered
searches reach many of the same states, and there they get the same candidates without a second request.
That halves the cost and makes the comparison between the arms paired at the level of proposals.

Only ``httpx`` is used, against ``POST {base_url}/v1/messages``; the key is read from ``ANTHROPIC_API_KEY``
and never written anywhere.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import httpx

from markov_lean.search.prover import Candidate

log = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_BASE_URL = "https://api.anthropic.com"
API_VERSION = "2023-06-01"
# USD per million tokens (configs/judge.yaml, checked 2026-11-25)
PRICES = {"claude-haiku-5-5": {"input": 0.10, "output": 0.50}}

SYSTEM_PROMPT = (
    "You are an expert Lean 4 and Mathlib user helping a proof search. You see a theorem from a research "
    "formalization project, the tactics applied so far, and the current goal state. Propose the next single "
    "tactic, several different ways. Each tactic must run on the current goal state as it stands: one tactic "
    "(it may span lines, e.g. a `have ... := by` block or a `calc`) or a short sequence of tactics that run in "
    "order (one per line at the same indentation). Never use `sorry` or `admit`, not even inside a `have`: to "
    "set a fact aside, write `have h : T` with no proof, which makes `T` the next goal. No comments, no code "
    "fences. Order them from most to least likely to make progress, and make them genuinely different."
)
SCHEMA = {
    "type": "object",
    "properties": {"tactics": {"type": "array", "items": {"type": "string"}}},
    "required": ["tactics"],
    "additionalProperties": False,
}
_FENCE = re.compile(r"^```\w*\n?|\n?```$")


class BudgetExceeded(RuntimeError):
    """The spending cap is reached; no request was sent."""


class HaikuError(RuntimeError):
    """The API refused or failed in a way a retry does not fix."""


def rank_logprobs(n: int) -> list[float]:
    """Log of a 1/rank distribution over ``n`` candidates (best first)."""
    if n <= 0:
        return []
    h = sum(1.0 / (i + 1) for i in range(n))
    return [math.log((1.0 / (i + 1)) / h) for i in range(n)]


def clean_tactic(t: str) -> str:
    t = _FENCE.sub("", str(t).strip()).strip()
    lines = [ln for ln in t.splitlines() if ln.strip() and not ln.strip().startswith("--")]
    if not lines:
        return ""
    # dedent to the first line's indentation
    ind = len(lines[0]) - len(lines[0].lstrip())
    return "\n".join(ln[ind:] if ln[:ind].strip() == "" else ln.lstrip() for ln in lines).rstrip()


def _top_level_semicolon(t: str) -> bool:
    """A ``;`` outside brackets and strings that is not part of ``<;>``."""
    depth, in_str = 0, False
    for i, ch in enumerate(t):
        if in_str:
            in_str = ch != '"' or t[i - 1] == "\\"
            continue
        if ch == '"':
            in_str = True
        elif ch in "([{⟨":
            depth += 1
        elif ch in ")]}⟩":
            depth = max(0, depth - 1)
        elif ch == ";" and depth == 0 and t[i - 1:i] != "<" and t[i + 1:i + 2] != ">":
            return True
    return False


_OPENERS = (":= by", " by", ":=", "=>", " with", " then", " else", " do", " from", ",", "(", "[", "{", "\u2190", "<;>")


def as_one_tactic(t: str) -> str:
    """The REPL runs one tactic per step. A proposal that is a sequence (tactics joined by ``;``, or several
    lines at one indentation) is wrapped as ``(`` + the sequence indented + ``)``, which Lean reads as one
    tactic that runs them in order; anything else is returned unchanged.

    Lines after the first count as the sequence's next tactics when they sit at column 0, or when they are all
    indented by the same amount under a first line that opens no block (it does not end in ``by``, ``:=``,
    ``=>`` and the like), which is how a model often writes ``rw [h]\n  exact foo``. Calc steps (``_``) and
    match alternatives (``|``) stay with the line above."""
    lines = t.split("\n")
    rest = [l for l in lines[1:] if l.strip()]
    top = [l for l in rest if not l[0].isspace()]
    if rest and not top:
        ind = min(len(l) - len(l.lstrip()) for l in rest)
        first = lines[0].rstrip()
        at_ind = [l for l in rest if len(l) - len(l.lstrip()) == ind]
        if (not first.endswith(_OPENERS) and not first.lstrip().startswith(("calc", "conv", "match"))
                and not any(l.lstrip().startswith(("_ ", "|")) for l in at_ind)
                and len(lines[1]) - len(lines[1].lstrip()) == ind):
            lines = [lines[0]] + [l[ind:] if l.strip() else l for l in lines[1:]]
            top = at_ind
    if not top and not _top_level_semicolon(t):
        return t
    return "(\n" + "\n".join("  " + l if l.strip() else l for l in lines) + ")"


def render_user(statement: str, tactics: list[str], state_text: str, n: int, context: str = "") -> str:
    parts = []
    if context.strip():
        parts.append("Context from the file (namespaces, opens, variables):\n" + context.strip())
    parts.append("Theorem:\n" + statement.strip())
    parts.append("Tactics so far:\n" + ("\n".join(tactics) if tactics else "(none)"))
    parts.append("Current goal state:\n" + state_text.strip())
    parts.append(f"Give {n} different candidate next tactics, best first, as JSON {{\"tactics\": [...]}}.")
    return "\n\n".join(parts)


@dataclass
class CostMeter:
    """Running spend in USD, persisted to ``path`` (JSON) after every request."""

    model: str
    max_usd: float
    path: Path | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0   # billed at 1.25x input
    cache_read_tokens: int = 0    # billed at 0.1x input
    requests: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def __post_init__(self) -> None:
        if self.model not in PRICES:
            raise ValueError(f"no price for {self.model}; add it to PRICES")
        if self.path is not None and Path(self.path).exists():
            d = json.loads(Path(self.path).read_text())
            self.input_tokens = int(d.get("input_tokens", 0))
            self.output_tokens = int(d.get("output_tokens", 0))
            self.requests = int(d.get("requests", 0))
            self.cache_write_tokens = int(d.get("cache_write_tokens", 0))
            self.cache_read_tokens = int(d.get("cache_read_tokens", 0))

    @property
    def usd(self) -> float:
        p = PRICES[self.model]
        return (self.input_tokens * p["input"] + self.cache_write_tokens * 1.25 * p["input"]
                + self.cache_read_tokens * 0.1 * p["input"] + self.output_tokens * p["output"]) / 1e6

    def check(self) -> None:
        if self.usd >= self.max_usd:
            raise BudgetExceeded(f"spent ${self.usd:.4f} of the ${self.max_usd:.2f} cap; stopping")

    def add(self, usage: dict) -> None:
        with self._lock:
            self.input_tokens += int(usage.get("input_tokens") or 0)
            self.cache_write_tokens += int(usage.get("cache_creation_input_tokens") or 0)
            self.cache_read_tokens += int(usage.get("cache_read_input_tokens") or 0)
            self.output_tokens += int(usage.get("output_tokens") or 0)
            self.requests += 1
            if self.path is not None:
                Path(self.path).write_text(json.dumps(self.as_dict(), indent=1))

    def as_dict(self) -> dict:
        return {"model": self.model, "requests": self.requests, "input_tokens": self.input_tokens,
                "cache_write_tokens": self.cache_write_tokens, "cache_read_tokens": self.cache_read_tokens,
                "output_tokens": self.output_tokens, "usd": round(self.usd, 6), "max_usd": self.max_usd}


class ProposalCache:
    """``proposals.jsonl``: one line per answered request, keyed by theorem, proof so far and state."""

    def __init__(self, path: str | Path | None) -> None:
        self.path = Path(path) if path else None
        self._d: dict[str, list[str]] = {}
        self._lock = threading.Lock()
        if self.path is not None and self.path.exists():
            for line in self.path.read_text().splitlines():
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue  # a line cut off by a stop
                self._d[r["key"]] = r["tactics"]

    @staticmethod
    def key(statement: str, tactics: list[str], state_text: str, n: int) -> str:
        norm = " ".join(state_text.split())
        raw = json.dumps([statement.strip(), [t.strip() for t in tactics], norm, n], ensure_ascii=False)
        return hashlib.sha256(raw.encode()).hexdigest()[:24]

    def get(self, key: str) -> list[str] | None:
        return self._d.get(key)

    def put(self, key: str, tactics: list[str], extra: dict | None = None) -> None:
        with self._lock:
            self._d[key] = tactics
            if self.path is not None:
                with open(self.path, "a") as f:
                    f.write(json.dumps({"key": key, "tactics": tactics, **(extra or {})}, ensure_ascii=False) + "\n")


class HaikuProposer:
    """``propose(statement, tactics, state_text, ...) -> list[Candidate]`` for :class:`BestFirstSearch`.

    ``context`` (set per theorem by the runner) is a short excerpt of the file's opens and namespaces.
    ``post`` replaces the HTTP call in tests: ``post(body) -> response dict``.
    """

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        n: int = 8,
        max_tokens: int = 1200,
        effort: str = "low",
        max_usd: float = 2.0,
        out_dir: str | Path | None = None,
        base_url: str = DEFAULT_BASE_URL,
        api_key_env: str = "ANTHROPIC_API_KEY",
        timeout: float = 120.0,
        retries: int = 6,
        post: Callable[[dict], dict] | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.model, self.n, self.max_tokens, self.effort = model, n, max_tokens, effort
        out = Path(out_dir) if out_dir else None
        if out is not None:
            out.mkdir(parents=True, exist_ok=True)
        self.meter = CostMeter(model, max_usd, out / "cost.json" if out else None)
        self.cache = ProposalCache(out / "proposals.jsonl" if out else None)
        self.context = ""
        self.retries, self.sleep = retries, sleep
        self.cache_hits = 0
        self._post = post
        self._client: httpx.Client | None = None
        if post is None:
            key = os.environ.get(api_key_env)
            if not key:
                raise HaikuError(f"{api_key_env} is not set; nothing sent")
            self._client = httpx.Client(
                base_url=base_url, timeout=timeout,
                headers={"x-api-key": key, "anthropic-version": API_VERSION, "content-type": "application/json"},
            )

    def close(self) -> None:
        if self._client is not None:
            self._client.close()

    def body(self, statement: str, tactics: list[str], state_text: str, n: int) -> dict:
        return {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": [{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": render_user(statement, tactics, state_text, n, self.context)}],
            "thinking": {"type": "disabled"},
            "output_config": {"effort": self.effort, "format": {"type": "json_schema", "schema": SCHEMA}},
        }

    def _send(self, body: dict) -> dict:
        if self._post is not None:
            return self._post(body)
        assert self._client is not None
        delay = 5.0
        for attempt in range(self.retries + 1):
            try:
                r = self._client.post("/v1/messages", json=body)
            except httpx.HTTPError as e:
                if attempt == self.retries:
                    raise HaikuError(f"request failed: {e}") from e
                self.sleep(delay)
                delay = min(delay * 2, 120)
                continue
            if r.status_code == 200:
                return r.json()
            if r.status_code in (408, 409, 429, 500, 502, 503, 504, 529) and attempt < self.retries:
                wait = float(r.headers.get("retry-after") or delay)
                log.warning("API %s; retrying in %.0fs", r.status_code, wait)
                self.sleep(wait)
                delay = min(delay * 2, 120)
                continue
            raise HaikuError(f"API {r.status_code}: {r.text[:500]}")
        raise HaikuError("out of retries")

    def propose(self, statement: str, tactics: list[str], state_text: str, informal_prefix: str = "",
                header: str | None = None, n: int | None = None) -> list[Candidate]:
        n = int(n or self.n)
        key = ProposalCache.key(statement, tactics, state_text, n)
        got = self.cache.get(key)
        if got is None:
            self.meter.check()
            resp = self._send(self.body(statement, tactics, state_text, n))
            self.meter.add(resp.get("usage") or {})
            got = parse_tactics(resp, n)
            self.cache.put(key, got, {"usage": resp.get("usage") or {}})
        else:
            self.cache_hits += 1
        lps = rank_logprobs(len(got))
        return [Candidate(tactic=t, logprob=lp, n_tokens=max(1, len(t) // 3), raw=[t]) for t, lp in zip(got, lps)]


def parse_tactics(resp: dict, n: int) -> list[str]:
    """The distinct, cleaned tactics of an answer, best first, at most ``n``."""
    text = "".join(b.get("text", "") for b in resp.get("content") or [] if b.get("type") == "text")
    if resp.get("stop_reason") == "refusal" or not text.strip():
        return []
    try:
        data: Any = json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        try:
            data = json.loads(m.group(0)) if m else {}
        except json.JSONDecodeError:
            data = {}
    raw = data.get("tactics", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    out: list[str] = []
    for t in raw:
        c = as_one_tactic(clean_tactic(t)) if isinstance(t, str) else ""
        if c and c not in out:
            out.append(c)
        if len(out) >= n:
            break
    return out
