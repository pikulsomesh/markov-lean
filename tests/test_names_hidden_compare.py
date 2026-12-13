"""Tests for names_hidden_compare.py helpers (agreement with a proof bootstrap, grouping, macro names)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score

from markov_lean import names_hidden_compare as N
from markov_lean.context_free import proof_bootstrap


def test_agreement_matches_sklearn_kappa():
    rng = np.random.default_rng(0)
    P, n = 40, 800
    pidx = rng.integers(0, P, n)
    a = rng.choice(["11", "26", "28", "54"], n)
    b = np.where(rng.random(n) < 0.7, a, rng.choice(["11", "26", "28", "54"], n))
    r = N.agreement_boot(a, b, pidx, proof_bootstrap(P, 200, 0))
    assert abs(r["agreement"] - (a == b).mean()) < 1e-12
    assert abs(r["kappa"] - cohen_kappa_score(a, b)) < 1e-9
    assert r["agreement_ci"][0] <= r["agreement"] <= r["agreement_ci"][1]
    assert r["n"] == n and r["proofs"] == P


def test_agreement_mask_and_empty():
    a = np.array(["11", "11", "26"]); b = np.array(["11", "26", "26"]); p = np.array([0, 0, 1])
    W = proof_bootstrap(2, 10, 0)
    r = N.agreement_boot(a, b, p, W, mask=np.array([True, False, True]))
    assert r["agreement"] == 1.0 and r["n"] == 2
    e = N.agreement_boot(a, b, p, W, mask=np.zeros(3, bool))
    assert e["n"] == 0 and np.isnan(e["agreement"])


def test_lump_pools_small_groups():
    v = pd.Series(["A"] * 30 + ["B"] * 5)
    p = pd.Series([f"a{i}" for i in range(30)] + ["b0", "b0", "b1", "b1", "b2"])
    out = N.lump(v, p, min_proofs=25)
    assert set(out[:30]) == {"A"} and set(out[30:]) == {"other"}


def test_macro_names_have_letters_only():
    assert "Two" in N._spell_digits("26") and "Six" in N._spell_digits("26")
    name = N._macro_name(N._spell_digits("home area 28 ratio"))
    assert name.isalpha()
