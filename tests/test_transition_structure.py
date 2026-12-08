import numpy as np
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("scipy")

from markov_lean import transition_structure as ts


def test_counts_and_shuffle_keep_areas():
    seqs = [np.array([0, 0, 1, 2]), np.array([2, 1]), np.array([1])]
    c = ts.counts(seqs, 3, lags=(2,))
    N = np.asarray(c.trans.sum(0)).reshape(3, 3)
    assert N.sum() == 4 and N[0, 0] == 1 and N[0, 1] == 1 and N[1, 2] == 1 and N[2, 1] == 1
    assert np.asarray(c.lag[2].sum(0)).sum() == 2
    rng = np.random.default_rng(0)
    for a, b in zip(seqs, ts.shuffled(seqs, rng)):
        assert sorted(a) == sorted(b)


def test_reversible_chain_has_no_order_information_beyond_mix():
    N = np.array([[50, 10], [10, 50]], float)
    out = ts.chain_stats(N)
    assert out["irreversibility"] == pytest.approx(0.0)
    assert 0 < out["MI"] < 1


def test_hodge_potential_recovers_ordering():
    phi = np.array([0.0, 0.5, 1.0])
    N = np.zeros((3, 3))
    for a in range(3):
        for b in range(3):
            if a != b:
                N[a, b] = 200 * np.exp((phi[b] - phi[a]) / 2)
    est, r2, pairs = ts.hodge_potential(N, min_pair=1)
    assert len(pairs) == 3
    assert np.argsort(est).tolist() == [0, 1, 2]
    assert r2 > 0.99


def test_partition_finds_two_blocks():
    S = np.ones((6, 6))
    S[:3, :3] = S[3:, 3:] = 30
    np.fill_diagonal(S, 0)
    lab, _ = ts.best_partition(S, ks=range(2, 4))
    assert ts.ari(lab, np.array([0, 0, 0, 1, 1, 1])) == pytest.approx(1.0)
    assert ts.modularity(S, lab) > 0.3
