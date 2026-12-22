"""Next-area prediction on held-out files with labels made one goal at a time: sequence against goal tree.

    python -m markov_lean.next_area_heldout --fetch --out results/robustness/next_area_heldout

No API call.  About ten minutes on a 4-vCPU cloud machine.  With ``--fetch`` the command first runs
``git fetch origin +refs/heads/one-goal-bare-labels:refs/remotes/origin/one-goal-bare-labels``; the labels
are then read straight from that ref with ``git show`` (nothing is checked out), and the ref's commit is
recorded in ``summary.json``, so the same command reruns the analysis when the last labels land.

**Why.**  The next-area evaluation of ``suggest_eval`` feeds its models the areas of past steps from two
Claude judges that labelled each step while reading the whole proof.  Those labels carry context that an
online tool would not have when it predicts the next step.  Here every area is a *one-goal label*: the
Step judge (``stepfun-ai/step-5-preview`` on NVIDIA's API, ``one_goal.py --view goal``) labelled each step
in a request of its own that showed only that step's tactic and the goal before it, with the theorem name,
its statement and every other step hidden (judge ``nim/stepfun-ai/step-5-preview#one_goal_bare``).  The
run covers the 1,000 proofs of ``sample.json``; steps join ``data/repro/pilot_steps.parquet`` on
``(proof_id, step)``.

**Task.**  The labelled steps of a proof, in trace order, are its sequence.  At every labelled step t
after the first, the model gives a distribution over the area of step t.  *Visible at prediction time*
(after the tactic of step t-1 has run, before the tactic of step t is written): the goal states of steps
1..t (the goal of step t is what Lean shows once the tactic of step t-1 has run), the tactics of steps
1..t-1 and the one-goal labels of steps 1..t-1 (an online tool can label each finished step on its own).
*Not visible*: the tactic of step t and its label.  Models (all fitted on training proofs only):

1. **goal text**: the area tagger of ``suggest_tool`` (TF-IDF features of the goal's identifiers,
   multinomial logistic regression) trained on one-goal labels, applied to the goal of step t;
   ``goal text, previous goal`` applies it to the goal of step t-1 (a stricter view);
2. **first-order chain**: P(area of t | one-goal area of t-1), counts plus 0.5;
3. **proof home**: the past one-goal areas of the proof, counted and shrunk to the training marginal (the
   shrinkage tuned on the tuning fold), so the top area is the most frequent past area;
   ``home and excursion`` is the hidden semi-Markov model of ``home_model`` run forward over the past
   one-goal areas;
4. **goal tree**: P(area of t | one-goal area of its *tree parent*), where the parent is the nearest
   labelled ancestor in the goal tree that ``goal_tree.build_tree`` rebuilds from the traced states (the
   step that created the goal step t works on); a step with no linked parent falls back to step t-1;
5. **goal tree + goal text** and 6. **chain + goal text**: geometric mixtures p ~ text^a x seq^b with
   (a, b) tuned on the tuning fold by log loss, so 5 against 6 isolates the tree.

``most frequent area`` (the training marginal) is a reference.

**Splits.**  *By file*: Mathlib files are hashed into five folds as in ``suggest_eval``; fold 0 tunes the
mixture weights and the home shrinkage, and each of folds 1-4 is scored by models fitted on the other four.
*By folder* (harder): each top-level Mathlib folder (``evaluate.folder_label``) is held out in turn and
predicted by models fitted on proofs from all other folders (folders with fewer than 20 sampled proofs are
held out together, as one group); weights are tuned on the proofs of file fold 0 and the scored steps are
those of file folds 1-4, so both splits score exactly the same steps.

**Metrics.**  Top-1 and top-3 accuracy, macro-F1 of the top-1 prediction (the mean F1 over the fixed set of
areas with at least 20 scored steps, so that resamples do not change the set), expected calibration error
(ECE: the share-weighted gap between the top-1 probability and its hit rate over ten equal-width bins), log loss, and top-1 and top-3 accuracy on *switch
steps* (steps whose one-goal area differs from that of the previous labelled step) and on *branch steps*
(steps whose tree parent is not the previous labelled step, where models 4 and 2 read different areas).
Intervals are 95% percentile intervals over bootstrap resamples of proofs (``--n-boot``, default 1,000);
every difference between models is paired on the same resamples.

**Leakage comparison** (``--claude-labels``, on by default): the same models, splits and proofs with the
Claude whole-proof consensus (steps where Haiku 5.5 and Sonnet 5.5 agree) as labels for both past steps
and targets.  These labels saw the whole proof, so the comparison shows how much they flatter the
sequence models; it is scored on its own steps.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``metrics.csv``, ``differences.csv``,
``weights.csv``, ``next_area_heldout.{pdf,png}`` and grayscale and deuteranopia previews; with
``--figures`` also ``<figures>/fig_next_area_heldout.pdf``.  ``PARTIAL.txt`` while one-goal requests
are still unanswered.
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["proof_id", "step"]
LABEL_REF = "origin/one-goal-bare-labels"
# the same labels (blob 1376e67) with the run's sample.json and summary.json, committed on main
REPRO_LABELS = "data/repro/error_persistence/step_one_goal_bare_labels.parquet"
LABEL_BRANCH = "one-goal-bare-labels"
LABEL_DIR = "results/one_goal/stepfun-ai_step-5-preview_goal"
JUDGE_SUFFIX = "#one_goal_bare"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_CLAUDE = "data/repro/pilot_judge_labels.parquet"
DEFAULT_OUT = "results/robustness/next_area_heldout"
DEFAULT_FIGURES = "paper/figures"
FOLDS, TUNE_FOLD = 5, 0
EVAL_FOLDS = tuple(f for f in range(FOLDS) if f != TUNE_FOLD)
BINS = 10
ALPHA = 0.5                                  # pseudo-count of the chains
GRID = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5)
BETAS = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
MIN_F1_STEPS = 20              # macro-F1 averages over areas with at least this many scored steps
MIN_FOLDER_PROOFS = 20         # smaller top-level folders are held out together as one group

MODELS = ["most frequent area", "goal text", "goal text, previous goal", "first-order chain", "proof home",
          "home and excursion", "goal tree", "goal tree + goal text", "chain + goal text"]
MAIN = ["goal text", "first-order chain", "proof home", "goal tree", "goal tree + goal text",
        "chain + goal text"]
PAIRS = [("goal tree", "first-order chain"), ("goal tree + goal text", "chain + goal text"),
         ("goal tree + goal text", "goal text"), ("chain + goal text", "goal text"),
         ("goal text", "first-order chain"), ("proof home", "first-order chain"),
         ("goal tree", "proof home")]
METRICS = ["top1", "top3", "macro_f1", "ece", "log_loss", "switch_top1", "switch_top3", "branch_top1",
           "branch_top3"]
METRIC_NAMES = {"top1": "top-1", "top3": "top-3", "macro_f1": "macro-F1", "ece": "ECE", "log_loss": "log loss",
                "switch_top1": "switch top-1", "switch_top3": "switch top-3", "branch_top1": "branch top-1",
                "branch_top3": "branch top-3"}
SPLITS = {"file": "held out by file", "folder": "held out by top-level folder"}


# --------------------------------------------------------------------------- inputs


def git_show(ref: str, path: str, repo: str = ".") -> bytes:
    return subprocess.run(["git", "-C", repo, "show", f"{ref}:{path}"], capture_output=True, check=True).stdout


def git_fetch(repo: str = ".", branch: str = LABEL_BRANCH) -> None:
    subprocess.run(["git", "-C", repo, "fetch", "-q", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}"],
                   check=True)


def read_label_run(labels: str | None, ref: str, repo: str = ".") -> dict:
    """The one-goal labels, the run's sample and its provenance, from a file or from a git ref."""
    if labels:
        p = Path(labels)
        lab = pd.read_parquet(p)
        from . import one_goal as G

        sample = json.loads(G.run_file(p, "sample.json").read_text())
        st = G.run_file(p, "summary.json")
        status = json.loads(st.read_text()).get("status", {}) if st.exists() else {}
        src = {"labels": str(p), "ref": None, "commit": None}
    else:
        lab = pd.read_parquet(io.BytesIO(git_show(ref, f"{LABEL_DIR}/labels.parquet", repo)))
        sample = json.loads(git_show(ref, f"{LABEL_DIR}/sample.json", repo))
        try:
            status = json.loads(git_show(ref, f"{LABEL_DIR}/summary.json", repo)).get("status", {})
        except Exception:  # an older run without a summary
            status = {}
        sha = subprocess.run(["git", "-C", repo, "rev-parse", ref], capture_output=True, check=True,
                             text=True).stdout.strip()
        date = subprocess.run(["git", "-C", repo, "show", "-s", "--format=%cI", ref], capture_output=True,
                              check=True, text=True).stdout.strip()
        src = {"labels": f"{ref}:{LABEL_DIR}/labels.parquet", "ref": ref, "commit": sha, "commit_date": date}
    return {"labels": lab, "sample": sample, "source": src, "status": status}


