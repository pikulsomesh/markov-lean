"""MSC judges served by NVIDIA's hosted API (build.nvidia.com), or any OpenAI-compatible endpoint.

The local Ollama judge (``markov_lean.ollama_judge``) labels about one proof every 20 to 40 seconds
on the Mac Mini, one at a time, so every pilot proof takes days. NVIDIA's API catalog serves much
larger open models for free under its trial terms (prototyping and research), behind a rate limit of
roughly 40 requests a minute per key. Requests can run in parallel up to that limit, so a batch can
finish in hours, with models far larger than 16 GB can hold.

This module reuses the Ollama judge's request, prompt versions, JSON repair, stratified sample,
resumable progress log and export unchanged. Only the transport differs:

* ``NimClient`` speaks ``POST {base_url}/chat/completions`` (OpenAI format) and answers in the
  shape ``ollama_judge.label_proof`` expects, so the labelling logic is the same code path.
* ``RateLimiter`` spaces requests to ``--rpm`` across all workers, backs off on HTTP 429 and
  creeps back up after a run of successes.
* ``run_label`` labels proofs with ``--workers`` threads and writes the same files as the
  Ollama judge (``labels.parquet``, ``progress.jsonl``, ``summary.json``, ...) plus ``nim_stats.json``.
* ``bench`` labels the same small sample with several models and writes a table of speed,
  rate-limit hits, success rate and agreement with reference labels, to decide which model to pin.

Labels are written as judge ``nim/<model>`` (``nim/<model>@v2`` for prompt v2), so a model served
here never looks like the same model served by Ollama. Pin **one** model per label set: routing
proofs to whichever model is free would mix judges inside one set. Other models belong in their
own folders, as further judges for ``markov-lean judge-agreement``.

The key is read from ``NVIDIA_API_KEY`` (``--api-key-env`` names another variable). It is never
written to any output file. Under NVIDIA's trial terms prompts and outputs may be used to improve
NVIDIA's products: send only public data (Mathlib, the benchmarks), and do not use extra accounts
or keys to get around the rate limit.

Commands (``markov-lean nim-judge <command>`` or ``python -m markov_lean.nim_judge <command>``):

    models  list the model ids the endpoint serves (``--grep`` filters)
    check   is the key accepted, is the model served, and how long does one proof take
    label   label a stratified sample (``--sample-steps``) or every proof (``--all``); resumable
    estimate  requests and minutes of that sample (no key, no network); status  how much is answered
    bench   label the same small sample with several models and compare them
    export  rewrite labels.parquet and the summaries from the progress log (no API calls)
    pace    where the time goes in label folders: seconds per proof, attempts, why attempts failed (no network)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from markov_lean import judge as J
from markov_lean import ollama_judge as oj
from markov_lean import prompts as P

DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
# No default model: the free catalog changes (Qwen models left it in late 2026). Pick an id from
# `markov-lean nim-judge models` and pass it with --model.
DEFAULT_MIN_TOKENS = 2048   # answer budget floor; the 7B-tuned budget (~176 tokens a step) cut hosted answers short
DEFAULT_ENV_KEY = "NVIDIA_API_KEY"
JUDGE_PREFIX = "nim/"
DEFAULT_RPM = 35.0          # a little under the ~40 requests/minute free-tier limit
DEFAULT_WORKERS = 8
DEFAULT_NUM_CTX = 131072    # only used to refuse prompts that cannot fit; hosted models take 128K or more
STATS = "nim_stats.json"
STRUCTURED_MODES = ("json_schema", "json_object", "none")

NimError = oj.OllamaError          # a request that will not succeed by retrying (bad key, unknown model)
RetryableError = oj.RetryableError  # server errors and exhausted rate-limit retries


def judge_name(model: str, prompt: str = P.DEFAULT_VERSION) -> str:
    return oj.judge_name(model, prompt, JUDGE_PREFIX)


def slug(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model).strip("_")


# --------------------------------------------------------------------------- rate limiter


class RateLimiter:
    """Spaces requests evenly at ``rpm`` per minute across threads.

    On HTTP 429 the rate drops by ``backoff`` (not below ``min_rpm``) and nobody sends until the
    server's ``Retry-After`` (or a short pause) has passed. After ``recover_after`` successes in a
    row the rate rises by one request a minute, up to the starting rate."""

    def __init__(self, rpm: float = DEFAULT_RPM, min_rpm: float = 5.0, backoff: float = 0.8,
                 recover_after: int = 20, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        if rpm <= 0:
            raise ValueError("rpm must be positive")
        self.max_rpm = float(rpm)
        self.rpm = float(rpm)
        self.min_rpm = min(float(min_rpm), self.max_rpm)
        self.backoff = backoff
        self.recover_after = recover_after
        self.clock = clock
        self.sleep = sleep
        self._lock = threading.Lock()
        self._next_at = 0.0
        self._paused_until = 0.0
        self._streak = 0
        self.throttled = 0

    def acquire(self) -> float:
        """Block until this caller may send; returns the seconds waited."""
        with self._lock:
            now = self.clock()
            t = max(now, self._next_at, self._paused_until)
            self._next_at = t + 60.0 / self.rpm
        waited = t - now
        if waited > 0:
            self.sleep(waited)
        return max(0.0, waited)

    def on_429(self, retry_after: float | None = None) -> float:
        """Slow down after a rate-limit answer; returns the pause before the next request."""
        with self._lock:
            self.throttled += 1
            self._streak = 0
            self.rpm = max(self.min_rpm, self.rpm * self.backoff)
            pause = retry_after if retry_after and retry_after > 0 else 4 * 60.0 / self.rpm
            self._paused_until = max(self._paused_until, self.clock() + min(pause, 120.0))
            return pause

    def on_ok(self) -> None:
        with self._lock:
            self._streak += 1
            if self._streak >= self.recover_after and self.rpm < self.max_rpm:
                self.rpm = min(self.max_rpm, self.rpm + 1.0)
                self._streak = 0


# --------------------------------------------------------------------------- HTTP client


_THINK = re.compile(r"<think>.*?</think>", flags=re.S)


def _retry_after(headers) -> float | None:
    try:
        v = headers.get("Retry-After") if headers is not None else None
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


@dataclass
class NimClient:
    """A minimal OpenAI-compatible chat client that answers in the shape of Ollama's ``/api/chat``.

    ``structured`` picks how the JSON schema is passed: ``json_schema`` (constrained decoding where
    the endpoint supports it), ``json_object`` (JSON mode), ``none`` (prompt only, then the JSON
    repair), or ``auto``: start at ``json_schema`` and step down for the rest of the run when the
    endpoint rejects a request with HTTP 400 or 422. The prompt itself never changes."""

    base_url: str = DEFAULT_BASE_URL
    api_key: str | None = None
    timeout: float = 300.0
    limiter: RateLimiter | None = None
    structured: str = "auto"
    max_429_retries: int = 6
    thinking: bool = False  # False asks reasoning models to skip their thinking (enable_thinking=false)
    host: str = field(init=False)  # what ollama_judge prints as the server

    def __post_init__(self):
        if self.structured not in ("auto", *STRUCTURED_MODES):
            raise ValueError(f"unknown structured mode {self.structured!r}")
        self.host = self.base_url.rstrip("/")
        self._mode = "json_schema" if self.structured == "auto" else self.structured
        self._no_think = not self.thinking  # dropped for the rest of the run if the endpoint refuses it
        self._lock = threading.Lock()
        self.requests = 0
        self.http_429 = 0
        self.server_errors = 0

    @property
    def mode(self) -> str:
        return self._mode

    # -- transport (tests replace ``_send``)

    def _send(self, method: str, path: str, body: dict | None) -> tuple[int, dict, object]:
        data = None if body is None else json.dumps(body).encode()
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(self.host + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                text = r.read().decode() or "{}"
                return r.status, json.loads(text), r.headers
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:500]
            try:
                payload = json.loads(detail)
            except json.JSONDecodeError:
                payload = {"error": detail}
            return e.code, payload, e.headers
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise RetryableError(f"cannot reach {self.host} ({e})") from e
        except json.JSONDecodeError as e:
            raise RetryableError(f"non-JSON reply from {path}") from e

    def _call(self, method: str, path: str, body: dict | None = None) -> dict:
        """One request with the rate limiter and the 429 loop; other errors are raised."""
        for _ in range(self.max_429_retries + 1):
            if self.limiter is not None:
                self.limiter.acquire()
            with self._lock:
                self.requests += 1
            status, payload, headers = self._send(method, path, body)
            if status == 429:
                with self._lock:
                    self.http_429 += 1
                if self.limiter is not None:
                    self.limiter.on_429(_retry_after(headers))
                else:
                    time.sleep(_retry_after(headers) or 5.0)
                continue
            if status >= 500:
                with self._lock:
                    self.server_errors += 1
                raise RetryableError(f"HTTP {status} from {path}: {str(payload)[:300]}")
            if status == 404 and path == "/chat/completions":
                raise NimError(f"HTTP 404: {(body or {}).get('model')} is listed but not served for chat "
                               f"on this endpoint ({str(payload)[:200]})", status)
            if status >= 400:
                raise NimError(f"HTTP {status} from {path}: {str(payload)[:300]}", status)
            if self.limiter is not None:
                self.limiter.on_ok()
            return payload
        raise RetryableError(f"rate limited {self.max_429_retries + 1} times in a row on {path}")

    # -- what ollama_judge.label_proof / run_label call

    def version(self) -> str:
        return "openai-compatible"

    def models(self) -> list[str]:
        data = self._call("GET", "/models").get("data", [])
        return sorted(str(m.get("id")) for m in data if m.get("id"))

    def request_body(self, body: dict, mode: str | None = None) -> dict:
        """Translate an Ollama ``/api/chat`` body (``ollama_judge.chat_body``) to OpenAI format."""
        mode = mode or self._mode
        opt = body.get("options") or {}
        req = {"model": body["model"], "messages": body["messages"], "stream": False,
               "temperature": opt.get("temperature", 0.0), "max_tokens": int(opt.get("num_predict", 1024))}
        if "seed" in opt:
            req["seed"] = int(opt["seed"])
        fmt = body.get("format")
        if mode == "json_schema" and isinstance(fmt, dict):
            req["response_format"] = {"type": "json_schema",
                                      "json_schema": {"name": "msc_labels", "schema": fmt}}
        elif mode in ("json_schema", "json_object") and fmt:
            req["response_format"] = {"type": "json_object"}
        if self._no_think:
            # vLLM/NIM chat-template switch that reasoning models (Nemotron, GLM, Qwen3...) read; the
            # prompt itself is unchanged, so the judge is still the same prompt and model
            req["chat_template_kwargs"] = {"enable_thinking": False}
        return req

    def chat(self, body: dict) -> dict:
        while True:
            mode = self._mode
            try:
                data = self._call("POST", "/chat/completions", self.request_body(body, mode))
                break
            except NimError as e:
                code = e.args[1] if len(e.args) > 1 else None
                said = str(e.args[0]).lower()
                if code in (400, 422) and self._no_think and (
                        "chat_template" in said or "thinking" in said
                        or not (self.structured == "auto" and mode != "none")):
                    with self._lock:  # the endpoint will not take the switch: run without it
                        self._no_think = False
                    continue
                if self.structured == "auto" and code in (400, 422) and mode != "none":
                    with self._lock:  # step down once for every worker, then retry this proof
                        if self._mode == mode:
                            self._mode = STRUCTURED_MODES[STRUCTURED_MODES.index(mode) + 1]
                    continue
                raise
        return self.to_ollama(data)

    @staticmethod
    def to_ollama(data: dict) -> dict:
        choices = data.get("choices") or [{}]
        choice = choices[0] or {}
        msg = choice.get("message") or {}
        content = msg.get("content") or ""
        content = _THINK.sub("", content).strip()
        if not content and msg.get("reasoning_content"):  # some reasoning models answer only there
            content = str(msg["reasoning_content"])
        usage = data.get("usage") or {}
        return {"message": {"role": "assistant", "content": content},
                "prompt_eval_count": int(usage.get("prompt_tokens") or 0),
                "eval_count": int(usage.get("completion_tokens") or 0),
                "done_reason": "length" if choice.get("finish_reason") == "length" else "stop"}


def make_client(base_url: str = DEFAULT_BASE_URL, env_key: str = DEFAULT_ENV_KEY, rpm: float = DEFAULT_RPM,
                timeout: float = 300.0, structured: str = "auto", require_key: bool = True,
                thinking: bool = False) -> NimClient:
    key = os.environ.get(env_key)
    if require_key and not key:
        raise NimError(f"set {env_key} to your build.nvidia.com API key (export {env_key}=nvapi-...)")
    return NimClient(base_url, key, timeout, RateLimiter(rpm), structured, thinking=thinking)


def settings_for(model: str, prompt: str = P.DEFAULT_VERSION, num_ctx: int = DEFAULT_NUM_CTX,
                 retries: int = 3, seed: int = 0, min_tokens: int = DEFAULT_MIN_TOKENS) -> oj.LocalSettings:
    return oj.LocalSettings(model=model, num_ctx=num_ctx, prompt=prompt, retries=retries, seed=seed,
                            judge_prefix=JUDGE_PREFIX, min_predict=min_tokens)


# --------------------------------------------------------------------------- one proof, safely


def label_one(client: NimClient, proof: J.Proof, s: oj.LocalSettings,
              sleep: Callable[[float], None] = time.sleep) -> oj.ProofResult:
    """``ollama_judge.label_proof``, but a request the endpoint refuses (HTTP 4xx other than 429)
    ends this proof with issue ``bad_request`` instead of stopping the whole batch."""
    t0 = time.monotonic()
    try:
        return oj.label_proof(client, proof, s, sleep=sleep)
    except RetryableError:
        raise
    except NimError as e:
        issue = {"proof_id": proof.proof_id, "judge": judge_name(s.model, s.prompt),
                 "issue": "bad_request", "detail": str(e.args[0])[:300]}
        return oj.ProofResult(proof.proof_id, [], issue, 1, time.monotonic() - t0)


# --------------------------------------------------------------------------- the run


def require_served(client: NimClient, model: str) -> None:
    """Raise ``NimError`` when the endpoint lists models and ``model`` is not one of them."""
    available = client.models()
    if available and model not in available:
        near = [m for m in available if model.split("/")[-1].split("-")[0] in m][:8]
        raise NimError(f"{model!r} is not served at {client.host}"
                       + (f"; similar: {', '.join(near)}" if near else "; run `markov-lean nim-judge models`"))


def run_label(steps: pd.DataFrame, out: str | Path, settings: oj.LocalSettings, *, client: NimClient,
              cfg: J.JudgeConfig, labels: pd.DataFrame | None = None, stratify_by: str = "auto",
              n_steps: int | None = 500, fresh: bool = False, retry_failed: bool = False,
              limit_proofs: int | None = None, workers: int = DEFAULT_WORKERS, check_model: bool = True,
              max_consecutive_failures: int = 10, echo: Callable[[str], None] = print,
              sleep: Callable[[float], None] = time.sleep, progress_every: int = 10) -> dict:
    """Label a stratified sample (or everything with ``n_steps=None``) with ``workers`` threads.
    Same sample, same files and same resume rules as ``ollama_judge.run_label``."""
    settings.judge_prefix = JUDGE_PREFIX
    paths = oj.RunPaths(out)
    paths.out.mkdir(parents=True, exist_ok=True)
    if fresh:
        for p in (paths.progress, paths.sample, paths.out / STATS):
            p.unlink(missing_ok=True)
    if check_model:
        require_served(client, settings.model)

    steps = steps.assign(proof_id=steps["proof_id"].astype(str))
    by_id = {p.proof_id: p for p in J.proofs_from_steps(steps, cfg.max_steps_per_proof, cfg.max_state_chars)}
    ids = [p.proof_id for p in oj.plan_sample(steps, cfg, labels, stratify_by, n_steps, settings.seed)]
    if paths.sample.exists():
        old = json.loads(paths.sample.read_text())
        if old.get("model") != settings.model:
            raise NimError(f"{paths.out} holds labels from {old.get('model')}; use another --out or --fresh")
        old_prompt = (old.get("settings") or {}).get("prompt", P.DEFAULT_VERSION)
        if old_prompt != settings.prompt:
            raise NimError(f"{paths.out} holds labels made with prompt {old_prompt}, not {settings.prompt}; "
                           "use another --out or --fresh")
    paths.sample.write_text(json.dumps({
        "model": settings.model, "n_steps": n_steps, "stratify_by": stratify_by, "seed": settings.seed,
        "proof_ids": ids, "endpoint": client.host, "settings": dict(vars(settings))}))

    done = oj.read_progress(paths.progress)
    skip = {p for p, rec in done.items()
            if rec["status"] not in oj.RETRY_ON_RESUME and (rec["status"] == "ok" or not retry_failed)}
    todo = [i for i in ids if i not in skip]
    if limit_proofs is not None:
        todo = todo[:limit_proofs]
    name = judge_name(settings.model, settings.prompt)
    rpm = client.limiter.max_rpm if client.limiter else float("nan")
    echo(f"{name} at {client.host}: {len(ids)} proofs in the sample, {sum(i in skip for i in ids)} already "
         f"done, {len(todo)} to label now ({sum(len(by_id[i].steps) for i in todo)} steps); "
         f"{workers} workers, {rpm:g} requests/min.")

    if len(todo) <= 100:  # small runs: one line per proof, so a slow model is visible at once
        progress_every = 1
    t_start = time.monotonic()
    finished = 0
    consecutive = 0
    stopped = None
    queue = iter(todo)
    running: dict[Future, str] = {}
    pool = ThreadPoolExecutor(max_workers=max(1, workers))
    try:
        with open(paths.progress, "a") as log:
            def top_up():
                while len(running) < max(1, workers) * 2 and stopped is None:
                    pid = next(queue, None)
                    if pid is None:
                        return
                    running[pool.submit(label_one, client, by_id[pid], settings, sleep)] = pid

            top_up()
            while running:
                fin, _ = wait(list(running), return_when=FIRST_COMPLETED)
                for fut in fin:
                    pid = running.pop(fut)
                    try:
                        res = fut.result()
                    except RetryableError as e:  # 429s or connection errors outlasted the retries
                        res = oj.ProofResult(pid, [], {"proof_id": pid, "judge": name, "issue": "server_error",
                                                       "detail": str(e)[:300]}, 0, 0.0)
                    log.write(json.dumps(res.to_json()) + "\n")
                    log.flush()
                    finished += 1
                    consecutive = consecutive + 1 if res.status == "server_error" else 0
                    if consecutive >= max_consecutive_failures and stopped is None:
                        stopped = f"{consecutive} proofs in a row failed on the server side (last: " \
                                  f"{(res.issue or {}).get('detail', '')[:120]}). Stopping; re-run to resume."
                        echo(stopped)
                    if progress_every == 1:
                        why = ", ".join(sorted({a["issue"] for a in res.attempt_issues if a.get("issue")}))
                        echo(f"  {pid}: {res.status}, {res.attempts} attempt(s), {res.seconds:.0f} s"
                             + (f" (rejected: {why})" if why else ""))
                    if finished % max(progress_every, 10) == 0 or finished == len(todo):
                        el = time.monotonic() - t_start
                        per_min = finished / el * 60 if el > 0 else float("nan")
                        left = (len(todo) - finished) / per_min if per_min > 0 else float("nan")
                        echo(f"[{finished}/{len(todo)}] {per_min:.1f} proofs/min, about {left:.0f} min left; "
                             f"429s so far {client.http_429}, rate now {client.limiter.rpm if client.limiter else rpm:.0f}/min "
                             f"(last: {res.status})")
                top_up()
    except KeyboardInterrupt:  # pragma: no cover - manual stop
        stopped = "Stopped by hand. Re-run the same command to resume."
        echo(stopped)
        for fut in running:
            fut.cancel()
    finally:
        pool.shutdown(wait=stopped is None, cancel_futures=stopped is not None)

    elapsed = time.monotonic() - t_start
    stats = {"judge": name, "endpoint": client.host, "workers": workers,
             "proofs_this_session": finished, "seconds_this_session": round(elapsed, 1),
             "proofs_per_minute": round(finished / elapsed * 60, 2) if elapsed > 0 and finished else None,
             "requests": client.requests, "http_429": client.http_429, "server_errors": client.server_errors,
             "structured_mode": client.mode,
             "thinking_switch_sent": getattr(client, "_no_think", None),
             "rpm_start": client.limiter.max_rpm if client.limiter else None,
             "rpm_end": round(client.limiter.rpm, 1) if client.limiter else None,
             "stopped": stopped}
    (paths.out / STATS).write_text(json.dumps(stats, indent=1))
    summary = oj.export(paths.out, settings.model, echo)
    return {**summary, "nim": stats}


# --------------------------------------------------------------------------- estimate and status (no key, no network)

FREE_TIER_RPM = 40.0


def estimate(steps: pd.DataFrame, cfg: J.JudgeConfig, *, labels: pd.DataFrame | None = None,
             stratify_by: str = "auto", n_steps: int | None = 500, seed: int = 0, rpm: float = DEFAULT_RPM,
             retries: int = 3) -> dict:
    """The sample ``label`` would draw (same `ollama_judge.plan_sample`, same seed): one request per proof,
    shown steps, and minutes at ``rpm`` and at the free tier's 40/min. Makes no request; cost $0."""
    ids = oj.plan_sample(steps, cfg, labels, stratify_by, n_steps, seed)
    n = len(ids)
    shown = [len(p.steps) for p in ids]
    by: dict[str, list[int]] = {}
    src = steps.assign(proof_id=steps["proof_id"].astype(str)).groupby("proof_id")["source"].first() \
        if "source" in steps.columns else None
    for p in ids:
        by.setdefault(str(src.get(p.proof_id, "unknown")) if src is not None else "all", []).append(len(p.steps))
    return {"proofs": n, "requests": n, "requests_worst_case": n * (retries + 1),
            "shown_steps": int(sum(shown)), "proofs_4plus_steps": int(sum(k >= 4 for k in shown)),
            "by_source": {k: {"proofs": len(v), "shown_steps": int(sum(v))} for k, v in sorted(by.items())},
            "rpm": rpm, "minutes_at_rpm": round(n / rpm, 1) if rpm > 0 else None,
            "minutes_at_40": round(n / FREE_TIER_RPM, 1), "cost_usd": 0.0}


