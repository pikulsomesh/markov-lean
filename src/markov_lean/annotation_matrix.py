"""How much do the headline numbers depend on who labels the steps and what the labeller is shown?

    PYTHONPATH=src python -m markov_lean.annotation_matrix --out results/reframe/annotation_matrix \\
        [--n-boot 1000] [--seed 0] [--parts matrix,families,projects,classifier]

Free: no API call, CPU only.  Every step-level label set in the repository is a *label set*: a judge (a
language model, or the expert) read in one *context*:

* ``A``: the whole proof in one request (the production setting);
* ``As``: the whole proof with its steps shown in a shuffled order (the reading-order control);
* ``B``: one goal per request, with the theorem name and statement;
* ``C``: one goal per request, names and statement hidden (only the goal and the tactic).

Label sets live in a small registry (``REGISTRY``, ``register``; ``--add`` on the command line), so a new
judge or context is one more entry: a key, a judge name, a context, the proof sample it belongs to and a
loader that returns ``proof_id, step, area``.  Five parts:

1. **Annotation matrix.**  For every pair of label sets on the steps both labelled: step agreement (micro:
   pooled over steps; macro: mean over MSC classes of the per-class overlap, i.e. macro-F1 between the two
   labellings) and Cohen's kappa; for two label sets that both label whole sequences, the difference of the
   sequence metrics on the shared steps (for the same judge read in context A and in B or C this is the
   whole-proof minus one-goal gap).  For every label set alone: switch prevalence (share of proofs with two
   or more labelled steps that change area), the off-main-area share (labelled steps outside the proof's
   most frequent area; micro over steps, macro over proofs), the switch rate and the raw ratio (switch rate
   over the rate expected if each proof's own areas were shuffled; micro pooled over moves, macro the mean
   over proofs as in ``projects_compare``), the within-proof matched ratio ``rho_wp``
   (``confound.matched_ratio``, all-three-measures and cosine cells), the expert-calibrated ``rho_wp`` where
   ``calibration.py`` supports it (the Claude consensus), and the judge's accuracy and macro-F1 on the
   statement-level gold problems of ``judge_families`` (where that judge was scored).
2. **Per-judge recompute.**  The headline numbers from Haiku alone, Sonnet alone and their consensus, on the
   pilot and (from part 4) on the research projects.
3. **Leave one family out** on the gold problems that all seven judges of ``judge_families`` labelled:
   plurality-vote accuracy (a tie gives fractional credit, the chance a random tie-break is right) and the
   agreement of the judges' errors (Fleiss' kappa, mean pairwise Cohen's kappa) with each model family
   dropped in turn (the Claude family is Haiku and Sonnet together).
4. **Leave one project out.**  The research projects of ``projects_compare`` under its rules (Claude
   consensus, nested parents dropped, proofs of 8 or more tactics): per-project prevalence, raw ratio and
   ``rho_wp``, and the pooled values over the research projects (and over every project, Mathlib included)
   with each research project dropped in turn.  The project label tables come from ``data/repro/case_labels``
   (copied from the case-labels branch), else read-only from the tag ``archive/mac-results`` (``git show``) when
   ``--cases-root`` is not given.
5. **Goal-only classifier.**  The classifier of ``context_pull.add_classifier`` (``context_free.crossfit``:
   linear SVM on TF-IDF of the goal's Lean tokens, trained on the consensus labels) cross-fitted by Mathlib
   file as in the paper and held out by top-level Mathlib folder: accuracy and macro-F1 against the
   consensus, and calibration (reliability bins, expected calibration error) of its top-class probability,
   a softmax of the SVM scores with a temperature fitted on the other folds' out-of-fold scores.

Intervals: 95% percentile bootstrap over proofs (gold problems in part 3), ``--n-boot`` draws.
Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``label_sets.csv``, ``pairs.csv``, ``gold.csv``,
``families.csv``, ``projects.csv``, ``projects_pooled.csv``, ``judges.csv``, ``classifier.csv``,
``reliability.csv``, ``classifier_folders.csv`` and ``annotation_matrix.{pdf,png}``.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["proof_id", "step"]
REPRO = Path("data/repro")
# the case-labels branch's label and step tables, copied to main (same layout: results/cases, results/pfr,
# results/ai_vs_human_nim, data/cases/nim); see data/repro/README.md
CASE_LABELS = REPRO / "case_labels"


def default_cases_root() -> str | None:
    """``data/repro/case_labels/results`` when it holds the project tables, else None (read them with git show)."""
    root = CASE_LABELS / "results"
    return str(root) if (root / "cases").is_dir() else None
DEFAULT_OUT = "results/reframe/annotation_matrix"
PARTS = ("matrix", "families", "projects", "classifier")
CONTEXTS = {"A": "whole proof", "As": "whole proof, steps shuffled", "B": "one goal, statement shown",
            "C": "one goal, names hidden", "D": "goal with the previous and next goal, names hidden",
            "E": "one goal with the names of the lemmas its tactic cites, names hidden"}
MIN_SHARED_STEPS = 30          # a pair of label sets with fewer shared steps is left out of the matrix
MIN_SHARED_PROOFS = 20         # ... and its sequence comparison needs this many shared proofs
ECE_BINS = 15
FOLDER_MIN_SHARE = 0.03        # folders with fewer consensus steps are held out together
# label sets looked for and not registered (say so in the report; add them with ``register`` or ``--add``)
NOT_REGISTERED = {
    "Nemotron step labels (any context)": "not in this checkout (Nemotron appears only in the gold-set judges)",
    "GLM and Step reading-order control (data/repro/context_control)": "12 to 22 proofs per labelling, too few "
                                                                       "for the matrix",
}


def interval(x, level: float = 0.95) -> list[float]:
    from .context_free import interval as _iv

    return _iv(np.asarray(x, float), level)


def boot(P: int, B: int, seed: int) -> np.ndarray:
    from .context_free import proof_bootstrap

    return proof_bootstrap(P, B, seed)


def _div(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return np.divide(a, b, out=np.full(np.broadcast(a, b).shape, np.nan), where=b > 0)


# =========================================================================== registry


@dataclass(frozen=True)
class LabelSet:
    """One step-level labelling: ``load(paths)`` returns ``proof_id, step, area`` (two-digit MSC codes)."""

    key: str
    judge: str
    context: str
    universe: str                          # the proof sample the labels were drawn on
    load: Callable[[dict], pd.DataFrame | None]
    source: str = ""
    sequence: bool = True                  # labels whole step sequences (sequence metrics defined)
    gold_judge: str | None = None          # column of judge_families' gold predictions
    parents: tuple[str, ...] = ()          # derived from these (pairs with them are left out)
    note: str = ""


REGISTRY: dict[str, LabelSet] = {}


def register(ls: LabelSet) -> LabelSet:
    REGISTRY[ls.key] = ls
    return ls


def _norm(v):
    from .expert_labels import norm_code

    return norm_code(v)


def judge_rows(path: str | Path, judge: str) -> pd.DataFrame | None:
    """The step labels of one judge id in a ``proof_id, step, judge, msc`` table (None when missing)."""
    path = Path(path)
    if not path.exists():
        return None
    d = pd.read_parquet(path)
    d = d[(d["judge"].astype(str) == judge) & (pd.to_numeric(d["step"]) >= 0)]
    d = d.assign(proof_id=d["proof_id"].astype(str), step=pd.to_numeric(d["step"]).astype("int64"),
                 area=d["msc"].map(_norm))
    return d.dropna(subset=["area"]).drop_duplicates(KEY)[KEY + ["area"]].reset_index(drop=True)


def expert_rows(path: str | Path) -> pd.DataFrame | None:
    path = Path(path)
    if not path.exists():
        return None
    d = pd.read_csv(path, dtype={"msc": str, "proof_id": str})
    d = d[(d["skip"].fillna(0).astype(int) == 0)]
    d = d.assign(step=pd.to_numeric(d["step"]).astype("int64"), area=d["msc"].map(_norm))
    return d.dropna(subset=["area"]).drop_duplicates(KEY, keep="last")[KEY + ["area"]].reset_index(drop=True)


def _pilot_col(col: str):
    return lambda P: P["_pilot"][KEY + [col]].rename(columns={col: "area"}).dropna(subset=["area"])


def _file_judge(rel: str, judge: str):
    return lambda P: judge_rows(Path(P["repro"]) / rel, judge)


HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
STEP = "nim/stepfun-ai/step-5-preview"
QWEN = "ollama/qwen2.5:7b-instruct"


def default_registry() -> None:
    """The label sets in this checkout (``data/repro`` and ``results/calibration``)."""
    pil = "pilot_judge_labels.parquet"
    register(LabelSet("haiku/A", "Haiku", "A", "pilot", _pilot_col("haiku"), pil, gold_judge=HAIKU))
    register(LabelSet("sonnet/A", "Sonnet", "A", "pilot", _pilot_col("sonnet"), pil, gold_judge=SONNET))
    register(LabelSet("consensus/A", "Claude consensus", "A", "pilot", _pilot_col("consensus"), pil,
                      gold_judge="consensus", parents=("haiku/A", "sonnet/A"),
                      note="steps where Haiku and Sonnet give the same code (the paper's labels)"))
    cc = "context_control/claude_labels.parquet"
    for j, nm in ((HAIKU, "Haiku"), (SONNET, "Sonnet")):
        register(LabelSet(f"{nm.lower()}/A-rerun", nm, "A", "cc300", _file_judge(cc, f"{j}#ordered"), cc,
                          gold_judge=j, note="fresh in-order run on the 300-proof control sample"))
        register(LabelSet(f"{nm.lower()}/As", nm, "As", "cc300", _file_judge(cc, f"{j}#shuffled"), cc,
                          gold_judge=j))
    q = "context_control/qwen_labels.parquet"
    register(LabelSet("qwen/A", "Qwen 2.5 7B", "A", "cc300", _file_judge(q, f"{QWEN}#ordered"), q))
    register(LabelSet("qwen/As", "Qwen 2.5 7B", "As", "cc300", _file_judge(q, f"{QWEN}#shuffled"), q))
    og = "error_persistence/step_one_goal_labels.parquet"
    register(LabelSet("step/A-og", "Step", "A", "og445", _file_judge(og, f"{STEP}#batched"), og, gold_judge=STEP,
                      note="whole-proof labels of the one-goal run"))
    register(LabelSet("step/B", "Step", "B", "og445", _file_judge(og, f"{STEP}#one_goal"), og, gold_judge=STEP))
    bare = "error_persistence/step_one_goal_bare_labels.parquet"
    register(LabelSet("step/A-nh", "Step", "A", "nh1000", _file_judge(bare, f"{STEP}#batched"), bare,
                      gold_judge=STEP, note="whole-proof labels of the names-hidden run"))
    register(LabelSet("step/C", "Step", "C", "nh1000", _file_judge(bare, f"{STEP}#one_goal_bare"), bare,
                      gold_judge=STEP))
    cog = "claude_one_goal/labels.parquet"
    if (REPRO / cog).exists():
        # Claude one-goal run (Dec 15): Haiku on 2,114 proofs, each context twice; Sonnet on the StepFun 445.
        # One universe for the whole file, so the goal-text cells are those of the first --add analysis.
        for ctx, tag in (("B", "one_goal"), ("C", "one_goal_bare")):
            register(LabelSet(f"haiku/{ctx}", "Haiku", ctx, "cog", _file_judge(cog, f"{HAIKU}#{tag}"), cog,
                              gold_judge=HAIKU))
            register(LabelSet(f"haiku/{ctx}-r2", "Haiku repeat", ctx, "cog",
                              _file_judge(cog, f"{HAIKU}#{tag}_r2"), cog, gold_judge=HAIKU,
                              note="the same requests sent a second time (test-retest)"))
            register(LabelSet(f"sonnet/{ctx}", "Sonnet", ctx, "cog", _file_judge(cog, f"{SONNET}#{tag}"), cog,
                              gold_judge=SONNET))
        register(LabelSet("haiku/A-nobk", "Haiku no bookkeeping", "A", "cog",
                          _file_judge(cog, f"{HAIKU}#no_bookkeeping"), cog, gold_judge=HAIKU,
                          note="whole proof, without the instruction to give bookkeeping goals the surrounding area"))
    ctxf = "claude_contexts/labels.parquet"
    if (REPRO / ctxf).exists() and (REPRO / cog).exists():
        # Claude contexts run (Dec 15): Haiku on 2,000 of the 2,114 proofs, names hidden; same universe as cog.
        register(LabelSet("haiku/D", "Haiku", "D", "cog", _file_judge(ctxf, f"{HAIKU}#neighbours_bare"), ctxf,
                          gold_judge=HAIKU, note="previous, current and next goal, names hidden"))
        register(LabelSet("haiku/E", "Haiku", "E", "cog", _file_judge(ctxf, f"{HAIKU}#premises_bare"), ctxf,
                          gold_judge=HAIKU, note="one goal and the names of the lemmas its tactic cites, names hidden"))
    register(LabelSet("expert/B", "Expert", "B", "expert",
                      lambda P: expert_rows(P["expert_labels"]), "results/calibration/expert/labels.csv",
                      sequence=False, note="sampled pairs of steps, not whole sequences"))
    register(LabelSet("expert/C", "Expert", "C", "expert",
                      lambda P: expert_rows(P["expert_goal_labels"]), "results/calibration/goal_only/labels.csv",
                      sequence=False, note="second pass on the steps of switch pairs, goal and tactic only"))


def add_from_spec(spec: str) -> LabelSet:
    """``KEY=PATH::JUDGE_ID::DISPLAY::CONTEXT[::UNIVERSE]``: one more label set from a label table."""
    key, rest = spec.split("=", 1)
    parts = rest.split("::")
    if len(parts) < 4:
        raise SystemExit(f"--add needs KEY=PATH::JUDGE_ID::DISPLAY::CONTEXT[::UNIVERSE], got {spec!r}")
    path, judge, display, context = parts[:4]
    universe = parts[4] if len(parts) > 4 else f"file:{path}"
    return register(LabelSet(key, display, context, universe, lambda P, p=path, j=judge: judge_rows(p, j), path))


# =========================================================================== metrics on label arrays


def seq_arrays(proof: np.ndarray, area: np.ndarray) -> dict:
    """Per proof with two or more labelled steps (rows in proof, step order): length, switches, the switch
    share expected under a shuffle of the proof's own areas, and steps off its most frequent area."""
    from .projects_compare import shuffle_expectation

    ids, start = np.unique(proof, return_index=True)
    order = np.argsort(start)
    ids, start = ids[order], start[order]
    ends = np.append(start[1:], len(proof))
    L, sw, e, off = [], [], [], []
    keep = []
    for i, (s, t) in enumerate(zip(start, ends)):
        seq = list(area[s:t])
        if len(seq) < 2:
            continue
        keep.append(i)
        L.append(len(seq))
        sw.append(sum(a != b for a, b in zip(seq, seq[1:])))
        e.append(shuffle_expectation(seq))
        off.append(len(seq) - max(Counter(seq).values()))
    L = np.array(L, float)
    sw = np.array(sw, float)
    return {"ids": ids[keep], "L": L, "sw": sw, "e": np.array(e, float), "off": np.array(off, float),
            "r": _div(sw, L - 1), "has": (sw > 0).astype(float)}


