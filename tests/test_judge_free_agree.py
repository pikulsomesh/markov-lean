"""Tests for judge_free_agree on small synthetic proofs (no data files, no API)."""
import numpy as np
import pandas as pd

from markov_lean import judge_free_agree as J
from markov_lean.confound import build_matrices
from markov_lean.headline_checks import HAIKU, SONNET, PairSet, boot_weights


def _data(n_proofs=60, length=10, seed=0):
    rng = np.random.default_rng(seed)
    steps, labels, consts = [], [], []
    words = ["Finset.sum", "Real.exp", "Filter.Tendsto", "Nat.Prime", "Matrix.det", "MeasureTheory.Measure"]
    for p in range(n_proofs):
        area = rng.choice(["11", "26", "28"])
        for s in range(length):
            if rng.random() < 0.2:
                area = rng.choice(["11", "26", "28"])
            state = f"x : ℕ\n⊢ {rng.choice(words)} x = {rng.choice(words)} {s}"
            steps.append(dict(proof_id=f"p{p}", step=s, file_path="Mathlib/A/B.lean", tactic="simp", state_before=state))
            for j in (HAIKU, SONNET):
                code = area if rng.random() < 0.9 else rng.choice(["11", "26", "28"])
                labels.append(dict(proof_id=f"p{p}", step=s, judge=j, msc=code, confidence=0.8))
            c = area if rng.random() < 0.7 else rng.choice(["11", "26", "28"])
            consts.append(dict(proof_id=f"p{p}", step=s, const_main=None if rng.random() < 0.1 else c,
                               const_target=c, top_share=rng.random()))
    return pd.DataFrame(steps), pd.DataFrame(labels), pd.DataFrame(consts)


def test_kinds_partition_switches_and_decomposition_adds_up(tmp_path):
    st, lab, con = _data()
    lab.to_parquet(tmp_path / "l.parquet")
    con.to_parquet(tmp_path / "c.parquet")
    st = st.sort_values(["proof_id", "step"]).reset_index(drop=True)
    from markov_lean.headline_checks import label_column, paired_labels
    p = st[["proof_id", "step"]].merge(paired_labels(tmp_path / "l.parquet"), on=["proof_id", "step"], how="left")
    cons = J.nones(label_column(p, "consensus", None))
    k = J.constant_labels(st, tmp_path / "c.parquet")
    M = build_matrices(st, log=lambda *a: None)
    ps = PairSet(st, cons, M, 10)
    K = J.pair_kinds(ps, cons, k)
    total = sum(K[x].astype(int) for x in J.KINDS)
    assert np.array_equal(total, K["csw"].astype(int))          # every switch has exactly one kind
    W = boot_weights(ps.P, 50, 0)
    D = J.decomposition(ps, K, W)
    parts = sum(D[x]["adjacent"] for x in J.KINDS)
    assert np.isclose(parts, D["all"]["adjacent"])
    far = sum(D[x]["matched_far"] for x in J.KINDS)
    assert np.isclose(far, D["all"]["matched_far"])
    shares = sum(D[x]["share_of_deficit"]["value"] for x in J.KINDS)
    assert np.isclose(shares, 1.0)
    C = J.confirmation(ps, K, W)
    assert 0 <= C["confirm_same"]["value"] <= C["confirm_any"]["value"] <= 1


def test_sequence_stats_counts_prevalence():
    st = pd.DataFrame({"proof_id": ["a"] * 3 + ["b"] * 3, "step": [0, 1, 2] * 2})
    lab = pd.Series(["11", "11", "26", "28", "28", "28"], dtype=object)
    W = boot_weights(2, 10, 0)
    s = J.sequence_stats(st, lab, np.array(["a", "b"]), W)
    assert s["prevalence"] == 0.5 and np.isclose(s["switch_rate"], 0.25)
