"""Small synthetic checks for headline_checks, reviewer_checks and case_checks (no data, no API)."""
import numpy as np
import pandas as pd

from markov_lean.case_checks import Proofs
from markov_lean.headline_checks import boot_weights, wp
from markov_lean.reviewer_checks import switch_flags


def test_wp_ratio_of_switch_shares_in_matched_strata():
    # one proof, one cell: adjacent pairs switch 1 of 4, far pairs 2 of 4 -> ratio 0.5
    sw = np.array([1, 0, 0, 0, 1, 1, 0, 0], bool)
    adj = np.array([1, 1, 1, 1, 0, 0, 0, 0], bool)
    r = wp(sw, adj, ~adj, np.zeros(8, int), np.zeros(8, int), 1)
    assert abs(r["ratio"] - 0.5) < 1e-12
    # a stratum with adjacent pairs and no far pair is not matched
    sw2 = np.r_[sw, [True, True]]
    adj2 = np.r_[adj, [True, True]]
    r2 = wp(sw2, adj2, ~adj2, np.r_[np.zeros(8, int), [1, 1]], np.zeros(10, int), 1)
    assert abs(r2["ratio"] - 0.5) < 1e-12


def test_cluster_bootstrap_weights_whole_clusters():
    W = boot_weights(4, 50, 0, np.array([0, 0, 1, 1]))
    assert W.shape == (50, 4)
    assert np.all(W[:, 0] == W[:, 1]) and np.all(W[:, 2] == W[:, 3])
    assert np.allclose(W.sum(1) / 2, 2)


def test_switch_flags_min_run():
    # proof 0: A A B A (new run B lasts 1 step); proof 1: A B B (new run lasts 2)
    y = np.array([0, 0, 1, 0, 0, 1, 1])
    pidx = np.array([0, 0, 0, 0, 1, 1, 1])
    assert switch_flags(y, pidx, 2).tolist() == [True, True]
    assert switch_flags(y, pidx, 2, min_new_run=2).tolist() == [False, True]


def test_case_ratio_one_for_independent_and_lower_for_runs():
    rng = np.random.default_rng(0)
    rows = []
    for i in range(400):
        lab = rng.integers(0, 3, 12)
        rows += [{"proof_id": f"x:{i}", "step": s, "msc": str(v)} for s, v in enumerate(lab)]
    iid = Proofs(pd.DataFrame(rows))
    assert abs(iid.ratio()[0] - 1) < 0.05
    runs = Proofs(pd.DataFrame([{"proof_id": f"y:{i}", "step": s, "msc": "a" if s < 6 else "b"}
                                for i in range(50) for s in range(12)]))
    assert runs.ratio()[0] < 0.25
