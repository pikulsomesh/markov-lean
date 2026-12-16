"""Panel data of the area-transition figure (``fig_transitions``) on a small synthetic corpus."""
import json

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from markov_lean import fig_transitions as F  # noqa: E402
from markov_lean import transition_structure as ts  # noqa: E402

CODES = ["03", "11", "13", "26", "28", "54"]   # two blocks: algebra-like (03, 11, 13), analysis-like (26, 28, 54)


def _corpus(n: int = 300, seed: int = 1) -> ts.Corpus:
    rng = np.random.default_rng(seed)
    K = len(CODES)
    block = np.array([0, 0, 0, 1, 1, 1])
    P = np.where(block[:, None] == block[None, :], 1.0, 0.25) * rng.uniform(0.5, 1.5, (K, K))
    P += np.eye(K) * 4
    P /= P.sum(1, keepdims=True)
    seqs = []
    for _ in range(n):
        s = [rng.integers(K)]
        for _ in range(rng.integers(12, 26)):
            s.append(rng.choice(K, p=P[s[-1]]))
        seqs.append([CODES[i] for i in s])
    return ts.Corpus("synthetic", "Claude consensus", seqs, np.array([len(s) for s in seqs]))


@pytest.fixture(scope="module")
def built():
    c = _corpus()
    s = ts.structure(c, n_boot=20, n_boot_cluster=5, n_shuffle=2, seed=0, log=lambda *a: None)
    return c, s, F.panel_data(s)


def test_switch_matrix_matches_direct_count(built):
    c, s, d = built
    pos = {a: i for i, a in enumerate(d["areas"])}
    K = len(pos)
    N = np.zeros((K, K))
    for seq in c.seqs:
        for a, b in zip(seq[:-1], seq[1:]):
            N[pos[a], pos[b]] += 1
    np.fill_diagonal(N, 0)
    Q = np.asarray(d["A"]["Q"])
    assert np.allclose(np.diag(Q), 0)
    assert np.allclose(d["A"]["support_switches_out"], N.sum(1))
    assert np.allclose(Q, N / N.sum(1, keepdims=True))
    assert np.allclose(Q.sum(1), 1)
    assert d["A"]["switches_total"] == pytest.approx(N.sum())


def test_order_is_cluster_then_potential(built):
    _, s, d = built
    cl = np.asarray(d["cluster"])
    assert sorted(d["areas"]) == sorted(s.areas)
    assert (np.diff(cl) >= 0).all()
    phi = np.asarray(d["B"]["phi"])
    for g in set(cl):
        assert (np.diff(phi[cl == g]) <= 1e-12).all()
    assert d["A"]["cluster_boundaries_after_row"] == np.flatnonzero(np.diff(cl)).tolist()
    tab = s.table.set_index("area").loc[d["areas"]]
    for k in ("phi", "phi_lo", "phi_hi"):
        assert np.allclose(d["B"][k], tab[k], equal_nan=True)
    assert d["names"] == list(tab["name"])
    assert len(d["cluster_names"]) == s.k


def test_mixing_and_hub_panels(built):
    _, s, d = built
    C = d["C"]
    assert list(C["lag"]) == list(range(1, 11))
    assert C["chain"][0] == pytest.approx(C["observed"][0])    # lag 1: the chain is fitted to these moves
    for k in ("observed", "observed_lo", "observed_hi", "chain", "shuffle"):
        assert np.isfinite(C[k]).all() and ((0 <= C[k]) & (C[k] <= 1)).all()
    D = d["D"]
    assert sum(D["switch_share_percent"]) == pytest.approx(100)
    t = s.table.set_index("area")
    assert t["switch_share"].idxmax() in D["labelled"]
    assert t["betweenness"].idxmax() in D["labelled"]
    assert np.allclose(D["betweenness"], t.loc[d["areas"], "betweenness"])


def test_check_against_saved_results(built, tmp_path):
    _, s, _ = built
    s.table.to_csv(tmp_path / "areas.csv", index=False)
    pd.DataFrame(s.extra["mixing"]).to_csv(tmp_path / "mixing.csv", index=False)
    summ = {k: s.extra[k] for k in ("potential_r2", "potential_r2_ci", "pairs_in_potential")}
    (tmp_path / "summary.json").write_text(json.dumps({"structure": {"mathlib / Claude consensus": summ}}))
    diffs = F.check_against(s, tmp_path)
    assert max(diffs.values()) <= F.TOL
    bad = s.table.copy()
    bad.loc[0, "phi"] += 0.01
    bad.to_csv(tmp_path / "areas.csv", index=False)
    with pytest.raises(F.ReproductionError):
        F.check_against(s, tmp_path)


def test_draw_writes_files(built, tmp_path):
    pytest.importorskip("seaborn")
    _, _, d = built
    files = F.draw(d, tmp_path / "fig", tmp_path / "fig.png")
    assert all(f.exists() and f.stat().st_size > 0 for f in files)
    assert {f.suffix for f in files} == {".pdf", ".png"}