def one_goal_areas(lab: pd.DataFrame) -> pd.DataFrame:
    """(proof_id, step, area) of the names-hidden one-goal judge, codes normalised to two digits."""
    from .expert_labels import norm_code

    m = lab[lab["judge"].astype(str).str.endswith(JUDGE_SUFFIX) & (pd.to_numeric(lab["step"]) >= 0)].copy()
    m["proof_id"] = m["proof_id"].astype(str)
    m["step"] = pd.to_numeric(m["step"]).astype("int64")
    m["area"] = m["msc"].map(norm_code)
    return m.dropna(subset=["area"]).drop_duplicates(KEY)[KEY + ["area"]].reset_index(drop=True)


def claude_areas(path: str | Path, proofs: set[str]) -> pd.DataFrame:
    """Claude whole-proof consensus areas (both judges agree) of the given proofs."""
    from .bridges import judge_areas, read_table

    raw = read_table(path)
    raw = raw[raw["proof_id"].astype(str).isin(proofs)]
    a, _ = judge_areas(raw)
    a = a.assign(proof_id=a["proof_id"].astype(str), step=pd.to_numeric(a["step"]).astype("int64"))
    return a[KEY + ["area"]]


def load_steps(path: str | Path, proofs: set[str]) -> pd.DataFrame:
    from .bridges import read_table

    st = read_table(path)
    st = st[st["proof_id"].astype(str).isin(proofs)].copy()
    st["proof_id"] = st["proof_id"].astype(str)
    st["step"] = pd.to_numeric(st["step"]).astype("int64")
    for c in ("state_before", "state_after", "tactic", "file_path"):
        st[c] = st[c].fillna("").astype(str)
    return st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)


# --------------------------------------------------------------------------- labelled steps and the tree