SEQ_METRICS = ("prevalence", "switch_micro", "switch_macro", "raw_micro", "raw_macro", "off_micro", "off_macro")


def seq_stats(a: dict, W: np.ndarray | None) -> dict:
    """The sequence metrics (point values, or one row per bootstrap draw when ``W`` is given)."""
    if W is None:
        W = np.ones((1, len(a["L"])))
    n = W.sum(1)
    mv = a["L"] - 1
    return {"prevalence": _div(W @ a["has"], n),
            "switch_micro": _div(W @ a["sw"], W @ mv), "switch_macro": _div(W @ a["r"], n),
            "raw_micro": _div(W @ a["sw"], W @ (a["e"] * mv)), "raw_macro": _div(W @ a["r"], W @ a["e"]),
            "off_micro": _div(W @ a["off"], W @ a["L"]), "off_macro": _div(W @ (a["off"] / a["L"]), n)}


def seq_summary(a: dict, B: int, seed: int) -> dict:
    P = len(a["L"])
    out = {"proofs": int(P), "steps": int(a["L"].sum()), "moves": int((a["L"] - 1).sum())}
    if P < 2:
        return out
    pt = seq_stats(a, None)
    bs = seq_stats(a, boot(P, B, seed))
    for k in SEQ_METRICS:
        out[k] = float(pt[k][0])
        out[k + "_ci"] = interval(bs[k])
    return out


def class_f1_boot(a: np.ndarray, b: np.ndarray, pidx: np.ndarray, W: np.ndarray) -> dict:
    """Macro-F1 between two labellings (mean over the classes either uses of 2|a=c and b=c| / (|a=c| + |b=c|),
    symmetric in a and b), with a proof bootstrap."""
    if not len(a):
        return {"macro_f1": float("nan"), "macro_f1_ci": [float("nan")] * 2, "classes": 0}
    codes, inv = np.unique(np.concatenate([a, b]).astype(str), return_inverse=True)
    ia, ib = inv[: len(a)], inv[len(a):]
    K, P = len(codes), W.shape[1]
    both = np.zeros((P, K))
    na = np.zeros((P, K))
    nb = np.zeros((P, K))
    np.add.at(both, (pidx[ia == ib], ia[ia == ib]), 1.0)
    np.add.at(na, (pidx, ia), 1.0)
    np.add.at(nb, (pidx, ib), 1.0)

    def mf(Bo, Na, Nb):
        den = Na + Nb
        f = np.divide(2 * Bo, den, out=np.full(den.shape, np.nan), where=den > 0)
        return np.nanmean(f, axis=-1)

    return {"macro_f1": float(mf(both.sum(0), na.sum(0), nb.sum(0))),
            "macro_f1_ci": interval(mf(W @ both, W @ na, W @ nb)), "classes": int(K)}


def gold_scores(gold: np.ndarray, pred: np.ndarray, W: np.ndarray) -> dict:
    """Accuracy (micro), balanced accuracy and macro-F1 (macro over the gold classes) of ``pred`` (None =
    abstain) against ``gold``, on the covered items, with intervals from the item weights ``W``."""
    cov = np.array([p is not None and p == p and str(p) != "" for p in pred])
    g, p = gold.astype(str), np.where(cov, pred, "").astype(str)
    classes = np.unique(g)
    hit = (g == p) & cov

    def one(w):
        wc = w * cov
        acc = (w * hit).sum() / max(wc.sum(), 1e-12)
        rec, f1 = [], []
        for c in classes:
            tp = (w * hit * (g == c)).sum()
            pos = (wc * (g == c)).sum()
            prd = (wc * (p == c)).sum()
            if pos > 0:
                rec.append(tp / pos)
                f1.append(2 * tp / (pos + prd))
        return acc, float(np.mean(rec)) if rec else np.nan, float(np.mean(f1)) if f1 else np.nan

    a0, b0, f0 = one(np.ones(len(g)))
    bs = np.array([one(w) for w in W])
    return {"items": int(len(g)), "coverage": float(cov.mean()), "accuracy": float(a0),
            "accuracy_ci": interval(bs[:, 0]), "balanced_accuracy": float(b0),
            "balanced_accuracy_ci": interval(bs[:, 1]),
            "macro_f1": float(f0), "macro_f1_ci": interval(bs[:, 2])}


# =========================================================================== rho_wp


def rho_parts(st_u: pd.DataFrame, labels: np.ndarray, M: dict, cells=("all3", "headline"),
              W: np.ndarray | None = None, B: int = 1000, seed: int = 0) -> dict | None:
    """``confound.matched_ratio`` of one labelling on the universe table ``st_u`` (rows aligned with
    ``labels``; None = unlabelled), keeping the per-proof parts for pooled and paired ratios."""
    from . import confound as C

    lab = pd.Series(np.asarray(labels, dtype=object)).where(lambda s: s.notna(), None).to_numpy(object)
    if pd.Series(lab).notna().sum() < 4:
        return None
    pr = C.Pairs(st_u, lab, M)
    if pr.P < 2 or not len(pr.lag):
        return None
    W = boot(pr.P, B, seed) if W is None else W
    out = {"P": pr.P, "rows": pr.rows, "proof_ids": pr.proof_ids, "W": W}
    for c in cells:
        r = C.matched_ratio(pr.switch, pr.lag, pr.cells(c), pr.proof, pr.P, W=W)
        out[c] = {"ratio": r["ratio_wp"], "ci": r.get("ratio_wp_ci", [np.nan, np.nan]),
                  "adjacent_rate": r["adjacent_rate"], "far_rate_matched": r["far_rate_matched"],
                  "coverage": r["coverage"], "n_adjacent_matched": r["n_adjacent_matched"],
                  "_A": r["_per_proof"][0], "_F": r["_per_proof"][2]}
    return out


def _public(r: dict | None) -> dict | None:
    if r is None:
        return None
    return {k: v for k, v in r.items() if not k.startswith("_")}


# =========================================================================== part 1: the matrix


@dataclass
class Data:
    st: pd.DataFrame                                  # pilot steps (proof, step order) with one column per set
    sets: list[LabelSet]
    universes: dict[str, np.ndarray] = field(default_factory=dict)   # universe -> row positions in st
    M: dict[str, dict] = field(default_factory=dict)
    skipped: dict[str, str] = field(default_factory=dict)
    outside: dict[str, int] = field(default_factory=dict)            # labels on steps not in the pilot table


def load_data(paths: dict, sets: list[LabelSet] | None = None, log=print) -> Data:
    from . import confound as C

    D = C.load_pilot(paths["pilot_labels"], paths["pilot_steps"], None)
    st = D["steps"]
    paths = {**paths, "_pilot": st}
    keys = set(zip(st["proof_id"], st["step"]))
    use, skipped, outside = [], {}, {}
    for ls in sets if sets is not None else list(REGISTRY.values()):
        try:
            d = ls.load(paths)
        except (OSError, KeyError, ValueError) as e:      # a missing or unreadable file: say so, go on
            d, err = None, str(e)
        else:
            err = "file missing or no rows for this judge"
        if d is None or d.empty:
            skipped[ls.key] = err
            log(f"  {ls.key}: skipped ({err})")
            continue
        d = d.assign(proof_id=d["proof_id"].astype(str), step=pd.to_numeric(d["step"]).astype("int64"))
        inside = np.array([k in keys for k in zip(d["proof_id"], d["step"])])
        outside[ls.key] = int((~inside).sum())
        d = d[inside].drop_duplicates(KEY)
        if ls.key not in st.columns:
            st = st.merge(d.rename(columns={"area": ls.key})[KEY + [ls.key]], on=KEY, how="left")
        use.append(ls)
        has = st[ls.key].notna()
        log(f"  {ls.key}: {int(has.sum()):,} steps in {st.loc[has, 'proof_id'].nunique():,} proofs")
    st = st.sort_values(KEY).reset_index(drop=True)
    data = Data(st=st, sets=use, skipped=skipped, outside=outside)
    for u in dict.fromkeys(ls.universe for ls in use):
        cols = [ls.key for ls in use if ls.universe == u]
        if u == "pilot":
            rows = np.arange(len(st))
        else:
            pids = set(st.loc[st[cols].notna().any(axis=1), "proof_id"])
            rows = np.flatnonzero(st["proof_id"].isin(pids).to_numpy())
        data.universes[u] = rows
    return data


