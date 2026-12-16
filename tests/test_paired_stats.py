import numpy as np
import pandas as pd

from markov_lean import paired_stats as ps


def _parts(rng, P, scale):
    F = rng.uniform(1, 3, P)
    A = F * scale * rng.uniform(0.8, 1.2, P)
    cF = rng.uniform(1, 3, P)
    cA = cF * rng.uniform(0.9, 1.1, P)
    return {"A": A, "F": F, "cA": cA, "cF": cF}


def test_paired_contrast_point_values_and_pairing():
    rng = np.random.default_rng(1)
    P = 300
    base, other = _parts(rng, P, 0.7), _parts(rng, P, 0.95)
    W = ps.proof_weights(P, 400, 0)
    r = ps.paired_contrast(W, base, other)
    assert np.isclose(r["ratio"], ps.ratio(base["A"], base["F"]) / ps.ratio(other["A"], other["F"]))
    assert np.isclose(r["difference"], r["rho_base"] - r["rho_other"])
    assert r["ratio_ci"][0] < r["ratio"] < r["ratio_ci"][1] < 1
    assert np.isclose(r["cal_ratio"], r["cal_base"] / r["cal_other"])
    # a context against itself: every resample gives exactly 1 and 0
    s = ps.paired_contrast(W, base, base)
    assert s["ratio_ci"] == [1.0, 1.0] and s["difference_ci"] == [0.0, 0.0]


def test_align_orders_common_proofs():
    p1 = {"proof_ids": np.array(["b", "a", "c"]), "A": np.array([1., 2., 3.]), "F": np.ones(3),
          "cA": np.ones(3), "cF": np.ones(3)}
    p2 = {"proof_ids": np.array(["a", "b"]), "A": np.array([5., 6.]), "F": np.ones(2), "cA": np.ones(2),
          "cF": np.ones(2)}
    common, al = ps.align({"x": p1, "y": p2})
    assert common == ["a", "b"]
    assert al["x"]["A"].tolist() == [2.0, 1.0] and al["y"]["A"].tolist() == [5.0, 6.0]


def test_crossing_interpolates_and_reports_none():
    xs = [0.0, 0.1, 0.2]
    assert np.isclose(ps.crossing(xs, [1.0, 0.95, 0.85], 0.90), 0.15)
    assert ps.crossing(xs, [0.89, 0.85, 0.8], 0.90) == 0.0
    assert ps.crossing(xs, [1.0, 0.98, 0.95], 0.90) is None


def test_shift_ranges_and_tasks():
    rows = []
    for sh, vals in ((0.0, (0.99, 0.96, 1.0)), (0.1, (0.92, 0.88, 0.94)), (0.2, (0.85, 0.80, 0.86))):
        for c, v in zip(("sampled", "argmax", "target"), vals):
            rows.append({"setting": "central", "shift": sh, "content": c, "rho_mean": v})
    Rg, cross = ps.shift_ranges(pd.DataFrame(rows), targets=(0.90,))
    assert Rg.lo.tolist() == [0.96, 0.88, 0.80] and Rg.hi.tolist() == [1.0, 0.94, 0.86]
    c = cross["central"]["0.900"]
    assert np.isclose(c["low_end"], 0.1 * (0.96 - 0.90) / (0.96 - 0.88))
    assert np.isclose(c["high_end"], 0.1 + 0.1 * (0.94 - 0.90) / (0.94 - 0.86))
    t = ps.shift_tasks(3, 0, shifts=(0.0, 0.05), settings=("none", "central"))
    # deterministic labellers with no errors and no shift run once
    assert len(t) == (3 + 1 + 1) + 3 * 3 + 2 * 3 * 3


def test_sweep_setting_replaces_shift():
    cal = {"eps": {"lo": 0.06, "hi": 0.18, "central": 0.1}, "pi": {"central": 0.04, "hi": 0.14, "lo": 0.0},
           "shift": {"early_point": 0.046, "late_point": 0.0, "early_max": 0.2, "late_max": 0.1}}
    s = ps.sweep_setting(cal, "central", 0.075)
    assert s == {"eps": 0.1, "pi": 0.04, "early": 0.075, "late": 0.0}
    assert ps.sweep_setting(cal, "none", 0.02) == {"eps": 0.0, "pi": 0.0, "early": 0.02, "late": 0.0}


def test_common_steps_keeps_steps_labelled_everywhere():
    a = pd.DataFrame({"proof_id": ["p", "p", "q"], "step": [0, 1, 0], "msc": ["03", "11", "26"]})
    b = pd.DataFrame({"proof_id": ["p", "p", "q"], "step": [0, 1, 0], "msc": ["03", None, "26"]})
    out = ps.common_steps({"a": a, "b": b})
    assert out["a"][["proof_id", "step"]].values.tolist() == [["p", 0], ["q", 0]]
    assert out["b"][["proof_id", "step"]].values.tolist() == [["p", 0], ["q", 0]]
