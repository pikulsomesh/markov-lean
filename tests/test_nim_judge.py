"""Tests for the NVIDIA-hosted (OpenAI-compatible) judge. The endpoint is a scripted fake: no key,
no network."""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

import pandas as pd
import pytest

from markov_lean import cli, judge
from markov_lean import nim_judge as nj
from markov_lean import ollama_judge as oj

FIX = Path(__file__).parent / "fixtures" / "judge"
MODEL = "qwen/qwen3-coder-480b-a35b-instruct"


def good_answer(user: str, code: str = "11") -> dict:
    steps = [int(s) for s in re.findall(r"^\[step (\d+)\]", user, flags=re.M)]
    return {"steps": [{"step": s, "msc": code, "confidence": 0.8} for s in steps],
            "proof_msc": code, "proof_confidence": 0.9}


def completion(content: str, finish: str = "stop", prompt_tokens: int = 900, completion_tokens: int = 120) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": finish}],
            "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens}}


class FakeNim(nj.NimClient):
    """``script`` is consumed by chat requests in order: (status, payload[, headers]) or a callable
    taking the request body. After it runs out every chat request gets a valid answer."""

    def __init__(self, models=(MODEL,), code="11", **kw):
        kw.setdefault("limiter", None)
        super().__init__("https://fake.example/v1", "nvapi-test", **kw)
        self.served = list(models)
        self.code = code
        self.script: list = []
        self.bodies: list[dict] = []
        self.paths: list[str] = []
        self._fake_lock = threading.Lock()

    def _send(self, method, path, body):
        with self._fake_lock:
            self.paths.append(path)
            if path == "/models":
                return 200, {"data": [{"id": m} for m in self.served]}, {}
            self.bodies.append(body)
            item = self.script.pop(0) if self.script else None
        if body["model"] not in self.served:
            return 404, {"error": "model not found"}, {}
        if item is not None:
            item = item(body) if callable(item) else item
            status, payload = item[0], item[1]
            headers = item[2] if len(item) > 2 else {}
            return status, payload, headers
        user = body["messages"][-1]["content"]
        return 200, completion(json.dumps(good_answer(user, self.code))), {}


@pytest.fixture
def cfg():
    return judge.load_config(judge.DEFAULT_CONFIG)


@pytest.fixture
def steps():
    return pd.read_json(FIX / "steps.jsonl", lines=True)


@pytest.fixture
def proofs(steps, cfg):
    return judge.proofs_from_steps(steps, cfg.max_steps_per_proof, cfg.max_state_chars)


def no_sleep(_):
    pass


def quiet(_):
    pass


# --------------------------------------------------------------------------- rate limiter


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_limiter_spaces_requests_evenly():
    c = Clock()
    lim = nj.RateLimiter(rpm=30, clock=c, sleep=c.sleep)
    waits = [lim.acquire() for _ in range(4)]
    assert waits == [0.0, 2.0, 2.0, 2.0] and c.t == 6.0


def test_limiter_backs_off_on_429_and_recovers():
    c = Clock()
    lim = nj.RateLimiter(rpm=40, min_rpm=10, recover_after=2, clock=c, sleep=c.sleep)
    lim.acquire()
    lim.on_429(retry_after=7)
    assert lim.rpm == 32 and lim.throttled == 1
    assert lim.acquire() == pytest.approx(7.0)  # nobody sends until Retry-After has passed
    for _ in range(10):
        lim.on_429()
    assert lim.rpm == 10  # floor
    for _ in range(4):
        lim.on_ok()
    assert lim.rpm == 12
    with pytest.raises(ValueError):
        nj.RateLimiter(rpm=0)


# --------------------------------------------------------------------------- request translation


def test_request_body_keeps_the_prompt_and_passes_the_schema(proofs):
    s = nj.settings_for(MODEL)
    body = oj.chat_body(proofs[0], s)
    c = FakeNim()
    req = c.request_body(body)
    assert req["model"] == MODEL and req["messages"] == body["messages"]
    assert req["messages"][0] == {"role": "system", "content": judge.SYSTEM_PROMPT}
    assert req["temperature"] == 0 and req["seed"] == 0 and req["stream"] is False
    assert req["max_tokens"] == body["options"]["num_predict"]
    assert req["response_format"]["type"] == "json_schema"
    assert req["response_format"]["json_schema"]["schema"] == judge.output_schema()
    assert c.request_body(body, "json_object")["response_format"] == {"type": "json_object"}
    assert "response_format" not in c.request_body(body, "none")