def matrices(data: Data, u: str, log=print) -> dict:
    from . import confound as C

    if u not in data.M:
        t0 = time.time()
        data.M[u] = C.build_matrices(data.st.iloc[data.universes[u]].reset_index(drop=True), log=lambda *_: None)
        log(f"  goal-text matrices for {u} ({len(data.universes[u]):,} steps, {time.time() - t0:.0f}s)")
    return data.M[u]


def single(data: Data, ls: LabelSet, B: int, seed: int, log=print) -> dict:
    st = data.st
    lab = st[ls.key]
    row = {"key": ls.key, "judge": ls.judge, "context": ls.context, "universe": ls.universe, "source": ls.source,
           "labelled_steps": int(lab.notna().sum()), "proofs": int(st.loc[lab.notna(), "proof_id"].nunique()),
           "steps_outside_pilot": data.outside.get(ls.key, 0), "note": ls.note}
    if not ls.sequence:
        return row
    ok = lab.notna().to_numpy()
    a = seq_arrays(st["proof_id"].to_numpy()[ok], lab.to_numpy(object)[ok])
    row["seq"] = seq_summary(a, B, seed)
    rows_u = data.universes[ls.universe]
    st_u = st.iloc[rows_u].reset_index(drop=True)
    r = rho_parts(st_u, lab.to_numpy(object)[rows_u], matrices(data, ls.universe, log), B=B, seed=seed)
    row["rho_wp"] = None if r is None else {c: _public(r[c]) for c in ("all3", "headline")}
    if r is not None:
        row["rho_wp"]["proofs"] = int(r["P"])
    return row


def pair(data: Data, a: LabelSet, b: LabelSet, B: int, seed: int, log=print) -> dict | None:
    from .names_hidden_compare import agreement_boot

    st = data.st
    common = (st[a.key].notna() & st[b.key].notna()).to_numpy()
    if common.sum() < MIN_SHARED_STEPS:
        return None
    sub = st[common]
    pids, pidx = np.unique(sub["proof_id"].to_numpy(), return_inverse=True)
    W = boot(len(pids), B, seed + 1)
    xa, xb = sub[a.key].to_numpy(str), sub[b.key].to_numpy(str)
    ag = agreement_boot(xa, xb, pidx, W)
    mf = class_f1_boot(xa, xb, pidx, W)
    out = {"a": a.key, "b": b.key, "judge_a": a.judge, "judge_b": b.judge, "context_a": a.context,
           "context_b": b.context, "same_judge": a.judge == b.judge, "steps": ag["n"], "proofs": ag["proofs"],
           "agreement": ag["agreement"], "agreement_ci": ag["agreement_ci"], "kappa": ag["kappa"],
           "kappa_ci": ag["kappa_ci"], "macro_f1": mf["macro_f1"], "macro_f1_ci": mf["macro_f1_ci"]}
    if not (a.sequence and b.sequence):
        return out
    # sequence metrics of both on the shared steps, paired over the same proofs
    p_all = st["proof_id"].to_numpy()[common]
    sa = seq_arrays(p_all, xa)
    sb = seq_arrays(p_all, xb)
    P = len(sa["L"])
    if P < MIN_SHARED_PROOFS:
        return out
    Ws = boot(P, B, seed + 2)
    pa, pb = seq_stats(sa, None), seq_stats(sb, None)
    ba, bb = seq_stats(sa, Ws), seq_stats(sb, Ws)
    out["seq_proofs"] = int(P)
    for k in ("prevalence", "raw_macro", "off_micro"):
        out[f"{k}_a"], out[f"{k}_b"] = float(pa[k][0]), float(pb[k][0])
        out[f"{k}_diff"] = float(pa[k][0] - pb[k][0])
        out[f"{k}_diff_ci"] = interval(ba[k] - bb[k])
    # rho_wp of both on the shared steps: same pairs, cells per labelling (as calibration.run_one_goal), one W
    u = a.universe if len(data.universes[a.universe]) <= len(data.universes[b.universe]) else b.universe
    rows_u = data.universes[u]
    st_u = st.iloc[rows_u].reset_index(drop=True)
    M = matrices(data, u, log)
    cu = common[rows_u]
    la = np.where(cu, st[a.key].to_numpy(object)[rows_u], None)
    lb = np.where(cu, st[b.key].to_numpy(object)[rows_u], None)
    ra = rho_parts(st_u, la, M, cells=("all3",), B=B, seed=seed)
    if ra is None:
        return out
    rb = rho_parts(st_u, lb, M, cells=("all3",), W=ra["W"])
    if rb is None or not np.array_equal(ra["rows"], rb["rows"]):
        return out
    Wr = ra["W"]
    A1, F1, A2, F2 = ra["all3"]["_A"], ra["all3"]["_F"], rb["all3"]["_A"], rb["all3"]["_F"]
    r1b, r2b = _div(Wr @ A1, Wr @ F1), _div(Wr @ A2, Wr @ F2)
    out.update({"rho_proofs": int(ra["P"]), "rho_a": ra["all3"]["ratio"], "rho_a_ci": ra["all3"]["ci"],
                "rho_b": rb["all3"]["ratio"], "rho_b_ci": rb["all3"]["ci"],
                "rho_diff": float(ra["all3"]["ratio"] - rb["all3"]["ratio"]), "rho_diff_ci": interval(r1b - r2b),
                "rho_ratio": float(ra["all3"]["ratio"] / rb["all3"]["ratio"]), "rho_ratio_ci": interval(r1b / r2b)})
    return out


def calibrated(paths: dict, B: int, seed: int) -> dict | None:
    """``calibration.expert_estimates``: the consensus ``rho_wp`` corrected with the expert's step labels."""
    from . import calibration as K

    design, lab = Path(paths["expert_design"]), Path(paths["expert_labels"])
    if not (design / "design.csv").exists() or not lab.exists():
        return None
    D = K.load_design(design)
    u = K.attach(D["units"], K.read_expert(lab))
    res = K.expert_estimates(D, u, B=B, seed=seed)
    out = {}
    for k in ("all3", "head"):
        r = res["rho_wp"][k]
        out[k] = {"judge": r["judge"], "judge_ci": r["judge_ci"], "calibrated": r["calibrated"],
                  "calibrated_ci": r["calibrated_ci"], "estimable": r["estimable"],
                  "calibrated_far_switches": r["calibrated_far_switches"],
                  "judge_far_switches": r["judge_far_switches"]}
    out["switch_rate"] = res["switch_rate"]
    return out


def stratified_weights(groups: np.ndarray, B: int, seed: int) -> np.ndarray:
    """(B, n) bootstrap counts that resample items within each group (each gold class keeps its size, so
    a macro average over classes is defined in every draw)."""
    rng = np.random.default_rng(seed)
    groups = np.asarray(groups).astype(str)
    W = np.zeros((B, len(groups)))
    for g in np.unique(groups):
        idx = np.flatnonzero(groups == g)
        W[:, idx] = rng.multinomial(len(idx), np.full(len(idx), 1.0 / len(idx)), size=B)
    return W


def gold_table(pred_csv: str | Path, sets: list[LabelSet], B: int, seed: int) -> pd.DataFrame:
    pred_csv = Path(pred_csv)
    if not pred_csv.exists():
        return pd.DataFrame()
    p = pd.read_csv(pred_csv, dtype=str)
    gold = p["gold"].map(_norm).to_numpy(object)
    W = stratified_weights(gold, B, seed)
    rows, done = [], {}
    for ls in sets:
        j = ls.gold_judge
        if j is None:
            continue
        if j not in done:
            if j == "consensus":
                h, s = p[HAIKU].map(_norm), p[SONNET].map(_norm)
                pred = np.where(h == s, h, None)
            elif j in p.columns:
                pred = p[j].map(_norm).to_numpy(object)
            else:
                continue
            done[j] = gold_scores(gold, pred, W)
        rows.append({"key": ls.key, "gold_judge": _short(j), **done[j]})
    return pd.DataFrame(rows)


def run_matrix(data: Data, paths: dict, B: int, seed: int, log=print) -> dict:
    t0 = time.time()
    singles = []
    for ls in data.sets:
        singles.append(single(data, ls, B, seed, log))
        s = singles[-1]
        if s.get("rho_wp"):
            log(f"  {ls.key}: rho_wp {s['rho_wp']['all3']['ratio']:.3f}, prevalence {s['seq']['prevalence']:.3f} "
                f"({time.time() - t0:.0f}s)")
    pairs = []
    for i, a in enumerate(data.sets):
        for b in data.sets[i + 1:]:
            if a.key in b.parents or b.key in a.parents:
                continue
            r = pair(data, a, b, B, seed, log)
            if r is not None:
                pairs.append(r)
    log(f"  {len(pairs)} pairs of label sets with {MIN_SHARED_STEPS}+ shared steps ({time.time() - t0:.0f}s)")
    gold = gold_table(paths["gold_predictions"], data.sets, B, seed)
    cal = calibrated(paths, B, seed)
    return {"singles": singles, "pairs": pairs, "gold": gold, "calibrated": cal}


# =========================================================================== part 3: families


def lofo_gold(pred_csv: str | Path, B: int, seed: int) -> pd.DataFrame:
    """Plurality-vote accuracy and error agreement on the shared gold problems with each family dropped."""
    from . import judge_families as JF

    pred_csv = Path(pred_csv)
    if not pred_csv.exists():
        return pd.DataFrame()
    p = pd.read_csv(pred_csv, dtype=str)
    judges = [c for c in p.columns if c not in ("proof_id", "gold")]
    gold = p["gold"].map(_norm).to_numpy(object)
    P = p[judges].apply(lambda s: s.map(_norm)).to_numpy(object)
    fam = {j: JF.family(j) for j in judges}
    W = JF.boot_weights(len(p), B, seed)
    drops = [("none", [])] + [(f, [j for j in judges if fam[j] == f]) for f in dict.fromkeys(fam.values())]
    base = None
    rows = []
    for name, drop in drops:
        keep = [k for k, j in enumerate(judges) if j not in drop]
        sub = P[:, keep]
        credit, tied = plurality_credit(sub, gold)
        E = (sub != gold[:, None]).astype(float)
        acc = float(credit.mean())
        accb = (W @ credit) / W.sum(1)
        fk = JF.fleiss_binary(E)
        fkb = np.array([JF.fleiss_binary(E, w) for w in W])
        mk = mean_pair_kappa(E)
        mkb = np.array([mean_pair_kappa(E, w) for w in W[: min(len(W), 500)]])
        allright = (E.sum(1) == 0).astype(float)
        row = {"dropped": name, "judges": len(keep), "judges_kept": ", ".join(JF.short(judges[k]) for k in keep),
               "problems": int(len(gold)), "plurality_accuracy": acc, "plurality_accuracy_ci": interval(accb),
               "tied_share": float(tied.mean()), "fleiss_kappa_errors": fk, "fleiss_kappa_errors_ci": interval(fkb),
               "mean_pair_kappa_errors": mk, "mean_pair_kappa_errors_ci": interval(mkb),
               "all_right": float(allright.mean()), "all_right_ci": interval((W @ allright) / W.sum(1)),
               "mean_judge_accuracy": float(1 - E.mean())}
        if base is None:
            base = (credit, fk, E)
        else:
            row["accuracy_change"] = acc - float(base[0].mean())
            row["accuracy_change_ci"] = interval(accb - (W @ base[0]) / W.sum(1))
            fb0 = np.array([JF.fleiss_binary(base[2], w) for w in W])
            row["fleiss_change"] = fk - base[1]
            row["fleiss_change_ci"] = interval(fkb - fb0)
        rows.append(row)
    return pd.DataFrame(rows)


