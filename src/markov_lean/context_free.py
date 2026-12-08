"""Context-free controls for area coherence: is the judges' run structure in the goals?

``python -m markov_lean.context_free --labels ... --steps ... --premise ... --out ...``

The API judges label every step of a proof in one request and are told to give bookkeeping goals
"the area of the surrounding argument". Their consensus step labels switch area 0.115 times per
move, against 0.162 when each proof's own labels are shuffled (ratio 0.71). A reviewer can say the
runs come from the judge reading the whole proof, not from the goals. This module runs four
controls that need no API call and no judge in the loop at prediction time.

1. **Context-free classifier.** A linear model (``LinearSVC`` on TF-IDF over the Lean identifier
   tokens of ``featurize.lean_tokens``) predicts each step's area from that step's goal state
   alone: the whole ``state_before`` (``full``) or only the text after its last ``⊢``
   (``target``). Predictions are cross-fitted with ``GroupKFold`` over Mathlib *files*, so no
   prediction comes from a model that saw the step's file (and so its proof). Targets:

   * ``judge``: the judges' consensus step labels (the classifier learns the judges' labelling
     function, but applies it to one goal at a time);
   * ``file``: the MSC area of the theorem's Mathlib file (``configs/premise_msc.yaml``, glue
     folders on, as in ``step_embed``), which involves no judge at all;
   * ``tactic`` (negative control): the head tactic of the step (15 most common, rest
     ``other``), a per-step label that is observed exactly and flickers, so the gap between its
     true and predicted ratios measures how much coherence a per-step text classifier adds just
     because consecutive goal states share text;
   * ``file_perm`` (negative control): file areas permuted at random among files, a proof-constant
     label with no relation to content.

   The switch test (``switch_rate``, its exact within-proof shuffle expectation, their ratio, and
   ``has_switch``, all with bootstrap CIs over proofs; ``has_switch`` cannot move under a
   within-proof shuffle, so it has no null) runs on three step
   sets: ``matched`` (exactly the consensus-labelled steps, so lengths and gaps match the judges'
   sequences), ``judged`` (every step a judge labelled) and ``all`` (every tactic step).

2. **Attenuation.** Independent per-step errors push any ratio toward 1. Synthetic sequences with
   known coherence (lengths and per-proof area mix of the judges' sequences; each step keeps the
   previous area with probability ``stay``, else draws from the proof's mix) are passed through the
   classifier's measured confusion matrix. The curve ``true ratio -> observed ratio`` gives a
   de-attenuated ratio for the classifier, valid if its errors were independent along a proof; the
   tactic control measures how far from independent they are. The same machinery asks whether the
   premise labels' noise explains why they sit near ratio 1.

3. **Do judge switches track the goals?** For consecutive consensus-labelled steps: cosine
   distance between the TF-IDF vectors of the two states (full and target), Jaccard distance of
   their identifier sets, whether the tactics in between cite a namespace not in the first state,
   new namespaces in the second state, and a change in the number of goals. Switch and non-switch
   moves are compared by AUROC, pooled and within proof (switch and non-switch moves of the same
   proof only), with bootstrap CIs over proofs.

4. **Smoothing.** How much neighbourhood-majority smoothing (each label replaced by the majority of
   a window around it with probability ``s``) would turn the classifier's sequences into ones as
   coherent as the judges'.
5. **Order vs content.** For pairs of labelled steps of one proof, agreement of adjacent pairs minus
   agreement of far pairs (3+ labelled positions apart), raw and after reweighting the far pairs to
   the adjacent pairs' distribution of content distance (cosine of full state x cosine of target).
   A labeller that reads only each goal keeps only the excess the distance cells fail to capture
   (measured by the context-free classifiers); one that smooths along the order it reads keeps more.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``pairs_auroc.csv``,
``attenuation_curve.csv``, ``smoothing_curve.csv``, ``order_content_curve.csv``, ``context_free.{pdf,png}``; with
``--save-predictions`` also ``predictions.parquet`` (large, not for the repo). The figure is also
written to ``--figures/context_free.pdf``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import sparse

from .bridges import judge_areas, read_table, tactic_name
from .featurize import lean_tokens
from .switches import KEY, Sequences, expected_shuffle_rate, per_proof_stats, simulate_shuffle

DEFAULT_LABELS = "data/pilot3/judge_labels.parquet"
DEFAULT_STEPS = "data/pilot3/sample_steps.parquet"
DEFAULT_PREMISE = "results/premise-switches/all_proofs/labels.parquet"
DEFAULT_OUT = "results/review2/context_free"
DEFAULT_FIGURES = "paper/figures"
VIEWS = ("full", "target")
TARGETS = ("judge", "file", "tactic", "file_perm")
STEP_SETS = ("matched", "judged", "all")
N_TACTICS = 15
STAY_GRID = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
SMOOTH_GRID = tuple(np.round(np.linspace(0, 1, 21), 2))
EPS_GRID = (0.0, 0.05, 0.1, 0.15, 0.2, 0.24, 0.3, 0.4, 0.5, 0.6, 0.7)
MEASURES = {
    "cos_full": "cosine distance, TF-IDF of the whole state",
    "cos_target": "cosine distance, TF-IDF of the target",
    "jaccard": "Jaccard distance of identifier sets",
    "new_ns_tactic": "tactics in between cite a namespace absent from the first state",
    "new_ns_state": "namespaces in the second state absent from the first",
    "goals_change": "number of goals changes",
}


# --------------------------------------------------------------------------- text


def target_text(state: Any) -> str:
    """The text after the last ``⊢`` of a goal state (the whole state if there is none)."""
    s = state if isinstance(state, str) else ""
    return s.rsplit("⊢", 1)[1] if "⊢" in s else s


def target_tokens(state: Any) -> list[str]:
    return lean_tokens(target_text(state))


def full_tokens(state: Any) -> list[str]:
    return lean_tokens(state if isinstance(state, str) else "")


def namespaces(tokens: list[str]) -> set[str]:
    """First components of dotted identifiers (``Nat.Prime.two_le`` -> ``Nat``)."""
    return {t.split(".", 1)[0] for t in tokens if "." in t}


def n_goals(state: Any) -> int:
    return (state if isinstance(state, str) else "").count("⊢")


def count_matrix(texts: list[str], analyzer) -> sparse.csr_matrix:
    """Raw token counts (every token kept; per-fold filtering happens in ``fold_tfidf``)."""
    from sklearn.feature_extraction.text import CountVectorizer

    return CountVectorizer(analyzer=analyzer, min_df=1).fit_transform(texts).tocsr()


def fold_tfidf(X: sparse.csr_matrix, train: np.ndarray, min_df: int = 2):
    """A transform fitted on the ``train`` rows only: tokens in ``min_df``+ training rows, sublinear
    TF, IDF from the training rows, L2 rows. Returns a function of row indices."""
    from sklearn.feature_extraction.text import TfidfTransformer

    Xt = X[train]
    df = np.asarray((Xt > 0).sum(0)).ravel()
    keep = np.flatnonzero(df >= min_df)
    tf = TfidfTransformer(sublinear_tf=True).fit(Xt[:, keep])
    return lambda rows: tf.transform(X[rows][:, keep])


def tfidf_all(X: sparse.csr_matrix) -> sparse.csr_matrix:
    """Unsupervised TF-IDF of every row (for distances, not for prediction)."""
    from sklearn.feature_extraction.text import TfidfTransformer

    return TfidfTransformer(sublinear_tf=True).fit_transform(X).tocsr()


# --------------------------------------------------------------------------- cross-fitting


def file_folds(groups: np.ndarray, n_splits: int, seed: int) -> np.ndarray:
    """Fold of each row, whole groups (files) to one fold, groups shuffled with ``seed``."""
    from sklearn.model_selection import GroupKFold

    fold = np.full(len(groups), -1, dtype=np.int64)
    gkf = GroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    for k, (_, te) in enumerate(gkf.split(np.zeros(len(groups)), groups=groups)):
        fold[te] = k
    return fold


def crossfit(X: sparse.csr_matrix, y: np.ndarray, fold: np.ndarray, C: float = 0.1, seed: int = 0) -> np.ndarray:
    """Out-of-fold predictions for every row; rows with ``y < 0`` are predicted but never trained on.

    The model for fold ``k`` sees only rows of other folds, so a step's own file (and proof) never
    trains the model that labels it.
    """
    from sklearn.svm import LinearSVC

    pred = np.full(len(y), -1, dtype=np.int64)
    for k in np.unique(fold):
        test = np.flatnonzero(fold == k)
        train = np.flatnonzero((fold != k) & (y >= 0))
        classes = np.unique(y[train])
        if len(classes) == 0:
            continue
        if len(classes) == 1:
            pred[test] = classes[0]
            continue
        tf = fold_tfidf(X, train)
        m = LinearSVC(C=C, random_state=seed).fit(tf(train), y[train])
        pred[test] = m.predict(tf(test))
    return pred


def scores(true: np.ndarray, pred: np.ndarray) -> dict:
    from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score

    ok = (true >= 0) & (pred >= 0)
    t, p = true[ok], pred[ok]
    if len(t) == 0:
        return {"n": 0}
    return {"n": int(len(t)), "accuracy": float(accuracy_score(t, p)),
            "macro_f1": float(f1_score(t, p, average="macro", labels=np.unique(t), zero_division=0)),
            "kappa": float(cohen_kappa_score(t, p)),
            "majority_baseline": float(np.bincount(t).max() / len(t))}


# --------------------------------------------------------------------------- switch statistics


def proof_bootstrap(P: int, n_boot: int, seed: int) -> np.ndarray:
    """``(n_boot, P)`` resample counts of proofs (each row a multinomial resample)."""
    rng = np.random.default_rng(seed)
    if P == 0:
        return np.zeros((n_boot, 0))
    return rng.multinomial(P, np.full(P, 1.0 / P), size=n_boot).astype(float)


def interval(x: np.ndarray, level: float = 0.95) -> list[float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [float("nan"), float("nan")]
    return [float(v) for v in np.quantile(x, [(1 - level) / 2, (1 + level) / 2])]


def ratio_of(seq: Sequences, Y: np.ndarray) -> np.ndarray:
    """Ratio (mean switch rate / mean exact shuffle expectation) of each row of a stack ``Y``."""
    Y = np.atleast_2d(Y)
    L = seq.length.astype(float)
    rate = per_proof_stats(seq, Y)["switch_rate"]
    out = np.empty(len(Y))
    for r in range(len(Y)):
        Cn = seq.counts(Y[r]).astype(float)
        exp = 1.0 - (Cn * (Cn - 1)).sum(1) / (L * (L - 1))
        out[r] = rate[r].mean() / exp.mean() if exp.mean() > 0 else np.nan
    return out


def switch_summary(areas: pd.DataFrame, *, n_boot: int = 2000, n_shuffle: int = 200, seed: int = 0,
                   boot: np.ndarray | None = None) -> tuple[dict, dict]:
    """Switch statistics of one set of sequences, and per-proof arrays for paired comparisons."""
    seq = Sequences(areas)
    pp = per_proof_stats(seq, seq.y[None])
    rate, has = pp["switch_rate"][0], pp["has_switch"][0]
    exp = expected_shuffle_rate(seq)
    rng = np.random.default_rng([seed, 7])
    has_null = np.zeros(seq.P)
    done = 0
    while done < n_shuffle:
        R = min(50, n_shuffle - done)
        has_null += per_proof_stats(seq, simulate_shuffle(seq, R, rng))["has_switch"].sum(0)
        done += R
    has_null /= max(n_shuffle, 1)
    W = proof_bootstrap(seq.P, n_boot, seed) if boot is None else boot
    tot = W.sum(1)
    b_rate, b_exp = W @ rate / tot, W @ exp / tot
    b_has, b_hasn = W @ has / tot, W @ has_null / tot
    out = {
        "n_proofs": int(seq.P), "n_steps": int(seq.N), "mean_length": float(seq.length.mean()) if seq.P else float("nan"),
        "n_areas": int(seq.K),
        "switch_rate": float(rate.mean()), "switch_rate_ci": interval(b_rate),
        "shuffle_rate": float(exp.mean()), "shuffle_rate_ci": interval(b_exp),
        "ratio": float(rate.mean() / exp.mean()), "ratio_ci": interval(b_rate / b_exp),
        "difference": float(rate.mean() - exp.mean()), "difference_ci": interval(b_rate - b_exp),
        "has_switch": float(has.mean()), "has_switch_ci": interval(b_has),
        "has_switch_shuffle": float(has_null.mean()),
        "has_switch_difference_ci": interval(b_has - b_hasn),
    }
    per = pd.DataFrame({"proof_id": seq.proofs, "rate": rate, "exp": exp, "length": seq.length})
    return out, {"per_proof": per}


def paired_ratio(a: pd.DataFrame, b: pd.DataFrame, n_boot: int = 2000, seed: int = 0) -> dict:
    """Ratio of ``a`` minus ratio of ``b`` on the proofs both have, with a paired bootstrap."""
    m = a.merge(b, on="proof_id", suffixes=("_a", "_b"))
    if len(m) == 0:
        return {"n_proofs": 0}
    W = proof_bootstrap(len(m), n_boot, seed)
    ra = (W @ m.rate_a.to_numpy()) / (W @ m.exp_a.to_numpy())
    rb = (W @ m.rate_b.to_numpy()) / (W @ m.exp_b.to_numpy())
    obs_a = m.rate_a.mean() / m.exp_a.mean()
    obs_b = m.rate_b.mean() / m.exp_b.mean()
    return {"n_proofs": int(len(m)), "ratio_a": float(obs_a), "ratio_b": float(obs_b),
            "difference": float(obs_a - obs_b), "difference_ci": interval(ra - rb)}


# --------------------------------------------------------------------------- attenuation


def confusion(true: np.ndarray, pred: np.ndarray, K: int) -> np.ndarray:
    """Row-stochastic ``P(pred = j | true = i)``; rows never seen are the identity."""
    ok = (true >= 0) & (pred >= 0) & (true < K) & (pred < K)
    Cn = np.bincount(true[ok] * K + pred[ok], minlength=K * K).reshape(K, K).astype(float)
    s = Cn.sum(1, keepdims=True)
    out = np.where(s > 0, Cn / np.where(s > 0, s, 1), np.eye(K))
    return out


def _categorical(cdf_rows: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    u = rng.random(len(cdf_rows))
    return np.minimum((cdf_rows < u[:, None]).sum(1), cdf_rows.shape[1] - 1)


def apply_confusion(Y: np.ndarray, C: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Each label ``i`` independently replaced by a draw from row ``i`` of ``C``."""
    cdf = np.cumsum(C, 1)
    cdf[:, -1] = 1.0
    flat = np.atleast_2d(Y).reshape(-1)
    out = np.empty_like(flat)
    step = 200_000
    for s in range(0, len(flat), step):
        out[s:s + step] = _categorical(cdf[flat[s:s + step]], rng)
    return out.reshape(np.atleast_2d(Y).shape)