def test_to_ollama_maps_usage_length_and_strips_thinking():
    r = nj.NimClient.to_ollama(completion("<think>hmm</think>\n{\"a\": 1}", finish="length",
                                          prompt_tokens=5, completion_tokens=7))
    assert r["message"]["content"] == '{"a": 1}'
    assert r["done_reason"] == "length" and r["prompt_eval_count"] == 5 and r["eval_count"] == 7
    r = nj.NimClient.to_ollama({"choices": [{"message": {"content": None, "reasoning_content": "{}"}}]})
    assert r["message"]["content"] == "{}" and r["done_reason"] == "stop"


# --------------------------------------------------------------------------- one proof


def test_label_one_writes_nim_judge_rows(proofs):
    proof = next(p for p in proofs if p.steps)
    c = FakeNim()
    res = nj.label_one(c, proof, nj.settings_for(MODEL))
    assert res.status == "ok"
    assert {r["judge"] for r in res.rows} == {"nim/" + MODEL}
    assert {r["step"] for r in res.rows} == {s.step for s in proof.steps} | {judge.PROOF_LEVEL_STEP}
    assert res.prompt_tokens == 900 and res.output_tokens == 120
    assert nj.judge_name(MODEL, "v2") == f"nim/{MODEL}@v2"
    assert oj.judge_name("qwen2.5:7b-instruct") == "ollama/qwen2.5:7b-instruct"  # unchanged default


def test_429_is_retried_through_the_limiter(proofs):
    c = Clock()
    lim = nj.RateLimiter(rpm=60, clock=c, sleep=c.sleep)
    fake = FakeNim(limiter=lim)
    fake.script = [(429, {"error": "Too Many Requests"}, {"Retry-After": "3"}), (429, {"error": "x"}, {})]
    res = nj.label_one(fake, proofs[0], nj.settings_for(MODEL), sleep=no_sleep)
    assert res.status == "ok" and res.attempts == 1  # 429s never count against the proof's retries
    assert fake.http_429 == 2 and lim.throttled == 2 and lim.rpm < 60


def test_endless_429_becomes_a_server_error(proofs):
    fake = FakeNim(limiter=nj.RateLimiter(rpm=6000, sleep=no_sleep), max_429_retries=1)
    fake.script = [(429, {"error": "x"})] * 20
    res = nj.label_one(fake, proofs[0], nj.settings_for(MODEL, retries=1), sleep=no_sleep)
    assert res.status == "server_error"


def test_auto_schema_steps_down_when_refused(proofs):
    fake = FakeNim()
    fake.script = [(400, {"error": "response_format json_schema is not supported"}),
                   (400, {"error": "response_format not supported"})]
    res = nj.label_one(fake, proofs[0], nj.settings_for(MODEL))
    assert res.status == "ok" and fake.mode == "none"
    kinds = [(b.get("response_format") or {}).get("type") for b in fake.bodies]
    assert kinds == ["json_schema", "json_object", None]


def test_a_refused_request_ends_only_that_proof(proofs):
    fake = FakeNim(structured="none", thinking=True)  # nothing left to step down, so the 400 stands
    fake.script = [(400, {"error": "prompt too long"})]
    res = nj.label_one(fake, proofs[0], nj.settings_for(MODEL))
    assert res.status == "bad_request" and res.rows == [] and "prompt too long" in res.issue["detail"]


# --------------------------------------------------------------------------- runs


def test_run_label_parallel_and_resumable(tmp_path, steps, cfg):
    fake = FakeNim()
    out = tmp_path / "nim"
    s = nj.settings_for(MODEL)
    summary = nj.run_label(steps, out, s, client=fake, cfg=cfg, n_steps=None, limit_proofs=3, workers=3,
                           echo=quiet, sleep=no_sleep)
    assert summary["proofs_done"] == 3 and summary["judge"] == "nim/" + MODEL
    lab = pd.read_parquet(out / "labels.parquet")
    assert set(lab["judge"]) == {"nim/" + MODEL} and list(lab.columns) == judge.LABEL_COLUMNS
    stats = json.loads((out / nj.STATS).read_text())
    assert stats["proofs_this_session"] == 3 and stats["workers"] == 3 and "nvapi" not in json.dumps(stats)
    sample = json.loads((out / "sample.json").read_text())
    assert "nvapi" not in json.dumps(sample)  # the key never reaches an output file
    n_before = len(fake.bodies)
    summary = nj.run_label(steps, out, nj.settings_for(MODEL), client=fake, cfg=cfg, n_steps=None,
                           workers=2, echo=quiet, sleep=no_sleep)
    total = len(sample["proof_ids"])
    assert summary["proofs_done"] == total and len(fake.bodies) - n_before == total - 3


