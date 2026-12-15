"""scripts/pdf_read.py with a fake client: no network, no key."""
from __future__ import annotations

import base64
import importlib.util
import json
from argparse import Namespace
from pathlib import Path

import pytest

from markov_lean import nim_judge as nj

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("pdf_read", ROOT / "scripts" / "pdf_read.py")
pr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pr)


def b64(s: str) -> str:
    return base64.b64encode(s.encode()).decode()


def reply(text="Looks fine.", prompt_tokens=120, completion_tokens=40, finish="stop"):
    return {"message": {"role": "assistant", "content": text}, "prompt_eval_count": prompt_tokens,
            "eval_count": completion_tokens, "done_reason": finish}


class FakeClient:
    """Answers or raises in turn; records the bodies it was sent."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.bodies = []

    def chat(self, body):
        self.bodies.append(body)
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def args(tmp_path, paper="x" * 50, **kw):
    p = tmp_path / "paper.txt"
    p.write_text(paper)
    base = dict(paper=str(p), model=pr.DEFAULT_MODEL, max_chars=1000, tag="t1", ref="main", sha="abc1234",
                out_dir=str(tmp_path / "out"))
    base.update(kw)
    return Namespace(**base)


# ---------------------------------------------------------------- base64


def test_decode_prompt_round_trip_and_whitespace():
    text = "Read the paper.\nList the three weakest claims — with section numbers."
    enc = b64(text)
    assert pr.decode_prompt(enc) == text
    wrapped = "\n".join(enc[i:i + 20] for i in range(0, len(enc), 20)) + "\n"  # base64 without -w0
    assert pr.decode_prompt(wrapped) == text


@pytest.mark.parametrize("bad", [None, "", "   ", "not base64!!", b64("   \n")])
def test_decode_prompt_rejects(bad):
    with pytest.raises(pr.ReadError):
        pr.decode_prompt(bad)


def test_prompt_from_event(tmp_path):
    ev = tmp_path / "event.json"
    ev.write_text(json.dumps({"inputs": {"prompt_b64": b64("hello"), "tag": "x"}}))
    assert pr.decode_prompt(pr.prompt_from_event(ev)) == "hello"
    assert pr.prompt_from_event(tmp_path / "missing.json") is None


# ---------------------------------------------------------------- clipping


def test_clip_keeps_short_text():
    assert pr.clip("abc", 10) == ("abc", 0)


def test_clip_keeps_start_and_notes_what_was_left_out():
    text = "START" + "y" * 95
    out, left = pr.clip(text, 30)
    assert left == 70
    assert out.startswith("START" + "y" * 25)
    assert out[:30] == text[:30]
    assert "70 characters of the paper text were left out" in out


def test_clip_rejects_non_positive():
    with pytest.raises(pr.ReadError):
        pr.clip("abc", 0)


# ---------------------------------------------------------------- tags


@pytest.mark.parametrize("tag", ["r1", "step-5", "A-b-9", "x" * 40])
def test_tag_ok(tag):
    assert pr.validate_tag(tag) == tag


@pytest.mark.parametrize("tag", ["", "has space", "under_score", "dot.s", "slash/x", "x" * 41, "é"])
def test_tag_rejected(tag):
    with pytest.raises(pr.ReadError):
        pr.validate_tag(tag)


# ---------------------------------------------------------------- the request


def test_body_is_system_prompt_then_paper():
    body = pr.body_for("m", "PROMPT", "PAPER")
    assert body["messages"] == [{"role": "system", "content": "PROMPT"}, {"role": "user", "content": "PAPER"}]
    assert body["options"] == {"temperature": pr.TEMPERATURE, "num_predict": pr.MAX_TOKENS}
    req = nj.NimClient(api_key=None).request_body(body, mode="none")  # what goes on the wire
    assert req["max_tokens"] == 6000 and "response_format" not in req


def test_retry_once_with_half_on_length_error():
    too_long = nj.NimError("HTTP 400 from /chat/completions: This model's maximum context length is 131072", 400)
    c = FakeClient(too_long, reply())
    out, notes = pr.ask(c, "m", "p", "z" * 1000, sleep=lambda s: None, echo=lambda s: None)
    assert out["message"]["content"] == "Looks fine."
    assert notes["halved"] is True and notes["attempts"] == 2
    sent = c.bodies[1]["messages"][1]["content"]
    assert sent.startswith("z" * 500) and "500 characters of the paper text were left out" in sent
    assert notes["chars_sent"] == len(sent)


def test_length_error_twice_gives_up():
    too_long = nj.NimError("HTTP 400: prompt is too long", 400)
    c = FakeClient(too_long, too_long)
    with pytest.raises(pr.ReadError):
        pr.ask(c, "m", "p", "z" * 1000, sleep=lambda s: None, echo=lambda s: None)
    assert len(c.bodies) == 2


def test_other_400_is_not_retried():
    c = FakeClient(nj.NimError("HTTP 401 from /chat/completions: bad key", 401))
    with pytest.raises(pr.ReadError):
        pr.ask(c, "m", "p", "z", sleep=lambda s: None, echo=lambda s: None)
    assert len(c.bodies) == 1


def test_server_errors_retry_with_backoff_then_succeed():
    waits = []
    c = FakeClient(nj.RetryableError("HTTP 503"), nj.NimError("HTTP 400: model is DEGRADED", 400), reply())
    out, notes = pr.ask(c, "m", "p", "z", sleep=waits.append, echo=lambda s: None)
    assert notes["attempts"] == 3 and waits == [30.0, 60.0]
    assert out["eval_count"] == 40


def test_server_errors_give_up_after_four_retries():
    waits = []
    c = FakeClient(*[nj.RetryableError("HTTP 502")] * 6)
    with pytest.raises(pr.ReadError):
        pr.ask(c, "m", "p", "z", sleep=waits.append, echo=lambda s: None)
    assert len(c.bodies) == 5 and len(waits) == 4


# ---------------------------------------------------------------- the whole run


def test_run_writes_answer_and_meta_without_prompt(tmp_path):
    secret_prompt = "PROMPT-TEXT-SHOULD-NOT-LEAK"
    lines = []
    c = FakeClient(reply("The answer body.", prompt_tokens=900, completion_tokens=300, finish="length"))
    meta = pr.run(args(tmp_path, paper="p" * 2000, max_chars=1500), client=c,
                  environ={"PROMPT_B64": b64(secret_prompt)}, sleep=lambda s: None, echo=lines.append)
    out = tmp_path / "out"
    assert (out / "answer.md").read_text() == "The answer body.\n"
    on_disk = json.loads((out / "meta.json").read_text())
    assert on_disk == meta
    for k in ("model", "ref", "sha", "chars_total", "chars_sent", "prompt_tokens", "completion_tokens", "seconds"):
        assert k in meta
    assert meta["model"] == pr.DEFAULT_MODEL and meta["sha"] == "abc1234" and meta["ref"] == "main"
    assert meta["chars_total"] == 2000 and meta["chars_left_out_by_max_chars"] == 500
    assert meta["chars_sent"] > 1500  # 1500 kept plus the note line
    assert meta["prompt_tokens"] == 900 and meta["completion_tokens"] == 300 and meta["finish"] == "length"
    assert meta["halved_after_length_error"] is False and meta["attempts"] == 1
    assert secret_prompt not in (out / "meta.json").read_text()
    assert not any(secret_prompt in s or "The answer body" in s for s in lines)  # only lengths are printed


def test_run_reads_prompt_from_dispatch_event(tmp_path):
    ev = tmp_path / "event.json"
    ev.write_text(json.dumps({"inputs": {"prompt_b64": b64("from the event")}}))
    c = FakeClient(reply())
    pr.run(args(tmp_path), client=c, environ={"GITHUB_EVENT_PATH": str(ev)}, echo=lambda s: None)
    assert c.bodies[0]["messages"][0]["content"] == "from the event"


def test_run_tokens_missing_become_none(tmp_path):
    c = FakeClient(reply(prompt_tokens=0, completion_tokens=0))
    meta = pr.run(args(tmp_path), client=c, environ={"PROMPT_B64": b64("q")}, echo=lambda s: None)
    assert meta["prompt_tokens"] is None and meta["completion_tokens"] is None


def test_run_rejects_bad_tag_before_sending(tmp_path):
    c = FakeClient(reply())
    with pytest.raises(pr.ReadError):
        pr.run(args(tmp_path, tag="bad tag"), client=c, environ={"PROMPT_B64": b64("q")}, echo=lambda s: None)
    assert c.bodies == []


def test_run_empty_answer_is_an_error(tmp_path):
    c = FakeClient(reply(text="  "))
    with pytest.raises(pr.ReadError):
        pr.run(args(tmp_path), client=c, environ={"PROMPT_B64": b64("q")}, echo=lambda s: None)
    assert not (tmp_path / "out" / "answer.md").exists()
