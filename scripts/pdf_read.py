"""Free-model read of the paper PDF: one request to an NVIDIA-hosted model, answer kept out of git.

The read-through workflow (docs/archive/workflows/pdf-read.yml) builds paper/main.pdf, turns it into text with
``pdftotext -layout`` and runs this script. The model gets the dispatcher's prompt as the system message and
the paper text as the user message, in a single chat request. The answer goes to ``answer.md`` and the run
details to ``meta.json``; the workflow uploads both as a short-lived artifact and never commits them.

The prompt comes in base64, from the environment variable ``PROMPT_B64`` or, in the workflow, from the
dispatch event (``GITHUB_EVENT_PATH``, inputs.prompt_b64), so it never appears in a step's env or script as
GitHub prints them in the log. This script prints only lengths, never the prompt or the answer, and never the
key (``NVIDIA_API_KEY``, read by ``markov_lean.nim_judge.make_client``).

Transport, rate limiting and the HTTP 429 loop are ``markov_lean.nim_judge.NimClient``'s. On top of that:
up to four more attempts with backoff when the server errs (5xx, connection, 429s that outlast the client's
own loop) or says the model is down (``markov_lean.one_goal.UNAVAILABLE``), and one more attempt with half
the characters when the model refuses the length of the request.

    PROMPT_B64=$(base64 -w0 prompt.md) python scripts/pdf_read.py --paper paper.txt --model stepfun-ai/step-5-preview
"""
from __future__ import annotations

import argparse
import base64
import binascii
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Callable

from markov_lean import nim_judge as nj
from markov_lean.one_goal import UNAVAILABLE

DEFAULT_MODEL = "stepfun-ai/step-5-preview"
NEMOTRON_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"   # the Nemotron id the repo's NVIDIA judges use
DEFAULT_MAX_CHARS = 300_000
TEMPERATURE = 0.6       # the judges run at 0.0 for labels; a free-form read-through wants some sampling
MAX_TOKENS = 6000
TIMEOUT = 900.0
RETRIES = 4             # attempts after the first, on server errors and a model that is down
BACKOFF = (30.0, 60.0, 120.0, 240.0)
TAG = re.compile(r"[A-Za-z0-9-]{1,40}")
# what OpenAI-compatible servers (vLLM, NIM) say when the request does not fit the context window
TOO_LONG = re.compile(r"context length|context window|maximum context|too long|too many tokens|max_model_len"
                      r"|exceeds? the (?:maximum|limit)|input length|prompt is too|reduce the length", re.I)


class ReadError(RuntimeError):
    """A request that will not succeed: bad input, a refused request, or retries used up."""


def validate_tag(tag: str) -> str:
    if not TAG.fullmatch(tag or ""):
        raise ReadError("tag must be 1 to 40 letters, digits or dashes")
    return tag


def decode_prompt(b64: str | None) -> str:
    if not b64 or not b64.strip():
        raise ReadError("the prompt is empty (prompt_b64)")
    try:
        raw = base64.b64decode(re.sub(r"\s+", "", b64), validate=True)
        text = raw.decode("utf-8")
    except (binascii.Error, ValueError) as e:
        raise ReadError("prompt_b64 is not valid base64 of UTF-8 text") from e
    if not text.strip():
        raise ReadError("the prompt decodes to blank text")
    return text


def prompt_from_event(path: str | Path) -> str | None:
    """inputs.prompt_b64 of a workflow_dispatch event file, or None."""
    try:
        event = json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return (event.get("inputs") or {}).get("prompt_b64")


def clip(text: str, max_chars: int) -> tuple[str, int]:
    """Keep the first ``max_chars`` characters; returns the text sent and how many were left out."""
    if max_chars <= 0:
        raise ReadError("max_chars must be positive")
    if len(text) <= max_chars:
        return text, 0
    left = len(text) - max_chars
    return text[:max_chars] + f"\n\n[{left} characters of the paper text were left out here.]\n", left


def is_too_long(err: Exception) -> bool:
    code = err.args[1] if len(err.args) > 1 else None
    return code in (400, 413, 422) and bool(TOO_LONG.search(str(err.args[0] if err.args else "")))


def is_model_down(err: Exception) -> bool:
    return bool(UNAVAILABLE.search(str(err.args[0] if err.args else "")))


def body_for(model: str, prompt: str, paper: str, temperature: float = TEMPERATURE,
             max_tokens: int = MAX_TOKENS) -> dict:
    """The Ollama-shaped body ``NimClient.chat`` translates to one OpenAI chat request."""
    return {"model": model, "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": paper}],
            "options": {"temperature": temperature, "num_predict": max_tokens}}


