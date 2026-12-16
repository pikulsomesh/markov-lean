"""Tests for the bare proof view (the leakage test of the proof view): every tactic hidden, the theorem name hidden
and the names that could cite Mathlib replaced, the prompt otherwise the proof view's.  No key, no network."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import pytest

from markov_lean import judge
from markov_lean import one_goal as G
from markov_lean import prompts as P
from markov_lean import proof_view as PV
from test_nim_context_control import JudgeNim, steps  # noqa: F401
from test_nim_judge import MODEL

TARGET_RE = re.compile(r"Target step: label step (\d+) only")
PH = PV.NAME_PLACEHOLDER


def lean_proof() -> judge.Proof:
    """A small proof with Mathlib names in its tactics, its theorem name and its goals."""
    ctx = "p : ℕ\nhp : Nat.Prime p\nh_pos : 0 < p\ninst✝ : Fact (Nat.Prime p)\n"
    st = [
        judge.Step(0, "have h2 := hp.two_le", ctx + "⊢ 2 ≤ p ∧ Nat.Prime.two_le hp = h2'", ctx + "h2 : 2 ≤ p\n⊢ 2 ≤ p"),
        judge.Step(1, "rw [Nat.succ_le_iff] at h2", ctx + "h2 : 2 ≤ p\n⊢ 2 ≤ p",
                   ctx + "h2 : 1 < p\n⊢ Finset.card (Finset.range p) = p ∧ hp.two_le = h2"),
        judge.Step(2, "simp [add_comm, Finset.card_range]",
                   ctx + "h2 : 1 < p\n⊢ Finset.card (Finset.range p) = p ∧ hp.two_le = h2 ∧ add_comm = x\n"
                         "case refine_2.intro\n⊢ (fun x_1 => x_1 + 0) p = p", "no goals"),
    ]
    return judge.Proof(proof_id="mathlib:Nat.Prime.two_le_aux", theorem="Nat.Prime.two_le_aux",
                       statement="(p : ℕ) (hp : Nat.Prime p) (h_pos : 0 < p) ⊢ 2 ≤ p ∧ Nat.Prime.two_le_aux = q",
                       steps=st, n_steps_total=3)


def test_hiding_removes_tactics_theorem_and_mathlib_names_and_keeps_locals():
    proof = lean_proof()
    v = PV.bare_target_view(proof, 1)
    assert v.target == 1 and v.theorem == PV.HIDDEN and [s.step for s in v.steps] == [0, 1, 2]
    assert all(s.tactic == PV.HIDDEN for s in v.steps)            # tactics gone
    text = "\n".join([v.statement] + [s.state_before for s in v.steps] + [v.steps[-1].state_after])
    for tac in ("have h2", "rw [", "simp [", "Nat.succ_le_iff", "Finset.card_range"):
        assert tac not in text
    assert "two_le_aux" not in text                               # theorem name gone, from the statement too
    assert "Nat.Prime.two_le" not in text and "add_comm" not in text  # Mathlib lemma names replaced
    assert f"{PH} hp" in v.steps[0].state_before                  # Nat.Prime.two_le hp -> «name» hp
    assert f"hp.{PH}" in v.steps[2].state_before                  # a lemma reached through a local: hp.«name»
    for local in ("hp : Nat.Prime p", "h_pos : 0 < p", "inst✝ : Fact (Nat.Prime p)", "h2 : 1 < p", "x_1 + 0"):
        assert local in v.steps[2].state_before                   # local names and definitions kept
    assert "Finset.card (Finset.range p)" in v.steps[2].state_before  # definitions are the goal's own content
    assert "case refine_2.intro" in v.steps[2].state_before           # case tags are not declarations
    # the plain proof view still shows all of it
    w = PV.target_view(proof, 1)
    assert w.steps[1].tactic == "rw [Nat.succ_le_iff] at h2" and "Nat.Prime.two_le hp" in w.steps[0].state_before


def test_mask_names_rules():
    local = {"h", "hx", "hp", "x", "inst✝", "inst", "h_main"}
    hide = {"mul_pos"}
    m = lambda t: PV.mask_names(t, hide, local)  # noqa: E731
    assert m("Nat.Prime.two_le hp") == f"{PH} hp"
    assert m("Finset.sum_range_succ f n") == f"{PH} f n"
    assert m("_root_.Nat.le_of_lt h") == f"{PH} h"
    assert m("mul_pos hx h") == f"{PH} hx h"                     # cited by a tactic
    assert m("hx.le ∧ hx.two_le ∧ h.1") == f"hx.le ∧ hx.{PH} ∧ h.1"
    assert m("Nat.Prime x ∧ Real.sqrt x = Finset.card s") == "Nat.Prime x ∧ Real.sqrt x = Finset.card s"
    assert m("h_main : x = x\ninst✝ : Group G") == "h_main : x = x\ninst✝ : Group G"
    assert m("{ toFun := f, map_add' := ⋯ }") == "{ toFun := f, map_add' := ⋯ }"
    assert PV.names_to_hide(judge.Proof("p", "Foo.bar_baz", "⊢ True", [], 0), set()) == {"Foo.bar_baz", "bar_baz"}
    assert PV.names_to_hide(judge.Proof("p", "Foo.card", "⊢ True", [], 0), set()) == {"Foo.card"}


def test_prompt_is_the_proof_views_with_only_the_hidden_parts_changed():
    proof = lean_proof()
    full = P.render_user_proof_view(PV.target_view(proof, 1))
    bare = P.render_user_proof_view(PV.bare_target_view(proof, 1))
    assert "Theorem: (not shown)" in bare
    assert bare.count("tactic: (not shown)") == len(proof.steps) and "Label each one" not in bare
    assert bare.rstrip().endswith("Target step: label step 1 only, and write 1 in `step`.")
    fl, bl = full.split("\n"), bare.split("\n")
    assert len(fl) == len(bl)                                     # same template, line for line
    changed = [i for i, (a, b) in enumerate(zip(fl, bl)) if a != b]
    assert changed and all("tactic: " in bl[i] or PH in bl[i] for i in changed)
    # the same system prompt and schema: one prompt version for both views
    for view in ("proof", "proof_bare"):
        assert G.prompt_for(view, "v1") == P.PROOF_VIEW_VERSION
    with pytest.raises(ValueError):
        G.prompt_for("proof_bare", "v2")
    assert G.judge_for(MODEL, P.PROOF_VIEW_VERSION, PV.BARE_CONDITION, "proof_bare", 0) == \
        f"nim/{MODEL}@pv1#proof_bare_r0"
    assert PV.view_for(PV.BARE_CONDITION) is PV.bare_target_view and PV.view_for(PV.CONDITION) is PV.target_view
    with pytest.raises(ValueError):
        PV.view_for("one_goal")


def test_plan_same_steps_as_the_proof_view(steps, cfg):  # noqa: F811
    proofs = judge.proofs_from_steps(steps.head(16), cfg.max_steps_per_proof, cfg.max_state_chars)
    pv = G.plan_units(proofs, [], view="proof")
    pb = G.plan_units(proofs, [], view="proof_bare")
    assert [k["key"].replace("|proof_view|", "|proof_bare|") for k in pv] == [k["key"] for k in pb]
    one = G.plan_units(proofs, [], view="proof_bare", repeats=(0,))
    assert len(one) == len(pb) // 2 and {u["repeat"] for u in one} == {0}
    e = G.estimate(one, {p.proof_id: p for p in proofs}, G.nj.settings_for(MODEL, P.PROOF_VIEW_VERSION), "proof_bare")
    assert ": 16 requests to send" in G.estimate_text(e) and "once" in G.estimate_text(e)


@pytest.fixture
def cfg():
    return judge.load_config(judge.DEFAULT_CONFIG)


def echo_target(user: str) -> dict:
    t = int(TARGET_RE.search(user).group(1))
    return {"step": t, "msc": "11", "confidence": 0.8}


def test_run_sends_no_tactic_and_writes_bare_judges(steps, cfg, tmp_path):  # noqa: F811
    out = tmp_path / "pb"
    client = JudgeNim(answer=echo_target)
    rc = G.run_label(steps, out, G.nj.settings_for(MODEL, P.PROOF_VIEW_VERSION), client=client, cfg=cfg,
                     labels=None, view="proof_bare", n_proofs=3, items=None, echo=lambda _: None,
                     sleep=lambda _: None, workers=3, repeats=(0,))
    assert rc == 0 and G.status(out)[1]
    users = [b["messages"][-1]["content"] for b in client.bodies]
    assert users and all("Theorem: (not shown)" in u and len(TARGET_RE.findall(u)) == 1 for u in users)
    assert not any(re.search(r"tactic: t\d\d_", u) for u in users)   # the fixture's tactics name their area
    assert {b["messages"][0]["content"] for b in client.bodies} == {P.SYSTEM_PROMPT_PROOF_VIEW}
    assert {b["temperature"] for b in client.bodies} == {0.0}
    lab = pd.read_parquet(out / "labels.parquet")
    assert set(lab["judge"]) == {f"nim/{MODEL}@pv1#proof_bare_r0"}
    sample = json.loads((out / G.SAMPLE).read_text())
    assert sample["view"] == "proof_bare" and set(sample["judges"]) == {"proof_bare_r0"}
    assert json.loads((out / "summary.json").read_text())["echo"]["echo_differs"] == 0
    assert G.default_out(MODEL, "proof_bare").name.endswith("_proof_bare")


def test_compare_entry_point_on_repository_labels(tmp_path):
    """The analysis on the names-hidden run's labels: a fake bare run that copies the one-goal labels must agree
    with them on every step and give the same rho_wp and switch share."""
    from markov_lean import annotation_matrix as AM
    from markov_lean import proof_bare_compare as C

    nh = C.NH_LABELS
    if not nh.exists() or not Path(AM.default_paths()["pilot_steps"]).exists():
        pytest.skip("repository label tables not in this checkout")
    lab = pd.read_parquet(nh)
    keep = sorted(lab["proof_id"].astype(str).unique())[:60]
    lab = lab[lab["proof_id"].astype(str).isin(keep)]
    small = tmp_path / "nh.parquet"
    lab.to_parquet(small)
    folders = {}
    for view, src in (("proof_bare", "one_goal_bare"), ("proof_view", "batched")):
        d = tmp_path / view
        d.mkdir()
        cond = "proof_bare" if view == "proof_bare" else "proof_view"
        sub = lab[lab["judge"].str.endswith("#" + src)].assign(
            judge=f"nim/{C.DEFAULT_MODEL}@pv1#{cond}_r0")
        sub.to_parquet(d / "labels.parquet")
        (d / "sample.json").write_text(json.dumps({"proof_ids": keep, "unit_keys": [], "model": "m"}))
        folders[view] = d
    res = C.run(tmp_path / "out", n_boot=50, folders=folders, nh_labels=small, log=lambda *_: None)
    assert res["partial"] == "--final not given."
    assert (tmp_path / "out" / "PARTIAL.txt").exists() and (tmp_path / "out" / "REPORT.md").exists()
    views = {r["key"]: r for r in res["views"]}
    assert set(views) == {"proof_bare", "proof_view", "batched", "one_goal"}
    assert views["proof_bare"]["seq"]["prevalence"] == views["one_goal"]["seq"]["prevalence"]
    assert views["proof_bare"]["rho_wp"]["all3"]["ratio"] == pytest.approx(views["one_goal"]["rho_wp"]["all3"]["ratio"])
    assert len(views["proof_bare"]["seq"]["prevalence_ci"]) == 2
    pairs = {(p["a"], p["b"]): p for p in res["pairs"]}
    assert pairs[("proof_bare", "one_goal")]["agreement"] == 1.0
    assert pairs[("proof_view", "batched")]["agreement"] == 1.0
    assert pairs[("proof_bare", "proof_view")]["agreement"] < 1.0
    t = pd.read_csv(tmp_path / "out" / "views.csv")
    assert {"switch_share", "switch_share_lo", "rho_wp", "rho_wp_lo"} <= set(t.columns)
