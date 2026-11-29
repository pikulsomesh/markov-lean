"""Fast synthetic tests for ``markov_lean.context_free`` (no data files, no API)."""
import json

import numpy as np
import pandas as pd
import pytest

from markov_lean import context_free as cf
from markov_lean.switches import Sequences

VOCAB = {"28": ["MeasureTheory.integral", "MeasureTheory.ae", "Measurable", "volume", "Lp"],
         "11": ["Nat.Prime", "ZMod", "Int.emod", "padicValNat", "Nat.gcd"],
         "54": ["TopologicalSpace", "IsOpen", "Filter.Tendsto", "nhds", "Continuous"]}
FILES = {"28": "Mathlib/MeasureTheory/Integral/X{}.lean", "11": "Mathlib/NumberTheory/X{}.lean",
         "54": "Mathlib/Topology/X{}.lean"}


def _toy(n_files=9, proofs_per_file=3, steps=10, seed=0, run=4):
    """Proofs whose goals move between areas in runs of ``run`` steps; each file has a home area."""
    rng = np.random.default_rng(seed)
    areas = list(VOCAB)
    rows, labels, prem = [], [], []
    for f in range(n_files):
        home = areas[f % 3]
        path = FILES[home].format(f)
        for p in range(proofs_per_file):
            pid = f"leandojo:f{f}p{p}"
            cur = home
            for s in range(steps):
                if s and s % run == 0:
                    cur = areas[rng.integers(3)]
                w = rng.choice(VOCAB[cur], size=3)
                hyp = " ".join(rng.choice(VOCAB[home], size=2))
                state = f"x : T\nh : {hyp}\n⊢ {w[0]} {w[1]} = {w[2]}"
                tac = ["rw", "simp", "exact", "intro", "apply"][s % 5] + f" [{w[0]}]"
                rows.append({"proof_id": pid, "step": s, "file_path": path, "tactic": tac, "state_before": state})
                for j in ("claude-haiku-5-5", "claude-sonnet-5-5"):
                    lab = cur if rng.random() > 0.1 else areas[rng.integers(3)]
                    labels.append({"proof_id": pid, "step": s, "judge": j, "msc": lab, "confidence": 0.8})
                prem.append({"proof_id": pid, "step": s, "premise": cur if s % 2 else "", "disagree": 0.0})
            for j in ("claude-haiku-5-5", "claude-sonnet-5-5"):
                labels.append({"proof_id": pid, "step": -1, "judge": j, "msc": home, "confidence": 0.8})
    return pd.DataFrame(rows), pd.DataFrame(labels), pd.DataFrame(prem)


def _seq_frame(seqs):
    return pd.DataFrame([{"proof_id": f"p{i}", "step": t, "area": a} for i, s in enumerate(seqs) for t, a in enumerate(s)])


# --------------------------------------------------------------------------- text helpers


def test_text_helpers():
    st = "x : ℕ\nh : 0 < x\n⊢ x ≠ 0\n\ny : ℕ\n⊢ Nat.Prime y"
    assert cf.target_text(st).strip() == "Nat.Prime y"
    assert cf.target_text("no goals") == "no goals"
    assert cf.n_goals(st) == 2
    assert cf.namespaces(["Nat.Prime", "Nat", "x", "Finset.sum_le"]) == {"Nat", "Finset"}
    assert "Nat.Prime" in cf.target_tokens(st) and "x" not in cf.target_tokens(st)


# --------------------------------------------------------------------------- cross-fitting


def test_folds_keep_files_whole():
    g = np.repeat(np.arange(20), 5)
    fold = cf.file_folds(g, 5, seed=0)
    assert (pd.Series(fold).groupby(g).nunique() == 1).all()
    assert set(fold) == set(range(5))


def test_crossfit_never_sees_its_own_file():
    steps, _, _ = _toy()
    X = cf.count_matrix(steps.state_before.tolist(), cf.full_tokens)
    files = pd.factorize(steps.file_path)[0]
    code = {"MeasureTheory": 0, "NumberTheory": 1, "Topology": 2}
    y = np.array([code[p.split("/")[1]] for p in steps.file_path])
    # one file gets a label no other file has: the model that labels that file never saw it
    y[files == 0] = 3
    fold = cf.file_folds(files, 3, seed=1)
    pred = cf.crossfit(X, y, fold, C=1.0)
    assert (pred >= 0).all() and not (pred[files == 0] == 3).any()
    assert (pred[files != 0] == 3).any()           # other folds' models did learn it
    ok = files != 0
    assert (pred[ok] == y[ok]).mean() > 0.45     # above chance (1/3): home-area hypotheses carry the file area


