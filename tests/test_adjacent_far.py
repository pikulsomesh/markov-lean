import numpy as np

from markov_lean import adjacent_far as AF
from markov_lean.context_free import proof_bootstrap


def test_rates_are_ratios_of_sums():
    A = np.array([2.0, 1.0, 0.0])
    N = np.array([10.0, 5.0, 5.0])
    F = np.array([3.0, 1.0, 1.0])
    r = AF.rates(A, N, F)
    assert np.isclose(r["adjacent"][0], 3 / 20)
    assert np.isclose(r["far"][0], 5 / 20)
    assert np.isclose(r["rho"][0], r["adjacent"][0] / r["far"][0])


def test_contrast_decomposition_adds_up_and_finds_the_far_side():
    rng = np.random.default_rng(0)
    P = 200
    N = rng.integers(1, 8, P).astype(float)
    # whole: adjacent 0.22, far 0.26; one goal: adjacent 0.16, far 0.16 (rho falls because far rises more)
    whole = (0.22 * N, N, 0.26 * N)
    one = (0.16 * N, N, 0.16 * N)
    c = AF.contrast(whole, one, proof_bootstrap(P, 200, 0))
    assert np.isclose(c["dlog_adjacent"] + c["dlog_far"], c["dlog_rho"])
    assert np.isclose(c["dlog_rho"], np.log(c["rho_whole"]) - np.log(c["rho_one"]))
    assert c["dlog_adjacent"] > 0 > c["dlog_far"]
    assert np.isclose(c["share_adjacent"] + c["share_far"], 1.0)
    assert c["share_far"] > 1
    assert np.isclose(c["adjacent_diff"], 0.06) and np.isclose(c["far_diff"], 0.10)


def test_table_values_reads_committed_table():
    t = AF.table_values()
    if t:
        assert (0, "A") in t and (3, "C") in t
        assert all(0.5 < v < 1.5 for v in t.values())