def plurality_credit(P: np.ndarray, gold: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per item: 1/k when the gold code is one of the k codes tied for most votes, else 0; and whether
    there was a tie."""
    credit = np.zeros(len(gold))
    tied = np.zeros(len(gold), bool)
    for i, row in enumerate(P):
        c = Counter(x for x in row if x is not None and x == x)
        if not c:
            continue
        top = max(c.values())
        best = [k for k, v in c.items() if v == top]
        tied[i] = len(best) > 1
        credit[i] = (1.0 / len(best)) if gold[i] in best else 0.0
    return credit, tied


def mean_pair_kappa(E: np.ndarray, w: np.ndarray | None = None) -> float:
    from . import judge_families as JF

    k = E.shape[1]
    vals = [JF.cohen(E[:, a], E[:, b], w) for a in range(k) for b in range(a + 1, k)]
    vals = [v for v in vals if np.isfinite(v)]
    return float(np.mean(vals)) if vals else float("nan")


# =========================================================================== part 4: projects


CASE_FILES = {
    "pnt": ["results/cases/pnt/api/labels.parquet", "results/cases/pnt/steps.parquet"],
    "carleson": ["results/cases/carleson/api/labels.parquet", "results/cases/carleson/steps.parquet"],
    "sphere_packing": ["results/cases/sphere_packing/api/labels.parquet", "results/cases/sphere_packing/steps.parquet"],
    "pfr": ["results/pfr/api/labels.parquet", "results/pfr/pfr_steps.parquet"],
    "navier_stokes": ["results/cases/navier_stokes/api/labels.parquet",
                      "results/cases/navier_stokes/judge_sample/steps.parquet"],
    "euler": ["results/cases/euler/api/labels.parquet", "results/cases/euler/judge_sample/steps.parquet"],
    "rh": ["results/cases/rh/api/labels.parquet", "results/cases/rh/steps.parquet"],
}


def extract_cases(repo: str | Path, ref: str, dest: Path, log=print) -> dict:
    """Copy the projects' label and step tables out of ``ref`` with ``git show`` (read-only; the ref is
    not checked out or changed).  Returns ``{project: list of missing files}``."""
    missing = {}
    for proj, files in CASE_FILES.items():
        for f in files:
            out = dest / f
            if out.exists():
                continue
            r = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{f}"], capture_output=True)
            if r.returncode != 0:
                missing.setdefault(proj, []).append(f)
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(r.stdout)
    if missing:
        log(f"  not on {ref}: {sorted(missing)}")
    return missing


def project_parts(name: str, data: dict, B: int, seed: int, cols=("consensus", "haiku", "sonnet"),
                  log=print) -> dict:
    """Per-proof switch arrays and rho_wp parts of one project under ``projects_compare``'s rules."""
    from . import confound as C
    from . import projects_compare as PC

    st = PC.prepare(data["steps"], data["labels"], denest=True)
    out = {"project": name, "name": PC.NAMES.get(name, name), "authorship": PC.AUTHORSHIP.get(name, "")}
    for col in cols:
        ps = PC.ProofStats(st, col)
        ps = ps.subset(ps.n_tactics >= PC.MIN_TACTICS)
        # sequence arrays in the order of ps.ids
        a = {"ids": ps.ids, "L": ps.L, "sw": ps.switches.astype(float), "e": ps.e,
             "off": np.array([len(s) - max(Counter(s).values()) for s in ps.seqs], float), "r": ps.r, "has": ps.has}
        res = {"arrays": a, "seq": seq_summary(a, B, seed)}
        sub = st[st["proof_id"].isin(set(ps.ids))].reset_index(drop=True)
        if not sub.empty:
            M = C.build_matrices(sub, log=lambda *_: None)
            r = rho_parts(sub, sub[col].replace("", None).to_numpy(object), M, B=B, seed=seed)
            res["rho"] = r
        out[col] = res
        log(f"  {name} {col}: {ps.P} proofs, rho_wp "
            f"{res.get('rho', {}).get('all3', {}).get('ratio', float('nan')) if res.get('rho') else float('nan'):.3f}")
    return out


def pooled(parts: list[dict], col: str, B: int, seed: int) -> dict:
    """Pooled prevalence, raw ratio (mean over proofs) and rho_wp (sum of adjacent switches over the sum of
    matched far switches) over projects, bootstrapping proofs within each project."""
    has = e = r = n = 0.0
    hasB = rB = eB = nB = AB = FB = 0.0
    A0 = F0 = 0.0
    for k, p in enumerate(parts):
        a = p[col]["arrays"]
        Wp = boot(len(a["L"]), B, seed + 101 * k)
        has, r, e, n = has + a["has"].sum(), r + a["r"].sum(), e + a["e"].sum(), n + len(a["L"])
        hasB, rB, eB, nB = hasB + Wp @ a["has"], rB + Wp @ a["r"], eB + Wp @ a["e"], nB + Wp.sum(1)
        rho = p[col].get("rho")
        if rho:
            A, F = rho["all3"]["_A"], rho["all3"]["_F"]
            Wr = boot(len(A), B, seed + 101 * k + 7)
            A0, F0 = A0 + A.sum(), F0 + F.sum()
            AB, FB = AB + Wr @ A, FB + Wr @ F
    return {"projects": [p["project"] for p in parts], "proofs": int(n),
            "prevalence": float(has / n), "prevalence_ci": interval(hasB / nB),
            "raw_ratio": float(r / e), "raw_ratio_ci": interval(rB / eB),
            "rho_wp": float(A0 / F0) if F0 > 0 else float("nan"), "rho_wp_ci": interval(_div(AB, FB))}


def run_projects(paths: dict, B: int, seed: int, log=print) -> dict:
    from . import projects_compare as PC

    root = paths.get("cases_root")
    tmp = None
    note = ""
    missing = {}
    if not root:
        tmp = tempfile.mkdtemp(prefix="annot_cases_")
        missing = extract_cases(paths["cases_git"], paths["cases_ref"], Path(tmp), log)
        root = Path(tmp) / "results"
        note = f"project tables read with git show from {paths['cases_ref']} (not checked out, not changed)"
    mathlib = {"labels": paths["pilot_labels"], "steps": paths["pilot_steps"], "premises": None}
    parts, absent = [], []
    for name in PC.PROJECTS:
        if name == "mathlib":
            d = PC.load_project("mathlib", Path(root), mathlib)
            cols = ("consensus",)
        else:
            try:
                d = PC.load_project(name, Path(root), mathlib)
            except (OSError, ValueError):
                d = None
            cols = ("consensus", "haiku", "sonnet")
        if d is None:
            absent.append(name)
            continue
        parts.append(project_parts(name, d, B, seed, cols=cols, log=log))
    research = [p for p in parts if p["project"] != "mathlib"]
    rows = []
    for p in parts:
        for col in ("consensus", "haiku", "sonnet"):
            if col not in p:
                continue
            s = p[col]["seq"]
            rho = p[col].get("rho")
            rows.append({"project": p["project"], "name": p["name"], "authorship": p["authorship"], "labels": col,
                         "proofs": s.get("proofs"), "prevalence": s.get("prevalence"),
                         "prevalence_ci": s.get("prevalence_ci"), "raw_ratio": s.get("raw_macro"),
                         "raw_ratio_ci": s.get("raw_macro_ci"), "off_main_share": s.get("off_micro"),
                         "rho_wp_all3": rho["all3"]["ratio"] if rho else np.nan,
                         "rho_wp_all3_ci": rho["all3"]["ci"] if rho else [np.nan] * 2,
                         "rho_wp_cos": rho["headline"]["ratio"] if rho else np.nan,
                         "rho_wp_cos_ci": rho["headline"]["ci"] if rho else [np.nan] * 2})
    pool_rows = []
    groups = {"research projects": research}
    if any(p["project"] == "mathlib" for p in parts):
        groups["all projects (Mathlib included)"] = parts
    for gname, ps in groups.items():
        for drop in [None] + [p["project"] for p in research]:
            keep = [p for p in ps if p["project"] != drop]
            if not keep:
                continue
            r = pooled(keep, "consensus", B, seed)
            r.pop("projects")
            pool_rows.append({"pool": gname, "dropped": drop or "none", **r})
    judge_rows_ = []
    for col in ("consensus", "haiku", "sonnet"):
        ps = [p for p in research if col in p]
        if ps:
            r = pooled(ps, col, B, seed)
            judge_rows_.append({"labels": col, "pool": "research projects", **{k: v for k, v in r.items()
                                                                                   if k != "projects"}})
    return {"note": note, "absent": absent, "missing_files": missing, "projects": pd.DataFrame(rows),
            "pooled": pd.DataFrame(pool_rows), "judges": pd.DataFrame(judge_rows_)}


def mathlib_judges(paths: dict | None = None, B: int = 1000, seed: int = 0) -> pd.DataFrame:
    """Share of Mathlib proofs (8 or more tactics, nested blocks counted once) that change area, under the consensus
    and each Claude judge alone, with the rules and bootstrap of ``run_projects`` (which keeps Mathlib's consensus
    row only, because its rho_wp per judge is slow).  The consensus row reproduces ``projects.csv``."""
    from . import projects_compare as PC

    paths = paths or default_paths()
    d = PC.load_project("mathlib", Path("."), {"labels": paths["pilot_labels"], "steps": paths["pilot_steps"],
                                               "premises": None})
    st = PC.prepare(d["steps"], d["labels"], denest=True)
    rows = []
    for col in ("consensus", "haiku", "sonnet"):
        ps = PC.ProofStats(st, col)
        ps = ps.subset(ps.n_tactics >= PC.MIN_TACTICS)
        a = {"ids": ps.ids, "L": ps.L, "sw": ps.switches.astype(float), "e": ps.e,
             "off": np.array([len(q) - max(Counter(q).values()) for q in ps.seqs], float), "r": ps.r, "has": ps.has}
        s_ = seq_summary(a, B, seed)
        rows.append({"project": "mathlib", "name": "Mathlib", "authorship": PC.AUTHORSHIP["mathlib"], "labels": col,
                     "proofs": s_.get("proofs"), "prevalence": s_.get("prevalence"),
                     "prevalence_ci": s_.get("prevalence_ci")})
    return pd.DataFrame(rows)


# =========================================================================== part 5: classifier


def _fit_scores(X, y, train, test, C, seed, K):
    from sklearn.svm import LinearSVC

    from .context_free import fold_tfidf

    s = np.full((len(test), K), -np.inf)
    classes = np.unique(y[train])
    if len(classes) == 0:
        return s
    if len(classes) == 1:
        s[:, classes[0]] = 0.0
        return s
    tf = fold_tfidf(X, train)
    m = LinearSVC(C=C, random_state=seed).fit(tf(train), y[train])
    d = m.decision_function(tf(test))
    if d.ndim == 1:                                   # two classes: one margin
        d = np.stack([-d, d], 1)
    s[:, m.classes_] = d
    return s