def apply_flip(Y: np.ndarray, eps: float, mix: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """With probability ``eps`` a label moves to another area drawn from ``mix`` (as ``switches``'s noise null)."""
    K = len(mix)
    off = np.broadcast_to(mix, (K, K)) * (1 - np.eye(K))
    off = off / np.where(off.sum(1, keepdims=True) > 0, off.sum(1, keepdims=True), 1)
    Y = np.atleast_2d(Y).copy()
    flip = rng.random(Y.shape) < eps
    if flip.any() and K > 1:
        cdf = np.cumsum(off, 1)
        cdf[:, -1] = 1.0
        Y[flip] = _categorical(cdf[Y[flip]], rng)
    return Y


def sticky_sequences(seq: Sequences, stay: float, R: int, rng: np.random.Generator) -> np.ndarray:
    """``R`` synthetic sequences with the proofs' lengths and per-proof area mix (of ``seq.y``): each
    step keeps the previous area with probability ``stay``, else draws afresh from the proof's mix."""
    mix = seq.counts().astype(float)
    mix /= mix.sum(1, keepdims=True)
    cdf = np.cumsum(mix, 1)
    cdf[:, -1] = 1.0
    fresh = np.empty((R, seq.N), dtype=np.int64)
    for r in range(R):
        fresh[r] = _categorical(cdf[seq.pidx], rng)
    Y = fresh.copy()
    for t in range(1, int(seq.length.max()) if seq.P else 0):
        act = np.flatnonzero(seq.length > t)
        pos = seq.start[act] + t
        keep = rng.random((R, len(act))) < stay
        Y[:, pos] = np.where(keep, Y[:, pos - 1], fresh[:, pos])
    return Y


def attenuation_curve(seq: Sequences, C: np.ndarray, *, stays=STAY_GRID, R: int = 8, seed: int = 0) -> pd.DataFrame:
    """True ratio of sticky sequences and their ratio after independent confusion-matrix noise."""
    rows = []
    for i, stay in enumerate(stays):
        rng = np.random.default_rng([seed, 31, i])
        T = sticky_sequences(seq, float(stay), R, rng)
        O = apply_confusion(T, C, rng)
        rt, ro = ratio_of(seq, T), ratio_of(seq, O)
        rows.append({"stay": float(stay), "true_ratio": float(np.nanmean(rt)), "observed_ratio": float(np.nanmean(ro)),
                     "observed_sd": float(np.nanstd(ro))})
    return pd.DataFrame(rows)


def invert(curve: pd.DataFrame, observed: float) -> dict:
    """True ratio whose noisy version has ratio ``observed`` (linear interpolation on the curve)."""
    c = curve.sort_values("observed_ratio")
    x, y = c.observed_ratio.to_numpy(), c.true_ratio.to_numpy()
    if not np.isfinite(observed):
        return {"value": float("nan"), "note": "no observed ratio"}
    if observed < x[0]:
        return {"value": float(y[0]), "note": f"below the curve: more coherent than any truth on the grid "
                                               f"(bound <= {y[0]:.3f})", "bound": "upper"}
    if observed > x[-1]:
        return {"value": float(y[-1]), "note": "above the curve", "bound": "lower"}
    return {"value": float(np.interp(observed, x, y)), "note": "interpolated"}


def error_persistence(seq: Sequences, true: np.ndarray, pred: np.ndarray) -> dict:
    """Is the classifier wrong at the next step more often after being wrong? (independence check)"""
    err = (true != pred).astype(float)
    a, b = err[:-1][seq.move_ok], err[1:][seq.move_ok]
    p = err.mean()
    p_after = b[a == 1].mean() if (a == 1).any() else float("nan")
    p_after_ok = b[a == 0].mean() if (a == 0).any() else float("nan")
    # same wrong label twice in a row, against what independence predicts given the two true labels
    t0, t1, q0, q1 = true[:-1][seq.move_ok], true[1:][seq.move_ok], pred[:-1][seq.move_ok], pred[1:][seq.move_ok]
    both = (a == 1) & (b == 1) & (t0 == t1)
    same_wrong = float((q0[both] == q1[both]).mean()) if both.any() else float("nan")
    return {"error_rate": float(p), "p_error_after_error": float(p_after), "p_error_after_correct": float(p_after_ok),
            "same_wrong_label_given_two_errors_same_truth": same_wrong}


# --------------------------------------------------------------------------- smoothing


def smooth(seq: Sequences, Y: np.ndarray, s: float, half: int, rng: np.random.Generator) -> np.ndarray:
    """Each label replaced, with probability ``s``, by the majority of the window of ``half`` steps either
    side inside its proof (computed on the unsmoothed labels; ties keep the step's own label when it is
    among the most common, else the lowest code)."""
    K = seq.K
    N = seq.N
    pos_in = np.arange(N) - seq.start[seq.pidx]
    W = np.zeros((N, K))
    for d in range(-half, half + 1):
        j = np.arange(N) + d
        ok = (pos_in + d >= 0) & (pos_in + d < seq.length[seq.pidx])
        W[np.flatnonzero(ok), Y[j[ok]]] += 1
    own = W[np.arange(N), Y]
    maj = np.where(own >= W.max(1), Y, W.argmax(1))
    take = rng.random(N) < s
    return np.where(take, maj, Y)


def smoothing_curve(seq: Sequences, judge_y: np.ndarray | None = None, *, halves=(1, 2, 3), grid=SMOOTH_GRID,
                    R: int = 5, seed: int = 0) -> pd.DataFrame:
    rows = []
    for h in halves:
        for i, s in enumerate(grid):
            rng = np.random.default_rng([seed, 53, h, i])
            Ys = np.stack([smooth(seq, seq.y, float(s), h, rng) for _ in range(R)])
            row = {"window": 2 * h + 1, "s": float(s), "ratio": float(np.nanmean(ratio_of(seq, Ys)))}
            if judge_y is not None:
                row["agreement_with_judge"] = float((Ys == judge_y[None]).mean())
            rows.append(row)
    return pd.DataFrame(rows)


def needed_s(curve: pd.DataFrame, target: float) -> dict:
    out = {}
    for w, g in curve.groupby("window"):
        g = g.sort_values("s")
        r = g.ratio.to_numpy()
        if r[0] <= target:
            out[str(w)] = {"s": 0.0, "note": "already at or below the target without smoothing"}
        elif r.min() > target:
            out[str(w)] = {"s": None, "note": f"not reached; ratio at s=1 is {r[-1]:.3f}"}
        else:
            k = int(np.argmax(r <= target))
            s = float(np.interp(target, [r[k], r[k - 1]], [g.s.iloc[k], g.s.iloc[k - 1]]))
            agr = None
            if "agreement_with_judge" in g:
                agr = float(np.interp(s, g.s, g.agreement_with_judge))
            out[str(w)] = {"s": s, "agreement_with_judge_at_s": agr, "note": "interpolated"}
    return out


# --------------------------------------------------------------------------- state changes at moves


def row_cosine_distance(X: sparse.csr_matrix, i: np.ndarray, j: np.ndarray) -> np.ndarray:
    return 1.0 - np.asarray(X[i].multiply(X[j]).sum(1)).ravel()


def pair_table(steps: pd.DataFrame, areas: pd.DataFrame, Xf: sparse.csr_matrix, Xt: sparse.csr_matrix,
               pred: np.ndarray | None = None) -> pd.DataFrame:
    """Consecutive labelled steps of each proof with the judge switch and goal-change measures.

    ``steps`` must be sorted by (proof_id, step) with a 0..n-1 index matching the rows of ``Xf``/``Xt``.
    ``pred`` (optional) is the classifier's area per step row, for a reference AUROC.
    """
    a = areas.merge(steps[KEY].reset_index().rename(columns={"index": "row"}), on=KEY)
    a = a.sort_values(KEY).reset_index(drop=True)
    same = a.proof_id.to_numpy()[1:] == a.proof_id.to_numpy()[:-1]
    i = a.row.to_numpy()[:-1][same]
    j = a.row.to_numpy()[1:][same]
    sw = (a.area.to_numpy()[1:] != a.area.to_numpy()[:-1])[same]
    st = steps.state_before.tolist()
    tac = steps.tactic.fillna("").tolist()
    tok = [set(full_tokens(x)) for x in st]
    jac = np.array([1.0 - len(tok[p] & tok[q]) / max(len(tok[p] | tok[q]), 1) for p, q in zip(i, j)])
    ns = [namespaces(list(t)) for t in tok]
    new_state = np.array([len(ns[q] - ns[p]) for p, q in zip(i, j)], dtype=float)
    new_tac = np.array([bool(namespaces([t for k in range(p, q) for t in lean_tokens(tac[k])]) - tok[p])
                        for p, q in zip(i, j)], dtype=float)
    g = np.array([n_goals(x) for x in st])
    out = pd.DataFrame({
        "proof_id": a.proof_id.to_numpy()[:-1][same], "step_a": steps.step.to_numpy()[i],
        "step_b": steps.step.to_numpy()[j], "switch": sw.astype(int),
        "cos_full": row_cosine_distance(Xf, i, j), "cos_target": row_cosine_distance(Xt, i, j),
        "jaccard": jac, "new_ns_tactic": new_tac, "new_ns_state": new_state,
        "goals_change": (g[i] != g[j]).astype(float),
    })
    out["gap"] = out.step_b - out.step_a
    if pred is not None:
        out["classifier_switch"] = (pred[i] != pred[j]).astype(int)
    return out


def _mw_parts(x: np.ndarray, y: np.ndarray, grp: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per group: Mann-Whitney U of positives over negatives (ties half) and n_pos * n_neg."""
    df = pd.DataFrame({"x": x, "y": y, "g": grp})
    df["r"] = df.groupby("g").x.rank(method="average")
    agg = df.groupby("g").agg(n1=("y", "sum"), n=("y", "size"))
    rs = df[df.y == 1].groupby("g").r.sum().reindex(agg.index, fill_value=0.0)
    n1 = agg.n1.to_numpy(float)
    n0 = agg.n.to_numpy(float) - n1
    U = rs.to_numpy() - n1 * (n1 + 1) / 2
    return U, n1 * n0


def auroc(x: np.ndarray, y: np.ndarray) -> float:
    U, nn = _mw_parts(x, y, np.zeros(len(x), int))
    return float(U.sum() / nn.sum()) if nn.sum() > 0 else float("nan")


def auroc_table(pairs: pd.DataFrame, label: str = "switch", n_boot: int = 1000, seed: int = 0,
                subset: str = "all") -> pd.DataFrame:
    """Pooled and within-proof AUROC of each measure for ``label``, with bootstrap CIs over proofs."""
    pid = pd.factorize(pairs.proof_id)[0]
    P = pid.max() + 1 if len(pid) else 0
    W = proof_bootstrap(P, n_boot, seed)
    y = pairs[label].to_numpy()
    rows = []
    for m in MEASURES:
        x = pairs[m].to_numpy(float)
        Up, nnp = _mw_parts(x, y, pid)              # within proof
        within = Up.sum() / nnp.sum() if nnp.sum() > 0 else np.nan
        bw = (W @ Up) / np.where(W @ nnp > 0, W @ nnp, np.nan)
        pooled = auroc(x, y)
        # pooled bootstrap: resample proofs, recompute (first 200 resamples; ranks are costly)
        rng = np.random.default_rng([seed, 5])
        bp = []
        order = np.argsort(pid, kind="stable")
        bounds = np.searchsorted(pid[order], np.arange(P + 1))
        for _ in range(min(200, n_boot)):
            take = rng.integers(0, P, P)
            idx = np.concatenate([order[bounds[t]:bounds[t + 1]] for t in take])
            bp.append(auroc(x[idx], y[idx]))
        rows.append({"subset": subset, "label": label, "measure": m, "n_pairs": int(len(y)), "n_switch": int(y.sum()),
                     "mean_switch": float(x[y == 1].mean()) if (y == 1).any() else np.nan,
                     "mean_nonswitch": float(x[y == 0].mean()) if (y == 0).any() else np.nan,
                     "auroc_pooled": pooled, "auroc_pooled_ci": interval(np.asarray(bp)),
                     "auroc_within": float(within), "auroc_within_ci": interval(bw),
                     "n_proofs_within": int((nnp > 0).sum())})
    return pd.DataFrame(rows)



# --------------------------------------------------------------------------- order vs content


def lag_pairs(seq_rows: np.ndarray, pidx: np.ndarray, max_lag: int = 10) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Positions ``(i, j, lag)`` of every pair of labelled steps of one proof up to ``max_lag`` labelled
    positions apart; ``seq_rows`` and ``pidx`` are in (proof, step) order."""
    I, J, D = [], [], []
    n = len(pidx)
    for d in range(1, max_lag + 1):
        i = np.arange(n - d)
        ok = pidx[i] == pidx[i + d]
        I.append(i[ok]); J.append(i[ok] + d); D.append(np.full(ok.sum(), d))
    return np.concatenate(I), np.concatenate(J), np.concatenate(D)


def content_cells(d_full: np.ndarray, d_target: np.ndarray, n_full: int = 10, n_target: int = 5) -> np.ndarray:
    """Cell of each pair on a quantile grid of the two content distances."""
    def q(x, k):
        edges = np.unique(np.quantile(x, np.linspace(0, 1, k + 1)[1:-1]))
        return np.searchsorted(edges, x, side="right")
    return q(d_full, n_full) * (n_target + 1) + q(d_target, n_target)


def order_excess(same: np.ndarray, lag: np.ndarray, cell: np.ndarray, proof: np.ndarray, P: int, *,
                 far_min: int = 3, n_boot: int = 1000, seed: int = 0) -> dict:
    """Agreement of adjacent pairs minus agreement of far pairs (lag >= ``far_min``), raw and with the far
    pairs reweighted to the adjacent pairs' content-distance cells. A labeller that depends only on the
    content of each goal shows no matched excess beyond what the cells fail to capture; one that smooths
    along the order it reads shows more."""
    C = int(cell.max()) + 1
    adj, far = lag == 1, lag >= far_min

    def counts(mask):
        k = proof[mask] * C + cell[mask]
        n = np.bincount(k, minlength=P * C).reshape(P, C).astype(float)
        sm = np.bincount(k, weights=same[mask].astype(float), minlength=P * C).reshape(P, C)
        return n, sm

    na, sa = counts(adj)
    nf, sf = counts(far)

    def stat(na, sa, nf, sf):
        Na, Sa, Nf, Sf = na.sum(-2), sa.sum(-2), nf.sum(-2), sf.sum(-2)
        pa = Sa.sum(-1) / Na.sum(-1)
        pf_raw = Sf.sum(-1) / Nf.sum(-1)
        ok = (Nf > 0) & (Na > 0)
        w = np.where(ok, Na, 0.0)
        pf_c = np.divide(Sf, Nf, out=np.zeros_like(Sf), where=Nf > 0)
        pf_m = (w * pf_c).sum(-1) / w.sum(-1)
        pa_m = (np.where(ok, Sa, 0.0)).sum(-1) / w.sum(-1)
        return pa, pf_raw, pa_m, pf_m

    pa, pf, pam, pfm = stat(na, sa, nf, sf)
    W = proof_bootstrap(P, n_boot, seed)
    B = [stat(*(np.einsum("bp,pc->bc", W, x)[:, None, :] for x in (na, sa, nf, sf)))]
    bpa, bpf, bpam, bpfm = (np.asarray(v).ravel() for v in B[0])
    raw, matched = pa - pf, pam - pfm
    braw, bmat = bpa - bpf, bpam - bpfm
    factor, bfactor = (1 - pfm) / (1 - pam), (1 - bpfm) / (1 - bpam)
    return {"n_adjacent": int(adj.sum()), "n_far": int(far.sum()), "agree_adjacent": float(pa),
            "agree_far": float(pf), "raw_excess": float(raw), "raw_excess_ci": interval(braw),
            "agree_adjacent_matched": float(pam), "agree_far_matched": float(pfm),
            "matched_excess": float(matched), "matched_excess_ci": interval(bmat),
            "share_left_after_matching": float(matched / raw) if raw > 0 else float("nan"),
            "share_left_ci": interval(np.divide(bmat, braw, out=np.full_like(bmat, np.nan), where=braw > 0)),
            "switch_factor": float(factor), "switch_factor_ci": interval(bfactor),
            # content-matched coherence ratio: adjacent switch rate over the far switch rate at the same
            # content distance (1 when order adds nothing beyond content, below 1 for runs beyond content)
            "matched_ratio": float(1 / factor), "matched_ratio_ci": interval(1 / bfactor)}


def agreement_by_distance(same: np.ndarray, lag: np.ndarray, d_full: np.ndarray, far_min: int = 3,
                          n_bins: int = 10) -> pd.DataFrame:
    edges = np.unique(np.quantile(d_full, np.linspace(0, 1, n_bins + 1)))
    b = np.clip(np.searchsorted(edges, d_full, side="right") - 1, 0, len(edges) - 2)
    rows = []
    for k in range(len(edges) - 1):
        for name, m in (("adjacent", lag == 1), ("far", lag >= far_min)):
            mm = m & (b == k)
            if mm.any():
                rows.append({"bin": k, "d_mid": float(np.median(d_full[mm])), "pairs": name,
                             "agree": float(same[mm].mean()), "n": int(mm.sum())})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- loading


def load_inputs(labels_path, steps_path, premise_path=None, area_map=None, seed: int = 0) -> dict:
    from .premise_areas import AreaMap

    steps = read_table(steps_path)
    steps = steps[["proof_id", "step", "file_path", "tactic", "state_before"]].copy()
    steps["proof_id"] = steps.proof_id.astype(str)
    steps["step"] = pd.to_numeric(steps.step).astype("int64")
    steps["state_before"] = steps.state_before.fillna("").astype(str)
    steps = steps.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    amap = AreaMap.load(area_map)
    files = steps.file_path.fillna("").astype(str)
    fa = {f: amap.area(f, glue=True) for f in files.unique()}
    steps["file_area"] = files.map(fa)
    # negative control: file areas permuted among files (files without an area stay without one)
    known = sorted(f for f, v in fa.items() if v is not None)
    rng = np.random.default_rng([seed, 11])
    perm = dict(zip(known, [fa[f] for f in np.asarray(known, dtype=object)[rng.permutation(len(known))]]))
    steps["file_perm"] = files.map(perm)
    tn = steps.tactic.map(tactic_name)
    top = tn.value_counts().index[:N_TACTICS]
    steps["tactic_class"] = np.where(tn.isin(top), tn, "other")

    labels = read_table(labels_path)
    cons, used = judge_areas(labels)
    lab = labels.copy()
    lab["proof_id"] = lab.proof_id.astype(str)
    lab["step"] = pd.to_numeric(lab.step).astype("int64")
    judged = lab[lab.step >= 0][KEY].drop_duplicates()
    steps = steps.merge(cons.rename(columns={"area": "judge"}), on=KEY, how="left")
    steps = steps.merge(judged.assign(judged=True), on=KEY, how="left")
    steps["judged"] = steps.judged.fillna(False).astype(bool)
    prem = None
    if premise_path and Path(premise_path).exists():
        p = read_table(premise_path)
        p = p[p.proof_id.astype(str).isin(set(steps.proof_id))][["proof_id", "step", "premise", "disagree"]].copy()
        p["proof_id"] = p.proof_id.astype(str)
        p["step"] = pd.to_numeric(p.step).astype("int64")
        p["premise"] = p.premise.replace("", None)
        prem = p
        steps = steps.merge(p[KEY + ["premise"]], on=KEY, how="left")
    else:
        steps["premise"] = None
    steps = steps.sort_values(KEY).reset_index(drop=True)
    return {"steps": steps, "judge_used": used, "premise": prem}


def _areas(steps: pd.DataFrame, mask: np.ndarray, values) -> pd.DataFrame:
    v = pd.Series(np.asarray(values, dtype=object))
    ok = mask & v.notna().to_numpy()
    return pd.DataFrame({"proof_id": steps.proof_id.to_numpy()[ok], "step": steps.step.to_numpy()[ok],
                         "area": v.to_numpy()[ok].astype(str)})


# --------------------------------------------------------------------------- figure


def draw(summary: dict, pairs: pd.DataFrame):
    """(A) ratio against the within-proof shuffle, with CIs; (B) state change at judge switch and non-switch
    moves; (C) label agreement against content distance for adjacent and far pairs."""
    from . import style
    from .figures import _plt, color_for, panel_letters

    _, plt = _plt()
    rows = summary["figure_rows"]
    marker = {0: "o", 1: "s", 2: "D", 3: "^", None: "v"}   # a marker per colour, for grayscale readers
    with style.context():
        fig, (ax, bx, cx) = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.9), layout="constrained",
                                         gridspec_kw={"width_ratios": [0.62, 0.8, 0.8]})
        ys = np.arange(len(rows))[::-1]
        for yv, r in zip(ys, rows):
            c = color_for(r["color"]) if r["color"] is not None else style.COLORS["gray"]
            lo, hi = r["ci"]
            ax.plot([lo, hi], [yv, yv], color=c, lw=1.6, solid_capstyle="butt")
            ax.plot([r["ratio"]], [yv], marker.get(r["color"], "o"), color=c, ms=4, mfc="white" if r.get("hollow")
                    else c, mew=1.0)
        ax.axvline(1.0, **style.REFERENCE_LINE)
        ax.axvline(rows[0]["ratio"], color=style.HERO, ls=":", lw=0.8)
        ax.set_yticks(ys, [r["label"] for r in rows])
        ax.set_xlabel("Switch rate / shuffle", loc="right")
        ax.tick_params(axis="y", length=0)
        ax.set_xlim(min(0.55, min(r["ci"][0] for r in rows) - 0.03), 1.03)

        p = pairs[pairs.gap == 1]
        bins = np.linspace(-3, 0, 25)
        for lab, c, v, ls in (("no switch", 1, 0, "--"), ("switch", 0, 1, "-")):
            x = np.log10(np.clip(p.loc[p.switch == v, "cos_full"].to_numpy(), 1e-3, 1))
            bx.hist(x, bins=bins, density=True, histtype="step", color=color_for(c), lw=1.2, ls=ls, label=lab)
        au = summary["pairs"]["headline"]
        bx.set_xticks([-3, -2, -1, 0], ["≤0.001", "0.01", "0.1", "1"])
        bx.set_xlabel("Goal change (cos.)")
        bx.set_ylabel("Density")
        bx.legend(loc="upper right", handlelength=1.6, title="judges", frameon=False, alignment="left",
                  borderaxespad=0.1)
        bx.set_ylim(0, bx.get_ylim()[1] * 1.5)   # room above the histograms for the legend and the AUROC
        bx.text(0.98, 0.66, f"AUROC {au['auroc_within']:.2f}\nwithin proof", transform=bx.transAxes,
                ha="right", va="top", color=style.COLORS["gray_dark"])

        cur = pd.DataFrame(summary["order_content"]["curve"])
        for k, c, mk, lab in (("judge", 0, "o", "judges"), ("clf_judge_full", 1, "s", "classifier")):
            for pr, ls in (("adjacent", "-"), ("far", "--")):
                g = cur[(cur.labeller == k) & (cur.pairs == pr)].sort_values("d_mid")
                cx.plot(g.d_mid, g.agree, ls=ls, color=color_for(c), lw=1.1, marker=mk, ms=3,
                        mfc=color_for(c) if pr == "adjacent" else "white",
                        label=f"{lab}, {'lag 1' if pr == 'adjacent' else 'lag 3+'}")
        cx.set_xscale("log")
        cx.set_xlabel("Distance (cos.)")
        cx.set_ylabel("Same area")
        fig.legend(*cx.get_legend_handles_labels(), loc="outside lower right", ncols=2, frameon=False,
                   handlelength=2.2, columnspacing=1.2)
        panel_letters(fig, [ax, bx, cx])
    return fig


