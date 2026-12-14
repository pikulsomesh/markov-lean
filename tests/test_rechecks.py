"""Fast synthetic checks of markov_lean.rechecks (no repository data needed)."""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from markov_lean import rechecks as R


def test_p_none_matches_enumeration():
    for n, s, k in [(5, 2, 2), (6, 0, 3), (4, 4, 1), (7, 3, 4), (3, 1, 0), (5, 3, 3)]:
        hit = 0
        combos = list(itertools.combinations(range(n), k))
        for c in combos:
            hit += not any(x < s for x in c)
        assert np.isclose(R.p_none(n, s, k), hit / len(combos))


def test_p_none_symmetric():
    n = np.array([10, 12, 8])
    s = np.array([2, 5, 3])
    k = np.array([4, 1, 3])
    assert np.allclose(R.p_none(n, s, k), R.p_none(n, k, s))


def test_chance_part_matches_monte_carlo():
    rng = np.random.default_rng(1)
    rows = []
    for p in range(300):
        m = int(rng.integers(2, 15))
        for _ in range(m):
            known = rng.random() < 0.9
            rows.append({"proof_id": f"p{p:03d}", "csw": rng.random() < 0.15,
                         "known_main": known, "ksw_main": known and rng.random() < 0.1,
                         "known_target": known, "ksw_target": known and rng.random() < 0.2})
    mv = pd.DataFrame(rows)
    universe = np.sort(mv.proof_id.unique())
    out = R.chance_part(mv, universe, n_boot=50, n_perm=400, seed=0, log=lambda *a: None)
    for var in ("main", "target"):
        r = out[var]
        assert abs(r["chance"] - r["chance_mc_mean"]) < 0.01
        assert np.isclose(r["excess"], r["observed"] - r["chance"])
        assert r["excess_ci"][0] <= r["excess"] <= r["excess_ci"][1]


def test_chance_part_independent_placement_has_no_excess():
    # constants switches drawn independently of judge switches: excess should be near 0 on average
    rng = np.random.default_rng(3)
    rows = []
    for p in range(3000):
        for _ in range(8):
            rows.append({"proof_id": f"p{p:04d}", "csw": rng.random() < 0.15, "known_main": True,
                         "ksw_main": rng.random() < 0.1, "known_target": True, "ksw_target": rng.random() < 0.1})
    mv = pd.DataFrame(rows)
    out = R.chance_part(mv, np.sort(mv.proof_id.unique()), n_boot=100, n_perm=5, seed=0, log=lambda *a: None)
    assert abs(out["main"]["excess"]) < 0.015


def test_clopper_pearson_and_wilson_bracket():
    lo, hi = R.clopper_pearson(34, 61)
    assert lo < 34 / 61 < hi
    assert R.clopper_pearson(0, 10)[0] == 0.0 and R.clopper_pearson(10, 10)[1] == 1.0
    wl, wh = R.wilson(34, 61)
    assert wl < 34 / 61 < wh


def test_accuracy_part(tmp_path):
    rows = []
    for i in range(40):
        stay = i < 30
        rows.append({"judge": "claude", "item": f"e{i}", "proof_id": f"p{i // 2}", "step": i,
                     "stratum": "A0" if stay else "A1", "expert": "26", "unsure": "0",
                     "pred": "26" if (stay or i % 2) else "28"})
        rows.append({**rows[-1], "judge": "step_one_goal", "pred": "26"})
    rows.append({"judge": "claude", "item": "x", "proof_id": "q", "step": 0, "stratum": "A1", "expert": None,
                 "unsure": "0", "pred": "26"})
    f = tmp_path / "pred.csv"
    pd.DataFrame(rows).to_csv(f, index=False)
    out = R.accuracy_part(str(f), n_boot=100, seed=0)
    assert out["claude"]["stay"]["n"] == 30 and out["claude"]["stay"]["accuracy"] == 1.0
    assert out["claude"]["switch"]["n"] == 10 and out["claude"]["switch"]["accuracy"] == 0.5
    assert np.isclose(out["claude"]["stay_minus_switch"]["value"], 0.5)
    assert out["step_one_goal"]["switch"]["accuracy"] == 1.0


def test_contrast_paired():
    W = np.ones((5, 3))
    A1, F1 = np.array([1.0, 2, 3]), np.array([2.0, 2, 2])
    A0, F0 = np.array([1.0, 1, 1]), np.array([2.0, 2, 2])
    c = R.contrast(W, (A1, F1), (A0, F0))
    assert np.isclose(c["value"], 1.0 - 0.5)
    assert np.allclose(c["ci"], [0.5, 0.5])
