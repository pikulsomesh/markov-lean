"""Tests for the Claude judge-context control. No network: a fake Message Batches client answers from the
request text, like the mock Ollama judges of test_context_control."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace as NS

import pandas as pd
import pytest

from markov_lean import claude_context_control as C
from markov_lean import context_control as cc
from markov_lean import judge
from test_context_control import make_steps

ROOT = Path(__file__).resolve().parents[1]
STEP_RE = re.compile(r"^\[step (\d+)\] tactic: (\S+)", re.M)
CID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def content_answer(user: str) -> dict:
    steps = [{"step": int(s), "msc": t[1:3], "confidence": 0.9} for s, t in STEP_RE.findall(user)]
    return {"steps": steps, "proof_msc": steps[0]["msc"], "proof_confidence": 0.9}


def position_answer(user: str) -> dict:
    ids = [int(s) for s, _ in STEP_RE.findall(user)]
    steps = [{"step": s, "msc": "11" if k < len(ids) // 2 else "26", "confidence": 0.9} for k, s in enumerate(ids)]
    return {"steps": steps, "proof_msc": "11", "proof_confidence": 0.9}


class FakeBatches:
    def __init__(self, answer=content_answer):
        self.answer = answer
        self.created: list[list[dict]] = []
        self.status = "ended"

    def create(self, requests):
        self.created.append(requests)
        return NS(id=f"msgbatch_{len(self.created)}", processing_status="in_progress")

    def retrieve(self, bid):
        return NS(id=bid, processing_status=self.status, request_counts=NS(processing=0, succeeded=1))

    def results(self, bid):
        for r in reversed(self.created[int(bid.split("_")[1]) - 1]):  # any order
            text = json.dumps(self.answer(r["params"]["messages"][0]["content"]))
            msg = NS(stop_reason="end_turn", stop_details=None, content=[NS(type="text", text=text)])
            yield NS(custom_id=r["custom_id"], result=NS(type="succeeded", message=msg))


def client(batches):
    return NS(messages=NS(batches=batches))


@pytest.fixture
def cfg():
    return judge.load_config(judge.DEFAULT_CONFIG)


@pytest.fixture
def steps():
    return make_steps(n_proofs=12, n_steps=8)


def prod_labels(steps, answer=content_answer, models=("claude-haiku-5-5", "claude-sonnet-5-5")):
    """'Production' ordered labels: the fake judge on the production requests."""
    cfg = judge.load_config(judge.DEFAULT_CONFIG)
    proofs = judge.proofs_from_steps(steps, cfg.max_steps_per_proof, cfg.max_state_chars)
    rows = []
    for p in proofs:
        for m in models:
            rows += judge.rows_from_output(answer(judge.render_user(p)),
                                           {"proof_id": p.proof_id, "judge": m, "steps": [s.step for s in p.steps]})[0]
    return judge.labels_frame(rows)


def _submit(proofs, cfg, out, fb, **kw):
    kw.setdefault("confirm_usd", 85.0)
    return C.submit_run(proofs, cfg, out, client=client(fb), echo=lambda _: None, **kw)


def test_same_sample_as_the_qwen_control(steps, cfg):
    labels = prod_labels(steps)
    ours = [p.proof_id for p in C.sample_proofs(steps, labels, cfg, n_proofs=7)]
    assert ours == [p.proof_id for p in cc.plan(steps, cfg, labels, 7, 0)] and len(ours) == 7


def test_requests_use_the_production_prompt(steps, cfg):
    proofs = C.sample_proofs(steps, None, cfg, n_proofs=4)
    reqs, man = C.build(proofs, cfg, (C.SHUFFLED, C.ORDERED))
    prod, _ = judge.build_requests(proofs, cfg)
    assert len(reqs) == 2 * 2 * 4 and len({r["custom_id"] for r in reqs}) == len(reqs)
    assert all(CID_RE.match(r["custom_id"]) for r in reqs)
    by_cid = {r["custom_id"]: r for r in reqs}
    for r in prod:  # ordered requests are the production requests, under a prefixed id
        assert by_cid["o-" + r["custom_id"]]["params"] == r["params"]
    for r in reqs:
        p, e = r["params"], man[r["custom_id"]]
        assert p["system"] == judge.SYSTEM_PROMPT and p["model"] in cfg.models
        assert e["judge"] == C.cond_judge(p["model"], e["condition"])
        if e["condition"] == C.SHUFFLED:
            proof = next(q for q in proofs if q.proof_id == e["proof_id"])
            view, back, order = cc.shuffled_view(proof, 0)  # the Qwen control's permutation
            assert p["messages"][0]["content"] == judge.render_user(view)
            assert {int(k): v for k, v in e["back"].items()} == back and e["shown_order"] == order


def test_estimate_needs_no_client(steps, cfg, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(judge, "make_client", lambda: pytest.fail("estimate must not make a client"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    steps.to_parquet(tmp_path / "steps.parquet")
    prod_labels(steps).to_parquet(tmp_path / "labels.parquet")
    args = ["estimate", "--steps", str(tmp_path / "steps.parquet"), "--labels", str(tmp_path / "labels.parquet"),
            "--proofs", "5"]
    assert C.main(args) == 0
    assert "Option A, shuffled only" in capsys.readouterr().out
    assert C.main(args + ["--json"]) == 0
    e = json.loads(capsys.readouterr().out)
    per = e["per_condition"]
    assert set(per) == {"shuffled", "ordered"} and set(per["shuffled"]) == set(cfg.models)
    assert e["options"]["shuffled_plus_ordered"] == pytest.approx(
        sum(v["dollars"] for d in per.values() for v in d.values()), abs=1e-3)
    assert e["options"]["shuffled_only"] == pytest.approx(sum(v["dollars"] for v in per["shuffled"].values()), abs=1e-3)
    assert not list(tmp_path.glob("**/batches.json"))


def test_submit_refuses_without_a_sufficient_confirmation(steps, cfg, tmp_path):
    proofs = C.sample_proofs(steps, None, cfg, n_proofs=6)
    fb = FakeBatches()
    with pytest.raises(C.NotConfirmed, match="--confirm-usd"):
        _submit(proofs, cfg, tmp_path, fb, confirm_usd=None)
    est = C.estimate(proofs, cfg)["options"]["shuffled_only"]
    with pytest.raises(C.NotConfirmed, match="below the estimate"):
        _submit(proofs, cfg, tmp_path, fb, confirm_usd=est / 2)
    cfg.max_dollars = est / 2  # the config cap holds whatever is confirmed
    with pytest.raises(judge.BudgetExceeded):
        _submit(proofs, cfg, tmp_path, fb, confirm_usd=100.0)
    assert fb.created == [] and not (tmp_path / "batches.json").exists()


def test_cli_refusal_exits_2_and_calls_nothing(steps, tmp_path):
    steps.to_parquet(tmp_path / "steps.parquet")
    prod_labels(steps).to_parquet(tmp_path / "labels.parquet")
    fb = FakeBatches()
    base = ["submit", "--steps", str(tmp_path / "steps.parquet"), "--labels", str(tmp_path / "labels.parquet"),
            "--out", str(tmp_path / "run"), "--proofs", "4"]
    assert C.main(base, client=client(fb)) == 2
    assert C.main(base + ["--confirm-usd", "0.000001"], client=client(fb)) == 2
    assert fb.created == []
    assert C.main(base + ["--dry-run"], client=client(fb)) == 0 and fb.created == []
    assert (tmp_path / "run" / "requests.jsonl").exists() and "not submitted" in C.status(tmp_path / "run")
    assert C.main(base + ["--confirm-usd", "5"], client=client(fb)) == 0 and len(fb.created) == 1


def test_submit_once_then_collect_resumes(steps, cfg, tmp_path):
    proofs = C.sample_proofs(steps, None, cfg, n_proofs=6)
    fb = FakeBatches()
    ids = _submit(proofs, cfg, tmp_path, fb, confirm_usd=1.0)
    assert ids == ["msgbatch_1"] and len(fb.created[0]) == 12  # shuffled only, two judges
    with pytest.raises(C.NotConfirmed, match="already submitted"):
        _submit(proofs, cfg, tmp_path, fb)
    assert len(fb.created) == 1
    fb.status = "in_progress"
    assert C.collect_run(tmp_path, cfg, client=client(fb), wait=False, echo=lambda _: None) == 1
    assert not (tmp_path / "labels.parquet").exists()
    fb.status = "ended"
    assert C.collect_run(tmp_path, cfg, client=client(fb), wait=True, sleep=lambda _: None, echo=lambda _: None) == 0
    lab = pd.read_parquet(tmp_path / "labels.parquet")
    assert set(lab.judge) == {C.cond_judge(m, C.SHUFFLED) for m in cfg.models}
    # true step numbers, and the content judge's labels are each step's own area
    st = lab[lab.step >= 0].merge(steps, on=["proof_id", "step"])
    assert len(st) == 2 * 6 * 8 and (st.msc == st.tactic.str[1:3]).all()
    assert "labels collected" in C.status(tmp_path)


def test_compare_content_judge_shows_no_change(steps, cfg, tmp_path):
    proofs = C.sample_proofs(steps, None, cfg, n_proofs=12)
    fb = FakeBatches(content_answer)
    _submit(proofs, cfg, tmp_path, fb, confirm_usd=1.0)
    C.collect_run(tmp_path, cfg, client=client(fb), echo=lambda _: None)
    res = C.compare(tmp_path, prod_labels(steps), steps, n_boot=200, echo=lambda _: None)
    assert res["main_contrast"] == "production_vs_shuffled" and not res["fresh_ordered"]
    for name in (*cfg.models, "consensus"):
        p = res["judges"][name]["production_vs_shuffled"]
        assert p["steps_compared"] == 12 * 8
        assert p["conditions"]["ordered"]["ratio"] == pytest.approx(p["conditions"]["shuffled"]["ratio"])
        assert p["ratio_difference"] == pytest.approx(0.0)
        m = p["content_matched"]
        assert m["ordered"]["matched_ratio"] == pytest.approx(m["shuffled"]["matched_ratio"])
        assert m["ordered"]["matched_ratio"] == pytest.approx(
            (1 - m["ordered"]["agree_adjacent_matched"]) / (1 - m["ordered"]["agree_far_matched"]))
        assert m["ordered"]["matched_ratio"] == pytest.approx(1 / m["ordered"]["switch_factor"])
    assert (tmp_path / "REPORT.md").read_text().startswith("# Judge-context control: Claude")
    assert "consensus rho ordered" in C.status(tmp_path)


def test_compare_smoothing_judge_with_fresh_ordered_rerun(steps, cfg, tmp_path):
    proofs = C.sample_proofs(steps, None, cfg, n_proofs=12)
    fb = FakeBatches(position_answer)
    _submit(proofs, cfg, tmp_path, fb, confirm_usd=2.0, with_ordered=True)
    assert len(fb.created[0]) == 2 * 2 * 12
    C.collect_run(tmp_path, cfg, client=client(fb), echo=lambda _: None)
    res = C.compare(tmp_path, prod_labels(steps, position_answer), None, n_boot=200, echo=lambda _: None)
    assert res["fresh_ordered"] and res["main_contrast"] == "ordered_vs_shuffled"
    for name in (*cfg.models, "consensus"):
        by = res["judges"][name]
        p = by["ordered_vs_shuffled"]
        assert p["conditions"]["ordered"]["switch_rate"] == pytest.approx(1 / 7)
        assert p["conditions"]["shuffled"]["ratio"] > p["conditions"]["ordered"]["ratio"]
        assert p["ratio_difference_ci"][0] > 0 and "content_matched" not in p
        retest = by["production_vs_ordered"]  # the deterministic fake reproduces itself
        assert retest["step_agreement_ordered_vs_shuffled"]["raw_agreement"] == 1.0
    assert "Run-to-run check" in (tmp_path / "REPORT.md").read_text()


def test_mac_script_and_not_in_the_queue():
    sh = ROOT / "scripts/claude_context_control.sh"
    assert subprocess.run(["bash", "-n", str(sh)]).returncode == 0
    text = sh.read_text()
    for mode in ("estimate", "submit", "collect", "compare", "--status"):
        assert mode in text
    assert "claude_context_control" not in (ROOT / "configs/mac_queue.yaml").read_text()
