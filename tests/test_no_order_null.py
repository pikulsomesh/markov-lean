"""Synthetic checks for the calibrated no-order null (markov_lean.no_order_null)."""
from types import SimpleNamespace

import numpy as np
import pandas as pd

from markov_lean import confound as cf
from markov_lean import no_order_null as nn
from markov_lean.context_free import lag_pairs


def _E(n_proofs=600, length=14, K=6, seed=0):
    """A small simulation input: iid goal-only content (no order), every pair in one similarity cell."""
    rng = np.random.default_rng(seed)
    pidx = np.repeat(np.arange(n_proofs), length)
    pos = np.tile(np.arange(length), n_proofs)
    I, J, lag = lag_pairs(np.arange(len(pidx)), pidx, max_lag=10)
    pr = SimpleNamespace(P=n_proofs, pidx=pidx, I=I, J=J, lag=lag, proof=pidx[I],
                         proof_ids=np.array([f"p{k}" for k in range(n_proofs)], dtype=object))
    Q = np.full((len(pidx), K), 1.0 / K)
    content = rng.integers(0, K, len(pidx))
    return SimpleNamespace(pr=pr, pos=pos, Q=Q, mix=np.full(K, 1.0 / K), argmax=content, target=content,
                           cells={"all3": np.zeros(len(I), np.int64)})


def test_shift_labels_copies_a_neighbour_within_the_proof_at_the_given_rate():
    pos = np.tile(np.arange(10), 2000)
    x = np.arange(len(pos))                                   # every label distinct: a copy is visible
    rng = np.random.default_rng(1)
    y = nn.shift_labels(x, pos, 0.2, 0.0, rng)
    moved = y != x
    assert abs(moved[pos < 9].mean() - 0.2) < 0.01 and not moved[pos == 9].any()
    assert (y[moved] == x[np.flatnonzero(moved) + 1]).all()   # the next step's label
    y = nn.shift_labels(x, pos, 0.0, 0.1, np.random.default_rng(2))
    moved = y != x
    assert abs(moved[pos > 0].mean() - 0.1) < 0.01 and not moved[pos == 0].any()
    assert (y[moved] == x[np.flatnonzero(moved) - 1]).all()   # the previous step's label
    assert (nn.shift_labels(x, pos, 0.0, 0.0, rng) == x).all()


def test_no_errors_and_independent_errors_leave_rho_near_one_and_runs_and_shifts_lower_it():
    E = _E()
    keep = np.isin(E.pr.proof_ids, ["p1", "p2"])[E.pr.proof]
    base = nn.replicate(E, "argmax", {"eps": 0.0, "pi": 0.0, "early": 0.0, "late": 0.0}, 0.0, 3, keep)
    assert abs(base["rho_all"] - 1) < 0.03 and base["departure_share"] == 0
    table = nn.start_table(E.pos, eps_grid=np.array([0.05, 0.2]), pi_grid=np.array([0.0, 0.5]))
    rho = {}
    for name, par in {"indep": {"eps": 0.1, "pi": 0.0, "early": 0.0, "late": 0.0},
                      "runs": {"eps": 0.1, "pi": 0.5, "early": 0.0, "late": 0.0},
                      "shift": {"eps": 0.0, "pi": 0.0, "early": 0.2, "late": 0.0}}.items():
        s = nn.interp_start(table, par["eps"], par["pi"], np.array([0.05, 0.2]), np.array([0.0, 0.5])) \
            if par["eps"] > 0 else 0.0
        v = [nn.replicate(E, "argmax", par, s, k, None)["rho_all"] for k in range(4)]
        rho[name] = float(np.mean(v))
    assert abs(rho["indep"] - 1) < 0.03
    assert rho["runs"] < 0.95 and rho["shift"] < 0.9


def test_start_table_interpolation_reaches_the_target_error_share():
    E = _E(n_proofs=800)
    eg, pg = np.array([0.04, 0.12, 0.2]), np.array([0.0, 0.3])
    table = nn.start_table(E.pos, eg, pg)
    s = nn.interp_start(table, 0.08, 0.15, eg, pg)
    r = nn.replicate(E, "argmax", {"eps": 0.08, "pi": 0.15, "early": 0.0, "late": 0.0}, s, 5, None)
    assert abs(r["error_share_realised"] - 0.08) < 0.01
    assert nn.interp_start(table, 0.5, 0.9, eg, pg) == table[-1, -1]           # clamped


def test_gap_share_and_its_bounds():
    assert abs(nn.gap_share(0.95, 0.9) - 0.5) < 1e-12
    assert np.isnan(nn.gap_share(0.95, 1.02))
    lo, hi = nn.share_interval(0.99, 0.9, 0.8, 0.95)
    assert abs(lo - 0.05) < 1e-12 and abs(hi - 2.0) < 1e-12
    assert nn.position(np.array([0.8, 0.9, 1.0, np.nan]), 0.9) == 2 / 3


def test_draw_setting_stays_inside_the_measured_ranges():
    cal = {"eps": {"lo": 0.05, "hi": 0.1, "central": 0.07}, "pi": {"lo": 0.0, "hi": 0.14, "central": 0.04},
           "shift": {"early_point": 0.05, "late_point": 0.0, "early_max": 0.2, "late_max": 0.1}}
    rng = np.random.default_rng(0)
    D = pd.DataFrame([nn.draw_setting(cal, rng) for _ in range(2000)])
    assert D.eps.between(0.05, 0.1).all() and D.pi.between(0, 0.14).all()
    assert D.early.max() <= 0.2 and D.late.max() <= 0.1 and ((D.early == 0) | (D.late == 0)).all()
    assert abs((D.early > 0).mean() - 0.5) < 0.05
    assert nn.fixed_setting(cal, "strongest") == {"eps": 0.1, "pi": 0.14, "early": 0.2, "late": 0.0}
    assert nn.fixed_setting(cal, "weakest")["pi"] == 0.0


def test_shift_point_reads_the_alignment_asymmetry():
    al = {"lag": [{"labels": "consensus", "scorer": "constants", "asym_p1_minus_m1": {"est": 0.0015}}],
          "bounds": {"consensus": {"slope_early": 0.03, "slope_late": -0.03, "early_max": 0.2, "late_max": 0.1}}}
    e, l = nn.shift_point(al)
    assert abs(e - 0.05) < 1e-12 and l == 0.0
    al["lag"][0]["asym_p1_minus_m1"]["est"] = -0.0015
    assert nn.shift_point(al) == (0.0, 0.05)


def test_matched_ratio_keep_restricts_to_the_kept_proofs():
    E = _E(n_proofs=50)
    y = np.random.default_rng(0).integers(0, 3, len(E.pos))
    keep = np.isin(E.pr.proof_ids, [f"p{k}" for k in range(10)])[E.pr.proof]
    r = nn.rho_parts(E, y, keep)
    sw = (y[E.pr.I] != y[E.pr.J]).astype(np.int8)
    m = cf.matched_ratio(sw, E.pr.lag, E.cells["all3"], E.pr.proof, E.pr.P, keep=keep)
    assert r["rho_step"] == m["ratio_wp"] and np.isfinite(r["rho_all"])
