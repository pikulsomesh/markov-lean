"""Tests for the proof view of the one-goal judge (whole proof shown, one target step per request, two repeats):
the scripted NIM fake of test_nim_judge, no key, no network."""
from __future__ import annotations

import json
import re

import pandas as pd
import pytest

from markov_lean import judge
from markov_lean import one_goal as G
from markov_lean import prompts as P
from markov_lean import proof_view as PV
from test_context_control import STEP_RE
from test_nim_context_control import JudgeNim, settings, steps  # noqa: F401
from test_nim_judge import MODEL

TARGET_RE = re.compile(r"Target step: label step (\d+) only")


@pytest.fixture
def cfg():
    return judge.load_config(judge.DEFAULT_CONFIG)


def target_answer(shift: int = 0):
    """Labels the target step by its tactic and echoes its number plus ``shift`` (a judge that reads the right
    step but writes the wrong number when ``shift`` is not 0)."""
    def answer(user: str) -> dict:
        t = int(TARGET_RE.search(user).group(1))
        tactics = {int(s): tac for s, tac in STEP_RE.findall(user)}
        return {"step": t + shift, "msc": tactics[t][1:3], "confidence": 0.8}
    return answer


def neighbour_answer(user: str) -> dict:
    """Labels and echoes the step after the target (the last step labels itself): an off-by-one judge."""
    t = int(TARGET_RE.search(user).group(1))
    tactics = {int(s): tac for s, tac in STEP_RE.findall(user)}
    n = t + 1 if t + 1 in tactics else t
    return {"step": n, "msc": tactics[n][1:3], "confidence": 0.8}


def pv_settings():
    return G.nj.settings_for(MODEL, P.PROOF_VIEW_VERSION)


def run(steps, cfg, out, client, **kw):
    kw.setdefault("n_proofs", 3)
    return G.run_label(steps, out, pv_settings(), client=client, cfg=cfg, labels=None, view="proof",
                       echo=lambda _: None, sleep=lambda _: None, workers=3, **kw)


def test_prompt_drops_bookkeeping_line_and_keeps_the_rest():
    sp = P.SYSTEM_PROMPT_PROOF_VIEW
    assert P.BOOKKEEPING_LINE in judge.SYSTEM_PROMPT and "bookkeeping" not in sp.lower()
    assert "surrounding argument" not in sp and "whole proof: the area" not in sp
    assert P.TARGET_LINE in sp
    # every other line of the production prompt is unchanged
    rest = judge.SYSTEM_PROMPT.replace(" " + P.BOOKKEEPING_LINE, "").replace(P.WHOLE_PROOF_LINE, P.TARGET_LINE)
    assert sp == rest
    assert P.get(P.PROOF_VIEW_VERSION).system == sp
    sch = P.output_schema_proof_view()
    assert list(sch["properties"]) == ["step", "msc", "confidence"] and sch["required"] == ["step", "msc", "confidence"]


def test_request_shows_whole_proof_name_hidden_one_target(steps, cfg):
    proof = judge.proofs_from_steps(steps.head(8), cfg.max_steps_per_proof, cfg.max_state_chars)[0]
    v = PV.target_view(proof, proof.steps[3].step)
    text = P.render_user_proof_view(v)
    assert "Theorem: (not shown)" in text and proof.theorem not in text.split("Statement")[0].replace("(not shown)", "")
    assert proof.statement in text
    assert len(STEP_RE.findall(text)) == len(proof.steps)  # every shown step, numbered as the judges see them
    assert text.rstrip().endswith(f"label step {proof.steps[3].step} only, and write {proof.steps[3].step} in `step`.")
    assert "Label each one" not in text
    with pytest.raises(ValueError):
        P.render_user_proof_view(proof)  # no target
    with pytest.raises(ValueError):
        PV.target_view(proof, 999)


def test_parse_answer_keeps_asked_and_echoed_step(steps, cfg):
    proof = judge.proofs_from_steps(steps.head(8), cfg.max_steps_per_proof, cfg.max_state_chars)[0]
    v = PV.target_view(proof, proof.steps[2].step)
    rows, issue = PV.parse_answer({"step": proof.steps[3].step, "msc": "11", "confidence": 0.7}, v, "j")
    assert issue is None and rows[0]["step"] == rows[0]["asked_step"] == proof.steps[2].step
    assert rows[0]["echoed_step"] == proof.steps[3].step and rows[0]["shown_offset"] == 1
    rows, issue = PV.parse_answer({"step": "x", "msc": "11", "confidence": 0.7}, v, "j")
    assert issue["issue"] == "partial" and rows[0]["echoed_step"] is None
    rows, issue = PV.parse_answer({"step": 2, "msc": "zz"}, v, "j")
    assert rows == [] and issue["issue"] == "partial"


