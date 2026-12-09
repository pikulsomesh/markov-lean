"""Synthetic checks for the heterogeneity-aware baselines (markov_lean.home_nulls)."""
import json

import numpy as np
import pandas as pd

from markov_lean import home_nulls as hn


def _hetero(n=300, k=5, seed=0):
    """Proofs that each draw from their own dominant area, with no memory of order."""
    rng = np.random.default_rng(seed)
    seqs, fol = [], []
    for i in range(n):
        dom = rng.integers(k)
        p = np.full(k, 0.1 / (k - 1))
        p[dom] = 0.9
        seqs.append(rng.choice(k, rng.integers(4, 15), p=p))
        fol.append("A" if dom < 2 else "B")
    return seqs, fol


def test_counts_match_a_direct_loop():
    seqs = [np.array([0, 1, 0, 0, 2, 2, 1]), np.array([3, 3]), np.array([1, 2, 1, 2, 2, 0])]
    M = hn.proof_counts(seqs, 4)
    v = hn.stats(M.sum(0), len(seqs))
    st = dict(zip(hn.STATS, v))
    sw = det = imm = 0
    for s in seqs:
        for i in range(len(s) - 1):
            if s[i] != s[i + 1]:
                sw += 1
                det += s[i] in s[i + 1:]
                imm += i + 2 < len(s) and s[i + 2] == s[i]
    assert np.isclose(st["detour_share"], det / sw)
    assert np.isclose(st["immediate_return_share"], imm / sw)
    assert np.isclose(st["share_of_proofs_that_never_switch"], 1 / 3)
    same1 = sum((s[1:] == s[:-1]).sum() for s in seqs) / sum(len(s) - 1 for s in seqs)
    assert np.isclose(st["same_area_lag_1"], same1)


def test_models_predict_normalised_distributions_and_simulate():
    seqs, fol = _hetero()
    rng = np.random.default_rng(1)
    for cls in (hn.FolderChain, hn.MixtureChains, hn.DominantArea, hn.CacheChain, hn.DominantAreaPooled):
        m = cls(5).fit(seqs, fol, groups=[i % 30 for i in range(len(seqs))])
        P = m.predict(seqs[:20], fol[:20])
        for p, s in zip(P, seqs[:20]):
            assert p.shape == (len(s) - 1, 5) and np.allclose(p.sum(1), 1) and (p > 0).all()
        sim = m.simulate(np.array([s[0] for s in seqs]), np.array([len(s) for s in seqs]), fol, rng)
        assert [len(x) for x in sim] == [len(s) for s in seqs]
        assert all(x[0] == s[0] for x, s in zip(sim, seqs))


def test_dominant_area_beats_first_order_chain_on_heterogeneous_proofs():
    seqs, fol = _hetero(600)
    tr, te = slice(0, 450), slice(450, None)
    groups = list(range(450))
    dom = hn.DominantArea(5).fit(seqs[tr], fol[tr], groups=groups)
    mix = hn.MixtureChains(5).fit(seqs[tr], fol[tr], groups=groups)
    m0 = hn.Chain(5, 1).fit(seqs[tr])
    ll = {name: m._nll(seqs[te], fol[te]) if hasattr(m, "_nll") else
          -sum(np.log(p[np.arange(len(s) - 1), s[1:]]).sum() for p, s in zip(m.predict(seqs[te]), seqs[te]))
          for name, m in (("dom", dom), ("mix", mix), ("m0", m0))}
    assert ll["dom"] < ll["m0"] and ll["mix"] < ll["m0"]
    assert mix.K > 1


def test_run_writes_report_figure_and_json(tmp_path):
    seqs, fol = _hetero(120, seed=3)
    areas = ["03", "11", "13", "26", "28"]
    rows, meta = [], []
    for i, (s, f) in enumerate(zip(seqs, fol)):
        for t, a in enumerate(s):
            rows.append({"proof_id": f"p{i:04d}", "step": t, "area": areas[a]})
        meta.append({"pid": f"p{i:04d}", "file": f"Mathlib/{f}/F{i % 12}.lean", "folder": f})
    pd.DataFrame(rows).to_parquet(tmp_path / "consensus.parquet")
    pd.DataFrame(meta).to_parquet(tmp_path / "transitions.parquet")
    out = tmp_path / "out"
    rc = hn.main(["--consensus", str(tmp_path / "consensus.parquet"), "--transitions",
                  str(tmp_path / "transitions.parquet"), "--out", str(out), "--folds", "3", "--reps", "2",
                  "--boot", "20", "--paper-figure", str(tmp_path / "fig.pdf")])
    assert rc == 0
    for f in ("REPORT.md", "summary.json", "prediction.csv", "simulation.csv", "hyperparameters.csv",
              "home_nulls.pdf", "home_nulls.png"):
        assert (out / f).exists(), f
    assert (tmp_path / "fig.pdf").exists()
    s = json.loads((out / "summary.json").read_text())
    assert s["data"]["proofs"] == 120
    pred = pd.read_csv(out / "prediction.csv")
    assert set(pred["model"]) == {hn.M0, hn.M1, hn.M2, hn.FOLDER, hn.MIX, hn.DOM, hn.CACHE, hn.DOM_POOLED}
    sim = pd.read_csv(out / "simulation.csv")
    assert {hn.OBSERVED, hn.SHUFFLE, hn.M2, hn.DOM}.issubset(set(sim["series"]))
    assert "Within-proof shuffle" in (out / "REPORT.md").read_text()
    (out / "home_nulls.pdf").unlink()
    assert hn.main(["--out", str(out), "--figure-only"]) == 0
    assert (out / "home_nulls.pdf").exists()