def labelled_table(st: pd.DataFrame, areas: pd.DataFrame, tree: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per labelled step of proofs with two or more labelled steps, in (proof, step) order, with the
    row of the previous labelled step (``prev``), of the nearest labelled ancestor in the goal tree when
    every hop is a real link (``parent``, else -1) and the context the goal-tree model reads (``ctx``: the
    tree parent, else ``prev``)."""
    from . import goal_tree as gt
    from .evaluate import folder_label
    from .retrieval_check import file_fold

    if tree is None:
        tree = gt.build_tree(st, log=lambda *_: None)
    lab = st[KEY].merge(areas, on=KEY, how="left")["area"].to_numpy(object)
    LT = gt.LabelledTree(tree, lab)
    rows = LT.rows
    d = st.iloc[rows][KEY + ["file_path", "state_before", "tactic"]].reset_index(drop=True)
    d["area"] = lab[rows].astype(str)
    d["pidx"] = LT.pidx
    n = len(d)
    first = np.r_[True, LT.pidx[1:] != LT.pidx[:-1]]
    prev = np.where(first, -1, np.arange(n) - 1)
    parent = np.where(LT.real & (LT.cpar >= 0), LT.cpar, -1)
    d["prev"] = prev
    d["parent"] = parent
    d["ctx"] = np.where(parent >= 0, parent, prev)
    d["linked"] = parent >= 0
    d["prev_goal"] = np.where(prev >= 0, d["state_before"].to_numpy(object)[np.maximum(prev, 0)], "")
    d["folder"] = d["file_path"].map(folder_label).fillna("other")
    d["fold"] = [file_fold(f) for f in d["file_path"]]
    return d


# --------------------------------------------------------------------------- models


def normalise(P: np.ndarray) -> np.ndarray:
    P = np.clip(P, 1e-12, None)
    return P / P.sum(1, keepdims=True)


def transition(ctx: np.ndarray, y: np.ndarray, k: int, alpha: float = ALPHA) -> np.ndarray:
    c = np.full((k, k), alpha)
    np.add.at(c, (ctx, y), 1.0)
    return c / c.sum(1, keepdims=True)


def past_counts(y: np.ndarray, pidx: np.ndarray, k: int) -> np.ndarray:
    """Per row, the counts of each area over the earlier rows of the same proof."""
    C = np.zeros((len(y), k))
    first = np.r_[True, pidx[1:] != pidx[:-1]]
    run = np.zeros(k)
    for j in range(len(y)):
        if first[j]:
            run = np.zeros(k)
        C[j] = run
        run = run.copy()
        run[y[j]] += 1
    return C


def home_proba(counts: np.ndarray, marg: np.ndarray, beta: float) -> np.ndarray:
    """Past-area counts shrunk to the training marginal (``marg``: one row per step, or one row for all)."""
    return normalise(counts + beta * np.atleast_2d(marg))


def mixture(text: np.ndarray, seq: np.ndarray, a: float, b: float) -> np.ndarray:
    z = a * np.log(np.clip(text, 1e-12, None)) + b * np.log(np.clip(seq, 1e-12, None))
    z -= z.max(1, keepdims=True)
    return normalise(np.exp(z))


def log_loss(P: np.ndarray, y: np.ndarray) -> float:
    return float(-np.log(np.clip(P[np.arange(len(y)), y], 1e-12, None)).mean())


def tune_mixture(text: np.ndarray, seq: np.ndarray, y: np.ndarray) -> dict:
    best = None
    for a in GRID:
        for b in GRID:
            if a == 0 and b == 0:
                continue
            ll = log_loss(mixture(text, seq, a, b), y)
            if best is None or ll < best["log_loss"] - 1e-12:
                best = {"a": a, "b": b, "log_loss": ll}
    return best


def tune_home(counts: np.ndarray, marg: np.ndarray, y: np.ndarray) -> dict:
    lls = {b: log_loss(home_proba(counts, marg, b), y) for b in BETAS}
    b = min(lls, key=lambda x: (lls[x], x))
    return {"beta": b, "log_loss": lls[b]}


def fit_predict(d: pd.DataFrame, y: np.ndarray, train: np.ndarray, test: np.ndarray, k: int,
                home_excursion: bool = True) -> dict:
    """Base predictions for the target rows ``test`` (rows with a previous labelled step) from models fitted
    on the labelled rows ``train`` (whole training proofs)."""
    from .suggest_tool import Tagger, m2_filter

    prev, ctx = d["prev"].to_numpy(), d["ctx"].to_numpy()
    tr_t = train[prev[train] >= 0]
    out = {}
    marg = (np.bincount(y[tr_t], minlength=k) + ALPHA) / (len(tr_t) + k * ALPHA)
    out["most frequent area"] = np.tile(marg, (len(test), 1))
    tagger = Tagger(k).fit(d["state_before"].to_numpy(object)[train].tolist(), y[train])
    out["goal text"] = tagger.proba(d["state_before"].to_numpy(object)[test].tolist())
    out["goal text, previous goal"] = tagger.proba(d["prev_goal"].to_numpy(object)[test].tolist())
    out["first-order chain"] = transition(y[prev[tr_t]], y[tr_t], k)[y[prev[test]]]
    out["goal tree"] = transition(y[ctx[tr_t]], y[tr_t], k)[y[ctx[test]]]
    out["_marg"] = marg
    if home_excursion:
        from .home_model import D_MAX, HomeExcursion

        pidx = d["pidx"].to_numpy()

        def seqs(rows):
            ps = np.unique(pidx[rows])
            sq = [y[pidx == p] for p in ps]
            fo = [d["folder"].to_numpy(object)[pidx == p][0] for p in ps]
            return ps, sq, fo

        _, sq, fo = seqs(train)
        m2 = HomeExcursion(k, D_MAX).fit(sq, fo)
        ps, sq_te, fo_te = seqs(test)
        filt = m2_filter(m2, sq_te, fo_te)
        pred = {p: f[1] for p, f in zip(ps, filt)}
        # row t of a proof (t >= 1) is the (t-1)-th next-step prediction
        pos = d.groupby("pidx").cumcount().to_numpy()
        out["home and excursion"] = normalise(np.stack([pred[pidx[j]][pos[j] - 1] for j in test]))
    return out


def folder_groups(d: pd.DataFrame, min_proofs: int = MIN_FOLDER_PROOFS) -> pd.Series:
    """Top-level folder of each row; folders with fewer than ``min_proofs`` proofs are held out together."""
    n = d.drop_duplicates("pidx")["folder"].value_counts()
    small = set(n[n < min_proofs].index)
    return d["folder"].where(~d["folder"].isin(small), "other folders")


def split_groups(d: pd.DataFrame, split: str) -> np.ndarray:
    return d["fold"].to_numpy() if split == "file" else pd.factorize(folder_groups(d))[0]


def run_split(d: pd.DataFrame, y: np.ndarray, k: int, split: str, home_excursion: bool = True,
              say=print) -> dict:
    """Held-out predictions of every model for every target row, and the tuned weights."""
    groups = split_groups(d, split)
    prev = d["prev"].to_numpy()
    target = np.flatnonzero(prev >= 0)
    n = len(d)
    base: dict[str, np.ndarray] = {}
    counts = past_counts(y, d["pidx"].to_numpy(), k)
    margs = np.zeros((n, k))
    for g in np.unique(groups):
        t0 = time.time()
        test = target[groups[target] == g]
        if not len(test):
            continue
        train = np.flatnonzero(groups != g)
        if not (prev[train] >= 0).any():
            continue
        res = fit_predict(d, y, train, test, k, home_excursion)
        margs[test] = res.pop("_marg")
        for name, P in res.items():
            base.setdefault(name, np.full((n, k), np.nan))[test] = P
        say(f"next-area: {split} split, group {g}: {len(train)} training steps, {len(test)} targets "
            f"({time.time() - t0:.0f}s)")
    # rows whose group had no training data (a folder holding every proof) stay unpredicted
    ok = np.isfinite(base["goal text"][:, 0])
    target = target[ok[target]]
    tune = target[d["fold"].to_numpy()[target] == TUNE_FOLD]
    w_home = tune_home(counts[tune], margs[tune], y[tune])
    P = {name: base[name] for name in base}
    P["proof home"] = np.full((n, k), np.nan)
    P["proof home"][target] = home_proba(counts[target], margs[target], w_home["beta"])
    weights = {"proof home": w_home}
    for name, seq in (("goal tree + goal text", "goal tree"), ("chain + goal text", "first-order chain")):
        w = tune_mixture(base["goal text"][tune], base[seq][tune], y[tune])
        weights[name] = w
        P[name] = np.full((n, k), np.nan)
        P[name][target] = mixture(base["goal text"][target], base[seq][target], w["a"], w["b"])
    return {"P": P, "target": target, "weights": weights}


# --------------------------------------------------------------------------- metrics


def boot_matrix(n_proofs: int, n_boot: int, seed: int) -> np.ndarray:
    """(n_boot + 1, n_proofs) resample counts; row 0 is the full sample."""
    rng = np.random.default_rng(seed)
    W = np.ones((n_boot + 1, n_proofs))
    for b in range(1, n_boot + 1):
        W[b] = np.bincount(rng.integers(0, n_proofs, n_proofs), minlength=n_proofs)
    return W


def metric_draws(P: np.ndarray, y: np.ndarray, sw: np.ndarray, branch: np.ndarray, pidx: np.ndarray,
                 W: np.ndarray, min_f1: int = MIN_F1_STEPS) -> dict[str, np.ndarray]:
    """Every metric under every resample (``W``: resample counts per proof; ``pidx`` 0..W.shape[1]-1).
    Macro-F1 averages over a fixed set of areas, those with at least ``min_f1`` scored steps (0: every area
    true or predicted in the full sample), so the set does not change from one resample to the next."""
    n, k = P.shape
    Pn = W.shape[1]
    ar = np.arange(n)
    order = np.argsort(-P, axis=1, kind="stable")
    top = order[:, 0]
    hit1 = (top == y).astype(float)
    hit3 = (order[:, :3] == y[:, None]).any(1).astype(float)
    conf = P[ar, top]
    logp = np.log(np.clip(P[ar, y], 1e-12, None))

    def per_proof(v):
        return np.bincount(pidx, weights=v, minlength=Pn)

    def ratio(num, den):
        a, b = W @ per_proof(num), W @ per_proof(den)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(b > 0, a / b, np.nan)

    one = np.ones(n)
    out = {"top1": ratio(hit1, one), "top3": ratio(hit3, one), "log_loss": -ratio(logp, one),
           "switch_top1": ratio(hit1 * sw, sw.astype(float)), "switch_top3": ratio(hit3 * sw, sw.astype(float)),
           "branch_top1": ratio(hit1 * branch, branch.astype(float)),
           "branch_top3": ratio(hit3 * branch, branch.astype(float))}
    # macro-F1: per area 2 TP / (predicted + true), averaged over areas predicted or true in the resample
    M = np.zeros((Pn, k, 3))
    np.add.at(M, (pidx, y, 0), hit1)
    np.add.at(M, (pidx, top, 1), 1.0)
    np.add.at(M, (pidx, y, 2), 1.0)
    S = np.einsum("bp,pkc->bkc", W, M)
    keep = np.bincount(y, minlength=k) >= min_f1 if min_f1 else (M[..., 1] + M[..., 2]).sum(0) > 0
    den = S[..., 1] + S[..., 2]
    with np.errstate(invalid="ignore", divide="ignore"):
        f1 = np.where(den > 0, 2 * S[..., 0] / den, 0.0)
    out["macro_f1"] = f1[:, keep].mean(1)
    # ECE of the top-1 probability, ten equal-width bins
    b = np.minimum((conf * BINS).astype(int), BINS - 1)
    E = np.zeros((Pn, BINS))
    np.add.at(E, (pidx, b), hit1 - conf)
    out["ece"] = np.abs(W @ E).sum(1) / (W @ per_proof(one))
    return out


def interval(draws: np.ndarray) -> dict:
    b = draws[1:][np.isfinite(draws[1:])]
    lo, hi = np.percentile(b, [2.5, 97.5]) if len(b) else (np.nan, np.nan)
    return {"est": float(draws[0]), "lo": float(lo), "hi": float(hi)}


def score(runs: dict, d: pd.DataFrame, y: np.ndarray, n_boot: int, seed: int) -> dict:
    """Metrics with intervals per split and model, and paired differences, on the target rows of file folds
    1-4 that every split predicted (the same steps for every split and model)."""
    prev = d["prev"].to_numpy()
    rows = None
    for r in runs.values():
        t = r["target"][np.isin(d["fold"].to_numpy()[r["target"]], EVAL_FOLDS)]
        rows = t if rows is None else np.intersect1d(rows, t)
    pid = d["pidx"].to_numpy()[rows]
    pidx = pd.factorize(pid)[0]
    W = boot_matrix(int(pidx.max()) + 1, n_boot, seed)
    yy = y[rows]
    sw = (y[rows] != y[prev[rows]]).astype(float)
    branch = (d["parent"].to_numpy()[rows] >= 0) & (d["parent"].to_numpy()[rows] != prev[rows])
    branch = branch.astype(float)
    res = {"steps": int(len(rows)), "proofs": int(pidx.max()) + 1,
           "f1_areas": int((np.bincount(yy) >= MIN_F1_STEPS).sum()), "switch_steps": int(sw.sum()),
           "branch_steps": int(branch.sum()), "branch_switch_steps": int((branch * sw).sum()),
           "linked_share": float(d["linked"].to_numpy()[rows].mean()), "splits": {}}
    for split, r in runs.items():
        draws = {m: metric_draws(r["P"][m][rows], yy, sw, branch, pidx, W) for m in r["P"]}
        met = {m: {k: interval(v) for k, v in dm.items()} for m, dm in draws.items()}
        diff = {f"{a} minus {b}": {k: interval(draws[a][k] - draws[b][k]) for k in METRICS}
                for a, b in PAIRS if a in draws and b in draws}
        res["splits"][split] = {"metrics": met, "differences": diff, "weights": r["weights"]}
    # the folder split against the file split, model by model, on the same resamples
    if {"file", "folder"} <= set(runs):
        res["folder_minus_file"] = {}
        for m in runs["file"]["P"]:
            a = metric_draws(runs["folder"]["P"][m][rows], yy, sw, branch, pidx, W)
            b = metric_draws(runs["file"]["P"][m][rows], yy, sw, branch, pidx, W)
            res["folder_minus_file"][m] = {k: interval(a[k] - b[k]) for k in ("top1", "top3", "switch_top1")}
    return res


# --------------------------------------------------------------------------- one label set end to end


def analyse(st: pd.DataFrame, areas: pd.DataFrame, n_boot: int, seed: int, splits=("file", "folder"),
            home_excursion: bool = True, tree: pd.DataFrame | None = None, say=print) -> dict:
    d = labelled_table(st, areas, tree)
    codes = sorted(d["area"].unique())
    y = d["area"].map({c: i for i, c in enumerate(codes)}).to_numpy()
    k = len(codes)
    prev = d["prev"].to_numpy()
    tgt = prev >= 0
    desc = {"labelled_steps": int(len(d)), "proofs": int(d["pidx"].nunique()), "areas": codes,
            "targets": int(tgt.sum()), "switch_rate": float((y[tgt] != y[prev[tgt]]).mean()),
            "linked_share": float(d["linked"].to_numpy()[tgt].mean()),
            "branch_share": float(((d["parent"].to_numpy() >= 0) & (d["parent"].to_numpy() != prev))[tgt].mean()),
            "folders": {str(k_): int(v) for k_, v in d.drop_duplicates("pidx")["folder"].value_counts().items()},
            "files": int(d["file_path"].nunique())}
    pr = d["prev"].to_numpy()
    desc["proofs_with_switch"] = float(pd.Series((y != np.where(pr >= 0, y[np.maximum(pr, 0)], y))).groupby(
        d["pidx"]).any().mean())
    runs = {s: run_split(d, y, k, s, home_excursion, say=say) for s in splits}
    res = score(runs, d, y, n_boot, seed)
    res["data"] = desc
    return res


# --------------------------------------------------------------------------- report


def fmt(x: dict, d: int = 3, pct: bool = False) -> str:
    if not np.isfinite(x["est"]):
        return "n/a"
    f = (lambda v: f"{100 * v:.1f}") if pct else (lambda v: f"{v:.{d}f}")
    return f"{f(x['est'])} [{f(x['lo'])}, {f(x['hi'])}]"


def table(res: dict, split: str, models: list[str], metrics: list[str]) -> list[str]:
    S = res["splits"][split]["metrics"]
    lines = ["| model | " + " | ".join(METRIC_NAMES[m] for m in metrics) + " |",
             "|---|" + "---|" * len(metrics)]
    for m in models:
        if m in S:
            lines.append(f"| {m} | " + " | ".join(fmt(S[m][x]) for x in metrics) + " |")
    return lines


def diff_table(res: dict, split: str, metrics: list[str]) -> list[str]:
    D = res["splits"][split]["differences"]
    lines = ["| difference | " + " | ".join(METRIC_NAMES[m] for m in metrics) + " |",
             "|---|" + "---|" * len(metrics)]
    for name, v in D.items():
        lines.append(f"| {name} | " + " | ".join(fmt(v[x]) for x in metrics) + " |")
    return lines


def headline(S: dict) -> list[str]:
    R = S["one_goal"]
    out = []
    for split in R["splits"]:
        M = R["splits"][split]["metrics"]
        D = R["splits"][split]["differences"]
        out.append(f"{SPLITS[split]}: top-1 goal text {fmt(M['goal text']['top1'])}, first-order chain "
                   f"{fmt(M['first-order chain']['top1'])}, goal tree {fmt(M['goal tree']['top1'])}, goal tree + "
                   f"goal text {fmt(M['goal tree + goal text']['top1'])}, chain + goal text "
                   f"{fmt(M['chain + goal text']['top1'])}")
        g = D["goal tree minus first-order chain"]
        h = D["goal tree + goal text minus chain + goal text"]
        out.append(f"{SPLITS[split]}: goal tree minus chain top-1 {fmt(g['top1'])} (branch steps "
                   f"{fmt(g['branch_top1'])}); with goal text {fmt(h['top1'])} (branch steps {fmt(h['branch_top1'])})")
    return out


def markdown(S: dict) -> str:
    R = S["one_goal"]
    src = S["source"]
    D = R["data"]
    L = ["# Next area on held-out files, with labels made one goal at a time", ""]
    if S.get("partial"):
        L += [f"**PARTIAL**: {S['partial']}", ""]
    L += [f"Command: `{S['command']}` ({S['seconds']:.0f} s). No API call.", "",
          f"Labels: `{src['labels']}`" + (f", branch commit `{src['commit']}` ({src.get('commit_date', '')})"
                                           if src.get("commit") else "") + ". "
          f"Judge `nim/stepfun-ai/step-5-preview{JUDGE_SUFFIX}`: one request per step showing only that step's tactic "
          f"and the goal before it (theorem name, statement and other steps hidden). "
          f"{S['run']['labelled']} of {S['run']['requested']} one-goal requests labelled. Steps: `{S['steps']}`.", "",
          "## Setup", "",
          f"{D['proofs']} proofs from {D['files']} Mathlib files with two or more labelled steps; {D['labelled_steps']} "
          f"labelled steps, {D['targets']} prediction targets (every labelled step after a proof's first), "
          f"{len(D['areas'])} areas (two-digit MSC 2020 codes). With one-goal labels {100 * D['switch_rate']:.1f}% of "
          f"targets change area from the previous labelled step and {100 * D['proofs_with_switch']:.1f}% of proofs "
          f"change area at least once. "
          f"{100 * D['linked_share']:.1f}% of targets have a linked parent in the goal tree; for "
          f"{100 * D['branch_share']:.1f}% (*branch steps*) that parent is not the previous labelled step, so the "
          f"goal-tree and chain models read different areas.", "",
          "Visible when predicting step t: the goal states of steps 1..t (the goal of step t is shown once the "
          "tactic of step t-1 has run), the tactics of steps 1..t-1 and the one-goal labels of steps 1..t-1. Not "
          "visible: the tactic of step t and its label. No model reads a Claude label.", "",
          f"Scored steps: {R['steps']} targets in {R['proofs']} proofs of file folds 1-4 ({R['switch_steps']} switch "
          f"steps, {R['branch_steps']} branch steps, {R['branch_switch_steps']} both), the same steps for both "
          "splits. *By file*: each fold scored by models fitted on the other four, fold 0 tunes. *By folder*: each "
          "top-level Mathlib folder predicted by models fitted on all other folders (folders with fewer than "
          f"{MIN_FOLDER_PROOFS} sampled proofs held out together as one group); weights tuned on the steps of "
          "file fold 0, which are never scored. Brackets: 95% percentile intervals over "
          f"{S['n_boot']} bootstrap resamples of proofs; differences are paired on the same resamples.", "",
          "*Switch*: target whose one-goal area differs from the previous labelled step's. *Branch*: target whose "
          "tree parent is not the previous labelled step. *Macro-F1*: mean F1 of the top-1 prediction over the "
          f"{R['f1_areas']} areas with at least {MIN_F1_STEPS} scored steps (a fixed set, so resamples do not change it); areas cluster in few proofs, so its bootstrap "
          "distribution is skewed and the estimate can sit near the upper end of its interval. "
          "*ECE*, expected calibration error: gap between top-1 "
          "probability and hit rate over ten equal-width bins, weighted by their share of steps.", ""]
    for split in R["splits"]:
        L += [f"## One-goal labels, {SPLITS[split]}", ""]
        L += table(R, split, MODELS, ["top1", "top3", "macro_f1", "ece", "log_loss"]) + [""]
        L += table(R, split, MODELS, ["switch_top1", "switch_top3", "branch_top1", "branch_top3"]) + [""]
        L += ["Paired differences:", ""] + diff_table(R, split, ["top1", "top3", "switch_top1", "branch_top1",
                                                                  "log_loss"]) + [""]
        W = R["splits"][split]["weights"]
        L += ["Tuned on file fold 0: " + "; ".join(
            f"{n}: a = {w['a']}, b = {w['b']}" if "a" in w else f"{n}: shrinkage {w['beta']}" for n, w in W.items())
            + " (mixtures: p proportional to text^a times sequence^b).", ""]
    if "folder_minus_file" in R:
        L += ["## Folder split minus file split (same steps, paired)", "",
              "| model | top-1 | top-3 | switch top-1 |", "|---|---|---|---|"]
        for m, v in R["folder_minus_file"].items():
            L.append(f"| {m} | {fmt(v['top1'])} | {fmt(v['top3'])} | {fmt(v['switch_top1'])} |")
        L.append("")
    if S.get("claude"):
        C = S["claude"]
        CD = C["data"]
        L += ["## Leakage comparison: Claude whole-proof consensus labels", "",
              "The same models, splits and proofs, with the Claude consensus (steps where both Claude judges agree; "
              "each judge read the whole proof) as labels for past steps and targets. These labels carry context an "
              "online tool would not have; scored on their own steps, so the step sets differ from the tables above.",
              "",
              f"{CD['proofs']} proofs, {CD['targets']} targets, {len(CD['areas'])} areas; "
              f"{100 * CD['switch_rate']:.1f}% of targets switch; scored: {C['steps']} targets "
              f"({C['switch_steps']} switch steps, {C['branch_steps']} branch steps).", ""]
        for split in C["splits"]:
            L += [f"### Consensus labels, {SPLITS[split]}", ""]
            L += table(C, split, MODELS, ["top1", "top3", "macro_f1", "ece", "switch_top1", "branch_top1"]) + [""]
            L += diff_table(C, split, ["top1", "switch_top1", "branch_top1"]) + [""]
    L += ["## Headline", ""] + [f"- {h}" for h in S["headline"]] + [""]
    return "\n".join(L)


def rows_csv(S: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    met, dif, wts = [], [], []
    for lab in ("one_goal", "claude"):
        R = S.get(lab)
        if not R:
            continue
        for split, X in R["splits"].items():
            for m, v in X["metrics"].items():
                for key, x in v.items():
                    met.append({"labels": lab, "split": split, "model": m, "metric": key, **x})
            for m, v in X["differences"].items():
                for key, x in v.items():
                    dif.append({"labels": lab, "split": split, "difference": m, "metric": key, **x})
            for m, w in X["weights"].items():
                wts.append({"labels": lab, "split": split, "model": m, **w})
    return pd.DataFrame(met), pd.DataFrame(dif), pd.DataFrame(wts)


# --------------------------------------------------------------------------- figure


# proof home is shown as "proof mix": "home area" names only the hidden state of the home-and-excursion model.
FIG_MODELS = [("goal text", "goal text"), ("first-order chain", "chain"), ("proof home", "proof mix"),
              ("goal tree", "goal tree"), ("goal tree + goal text", "tree + text"),
              ("chain + goal text", "chain + text")]


def _hbar(ax, ys, vals, role, dy, fill=None):
    c, mk = role
    for yy, v in zip(ys, vals):
        ax.errorbar(v["est"], yy + dy, xerr=[[v["est"] - v["lo"]], [v["hi"] - v["est"]]], fmt=mk, color=c,
                    mfc=fill or c, ms=4, capsize=1.5, lw=1)


def draw(S: dict, out: Path, figures: str | Path | None = None) -> None:
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    from . import style

    R = S["one_goal"]
    splits = list(R["splits"])
    roles = {"file": style.ROLE["result"], "folder": style.ROLE["baseline"]}
    off = {"file": -0.14, "folder": 0.14}
    names = [lab for _, lab in FIG_MODELS]
    y = np.arange(len(FIG_MODELS))[::-1]
    with style.context():
        fig, axes = plt.subplots(2, 2, figsize=(style.TEXT_WIDTH, 4.4), layout="constrained")
        axes = axes.ravel()
        for ax, metric, xl in ((axes[0], "top1", "top-1 accuracy, all steps"),
                               (axes[1], "switch_top1", "top-1 accuracy, switch steps")):
            for s in splits:
                M = R["splits"][s]["metrics"]
                _hbar(ax, y, [M[m][metric] for m, _ in FIG_MODELS], roles[s], off[s])
            ax.set_yticks(y, names)
            ax.set_xlabel(xl)
            # v21: the axis fits the data (rounded out to 0.05) instead of running from 0 to 1
            vals = [R["splits"][s]["metrics"][m][metric] for s in splits for m, _ in FIG_MODELS]
            lo = min(v["lo"] for v in vals)
            hi = max(v["hi"] for v in vals)
            ax.set_xlim(max(0.0, np.floor(lo / 0.05 - 0.2) * 0.05), min(1.0, np.ceil(hi / 0.05 + 0.2) * 0.05))
            ax.xaxis.set_major_locator(plt.MultipleLocator(0.1))
            ax.set_ylim(-0.6, len(FIG_MODELS) - 0.4)
        axes[0].legend([Line2D([], [], marker=roles[s][1], color=roles[s][0], ls="") for s in splits],
                       ["by file" if s == "file" else "by folder" for s in splits], frameon=False,
                       loc="lower left", handletextpad=0.1, borderaxespad=0.1)
        # C: goal tree minus chain, without and with goal text, on all, branch and switch steps
        ax = axes[2]
        rows = [("goal tree minus first-order chain", "top1", "tree - chain, all"),
                ("goal tree minus first-order chain", "branch_top1", "tree - chain, branch"),
                ("goal tree minus first-order chain", "switch_top1", "tree - chain, switch"),
                ("goal tree + goal text minus chain + goal text", "top1", "with text, all"),
                ("goal tree + goal text minus chain + goal text", "branch_top1", "with text, branch"),
                ("goal tree + goal text minus chain + goal text", "switch_top1", "with text, switch")]
        yc = np.arange(len(rows))[::-1]
        for s in splits:
            D = R["splits"][s]["differences"]
            _hbar(ax, yc, [D[name][met] for name, met, _ in rows], roles[s], off[s])
        ax.axvline(0, **style.REFERENCE_LINE)
        ax.set_yticks(yc, [lab.replace(" - ", " \u2212 ") for *_, lab in rows])
        ax.set_xlabel("paired difference in top-1")
        ax.set_ylim(-0.6, len(rows) - 0.4)
        # D: one-goal against whole-proof labels, held out by file, all steps (filled) and switch steps (open)
        ax = axes[3]
        C = S.get("claude")
        sets = [(R, style.ROLE["result"], -0.14)] + ([(C, style.ROLE["control"], 0.14)] if C else [])
        for X, role, dy in sets:
            M = X["splits"]["file"]["metrics"]
            _hbar(ax, y, [M[m]["top1"] for m, _ in FIG_MODELS], role, dy)
            _hbar(ax, y, [M[m]["switch_top1"] for m, _ in FIG_MODELS], role, dy, fill="white")
        ax.set_yticks(y, names)
        ax.set_xlim(0, 1)
        ax.set_ylim(-0.6, len(FIG_MODELS) - 0.4)
        ax.set_xlabel("top-1 accuracy, held out by file")
        handles = [Line2D([], [], marker="o", color=style.ROLE["result"][0], ls=""),
                   Line2D([], [], marker="D", color=style.ROLE["control"][0], ls=""),
                   Line2D([], [], marker="o", color=style.COLORS["gray_dark"], mfc="white", ls="")]
        ax.legend(handles, ["one-goal labels", "whole-proof labels", "switch steps (open)"], frameon=False,
                  loc="upper left", bbox_to_anchor=(1.0, 1.0), handletextpad=0.1, borderaxespad=0.1)
        style.panel_labels(axes, xs=[-0.42, -0.42, -0.62, -0.42])
    style.save(fig, out / "next_area_heldout")
    style.check(fig, out / "next_area_heldout")
    if figures:
        style.save(fig, Path(figures) / "fig_next_area_heldout", png=False)
    plt.close(fig)


# --------------------------------------------------------------------------- driver


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    return o


def run(labels: str | None = None, ref: str = LABEL_REF, steps: str = DEFAULT_STEPS,
        claude: str | None = DEFAULT_CLAUDE, out: str | Path = DEFAULT_OUT, figures: str | None = DEFAULT_FIGURES,
        n_boot: int = 1000, seed: int = 0, home_excursion: bool = True, repo: str = ".", command: str = "",
        say=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    L = read_label_run(labels, ref, repo)
    areas = one_goal_areas(L["labels"])
    proofs = set(map(str, L["sample"]["proof_ids"]))
    areas = areas[areas["proof_id"].isin(proofs)]
    requested = sum(1 for u in L["sample"].get("unit_keys", []) if "|one_goal|" in u)
    labelled = int(L["labels"]["judge"].astype(str).str.endswith(JUDGE_SUFFIX).sum())
    say(f"next-area: {len(areas)} one-goal labels of {len(proofs)} proofs ({labelled} of {requested} requests)")
    st = load_steps(steps, proofs)
    from . import goal_tree as gt

    tree = gt.build_tree(st, log=say)
    # Requests that ended for good (e.g. the answer ran past the token limit) count as answered: the
    # run is complete when every request has a final status, not when every request has a label.
    answered = max(labelled, sum(int(v) for v in L.get("status", {}).get("proofs:one_goal", {}).values()))
    S = {"source": L["source"], "steps": str(steps), "n_boot": n_boot, "seed": seed,
         "run": {"requested": requested, "labelled": labelled, "answered": answered, "proofs": len(proofs)},
         "partial": (f"{answered} of {requested} one-goal requests answered; rerun when the rest land"
                     if requested and answered < requested else None),
         "command": command or "python -m markov_lean.next_area_heldout --fetch"}
    S["one_goal"] = analyse(st, areas, n_boot, seed, home_excursion=home_excursion, tree=tree, say=say)
    if claude:
        say("next-area: leakage comparison with the Claude whole-proof consensus")
        S["claude"] = analyse(st, claude_areas(claude, proofs), n_boot, seed, home_excursion=home_excursion,
                              tree=tree, say=say)
    S["headline"] = headline(S)
    S["seconds"] = time.time() - t0
    S = _jsonable(S)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    met, dif, wts = rows_csv(S)
    met.to_csv(out / "metrics.csv", index=False)
    dif.to_csv(out / "differences.csv", index=False)
    wts.to_csv(out / "weights.csv", index=False)
    (out / "REPORT.md").write_text(markdown(S))
    partial = out / "PARTIAL.txt"
    if S["partial"]:
        partial.write_text(S["partial"] + "\n")
    elif partial.exists():
        partial.unlink()
    draw(S, out, figures)
    for h in S["headline"]:
        say(h)
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", help="a local labels.parquet (with sample.json beside it, or <stem>_sample.json) "
                                     f"instead of --ref (default {REPRO_LABELS} when it exists and --fetch is not given)")
    ap.add_argument("--ref", default=LABEL_REF, help="git ref holding the one-goal labels")
    ap.add_argument("--fetch", action="store_true", help=f"git fetch the {LABEL_BRANCH} branch first")
    ap.add_argument("--repo", default=".", help="git repository to read --ref from")
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--claude-labels", default=DEFAULT_CLAUDE, help="Claude labels for the leakage comparison ('' skips)")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES, help="also write fig_next_area_heldout.pdf here ('' skips)")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-home-excursion", action="store_true", help="skip the home-and-excursion model")
    ap.add_argument("--redraw", action="store_true", help="only rewrite REPORT.md and the figure from --out/summary.json")
    a = ap.parse_args(argv)
    if a.redraw:
        S = json.loads((Path(a.out) / "summary.json").read_text())
        (Path(a.out) / "REPORT.md").write_text(markdown(S))
        draw(S, Path(a.out), a.figures or None)
        return 0
    if a.labels is None and not a.fetch and Path(REPRO_LABELS).exists():
        a.labels = REPRO_LABELS
    if a.fetch and not a.labels:
        git_fetch(a.repo)
    cmd = "python -m markov_lean.next_area_heldout " + " ".join(argv if argv is not None else sys.argv[1:])
    run(a.labels, a.ref, a.steps, a.claude_labels or None, a.out, a.figures or None, a.n_boot, a.seed,
        not a.no_home_excursion, a.repo, cmd.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