# --------------------------------------------------------------------------- switch statistics


def test_switch_summary_runs_vs_iid():
    rng = np.random.default_rng(0)
    runs = [["a"] * 5 + ["b"] * 5 for _ in range(200)]
    iid = [list(rng.choice(["a", "b"], 10)) for _ in range(400)]
    r_runs, _ = cf.switch_summary(_seq_frame(runs), n_boot=200, n_shuffle=20)
    r_iid, _ = cf.switch_summary(_seq_frame(iid), n_boot=200, n_shuffle=20)
    assert r_runs["ratio"] == pytest.approx((1 / 9) / (1 - 2 * 5 * 4 / 90))
    assert r_runs["ratio_ci"][1] < 0.5
    assert r_iid["ratio_ci"][0] < 1.0 < r_iid["ratio_ci"][1] + 0.05
    assert r_runs["has_switch"] == 1.0


def test_paired_ratio_zero_on_identical():
    _, x = cf.switch_summary(_seq_frame([["a", "a", "b", "b"], ["a", "b", "a", "b"]] * 20), n_boot=50, n_shuffle=5)
    d = cf.paired_ratio(x["per_proof"], x["per_proof"], n_boot=50)
    assert d["difference"] == 0 and d["difference_ci"] == [0.0, 0.0]


# --------------------------------------------------------------------------- attenuation


def _base_seq(n=300, L=12, K=4, seed=0):
    rng = np.random.default_rng(seed)
    return Sequences(_seq_frame([list(rng.choice(list("abcd"[:K]), L)) for _ in range(n)]))


def test_confusion_identity_and_noise():
    seq = _base_seq()
    rng = np.random.default_rng(0)
    assert (cf.apply_confusion(seq.y[None], np.eye(seq.K), rng)[0] == seq.y).all()
    C = cf.confusion(np.array([0, 0, 1, 1]), np.array([0, 1, 1, 1]), 3)
    assert np.allclose(C, [[0.5, 0.5, 0], [0, 1, 0], [0, 0, 1]])


def test_attenuation_curve_and_inversion():
    seq = _base_seq()
    K = seq.K
    C = np.full((K, K), 0.3 / (K - 1)) + np.eye(K) * (0.7 - 0.3 / (K - 1))
    curve = cf.attenuation_curve(seq, C, stays=(0.0, 0.3, 0.6, 0.9), R=4, seed=0)
    assert curve.true_ratio.is_monotonic_decreasing
    # noise pulls every ratio toward 1, and an i.i.d. truth stays near 1
    assert (curve.observed_ratio.iloc[1:] > curve.true_ratio.iloc[1:]).all()
    assert abs(curve.observed_ratio.iloc[0] - 1) < 0.05
    mid = float(curve.observed_ratio.iloc[2])
    assert cf.invert(curve, mid)["value"] == pytest.approx(curve.true_ratio.iloc[2], abs=1e-9)
    assert cf.invert(curve, 0.0)["bound"] == "upper"


def test_flip_noise_rate():
    rng = np.random.default_rng(0)
    Y = np.zeros((1, 20000), dtype=np.int64)
    out = cf.apply_flip(Y, 0.25, np.array([0.5, 0.25, 0.25]), rng)
    assert abs((out != 0).mean() - 0.25) < 0.02 and set(np.unique(out)) == {0, 1, 2}


def test_error_persistence_independent():
    seq = _base_seq(n=2000, L=10)
    rng = np.random.default_rng(1)
    pred = np.where(rng.random(seq.N) < 0.3, (seq.y + 1) % seq.K, seq.y)
    e = cf.error_persistence(seq, seq.y, pred)
    assert abs(e["p_error_after_error"] - e["p_error_after_correct"]) < 0.03


# --------------------------------------------------------------------------- smoothing


def test_smoothing_makes_sequences_more_coherent():
    seq = _base_seq()
    rng = np.random.default_rng(0)
    assert (cf.smooth(seq, seq.y, 0.0, 1, rng) == seq.y).all()
    curve = cf.smoothing_curve(seq, seq.y, halves=(1,), grid=(0.0, 0.5, 1.0), R=2)
    assert curve.ratio.iloc[0] > curve.ratio.iloc[1] > curve.ratio.iloc[2]
    need = cf.needed_s(curve, float(curve.ratio.iloc[1]))
    assert need["3"]["s"] == pytest.approx(0.5, abs=1e-6)