def test_run_refuses_mixed_models_and_unknown_models(tmp_path, steps, cfg):
    out = tmp_path / "nim"
    nj.run_label(steps, out, nj.settings_for(MODEL), client=FakeNim(), cfg=cfg, n_steps=None, limit_proofs=1,
                 echo=quiet, sleep=no_sleep)
    other = "meta/llama-3.3-70b-instruct"
    with pytest.raises(nj.NimError, match="holds labels from"):
        nj.run_label(steps, out, nj.settings_for(other), client=FakeNim(models=(MODEL, other)), cfg=cfg,
                     echo=quiet, sleep=no_sleep)
    with pytest.raises(nj.NimError, match="not served"):
        nj.run_label(steps, tmp_path / "x", nj.settings_for("qwen/nope"), client=FakeNim(), cfg=cfg,
                     echo=quiet, sleep=no_sleep)


def test_run_stops_after_repeated_server_failures(tmp_path, steps, cfg):
    fake = FakeNim()
    fake.script = [(503, {"error": "busy"})] * 200
    summary = nj.run_label(steps, tmp_path / "nim", nj.settings_for(MODEL, retries=0), client=fake, cfg=cfg,
                           n_steps=None, workers=1, max_consecutive_failures=2, echo=quiet, sleep=no_sleep)
    # it stops queueing new proofs; the ones already in flight still finish and are logged
    assert summary["nim"]["stopped"] and set(summary["status_counts"]) == {"server_error"}
    assert summary["proofs_done"] <= 2 + 2  # the failures that tripped it, plus what was in flight


def test_bench_compares_models_against_reference(tmp_path, steps, cfg):
    other = "meta/llama-3.3-70b-instruct"
    served = (MODEL, other)
    codes = iter(["11", "26"])

    def factory():
        return FakeNim(models=served, code=next(codes, "11"))

    ref_rows = []
    for p in judge.proofs_from_steps(steps, cfg.max_steps_per_proof, cfg.max_state_chars):
        for st in p.steps:
            ref_rows.append({"proof_id": p.proof_id, "step": st.step, "judge": "ollama/qwen2.5:7b-instruct",
                             "msc": "11", "confidence": 0.9})
    ref = judge.labels_frame(ref_rows)
    (tmp_path / "local").mkdir()
    (tmp_path / "local" / "summary.json").write_text(json.dumps({"mean_seconds_per_proof": 30.0}))
    rep = nj.bench(steps, tmp_path / "bench", [MODEL, other, "qwen/nope"], cfg=cfg, client_factory=factory,
                   reference=ref, baseline_seconds=nj._baseline_seconds(str(tmp_path / "local")),
                   n_steps=None, limit_proofs=4, workers=2, echo=quiet, sleep=no_sleep)
    by = {r["model"]: r for r in rep["models"]}
    n_proofs = len(judge.proofs_from_steps(steps, cfg.max_steps_per_proof, cfg.max_state_chars))
    assert by[MODEL]["ok_share"] == 1.0 and by[MODEL]["proofs"] == min(4, n_proofs)
    ag = by[MODEL]["agreement"]["ollama/qwen2.5:7b-instruct"]["step"]
    assert ag["agreement"] == 1.0
    assert by[other]["agreement"]["ollama/qwen2.5:7b-instruct"]["step"]["agreement"] == 0.0
    assert "not served" in by["qwen/nope"]["error"]
    assert by[MODEL]["speedup_vs_local"] is not None
    md = (tmp_path / "bench" / "bench.md").read_text()
    assert MODEL in md and "Agreement with reference judges" in md
    assert (tmp_path / "bench" / nj.slug(MODEL) / "labels.parquet").exists()


# --------------------------------------------------------------------------- command line


def test_cli_models_check_label_and_missing_key(tmp_path, steps, monkeypatch, capsys):
    steps_path = tmp_path / "steps.csv"
    steps.to_csv(steps_path, index=False)
    fake = FakeNim(models=(MODEL, "meta/llama-3.3-70b-instruct"))
    out: list[str] = []
    assert nj.main(["models", "--grep", "QWEN"], client_factory=lambda: fake, echo=out.append) == 0
    assert out == [MODEL]
    assert nj.main(["check", "--model", MODEL, "--steps", str(steps_path)], client_factory=lambda: fake,
                   echo=out.append) == 0
    assert any("Test proof" in line and ": ok," in line for line in out)
    dest = tmp_path / "labels_out"
    assert nj.main(["label", "--model", MODEL, "--steps", str(steps_path), "--all", "--limit-proofs", "2",
                    "--out", str(dest), "--workers", "2"], client_factory=lambda: fake, echo=quiet,
                   sleep=no_sleep) == 0
    assert (dest / "labels.parquet").exists()
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    assert cli.main(["nim-judge", "models"]) == 1
    assert "NVIDIA_API_KEY" in capsys.readouterr().err


