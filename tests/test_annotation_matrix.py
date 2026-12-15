"""Tests for annotation_matrix.py: registry, sequence metrics, macro agreement, gold scores, family votes,
pooling over projects and the classifier's calibration helpers (synthetic data, no repository inputs)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from markov_lean import annotation_matrix as AM
from markov_lean.context_free import crossfit, proof_bootstrap


def test_registry_and_spec(tmp_path):
    AM.REGISTRY.clear()
    AM.default_registry()
    assert {"haiku/A", "sonnet/A", "consensus/A", "step/B", "step/C", "expert/B"} <= set(AM.REGISTRY)
    assert set(ls.context for ls in AM.REGISTRY.values()) <= set(AM.CONTEXTS)
    assert AM.REGISTRY["consensus/A"].parents == ("haiku/A", "sonnet/A")
    f = tmp_path / "lab.parquet"
    pd.DataFrame({"proof_id": ["p", "p", "p", "q"], "step": [-1, 0, 1, 0], "judge": ["j#x", "j#x", "j#x", "k"],
                  "msc": ["11", "11", "26", "05"], "confidence": 0.9}).to_parquet(f)
    ls = AM.add_from_spec(f"nemo/B={f}::j#x::Nemotron::B")
    assert AM.REGISTRY["nemo/B"] is ls and ls.context == "B"
    d = ls.load({})
    assert list(d["area"]) == ["11", "26"] and list(d["step"]) == [0, 1]   # statement row (step -1) dropped
    assert AM.judge_rows(tmp_path / "missing.parquet", "j") is None
    with pytest.raises(SystemExit):
        AM.add_from_spec("bad=only::three::parts")
    AM.REGISTRY.clear()


def test_seq_arrays_and_stats():
    proof = np.array(["a"] * 4 + ["b"] * 3 + ["c"])
    area = np.array(["11", "11", "26", "11", "05", "05", "05", "11"])
    a = AM.seq_arrays(proof, area)
    assert list(a["ids"]) == ["a", "b"]                         # c has one labelled step
    assert list(a["L"]) == [4, 3] and list(a["sw"]) == [2, 0] and list(a["off"]) == [1, 0]
    assert a["e"][0] == pytest.approx(1 - (3 * 2) / (4 * 3))   # shuffle expectation of 11, 11, 26, 11
    s = AM.seq_stats(a, None)
    assert s["prevalence"][0] == 0.5
    assert s["switch_micro"][0] == pytest.approx(2 / 5)
    assert s["switch_macro"][0] == pytest.approx((2 / 3 + 0) / 2)
    assert s["raw_macro"][0] == pytest.approx(((2 / 3 + 0) / 2) / ((0.5 + 0) / 2))
    assert s["off_micro"][0] == pytest.approx(1 / 7)
    summ = AM.seq_summary(a, 50, 0)
    assert summ["proofs"] == 2 and len(summ["prevalence_ci"]) == 2


def test_class_f1_symmetric_and_perfect():
    rng = np.random.default_rng(1)
    a = rng.choice(["11", "26", "28"], 300)
    b = np.where(rng.random(300) < 0.8, a, rng.choice(["11", "26", "28"], 300))
    p = rng.integers(0, 30, 300)
    W = proof_bootstrap(30, 100, 0)
    r1, r2 = AM.class_f1_boot(a, b, p, W), AM.class_f1_boot(b, a, p, W)
    assert r1["macro_f1"] == pytest.approx(r2["macro_f1"])
    from sklearn.metrics import f1_score
    assert r1["macro_f1"] == pytest.approx(f1_score(a, b, average="macro"))
    assert AM.class_f1_boot(a, a, p, W)["macro_f1"] == 1.0


def test_gold_scores_abstain_and_stratified_weights():
    gold = np.array(["11", "11", "26", "26", "05"])
    pred = np.array(["11", "26", "26", None, "05"], dtype=object)
    W = AM.stratified_weights(gold, 200, 0)
    # every draw keeps each class's size
    for g in np.unique(gold):
        assert np.all(W[:, gold == g].sum(1) == (gold == g).sum())
    r = AM.gold_scores(gold, pred, W)
    assert r["coverage"] == pytest.approx(0.8)
    assert r["accuracy"] == pytest.approx(3 / 4)                 # on the covered items
    assert r["balanced_accuracy"] == pytest.approx((1 / 2 + 1 / 1 + 1) / 3)


def test_plurality_credit_ties():
    P = np.array([["11", "11", "26"], ["11", "26", None], ["05", "05", "05"]], dtype=object)
    gold = np.array(["11", "26", "11"], dtype=object)
    c, t = AM.plurality_credit(P, gold)
    assert list(c) == [1.0, 0.5, 0.0] and list(t) == [False, True, False]


def test_lofo_gold(tmp_path):
    rng = np.random.default_rng(0)
    n = 60
    gold = rng.choice(["11", "26", "54"], n)
    cols = {"claude-haiku-5-5": 0.9, "claude-sonnet-5-5": 0.9, "nim/z-ai/glm-5.3-flash": 0.8,
            "nim/mistralai/mistral-large-4-1t-a52b": 0.7}
    d = {"proof_id": [f"x{i}" for i in range(n)], "gold": gold}
    for j, acc in cols.items():
        d[j] = np.where(rng.random(n) < acc, gold, "05")
    f = tmp_path / "pred.csv"
    pd.DataFrame(d).to_csv(f, index=False)
    t = AM.lofo_gold(f, 100, 0)
    assert list(t["dropped"]) == ["none", "Claude", "GLM", "Mistral"]
    assert list(t["judges"]) == [4, 2, 3, 3]
    assert t["plurality_accuracy"].between(0, 1).all()
    assert np.isnan(t.loc[0, "accuracy_change"]) and np.isfinite(t.loc[1, "accuracy_change"])


def test_pooled_matches_single_project():
    rng = np.random.default_rng(2)

    def part(name, P):
        L = rng.integers(2, 10, P).astype(float)
        sw = np.minimum(rng.integers(0, 3, P), L - 1).astype(float)
        a = {"ids": np.arange(P), "L": L, "sw": sw, "e": rng.uniform(0.2, 0.6, P), "off": np.zeros(P),
             "r": sw / (L - 1), "has": (sw > 0).astype(float)}
        A, F = rng.uniform(0, 2, P), rng.uniform(0.5, 2, P)
        return {"project": name, "consensus": {"arrays": a, "rho": {"all3": {"_A": A, "_F": F}}}}

    p1, p2 = part("x", 40), part("y", 25)
    one = AM.pooled([p1], "consensus", 100, 0)
    a = p1["consensus"]["arrays"]
    assert one["prevalence"] == pytest.approx(a["has"].mean())
    assert one["raw_ratio"] == pytest.approx(a["r"].sum() / a["e"].sum())
    assert one["rho_wp"] == pytest.approx(p1["consensus"]["rho"]["all3"]["_A"].sum()
                                          / p1["consensus"]["rho"]["all3"]["_F"].sum())
    both = AM.pooled([p1, p2], "consensus", 100, 0)
    assert both["proofs"] == 65
    lo, hi = both["rho_wp_ci"]
    assert lo <= both["rho_wp"] <= hi


def test_temperature_and_reliability():
    rng = np.random.default_rng(3)
    n, K = 2000, 4
    y = rng.integers(0, K, n)
    S = rng.normal(0, 1, (n, K))
    S[np.arange(n), y] += 1.5                                   # informative scores
    T = AM.fit_temperature(S, y)
    assert 0.1 < T < 10
    P = AM.softmax(S, T)
    assert np.allclose(P.sum(1), 1)
    fold = rng.integers(0, 3, n)
    Pm, temps = AM.crossfit_probs(S, y, fold)
    assert set(temps) == {"0", "1", "2"} and np.allclose(Pm.sum(1), 1)
    tab, ece = AM.reliability(Pm.max(1), (Pm.argmax(1) == y).astype(float))
    assert 0 <= ece < 0.1 and tab["steps"].sum() == n
    # a perfectly calibrated toy: confidence equals accuracy in each bin -> ECE 0
    conf = np.repeat([0.25, 0.75], 4)
    corr = np.array([1, 0, 0, 0, 1, 1, 1, 0], float)
    assert AM.reliability(conf, corr)[1] == pytest.approx(0.0)
    sc = AM.classifier_scores(y, Pm, rng.integers(0, 50, n), 50, 0)
    assert sc["accuracy"] == pytest.approx((Pm.argmax(1) == y).mean())
    assert sc["ece"] == pytest.approx(ece)


def test_crossfit_scores_argmax_is_crossfit():
    rng = np.random.default_rng(4)
    n, V = 240, 30
    y = rng.integers(0, 3, n)
    X = rng.poisson(0.3, (n, V)).astype(float)
    X[np.arange(n), y] += 3                                      # class tokens
    X = sparse.csr_matrix(X)
    y[::7] = -1                                                  # unlabelled rows are never trained on
    fold = rng.integers(0, 4, n)
    pred = crossfit(X, y, fold, seed=0)
    rows = np.flatnonzero(y >= 0)
    S = AM.crossfit_scores(X, y, fold, seed=0, n_jobs=1, rows=rows)
    assert S.shape == (len(rows), 3)
    assert np.array_equal(S.argmax(1), pred[rows])


def test_folder_groups():
    f = pd.Series(["Analysis"] * 50 + ["Data"] * 45 + ["Logic"] * 2 + ["other"] * 3)
    g = AM.folder_groups(f, np.ones(len(f), bool), min_share=0.03)
    assert set(g) == {"Analysis", "Data", "smaller folders"}


def test_jsonable_drops_private_and_nan():
    out = AM._jsonable({"a": np.float64(np.nan), "_x": 1, "b": [np.int64(2)], "c": pd.DataFrame({"z": [1]})})
    assert out == {"a": None, "b": [2], "c": [{"z": 1}]}
