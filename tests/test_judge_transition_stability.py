import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("scipy")

from markov_lean import judge_transition_stability as js


def _table(n_proofs=150, seed=0):
    """Two blocks of areas (11, 12, 13 and 26, 28, 30); each proof walks inside a block and sometimes jumps."""
    rng = np.random.default_rng(seed)
    blocks = [["11", "12", "13"], ["26", "28", "30"]]
    rows = []
    for p in range(n_proofs):
        b = rng.integers(2)
        a = blocks[b][0]
        for s in range(12):
            if rng.random() < 0.3:
                if rng.random() < 0.15:
                    b = 1 - b
                a = blocks[b][rng.integers(3)]
            rows.append({"proof_id": f"x:{p}", "step": s, "n_tactics": 12, "haiku": a})
    t = pd.DataFrame(rows)
    t["sonnet"] = t["haiku"]
    flip = rng.random(len(t)) < 0.1
    t.loc[flip, "sonnet"] = "13"
    t["consensus"] = np.where(t["haiku"] == t["sonnet"], t["haiku"], "")
    t["nemotron"] = t["haiku"]                      # same labels as Haiku
    t["stepfun"] = np.where(t["proof_id"].str[2:].astype(int) < 40, t["haiku"], "")   # too few proofs
    t["glm"] = ""
    return t


def test_jsd_rows_zero_for_same_matrix_and_one_for_disjoint():
    N = np.array([[5, 3, 1], [2, 5, 4], [1, 6, 5]], float)
    assert js.jsd_rows(N, N, np.arange(3)) == pytest.approx(0.0)
    A = np.array([[0, 10, 0], [10, 0, 0], [0, 10, 0]], float)
    B = np.array([[0, 0, 10], [0, 0, 10], [10, 0, 0]], float)
    assert js.jsd_rows(A, B, np.arange(3)) == pytest.approx(1.0)


def test_identical_judges_agree_perfectly_and_pairs_are_matched():
    t = _table()
    p = js.common_set(t, "mathlib", "Haiku", "Nemotron")
    assert p.mode == "steps" and p.n == 150 and p.seq_a == p.seq_b
    r = js.pair_stats(p, n_boot=20, n_boot_cluster=5, n_split=5)
    assert r["phi_spearman"] == pytest.approx(1.0)
    assert r["dest_spearman"] == pytest.approx(1.0)
    assert r["top10_jaccard"] == pytest.approx(1.0)
    assert r["ari_k2"] == pytest.approx(1.0)
    assert r["jsd"] == pytest.approx(0.0)
    assert r["prevalence_diff"] == pytest.approx(0.0)
    assert r["coverage_a"] == pytest.approx(1.0) and r["coverage_b"] == pytest.approx(1.0)
    # the paired bootstrap resamples the same proofs for both judges, so the difference never moves
    assert r["prevalence_diff_ci"] == pytest.approx([0.0, 0.0])


def test_consensus_pairs_are_proof_matched_and_small_pairs_are_left_out():
    t = _table()
    p = js.common_set(t, "mathlib", "Claude consensus", "Haiku")
    assert p.mode == "proofs"
    assert sum(map(len, p.seq_b)) > sum(map(len, p.seq_a))     # Haiku keeps its own (more) steps
    q = js.common_set(t, "mathlib", "Claude consensus", "Nemotron")
    assert q.mode == "steps" and q.seq_a == q.seq_b
    todo, few = js.plan({"mathlib": t})
    assert {(x.a, x.b) for x in few} == {(a, "StepFun") for a in ("Claude consensus", "Haiku", "Sonnet", "Nemotron")}
    assert all(x.n >= js.MIN_COMMON for x in todo)
    assert not any("GLM" in (x.a, x.b) for x in todo + few)    # a judge with no label forms no pair


def test_short_proofs_are_dropped():
    t = _table()
    t.loc[t["proof_id"].isin([f"x:{i}" for i in range(10)]), "n_tactics"] = 7
    assert js.common_set(t, "mathlib", "Haiku", "Sonnet").n == 140
