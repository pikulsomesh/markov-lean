"""Synthetic checks for the tree-relation no-order range (markov_lean.tree_no_order)."""
from types import SimpleNamespace

import numpy as np
import pandas as pd

from markov_lean import no_order_null as nn
from markov_lean import tree_edges as te
from markov_lean import tree_no_order as tno
from markov_lean.context_free import lag_pairs


def _setup(n_proofs=500, length=12, K=6, seed=0):
    """Chain-shaped trees (each step's parent is the previous step), iid goal-only content, one similarity cell."""
    rng = np.random.default_rng(seed)
    pidx = np.repeat(np.arange(n_proofs), length)
    pos = np.tile(np.arange(length), n_proofs)
    ii, jj, lag = lag_pairs(np.arange(len(pidx)), pidx, max_lag=10)
    content = rng.integers(0, K, len(pidx))
    E = SimpleNamespace(pr=SimpleNamespace(P=n_proofs, pidx=pidx, I=ii, J=jj, lag=lag, proof=pidx[ii]), pos=pos,
                        Q=np.full((len(pidx), K), 1.0 / K), mix=np.full(K, 1.0 / K), argmax=content, target=content)
    S = tno.Setup.__new__(tno.Setup)
    cell = np.zeros(len(ii), np.int64)
    a, f = np.flatnonzero(lag == 1), np.flatnonzero(lag >= 3)
    S.stats = {k: te.Matched(ii[a], jj[a], ii[f], jj[f], cell[a], cell[f], pidx[ii[a]], pidx[ii[f]], n_proofs)
               for k, _ in tno.STATS}
    S.P, S.y, S.E = n_proofs, content, E
    S.W = np.ones((5, n_proofs))
    return S


def _cal():
    return {"eps": {"central": 0.1, "lo": 0.06, "hi": 0.18}, "pi": {"central": 0.04, "lo": 0.0, "hi": 0.15},
            "shift": {"early_point": 0.05, "late_point": 0.0, "early_max": 0.2, "late_max": 0.1}}


def test_no_errors_give_one_and_the_strongest_setting_lowers_every_ratio():
    S = _setup()
    obs = S.observed()
    assert all(abs(v["value"] - 1) < 0.05 for v in obs.values())
    eg, pg = np.array([0.05, 0.2]), np.array([0.0, 0.2])
    table = nn.start_table(S.E.pos, eps_grid=eg, pi_grid=pg)
    tno._SET, tno._CAL, tno._TABLE = S, _cal(), table
    orig = nn.interp_start
    try:
        nn.interp_start = lambda t, e, p: orig(t, e, p, eg, pg)
        none = tno._job(("none", "argmax", 0, 1))
        strong = [tno._job(("strongest", "argmax", r, 1)) for r in range(3)]
    finally:
        nn.interp_start = orig
    assert abs(none["edge"] - 1) < 0.05 and none["eps"] == 0
    assert np.mean([r["edge"] for r in strong]) < 0.95
    assert strong[0]["early"] == _cal()["shift"]["early_max"]


def test_tasks_cell_summary_and_ranges():
    t = tno.tasks_for(4, 0)
    assert len(t) == 4 + 1 + 1 + len(tno.SETTINGS) * 3 * 4          # no errors: sampled 4 times, the others once
    rng = np.random.default_rng(0)
    rows = [{"setting": s, "content": c, "rep": r, "eps": 0.1, "pi": 0.0, "early": 0.0, "late": 0.0,
             **{k: 0.9 + 0.01 * rng.standard_normal() for k, _ in tno.STATS}}
            for s, c, r, _ in t]
    R = pd.DataFrame(rows)
    C = tno.cell_summary(R)
    assert set(C.setting) == {"none", *tno.SETTINGS}
    obs = {k: {"value": 0.5, "ci": [0.4, 0.6]} for k, _ in tno.STATS}
    rg = tno.ranges(C, obs, R)
    for k, _ in tno.STATS:
        r = rg[k]
        assert r["range"][0] <= r["drawn_span"][0] <= r["drawn_span"][1] <= r["range"][1]
        assert r["position_drawn"] == [0.0, 0.0]                    # 0.5 is below every replicate
    md = tno.markdown({"command": "x", "counts": {"labelled_steps": 1, "proofs": 1}, "reps": 4, "seed": 0,
                       "n_boot": 5, "seconds": 1.0, "calibration": _cal(), "ranges": rg,
                       "cells": C.to_dict("records"), "notes": ["n"]})
    assert "tree edges (A and B)" in md and "| central |" in md