def estimate_text(e: dict, label: str = "") -> str:
    src = ", ".join(f"{k} {v['proofs']:,} proofs / {v['shown_steps']:,} steps" for k, v in e["by_source"].items())
    return (f"{label}{e['requests']:,} requests (one per proof; up to {e['requests_worst_case']:,} with every "
            f"retry), {e['shown_steps']:,} shown steps, {e['proofs_4plus_steps']:,} proofs with 4+ steps; "
            f"about {e['minutes_at_rpm']:.0f} min at {e['rpm']:g}/min, {e['minutes_at_40']:.0f} min at 40/min; "
            f"cost $0. By source: {src}.")


def status(out: str | Path) -> tuple[str, bool]:
    """One line on a label folder (``sample.json``, ``progress.jsonl``) and whether every proof in the sample
    has a final answer (``server_error`` is not final: a rerun retries it)."""
    paths = oj.RunPaths(out)
    if not paths.sample.exists():
        return f"{out}: no sample yet", False
    ids = [str(i) for i in json.loads(paths.sample.read_text()).get("proof_ids", [])]
    done = oj.read_progress(paths.progress)
    final = [i for i in ids if i in done and done[i]["status"] not in oj.RETRY_ON_RESUME]
    ok = sum(1 for i in final if done[i]["status"] == "ok")
    return f"{out}: {len(final)}/{len(ids)} proofs answered ({ok} ok)", len(final) == len(ids)