def crossfit_scores(X, y: np.ndarray, fold: np.ndarray, C: float = 0.1, seed: int = 0, n_jobs: int = 1,
                    rows: np.ndarray | None = None) -> np.ndarray:
    """``context_free.crossfit`` with the SVM's decision scores kept: for every row in ``rows`` (default:
    rows with ``y >= 0``) the scores of the model of its fold, which never trained on that fold
    (classes absent from the training folds score ``-inf``).  The argmax is ``crossfit``'s prediction."""
    from joblib import Parallel, delayed

    K = int(y.max()) + 1
    rows = np.flatnonzero(y >= 0) if rows is None else rows
    S = np.full((len(rows), K), -np.inf)
    folds = [k for k in np.unique(fold[rows])]
    jobs = [(k, rows[fold[rows] == k], np.flatnonzero((fold != k) & (y >= 0))) for k in folds]
    res = Parallel(n_jobs=n_jobs)(delayed(_fit_scores)(X, y, tr, te, C, seed, K) for _, te, tr in jobs)
    pos = {r: i for i, r in enumerate(rows)}
    for (_, te, _), s in zip(jobs, res):
        S[[pos[r] for r in te]] = s
    return S


def softmax(S: np.ndarray, T: float) -> np.ndarray:
    Z = S / T
    Z = Z - np.max(Z, axis=1, keepdims=True)
    E = np.exp(Z)
    return E / E.sum(1, keepdims=True)


def fit_temperature(S: np.ndarray, y: np.ndarray, grid=None) -> float:
    """The temperature minimising the mean negative log-likelihood of ``softmax(S / T)`` (grid search)."""
    grid = np.logspace(-3, 1, 81) if grid is None else grid
    best, bt = np.inf, grid[0]
    for T in grid:
        p = softmax(S, T)[np.arange(len(y)), y]
        nll = -np.mean(np.log(np.clip(p, 1e-12, 1)))
        if nll < best:
            best, bt = nll, T
    return float(bt)


def crossfit_probs(S: np.ndarray, y: np.ndarray, fold: np.ndarray) -> tuple[np.ndarray, dict]:
    """Probabilities with a temperature per fold fitted on the other folds' out-of-fold scores, so no
    row's own label sets the temperature applied to it."""
    Pm = np.zeros_like(S)
    temps = {}
    for k in np.unique(fold):
        te, tr = fold == k, fold != k
        T = fit_temperature(S[tr], y[tr]) if tr.any() else 1.0
        temps[str(k)] = T
        Pm[te] = softmax(S[te], T)
    return Pm, temps


def reliability(conf: np.ndarray, correct: np.ndarray, bins: int = ECE_BINS, w: np.ndarray | None = None) -> tuple:
    """Equal-width bins of the top-class probability: (table, expected calibration error)."""
    w = np.ones(len(conf)) if w is None else w
    edges = np.linspace(0, 1, bins + 1)
    b = np.clip(np.digitize(conf, edges[1:-1]), 0, bins - 1)
    n = np.bincount(b, weights=w, minlength=bins)
    c = np.bincount(b, weights=w * conf, minlength=bins)
    a = np.bincount(b, weights=w * correct, minlength=bins)
    tot = n.sum()
    with np.errstate(invalid="ignore", divide="ignore"):
        mc, ma = c / n, a / n
    ece = float(np.nansum(n / tot * np.abs(mc - ma)))
    tab = pd.DataFrame({"bin_lo": edges[:-1], "bin_hi": edges[1:], "steps": n, "mean_confidence": mc,
                        "accuracy": ma})
    return tab, ece


def classifier_scores(y: np.ndarray, Pm: np.ndarray, pidx: np.ndarray, B: int, seed: int) -> dict:
    """Accuracy, macro-F1 (over the consensus classes) and ECE, with a proof bootstrap."""
    pred = Pm.argmax(1)
    conf = Pm.max(1)
    correct = (pred == y).astype(float)
    P = int(pidx.max()) + 1
    W = boot(P, B, seed)
    K = Pm.shape[1]
    tp = np.zeros((P, K))
    npos = np.zeros((P, K))
    npred = np.zeros((P, K))
    np.add.at(tp, (pidx[pred == y], y[pred == y]), 1.0)
    np.add.at(npos, (pidx, y), 1.0)
    np.add.at(npred, (pidx, pred), 1.0)
    edges = np.linspace(0, 1, ECE_BINS + 1)
    bi = np.clip(np.digitize(conf, edges[1:-1]), 0, ECE_BINS - 1)
    Nb = np.zeros((P, ECE_BINS))
    Cb = np.zeros((P, ECE_BINS))
    Ab = np.zeros((P, ECE_BINS))
    np.add.at(Nb, (pidx, bi), 1.0)
    np.add.at(Cb, (pidx, bi), conf)
    np.add.at(Ab, (pidx, bi), correct)
    Np = np.bincount(pidx, minlength=P).astype(float)
    Cp = np.bincount(pidx, weights=correct, minlength=P)

    def mf1(TP, POS, PRED):
        f = np.divide(2 * TP, POS + PRED, out=np.full(np.shape(TP), np.nan), where=(POS + PRED) > 0)
        f = np.where(POS > 0, f, np.nan)
        return np.nanmean(f, axis=-1)

    def ece(n, c, a):
        tot = n.sum(-1, keepdims=True)
        gap = np.abs(np.divide(c, n, out=np.zeros(np.shape(n)), where=n > 0) -
                     np.divide(a, n, out=np.zeros(np.shape(n)), where=n > 0))
        return (n / tot * gap).sum(-1)

    tab, e0 = reliability(conf, correct)
    return {"steps": int(len(y)), "proofs": int(P), "accuracy": float(correct.mean()),
            "accuracy_ci": interval((W @ Cp) / (W @ Np)),
            "macro_f1": float(mf1(tp.sum(0), npos.sum(0), npred.sum(0))),
            "macro_f1_ci": interval(mf1(W @ tp, W @ npos, W @ npred)),
            "ece": e0, "ece_ci": interval(ece(W @ Nb, W @ Cb, W @ Ab)),
            "mean_confidence": float(conf.mean()),
            "majority_baseline": float(np.bincount(y).max() / len(y)), "_table": tab}


def folder_groups(folders: pd.Series, labelled: np.ndarray, min_share: float = FOLDER_MIN_SHARE) -> pd.Series:
    """Top-level folders with at least ``min_share`` of the labelled steps keep their name; the rest are
    held out together as "smaller folders"."""
    share = folders[labelled].value_counts(normalize=True)
    big = set(share[share >= min_share].index) - {"other"}
    return folders.where(folders.isin(big), "smaller folders")


def run_classifier(st: pd.DataFrame, B: int, seed: int, n_jobs: int = 4, log=print) -> dict:
    from .context_free import count_matrix, file_folds, full_tokens
    from .evaluate import folder_label

    t0 = time.time()
    X = count_matrix(st["state_before"].fillna("").astype(str).tolist(), full_tokens)
    lab = st["consensus"].notna().to_numpy()
    codes, names = pd.factorize(st.loc[lab, "consensus"].astype(str))     # class ids over labelled rows only
    y = np.full(len(st), -1)
    y[lab] = codes
    rows = np.flatnonzero(y >= 0)
    yr = y[rows]
    pidx = pd.factorize(st["proof_id"].to_numpy()[rows])[0]
    folders = st["file_path"].map(folder_label).fillna("other")
    groups = folder_groups(folders, y >= 0)
    schemes = {"file cross-fit (5 folds by Mathlib file)":
                   file_folds(st["file_path"].fillna("").astype(str).to_numpy(), 5, seed),
               "leave one top-level folder out": pd.factorize(groups)[0]}
    out = {"classes": int(len(names)), "steps": int(len(rows)), "schemes": {}, "tables": [], "folders": []}
    for name, fold in schemes.items():
        S = crossfit_scores(X, y, fold, seed=seed, n_jobs=n_jobs, rows=rows)
        fr = fold[rows]
        Pm, temps = crossfit_probs(S, yr, fr)
        sc = classifier_scores(yr, Pm, pidx, B, seed)
        tab = sc.pop("_table").assign(scheme=name)
        out["tables"].append(tab)
        out["schemes"][name] = {**sc, "temperatures": temps}
        pred = Pm.argmax(1)
        g = groups.to_numpy()[rows]
        for grp in pd.unique(g):
            m = g == grp
            out["folders"].append({"scheme": name, "folder": grp, "steps": int(m.sum()),
                                   "accuracy": float((pred[m] == yr[m]).mean())})
        log(f"  classifier, {name}: accuracy {sc['accuracy']:.3f}, macro-F1 {sc['macro_f1']:.3f}, "
            f"ECE {sc['ece']:.3f} ({time.time() - t0:.0f}s)")
    out["group_sizes"] = groups[y >= 0].value_counts().to_dict()
    return out


# =========================================================================== tables and report


def _ci(c, d: int = 3) -> str:
    if c is None or not len(c) or not all(np.isfinite(np.asarray(c, float))):
        return ""
    return f"[{c[0]:.{d}f}, {c[1]:.{d}f}]"


def _f(x, d: int = 3) -> str:
    return "n/a" if x is None or not np.isfinite(float(x)) else f"{float(x):.{d}f}"


def _fc(x, c, d: int = 3) -> str:
    s = _f(x, d)
    return s if s == "n/a" else f"{s} {_ci(c, d)}".strip()


def label_set_table(res: dict) -> pd.DataFrame:
    gold = res["gold"].set_index("key") if len(res["gold"]) else pd.DataFrame()
    cal = res.get("calibrated")
    rows = []
    for s in res["singles"]:
        r = {k: s[k] for k in ("key", "judge", "context", "universe", "labelled_steps", "proofs",
                               "steps_outside_pilot", "source", "note")}
        q = s.get("seq") or {}
        for k in SEQ_METRICS:
            r[k], r[k + "_ci"] = q.get(k, np.nan), q.get(k + "_ci", [np.nan] * 2)
        rho = s.get("rho_wp") or {}
        for c, nm in (("all3", "rho_wp_all3"), ("headline", "rho_wp_cos")):
            r[nm] = rho.get(c, {}).get("ratio", np.nan)
            r[nm + "_ci"] = rho.get(c, {}).get("ci", [np.nan] * 2)
        r["rho_wp_proofs"] = rho.get("proofs", np.nan)
        if s["key"] in gold.index:
            g = gold.loc[s["key"]]
            for k in ("coverage", "accuracy", "balanced_accuracy", "macro_f1"):
                r[f"gold_{k}"] = g[k]
                if k != "coverage":
                    r[f"gold_{k}_ci"] = g[k + "_ci"]
            r["gold_items"] = g["items"]
        if s["key"] == "consensus/A" and cal:
            for c, nm in (("all3", "calibrated_rho_wp_all3"), ("head", "calibrated_rho_wp_cos")):
                r[nm] = cal[c]["calibrated"]
                r[nm + "_ci"] = cal[c]["calibrated_ci"]
                r[nm + "_estimable"] = cal[c]["estimable"]
        rows.append(r)
    return pd.DataFrame(rows)


def _short(j: str) -> str:
    from . import judge_families as JF

    return j if j == "consensus" else JF.short(j)


def _pair_row(pr: pd.DataFrame, a: str, b: str):
    if pr is None or not len(pr):
        return None
    m = pr[(pr["a"] == a) & (pr["b"] == b)]
    return m.iloc[0] if len(m) else None