# --------------------------------------------------------------------------- answer budget


def test_hosted_budget_floor_avoids_cut_off_answers(proofs):
    proof = next(p for p in proofs if p.steps)
    assert nj.settings_for(MODEL).num_predict(len(proof.steps)) == nj.DEFAULT_MIN_TOKENS
    assert oj.LocalSettings().num_predict(1) < 300  # the local 7B budget is unchanged
    body = oj.chat_body(proof, nj.settings_for(MODEL, min_tokens=3000))
    assert FakeNim().request_body(body)["max_tokens"] == 3000


def test_rejected_attempts_are_logged(proofs):
    proof = next(p for p in proofs if p.steps)
    fake = FakeNim()
    fake.script = [(200, completion('{"steps": [', finish="length")), (200, completion("no json at all"))]
    res = nj.label_one(fake, proof, nj.settings_for(MODEL), sleep=no_sleep)
    assert res.status == "ok" and res.attempts == 3
    assert [a["issue"] for a in res.attempt_issues] == ["max_tokens", "bad_json"]
    assert "budget 2048 tokens" in res.attempt_issues[0]["detail"]
    assert res.to_json()["attempt_issues"] == res.attempt_issues
    clean = nj.label_one(FakeNim(), proof, nj.settings_for(MODEL))
    assert "attempt_issues" not in clean.to_json()  # nothing extra on a clean first answer


def test_check_and_label_need_a_model(capsys):
    with pytest.raises(SystemExit):
        nj.main(["check"], client_factory=FakeNim)
    assert "--model" in capsys.readouterr().err


# --------------------------------------------------------------------------- reasoning models


def test_thinking_is_switched_off_by_default(proofs):
    body = oj.chat_body(proofs[0], nj.settings_for(MODEL))
    assert FakeNim().request_body(body)["chat_template_kwargs"] == {"enable_thinking": False}
    assert "chat_template_kwargs" not in FakeNim(thinking=True).request_body(body)


def test_an_endpoint_that_refuses_the_switch_runs_without_it(proofs):
    fake = FakeNim()
    fake.script = [(400, {"error": "unexpected field chat_template_kwargs"})]
    res = nj.label_one(fake, proofs[0], nj.settings_for(MODEL))
    assert res.status == "ok" and fake.mode == "json_schema"  # the schema mode was not touched
    assert "chat_template_kwargs" in fake.bodies[0] and "chat_template_kwargs" not in fake.bodies[1]


def test_listed_but_unserved_model_says_so(proofs):
    fake = FakeNim(structured="none", thinking=True)
    fake.script = [(404, {"status": 404, "title": "Not Found"})]
    res = nj.label_one(fake, proofs[0], nj.settings_for(MODEL))
    assert res.status == "bad_request" and "listed but not served" in res.issue["detail"]


def test_pace_reads_progress_and_sorts_failures(tmp_path):
    import json as _json
    from markov_lean import nim_judge as NJ
    recs = [{"proof_id": "a", "status": "ok", "rows": [], "issue": None, "attempts": 1, "seconds": 20.0,
             "output_tokens": 300},
            {"proof_id": "b", "status": "ok", "rows": [], "issue": None, "attempts": 2, "seconds": 340.0,
             "output_tokens": 500, "attempt_issues": [{"attempt": 0, "issue": "server_error",
                                                       "detail": "cannot reach x (timed out)"}]},
            {"proof_id": "c", "status": "server_error", "rows": [], "attempts": 4, "seconds": 900.0,
             "issue": {"issue": "server_error", "detail": "HTTP 502 from /chat/completions"},
             "attempt_issues": [{"attempt": 0, "issue": "server_error", "detail": "HTTP 503 from x"}]}]
    (tmp_path / "progress.jsonl").write_text("\n".join(_json.dumps(r) for r in recs) + "\n")
    p = NJ.pace(tmp_path)
    assert p["proofs"] == 3 and p["by_status"] == {"ok": 2, "server_error": 1}
    assert p["attempt_issues"] == {"timeout": 1, "http_5xx": 2}
    assert p["seconds_median"] == 180.0
    assert "proofs/min at 8 workers" in NJ.pace_text(p)
    assert NJ.main(["pace", "--out", str(tmp_path), str(tmp_path / "none")]) == 0