def write_figure(summary: dict, pairs: pd.DataFrame, out: Path, figures: Path | None) -> list[Path]:
    from . import style

    fig = draw(summary, pairs)
    paths = style.save(fig, out / "context_free")
    if figures is not None:
        paths += style.save(fig, Path(figures) / "context_free", png=False)
    import matplotlib.pyplot as plt

    plt.close(fig)
    return paths


# --------------------------------------------------------------------------- report


def _ci(r: dict, key: str, d: int = 3) -> str:
    v, (lo, hi) = r[key], r[key + "_ci"]
    return f"{v:.{d}f} [{lo:.{d}f}, {hi:.{d}f}]"


def markdown(S: dict) -> str:
    L = ["# Context-free controls for area coherence", "",
         f"Inputs: {S['inputs']['steps_n']:,} steps of {S['inputs']['proofs_n']:,} proofs; judge labels: "
         f"{S['inputs']['judge_used']}. {S['settings']['n_splits']}-fold GroupKFold by Mathlib file "
         f"({S['inputs']['files_n']:,} files), LinearSVC C={S['settings']['C']}, seed {S['settings']['seed']}, "
         f"{S['settings']['n_boot']} bootstrap resamples over proofs. Runtime {S['runtime_s']/60:.1f} min.", "",
         "## 1. Context-free classifier", "",
         "Accuracy against the judges' consensus step labels (out of fold):", "",
         "| classifier | view | n | accuracy | macro-F1 | kappa | majority |", "|---|---|---|---|---|---|---|"]
    for k, v in S["classifier_scores"].items():
        if "accuracy" in v:
            L.append(f"| {v['target']} | {v['view']} | {v['n']:,} | {v['accuracy']:.3f} | {v['macro_f1']:.3f} | "
                     f"{v['kappa']:.3f} | {v['majority_baseline']:.3f} |")
    L += ["", "Switch test (ratio = mean switch rate / mean exact within-proof shuffle expectation):", "",
          "| source | steps | proofs | switch rate | shuffle | ratio [95% CI] | has_switch |",
          "|---|---|---|---|---|---|---|"]
    for k, r in S["switches"].items():
        L.append(f"| {r['label']} | {r['step_set']} | {r['n_proofs']:,} | {_ci(r, 'switch_rate')} | "
                 f"{r['shuffle_rate']:.3f} | {_ci(r, 'ratio')} | {r['has_switch']:.3f} |")
    L += ["", "has_switch cannot differ from its within-proof shuffle (any sequence with two areas has a switch), "
          "so it is reported without a null.", "", "Paired ratio differences (same proofs):", ""]
    for k, v in S["paired"].items():
        if v.get("n_proofs"):
            L.append(f"- {k}: {v['ratio_a']:.3f} - {v['ratio_b']:.3f} = {v['difference']:+.3f} "
                     f"[{v['difference_ci'][0]:+.3f}, {v['difference_ci'][1]:+.3f}] ({v['n_proofs']:,} proofs)")
    A = S["attenuation"]
    L += ["", "## 2. Attenuation", "",
          "Independent errors with the classifier's confusion matrix (full view, trained on judge labels), "
          "applied to sticky synthetic sequences with the judges' lengths and per-proof area mix:", "",
          "| stay | true ratio | after classifier noise |", "|---|---|---|"]
    for r in A["curve"]:
        L.append(f"| {r['stay']:.2f} | {r['true_ratio']:.3f} | {r['observed_ratio']:.3f} |")
    L += ["",
          f"- Judges' own sequences through the classifier's noise: ratio {A['judge_through_noise']:.3f} "
          f"(the classifier would show this if the judges were right and its errors independent).",
          f"- Judges' sequences shuffled within proof (true ratio 1) through the noise: {A['iid_through_noise']:.3f}.",
          f"- Classifier's observed ratio {A['classifier_ratio']:.3f}; de-attenuated (independent errors): "
          f"{A['deattenuated']['value']:.3f} [{A['deattenuated_ci'][0]:.3f}, {A['deattenuated_ci'][1]:.3f}] "
          f"({A['deattenuated']['note']}).",
          f"- Error persistence (classifier vs judge): {json.dumps(A['error_persistence'])}",
          "- The classifier's errors are far from independent (an error is followed by another error far more "
          "often than a correct step is), so the independent-error de-attenuation does not apply to it: the "
          "independent model predicts a ratio near 1 for any truth, the classifier shows 0.69. Read the "
          "classifier's ratio against the negative controls instead.",
          "", "Tactic negative control (truth observed exactly):", ""]
    T = A["tactic"]
    L += [f"- true tactic ratio {T['true_ratio']:.3f}; classifier's predicted-tactic ratio {T['predicted_ratio']:.3f} "
          f"[{T['predicted_ratio_ci'][0]:.3f}, {T['predicted_ratio_ci'][1]:.3f}]; independent-noise prediction "
          f"{T['independent_prediction']:.3f}; accuracy {T['accuracy']:.3f}.",
          f"- Excess coherence from correlated errors (independent prediction minus predicted): "
          f"{T['excess_coherence']:+.3f}.",
          f"- Target-only tactic classifier: ratio {S['switches']['tactic_pred_target@matched']['ratio']:.3f} "
          f"[{S['switches']['tactic_pred_target@matched']['ratio_ci'][0]:.3f}, "
          f"{S['switches']['tactic_pred_target@matched']['ratio_ci'][1]:.3f}].", ""]
    Pm = A.get("premise")
    if Pm:
        L += ["Premise labels on the judged proofs (steps with both labels):", "",
              f"- judge ratio there {Pm['judge_ratio']:.3f}, premise ratio {Pm['premise_ratio']:.3f} "
              f"[{Pm['premise_ratio_ci'][0]:.3f}, {Pm['premise_ratio_ci'][1]:.3f}]; premise-judge agreement "
              f"{Pm['agreement']:.3f}.",
              f"- judge sequences through the premise-vs-judge confusion: {Pm['judge_through_premise_confusion']:.3f}; "
              f"through flip noise with eps={Pm['eps_readme']}: {Pm['judge_through_eps']:.3f}.",
              f"- flip noise needed to take the judges' ratio to the premise ratio: eps ~ {Pm['eps_needed']}.",
              f"- premise error persistence (vs judge): {json.dumps(Pm['error_persistence'])}", ""]
    L += ["## 3. Do judge switches track the goals?", "",
          "| subset | label | measure | pairs | switch mean | non-switch mean | AUROC pooled | AUROC within proof |",
          "|---|---|---|---|---|---|---|---|"]
    for r in S["pairs"]["table"]:
        L.append(f"| {r['subset']} | {r['label']} | {r['measure']} | {r['n_pairs']:,} | {r['mean_switch']:.3f} | "
                 f"{r['mean_nonswitch']:.3f} | {r['auroc_pooled']:.3f} [{r['auroc_pooled_ci'][0]:.3f}, "
                 f"{r['auroc_pooled_ci'][1]:.3f}] | {r['auroc_within']:.3f} [{r['auroc_within_ci'][0]:.3f}, "
                 f"{r['auroc_within_ci'][1]:.3f}] |")
    L += ["", f"Judge switch probability by decile of full-state cosine distance (adjacent steps): "
          f"{S['pairs']['switch_by_decile']}", "",
          f"Text overlap: mean cosine similarity of consecutive judged states {S['overlap']['consecutive']:.3f} vs "
          f"random pairs in the same proof {S['overlap']['same_proof_random']:.3f} vs random pairs from different "
          f"proofs of the same file {S['overlap']['same_file_other_proof']:.3f}.", "",
          "## 5. Order vs content", "",
          f"Pairs of consensus-labelled steps of one proof, up to {S['order_content']['max_lag']} labelled positions apart "
          f"({S['order_content']['n_pairs']:,} pairs). Agreement of adjacent pairs minus far pairs (lag >= "
          f"{S['order_content']['far_min']}), raw and with far pairs reweighted to the adjacent pairs' content "
          f"distance ({S['order_content']['cells']}). A purely content-driven labeller keeps only the excess "
          "the cells fail to capture; the context-free classifiers measure that residual.", "",
          "| cells | labeller | agree adj. | agree far | raw excess | matched excess [95% CI] | share left | ratio | "
          "ratio without the excess | content-matched ratio [95% CI] |", "|---|---|---|---|---|---|---|---|---|---|"]
    for cells, key in (("coarse", "by_labeller"), ("fine", "by_labeller_fine")):
        for k, r in S["order_content"][key].items():
            sl = r["share_left_after_matching"]
            L.append(f"| {cells} | {k} | {r['agree_adjacent']:.3f} | {r['agree_far']:.3f} | {r['raw_excess']:+.3f} | "
                     f"{r['matched_excess']:+.3f} [{r['matched_excess_ci'][0]:+.3f}, {r['matched_excess_ci'][1]:+.3f}] | "
                     f"{sl if sl is not None else float('nan'):.2f} | {r['ratio']:.3f} | "
                     f"{r['ratio_if_order_excess_removed']:.3f} [{r['ratio_if_order_excess_removed_ci'][0]:.3f}, "
                     f"{r['ratio_if_order_excess_removed_ci'][1]:.3f}] | {r['matched_ratio']:.3f} "
                     f"[{r['matched_ratio_ci'][0]:.3f}, {r['matched_ratio_ci'][1]:.3f}] |")
    L += ["", "Agreement by lag (judge, classifier, mean distance): " +
          "; ".join(f"{r['lag']}: {r['judge']:.3f}/{r['classifier']:.3f}/{r['distance']:.3f}"
                    for r in S["order_content"]["by_lag"]), "",
          "## 4. Smoothing", "",
          f"Neighbourhood-majority smoothing of the classifier's matched sequences needed to reach the judges' ratio "
          f"{S['smoothing']['target']:.3f}: {json.dumps(S['smoothing']['needed'])}. The classifier starts at "
          f"{S['smoothing']['start_ratio']:.3f}, already as coherent as the judges, so no smoothing is needed; "
          "given the negative controls this says that goal-text overlap alone reaches the judges' ratio, not "
          "that the judges do not smooth.", ""]
    return "\n".join(L)


