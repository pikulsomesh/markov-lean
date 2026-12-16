"""Fast checks of markov_lean.transfer on small hand-made sequences (no data files, no API call)."""
import numpy as np
import pytest

pytest.importorskip("scipy")
pytest.importorskip("sklearn")

from markov_lean import transfer as T  # noqa: E402


def test_models_are_distributions_and_q_has_no_stay():
    N = np.array([[10, 2, 0], [1, 5, 4], [0, 0, 0]], float)
    for M in (T.p_model(N, 1.0), T.marginal_all(N, 1.0)):
        assert np.allclose(M.sum(1), 1) and (M > 0).all()
    for M in (T.q_model(N, 1.0), T.marginal_switch(N, 1.0), T.uniform(3, True)):
        assert np.allclose(M.sum(1), 1)
        assert np.allclose(np.diag(M), 0)
    # an empty row is uniform under add-one smoothing
    assert np.allclose(T.p_model(N, 1.0)[2], 1 / 3)


def test_cell_scores_uniform_and_ties():
    K = 5
    s = T.cell_scores(T.uniform(K, False), switch=False)
    assert np.allclose(s["logloss"], np.log2(K))
    assert np.allclose(s["top1"], 1 / K) and np.allclose(s["top3"], 3 / K)
    s = T.cell_scores(T.uniform(K, True), switch=True)
    off = ~np.eye(K, dtype=bool).ravel()
    assert np.allclose(s["top1"][off], 1 / (K - 1))
    M = np.array([[0.7, 0.2, 0.1], [0.1, 0.8, 0.1], [0.3, 0.3, 0.4]])
    s = T.cell_scores(M, switch=False)
    assert s["top1"][0] == 1 and s["top1"][1] == 0
    assert s["top1"][6] == pytest.approx(0.0) and s["top3"][6] == pytest.approx(1.0)


def _chain(P, n, L, rng, areas):
    out = []
    for _ in range(n):
        a = rng.integers(len(P))
        s = [areas[a]]
        for _ in range(L - 1):
            a = rng.choice(len(P), p=P[a])
            s.append(areas[a])
        out.append(s)
    return out


def test_transfer_prefers_the_true_chain():
    rng = np.random.default_rng(0)
    areas = ["11", "26", "28", "54"]
    P = np.array([[0.7, 0.3, 0.0, 0.0], [0.0, 0.7, 0.3, 0.0], [0.0, 0.0, 0.7, 0.3], [0.3, 0.0, 0.0, 0.7]])
    other = np.full((4, 4), 0.25)
    mathlib = _chain(P, 300, 12, rng, areas)
    proj = {"a": _chain(P, 80, 12, rng, areas), "b": _chain(other, 80, 12, rng, areas),
            "c": _chain(other, 80, 12, rng, areas)}
    tr = T.Transfer(mathlib, proj, {"g": ["a", "b", "c"]}, areas)
    pred, diff = tr.run(1.0, n_boot=30, seed=0)
    g = lambda u, t, m, met: pred.query("unit == @u and task == @t and model == @m and metric == @met")["est"].iloc[0]  # noqa: E731
    # project a follows Mathlib's chain: Mathlib beats the projects that do not (LOPO) and uniform
    assert g("a", "switch", "mathlib", "logloss") < g("a", "switch", "lopo", "logloss")
    assert g("a", "switch", "mathlib", "logloss") < g("a", "switch", "uniform", "logloss")
    assert g("a", "switch", "mathlib", "top1") > 0.9
    d = diff.query("unit == 'a' and task == 'switch' and baseline == 'uniform' and metric == 'logloss'").iloc[0]
    assert d["hi"] < 0
    m = tr.moves()
    assert m["g"]["moves"] == sum(m[p]["moves"] for p in "abc")


def test_jsd_and_absent_areas():
    p = np.array([1.0, 0, 0])
    assert T.jsd(p, p) == pytest.approx(0)
    assert T.jsd(p, np.array([0, 1.0, 0])) == pytest.approx(1)
    tab, tot = T.absent_areas([["11", "26"]], {"x": [["11", "35", "26"], ["11", "26"]]})
    assert tot["x"]["moves"] == 3 and tot["x"]["moves_with_absent_area"] == 2
    assert tot["x"]["absent_areas"] == ["35"]
    assert tab["moves_touching"].sum() == 2


def test_potential_spearman_recovers_shared_order():
    rng = np.random.default_rng(1)
    areas = ["05", "11", "26", "28", "54"]
    phi = np.arange(5) / 2
    P = np.exp(phi[None, :] - phi[:, None])
    np.fill_diagonal(P, 0)
    P = 0.5 * P / P.sum(1, keepdims=True) + 0.5 * np.eye(5)
    a = _chain(P, 400, 15, rng, areas)
    b = _chain(P, 400, 15, rng, areas)
    sp, phis = T.potential_spearman(a, {"b": b}, n_boot=20, seed=0)
    assert sp.iloc[0]["spearman"] > 0.8
    assert set(phis["corpus"]) == {"mathlib", "b"}
