"""Synthetic checks for the two-call analysis (markov_lean.rerun_blocks)."""
import numpy as np

from markov_lean import rerun_blocks as rb
from markov_lean.no_order_null import shift_labels


def _sticky(n_proofs=400, K=5, run=5, seed=0):
    """Proofs made of runs of one area (geometric lengths, mean about ``run``)."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_proofs):
        L = int(rng.integers(12, 30))
        x = np.empty(L, np.int64)
        x[0] = rng.integers(K)
        for i in range(1, L):
            x[i] = x[i - 1] if rng.random() > 1 / run else (x[i - 1] + 1 + rng.integers(K - 1)) % K
        out.append(x)
    return out


def test_offset_counts_hand_example():
    b = np.array([0, 0, 1, 1])
    a = np.array([0, 0, 0, 1])               # call 1 one step late at the boundary
    opp, mat, anym = rb.offset_counts(a, b, 1)
    assert (opp, mat, anym) == (1, 1, 1)     # i=2: b[1] differs and matches; b[3] equals b[2], no opportunity


def test_boundary_counts_hand_example():
    b = np.array([0, 0, 0, 1, 1, 1])
    a = np.array([0, 0, 0, 0, 1, 1])
    C = rb.boundary_counts(a, b, K=2)
    assert C[0].tolist() == [1, 1] and C[1].tolist() == [0, 0]       # call 1 never gives the next area early
    assert C[2].tolist() == [1, 1] and C[3].tolist() == [1, 0]       # but gives the previous area at the first step
    # a lone label of call 2 is not a boundary
    assert rb.boundary_counts(np.zeros(5, int), np.array([0, 0, 1, 0, 0])).sum() == 0


def test_boundary_estimator_zero_without_shift_and_tracks_shift():
    B = _sticky()
    rng = np.random.default_rng(1)
    # call 1: call 2 with a share of labels replaced by a random area, independent of position
    A = [np.where(rng.random(len(b)) < 0.1, rng.integers(0, 5, len(b)), b) for b in B]
    none = np.zeros((0, len(A)))
    e0 = rb.boundary_estimates(rb.per_proof_boundary(A, B), none)
    assert abs(e0["relative"]["offsets_2_5"][0]) < 0.02
    A2 = [shift_labels(a, np.arange(len(a)), 0.1, 0.1, rng) for a in A]
    e1 = rb.boundary_estimates(rb.per_proof_boundary(A2, B), none)
    assert 0.12 < e1["relative"]["offsets_2_5"][0] < 0.24      # about 0.2 times the share of matching neighbours


def test_runs_closed_form_null_matches_simulation():
    rng = np.random.default_rng(2)
    n, m = 20, 6
    sims = []
    for _ in range(4000):
        z = np.zeros(n, int)
        z[rng.choice(n, m, replace=False)] = 1
        sims.append((z[1:] & z[:-1]).sum())
    R = rb.per_proof_runs([np.ones(n, int)], [np.r_[np.zeros(m, int), np.ones(n - m, int)]])
    assert R["m"][0] == m and abs(R["c_null"][0] - np.mean(sims)) < 0.1
    assert rb.run_lengths(np.array([1, 1, 0, 1, 0, 1, 1, 1])).tolist() == [2, 1, 3]


def test_blocks_detected():
    B = _sticky(seed=3)
    rng = np.random.default_rng(4)
    A = []
    for b in B:                               # call 1 relabels one stretch of three steps per proof
        a = b.copy()
        s = int(rng.integers(0, len(b) - 3))
        a[s:s + 3] = (b[s:s + 3] + 1) % 5
        A.append(a)
    W = np.zeros((0, len(A)))
    st = rb.run_stats(rb.per_proof_runs(A, B), W)
    assert st["mean_run"][0] == 3 and st["concordance_ratio"][0] > 2


def test_permuted_wrong_keeps_disagreements():
    rng = np.random.default_rng(5)
    b = np.array([0, 0, 0, 1, 1, 1, 2, 2])
    a = np.array([0, 1, 0, 1, 1, 2, 2, 2])
    y = rb.permuted_wrong(a, b, rng)
    assert (y != b).sum() == (a != b).sum()
