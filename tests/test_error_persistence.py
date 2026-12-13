"""Synthetic checks for the error-persistence measures and the simulation helpers (markov_lean.error_persistence)."""
from types import SimpleNamespace

import numpy as np
import pandas as pd

from markov_lean import error_persistence as ep
from markov_lean import order_sim as osim
from markov_lean.context_free import lag_pairs


def _pairs(n_proofs=1500, length=14):
    pidx = np.repeat(np.arange(n_proofs), length)
    pos = np.tile(np.arange(length), n_proofs)
    I, J, lag = lag_pairs(np.arange(len(pidx)), pidx, max_lag=10)
    pr = SimpleNamespace(P=n_proofs, pidx=pidx, I=I, J=J, lag=lag, proof=pidx[I])
    return pr, pos


def _labels_with_runs(pos, pi, eps, K=8, seed=0):
    rng = np.random.default_rng(seed)
    r = rng.integers(0, K, len(pos))                       # reference = content, no order
    if eps == 0:
        return r.copy(), r
    pool = ep.length_pool(pi, 50_000, seed=seed)
    s = osim.start_prob(pos, eps, pool)
    inrun, origin = osim.run_cover(pos, rng.random(len(pos)) < s, pool[rng.integers(0, len(pool), len(pos))])
    wrong = (r + 1 + rng.integers(0, K - 1, len(pos))) % K
    x = r.copy()
    x[inrun] = wrong[origin[inrun]]
    return x, r


def test_length_pool_has_the_geometric_mean():
    assert (ep.length_pool(0.0, 1000) == 1).all()
    for pi in (0.2, 0.5):
        assert abs(ep.length_pool(pi).mean() - 1 / (1 - pi)) < 0.03


def test_adjacent_excess_recovers_the_continuation_probability():
    pr, pos = _pairs()
    cell = np.zeros(len(pr.I), np.int64)
    ex = []
    for pi in (0.0, 0.3, 0.6):
        x, r = _labels_with_runs(pos, pi, 0.1, seed=1)
        S = ep.carry_summary(ep.carry_parts(x.astype(str), r.astype(str), pr, cell), None)
        assert abs(S["departure_share"] - 0.1) < 0.01
        q = 7 / 8                                     # a run's area is wrong for the next step's content too
        assert abs(S["carry_lag1"] - q * pi) < 0.04, (pi, S["carry_lag1"])    # a run goes on w.p. pi
        k = np.arange(3, 11)
        far = q * np.average(pi ** k, weights=14 - k)                         # same proof, lags 3..10
        assert abs(S["carry_far"] - far) < 0.03
        # the matched far rate weights proofs by their adjacent departures (as rho_wp does), so long runs
        # count more there: the excess is below pi but rises with it
        assert -0.03 < S["excess_matched"] <= q * pi + 0.03
        ex.append(S["excess_matched"])
    assert abs(ex[0]) < 0.03 and ex[0] < ex[1] < ex[2]


def test_proof_wide_errors_carry_at_every_lag_and_leave_no_excess():
    pr, pos = _pairs()
    rng = np.random.default_rng(2)
    r = rng.integers(0, 8, len(pos))
    bad = rng.random(pr.P) < 0.1                                    # a wrong home area for a whole proof
    x = np.where(bad[pr.pidx], 9, r)
    S = ep.carry_summary(ep.carry_parts(x.astype(str), r.astype(str), pr, np.zeros(len(pr.I), np.int64)),
                         np.ones((5, pr.P)))
    assert S["carry_lag1"] > 0.99 and S["carry_far_matched"] > 0.99
    assert abs(S["excess_matched"]) < 1e-9


def test_invert_interpolates_in_gamma():
    C = pd.DataFrame({"content": "argmax", "eps": 0.0, "pi": 0.0, "gamma": [0.0, 0.1, 0.2],
                      "rho_wp_all3": [1.0, 0.9, 0.8], "tau": [1.0, 0.92, 0.84], "far_switch": 0.2})
    r = ep.invert(C, 0.85).iloc[0]
    assert abs(r.gamma - 0.15) < 1e-9 and abs(r.tau - 0.88) < 1e-9
    assert ep.invert(C, 1.05).iloc[0].note == "above"
    assert ep.invert(C, 0.7).iloc[0].note == "beyond"


def test_expert_measure_weights_strata(tmp_path):
    rows = []
    for k in range(40):                                              # adjacent pairs: errors carry half the time
        err = k < 10
        same = k < 5
        rows.append(dict(unit=f"a{k}", stratum="A0", kind="adjacent", p=0.01, z=1.0, usable=True,
                         consensus_i="01" if err else "02", expert_i="02",
                         consensus_j="01" if same else "02", expert_j="02", unsure_i=0, unsure_j=0))
    for k in range(40):                                              # far pairs: errors never carry
        rows.append(dict(unit=f"f{k}", stratum="F0", kind="far", p=0.01, z=1.0, usable=True,
                         consensus_i="01" if k < 10 else "02", expert_i="02", consensus_j="02", expert_j="02",
                         unsure_i=0, unsure_j=0))
    f = tmp_path / "pairs.csv"
    pd.DataFrame(rows).to_csv(f, index=False)
    S = ep.expert_measure(f, 50, 0)
    assert abs(S["carry_lag1"] - 0.5) < 1e-9
    assert S["carry_far_matched"] == 0.0
    assert abs(S["excess_matched"] - 0.5) < 1e-9
