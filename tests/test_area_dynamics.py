import numpy as np
import pandas as pd

from markov_lean import area_dynamics as ad


def test_detour_counts_classifies_returns_and_moves():
    c = ad.detour_counts([["11", "26", "11", "11"], ["11", "26", "26"], ["28", "26", "54", "28"]])
    assert c["switches"] == 6
    assert c["immediate_return"] == 1  # 11 -> 26 -> 11
    assert c["lasting_move"] == 4  # 26 -> 11; 11 -> 26 in proof 2; 26 -> 54 and 54 -> 28 in proof 3
    assert c["detour"] == c["switches"] - c["lasting_move"]


def test_chapman_kolmogorov_matches_a_first_order_chain():
    rng = np.random.default_rng(0)
    p = np.array([[0.9, 0.1], [0.2, 0.8]])
    seqs = []
    for _ in range(3000):
        s = [int(rng.integers(2))]
        for _ in range(12):
            s.append(int(rng.choice(2, p=p[s[-1]])))
        seqs.append([str(x) for x in s])
    for r in ad.chapman_kolmogorov(seqs, lags=(2, 4)):
        assert abs(r["same_area_observed"] - r["same_area_first_order_chain"]) < 0.02


def test_chapman_kolmogorov_flags_a_home_area():
    # each proof keeps its own home area and makes one-step detours: a pooled first-order chain forgets the home
    rng = np.random.default_rng(1)
    seqs = []
    for _ in range(2000):
        home = str(rng.integers(5))
        seqs.append([str(rng.integers(5)) if rng.random() < 0.2 else home for _ in range(12)])
    r = ad.chapman_kolmogorov(seqs, lags=(6,))[0]
    assert r["same_area_observed"] > r["same_area_first_order_chain"] + 0.1


def test_return_hazard_and_transitions():
    seqs = [["11", "26", "11"], ["11", "26", "26", "26"]]
    h = ad.return_hazard(seqs)
    assert h["1"]["n"] == 2 and h["1"]["p"] == 0.5
    areas = pd.DataFrame({"proof_id": ["a"] * 3, "step": [0, 1, 2], "area": ["11", "26", "11"]})
    steps = pd.DataFrame({"proof_id": ["a"] * 3, "step": [0, 1, 2], "file_path": ["Mathlib/X/Y.lean"] * 3,
                          "tactic": ["intro h", "exact foo", "rfl"], "state_before": ["", "", ""]})
    t = ad.transitions(areas, steps)
    assert t["sw"].tolist() == [1, 1]
    assert t["is_return"].tolist() == [False, True]
    assert t["folder"].iloc[0] == "X"
