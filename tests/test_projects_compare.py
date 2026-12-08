"""Synthetic checks for `markov_lean.projects_compare` (no real data)."""
import numpy as np
import pandas as pd
import pytest

from markov_lean import projects_compare as pc

H, S = pc.HAIKU, pc.SONNET


def _steps(rows):
    return pd.DataFrame([{"proof_id": p, "step": s, "theorem": p.split(":")[-1], "file_path": "A/B.lean",
                          "tactic": t, "state_before": f"x : T\n⊢ goal {p} {s}"} for p, s, t in rows])


def _labels(rows):
    return pd.DataFrame([{"proof_id": p, "step": s, "judge": j, "msc": m, "confidence": 0.9}
                         for p, s, j, m in rows])


def test_prepare_consensus_statement_and_nested():
    pytest.importorskip("deeptime")                 # case_study's import chain needs the package's msm extra
    st = _steps([("c:p", 0, "have h : a := by simp [foo]"), ("c:p", 1, "simp [foo]"), ("c:p", 2, "ring"),
                 ("c:p", 3, "linarith")])
    lab = _labels([("c:p", -1, H, "11"), ("c:p", -1, S, "11"),            # the statement: ignored
                   ("c:p", 0, H, "11"), ("c:p", 0, S, "11"),
                   ("c:p", 1, H, "11"), ("c:p", 1, S, "26"),              # disagreement: no consensus
                   ("c:p", 2, H, "5"), ("c:p", 2, S, "05"),               # codes padded to two digits
                   ("c:p", 3, H, "26")])                                  # one judge only
    d = pc.prepare(st, lab, denest=True)
    assert d["step"].tolist() == [1, 2, 3]                                 # step 0 is a nested parent
    assert d["consensus"].tolist() == ["", "05", ""]
    assert (d["n_tactics"] == 3).all()
    k = pc.prepare(st, lab, denest=False)
    assert k["step"].tolist() == [0, 1, 2, 3] and k["consensus"].tolist() == ["11", "", "05", ""]
    s = pc.label_stats(d)
    assert s["steps_labelled_by_both"] == 2 and s["consensus_steps"] == 1 and s["consensus_share_of_both"] == 0.5


def test_shuffle_expectation_and_proof_stats():
    assert pc.shuffle_expectation(list("AAB")) == pytest.approx(1 - 2 / 6)
    assert pc.shuffle_expectation(list("AAAA")) == 0.0
    st = pd.DataFrame({"proof_id": ["a"] * 4 + ["b"] * 3 + ["c"], "step": [0, 1, 2, 3, 0, 1, 2, 0],
                       "consensus": list("AABB") + list("CCC") + ["A"], "n_tactics": [4] * 4 + [9] * 3 + [1]})
    ps = pc.ProofStats(st, "consensus")
    assert ps.P == 2                                                       # c has one labelled step
    assert ps.r.tolist() == pytest.approx([1 / 3, 0.0])
    assert ps.has.tolist() == [1.0, 0.0]
    m = pc.switch_stats(ps, 200, 0)
    assert m["prevalence"] == 0.5 and m["switches"] == 1
    assert m["ratio"] == pytest.approx((1 / 6) / ((1 - 4 / 12) / 2))
    long = ps.subset(ps.n_tactics >= 8)
    assert long.P == 1 and long.ids.tolist() == ["b"]


def test_wilson_and_bins():
    lo, hi = pc.wilson(5, 10)
    assert lo < 0.5 < hi and 0 < lo and hi < 1
    assert pc.tactic_bin(np.array([1, 7, 8, 11, 12, 16, 31, 32, 500])).tolist() == [0, 0, 1, 1, 2, 3, 3, 4, 4]


def test_moves_and_pairs():
    st = pd.DataFrame({"proof_id": ["p"] * 5, "step": range(5), "consensus": list("ABACC"),
                       "tactic": ["t0", "t1", "t2", "t3", "t4"], "theorem": "p", "file_path": "f.lean",
                       "n_tactics": 5})
    mv = pc.moves_table(st, "consensus")
    # A->B detour (A comes back), B->A lasting (B never comes back), A->C lasting
    assert mv["kind"].tolist() == ["detour", "lasting", "lasting"]
    assert mv["tactic"].tolist() == ["t0", "t1", "t2"]
    assert mv["pair"].tolist() == ["A-B", "A-B", "A-C"]
    t = pc.pair_counts(mv).set_index("pair")
    assert t.loc["A-B", "lasting"] == 1 and t.loc["A-B", "detour"] == 1 and t.loc["A-C", "lasting"] == 1
    assert t["lasting_share"].sum() == pytest.approx(1.0)
    assert t.loc["A-C", "detour_rank"] == 0                                # never a detour


def test_pick_example_prefers_cited_lemma_and_long_proof():
    mv = pd.DataFrame({"proof_id": ["a", "b", "c"], "src_step": [0, 3, 1], "src": "11", "dst": "30",
                       "tactic": ["simp", "rw [foo_bar]", "exact h"], "theorem": ["a", "b", "c"],
                       "file_path": "f.lean", "n_tactics": [2, 20, 9]})
    prem = pd.DataFrame({"proof_id": ["a", "b", "c"], "step": [0, 3, 1],
                         "premises": [["Real"], ["Real", "Nat.foo_bar"], ["Complex.exp_add"]]})
    e = pc.pick_example(mv, prem)
    assert e["theorem"] == "c"                      # lemma-like citation, 8+ tactics, shortest of those
    e = pc.pick_example(mv.iloc[:2], prem)
    assert e["theorem"] == "b" and e["cited"][0] == "Nat.foo_bar"
    assert pc.lemma_like("Nat.floor_div_eq_div") and not pc.lemma_like("Inv.inv") and not pc.lemma_like("Real")


def test_standardised_reweights_bins():
    # two bins with different ratios; reweighting to all mass on one bin returns that bin's numbers
    seqs = [list("AB") * 2] * 20 + [list("AAAA")] * 20
    st = pd.DataFrame([{"proof_id": f"p{i:03d}", "step": j, "consensus": a, "n_tactics": 9 if i < 20 else 40}
                       for i, s in enumerate(seqs) for j, a in enumerate(s)])
    ps = pc.ProofStats(st, "consensus")
    mix = np.zeros(len(pc.TACTIC_BINS))
    mix[1] = 1.0                                     # all weight on 8-11
    s = pc.standardised(ps, mix, 100, 0)
    assert s["prevalence"] == pytest.approx(1.0)
    assert s["ratio"] == pytest.approx(1.0 / pc.shuffle_expectation(list("ABAB")))


def test_bridges_expected_rank():
    st = pd.DataFrame({"proof_id": ["pnt:a"] * 3 + ["pnt:b"] * 3, "step": [0, 1, 2] * 2,
                       "consensus": ["11", "30", "30", "26", "26", "28"], "tactic": "t", "theorem": ["a"] * 3 + ["b"] * 3,
                       "file_path": "f.lean", "n_tactics": 3})
    b = pc.bridges("pnt", st, None, None)
    e = b["expected"][0]
    assert e["pair"] == "11-30" and e["lasting"] == 1 and e["lasting_rank"] == 1
    assert b["lasting"] == 2 and b["detour"] == 0 and len(b["examples"]) == 2