def readings(S: dict, tabs: dict) -> list[str]:
    """The main numbers in a few sentences (every number read from the tables below)."""
    out = []
    ls, pr = tabs.get("label_sets"), tabs.get("pairs")
    if ls is not None and len(ls):
        g = ls.set_index("key")
        if {"haiku/A", "sonnet/A", "consensus/A"} <= set(g.index):
            h, so, c = g.loc["haiku/A"], g.loc["sonnet/A"], g.loc["consensus/A"]
            out.append(f"- Judge choice on the pilot: rho_wp is {_fc(c['rho_wp_all3'], c['rho_wp_all3_ci'])} from the "
                       f"consensus, {_fc(h['rho_wp_all3'], h['rho_wp_all3_ci'])} from Haiku alone and "
                       f"{_fc(so['rho_wp_all3'], so['rho_wp_all3_ci'])} from Sonnet alone; the raw ratio is "
                       f"{_f(c['raw_macro'])}, {_f(h['raw_macro'])} and {_f(so['raw_macro'])}.  Switch prevalence "
                       f"moves much more ({_f(c['prevalence'])}, {_f(h['prevalence'])}, {_f(so['prevalence'])}), "
                       "because single-judge sequences are longer.")
    for a, b, what in (("step/A-nh", "step/C", "names hidden"), ("step/A-og", "step/B", "statement shown")):
        r = _pair_row(pr, a, b)
        if r is not None and np.isfinite(r.get("rho_diff", np.nan)):
            out.append(f"- Context, Step judge, one goal with {what} ({int(r['rho_proofs']):,} proofs): rho_wp "
                       f"{_f(r['rho_a'])} reading the whole proof against {_f(r['rho_b'])} reading one goal; "
                       f"whole-proof minus one-goal gap {_fc(r['rho_diff'], r['rho_diff_ci'])}.  Prevalence gap "
                       f"{_fc(r['prevalence_diff'], r['prevalence_diff_ci'])}; step agreement "
                       f"{_fc(r['agreement'], r['agreement_ci'])}, kappa {_fc(r['kappa'], r['kappa_ci'])}.")
    for j in ("haiku", "sonnet"):
        r = _pair_row(pr, f"{j}/A-rerun", f"{j}/As")
        rr = _pair_row(pr, f"{j}/A", f"{j}/A-rerun")
        if r is not None and rr is not None and np.isfinite(r.get("rho_diff", np.nan)):
            out.append(f"- {j.capitalize()}, reading order and reruns (300-proof control): in order minus shuffled "
                       f"rho_wp {_fc(r['rho_diff'], r['rho_diff_ci'])}; two in-order runs differ by "
                       f"{_fc(rr['rho_diff'], rr['rho_diff_ci'])} and agree on {_f(rr['agreement'])} of steps "
                       f"(kappa {_f(rr['kappa'])}).")
    cal = (S.get("matrix") or {}).get("calibrated")
    if cal:
        a = cal["all3"]
        out.append(f"- Expert calibration of the consensus rho_wp: {_fc(a['calibrated'], a['calibrated_ci'])}"
                   + ("; not estimable, the expert sample holds too few far switches." if not a["estimable"] else "."))
    f = tabs.get("families")
    if f is not None and len(f):
        base = f.iloc[0]
        rest = f.iloc[1:]
        acc0 = _fc(base["plurality_accuracy"], base["plurality_accuracy_ci"])
        out.append(f"- Leave one family out ({int(base['problems'])} gold problems): plurality accuracy {acc0} "
                   f"with all seven judges and {_f(rest['plurality_accuracy'].min())} to "
                   f"{_f(rest['plurality_accuracy'].max())} with one family dropped; Fleiss' kappa of the errors "
                   f"{_f(base['fleiss_kappa_errors'], 2)}, {_f(rest['fleiss_kappa_errors'].min(), 2)} to "
                   f"{_f(rest['fleiss_kappa_errors'].max(), 2)} with one family dropped.")
    pl = tabs.get("pooled")
    if pl is not None and len(pl):
        d = pl[pl["pool"] == "research projects"]
        b0 = d[d["dropped"] == "none"].iloc[0]
        rest = d[d["dropped"] != "none"]
        out.append(f"- Leave one project out: pooled rho_wp over the {len(rest)} research projects "
                   f"{_fc(b0['rho_wp'], b0['rho_wp_ci'])}, {_f(rest['rho_wp'].min())} to {_f(rest['rho_wp'].max())} "
                   f"with one project dropped; pooled prevalence {_f(b0['prevalence'])}, "
                   f"{_f(rest['prevalence'].min())} to {_f(rest['prevalence'].max())}.")
    cl = tabs.get("classifier")
    if cl is not None and len(cl):
        rows = [f"{r['scheme']}: accuracy {_fc(r['accuracy'], r['accuracy_ci'])}, macro-F1 "
                f"{_fc(r['macro_f1'], r['macro_f1_ci'])}, ECE {_fc(r['ece'], r['ece_ci'])}" for _, r in cl.iterrows()]
        out.append("- Goal-only classifier against the consensus, " + "; ".join(rows) + ".")
    return (["## Main readings", ""] + out + [""]) if out else []