def test_plan_two_repeats_keyed_separately(steps, cfg):
    proofs = judge.proofs_from_steps(steps.head(16), cfg.max_steps_per_proof, cfg.max_state_chars)
    units = G.plan_units(proofs, [(proofs[0], proofs[0].steps[1].step)], view="proof")
    assert len(units) == 2 * 16  # the expert step is one of the sampled steps; no batched request
    assert {u["condition"] for u in units} == {PV.CONDITION}
    keys = [u["key"] for u in units]
    assert len(set(keys)) == len(keys)
    k0 = f"{proofs[0].proof_id}|proof_view|{proofs[0].steps[1].step}|r0"
    assert k0 in keys and k0.replace("|r0", "|r1") in keys
    assert keys[:2] == [k0, k0.replace("|r0", "|r1")]  # expert steps first
    e = G.estimate(units, {p.proof_id: p for p in proofs}, pv_settings(), "proof")
    assert e["requests"] == 32 and ": 32 requests to send" in G.estimate_text(e)


def test_prompt_and_view_go_together():
    assert G.prompt_for("proof", "v1") == P.PROOF_VIEW_VERSION
    with pytest.raises(ValueError):
        G.prompt_for("proof", "v2")
    with pytest.raises(ValueError):
        G.prompt_for("goal", P.PROOF_VIEW_VERSION)
    assert G.judge_for(MODEL, P.PROOF_VIEW_VERSION, PV.CONDITION, "proof", 1) == f"nim/{MODEL}@pv1#proof_view_r1"


def test_run_labels_each_step_twice_and_resumes(steps, cfg, tmp_path):
    out = tmp_path / "pv"
    assert run(steps, cfg, out, JudgeNim(answer=target_answer()), items=None, limit=7) == 1
    assert "7/" in G.status(out)[0]
    client = JudgeNim(answer=target_answer())
    assert run(steps, cfg, out, client, items=None) == 0
    assert G.status(out)[1]
    users = [b["messages"][-1]["content"] for b in client.bodies]
    assert users and all("Theorem: (not shown)" in u and len(TARGET_RE.findall(u)) == 1 for u in users)
    systems = {b["messages"][0]["content"] for b in client.bodies}
    assert systems == {P.SYSTEM_PROMPT_PROOF_VIEW}
    assert {b["temperature"] for b in client.bodies} == {0.0, PV.REPEAT_TEMPERATURE}
    lab = pd.read_parquet(out / "labels.parquet")
    assert set(lab["judge"]) == {f"nim/{MODEL}@pv1#proof_view_r0", f"nim/{MODEL}@pv1#proof_view_r1"}
    assert (lab["step"] >= 0).all()
    per = lab.groupby(["proof_id", "step"])["judge"].nunique()
    assert (per == 2).all()
    sample = json.loads((out / G.SAMPLE).read_text())
    assert sample["view"] == "proof" and sample["prompt"] == "pv1" and sample["temperature"] == 0.0
    assert set(sample["judges"]) == {"proof_view_r0", "proof_view_r1"}
    summ = json.loads((out / "summary.json").read_text())["echo"]
    assert summ["echo_differs"] == 0 and summ["repeat_agreement"] == 1.0
    assert summ["steps_with_both_repeats"] == len(per)


def test_off_by_one_is_measured(steps, cfg, tmp_path):
    out = tmp_path / "pv"
    assert run(steps, cfg, out, JudgeNim(answer=neighbour_answer), items=None, n_proofs=2) == 0
    echo = pd.read_parquet(out / "echo.parquet")
    assert list(echo.columns) == PV.ECHO_COLUMNS
    diff = echo[echo["echo_differs"]]
    assert len(diff) and (diff["echoed_step"] == diff["asked_step"] + 1).all()
    assert (diff["shown_offset"] == 1).all()
    # the off-by-one judge gives the step after's label, which is what it gave that step when asked for it
    # (except where that step is itself shifted onto the one after it)
    known = diff.dropna(subset=["echoed_step_msc"])
    assert len(known)
    same = echo[~echo["echo_differs"]]
    assert len(same) == 2 * 2  # the last shown step of each proof, twice
    summ = json.loads((out / "summary.json").read_text())["echo"]
    assert summ["echo_differs"] == len(diff) and summ["echo_off_by_one_shown"] == len(diff)
    assert summ["differs_and_matches_echoed_step_label"] == int(known["matches_echoed_step_label"].sum())


def test_repeat_settings_second_draw_is_independent():
    from markov_lean import ollama_judge as oj, proof_view as PV
    s = oj.LocalSettings(model="m")
    assert PV.repeat_settings(s, 0) is s
    r1 = PV.repeat_settings(s, 1)
    assert r1.temperature == PV.REPEAT_TEMPERATURE and r1.seed == s.seed + PV.REPEAT_SEED_OFFSET
    assert r1.model == s.model