def ask(client, model: str, prompt: str, paper: str, *, retries: int = RETRIES, temperature: float = TEMPERATURE,
        max_tokens: int = MAX_TOKENS, sleep: Callable[[float], None] = time.sleep,
        echo: Callable[[str], None] = print) -> tuple[dict, dict]:
    """Send the request; returns (the client's answer, notes on how it went)."""
    notes = {"attempts": 0, "halved": False, "chars_sent": len(paper), "errors": []}
    text = paper
    failures = 0
    while True:
        notes["attempts"] += 1
        try:
            reply = client.chat(body_for(model, prompt, text, temperature, max_tokens))
            notes["chars_sent"] = len(text)
            return reply, notes
        except nj.RetryableError as e:
            why = f"server: {str(e)[:160]}"
        except nj.NimError as e:
            if is_too_long(e) and not notes["halved"]:
                cut = len(text) // 2
                notes["halved"] = True
                notes["errors"].append(f"length refused at {len(text)} characters; sending {cut}")
                echo(f"the model refused {len(text)} characters as too long; trying once with {cut}")
                text, _ = clip(text, cut)
                continue
            if not is_model_down(e):
                notes["errors"].append(str(e.args[0])[:200] if e.args else "refused")
                raise ReadError(f"the endpoint refused the request: {str(e.args[0])[:300] if e.args else e}") from e
            why = f"model down: {str(e.args[0])[:160]}"
        notes["errors"].append(why)
        failures += 1
        if failures > retries:
            raise ReadError(f"gave up after {notes['attempts']} attempts ({why})")
        wait = BACKOFF[min(failures - 1, len(BACKOFF) - 1)]
        echo(f"attempt {notes['attempts']} failed ({why.split(':')[0]}); waiting {wait:.0f} s")
        sleep(wait)


def meta_for(model: str, reply: dict, notes: dict, *, ref: str, sha: str, tag: str, chars_total: int,
             chars_left_out: int, prompt_chars: int, seconds: float) -> dict:
    """Run details for meta.json: no prompt text, no answer text."""
    return {"model": model, "ref": ref, "sha": sha, "tag": tag, "endpoint": nj.DEFAULT_BASE_URL,
            "chars_total": chars_total, "chars_sent": notes["chars_sent"],
            "chars_left_out_by_max_chars": chars_left_out,
            "halved_after_length_error": notes["halved"], "prompt_chars": prompt_chars,
            "answer_chars": len((reply.get("message") or {}).get("content") or ""),
            "prompt_tokens": int(reply.get("prompt_eval_count") or 0) or None,
            "completion_tokens": int(reply.get("eval_count") or 0) or None,
            "finish": reply.get("done_reason"), "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS,
            "attempts": notes["attempts"], "errors": notes["errors"], "seconds": round(seconds, 1)}


def run(a: argparse.Namespace, client=None, environ=os.environ, sleep: Callable[[float], None] = time.sleep,
        echo: Callable[[str], None] = print) -> dict:
    tag = validate_tag(a.tag)
    b64 = environ.get("PROMPT_B64")
    if not b64 and environ.get("GITHUB_EVENT_PATH"):
        b64 = prompt_from_event(environ["GITHUB_EVENT_PATH"])
    prompt = decode_prompt(b64)
    paper_full = Path(a.paper).read_text(errors="replace")
    if not paper_full.strip():
        raise ReadError(f"{a.paper} is empty")
    paper, left = clip(paper_full, a.max_chars)
    echo(f"prompt {len(prompt)} characters; paper {len(paper_full)} characters, sending {len(paper)}"
         + (f" ({left} left out)" if left else ""))
    if client is None:  # pragma: no cover - needs the key and the network
        client = nj.make_client(timeout=TIMEOUT, structured="none")
    t0 = time.monotonic()
    reply, notes = ask(client, a.model, prompt, paper, sleep=sleep, echo=echo)
    seconds = time.monotonic() - t0
    answer = ((reply.get("message") or {}).get("content") or "").strip()
    if not answer:
        raise ReadError("the model answered with no text")
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "answer.md").write_text(answer + "\n")
    meta = meta_for(a.model, reply, notes, ref=a.ref, sha=a.sha, tag=tag, chars_total=len(paper_full),
                    chars_left_out=left, prompt_chars=len(prompt), seconds=seconds)
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    echo(f"answer {len(answer)} characters in {seconds:.0f} s, {notes['attempts']} attempt(s), finish "
         f"{meta['finish']}; tokens in {meta['prompt_tokens']}, out {meta['completion_tokens']}")
    return meta


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--paper", default="paper.txt", help="the paper as text (pdftotext -layout)")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS)
    p.add_argument("--tag", default="read")
    p.add_argument("--ref", default="")
    p.add_argument("--sha", default="")
    p.add_argument("--out-dir", default="read-out")
    return p


def main(argv: list[str] | None = None) -> int:
    a = parser().parse_args(argv)
    try:
        run(a)
    except (ReadError, nj.NimError, nj.RetryableError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