def report(S: dict, tabs: dict) -> str:
    L = ["# Annotation matrix: label sets, judges, families, projects and the goal-only classifier", "",
         "No API call; every number is recomputed from label tables in the repository (and, for the research",
         "projects, from the `archive/mac-results` tag read with `git show`).  95% intervals are percentile",
         f"bootstraps over proofs ({S['n_boot']} draws, seed {S['seed']}; gold problems in part 3).", "",
         "Command:", "", "```", S["command"], "```", "",
         "Contexts: " + "; ".join(f"**{k}** {v}" for k, v in CONTEXTS.items()) + ".", ""]
    L += readings(S, tabs)
    if "matrix" in S:
        M = S["matrix"]
        ls = tabs["label_sets"]
        L += ["## 1. Label sets", "",
              "Switch prevalence is the share of proofs with two or more labelled steps that change area at least",
              "once.  Off-main share: labelled steps outside the proof's most frequent area (pooled over steps).",
              "Raw ratio: the switch rate over the rate expected if each proof's own areas were shuffled (mean over",
              "proofs, as in `projects_compare`; the pooled-over-moves version is in `label_sets.csv`).  rho_wp: the",
              "within-proof matched ratio, all three similarity measures.  Each label set is measured on its own",
              "steps, so label sets on different proof samples are not directly comparable here; part 1b compares",
              "them on shared steps.", "",
              "| label set | judge | context | proofs | steps | prevalence | off-main share | raw ratio | rho_wp |",
              "|---|---|---|---:|---:|---|---|---|---|"]
        for _, r in ls.iterrows():
            L.append(f"| {r['key']} | {r['judge']} | {r['context']} | {r['proofs']:,} | {r['labelled_steps']:,} | "
                     f"{_fc(r['prevalence'], r['prevalence_ci'])} | {_fc(r['off_micro'], r['off_micro_ci'])} | "
                     f"{_fc(r['raw_macro'], r['raw_macro_ci'])} | {_fc(r['rho_wp_all3'], r['rho_wp_all3_ci'])} |")
        L += ["", "Macro versions (switch rate and off-main share averaged over proofs instead of pooled) and the",
              "cosine-cell rho_wp are in `label_sets.csv`.  The expert label sets cover sampled pairs of steps, not",
              "whole proofs, so only their agreement with the judges is reported."]
        g = M["gold"]
        if len(g):
            L += ["", "### Gold accuracy (statement level, 158 shared gold problems of `judge_families`)", "",
                  "Defined per judge, not per context: the gold problems are whole statements, so every context of",
                  "one judge carries the same number.  The consensus abstains where Haiku and Sonnet differ.", "",
                  "| judge | coverage | accuracy | balanced accuracy (macro) | macro-F1 |", "|---|---|---|---|---|"]
            for j, r in g.drop_duplicates("gold_judge").iterrows():
                L.append(f"| {r['gold_judge']} | {r['coverage']:.3f} | "
                         f"{_fc(r['accuracy'], r['accuracy_ci'])} | "
                         f"{_fc(r['balanced_accuracy'], r['balanced_accuracy_ci'])} | "
                         f"{_fc(r['macro_f1'], r['macro_f1_ci'])} |")
        cal = M.get("calibrated")
        if cal:
            a, h = cal["all3"], cal["head"]
            L += ["", "### Calibrated ratio (Claude consensus only)", "",
                  "`calibration.expert_estimates` (difference estimator with the expert's step labels on the",
                  "sampled pairs) is defined only for the consensus, whose population the expert's sample was drawn",
                  "from.", "",
                  f"- all three measures: judges {_fc(a['judge'], a['judge_ci'])}, calibrated "
                  f"{_fc(a['calibrated'], a['calibrated_ci'])}"
                  + ("" if a["estimable"] else " (not estimable: too few far switches seen by the expert)"),
                  f"- cosine cells: judges {_fc(h['judge'], h['judge_ci'])}, calibrated "
                  f"{_fc(h['calibrated'], h['calibrated_ci'])}" + ("" if h["estimable"] else " (not estimable)"),
                  f"- adjacent switch rate: judges {_f(cal['switch_rate']['judge'])}, calibrated "
                  f"{_fc(cal['switch_rate']['calibrated'], cal['switch_rate']['calibrated_ci'])}"]
        pr = tabs["pairs"]
        if len(pr):
            keys = [k for k in ls["key"] if k in set(pr["a"]) | set(pr["b"])]
            kap = {(r["a"], r["b"]): r["kappa"] for _, r in pr.iterrows()}
            kap.update({(b, a): v for (a, b), v in list(kap.items())})
            L += ["", "## 1b. Pairs of label sets on their shared steps", "",
                  "Cohen's kappa on the steps both label sets labelled (blank: fewer than "
                  f"{MIN_SHARED_STEPS} shared steps, or one set is built from the other).  Every pair, with",
                  "agreement, macro-F1, step and proof counts and intervals, is in `pairs.csv`.", "",
                  "| | " + " | ".join(keys) + " |", "|---|" + "---:|" * len(keys)]
            for a in keys:
                L.append(f"| {a} | " + " | ".join("1" if a == b else (f"{kap[(a, b)]:.2f}" if (a, b) in kap else "")
                                                   for b in keys) + " |")
            key = pr["same_judge"] | pr["a"].eq("consensus/A") | pr["b"].str.startswith("expert")
            L += ["", "Pairs of the same judge, pairs with the consensus and pairs with the expert, with intervals.",
                  "Agreement: share of shared steps with the same code (micro).  Macro-F1: mean over MSC classes of",
                  "the per-class overlap of the two labellings (macro; its intervals are wide and lean upward because",
                  "rare classes drop out of some resamples).  The expert labelled steps where Haiku and Sonnet agree,",
                  "so Haiku, Sonnet and the consensus score the same against the expert.", "",
                  "| a | b | steps | proofs | agreement | kappa | macro-F1 |", "|---|---|---:|---:|---|---|---|"]
            for _, r in pr[key].iterrows():
                L.append(f"| {r['a']} | {r['b']} | {r['steps']:,} | {r['proofs']:,} | "
                         f"{_fc(r['agreement'], r['agreement_ci'])} | {_fc(r['kappa'], r['kappa_ci'])} | "
                         f"{_fc(r['macro_f1'], r['macro_f1_ci'])} |")
            gp = pr[pr["rho_a"].notna() & key] if "rho_a" in pr else pr.iloc[0:0]
            if len(gp):
                L += ["", "### Sequence metrics on shared steps (a minus b)", "",
                      "Both labellings on exactly the same steps, pairs and proofs; differences with a paired proof",
                      "bootstrap.  Where a is context A and b is context B or C of the same judge, the difference is",
                      "the whole-proof minus one-goal gap; A against As is the reading-order gap; two A runs of one",
                      "judge give the run-to-run spread.  Every pair is in `pairs.csv`.", "",
                      "| a | b | proofs | rho_wp a | rho_wp b | rho_wp a - b | prevalence a - b | off-main a - b |",
                      "|---|---|---:|---|---|---|---|---|"]
                order = gp.assign(_k=~gp["same_judge"]).sort_values(["_k", "a", "b"])
                for _, r in order.iterrows():
                    L.append(f"| {r['a']} | {r['b']} | {int(r['rho_proofs']):,} | {_fc(r['rho_a'], r['rho_a_ci'])} | "
                             f"{_fc(r['rho_b'], r['rho_b_ci'])} | {_fc(r['rho_diff'], r['rho_diff_ci'])} | "
                             f"{_fc(r['prevalence_diff'], r['prevalence_diff_ci'])} | "
                             f"{_fc(r['off_micro_diff'], r['off_micro_diff_ci'])} |")
        L += ["", "## 2. Per-judge recompute (pilot, Mathlib proofs)", "",
              "| labels | proofs | prevalence | switch rate | raw ratio | rho_wp all three | rho_wp cosine |",
              "|---|---:|---|---|---|---|---|"]
        for k in ("haiku/A", "sonnet/A", "consensus/A"):
            r = ls[ls["key"] == k]
            if not len(r):
                continue
            r = r.iloc[0]
            L.append(f"| {k} | {r['proofs']:,} | {_fc(r['prevalence'], r['prevalence_ci'])} | "
                     f"{_fc(r['switch_macro'], r['switch_macro_ci'])} | {_fc(r['raw_macro'], r['raw_macro_ci'])} | "
                     f"{_fc(r['rho_wp_all3'], r['rho_wp_all3_ci'])} | {_fc(r['rho_wp_cos'], r['rho_wp_cos_ci'])} |")
        L += ["", "One judge alone labels every step it reads, so its sequences are longer and denser than the",
              "consensus sequences (which keep only steps where both judges agree); prevalence rises with sequence",
              "length, so the single-judge prevalence is not the consensus prevalence with noise added."]
        if "projects" in S and len(tabs.get("judges", [])):
            L += ["", "Research projects pooled (part 4 rules):", "",
                  "| labels | proofs | prevalence | raw ratio | rho_wp all three |", "|---|---:|---|---|---|"]
            for _, r in tabs["judges"].iterrows():
                L.append(f"| {r['labels']} | {r['proofs']:,} | {_fc(r['prevalence'], r['prevalence_ci'])} | "
                         f"{_fc(r['raw_ratio'], r['raw_ratio_ci'])} | {_fc(r['rho_wp'], r['rho_wp_ci'])} |")
    if "families" in S:
        f = tabs["families"]
        L += ["", "## 3. Leave one model family out (gold problems)", "",
              "Plurality vote of the judges kept; a tie gives the gold code 1/k credit when it is among the k tied",
              "codes (the chance a random tie-break is right).  Error agreement: Fleiss' kappa of the judges'",
              "wrong-or-right indicators and the mean of their pairwise Cohen's kappas.", "",
              "| dropped | judges | plurality accuracy | change | ties | Fleiss kappa of errors | change "
              "| mean pairwise kappa | all right |",
              "|---|---:|---|---|---:|---|---|---|---|"]
        for _, r in f.iterrows():
            L.append(f"| {r['dropped']} | {r['judges']} | {_fc(r['plurality_accuracy'], r['plurality_accuracy_ci'])} | "
                     f"{_fc(r.get('accuracy_change'), r.get('accuracy_change_ci'))} | {r['tied_share']:.3f} | "
                     f"{_fc(r['fleiss_kappa_errors'], r['fleiss_kappa_errors_ci'], 2)} | "
                     f"{_fc(r.get('fleiss_change'), r.get('fleiss_change_ci'), 2)} | "
                     f"{_fc(r['mean_pair_kappa_errors'], r['mean_pair_kappa_errors_ci'], 2)} | "
                     f"{_fc(r['all_right'], r['all_right_ci'])} |")
    if "projects" in S:
        P = S["projects"]
        pt, pl = tabs["projects"], tabs["pooled"]
        L += ["", "## 4. Leave one project out", "",
              "Rules of `projects_compare`: Claude consensus, nested parents dropped, proofs of 8 or more tactics.",
              P.get("note", "")]
        if P.get("absent"):
            L.append(f"Not available (no Claude labels or no step table): {', '.join(P['absent'])}.")
        L += ["", "| project | proofs | prevalence | raw ratio | rho_wp all three | rho_wp cosine |",
              "|---|---:|---|---|---|---|"]
        for _, r in pt[pt["labels"] == "consensus"].iterrows():
            L.append(f"| {r['name']} | {int(r['proofs']):,} | {_fc(r['prevalence'], r['prevalence_ci'])} | "
                     f"{_fc(r['raw_ratio'], r['raw_ratio_ci'])} | {_fc(r['rho_wp_all3'], r['rho_wp_all3_ci'])} | "
                     f"{_fc(r['rho_wp_cos'], r['rho_wp_cos_ci'])} |")
        if P.get("check"):
            L += ["", P["check"]]
        L += ["", "Pooled: prevalence and raw ratio over the pooled proofs; rho_wp as the sum over projects of",
              "adjacent switches over the sum of matched far switches (each project keeps its own similarity",
              "cells).  Proofs are resampled within each project.", "",
              "| pool | dropped | proofs | prevalence | raw ratio | rho_wp all three |", "|---|---|---:|---|---|---|"]
        for _, r in pl.iterrows():
            L.append(f"| {r['pool']} | {r['dropped']} | {int(r['proofs']):,} | "
                     f"{_fc(r['prevalence'], r['prevalence_ci'])} | {_fc(r['raw_ratio'], r['raw_ratio_ci'])} | "
                     f"{_fc(r['rho_wp'], r['rho_wp_ci'])} |")
    if "classifier" in S:
        Cs = S["classifier"]
        L += ["", "## 5. Goal-only classifier", "",
              "`context_free.crossfit` (linear SVM, C = 0.1, TF-IDF of the Lean tokens of the goal before the step),",
              f"trained on the Claude consensus ({Cs['steps']:,} steps, {Cs['classes']} classes).  Probabilities: a",
              "softmax of the SVM scores with a temperature per held-out fold fitted on the other folds' out-of-fold",
              f"scores.  Expected calibration error over {ECE_BINS} equal-width bins of the top-class probability.",
              "Held-out groups for the folder split: each top-level Mathlib folder with at least "
              f"{FOLDER_MIN_SHARE:.0%} of the labelled steps, and the remaining folders together.", "",
              "| held out by | accuracy | macro-F1 | ECE | mean confidence | majority class |",
              "|---|---|---|---|---|---|"]
        for nm, r in Cs["schemes"].items():
            L.append(f"| {nm} | {_fc(r['accuracy'], r['accuracy_ci'])} | {_fc(r['macro_f1'], r['macro_f1_ci'])} | "
                     f"{_fc(r['ece'], r['ece_ci'])} | {r['mean_confidence']:.3f} | {r['majority_baseline']:.3f} |")
        fo = tabs["classifier_folders"]
        if len(fo):
            w = fo.pivot_table(index="folder", columns="scheme", values="accuracy")
            n = fo.drop_duplicates("folder").set_index("folder")["steps"]
            cols = list(w.columns)
            L += ["", "Accuracy per held-out folder group:", "", "| folder | steps | " + " | ".join(cols) + " |",
                  "|---|---:|" + "---|" * len(cols)]
            for g_ in n.sort_values(ascending=False).index:
                L.append(f"| {g_} | {int(n[g_]):,} | " + " | ".join(_f(w.loc[g_, c]) for c in cols) + " |")
    L += ["", "## Inputs not found or not used", ""] + [f"- {k}: {v}" for k, v in S.get("inputs_missing", {}).items()]
    L += [f"- {k}: {v}" for k, v in NOT_REGISTERED.items()]
    L += ["", "Files: `summary.json`, `label_sets.csv`, `pairs.csv`, `gold.csv`, `families.csv`, `projects.csv`,",
          "`projects_pooled.csv`, `judges.csv`, `classifier.csv`, `reliability.csv`, `classifier_folders.csv`,",
          "`annotation_matrix.pdf` / `.png`.", ""]
    return "\n".join(L)


# =========================================================================== figure


