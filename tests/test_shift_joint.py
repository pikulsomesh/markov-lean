"""Synthetic checks for the joint reading of the off-by-one share (markov_lean.shift_joint)."""
import numpy as np
import pandas as pd

from markov_lean import shift_joint as sj
from markov_lean.no_order_null import shift_labels


def _sticky(n_proofs=300, K=5, run=5, seed=0):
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


def test_classify_hand_examples():
    # call 1 one step late at a boundary both calls otherwise agree on
    assert sj.classify(np.array([0, 0, 0, 1, 1]), np.array([0, 0, 1, 1, 1])).tolist() == ["", "", "displaced", "", ""]
    # one call alone departs from two agreeing neighbours of one area
    assert sj.classify(np.array([0, 0, 0]), np.array([0, 1, 0])).tolist() == ["", "lone_flip", ""]
    # a single step whose labels are not its neighbours' areas
    assert sj.classify(np.array([0, 1, 2]), np.array([0, 3, 2])).tolist() == ["", "other_single", ""]
    # runs of two or more, and a single step at a proof's end
    assert sj.classify(np.array([0, 1, 1, 0]), np.array([0, 2, 2, 1])).tolist() == ["", "block", "block", "block"]
    assert sj.classify(np.array([1, 0, 0]), np.array([0, 0, 0])).tolist() == ["other_single", "", ""]


def test_composition_shares_sum_to_one():
    B = _sticky(50)
    rng = np.random.default_rng(1)
    A = [np.where(rng.random(len(b)) < 0.15, rng.integers(0, 5, len(b)), b) for b in B]
    C = sj.composition_counts(A, B)
    comp = sj.composition(C, np.zeros((0, len(A))))
    assert abs(sum(comp[t]["share_of_disagreements"][0] for t in sj.TYPES) - 1) < 1e-12
    assert comp["disagreements"] == sum(int((a != b).sum()) for a, b in zip(A, B))


def test_displaced_estimate_is_zero_without_shifts_and_runs_high_with_them():
    truth = _sticky(600, seed=2)
    rng = np.random.default_rng(3)
    none = np.zeros((0, len(truth)))
    for s in (0.0, 0.08):
        A = [shift_labels(t, np.arange(len(t)), s / 2, s / 2, rng) for t in truth]
        B = [shift_labels(t, np.arange(len(t)), s / 2, s / 2, rng) for t in truth]
        est = sj.displaced_shift(A, B, sj.composition_counts(A, B), none, draws=4, seed=0)["per_call"][0]
        # the response to added shifts flattens as the share grows, so the estimate runs high, never low
        assert s - 0.01 < est < 1.6 * s + 0.01


def test_consensus_keeps_shifts_only_where_both_judges_make_them():
    truth = _sticky(400, seed=4)
    rng = np.random.default_rng(5)
    rows = []
    for p, t in enumerate(truth):
        cols = {}
        for c in ("h1", "h2", "s1", "s2"):
            cols[c] = shift_labels(t, np.arange(len(t)), 0.05, 0.05, rng)   # every call shifts on its own
        for i in range(len(t)):
            rows.append({"proof_id": f"p{p:03d}", "step": i, **{c: int(v[i]) for c, v in cols.items()}})
    df = sj.consensus_columns(pd.DataFrame(rows))
    both = df.c1.notna() & df.c2.notna()
    assert (df.c1[both] != df.c2[both]).mean() < 0.01           # the consensus barely changes between runs
    ids = sorted(df.proof_id.unique())
    S = sj.survival_counts(df, ids).sum(0)
    assert S[2] > 0 and S[3] / S[2] < 0.2                       # Haiku's displaced boundaries mostly drop out


def test_timing_weight_peaks_at_the_matching_shift():
    asym = {"est": 0.0015, "lo": -0.0035, "hi": 0.0065}
    b = {"slope_early": 0.03, "slope_late": -0.03}
    early = np.array([0.0, 0.05, 0.2])
    w = sj.timing_weight(early, np.zeros(3), asym, b)
    assert w.argmax() == 1 and w[1] > w[2]


def test_summarise_and_grid():
    D = pd.DataFrame({"s": np.linspace(0, 0.2, 201), "eps": 0.1, "pi": 0.05})
    D["trace"] = 1 - 1.0 * D["s"]
    obs = {"value": 0.9, "ci": [0.88, 0.92]}
    r = sj.summarise(D, (D.s <= 0.05).astype(float), obs, np.random.default_rng(0))
    assert r["shift"][2] <= 0.05 and r["trace"][0] >= 0.95
    assert r["share_at_or_below_obs"] == 0 and r["gap"][1][0] > 0
    assert sj.summarise(D, np.zeros(len(D)), obs, np.random.default_rng(0)) == {"effective_n": 0.0}
    g = pd.DataFrame({"setting": "central", "shift": [0.0, 0.1], "lo": [0.96, 0.86], "hi": [0.99, 0.89]})
    lo, hi = sj.grid_at(g, "central", 0.05)
    assert abs(lo - 0.91) < 1e-12 and abs(hi - 0.94) < 1e-12