# --------------------------------------------------------------------------- run


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, premise=DEFAULT_PREMISE, out=DEFAULT_OUT,
        figures: str | Path | None = DEFAULT_FIGURES, *, n_splits: int = 5, C: float = 0.1, n_boot: int = 2000,
        seed: int = 0, area_map=None, save_predictions: bool = False, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    D = load_inputs(labels, steps, premise, area_map, seed)
    st = D["steps"]
    log(f"{len(st):,} steps, {st.proof_id.nunique():,} proofs, {st.judge.notna().sum():,} consensus labels")

    texts = st.state_before.tolist()
    X = {"full": count_matrix(texts, full_tokens), "target": count_matrix(texts, target_tokens)}
    log(f"features: full {X['full'].shape[1]:,} tokens, target {X['target'].shape[1]:,} ({time.time()-t0:.0f}s)")
    files = pd.factorize(st.file_path.fillna(""))[0]
    fold = file_folds(files, n_splits, seed)

    # every label space as codes over the union of area names, so predictions compare with judge labels
    area_names = sorted(set(st.judge.dropna()) | set(st.file_area.dropna()) | set(st.premise.dropna()))
    acode = {a: i for i, a in enumerate(area_names)}
    tac_names = sorted(st.tactic_class.unique())
    tcode = {a: i for i, a in enumerate(tac_names)}

    def codes(col, table):
        return np.array([table.get(v, -1) if isinstance(v, str) else -1 for v in st[col]], dtype=np.int64)

    y = {"judge": codes("judge", acode), "file": codes("file_area", acode), "file_perm": codes("file_perm", acode),
         "tactic": codes("tactic_class", tcode), "premise": codes("premise", acode)}
    fits = [("judge", "full"), ("judge", "target"), ("file", "full"), ("file", "target"), ("tactic", "full"),
            ("tactic", "target"), ("file_perm", "full")]
    pred: dict[str, np.ndarray] = {}
    sc: dict[str, dict] = {}
    for target, view in fits:
        k = f"{target}_{view}"
        pred[k] = crossfit(X[view], y[target], fold, C=C, seed=seed)
        ref = y["tactic"] if target == "tactic" else y["judge"]
        sc[k] = {"target": target, "view": view, **scores(ref, pred[k])}
        if target in ("file", "file_perm"):
            sc[k]["accuracy_vs_own_target"] = scores(y[target], pred[k]).get("accuracy")
        log(f"  {k}: acc vs {'tactic' if target == 'tactic' else 'judge'} {sc[k].get('accuracy', float('nan')):.3f} "
            f"({time.time()-t0:.0f}s)")
    sc["file_area_itself"] = {"target": "file area (no classifier)", "view": "-", **scores(y["judge"], y["file"])}
    sc["premise_itself"] = {"target": "premise label (no classifier)", "view": "-", **scores(y["judge"], y["premise"])}

    # ------------------------------------------------------------ switch tests
    masks = {"matched": st.judge.notna().to_numpy(), "judged": st.judged.to_numpy(), "all": np.ones(len(st), bool)}
    name = lambda v: np.asarray([area_names[c] if c >= 0 else None for c in v], dtype=object)
    tname = lambda v: np.asarray([tac_names[c] if c >= 0 else None for c in v], dtype=object)
    specs = [("judge", "matched", "Judges (consensus)", st.judge.to_numpy(object))]
    for ss in STEP_SETS:
        specs += [(f"clf_judge_full@{ss}", ss, "Classifier: judge labels, full state", name(pred["judge_full"])),
                  (f"clf_judge_target@{ss}", ss, "Classifier: judge labels, target only", name(pred["judge_target"])),
                  (f"clf_file_full@{ss}", ss, "Classifier: file area, full state", name(pred["file_full"]))]
    specs += [("clf_file_target@matched", "matched", "Classifier: file area, target only", name(pred["file_target"])),
              ("clf_file_perm@matched", "matched", "Classifier: permuted file area (neg.)", name(pred["file_perm_full"])),
              ("tactic_true@matched", "matched", "Tactic, true (neg.)", st.tactic_class.to_numpy(object)),
              ("tactic_pred@matched", "matched", "Tactic, classifier (neg.)", tname(pred["tactic_full"])),
              ("tactic_pred_target@matched", "matched", "Tactic, classifier, target only (neg.)",
               tname(pred["tactic_target"])),
              ("tactic_true@all", "all", "Tactic, true (neg.)", st.tactic_class.to_numpy(object)),
              ("tactic_pred@all", "all", "Tactic, classifier (neg.)", tname(pred["tactic_full"]))]
    both = masks["matched"] & st.premise.notna().to_numpy()
    specs += [("judge@premise_steps", "judge+premise", "Judges, premise-labelled steps", st.judge.to_numpy(object)),
              ("premise@premise_steps", "judge+premise", "Premise labels", st.premise.to_numpy(object)),
              ("premise@all", "all", "Premise labels, all their steps", st.premise.to_numpy(object))]
    masks["judge+premise"] = both
    boots: dict[int, np.ndarray] = {}
    sw_out, per = {}, {}
    for k, ss, label, vals in specs:
        A = _areas(st, masks[ss], vals)
        r, extra = switch_summary(A, n_boot=n_boot, seed=seed)
        sw_out[k] = {"label": label, "step_set": ss, **r}
        per[k] = extra["per_proof"]
        log(f"  {k}: ratio {r['ratio']:.3f} [{r['ratio_ci'][0]:.3f}, {r['ratio_ci'][1]:.3f}] "
            f"({r['n_proofs']:,} proofs)")
    paired = {
        "classifier(judge,full) - judges, matched": paired_ratio(per["clf_judge_full@matched"], per["judge"], n_boot, seed),
        "classifier(judge,target) - judges, matched": paired_ratio(per["clf_judge_target@matched"], per["judge"], n_boot, seed),
        "classifier(file,full) - judges, matched": paired_ratio(per["clf_file_full@matched"], per["judge"], n_boot, seed),
        "tactic classifier - tactic truth, matched": paired_ratio(per["tactic_pred@matched"], per["tactic_true@matched"], n_boot, seed),
        "premise - judges, premise-labelled steps": paired_ratio(per["premise@premise_steps"], per["judge@premise_steps"], n_boot, seed),
    }

    # ------------------------------------------------------------ attenuation
    m = masks["matched"]
    jseq = Sequences(_areas(st, m, st.judge.to_numpy(object)))
    # map Sequences codes (judge's area list) <-> global codes
    loc = {a: i for i, a in enumerate(jseq.areas)}
    Kj = jseq.K
    keep_rows = np.flatnonzero(m)
    # Sequences drops proofs with < 2 steps; align by key
    seq_keys = pd.DataFrame({"proof_id": np.asarray(jseq.proofs)[jseq.pidx], "step": jseq.steps})
    row_of = pd.DataFrame({"proof_id": st.proof_id.to_numpy()[keep_rows], "step": st.step.to_numpy()[keep_rows],
                           "row": keep_rows})
    rows_seq = seq_keys.merge(row_of, on=KEY, how="left").row.to_numpy()
    jt = jseq.y
    pc = np.array([loc.get(area_names[c], -1) if c >= 0 else -1 for c in pred["judge_full"][rows_seq]])
    # predicted areas outside the judge's list (none for a judge-trained model) are sent to the true label
    pc = np.where(pc >= 0, pc, jt)
    Cm = confusion(jt, pc, Kj)
    curve = attenuation_curve(jseq, Cm, seed=seed)
    rng = np.random.default_rng([seed, 41])
    j_noise = float(np.nanmean(ratio_of(jseq, apply_confusion(np.stack([jt] * 8), Cm, rng))))
    iid = simulate_shuffle(jseq, 8, rng)
    iid_noise = float(np.nanmean(ratio_of(jseq, apply_confusion(iid, Cm, rng))))
    r_c = sw_out["clf_judge_full@matched"]
    deatt = invert(curve, r_c["ratio"])
    deatt_ci = [invert(curve, r_c["ratio_ci"][0])["value"], invert(curve, r_c["ratio_ci"][1])["value"]]
    # the target-only classifier too
    pct = np.array([loc.get(area_names[c], -1) if c >= 0 else -1 for c in pred["judge_target"][rows_seq]])
    pct = np.where(pct >= 0, pct, jt)
    Ct = confusion(jt, pct, Kj)
    curve_t = attenuation_curve(jseq, Ct, seed=seed + 1)
    r_ct = sw_out["clf_judge_target@matched"]
    j_noise_t = float(np.nanmean(ratio_of(jseq, apply_confusion(np.stack([jt] * 8), Ct, rng))))
    persistence = error_persistence(jseq, jt, pc)
    persistence_t = error_persistence(jseq, jt, pct)

    # tactic: truth observed exactly
    tseq = Sequences(_areas(st, m, st.tactic_class.to_numpy(object)))
    tloc = {a: i for i, a in enumerate(tseq.areas)}
    tkeys = pd.DataFrame({"proof_id": np.asarray(tseq.proofs)[tseq.pidx], "step": tseq.steps})
    trows = tkeys.merge(row_of, on=KEY, how="left").row.to_numpy()
    tp = np.array([tloc.get(tac_names[c], -1) if c >= 0 else -1 for c in pred["tactic_full"][trows]])
    tp = np.where(tp >= 0, tp, tseq.y)
    Ctac = confusion(tseq.y, tp, tseq.K)
    t_ind = float(np.nanmean(ratio_of(tseq, apply_confusion(np.stack([tseq.y] * 8), Ctac, rng))))
    t_pred = sw_out["tactic_pred@matched"]
    tactic = {"true_ratio": sw_out["tactic_true@matched"]["ratio"], "predicted_ratio": t_pred["ratio"],
              "predicted_ratio_ci": t_pred["ratio_ci"], "independent_prediction": t_ind,
              "excess_coherence": t_ind - t_pred["ratio"], "accuracy": float((tp == tseq.y).mean()),
              "error_persistence": error_persistence(tseq, tseq.y, tp),
              "paired_pred_minus_true": paired["tactic classifier - tactic truth, matched"]}
    # area classifier: same excess measure
    excess_area = j_noise - r_c["ratio"]

    # premise
    prem = None
    if both.sum() > 0:
        pseq = Sequences(_areas(st, both, st.judge.to_numpy(object)))
        ploc = {a: i for i, a in enumerate(sorted(set(pseq.areas) | set(st.premise.dropna())))}
        # recode judge sequence into the joint list
        pk = pd.DataFrame({"proof_id": np.asarray(pseq.proofs)[pseq.pidx], "step": pseq.steps})
        prow = pk.merge(pd.DataFrame({"proof_id": st.proof_id, "step": st.step, "row": np.arange(len(st))}),
                        on=KEY, how="left").row.to_numpy()
        jj = np.array([ploc[a] for a in st.judge.to_numpy(object)[prow]])
        pp_ = np.array([ploc[a] for a in st.premise.to_numpy(object)[prow]])
        Kp = len(ploc)
        # the same proofs and steps, coded over the joint judge + premise area list
        pseq2 = Sequences(pd.DataFrame({"proof_id": pk.proof_id, "step": pk.step, "area": [f"{c:03d}" for c in jj]}))
        pseq2.y, pseq2.K = jj.astype(np.int64), Kp
        Cp_full = confusion(jj, pp_, Kp)
        jn = float(np.nanmean(ratio_of(pseq2, apply_confusion(np.stack([jj] * 8), Cp_full, rng))))
        mix = np.bincount(jj, minlength=Kp).astype(float)
        mix /= mix.sum()
        eps_readme = 0.237
        eps_rows = []
        for i, e in enumerate(EPS_GRID + (eps_readme,)):
            rr = np.random.default_rng([seed, 61, i])
            eps_rows.append({"eps": float(e), "ratio": float(np.nanmean(ratio_of(pseq2, apply_flip(np.stack([jj] * 8), e, mix, rr))))})
        eps_df = pd.DataFrame(eps_rows).drop_duplicates("eps").sort_values("eps")
        pr = sw_out["premise@premise_steps"]["ratio"]
        r_e = eps_df.ratio.to_numpy()
        eps_needed = (float(np.interp(pr, r_e, eps_df.eps.to_numpy())) if r_e.min() <= pr <= r_e.max()
                      else (f"> {eps_df.eps.max()}" if pr > r_e.max() else "< 0"))
        prem = {"n_steps": int(len(jj)), "n_proofs": int(pseq2.P),
                "judge_ratio": sw_out["judge@premise_steps"]["ratio"],
                "premise_ratio": pr, "premise_ratio_ci": sw_out["premise@premise_steps"]["ratio_ci"],
                "agreement": float((jj == pp_).mean()),
                "judge_through_premise_confusion": jn, "eps_readme": eps_readme,
                "judge_through_eps": float(eps_df.loc[np.isclose(eps_df.eps, eps_readme), "ratio"].iloc[0]),
                "eps_curve": eps_df.to_dict("records"), "eps_needed": eps_needed,
                "error_persistence": error_persistence(pseq2, jj, pp_)}

    attenuation = {"curve": curve.to_dict("records"), "curve_target_view": curve_t.to_dict("records"),
                   "judge_through_noise": j_noise, "judge_through_noise_target_view": j_noise_t,
                   "iid_through_noise": iid_noise, "classifier_ratio": r_c["ratio"],
                   "deattenuated": deatt, "deattenuated_ci": deatt_ci,
                   "classifier_ratio_target_view": r_ct["ratio"],
                   "deattenuated_target_view": invert(curve_t, r_ct["ratio"]),
                   "deattenuated_target_view_ci": [invert(curve_t, r_ct["ratio_ci"][0])["value"],
                                                   invert(curve_t, r_ct["ratio_ci"][1])["value"]],
                   "excess_coherence_area_classifier": excess_area,
                   "error_persistence": persistence, "error_persistence_target_view": persistence_t,
                   "tactic": tactic, "premise": prem}
    curve.assign(view="full").pipe(lambda d: pd.concat([d, curve_t.assign(view="target")])).to_csv(
        out / "attenuation_curve.csv", index=False)
    log(f"attenuation done ({time.time()-t0:.0f}s): judge through noise {j_noise:.3f}, "
        f"de-attenuated {deatt['value']:.3f}")

    # ------------------------------------------------------------ state changes at judge moves
    Xf = tfidf_all(X["full"])
    Xt = tfidf_all(X["target"])
    pairs = pair_table(st, _areas(st, m, st.judge.to_numpy(object)), Xf, Xt, pred=pred["judge_full"])
    tabs = [auroc_table(pairs, "switch", n_boot=min(n_boot, 1000), seed=seed, subset="all labelled pairs"),
            auroc_table(pairs[pairs.gap == 1], "switch", n_boot=min(n_boot, 1000), seed=seed, subset="adjacent steps"),
            auroc_table(pairs[pairs.gap == 1], "classifier_switch", n_boot=min(n_boot, 1000), seed=seed,
                        subset="adjacent steps")]
    tab = pd.concat(tabs, ignore_index=True)
    tab.assign(auroc_pooled_lo=tab.auroc_pooled_ci.str[0], auroc_pooled_hi=tab.auroc_pooled_ci.str[1],
               auroc_within_lo=tab.auroc_within_ci.str[0], auroc_within_hi=tab.auroc_within_ci.str[1]).drop(
        columns=["auroc_pooled_ci", "auroc_within_ci"]).to_csv(out / "pairs_auroc.csv", index=False)
    adj = pairs[pairs.gap == 1]
    dec = pd.qcut(adj.cos_full.rank(method="first"), 10, labels=False)
    by_dec = adj.groupby(dec).switch.mean().round(3).tolist()
    by_dec_clf = adj.groupby(dec).classifier_switch.mean().round(3).tolist()
    head = tab[(tab.subset == "adjacent steps") & (tab.label == "switch") & (tab.measure == "cos_full")].iloc[0]
    pairs_out = {"n_pairs": int(len(pairs)), "n_adjacent": int(len(adj)), "table": tab.to_dict("records"),
                 "switch_by_decile": by_dec, "classifier_switch_by_decile": by_dec_clf,
                 "headline": {"measure": "cos_full", "subset": "adjacent steps",
                              "auroc_within": float(head.auroc_within), "auroc_within_ci": head.auroc_within_ci,
                              "auroc_pooled": float(head.auroc_pooled), "auroc_pooled_ci": head.auroc_pooled_ci}}
    # text overlap: consecutive vs random pairs (same proof / same file, other proof)
    rng = np.random.default_rng([seed, 71])
    rows_all = np.flatnonzero(m)
    pid_rows = st.proof_id.to_numpy()[rows_all]
    grp = pd.Series(np.arange(len(rows_all))).groupby(pid_rows)
    rand_a, rand_b = [], []
    for _, g in grp:
        ix = g.to_numpy()
        if len(ix) >= 3:
            a_, b_ = rng.choice(ix, 2, replace=False)
            rand_a.append(rows_all[a_]); rand_b.append(rows_all[b_])
    fp = st.file_path.to_numpy()
    rf_a, rf_b = [], []
    by_file = pd.Series(rows_all).groupby(fp[rows_all])
    for _, g in by_file:
        ix = g.to_numpy()
        pids = st.proof_id.to_numpy()[ix]
        if len(np.unique(pids)) >= 2:
            for _ in range(5):
                a_, b_ = rng.choice(ix, 2, replace=False)
                if pids[ix == a_][0] != pids[ix == b_][0]:
                    rf_a.append(a_); rf_b.append(b_)
    overlap = {"consecutive": float(1 - adj.cos_full.mean()),
               "same_proof_random": float(1 - row_cosine_distance(Xf, np.array(rand_a), np.array(rand_b)).mean()),
               "same_file_other_proof": float(1 - row_cosine_distance(Xf, np.array(rf_a), np.array(rf_b)).mean())
               if rf_a else float("nan")}
    log(f"pairs done ({time.time()-t0:.0f}s): within-proof AUROC cos_full {head.auroc_within:.3f}")

    # ------------------------------------------------------------ order vs content
    mrows = rows_seq                                         # matched rows in (proof, step) order
    I, J, LAG = lag_pairs(mrows, jseq.pidx, max_lag=10)
    ri, rj = mrows[I], mrows[J]
    dfull = row_cosine_distance(Xf, ri, rj)
    dtarg = row_cosine_distance(Xt, ri, rj)
    cell = content_cells(dfull, dtarg)
    proof_of = jseq.pidx[I]
    labellers = {"judge": st.judge.to_numpy(object)[mrows],
                 "clf_judge_full": name(pred["judge_full"])[mrows],
                 "clf_judge_target": name(pred["judge_target"])[mrows],
                 "clf_file_full": name(pred["file_full"])[mrows],
                 "clf_file_perm": name(pred["file_perm_full"])[mrows],
                 "tactic_true": st.tactic_class.to_numpy(object)[mrows],
                 "tactic_pred": tname(pred["tactic_full"])[mrows]}
    cell_fine = content_cells(dfull, dtarg, n_full=20, n_target=10)
    order, order_fine = {}, {}
    curves = []
    r_obs = {"judge": sw_out["judge"]["ratio"], "clf_judge_full": sw_out["clf_judge_full@matched"]["ratio"],
             "clf_judge_target": sw_out["clf_judge_target@matched"]["ratio"],
             "clf_file_full": sw_out["clf_file_full@matched"]["ratio"],
             "clf_file_perm": sw_out["clf_file_perm@matched"]["ratio"],
             "tactic_true": sw_out["tactic_true@matched"]["ratio"], "tactic_pred": sw_out["tactic_pred@matched"]["ratio"]}
    for k, lab in labellers.items():
        same = lab[I] == lab[J]
        for dest, cl in ((order, cell), (order_fine, cell_fine)):
            r = order_excess(same, LAG, cl, proof_of, jseq.P, n_boot=min(n_boot, 1000), seed=seed)
            # the ratio if every adjacent pair agreed only as often as far pairs at the same content distance
            r["ratio"] = r_obs[k]
            r["ratio_if_order_excess_removed"] = float(r_obs[k] * r["switch_factor"])
            r["ratio_if_order_excess_removed_ci"] = [r_obs[k] * v for v in r["switch_factor_ci"]]
            dest[k] = r
        if k in ("judge", "clf_judge_full", "clf_judge_target", "tactic_pred"):
            curves.append(agreement_by_distance(same, LAG, dfull).assign(labeller=k))
    by_lag = pd.DataFrame({"lag": LAG, "same": labellers["judge"][I] == labellers["judge"][J],
                           "same_clf": labellers["clf_judge_full"][I] == labellers["clf_judge_full"][J],
                           "d": dfull}).groupby("lag").agg(judge=("same", "mean"), classifier=("same_clf", "mean"),
                                                           distance=("d", "mean"), n=("d", "size"))
    agree_curve = pd.concat(curves, ignore_index=True)
    agree_curve.to_csv(out / "order_content_curve.csv", index=False)
    order_out = {"n_pairs": int(len(LAG)), "max_lag": 10, "far_min": 3,
                 "cells": "10 quantiles of full-state cosine distance x 5 of target cosine distance",
                 "by_labeller": order, "cells_fine": "20 x 10 quantiles", "by_labeller_fine": order_fine,
                 "by_lag": by_lag.reset_index().round(4).to_dict("records"),
                 "curve": agree_curve.to_dict("records")}
    log(f"order vs content done ({time.time()-t0:.0f}s): judge matched excess "
        f"{order['judge']['matched_excess']:.3f}, classifier {order['clf_judge_full']['matched_excess']:.3f}")

    # ------------------------------------------------------------ smoothing
    cseq = Sequences(_areas(st, m, name(pred["judge_full"])))
    ck = pd.DataFrame({"proof_id": np.asarray(cseq.proofs)[cseq.pidx], "step": cseq.steps})
    jm = ck.merge(st[KEY + ["judge"]], on=KEY, how="left").judge.to_numpy(object)
    cidx = {a: i for i, a in enumerate(cseq.areas)}
    jy = np.array([cidx.get(a, -1) for a in jm])
    sm = smoothing_curve(cseq, jy, seed=seed)
    sm.to_csv(out / "smoothing_curve.csv", index=False)
    smoothing = {"target": sw_out["judge"]["ratio"], "start_ratio": float(ratio_of(cseq, cseq.y[None])[0]),
                 "needed": needed_s(sm, sw_out["judge"]["ratio"]),
                 "start_agreement": float((cseq.y == jy).mean()), "curve": sm.to_dict("records")}

    # ------------------------------------------------------------ summary, report, figure
    fr = [("judge", "Judges (consensus)", 0, False),
          ("clf_judge_full@matched", "Clf. on judge labels, full", 1, False),
          ("clf_judge_target@matched", "Clf. on judge labels, target", 1, True),
          ("clf_file_full@matched", "Clf. on file area (no judge)", 2, False),
          ("judge@premise_steps", "Judges, premise steps", 0, True),
          ("premise@premise_steps", "Premise labels, same steps", 3, False),
          ("clf_file_perm@matched", "Neg.: clf. on permuted file area", None, False),
          ("tactic_true@matched", "Neg.: tactic, true", None, True),
          ("tactic_pred@matched", "Neg.: clf. on tactic", None, False)]
    figure_rows = [{"key": k, "label": lab, "ratio": sw_out[k]["ratio"], "ci": sw_out[k]["ratio_ci"], "color": c,
                    "hollow": h} for k, lab, c, h in fr]
    S = {"settings": {"n_splits": n_splits, "C": C, "n_boot": n_boot, "seed": seed, "model": "LinearSVC",
                      "features": "TF-IDF (sublinear, fitted per fold, tokens in 2+ training rows) over "
                                  "featurize.lean_tokens", "file_area_map": "configs/premise_msc.yaml, glue on",
                      "n_tactic_classes": N_TACTICS + 1},
         "inputs": {"labels": str(labels), "steps": str(steps), "premise": str(premise), "steps_n": int(len(st)),
                    "proofs_n": int(st.proof_id.nunique()), "files_n": int(st.file_path.nunique()),
                    "consensus_n": int(st.judge.notna().sum()), "judged_n": int(st.judged.sum()),
                    "judge_used": D["judge_used"], "file_area_coverage": float(st.file_area.notna().mean())},
         "classifier_scores": sc, "switches": sw_out, "paired": paired, "attenuation": attenuation,
         "pairs": pairs_out, "overlap": overlap, "order_content": order_out, "smoothing": smoothing, "figure_rows": figure_rows,
         "runtime_s": time.time() - t0}
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(_jsonable(S)))
    if save_predictions:
        pd.DataFrame({"proof_id": st.proof_id, "step": st.step, "fold": fold,
                      **{k: v for k, v in pred.items()}}).to_parquet(out / "predictions.parquet", index=False)
    try:
        write_figure(_jsonable(S), pairs, out, Path(figures) if figures else None)
    except ImportError as e:  # pragma: no cover - figures extra missing
        log(f"no figure: {e}")
    log(f"done in {time.time()-t0:.0f}s -> {out}")
    return S


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.context_free", description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS, help="judge labels (proof_id, step, judge, msc)")
    ap.add_argument("--steps", default=DEFAULT_STEPS, help="steps table with state_before, tactic, file_path")
    ap.add_argument("--premise", default=DEFAULT_PREMISE, help="premise labels (premise-labels output); '' to skip")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES, help="also write context_free.pdf here; '' to skip")
    ap.add_argument("--area-map", default=None, help="Mathlib folder -> MSC table (default configs/premise_msc.yaml)")
    ap.add_argument("--n-splits", type=int, default=5)
    ap.add_argument("--C", type=float, default=0.1, help="LinearSVC regularisation")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--save-predictions", action="store_true")
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.premise or None, a.out, a.figures or None, n_splits=a.n_splits, C=a.C,
        n_boot=a.n_boot, seed=a.seed, area_map=a.area_map, save_predictions=a.save_predictions,
        log=lambda s: print(s, file=sys.stderr, flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
