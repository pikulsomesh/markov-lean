"""Tests for the NIM judge-context control. The endpoint is the scripted fake of test_nim_judge, answering
from the request text like the mock judges of test_context_control: no key, no network."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from markov_lean import claude_context_control as ccc
from markov_lean import context_control as cc
from markov_lean import judge
from markov_lean import nim_judge as nj
from markov_lean import three_judges as tj
from markov_lean import nim_context_control as N
from test_context_control import STEP_RE, make_steps
from test_nim_judge import MODEL, FakeNim, completion

ROOT = Path(__file__).resolve().parents[1]


def content_answer(user: str) -> dict:
    """Labels each step by its tactic: a judge that reads only the step itself."""
    steps = [{"step": int(s), "msc": t[1:3], "confidence": 0.9} for s, t in STEP_RE.findall(user)]
    return {"steps": steps, "proof_msc": steps[0]["msc"], "proof_confidence": 0.9}


def position_answer(user: str) -> dict:
    """First half of the steps as shown 11, the rest 26: a judge that only smooths along what it reads."""
    ids = [int(s) for s, _ in STEP_RE.findall(user)]
    steps = [{"step": s, "msc": "11" if k < len(ids) // 2 else "26", "confidence": 0.9} for k, s in enumerate(ids)]
    return {"steps": steps, "proof_msc": "11", "proof_confidence": 0.9}


class JudgeNim(FakeNim):
    def __init__(self, answer=content_answer, **kw):
        super().__init__(**kw)
        self.answer = answer

    def _send(self, method, path, body):
        if path == "/models" or self.script or body["model"] not in self.served:
            return super()._send(method, path, body)
        with self._fake_lock:
            self.paths.append(path)
            self.bodies.append(body)
        return 200, completion(json.dumps(self.answer(body["messages"][-1]["content"]))), {}


@pytest.fixture
def cfg():
    return judge.load_config(judge.DEFAULT_CONFIG)


@pytest.fixture
def steps():
    return make_steps(n_proofs=12, n_steps=8)


def settings():
    return nj.settings_for(MODEL)


def claude_labels(steps, answer=content_answer, models=("claude-haiku-5-5", "claude-sonnet-5-5")):
    cfg = judge.load_config(judge.DEFAULT_CONFIG)
    rows = []
    for p in judge.proofs_from_steps(steps, cfg.max_steps_per_proof, cfg.max_state_chars):
        for m in models:
            rows += judge.rows_from_output(answer(judge.render_user(p)),
                                           {"proof_id": p.proof_id, "judge": m, "steps": [s.step for s in p.steps]})[0]
    return judge.labels_frame(rows)


def _label(steps, cfg, out, client, **kw):
    kw.setdefault("n_proofs", 12)
    return N.run_label(steps, out, settings(), client=client, cfg=cfg, echo=lambda _: None, sleep=lambda _: None,
                       workers=kw.pop("workers", 4), **kw)


def test_same_sample_and_shuffled_view_as_the_other_controls(steps, cfg):
    labels = claude_labels(steps)
    ours = N.sample_proofs(steps, labels, cfg, 7)
    assert [p.proof_id for p in ours] == [p.proof_id for p in ccc.sample_proofs(steps, labels, cfg, 7)]
    assert [p.proof_id for p in ours] == [p.proof_id for p in cc.plan(steps, cfg, labels, 7, 0)]
    p = ours[0]
    v, back, order = N.view(p, "shuffled")
    assert (v, back, order) == cc.shuffled_view(p, 0)
    assert N.view(p, "ordered")[0] is p and N.view(p, "ordered")[1] is None


def test_estimate_needs_no_key_and_no_client(steps, cfg, tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.setattr(nj, "make_client", lambda *a, **k: pytest.fail("estimate must not make a client"))
    steps.to_parquet(tmp_path / "steps.parquet")
    args = ["estimate", "--steps", str(tmp_path / "steps.parquet"), "--labels", str(tmp_path / "none.parquet"),
            "--proofs", "10", "--model", MODEL]
    assert N.main(args) == 0
    text = capsys.readouterr().out
    assert "20 (up to 80" in text and "40 requests/min" in text and "$0" in text
    assert N.main(args + ["--json"]) == 0
    e = json.loads(capsys.readouterr().out)
    assert e["requests"] == 20 and e["cost_usd"] == 0.0
    assert e["hours_at_40_rpm"] == pytest.approx(20 / 40 / 60, abs=0.01)
    assert e["judges"] == [f"nim/{MODEL}#ordered", f"nim/{MODEL}#shuffled"]
    assert N.main(args + ["--example"]) == 0
    out = capsys.readouterr().out
    body = json.loads(out[out.index("{", out.index("as it would be sent")):])
    assert body["model"] == MODEL and body["temperature"] == 0.0
    assert body["messages"][0]["content"] == judge.SYSTEM_PROMPT  # the Claude judges' prompt
    assert "nvapi" not in out and not list(tmp_path.glob("**/progress.jsonl"))


def test_label_both_conditions_true_steps_and_shared_limiter(steps, cfg, tmp_path):
    client = JudgeNim(limiter=nj.RateLimiter(rpm=1e6, sleep=lambda _: None))
    assert _label(steps, cfg, tmp_path, client) == 0
    assert len(client.bodies) == 2 * 12 and client.limiter.throttled == 0
    assert client.requests == 2 * 12 + 1  # every chat request (and the /models check) passed the one limiter
    lab = pd.read_parquet(tmp_path / "labels.parquet")
    assert set(lab.judge) == {N.cond_judge(MODEL, "v1", c) for c in ("ordered", "shuffled")}
    st = lab[lab.step >= 0].merge(steps, on=["proof_id", "step"])
    assert len(st) == 2 * 12 * 8 and (st.msc == st.tactic.str[1:3]).all()  # mapped back to the true steps
    # the shuffled requests show random ids in a non-original order; the ordered ones show the proof as is
    shown = [[int(s) for s, _ in STEP_RE.findall(b["messages"][-1]["content"])] for b in client.bodies]
    assert sum(ids == list(range(8)) for ids in shown) == 12
    assert all(all(100 <= i < 1000 for i in ids) for ids in shown if ids != list(range(8)))
    sample = json.loads((tmp_path / "sample.json").read_text())
    assert sample["model"] == MODEL and "nvapi" not in (tmp_path / "sample.json").read_text()
    assert "nvapi" not in (tmp_path / "nim_stats.json").read_text()
    assert cc.complete(tmp_path) and "12/12" in N.status(tmp_path)


def test_resumes_and_retries_server_errors_only(steps, cfg, tmp_path):
    client = JudgeNim()
    client.script = [(503, {"error": "busy"})] * 40  # every attempt of the first requests fails
    assert _label(steps, cfg, tmp_path, client, workers=1, max_consecutive_failures=3) == 1
    done = cc.read_progress(tmp_path / "progress.jsonl")
    statuses = [rec[c]["status"] for rec in done.values() for c in ("ordered", "shuffled") if c in rec]
    assert statuses.count("server_error") >= 3 and not cc.complete(tmp_path)
    n_before = len(client.bodies)
    client.script = []
    assert _label(steps, cfg, tmp_path, client) == 0
    assert len(client.bodies) - n_before == 2 * 12 - (len(statuses) - statuses.count("server_error"))
    n_before = len(client.bodies)
    assert _label(steps, cfg, tmp_path, client) == 0 and len(client.bodies) == n_before  # nothing left to send
    with pytest.raises(nj.NimError, match="another run"):
        N.run_label(steps, tmp_path, nj.settings_for("other/model"), client=JudgeNim(models=("other/model",)),
                    cfg=cfg, n_proofs=12, echo=lambda _: None)


def test_bad_request_is_final_and_unserved_model_sends_nothing(steps, cfg, tmp_path):
    client = JudgeNim()
    client.script = [(400, {"error": "nope"})] * 4  # structured auto steps down, then gives up on this proof
    _label(steps, cfg, tmp_path / "a", client, n_proofs=2, workers=1)
    done = cc.read_progress(tmp_path / "a" / "progress.jsonl")
    assert cc.complete(tmp_path / "a")  # bad_request is an answer; --retry-failed redoes it
    issues = [rec[c]["issue"] for rec in done.values() for c in ("ordered", "shuffled") if rec[c]["issue"]]
    assert all(i["judge"].endswith(("#ordered", "#shuffled")) for i in issues)
    other = JudgeNim(models=("someone/else",))
    with pytest.raises(nj.NimError, match="not served"):
        _label(steps, cfg, tmp_path / "b", other)
    assert other.bodies == []


def test_compare_content_judge_no_change(steps, cfg, tmp_path):
    _label(steps, cfg, tmp_path / "nim", JudgeNim(content_answer))
    res = N.compare(tmp_path / "nim", steps, claude_labels(steps), n_boot=200, root=tmp_path, echo=lambda _: None)
    assert res["steps_compared"] == 12 * 8
    o, s = res["conditions"]["ordered"], res["conditions"]["shuffled"]
    assert o["ratio"] == pytest.approx(s["ratio"]) and res["ratio_difference"] == pytest.approx(0.0)
    m = res["content_matched"]
    assert m["ordered"]["matched_ratio"] == pytest.approx(m["shuffled"]["matched_ratio"])
    assert res["claude"]["consensus"]["agreement_with_shuffled"]["raw_agreement"] == 1.0
    assert set(res["claude"]) == {"claude-haiku-5-5", "claude-sonnet-5-5", "consensus"}
    assert res["rho_wp"] is None and "confound.py" in res["rho_wp_note"]
    text = (tmp_path / "nim" / "REPORT.md").read_text()
    assert text.startswith(f"# Judge-context control: nim/{MODEL}") and "Every judge-context control" in text
    assert "rho ordered" in N.status(tmp_path / "nim")


def test_compare_smoothing_judge_and_the_table_of_all_controls(steps, cfg, tmp_path):
    _label(steps, cfg, tmp_path / "nim" / "m", JudgeNim(position_answer))
    # a Claude control on disk too: it shows up in the table of all controls
    claude = tmp_path / "claude"
    claude.mkdir()
    pair = {"proofs_compared": 12, "steps_compared": 96, "ratio_difference": 0.0, "ratio_difference_ci": [0, 0],
            "conditions": {c: {"ratio": 0.7, "ratio_ci": [0.6, 0.8]} for c in ("ordered", "shuffled")},
            "step_agreement_ordered_vs_shuffled": {"kappa": 0.9}}
    (claude / "comparison.json").write_text(json.dumps(
        {"main_contrast": "production_vs_shuffled", "judges": {"consensus": {"production_vs_shuffled": pair}}}))
    res = N.compare(tmp_path / "nim" / "m", None, None, n_boot=200, root=tmp_path, echo=lambda _: None)
    o, s = res["conditions"]["ordered"], res["conditions"]["shuffled"]
    assert o["switch_rate"] == pytest.approx(1 / 7) and s["ratio"] > o["ratio"] and res["ratio_difference_ci"][0] > 0
    assert res["content_matched"] is None and "claude" not in res
    judges = [r["judge"] for r in res["all_controls"]]
    assert judges.count(f"nim/{MODEL}") == 1 and "consensus" in judges  # its own result once, not twice


def test_cli_label_compare_and_refusals(steps, tmp_path, capsys):
    steps.to_parquet(tmp_path / "steps.parquet")
    claude_labels(steps).to_parquet(tmp_path / "labels.parquet")
    data = ["--steps", str(tmp_path / "steps.parquet"), "--labels", str(tmp_path / "labels.parquet")]
    out = str(tmp_path / "run")
    assert N.main(["compare", *data, "--out", out]) == 1  # nothing labelled yet
    client = JudgeNim()
    rc = N.main(["label", *data, "--model", MODEL, "--proofs", "6", "--out", out, "--limit-proofs", "3"],
                client_factory=lambda: client, sleep=lambda _: None)
    assert rc == 1 and len(client.bodies) == 6
    assert "Sending to https://fake.example/v1: 6 chat requests" in capsys.readouterr().out
    assert N.main(["compare", *data, "--out", out, "--no-content"]) == 1  # unfinished without --partial
    assert N.main(["status", "--out", out, "--check"]) == 1
    rc = N.main(["label", *data, "--model", MODEL, "--proofs", "6", "--out", out],
                client_factory=lambda: client, sleep=lambda _: None)
    assert rc == 0 and len(client.bodies) == 12
    assert N.main(["status", "--out", out, "--check"]) == 0
    assert N.main(["compare", *data, "--out", out, "--n-boot", "100", "--controls-root", str(tmp_path)]) == 0
    assert (Path(out) / "comparison.json").exists()
    (Path(out) / "labels.parquet").unlink()
    assert N.main(["export", "--out", out]) == 0 and (Path(out) / "labels.parquet").exists()


def test_three_judges_skips_control_conditions():
    lab = pd.DataFrame({"judge": [f"nim/{MODEL}", f"nim/{MODEL}#shuffled", "claude-haiku-5-5",
                                  "claude-haiku-5-5#ordered"]})
    assert tj.nim_judges(lab) == [f"nim/{MODEL}"] and tj.claude_judges(lab) == ["claude-haiku-5-5"]
    out = str(N.default_out(MODEL))  # outside <run>/judge/nim, which three_judges reads
    assert "judge" not in out and out.startswith("results/context_control/nim")


def _script_env(tmp_path, **extra):
    env = {k: v for k, v in os.environ.items() if k not in ("NVIDIA_API_KEY", "ANTHROPIC_API_KEY")}
    env.update(PY=str(Path(os.sys.executable)), **extra)
    return env


def test_wrapper_script_refuses_without_key_and_follows_the_guard_pattern(tmp_path):
    sh = ROOT / "scripts/nim_context_control.sh"
    assert subprocess.run(["bash", "-n", str(sh)]).returncode == 0
    text = sh.read_text()
    for mode in ("estimate", "submit", "collect", "compare", "run", "--status"):
        assert mode in text
    # the memory guard exactly as scripts/thursday.sh calls it (shared lock, runner yield, NOW=1 bypass)
    for piece in ('-m markov_lean.mac_guard --hours "${HOURS:-72}"', '--resume-free-gb "${RESUME_FREE_GB:-3}"',
                  '${GUARD_LOCK+--lock "$GUARD_LOCK"}', '[ "${YIELD_TO_RUNNER:-1}" = 0 ] && echo --no-runner-yield',
                  '"${NOW:-0}" = 1'):
        assert piece in text and piece in (ROOT / "scripts/thursday.sh").read_text()
    assert "nim_context_control" not in (ROOT / "configs/mac_queue.yaml").read_text()
    r = subprocess.run(["bash", str(sh), "submit"], env=_script_env(tmp_path, NIM_MODEL=MODEL),
                       capture_output=True, text=True)
    assert r.returncode == 1 and "NVIDIA_API_KEY is not set" in r.stderr
    r = subprocess.run(["bash", str(sh), "submit"], env=_script_env(tmp_path, NVIDIA_API_KEY="nvapi-x"),
                       capture_output=True, text=True)
    assert r.returncode == 1 and "set NIM_MODEL" in r.stderr


def test_wrapper_estimate_runs_offline(steps, tmp_path):
    steps.to_parquet(tmp_path / "steps.parquet")
    r = subprocess.run(["bash", str(ROOT / "scripts/nim_context_control.sh"), "estimate"],
                       env=_script_env(tmp_path, STEPS=str(tmp_path / "steps.parquet"), PROOFS="5",
                                       LABELS=str(tmp_path / "none.parquet"),
                                       PYTHONPATH=os.pathsep.join([str(ROOT / "src"),
                                                                   os.environ.get("PYTHONPATH", "")])),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "Requests: 10" in r.stdout and "Cost: $0" in r.stdout
