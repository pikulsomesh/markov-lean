"""A classifier-based area prior for proof search: areas from the judges, not from the MSM.

``python -m markov_lean.classifier_prior train [--labels ...] [--steps ...] [--out ...]``

The MSM prior (``prior_loader.build_area_prior``) reads a goal state's area off label-free
macrostates, which agree poorly with the judges' areas (NMI about 0.05), so a null search
result with it does not test an *area* prior. This prior keeps everything else of the
``area_l0.3`` condition (the same ``AreaPrior`` scoring, mixing weight and switched-off
history terms) and changes only where areas come from:

* ``area_of(state)`` is the class distribution of a calibrated linear classifier trained on
  the judges' consensus step labels, from the goal state alone, featurized as in
  ``context_free`` (TF-IDF over ``featurize.lean_tokens`` of the whole state, sublinear TF,
  tokens in 2+ training rows);
* the area-to-area transition matrix is counted from consecutive consensus-labelled steps
  (step ``t`` and ``t + 1`` of one proof), plus a small pseudocount, row-normalised.

``train`` writes ``<out>/classifier_prior.pkl`` (the fitted featurizer, classifier, class
codes and transition matrix) and ``<out>/classifier_report.json`` (grouped cross-validated
scores, with whole Mathlib files held out, the classes and counts). The search loads it with
``prior_loader.build_classifier_prior``. The ``.pkl`` is a pickle: load only one you trained.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd

from .area_prior import CLOSED_STATES, AreaPrior
from .context_free import count_matrix, file_folds, fold_tfidf, full_tokens, scores

KEY = ["proof_id", "step"]
DEFAULT_LABELS = "results/pilot3/judge/labels.parquet"
DEFAULT_STEPS = "results/pilot3/judge/sample_steps.parquet"
DEFAULT_OUT = "results/pilot3/classifier_prior"
ARTIFACT = "classifier_prior.pkl"
REPORT = "classifier_report.json"
FORMAT = 1


# --------------------------------------------------------------------------- data


def training_table(labels: pd.DataFrame, steps: pd.DataFrame) -> pd.DataFrame:
    """Consensus-labelled steps with their goal state: ``proof_id, step, file_path, state_before, area``.

    Consensus is ``pilot.consensus_labels`` (the rows where the two judges agree, or the table's own
    ``consensus`` rows); whole-proof labels (``step == -1``) are left out, so every row is a step label.
    """
    from .pilot import consensus_labels

    cons, _ = consensus_labels(labels)
    cons = cons[pd.to_numeric(cons["step"]) >= 0][KEY + ["msc"]].copy()
    cons["proof_id"] = cons["proof_id"].astype(str)
    cons["step"] = pd.to_numeric(cons["step"]).astype("int64")
    cons["area"] = cons["msc"].astype(str).str.zfill(2)
    st = steps[KEY + ["file_path", "state_before"]].copy()
    st["proof_id"] = st["proof_id"].astype(str)
    st["step"] = pd.to_numeric(st["step"]).astype("int64")
    st["state_before"] = st["state_before"].fillna("").astype(str)
    st["file_path"] = st["file_path"].fillna("").astype(str)
    st = st.drop_duplicates(KEY)
    out = st.merge(cons.drop_duplicates(KEY)[KEY + ["area"]], on=KEY, how="inner")
    return out.sort_values(KEY).reset_index(drop=True)


def transition_matrix(table: pd.DataFrame, classes: Sequence[str], pseudocount: float = 0.5
                      ) -> tuple[np.ndarray, int]:
    """Row-normalised area-to-area counts over moves from step ``t`` to ``t + 1`` of one proof (both
    labelled), with ``pseudocount`` added to every cell; and the number of moves counted."""
    idx = {c: i for i, c in enumerate(classes)}
    d = table[KEY + ["area"]].sort_values(KEY)
    nxt = d.groupby("proof_id", sort=False).shift(-1)
    ok = (nxt["step"] == d["step"] + 1).to_numpy()
    a = d["area"].map(idx).to_numpy()[ok]
    b = nxt["area"].map(idx).to_numpy()[ok]
    keep = ~(pd.isna(a) | pd.isna(b))
    a, b = a[keep].astype(int), b[keep].astype(int)
    K = len(classes)
    counts = np.full((K, K), float(pseudocount))
    np.add.at(counts, (a, b), 1.0)
    return counts / counts.sum(axis=1, keepdims=True), int(len(a))


# --------------------------------------------------------------------------- model


def make_vectorizer(min_df: int = 2):
    """The search-time featurizer: the same features as ``context_free.count_matrix`` + ``fold_tfidf``."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    return TfidfVectorizer(analyzer=full_tokens, min_df=min_df, sublinear_tf=True, dtype=np.float32)