def pace(out: str | Path) -> dict:
    """Where the time goes in a label folder, from ``progress.jsonl`` (no network): proofs by status, seconds
    per answered proof (median, p90), attempts, output tokens, and why rejected attempts were rejected
    (a timeout or connection error, an HTTP 5xx, a cut-off answer, bad JSON)."""
    recs = list(oj.read_progress(oj.RunPaths(out).progress).values())
    by_status: dict[str, int] = {}
    kinds: dict[str, int] = {}
    for r in recs:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
        tried = list(r.get("attempt_issues") or [])
        if r["status"] == "server_error" and r.get("issue"):
            tried.append(r["issue"])
        for a in tried:
            d = str(a.get("detail", "")).lower()
            k = a.get("issue") or "?"
            if k == "server_error":
                k = ("timeout" if "timed out" in d or "timeout" in d else
                     "http_5xx" if "http 5" in d else "connection" if "cannot reach" in d else "server_error")
            kinds[k] = kinds.get(k, 0) + 1
    ok = [r for r in recs if r["status"] == "ok"]
    sec = np.array([float(r.get("seconds") or 0) for r in ok]) if ok else np.array([])
    att = np.array([float(r.get("attempts") or 0) for r in recs]) if recs else np.array([])
    tok = np.array([float(r.get("output_tokens") or 0) for r in ok]) if ok else np.array([])
    q = lambda a, x: float(np.quantile(a, x)) if len(a) else float("nan")  # noqa: E731
    return {"out": str(out), "proofs": len(recs), "by_status": by_status, "attempt_issues": kinds,
            "seconds_median": q(sec, .5), "seconds_p90": q(sec, .9), "attempts_mean": float(att.mean()) if len(att) else float("nan"),
            "output_tokens_median": q(tok, .5)}