def figure(tabs: dict, out: Path) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    ls, pr = tabs.get("label_sets"), tabs.get("pairs")
    with style.context():
        fig, axes = plt.subplots(2, 3, figsize=(style.TEXT_WIDTH, 5.2), layout="constrained")
        ax = axes.ravel()
        # A: kappa matrix
        if ls is not None and pr is not None and len(pr):
            keys = list(ls["key"]) + [k for k in pd.unique(pd.concat([pr["a"], pr["b"]])) if k not in set(ls["key"])]
            K = np.full((len(keys), len(keys)), np.nan)
            ix = {k: i for i, k in enumerate(keys)}
            for _, r in pr.iterrows():
                K[ix[r["a"]], ix[r["b"]]] = K[ix[r["b"]], ix[r["a"]]] = r["kappa"]
            im = ax[0].imshow(K, cmap=style.seq_cmap(), vmin=0, vmax=1, aspect="auto")
            ax[0].set_xticks(range(len(keys)), keys, rotation=90, fontsize=5)
            ax[0].set_yticks(range(len(keys)), keys, fontsize=5)
            cb = fig.colorbar(im, ax=ax[0], shrink=0.8)
            cb.set_label("Cohen's kappa, shared steps", fontsize=7)
            cb.ax.tick_params(labelsize=6)
        # B: rho_wp per label set
        if ls is not None and len(ls):
            d = ls[ls["rho_wp_all3"].notna()].reset_index(drop=True)
            cmap = {"A": style.ROLE["result"], "As": style.ROLE["secondary"], "B": style.ROLE["baseline"],
                    "C": style.ROLE["control"]}
            for i, r in d.iterrows():
                col, mk = cmap.get(r["context"], style.ROLE["context"])
                lo, hi = r["rho_wp_all3_ci"]
                ax[1].errorbar(r["rho_wp_all3"], i, xerr=[[r["rho_wp_all3"] - lo], [hi - r["rho_wp_all3"]]], fmt=mk,
                               color=col, ms=3.5, lw=1)
            ax[1].axvline(1, **style.REFERENCE_LINE)
            ax[1].set_yticks(range(len(d)), d["key"], fontsize=6)
            ax[1].invert_yaxis()
            ax[1].set_xlabel(r"$\rho_{wp}$ (all three measures)", fontsize=8)
            from matplotlib.lines import Line2D
            hs = [Line2D([], [], color=c, marker=m, ls="", ms=4, label=k) for k, (c, m) in cmap.items()
                  if k in set(d["context"])]
            ax[1].legend(handles=hs, fontsize=6, ncol=len(hs), loc="lower center", bbox_to_anchor=(0.5, 1.0),
                         handletextpad=0.1, columnspacing=0.6, frameon=False)
        # C: whole-proof minus one-goal (and reading-order) gaps, same judge
        if pr is not None and len(pr) and "rho_diff" in pr:
            g = pr[pr["same_judge"] & pr["rho_diff"].notna()].reset_index(drop=True)
            for i, r in g.iterrows():
                lo, hi = r["rho_diff_ci"]
                ax[2].errorbar(r["rho_diff"], i, xerr=[[r["rho_diff"] - lo], [hi - r["rho_diff"]]], fmt="o",
                               color=style.HERO, ms=3.5, lw=1)
            ax[2].axvline(0, **style.REFERENCE_LINE)
            ax[2].set_yticks(range(len(g)), [f"{a} - {b}" for a, b in zip(g["a"], g["b"])], fontsize=5.5)
            ax[2].invert_yaxis()
            ax[2].set_xlabel(r"$\rho_{wp}$ difference, shared steps", fontsize=8)
        # D: leave one family out
        f = tabs.get("families")
        if f is not None and len(f):
            y = np.arange(len(f))
            acc = f["plurality_accuracy"].to_numpy()
            lo = np.array([c[0] for c in f["plurality_accuracy_ci"]])
            hi = np.array([c[1] for c in f["plurality_accuracy_ci"]])
            ax[3].errorbar(acc, y, xerr=[acc - lo, hi - acc], fmt="o", color=style.HERO, ms=3.5, lw=1,
                           label="plurality accuracy")
            fk = f["fleiss_kappa_errors"].to_numpy()
            flo = np.array([c[0] for c in f["fleiss_kappa_errors_ci"]])
            fhi = np.array([c[1] for c in f["fleiss_kappa_errors_ci"]])
            ax[3].errorbar(fk, y + 0.25, xerr=[fk - flo, fhi - fk], fmt="s", color=style.CONTRAST, ms=3, lw=1,
                           label="Fleiss kappa of errors")
            ax[3].set_yticks(y, ["all seven" if d == "none" else f"without {d}" for d in f["dropped"]], fontsize=6)
            ax[3].invert_yaxis()
            ax[3].set_xlabel("gold problems", fontsize=8)
            ax[3].legend(fontsize=5.5, ncol=1, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
        # E: leave one project out
        pl = tabs.get("pooled")
        pt = tabs.get("projects")
        if pl is not None and len(pl):
            d = pl[pl["pool"] == "research projects"].reset_index(drop=True)
            labels = ["all research" if x == "none" else f"without {x}" for x in d["dropped"]]
            v = d["rho_wp"].to_numpy()
            lo = np.array([c[0] for c in d["rho_wp_ci"]])
            hi = np.array([c[1] for c in d["rho_wp_ci"]])
            ax[4].errorbar(v, np.arange(len(d)), xerr=[v - lo, hi - v], fmt="o", color=style.HERO, ms=3.5, lw=1,
                           label="pooled")
            n0 = len(d)
            if pt is not None and len(pt):
                c = pt[(pt["labels"] == "consensus")].reset_index(drop=True)
                for i, r in c.iterrows():
                    lo_, hi_ = r["rho_wp_all3_ci"]
                    ax[4].errorbar(r["rho_wp_all3"], n0 + i, xerr=[[r["rho_wp_all3"] - lo_], [hi_ - r["rho_wp_all3"]]],
                                   fmt="s", color=style.CONTRAST, ms=3, lw=1, label="one project" if i == 0 else None)
                labels += list(c["name"])
            ax[4].axvline(1, **style.REFERENCE_LINE)
            ax[4].set_yticks(range(len(labels)), labels, fontsize=5.5)
            ax[4].invert_yaxis()
            ax[4].set_xlabel(r"$\rho_{wp}$ (all three measures)", fontsize=8)
            ax[4].legend(fontsize=5.5, ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
        # F: reliability of the goal-only classifier
        rel = tabs.get("reliability")
        if rel is not None and len(rel):
            ax[5].plot([0, 1], [0, 1], **style.REFERENCE_LINE)
            roles = (style.ROLE["result"], style.ROLE["baseline"])
            for (nm, g), (col, mk) in zip(rel.groupby("scheme", sort=False), roles):
                g = g[g["steps"] > 0]
                ax[5].plot(g["mean_confidence"], g["accuracy"], marker=mk, color=col, ms=3, lw=1,
                           label="by file" if "file" in nm else "by folder")
            ax[5].set_xlabel("top-class probability", fontsize=8)
            ax[5].set_ylabel("accuracy vs consensus", fontsize=8)
            ax[5].legend(fontsize=6, loc="upper left")
        for a in ax:
            a.tick_params(labelsize=6)
        style.panel_labels(ax, y=1.08, xs=[-0.55, -0.75, -0.95, -0.75, -0.75, -0.3])
    paths = style.save(fig, out / "annotation_matrix")
    plt.close(fig)
    return paths


# =========================================================================== run


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, pd.DataFrame):
        return [_jsonable(r) for r in o.to_dict(orient="records")]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def default_paths() -> dict:
    return {"repro": str(REPRO), "pilot_labels": str(REPRO / "pilot_judge_labels.parquet"),
            "pilot_steps": str(REPRO / "pilot_steps.parquet"),
            "expert_labels": "results/calibration/expert/labels.csv",
            "expert_goal_labels": "results/calibration/goal_only/labels.csv",
            "expert_design": "data/expert",
            "gold_predictions": "results/judge_families/analysis/predictions_shared.csv",
            "projects_csv": "results/robustness/projects_compare/projects.csv",
            "cases_root": default_cases_root(), "cases_git": ".", "cases_ref": "archive/mac-results"}


def check_projects(pt: pd.DataFrame, path: str | Path) -> str:
    """Compare the recomputed per-project numbers with the committed ``projects_compare`` table."""
    path = Path(path)
    if not path.exists() or not len(pt):
        return ""
    ref = pd.read_csv(path)
    ref = ref[ref["view"] == "8+ tactics"].set_index("project")
    diffs = []
    for _, r in pt[pt["labels"] == "consensus"].iterrows():
        if r["project"] in ref.index:
            q = ref.loc[r["project"]]
            diffs.append(max(abs(r["prevalence"] - q["prevalence"]), abs(r["raw_ratio"] - q["ratio"]),
                             abs(r["rho_wp_all3"] - q["rho_wp_all3"])))
    if not diffs:
        return ""
    return (f"Check against `{path}` (8+ tactics view): the largest absolute difference in prevalence, raw ratio "
            f"or rho_wp over the {len(diffs)} projects is {max(diffs):.4f}.")


def run(out: str | Path = DEFAULT_OUT, n_boot: int = 1000, seed: int = 0, parts=PARTS, paths: dict | None = None,
        n_jobs: int = 4, command: str = "", log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    paths = {**default_paths(), **(paths or {})}
    if not REGISTRY:
        default_registry()
    S: dict = {"command": command, "n_boot": n_boot, "seed": seed, "parts": list(parts), "inputs_missing": {}}
    tabs: dict = {}
    data = None
    if "matrix" in parts or "classifier" in parts:
        log("loading label sets")
        data = load_data(paths, log=log)
        S["inputs_missing"].update({k: v for k, v in data.skipped.items()})
        S["universes"] = {u: int(len(r)) for u, r in data.universes.items()}
    if "matrix" in parts:
        log("part 1: annotation matrix")
        M = run_matrix(data, paths, n_boot, seed, log)
        tabs["label_sets"] = label_set_table(M)
        tabs["pairs"] = pd.DataFrame(M["pairs"])
        tabs["gold"] = M["gold"]
        S["matrix"] = {"singles": M["singles"], "pairs": M["pairs"], "gold": M["gold"], "calibrated": M["calibrated"],
                       "registry": [{"key": ls.key, "judge": ls.judge, "context": ls.context, "universe": ls.universe,
                                     "source": ls.source, "sequence": ls.sequence} for ls in data.sets]}
        if not len(M["gold"]):
            S["inputs_missing"]["gold predictions"] = paths["gold_predictions"]
        if M["calibrated"] is None:
            S["inputs_missing"]["expert design"] = paths["expert_design"]
    if "families" in parts:
        log("part 3: leave one family out")
        tabs["families"] = lofo_gold(paths["gold_predictions"], n_boot, seed)
        S["families"] = tabs["families"]
    if "projects" in parts:
        log("part 4: leave one project out")
        P = run_projects(paths, n_boot, seed, log)
        tabs["projects"], tabs["pooled"], tabs["judges"] = P["projects"], P["pooled"], P["judges"]
        P["check"] = check_projects(P["projects"], paths["projects_csv"])
        S["projects"] = {k: v for k, v in P.items()}
        for name in P["absent"]:
            S["inputs_missing"][f"project {name}"] = "no Claude labels or step table"
    if "classifier" in parts:
        log("part 5: goal-only classifier")
        Cl = run_classifier(data.st, n_boot, seed, n_jobs=n_jobs, log=log)
        tabs["reliability"] = pd.concat(Cl.pop("tables"), ignore_index=True)
        tabs["classifier_folders"] = pd.DataFrame(Cl["folders"])
        tabs["classifier"] = pd.DataFrame([{"scheme": k, **{kk: vv for kk, vv in v.items() if kk != "temperatures"}}
                                           for k, v in Cl["schemes"].items()])
        S["classifier"] = Cl
    files = {"label_sets": "label_sets.csv", "pairs": "pairs.csv", "gold": "gold.csv", "families": "families.csv",
             "projects": "projects.csv", "pooled": "projects_pooled.csv", "judges": "judges.csv",
             "classifier": "classifier.csv", "reliability": "reliability.csv",
             "classifier_folders": "classifier_folders.csv"}
    for k, f in files.items():
        if k in tabs and tabs[k] is not None and len(tabs[k]):
            tabs[k].to_csv(out / f, index=False)
    S["figure"] = [str(p) for p in figure(tabs, out)]
    S["seconds"] = round(time.time() - t0, 1)
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(report(S, tabs))
    log(f"done in {S['seconds']:.0f}s; outputs in {out}")
    return {"summary": S, "tables": tabs}


def redraw(out: str | Path) -> list[Path]:
    """Draw the figure again from the CSV files in ``out`` (no computation)."""
    out = Path(out)
    files = {"label_sets": "label_sets.csv", "pairs": "pairs.csv", "families": "families.csv",
             "projects": "projects.csv", "pooled": "projects_pooled.csv", "reliability": "reliability.csv"}
    tabs = {}
    for k, f in files.items():
        if (out / f).exists():
            d = pd.read_csv(out / f)
            for c in d.columns:
                if c.endswith("_ci"):
                    d[c] = d[c].map(lambda v: json.loads(v.replace("nan", "NaN")) if isinstance(v, str)
                                    else [np.nan] * 2)
            tabs[k] = d
    return figure(tabs, out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.annotation_matrix", description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--parts", default=",".join(PARTS), help="comma-separated subset of " + ",".join(PARTS))
    ap.add_argument("--cases-root", help="folder holding cases/<project> and pfr/ (default: "
                                         "data/repro/case_labels/results, else read them from --cases-ref with git show)")
    ap.add_argument("--cases-git", default=".", help="repository to read --cases-ref from")
    ap.add_argument("--cases-ref", default=None, help="read the project tables from this ref with git show "
                                                       "(default archive/mac-results when data/repro has no copy)")
    ap.add_argument("--add", action="append", default=[],
                    help="one more label set: KEY=PATH::JUDGE_ID::DISPLAY::CONTEXT[::UNIVERSE]")
    ap.add_argument("--n-jobs", type=int, default=4)
    ap.add_argument("--redraw", action="store_true", help="only draw the figure again from the CSVs in --out")
    ap.add_argument("--mathlib-judges", action="store_true",
                    help="only write mathlib_judges.csv (Mathlib prevalence under the consensus and each Claude judge)")
    a = ap.parse_args(argv)
    if a.mathlib_judges:
        Path(a.out).mkdir(parents=True, exist_ok=True)
        mathlib_judges(B=a.n_boot, seed=a.seed).to_csv(Path(a.out) / "mathlib_judges.csv", index=False)
        return 0
    if a.redraw:
        redraw(a.out)
        return 0
    default_registry()
    for spec in a.add:
        add_from_spec(spec)
    parts = tuple(p.strip() for p in a.parts.split(",") if p.strip())
    bad = set(parts) - set(PARTS)
    if bad:
        raise SystemExit(f"unknown parts {sorted(bad)}")
    cases_root = a.cases_root or (None if a.cases_ref else default_cases_root())
    paths = {"cases_root": cases_root, "cases_git": a.cases_git, "cases_ref": a.cases_ref or "archive/mac-results"}
    args = argv if argv is not None else sys.argv[1:]
    cmd = "PYTHONPATH=src python -m markov_lean.annotation_matrix " + " ".join(args)
    run(a.out, a.n_boot, a.seed, parts, paths, a.n_jobs, command=cmd.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