def make_model(kind: str = "svc", C: float | None = None, seed: int = 0):
    """``svc`` (default): ``context_free``'s LinearSVC (C 0.1), sigmoid-calibrated over 3 folds, fast and as
    accurate as the context-free control; ``logreg``: multinomial logistic regression (slower to fit)."""
    if kind == "logreg":
        from sklearn.linear_model import LogisticRegression

        return LogisticRegression(C=4.0 if C is None else C, max_iter=500, random_state=seed)
    if kind == "svc":
        from sklearn.calibration import CalibratedClassifierCV
        from sklearn.svm import LinearSVC

        return CalibratedClassifierCV(LinearSVC(C=0.1 if C is None else C, random_state=seed), cv=3,
                                      method="sigmoid")
    raise ValueError(f"model must be logreg or svc, not {kind!r}")


def fit_model(X, y: np.ndarray, kind: str = "svc", C: float | None = None, seed: int = 0):
    """Fit ``make_model``; for ``svc`` the 3-fold calibration needs 3 rows per class, so rows of rarer
    classes are left out of that fit (the model then gives those classes probability 0)."""
    if kind == "svc":
        cls, n = np.unique(y, return_counts=True)
        keep = np.isin(y, cls[n >= 3])
        X, y = X[np.flatnonzero(keep)], y[keep]
    return make_model(kind, C, seed).fit(X, y)


def _proba(model, X, K: int) -> np.ndarray:
    """``predict_proba`` over all ``K`` classes (a fold may miss rare ones)."""
    P = np.zeros((X.shape[0], K))
    P[:, model.classes_] = model.predict_proba(X)
    return P


def grouped_cv(table: pd.DataFrame, classes: Sequence[str], *, kind: str = "svc", C: float | None = None,
               n_splits: int = 5, seed: int = 0, min_df: int = 2, log=print) -> dict:
    """Out-of-fold scores with whole Mathlib files held out (``context_free.file_folds``)."""
    from sklearn.metrics import log_loss

    K = len(classes)
    idx = {c: i for i, c in enumerate(classes)}
    y = table["area"].map(idx).to_numpy(np.int64)
    X = count_matrix(table["state_before"].tolist(), full_tokens)
    fold = file_folds(pd.factorize(table["file_path"])[0], n_splits, seed)
    pred = np.full(len(y), -1, dtype=np.int64)
    P = np.zeros((len(y), K))
    for k in range(n_splits):
        te, tr = np.flatnonzero(fold == k), np.flatnonzero(fold != k)
        tf = fold_tfidf(X, tr, min_df=min_df)
        m = fit_model(tf(tr), y[tr], kind, C, seed)
        P[te] = _proba(m, tf(te), K)
        pred[te] = P[te].argmax(axis=1)
        log(f"  fold {k + 1}/{n_splits}: accuracy {np.mean(pred[te] == y[te]):.3f}")
    out = scores(y, pred)
    top = P.max(axis=1)
    out.update(log_loss=float(log_loss(y, np.clip(P, 1e-12, 1.0), labels=list(range(K)))),
               mean_top_probability=float(top.mean()), n_splits=n_splits, grouped_by="file_path",
               n_files=int(table["file_path"].nunique()))
    return out