def pace_text(p: dict, workers: int = DEFAULT_WORKERS) -> str:
    per_min = workers * 60 / p["seconds_median"] if p["seconds_median"] > 0 else float("nan")
    iss = ", ".join(f"{k} {v}" for k, v in sorted(p["attempt_issues"].items(), key=lambda kv: -kv[1])) or "none"
    st = ", ".join(f"{k} {v}" for k, v in sorted(p["by_status"].items(), key=lambda kv: -kv[1]))
    return (f"{p['out']}: {p['proofs']} proofs ({st}); answered proofs take {p['seconds_median']:.0f} s median, "
            f"{p['seconds_p90']:.0f} s p90, {p['attempts_mean']:.1f} attempts, {p['output_tokens_median']:.0f} "
            f"output tokens; about {per_min:.1f} proofs/min at {workers} workers if latency is the limit; "
            f"rejected attempts: {iss}")


# --------------------------------------------------------------------------- benchmark


def _agreement_rows(ours: pd.DataFrame, reference: pd.DataFrame | None, name: str) -> dict:
    """Step and proof kappa of ``name`` against each judge in ``reference`` (consensus included)."""
    out: dict = {}
    if reference is None or reference.empty or ours.empty:
        return out
    both = pd.concat([ours, reference.astype({"proof_id": str})], ignore_index=True)
    for other in sorted(set(reference["judge"].astype(str))):
        if other == name:
            continue
        a = J.agreement(both, name, other)
        out[other] = {lvl: {"n": a[lvl]["n"], "agreement": a[lvl]["agreement"], "kappa": a[lvl]["kappa"]}
                      for lvl in ("step", "proof")}
    return out