# --------------------------------------------------------------------------- AUROC


def test_auroc_matches_sklearn_and_within_removes_proof_offsets():
    from sklearn.metrics import roc_auc_score

    rng = np.random.default_rng(0)
    x, y = rng.normal(size=500), rng.integers(0, 2, 500)
    assert cf.auroc(x, y) == pytest.approx(roc_auc_score(y, x))
    # proofs with many switches also have larger distances, but within a proof distance says nothing
    rows = []
    for p in range(200):
        hi = p % 2
        for _ in range(10):
            rows.append({"proof_id": f"p{p}", "switch": int(rng.random() < (0.6 if hi else 0.1)),
                         **{m: rng.normal() + 2 * hi for m in cf.MEASURES}})
    t = cf.auroc_table(pd.DataFrame(rows), n_boot=100)
    r = t[t.measure == "cos_full"].iloc[0]
    assert r.auroc_pooled > 0.65 and abs(r.auroc_within - 0.5) < 0.06


# --------------------------------------------------------------------------- end to end


def test_run_end_to_end(tmp_path):
    steps, labels, prem = _toy(n_files=12, proofs_per_file=3, steps=10)
    for name, df in (("steps", steps), ("labels", labels), ("prem", prem)):
        df.to_parquet(tmp_path / f"{name}.parquet", index=False)
    out = tmp_path / "out"
    S = cf.run(tmp_path / "labels.parquet", tmp_path / "steps.parquet", tmp_path / "prem.parquet", out,
               tmp_path / "figs", n_splits=3, C=1.0, n_boot=50, seed=0, log=lambda s: None)
    assert (out / "summary.json").exists() and (out / "REPORT.md").exists()
    assert (tmp_path / "figs" / "context_free.pdf").exists()
    j = json.loads((out / "summary.json").read_text())
    sw = j["switches"]
    # goals move in runs, so a context-free classifier's sequences are coherent too
    assert sw["judge"]["ratio"] < 0.8
    assert sw["clf_judge_target@matched"]["ratio"] < 0.9
    assert j["classifier_scores"]["judge_target"]["accuracy"] > 0.6
    assert sw["clf_judge_full@matched"]["n_proofs"] == sw["judge"]["n_proofs"]
    assert j["attenuation"]["iid_through_noise"] == pytest.approx(1.0, abs=0.1)
    assert {"curve", "tactic", "premise"} <= set(j["attenuation"])
    assert j["pairs"]["n_pairs"] > 0


# --------------------------------------------------------------------------- order vs content


def test_order_excess_separates_content_from_order():
    rng = np.random.default_rng(0)
    P, L = 400, 15
    x = rng.integers(0, 4, (P, L))                       # each goal's content, independent along the proof
    smoothed = x.copy()
    for t in range(1, L):                                # a labeller that copies its previous answer half the time
        copy = rng.random(P) < 0.5
        smoothed[copy, t] = smoothed[copy, t - 1]
    pidx = np.repeat(np.arange(P), L)
    I, J, lag = cf.lag_pairs(np.arange(P * L), pidx, max_lag=6)
    assert (pidx[I] == pidx[J]).all() and lag.min() == 1 and lag.max() == 6
    xs = x.ravel()
    dist = (xs[I] != xs[J]).astype(float)                # content distance: 0 for the same content
    cell = dist.astype(np.int64)
    assert set(cf.content_cells(dist, np.zeros(len(dist)), n_full=4, n_target=1)) <= set(range(10))
    content = cf.order_excess(xs[I] == xs[J], lag, cell, pidx[I], P, n_boot=100)
    order = cf.order_excess(smoothed.ravel()[I] == smoothed.ravel()[J], lag, cell, pidx[I], P, n_boot=100)
    assert abs(content["matched_excess"]) < 1e-9
    assert order["matched_excess_ci"][0] > 0.1
    assert abs(content["matched_ratio"] - 1) < 1e-9          # content alone: adjacent and matched far pairs switch alike
    assert order["matched_ratio_ci"][1] < 0.8                # smoothing along the order: fewer adjacent switches
    assert order["matched_ratio_ci"][0] <= order["matched_ratio"] <= order["matched_ratio_ci"][1]
