"""Tests for the one-goal judge: the scripted NIM fake of test_nim_judge, no key, no network."""
from __future__ import annotations

import json

import pandas as pd
import pytest

from markov_lean import judge
from markov_lean import one_goal as G
from test_nim_context_control import JudgeNim, claude_labels, content_answer, position_answer, settings, steps  # noqa: F401
from test_nim_judge import MODEL


@pytest.fixture
def cfg():
    return judge.load_config(judge.DEFAULT_CONFIG)


def items_file(tmp_path, pairs):
    p = tmp_path / "items.json"
    p.write_text(json.dumps({"items": [{"item": f"e{i:03d}", "proof_id": pid, "step": s}
                                       for i, (pid, s) in enumerate(pairs)]}))
    return p


def run(steps, cfg, out, client, **kw):
    kw.setdefault("n_proofs", 4)
    return G.run_label(steps, out, settings(), client=client, cfg=cfg, labels=None, echo=lambda _: None,
                       sleep=lambda _: None, workers=3, **kw)


def test_goal_view_hides_neighbours():
    st = judge.Step(step=7, tactic="simp", state_before="⊢ a", state_after="⊢ b")
    p = G.goal_view("T", "S", st)
    assert [s.step for s in p.steps] == [1] and p.steps[0].state_after == G.HIDDEN and p.n_steps_total == 1
    assert (p.theorem, p.statement) == ("T", "S")
    bare = G.goal_view("T", "S", st, view="goal")
    assert bare.theorem == G.HIDDEN and bare.statement == G.HIDDEN
    text = judge.render_user(p)
    assert "⊢ b" not in text and "[step 1]" in text and "[step 7]" not in text


def test_run_labels_both_conditions_and_resumes(steps, cfg, tmp_path):
    items = items_file(tmp_path, [("mathlib:P11", 2), ("mathlib:P11", 5)])
    out = tmp_path / "og"
    client = JudgeNim(answer=position_answer)
    assert run(steps, cfg, out, client, items=items, limit=5) == 1
    msg, done = G.status(out)
    assert not done and "5/" in msg
    assert run(steps, cfg, out, JudgeNim(answer=position_answer), items=items) == 0
    assert G.status(out)[1]
    lab = pd.read_parquet(out / "labels.parquet")
    bat = lab[lab["judge"].str.endswith("#batched")]
    one = lab[lab["judge"].str.endswith("#one_goal")]
    assert len(bat) and len(one)
    # a one-goal request has one step, so a position judge labels it "26" whatever it is; in a batch it smooths
    assert set(one["msc"]) == {"26"} and set(bat["msc"]) >= {"11", "26"}
    assert (one["step"] >= 0).all()  # proof-level answers of one-goal requests are not kept
    # expert items are asked first, with their true step numbers
    assert {("mathlib:P11", 2), ("mathlib:P11", 5)} <= set(zip(one["proof_id"], one["step"]))
    sample = json.loads((out / G.SAMPLE).read_text())
    assert sample["judges"]["one_goal"] == f"nim/{MODEL}#one_goal"


def test_one_goal_requests_carry_one_step(steps, cfg, tmp_path):
    client = JudgeNim(answer=content_answer)
    assert run(steps, cfg, tmp_path / "og", client, items=None, n_proofs=2) == 0
    users = [b["messages"][-1]["content"] for b in client.bodies]
    one = [u for u in users if u.count("[step ") == 1]
    assert one and all("[step 1]" in u and "(not shown)" in u for u in one)
    lab = pd.read_parquet(tmp_path / "og" / "labels.parquet")
    a = lab.pivot_table(index=["proof_id", "step"], columns="judge", values="msc", aggfunc="first").dropna()
    assert len(a) and (a.iloc[:, 0] == a.iloc[:, 1]).all()  # a content judge agrees with itself


def test_estimate_counts_requests(steps, cfg, tmp_path):
    proofs = judge.proofs_from_steps(steps.head(16), 48, 1500)
    units = G.plan_units(proofs, [(proofs[0], proofs[0].steps[1].step)])
    assert len(units) == 2 + 16  # 2 batched + 16 one-goal; the expert step is one of them
    e = G.estimate(units, {p.proof_id: p for p in proofs}, settings(), "statement")
    assert e["requests"] == 18 and e["cost_usd"] == 0.0
    assert "18 requests" in G.estimate_text(e)


def test_todo_resends_answers_from_a_degraded_model():
    units = [{"key": k} for k in "abcd"]

    def ans(status, detail=""):
        return {"answer": {"status": status, "issue": {"detail": detail}}}

    done = {
        "a": ans("ok"),
        "b": ans("bad_request", "Function id 'x': DEGRADED function cannot be invoked"),
        "c": ans("bad_request", "prompt too long"),
        "d": ans("bad_request", "HTTP 404: stepfun-ai/step-5-preview is listed but not served for chat on this endpoint"),
    }
    units.append({"key": "e"})
    assert [u["key"] for u in G.todo(units, done)] == ["b", "d", "e"]
    assert [u["key"] for u in G.todo(units, done, retry_failed=True)] == ["b", "c", "d", "e"]
