"""Synthetic checks for the error-run simulation and the calibrated test (markov_lean.order_sim)."""
from types import SimpleNamespace

import numpy as np
import pandas as pd

from markov_lean import order_sim as osim


def _positions(n_proofs=400, length=12):
    return np.tile(np.arange(length), n_proofs)


def test_run_cover_runs_have_the_drawn_length_and_stop_at_proof_end():
    pos = np.array([0, 1, 2, 3, 4, 0, 1, 2])
    start = np.array([False, True, False, False, False, False, False, True])
    length = np.array([1, 3, 1, 1, 1, 1, 1, 4])
    inrun, origin = osim.run_cover(pos, start, length)
    assert list(inrun) == [False, True, True, True, False, False, False, True]
    assert list(origin[inrun]) == [1, 1, 1, 7]


def test_start_prob_hits_the_error_rate():
    pos = _positions(n_proofs=3000)
    for lens in ((1,), (1, 2, 3, 4), (4,)):
        s = osim.start_prob(pos, 0.12, lens)
        rng = np.random.default_rng(3)
        cover = osim.run_cover(pos, rng.random(len(pos)) < s, rng.choice(np.asarray(lens), len(pos)))[0].mean()
        assert abs(cover - 0.12) < 0.01


def test_error_runs_hold_one_wrong_area_and_make_neighbours_agree():
    pos = _positions()
    K = 6
    rng = np.random.default_rng(0)
    content = rng.integers(0, K, len(pos))           # no order at all
    E = SimpleNamespace(pos=pos, mix=np.full(K, 1 / K), argmax=content)
    eps = 0.15
    agree = {}
    for lens in ((1,), (4,)):
        s = osim.start_prob(pos, eps, lens)
        x, err = osim.simulate_runs(E, "argmax", eps, lens, s, seed=1)
        assert abs(err - eps) < 0.02
        wrong = x != content
        nb = (pos[1:] == pos[:-1] + 1)
        # among neighbours that are both wrong, a run gives them the same area
        both = nb & wrong[1:] & wrong[:-1]
        agree[lens] = float((x[1:][both] == x[:-1][both]).mean())
    assert agree[(4,)] > 0.9 and agree[(1,)] < 0.4


def test_calibrated_test_on_a_known_null():
    rng = np.random.default_rng(0)
    null = rng.normal(0.97, 0.01, 200)
    N = pd.DataFrame({"content": "argmax", "eps": 0.02, "runs": "1", "rep": range(200), "rho_wp_all3": null,
                      "rho_wp_headline": null, "mh_z_all3": rng.normal(-2, 1, 200),
                      "mh_p_all3": rng.random(200), "perm_p_all3": rng.random(200),
                      "far_switch": 0.18, "adj_switch": 0.11})
    E = SimpleNamespace(real={"rho_wp_all3": 0.90, "rho_wp_headline": 0.97, "mh_z_all3": -9.0})
    r = osim.calibrated_tests(E, N, {"rho_wp_all3": np.full(100, 0.90)})[0]
    assert r["rho_wp_all3_p_calibrated"] == 1 / 201
    assert r["rho_wp_headline_p_calibrated"] > 0.3
    assert abs(r["rho_wp_all3_calibrated_effect"] - 0.90 / null.mean()) < 1e-12
    assert 0.0 <= r["perm_reject_05_ci"][0] <= r["perm_reject_05"] <= r["perm_reject_05_ci"][1]


def test_inversion_interpolates_on_the_error_grid():
    A = pd.DataFrame({"content": "argmax", "runs": "1-4", "eps": [0.0, 0.1, 0.2],
                      "rho_wp_all3_mean": [1.0, 0.8, 0.6], "far_switch_mean": [0.10, 0.20, 0.30]})
    r = osim.inversion(A, real_rho=0.9, real_far=0.18)[0]
    assert abs(r["eps_for_judges_rho"] - 0.05) < 1e-12
    assert abs(r["eps_for_judges_far_switch"] - 0.08) < 1e-12
    assert abs(r["rho_at_judges_far_switch"] - 0.84) < 1e-12
    r = osim.inversion(A, real_rho=0.5, real_far=0.05)[0]
    assert r["eps_for_judges_rho"] is None and r["eps_for_judges_far_switch"] is None