def bench(steps: pd.DataFrame, out: str | Path, models: list[str], *, cfg: J.JudgeConfig,
          client_factory: Callable[[], NimClient], labels: pd.DataFrame | None = None,
          reference: pd.DataFrame | None = None, baseline_seconds: float | None = None,
          n_steps: int | None = 300, limit_proofs: int | None = 40, prompt: str = P.DEFAULT_VERSION,
          workers: int = DEFAULT_WORKERS, seed: int = 0, min_tokens: int = DEFAULT_MIN_TOKENS,
          stratify_by: str = "auto", echo: Callable[[str], None] = print,
          sleep: Callable[[float], None] = time.sleep) -> dict:
    """Label the same sample with each model, one model after another, and compare them.

    Each model gets its own client (so its 429 count and rate are its own) and its own folder under
    ``out``, which is an ordinary resumable label folder: a model that wins can carry on from there.
    ``baseline_seconds`` is the local judge's mean seconds per proof (its summary.json), for the
    speed-up column; ``reference`` holds labels to compare against (the API judges' or Ollama's)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for model in models:
        client = client_factory()
        s = settings_for(model, prompt, seed=seed, min_tokens=min_tokens)
        folder = out / slug(model)
        try:
            res = run_label(steps, folder, s, client=client, cfg=cfg, labels=labels, stratify_by=stratify_by,
                            n_steps=n_steps,
                            limit_proofs=limit_proofs, workers=workers, echo=echo, sleep=sleep)
        except NimError as e:
            echo(f"{model}: {e.args[0]}")
            rows.append({"model": model, "error": str(e.args[0])[:300]})
            continue
        ours = J._read_table(str(folder / "labels.parquet"))
        nim = res["nim"]
        counts = res.get("status_counts") or {}
        n_done = max(1, res.get("proofs_done") or 0)
        ppm = nim.get("proofs_per_minute")
        recs = list(oj.read_progress(folder / oj.PROGRESS).values())
        tries = [r.get("attempts") for r in recs if r.get("attempts")]
        rows.append({
            "model": model, "judge": res["judge"], "proofs": res.get("proofs_done"),
            "ok_share": round(counts.get("ok", 0) / n_done, 3),
            "proofs_per_minute": ppm,
            "mean_seconds_per_proof": res.get("mean_seconds_per_proof"),
            "mean_attempts": round(sum(tries) / len(tries), 2) if tries else None,
            "speedup_vs_local": round(baseline_seconds / (60.0 / ppm), 1) if baseline_seconds and ppm else None,
            "http_429": nim["http_429"], "requests": nim["requests"], "rpm_end": nim["rpm_end"],
            "structured_mode": nim["structured_mode"], "status_counts": counts,
            "agreement": _agreement_rows(ours, reference, res["judge"]),
        })
    report = {"models": rows, "n_steps": n_steps, "limit_proofs": limit_proofs, "prompt": prompt,
              "workers": workers, "baseline_seconds_per_proof": baseline_seconds}
    (out / "bench.json").write_text(json.dumps(report, indent=1))
    (out / "bench.md").write_text(bench_markdown(report))
    echo(bench_markdown(report))
    return report


def _fmt(x, d=2) -> str:
    if x is None or (isinstance(x, float) and x != x):
        return "–"
    return f"{x:.{d}f}" if isinstance(x, float) else str(x)


def bench_markdown(report: dict) -> str:
    lines = ["# NIM judge benchmark", "",
             f"Same sample for every model (about {report.get('n_steps')} steps, at most "
             f"{report.get('limit_proofs')} proofs), prompt {report.get('prompt')}, {report.get('workers')} workers.",
             ""]
    if report.get("baseline_seconds_per_proof"):
        lines += [f"Local baseline: {report['baseline_seconds_per_proof']} s per proof, one at a time.", ""]
    lines += ["| model | proofs | ok | proofs/min | s/proof (latency) | attempts/proof | × local | 429s / requests "
              "| schema mode |",
              "|---|---|---|---|---|---|---|---|---|"]
    for r in report["models"]:
        if "error" in r:
            lines.append(f"| `{r['model']}` | failed: {r['error'][:80]} | | | | | | | |")
            continue
        lines.append(f"| `{r['model']}` | {r['proofs']} | {_fmt(r['ok_share'])} | {_fmt(r['proofs_per_minute'], 1)} "
                     f"| {_fmt(r['mean_seconds_per_proof'], 1)} | {_fmt(r.get('mean_attempts'))} "
                     f"| {_fmt(r['speedup_vs_local'], 1)} "
                     f"| {r['http_429']} / {r['requests']} | {r['structured_mode']} |")
    refs = sorted({o for r in report["models"] for o in (r.get("agreement") or {})})
    if refs:
        lines += ["", "Agreement with reference judges (Cohen's kappa, steps / proofs; n steps in brackets):", "",
                  "| model | " + " | ".join(f"`{o}`" for o in refs) + " |",
                  "|---|" + "---|" * len(refs)]
        for r in report["models"]:
            if "error" in r:
                continue
            cells = []
            for o in refs:
                a = (r.get("agreement") or {}).get(o)
                cells.append("–" if not a else f"{_fmt(a['step']['kappa'])} / {_fmt(a['proof']['kappa'])} "
                                               f"({a['step']['n']})")
            lines.append(f"| `{r['model']}` | " + " | ".join(cells) + " |")
    lines += ["", "Pick one model for the label set. Keep the others' folders as further judges for "
              "`markov-lean judge-agreement`; do not merge their labels into one judge.", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- check


def check(client: NimClient, settings: oj.LocalSettings, steps: pd.DataFrame | None, cfg: J.JudgeConfig,
          echo: Callable[[str], None] = print) -> int:
    try:
        available = client.models()
    except (NimError, RetryableError) as e:
        echo(f"Cannot list models at {client.host}: {e.args[0]}. Is the key right?")
        return 1
    if available and settings.model not in available:
        echo(f"{settings.model} is not served at {client.host}. Run `markov-lean nim-judge models`.")
        return 1
    echo(f"{client.host} serves {len(available)} models, including {settings.model}.")
    if steps is None:
        return 0
    steps = steps.assign(proof_id=steps["proof_id"].astype(str))
    proofs = J.proofs_from_steps(steps, cfg.max_steps_per_proof, cfg.max_state_chars)
    if not proofs:
        return 0
    proofs.sort(key=lambda p: abs(len(p.steps) - 15))
    res = label_one(client, proofs[0], settings)
    echo(f"Test proof {res.proof_id}: {res.status}, {len(res.rows)} labels, {res.seconds:.1f} s "
         f"({res.prompt_tokens} prompt + {res.output_tokens} output tokens, schema mode {client.mode}).")
    return 0 if res.status in ("ok", "partial") else 1


# --------------------------------------------------------------------------- command line


def _baseline_seconds(path: str | None) -> float | None:
    if not path:
        return None
    p = Path(path)
    p = p / "summary.json" if p.is_dir() else p
    try:
        return json.loads(p.read_text()).get("mean_seconds_per_proof")
    except (OSError, json.JSONDecodeError):
        return None


def main(argv: list[str] | None = None, client_factory: Callable[[], NimClient] | None = None,
         sleep: Callable[[float], None] = time.sleep, echo: Callable[[str], None] = print) -> int:
    ap = argparse.ArgumentParser(prog="markov-lean nim-judge",
                                 description="MSC judges on NVIDIA's hosted API (or any OpenAI-compatible endpoint).")
    ap.add_argument("--config", default=str(J.DEFAULT_CONFIG), help="judge config (prompt limits)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def conn(p: argparse.ArgumentParser) -> None:
        p.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"OpenAI-compatible API (default {DEFAULT_BASE_URL})")
        p.add_argument("--api-key-env", default=DEFAULT_ENV_KEY, help=f"variable holding the key (default {DEFAULT_ENV_KEY})")
        p.add_argument("--rpm", type=float, default=DEFAULT_RPM, help=f"requests per minute (default {DEFAULT_RPM:g})")
        p.add_argument("--timeout", type=float, default=300.0, help="seconds to wait for one answer")
        p.add_argument("--structured", choices=["auto", *STRUCTURED_MODES], default="auto",
                       help="how the JSON schema is passed (auto steps down when the endpoint refuses)")
        p.add_argument("--thinking", action="store_true",
                       help="let reasoning models think before answering (off by default: slower, and "
                            "the thinking eats the answer budget)")
        p.add_argument("--max-tokens", type=int, default=DEFAULT_MIN_TOKENS,
                       help=f"answer budget per request, at least (default {DEFAULT_MIN_TOKENS})")

    def data(p: argparse.ArgumentParser) -> None:
        p.add_argument("--run", help="pilot run folder; steps default to <run>/judge/sample_steps.parquet")
        p.add_argument("--steps", help="a `steps` table (parquet, csv or jsonl)")
        p.add_argument("--labels", help="the API judges' labels.parquet: judge their proofs, stratified by their "
                                         "proof label (default <run>/judge/labels.parquet when it exists)")
        p.add_argument("--stratify-by", choices=["auto", "label", "folder", "source", "none"], default="auto")
        p.add_argument("--prompt", choices=list(P.PROMPTS), default=P.DEFAULT_VERSION)
        p.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help="requests in flight (default 8)")
        p.add_argument("--seed", type=int, default=0)
        p.add_argument("--keep-nested", action="store_true",
                       help="also judge steps flagged nested_parent (exact case extractions mark the parent of a "
                            "nested tactic block, which repeats its child; skipped by default)")

    m = sub.add_parser("models", help="list the model ids the endpoint serves")
    conn(m)
    m.add_argument("--grep", help="only ids containing this text (case-insensitive)")
    c = sub.add_parser("check", help="is the key accepted and the model served; time one proof")
    conn(c)
    c.add_argument("--model", required=True, help="model id from `markov-lean nim-judge models`")
    c.add_argument("--run")
    c.add_argument("--steps")
    c.add_argument("--prompt", choices=list(P.PROMPTS), default=P.DEFAULT_VERSION)
    lb = sub.add_parser("label", help="label a stratified sample in parallel (resumable)")
    conn(lb)
    data(lb)
    lb.add_argument("--model", required=True, help="model id from `markov-lean nim-judge models`")
    size = lb.add_mutually_exclusive_group()
    size.add_argument("--sample-steps", type=int, default=500, help="about this many proof steps (default 500)")
    size.add_argument("--all", action="store_true", help="label every proof in the steps table")
    lb.add_argument("--out", help="output folder (default <run>/judge/nim/<model>)")
    lb.add_argument("--retries", type=int, default=3)
    lb.add_argument("--limit-proofs", type=int, help="stop after this many proofs this session")
    lb.add_argument("--retry-failed", action="store_true", help="also redo proofs that ended with an issue")
    lb.add_argument("--fresh", action="store_true", help="discard the saved sample and progress in --out")
    b = sub.add_parser("bench", help="label the same small sample with several models and compare them")
    conn(b)
    data(b)
    b.add_argument("--models", nargs="+", required=True, help="model ids to compare")
    b.add_argument("--sample-steps", type=int, default=300, help="about this many proof steps (default 300)")
    b.add_argument("--limit-proofs", type=int, default=40, help="at most this many proofs per model (default 40)")
    b.add_argument("--reference", nargs="*", help="labels files to compare against (API judges', Ollama's)")
    b.add_argument("--baseline", help="the local judge's folder or summary.json, for the speed-up column")
    b.add_argument("--out", help="output folder (default <run>/judge/nim/bench)")
    ex = sub.add_parser("export", help="rewrite labels.parquet from the progress log (no API calls)")
    ex.add_argument("--out", required=True)
    es = sub.add_parser("estimate", help="requests and minutes for a label run; no key, no network")
    data(es)
    esize = es.add_mutually_exclusive_group()
    esize.add_argument("--sample-steps", type=int, default=500)
    esize.add_argument("--all", action="store_true")
    es.add_argument("--rpm", type=float, default=DEFAULT_RPM)
    es.add_argument("--retries", type=int, default=3)
    es.add_argument("--json", action="store_true")
    pc = sub.add_parser("pace", help="where the time goes in label folders (from progress.jsonl); no network")
    pc.add_argument("--out", nargs="+", required=True, help="label folders (e.g. results/ai_vs_human_nim/<slug>/ai)")
    pc.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help="for the proofs/min line (default 8)")
    st = sub.add_parser("status", help="how much of a label folder's sample is answered; no network")
    st.add_argument("--out", required=True)
    st.add_argument("--check", action="store_true", help="exit 1 unless every proof has a final answer")
    args = ap.parse_args(argv)

    if args.cmd == "export":
        oj.export(args.out, echo=echo)
        return 0
    if args.cmd == "pace":
        for o in args.out:
            echo(pace_text(pace(o), args.workers) if oj.RunPaths(o).progress.exists() else f"{o}: no progress.jsonl")
        return 0
    if args.cmd == "status":
        line, complete = status(args.out)
        echo(line)
        return 0 if complete or not args.check else 1

    def factory() -> NimClient:
        if client_factory is not None:
            return client_factory()
        return make_client(args.base_url, args.api_key_env, args.rpm, args.timeout, args.structured,
                           thinking=args.thinking)

    try:
        if args.cmd == "models":
            ids = factory().models()
            if args.grep:
                ids = [i for i in ids if args.grep.lower() in i.lower()]
            echo("\n".join(ids) if ids else "no models matched")
            return 0

        cfg = J.load_config(args.config)
        steps_path = args.steps or oj._default_steps(args.run)
        if args.cmd == "check":
            s = settings_for(args.model, args.prompt, min_tokens=args.max_tokens)
            return check(factory(), s, J._read_table(steps_path) if steps_path else None, cfg, echo)

        if not steps_path:
            ap.error(f"{args.cmd} needs --steps, or --run with judge/sample_steps.parquet")
        steps = J._read_table(steps_path)
        from .case_study import NESTED, skip_flagged
        steps, dropped = skip_flagged(steps, args.keep_nested)
        if dropped:
            echo(f"skipping {dropped} steps flagged {NESTED} (the parent of a nested block repeats its child); "
                 "--keep-nested judges them too")
        labels_path = args.labels
        if labels_path is None and args.run and (Path(args.run) / "judge" / "labels.parquet").exists():
            labels_path = str(Path(args.run) / "judge" / "labels.parquet")
        labels = J._read_table(labels_path) if labels_path else None
        base = Path(args.run) / "judge" / "nim" if args.run else Path("results") / "nim_judge"
        if args.cmd == "estimate":
            e = estimate(steps, cfg, labels=labels, stratify_by=args.stratify_by,
                         n_steps=None if args.all else args.sample_steps, seed=args.seed, rpm=args.rpm,
                         retries=args.retries)
            echo(json.dumps(e, indent=1) if args.json else estimate_text(e))
            return 0

        if args.cmd == "bench":
            ref = None
            if args.reference:
                ref = pd.concat([J._read_table(p) for p in args.reference], ignore_index=True)
            elif labels is not None:
                ref = labels
            bench(steps, args.out or base / "bench", args.models, cfg=cfg, client_factory=factory,
                  labels=labels, reference=ref, baseline_seconds=_baseline_seconds(args.baseline),
                  n_steps=args.sample_steps, limit_proofs=args.limit_proofs, prompt=args.prompt,
                  workers=args.workers, seed=args.seed, min_tokens=args.max_tokens,
                  stratify_by=args.stratify_by, echo=echo, sleep=sleep)
            return 0

        s = settings_for(args.model, args.prompt, retries=args.retries, seed=args.seed,
                         min_tokens=args.max_tokens)
        out = args.out
        if out is None:
            out = base / (slug(args.model) + ("" if args.prompt == P.DEFAULT_VERSION else "_" + args.prompt))
        run_label(steps, out, s, client=factory(), cfg=cfg, labels=labels, stratify_by=args.stratify_by,
                  n_steps=None if args.all else args.sample_steps, fresh=args.fresh,
                  retry_failed=args.retry_failed, limit_proofs=args.limit_proofs, workers=args.workers,
                  echo=echo, sleep=sleep)
        return 0
    except NimError as e:
        print(e.args[0], file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