def train(labels: str | Path = DEFAULT_LABELS, steps: str | Path = DEFAULT_STEPS, out: str | Path = DEFAULT_OUT,
          *, kind: str = "svc", C: float | None = None, n_splits: int = 5, pseudocount: float = 0.5,
          min_df: int = 2, min_class_count: int = 10, seed: int = 0, cv: bool = True, log=print) -> dict:
    """Fit on every consensus-labelled step, write the artifact and the report, return the report.

    Areas with fewer than ``min_class_count`` labelled steps are left out (listed in the report as
    ``dropped_classes``): too few to learn, and calibration needs a few per fold."""
    from .bridges import read_table

    t0 = time.time()
    out = Path(out)
    table = training_table(read_table(labels), read_table(steps))
    if table.empty:
        raise SystemExit(f"no consensus-labelled steps joined {labels} to {steps}")
    counts = table["area"].value_counts()
    dropped = {c: int(n) for c, n in counts[counts < min_class_count].sort_index().items()}
    table = table[~table["area"].isin(dropped)].reset_index(drop=True)
    classes = sorted(table["area"].unique())
    if len(classes) < 2:
        raise SystemExit(f"only {len(classes)} area(s) with {min_class_count}+ labelled steps; need 2")
    log(f"{len(table):,} labelled steps, {table.proof_id.nunique():,} proofs, "
        f"{table.file_path.nunique():,} files, {len(classes)} areas")
    report: dict[str, Any] = {
        "format": FORMAT, "labels": str(labels), "steps": str(steps), "model": kind, "C": C,
        "features": "TF-IDF of context_free.full_tokens (whole goal state), sublinear TF, min_df "
                    f"{min_df}", "n": int(len(table)), "n_proofs": int(table.proof_id.nunique()),
        "classes": classes, "class_counts": {c: int(n) for c, n in table["area"].value_counts().sort_index().items()},
        "dropped_classes": dropped, "min_class_count": min_class_count, "seed": seed,
    }
    if cv and n_splits >= 2:
        log(f"grouped {n_splits}-fold cross-validation ({kind})")
        report["cv"] = grouped_cv(table, classes, kind=kind, C=C, n_splits=n_splits, seed=seed, min_df=min_df,
                                  log=log)
        log(f"  accuracy {report['cv']['accuracy']:.3f} (majority {report['cv']['majority_baseline']:.3f}), "
            f"macro F1 {report['cv']['macro_f1']:.3f} ({time.time() - t0:.0f}s)")
    vec = make_vectorizer(min_df)
    X = vec.fit_transform(table["state_before"].tolist())
    idx = {c: i for i, c in enumerate(classes)}
    model = fit_model(X, table["area"].map(idx).to_numpy(np.int64), kind, C, seed)
    T, n_moves = transition_matrix(table, classes, pseudocount)
    report.update(n_features=int(X.shape[1]), transition_moves=n_moves, transition_pseudocount=pseudocount,
                  transition_stay=float(np.trace(T) / len(classes)), seconds=round(time.time() - t0, 1))
    out.mkdir(parents=True, exist_ok=True)
    art = {"format": FORMAT, "classes": classes, "vectorizer": vec, "model": model, "transition": T,
           "report": report}
    tmp = out / (ARTIFACT + ".tmp")
    with open(tmp, "wb") as f:
        pickle.dump(art, f, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(out / ARTIFACT)
    (out / REPORT).write_text(json.dumps(report, indent=2) + "\n")
    log(f"wrote {out / ARTIFACT} and {out / REPORT} ({time.time() - t0:.0f}s)")
    return report


# --------------------------------------------------------------------------- search time


class ClassifierAreas:
    """``text -> class probabilities`` from a trained artifact (one sparse dot per state)."""

    def __init__(self, vectorizer: Any, model: Any, classes: Sequence[str]) -> None:
        self.vectorizer, self.model, self.classes = vectorizer, model, list(classes)
        self.n_classes = len(self.classes)

    def proba_many(self, texts: Sequence[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.n_classes))
        P = _proba(self.model, self.vectorizer.transform(list(texts)), self.n_classes)
        return P / P.sum(axis=1, keepdims=True)  # float32 features: renormalise in float64

    def __call__(self, text: str) -> np.ndarray:
        return self.proba_many([text])[0]


class ClassifierAreaPrior(AreaPrior):
    """``AreaPrior`` with ``area_of`` read from a classifier instead of MSM centroids.

    Scoring, mixing and the history terms are ``AreaPrior``'s own; the centroids and membership
    passed to it are identity placeholders that ``area_of`` never uses. The text cache is
    cleared by ``reset()`` (between theorems), so memory stays flat over a long run.
    """

    def area_of(self, state_text: str) -> np.ndarray:
        hit = self._cache.get(state_text)
        if hit is None:
            hit = self.featurizer(state_text)
            self._cache[state_text] = hit
        return hit

    def area_scores(self, state_text: str, candidates: Sequence[Any]) -> np.ndarray:
        todo = [state_text] if state_text not in self._cache else []
        for c in candidates:
            nxt = self.next_state(state_text, c)
            if nxt is not None and nxt.strip() not in CLOSED_STATES and nxt not in self._cache:
                todo.append(nxt)
        todo = list(dict.fromkeys(todo))
        if todo:  # one transform for all of this expansion's new states
            for text, p in zip(todo, self.featurizer.proba_many(todo)):
                self._cache[text] = p
        return super().area_scores(state_text, candidates)

    def reset(self) -> None:
        super().reset()
        self._cache.clear()


def load_artifact(model_dir: str | Path) -> dict:
    from .prior_loader import _resolve

    p = _resolve(model_dir)
    f = p / ARTIFACT if p.is_dir() else p
    if not f.exists():
        raise FileNotFoundError(f"{f} not found; train it with `python -m markov_lean.classifier_prior train`")
    with open(f, "rb") as fh:
        art = pickle.load(fh)  # noqa: S301 - a file this project wrote; see module docstring
    if art.get("format") != FORMAT:
        raise ValueError(f"{f} has format {art.get('format')}, expected {FORMAT}; train it again")
    K = len(art["classes"])
    if np.asarray(art["transition"]).shape != (K, K):
        raise ValueError(f"{f}: transition matrix is not {K} x {K}")
    return art


def make_classifier_prior(art: dict, lam: float = 0.3, use_T: bool = True, diversity_alpha: float = 0.0,
                          escape_strength: float = 0.0, **kwargs: Any) -> ClassifierAreaPrior:
    K = len(art["classes"])
    eye = np.eye(K)
    return ClassifierAreaPrior(ClassifierAreas(art["vectorizer"], art["model"], art["classes"]), eye, eye,
                               lam=lam, coarse_T=np.asarray(art["transition"], float) if use_T else None,
                               diversity_alpha=diversity_alpha, escape_strength=escape_strength, **kwargs)


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.classifier_prior",
                                 description="Train the classifier-based area prior for proof search.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train", help="fit the classifier and transition matrix, write the artifact and report")
    t.add_argument("--labels", default=DEFAULT_LABELS, help=f"judge labels table (default {DEFAULT_LABELS})")
    t.add_argument("--steps", default=DEFAULT_STEPS, help=f"steps table with state_before (default {DEFAULT_STEPS})")
    t.add_argument("--out", default=DEFAULT_OUT, help=f"output folder (default {DEFAULT_OUT})")
    t.add_argument("--model", choices=["svc", "logreg"], default="svc")
    t.add_argument("--C", type=float, default=None, help="regularisation (default 0.1 for svc, 4 for logreg)")
    t.add_argument("--folds", type=int, default=5, help="file-grouped CV folds for the report (0: no CV)")
    t.add_argument("--pseudocount", type=float, default=0.5)
    t.add_argument("--seed", type=int, default=0)
    t.add_argument("--if-missing", action="store_true", help="do nothing when the artifact already exists")
    args = ap.parse_args(argv)
    if args.if_missing and (Path(args.out) / ARTIFACT).exists():
        print(f"{Path(args.out) / ARTIFACT} exists; not training again")
        return 0
    train(args.labels, args.steps, args.out, kind=args.model, C=args.C, n_splits=args.folds,
          pseudocount=args.pseudocount, seed=args.seed, cv=args.folds >= 2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
