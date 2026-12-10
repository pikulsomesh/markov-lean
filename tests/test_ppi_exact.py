"""Synthetic checks for the exact expert-corrected switch-rate intervals (markov_lean.ppi_exact)."""
import numpy as np
from scipy import stats

from markov_lean import ppi_exact as px


def test_single_stratum_exact_matches_clopper_pearson():
    """With all weight on one stratum the exact inversion is the Clopper-Pearson interval."""
    w, x, n = np.array([1e-9, 1 - 1e-9]), np.array([0, 3]), np.array([5, 30])
    ex = px.Exact(w, x, n, grid=11)
    lo, hi = ex.interval(tol=1e-6)
    cp = px.clopper_pearson(3, 30, 0.95)
    assert abs(lo - cp[0]) < 2e-4 and abs(hi - cp[1]) < 2e-4


def test_estimate_is_the_stratified_mean_and_intervals_nest():
    w, x, n = np.array([0.11, 0.89]), np.array([6, 1]), np.array([23, 52])
    r = px.intervals(w, x, n, grid=101)
    assert np.isclose(r["estimate"], 0.11 * 6 / 23 + 0.89 / 52)
    for m in px.METHODS:
        assert r[m][0] <= r["estimate"] <= r[m][1], m
    # Bonferroni Clopper-Pearson is the widest of the guaranteed intervals here
    cp, ex = r["clopper_pearson_bonferroni"], r["exact"]
    assert cp[1] - cp[0] >= ex[1] - ex[0] - 1e-6


def test_exact_covers_and_bootstrap_does_not_when_events_are_rare():
    w, n = np.array([0.11, 0.89]), np.array([23, 52])
    c = px.coverage(w, n, [0.26, 0.02], reps=300, seed=1, grid=51)
    assert c["exact"]["coverage"] >= 0.94
    assert c["clopper_pearson_bonferroni"]["coverage"] >= 0.95
    assert c["stratified_bootstrap"]["coverage"] < c["exact"]["coverage"]


def test_wilson_matches_formula():
    lo, hi = px.wilson(1, 52, 0.95)
    z = stats.norm.ppf(0.975)
    p = 1 / 52
    c = (p + z * z / 104) / (1 + z * z / 52)
    assert abs((lo + hi) / 2 - c) < 1e-12
