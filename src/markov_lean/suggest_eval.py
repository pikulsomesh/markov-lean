"""Offline evaluation of the saturation and next-area tool: next area, detours, stalls and lemmas, held out.

    python -m markov_lean.suggest_eval --labels data/pilot3/judge_labels.parquet \\
        --steps data/pilot3/sample_steps.parquet --rc-cache /tmp/work/rc_cache \\
        --cases <case labels folder> --traces <folder of search trace.parquet files> \\
        --out results/robustness/suggest_eval

No API call.  About an hour on a 4-vCPU cloud machine.  ``--rc-cache`` is the cache that
``markov_lean.retrieval_check`` writes (corpus, evaluation steps, cited premises, popularity).

**Held-out unit.**  Mathlib files are hashed into five folds (the same hash as the retrieval check), so a
proof is never scored by a model that saw another proof from its file.  Fold 0 tunes the few pooling
weights; every Mathlib number is the mean over the other four folds, each scored by models fitted on the
four folds it is not in.  Research projects are scored by models fitted on all Mathlib proofs (transfer).
Intervals are 95% percentile intervals from bootstrap resamples of proofs (of problems for search trees);
differences between models are paired on the same resamples.

**Task 1, next area.**  At every move from a labelled step i to the next labelled step i+1 the model sees
steps 1..i (their areas and goals before the tactic) and gives a distribution over the next step's area.
Scored by log loss on all moves; for the next step switching, the area under the ROC curve (AUROC) and the
expected calibration error (ECE: the share-weighted gap between predicted probability and observed
frequency over ten equal-width bins); and, on switches, the rank of the true destination among the areas
other than the current one (top-1, top-3, mean reciprocal rank) and the ECE of the top destination's
probability.  Baselines: the most frequent next area; the current area only (stay with the training stay
rate, otherwise the most frequent destinations); a first-order Markov chain on areas; the
home-and-excursion model alone.  The tool pools the home-and-excursion model with a goal-text model.  Its
deployable version replaces the judges' areas of steps 1..i by the area tagger's.

**Task 2a, detour or lasting move.**  Right after a switch from A to B (steps 1..i+1 seen), predict
whether the proof comes back to A (detour) or never does (lasting move).

**Task 2b, stall.**  On a prover's best-first search trees (miniF2F runs on the Mac), an expanded node of
a solved problem is *stalled* when no proof was found below it.  Predict it from the path from the root.

**Task 3, lemmas.**  At the first step after a switch from A to B, rank the 61,540 Mathlib theorems of the
retrieval corpus and score recall@k of the premises the step cites.  Methods: popularity; the most cited
lemmas of area B; the lemmas cited right after past A-to-B switches (*bridge lemmas*, backing off to any
switch into B, then to area B, then to popularity); BM25 (a bag-of-words ranking) on the goal; and BM25
plus a bridge-lemma bonus.  B is either the true destination or the tool's predicted top three.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from .suggest_tool import (FOLDS, STALL_AREA_FEATURES, STALL_FEATURES, TUNE_FOLD, Tagger, apply_pooling,
                           combine, destination, load_steps, m2_filter, m2_readout, path_features, sequences,
                           tagged_areas, tune_pooling)

SWITCH_THRESHOLD = 0.5  # the deployable tool changes area only when the tagger is at least this sure

EVAL_FOLDS = tuple(f for f in range(FOLDS) if f != TUNE_FOLD)
BINS = 10
CASES = {"carleson": ("results/cases/carleson/api/labels.parquet", "results/cases/carleson/steps.parquet"),
         "pnt": ("results/cases/pnt/api/labels.parquet", "results/cases/pnt/steps.parquet"),
         "sphere_packing": ("results/cases/sphere_packing/api/labels.parquet",
                            "results/cases/sphere_packing/steps.parquet"),
         "pfr": ("results/pfr/api/labels.parquet", "results/pfr/pfr_steps.parquet"),
         "navier_stokes": ("results/cases/navier_stokes/api/labels.parquet",
                           "results/cases/navier_stokes/judge_sample/steps.parquet"),
         "euler": ("results/cases/euler/api/labels.parquet", "results/cases/euler/judge_sample/steps.parquet")}
CASE_NAMES = {"carleson": "Carleson", "pnt": "PNT+", "sphere_packing": "Sphere packing", "pfr": "PFR",
              "navier_stokes": "Navier-Stokes (AI-written)", "euler": "Euler (AI-written)"}


# ----------------------------------------------------------------------------- moves


def moves_table(seqs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for p, r in enumerate(seqs.itertuples()):
        s = r.seq
        for i in range(len(s) - 1):
            rows.append((p, r.fold, i, int(s[i]), int(s[i + 1]), int(s[i + 1]) in set(s[: i + 1].tolist())))
    return pd.DataFrame(rows, columns=["p", "fold", "i", "cur", "nxt", "is_return"])


def dwell_of(seq: np.ndarray) -> np.ndarray:
    d = np.ones(len(seq), int)
    for i in range(1, len(seq)):
        d[i] = d[i - 1] + 1 if seq[i] == seq[i - 1] else 1
    return d


class Baselines:
    def __init__(self, k: int, alpha: float = 0.5):
        self.k, self.alpha = k, alpha

    def fit(self, seqs: list[np.ndarray]):
        k = self.k
        nxt = np.concatenate([s[1:] for s in seqs])
        cur = np.concatenate([s[:-1] for s in seqs])
        self.marg = (np.bincount(nxt, minlength=k) + self.alpha) / (len(nxt) + k * self.alpha)
        sw = cur != nxt
        self.stay = 1 - sw.mean()
        self.dest = (np.bincount(nxt[sw], minlength=k) + self.alpha)
        c1 = np.full((k, k), self.alpha)
        np.add.at(c1, (cur, nxt), 1)
        self.P1 = c1 / c1.sum(1, keepdims=True)
        return self

    def marginal(self, cur):
        return np.tile(self.marg, (len(cur), 1))

    def current_only(self, cur):
        d = destination(np.tile(self.dest, (len(cur), 1)), cur)
        return combine(cur, np.full(len(cur), 1 - self.stay), d)

    def chain(self, cur):
        return self.P1[cur]


def text_models(train: dict, test: dict, k: int) -> np.ndarray:
    """Goal text with the current area, home posterior and dwell: a switch model and a destination model."""
    from scipy.sparse import csr_matrix, hstack
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    from .suggest_tool import TOKEN

    eye, dw = np.eye(k), np.eye(7)

    def feats(d, vec, fit=False):
        T = vec.fit_transform(d["goal"]) if fit else vec.transform(d["goal"])
        return hstack([T, csr_matrix(eye[d["cur"]] * 3), csr_matrix(d["home"] * 3),
                       csr_matrix(dw[np.minimum(d["dwell"], 7) - 1])]).tocsr()

    vec = TfidfVectorizer(token_pattern=TOKEN, min_df=3, max_features=30000, sublinear_tf=True)
    Xa = feats(train, vec, fit=True)
    Xb = feats(test, vec)
    sw = train["cur"] != train["nxt"]
    ls = LogisticRegression(max_iter=1000, C=2.0).fit(Xa, sw.astype(int))
    s = ls.predict_proba(Xb)[:, 1]
    ld = LogisticRegression(max_iter=1000, C=2.0).fit(Xa[sw], train["nxt"][sw])
    d = np.full((len(test["cur"]), k), 1e-9)
    d[:, ld.classes_] = ld.predict_proba(Xb)
    return combine(test["cur"], s, destination(d, test["cur"]))


# ----------------------------------------------------------------------------- metrics


def _auc_setup(score: np.ndarray):
    order = np.argsort(score, kind="mergesort")
    s = score[order]
    grp = np.concatenate([[0], np.cumsum(s[1:] != s[:-1])])
    gid = np.empty_like(grp)
    gid[order] = grp
    return gid, int(grp[-1]) + 1


def _wauc(gid, ng, y, w) -> float:
    wp = np.bincount(gid, weights=w * y, minlength=ng)
    wn = np.bincount(gid, weights=w * (1 - y), minlength=ng)
    below = np.cumsum(wn) - wn
    den = wp.sum() * wn.sum()
    return float((wp * (below + 0.5 * wn)).sum() / den) if den > 0 else float("nan")


def _ece(conf, hit, w, bins: int = BINS) -> float:
    b = np.minimum((conf * bins).astype(int), bins - 1)
    num = np.abs(np.bincount(b, weights=w * (hit - conf), minlength=bins)).sum()
    return float(num / max(w.sum(), 1e-12))


class Scored:
    """Per-move quantities of one model's predictions, and their metrics under any weights."""

    def __init__(self, P: np.ndarray, cur_model: np.ndarray, cur: np.ndarray, nxt: np.ndarray, is_return: np.ndarray):
        n = len(cur)
        ar = np.arange(n)
        q = P / P.sum(1, keepdims=True)
        self.logp = np.log(np.clip(q[ar, nxt], 1e-12, None))
        self.s = np.clip(1 - q[ar, cur_model], 0, 1)
        self.sw = (cur != nxt).astype(float)
        d = q.copy()
        d[ar, cur_model] = -np.inf
        self.rank = (d > d[ar, nxt][:, None]).sum(1)
        self.rank[~np.isfinite(d[ar, nxt])] = q.shape[1]
        dm = np.where(np.isfinite(d), d, 0)
        self.dconf = dm.max(1) / np.clip(dm.sum(1), 1e-12, None)
        self.ret = is_return.astype(bool)
        self.gid, self.ng = _auc_setup(self.s)
        self.top = np.argsort(-dm, 1)[:, :3]

    def metrics(self, w: np.ndarray) -> dict:
        sw = self.sw == 1
        ws = w * sw
        r = self.rank
        out = {"log_loss": float(-(w * self.logp).sum() / w.sum()),
               "switch_auroc": _wauc(self.gid, self.ng, self.sw, w),
               "switch_ece": _ece(self.s, self.sw, w)}
        if ws.sum() > 0:
            out.update(dest_top1=float((ws * (r < 1)).sum() / ws.sum()), dest_top3=float((ws * (r < 3)).sum() / ws.sum()),
                       dest_mrr=float((ws / (r + 1)).sum() / ws.sum()),
                       dest_ece=_ece(self.dconf[sw], (r[sw] < 1).astype(float), w[sw]))
            for name, m in (("return", self.ret), ("new", ~self.ret)):
                wm = ws * m
                out[f"dest_top3_{name}"] = float((wm * (r < 3)).sum() / wm.sum()) if wm.sum() > 0 else float("nan")
        return out


def boot_weights(groups: np.ndarray, n_boot: int, seed: int):
    """Yield per-row weights: row counts of a bootstrap resample of the groups (first yield: all ones)."""
    rng = np.random.default_rng(seed)
    G = int(groups.max()) + 1
    yield np.ones(len(groups))
    for _ in range(n_boot):
        c = np.bincount(rng.integers(0, G, G), minlength=G).astype(float)
        yield c[groups]


def interval(est: float, boots: list[float]) -> dict:
    b = np.asarray([x for x in boots if np.isfinite(x)])
    lo, hi = (np.percentile(b, [2.5, 97.5]) if len(b) else (np.nan, np.nan))
    return {"est": float(est), "lo": float(lo), "hi": float(hi)}


def score_models(scored: dict[str, Scored], groups: np.ndarray, n_boot: int, seed: int, ref: list[str]) -> dict:
    """Metrics with intervals for every model, and paired differences from the reference models."""
    names = list(scored)
    rows: dict = defaultdict(lambda: defaultdict(list))
    for b, w in enumerate(boot_weights(groups, n_boot, seed)):
        m = {n: scored[n].metrics(w) for n in names}
        for n in names:
            for key, v in m[n].items():
                rows[n][key].append(v)
            for r in ref:
                if r != n and r in m:
                    for key, v in m[n].items():
                        rows[f"{n} minus {r}"][key].append(v - m[r][key])
    return {n: {key: interval(v[0], v[1:]) for key, v in d.items()} for n, d in rows.items()}


# ----------------------------------------------------------------------------- task 1 on Mathlib


def mathlib_folds(a: pd.DataFrame, seqs: pd.DataFrame, areas: list[str], say=print) -> dict:
    """Held-out predictions of every model on every move, fold by fold (models fitted on the other folds)."""
    from .home_model import D_MAX, HomeExcursion

    k = len(areas)
    ix = {x: i for i, x in enumerate(areas)}
    mv = moves_table(seqs)
    n = len(mv)
    P = defaultdict(lambda: np.zeros((n, k)))
    extra = {"cur_tag": np.zeros(n, int), "cur_tag_conf": np.zeros(n, int), "home": np.zeros((n, k)), "tag_next_goal": np.zeros((n, k)),
             "home_next": np.zeros((n, k))}
    for f in range(FOLDS):
        t0 = time.time()
        tr = seqs[seqs["fold"] != f]
        te_mask = (seqs["fold"] == f).to_numpy()
        te = seqs[te_mask]
        ar = a[(a["fold"] != f) & a["area"].isin(ix)]
        tagger = Tagger(k).fit(ar["state_before"].tolist(), ar["area"].map(ix).to_numpy())
        base = Baselines(k).fit(list(tr["seq"]))
        m2 = HomeExcursion(k, D_MAX).fit(list(tr["seq"]), list(tr["folder"]))
        say(f"suggest-eval: fold {f} fitted ({time.time() - t0:.0f}s)")
        rows = np.flatnonzero(mv["fold"].to_numpy() == f)
        cur, nxt = mv["cur"].to_numpy()[rows], mv["nxt"].to_numpy()[rows]
        P["most frequent area"][rows] = base.marginal(cur)
        P["current area only"][rows] = base.current_only(cur)
        P["first-order chain"][rows] = base.chain(cur)
        filt = m2_filter(m2, list(te["seq"]), list(te["folder"]))
        goals = [g for r in te.itertuples() for g in r.goals[:-1]]
        after = [g for r in te.itertuples() for g in r.after[:-1]]
        P["home and excursion"][rows] = np.concatenate([x[1] for x in filt])
        P["tagger"][rows] = tagger.proba(goals)
        P["tagger, goal after the step"][rows] = tagger.proba(after)
        homes = np.concatenate([x[0][:-1].sum(-1) for x in filt])
        extra["home"][rows] = homes
        extra["tag_next_goal"][rows] = tagger.proba([g for r in te.itertuples() for g in r.goals[1:]])
        j = 0
        for x in filt:
            for t in range(1, len(x[0])):
                extra["home_next"][rows[j]] = x[0][t].sum(-1)
                j += 1
        # deployable: every prefix area from the tagger
        tag_seqs = [tagger.proba(r.goals).argmax(1) for r in te.itertuples()]
        filt_t = m2_filter(m2, tag_seqs, list(te["folder"]))
        P["home and excursion, tagged areas"][rows] = np.concatenate([x[1] for x in filt_t])
        extra["cur_tag"][rows] = np.concatenate([s[:-1] for s in tag_seqs])
        conf_seqs = [tagged_areas(tagger.proba(r.goals), SWITCH_THRESHOLD) for r in te.itertuples()]
        filt_c = m2_filter(m2, conf_seqs, list(te["folder"]))
        P["home and excursion, confidently tagged areas"][rows] = np.concatenate([x[1] for x in filt_c])
        extra["cur_tag_conf"][rows] = np.concatenate([s[:-1] for s in conf_seqs])
        # goal-text switch and destination models (trained on the training folds' moves)
        trf = m2_filter(m2, list(tr["seq"]), list(tr["folder"]))
        trd = {"goal": [g for r in tr.itertuples() for g in r.goals[:-1]],
               "cur": np.concatenate([s[:-1] for s in tr["seq"]]), "nxt": np.concatenate([s[1:] for s in tr["seq"]]),
               "home": np.concatenate([x[0][:-1].sum(-1) for x in trf]),
               "dwell": np.concatenate([dwell_of(s)[:-1] for s in tr["seq"]])}
        ted = {"goal": goals, "cur": cur, "home": homes, "dwell": np.concatenate([dwell_of(s)[:-1] for s in te["seq"]])}
        P["goal-text model"][rows] = text_models(trd, ted, k)
        say(f"suggest-eval: fold {f} predicted ({time.time() - t0:.0f}s, {len(rows)} moves)")
    return {"moves": mv, "P": dict(P), "extra": extra}


TOOLS = {  # name: (sequence model, text model, prefix areas)
    "tool": ("home and excursion", "tagger", "judge"),
    "tool, goal after the step": ("home and excursion", "tagger, goal after the step", "judge"),
    "tool with the goal-text model": ("home and excursion", "goal-text model", "judge"),
    "tool, deployable (tagged areas)": ("home and excursion, tagged areas", "tagger", "tagged"),
    "tool, deployable (confidently tagged areas)": ("home and excursion, confidently tagged areas", "tagger",
                                                    "tagged_conf"),
}
PREFIX = {"judge": None, "tagged": "cur_tag", "tagged_conf": "cur_tag_conf"}


def add_tools(res: dict) -> dict:
    mv, P, ex = res["moves"], res["P"], res["extra"]
    tune = (mv["fold"] == TUNE_FOLD).to_numpy()
    nxt = mv["nxt"].to_numpy()
    weights = {}
    for name, (seq, text, prefix) in TOOLS.items():
        cur = mv["cur"].to_numpy() if prefix == "judge" else ex[PREFIX[prefix]]
        w = tune_pooling(cur[tune], nxt[tune], P[seq][tune], P[text][tune])
        weights[name] = w
        P[name] = apply_pooling(cur, P[seq], P[text], w)
    res["weights"] = weights
    return res


def score_task1(res: dict, n_boot: int, seed: int) -> dict:
    mv, P, ex = res["moves"], res["P"], res["extra"]
    ev = np.isin(mv["fold"].to_numpy(), EVAL_FOLDS)
    m = mv[ev]
    scored = {}
    for name, p in P.items():
        if name in ("tagger", "tagger, goal after the step") or name.startswith("home and excursion, "):
            continue
        prefix = TOOLS.get(name, (None, None, "judge"))[2]
        cm = m["cur"].to_numpy() if prefix == "judge" else ex[PREFIX[prefix]][ev]
        scored[name] = Scored(p[ev], cm, m["cur"].to_numpy(), m["nxt"].to_numpy(), m["is_return"].to_numpy())
    groups = pd.factorize(m["p"])[0]
    out = score_models(scored, groups, n_boot, seed, ref=["first-order chain", "home and excursion"])
    return {"metrics": out, "moves": int(ev.sum()), "switches": int((m["cur"] != m["nxt"]).sum()),
            "proofs": int(m["p"].nunique()), "scored": scored, "eval_mask": ev}


# ----------------------------------------------------------------------------- task 1 on research projects


def load_case(root: Path, case: str) -> pd.DataFrame | None:
    lab, st = CASES[case]
    if not (root / lab).exists() or not (root / st).exists():
        return None
    return load_steps(root / lab, root / st)


def projects(root: Path, final: dict, areas: list[str], weights: dict, n_boot: int, seed: int, say=print) -> dict:
    out = {}
    k = len(areas)
    for case in CASES:
        a = load_case(root, case)
        if a is None:
            say(f"suggest-eval: {case} missing, skipped")
            continue
        seqs = sequences(a, areas)
        if seqs.empty:
            continue
        seqs["folder"] = "?"
        mv = moves_table(seqs)
        cur, nxt = mv["cur"].to_numpy(), mv["nxt"].to_numpy()
        base, m2, tagger = final["base"], final["m2"], final["tagger"]
        filt = m2_filter(m2, list(seqs["seq"]), list(seqs["folder"]))
        P = {"most frequent area": base.marginal(cur), "current area only": base.current_only(cur),
             "first-order chain": base.chain(cur), "home and excursion": np.concatenate([x[1] for x in filt])}
        goals = [g for r in seqs.itertuples() for g in r.goals[:-1]]
        P["tool"] = apply_pooling(cur, P["home and excursion"], tagger.proba(goals), weights["tool"])
        # a chain fitted inside the project, held out by the project's files
        inproj = np.zeros((len(mv), k))
        for f in range(FOLDS):
            trs = [s for s, g in zip(seqs["seq"], seqs["fold"]) if g != f]
            rows = mv["fold"].to_numpy() == f
            if rows.any() and trs:
                inproj[rows] = Baselines(k).fit(trs).chain(cur[rows])
        P["first-order chain fitted in the project"] = inproj
        tag_seqs = [tagger.proba(r.goals).argmax(1) for r in seqs.itertuples()]
        ft = m2_filter(m2, tag_seqs, list(seqs["folder"]))
        ct = np.concatenate([s[:-1] for s in tag_seqs])
        P["tool, deployable (tagged areas)"] = apply_pooling(ct, np.concatenate([x[1] for x in ft]),
                                                             tagger.proba(goals), weights["tool, deployable (tagged areas)"])
        conf = [tagged_areas(tagger.proba(r.goals), SWITCH_THRESHOLD) for r in seqs.itertuples()]
        fc = m2_filter(m2, conf, list(seqs["folder"]))
        cc = np.concatenate([s[:-1] for s in conf])
        P["tool, deployable (confidently tagged areas)"] = apply_pooling(
            cc, np.concatenate([x[1] for x in fc]), tagger.proba(goals), weights["tool, deployable (confidently tagged areas)"])
        cm = {"tool, deployable (tagged areas)": ct, "tool, deployable (confidently tagged areas)": cc}
        scored = {n: Scored(p, cm.get(n, cur), cur, nxt, mv["is_return"].to_numpy()) for n, p in P.items()}
        res = score_models(scored, mv["p"].to_numpy(), n_boot, seed, ref=["home and excursion", "first-order chain"])
        out[case] = {"proofs": int(len(seqs)), "moves": int(len(mv)), "switches": int((cur != nxt).sum()),
                     "metrics": res}
        say(f"suggest-eval: {case}: {len(seqs)} proofs, {len(mv)} moves")
    return out


# ----------------------------------------------------------------------------- task 2a: detour or lasting move


DETOUR_FEATURES = ("log_dwell_before", "share_prefix_in_from", "p_home_is_from", "p_home_is_to", "tag_from_area",
                   "log_position", "from_is_first")


def detour_rows(res: dict, seqs: pd.DataFrame) -> pd.DataFrame:
    mv, ex = res["moves"], res["extra"]
    rows = []
    seq_list = list(seqs["seq"])
    for j, r in enumerate(mv.itertuples()):
        if r.cur == r.nxt:
            continue
        s = seq_list[r.p]
        i = r.i
        A, B = r.cur, r.nxt
        d = dwell_of(s[: i + 1])[-1]
        home = ex["home_next"][j]
        rows.append(dict(p=r.p, fold=r.fold, y=int(A in set(s[i + 2:].tolist())),
                         log_dwell_before=np.log(d), share_prefix_in_from=float((s[: i + 2] == A).mean()),
                         p_home_is_from=float(home[A]), p_home_is_to=float(home[B]),
                         tag_from_area=float(ex["tag_next_goal"][j][A]), log_position=np.log(i + 2),
                         from_is_first=float(s[0] == A)))
    return pd.DataFrame(rows)


def _lr_cv(df: pd.DataFrame, feats: list[str], group_fold: str = "fold") -> np.ndarray:
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    pred = np.full(len(df), np.nan)
    for f in sorted(df[group_fold].unique()):
        tr, te = df[group_fold] != f, df[group_fold] == f
        if df.loc[tr, "y"].nunique() < 2:
            continue
        m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000)).fit(df.loc[tr, feats], df.loc[tr, "y"])
        pred[te.to_numpy()] = m.predict_proba(df.loc[te, feats])[:, 1]
    return pred


def _export_lr(df: pd.DataFrame, feats: list[str]) -> dict:
    from sklearn.linear_model import LogisticRegression

    mu, sd = df[feats].mean(), df[feats].std().replace(0, 1)
    m = LogisticRegression(C=1.0, max_iter=1000).fit((df[feats] - mu) / sd, df["y"])
    return {"features": list(feats), "coef": [round(float(c), 5) for c in m.coef_[0]],
            "intercept": round(float(m.intercept_[0]), 5), "mean": [round(float(x), 5) for x in mu],
            "scale": [round(float(x), 5) for x in sd]}


class Binary:
    def __init__(self, p: np.ndarray, y: np.ndarray):
        self.p, self.y = p, y.astype(float)
        self.gid, self.ng = _auc_setup(p)

    def metrics(self, w):
        return {"auroc": _wauc(self.gid, self.ng, self.y, w), "ece": _ece(self.p, self.y, w),
                "brier": float((w * (self.p - self.y) ** 2).sum() / w.sum()),
                "base_rate": float((w * self.y).sum() / w.sum())}


def binary_task(df: pd.DataFrame, specs: dict, groups: np.ndarray, n_boot: int, seed: int, ref: str | list[str],
                fold_col: str = "fold") -> tuple[dict, dict]:
    preds = {name: _lr_cv(df, list(f), fold_col) for name, f in specs.items()}
    ok = np.all([np.isfinite(p) for p in preds.values()], axis=0)
    scored = {n: Binary(p[ok], df["y"].to_numpy()[ok]) for n, p in preds.items()}
    refs = [ref] if isinstance(ref, str) else list(ref)
    return score_models(scored, pd.factorize(groups[ok])[0], n_boot, seed, ref=refs), {"rows": int(ok.sum())}


def task_detour(res: dict, seqs: pd.DataFrame, n_boot: int, seed: int) -> dict:
    df = detour_rows(res, seqs)
    df = df[df["fold"].isin(EVAL_FOLDS)].reset_index(drop=True)
    specs = {"time in the area before leaving": ["log_dwell_before"],
             "leaving the first area": ["from_is_first"],
             "home-and-excursion posterior": ["p_home_is_from", "p_home_is_to"],
             "all features": list(DETOUR_FEATURES)}
    m, info = binary_task(df, specs, df["p"].to_numpy(), n_boot, seed, ref="time in the area before leaving")
    info.update(detours=int(df["y"].sum()), switches=int(len(df)))
    full = detour_rows(res, seqs)
    return {"metrics": m, **info, "export": _export_lr(full, list(DETOUR_FEATURES))}


# ----------------------------------------------------------------------------- task 2b: stalls in search trees


def search_nodes(trace_paths: list[Path], tagger: Tagger, m2, say=print) -> pd.DataFrame:
    rows = []
    for path in trace_paths:
        run = "/".join(path.parts[-5:-2]) if len(path.parts) >= 5 else str(path)
        d = pd.read_parquet(path)
        for pid, g in d.groupby("proof_id", sort=False):
            state, parent, score, kids = {}, {}, {0: 0.0}, defaultdict(list)
            for r in g.itertuples():
                nid = int(r.node_id)
                state.setdefault(nid, r.state_before or "")
                if r.parent_id == r.parent_id and nid not in parent:
                    parent[nid] = int(r.parent_id)
                kids[nid].append(bool(r.ok) and not isinstance(r.error, str))
                if r.child_id == r.child_id and r.path_score == r.path_score:
                    score.setdefault(int(r.child_id), float(r.path_score))
            solved = {int(x) for x in g.loc[g["solved"].astype(bool), "node_id"]}
            on_path = set()
            for s in solved:
                x = s
                while x is not None and x not in on_path:
                    on_path.add(x)
                    x = parent.get(x)
            for nid in state:
                if nid == 0:
                    continue
                path, x = [], nid
                while x is not None:
                    path.append(x)
                    x = parent.get(x)
                path = path[::-1]
                if path[0] != 0 or any(p not in state for p in path):
                    continue
                par = parent[nid]
                rows.append(dict(run=run, problem=pid, node=nid, solved=bool(solved), y=int(nid not in on_path),
                                 goals=[state[p] for p in path], path_score=score.get(nid, np.nan),
                                 parent_fail=1 - float(np.mean(kids[par])), parent_kids=len(kids[par])))
    df = pd.DataFrame(rows)
    say(f"suggest-eval: {len(df)} expanded non-root nodes in {df['problem'].nunique()} problems")
    # tag every distinct goal once, run the home-and-excursion filter on each path's tagged areas
    uniq = list(dict.fromkeys(g for gs in df["goals"] for g in gs))
    T = tagger.proba(uniq)
    tix = {g: i for i, g in enumerate(uniq)}
    tag_paths = [T[[tix[g] for g in gs]] for gs in df["goals"]]
    filt = m2_filter(m2, [t.argmax(1) for t in tag_paths], ["?"] * len(df))
    feats = []
    for gs, tp, (A, _) in zip(df["goals"], tag_paths, filt):
        reads = [m2_readout(m2, A[-1], int(tp[-1].argmax()))]
        feats.append(path_features(gs, tp, reads))
    F = pd.DataFrame(feats)
    out = pd.concat([df.drop(columns="goals").reset_index(drop=True), F], axis=1)
    out["log_neg_path_score"] = np.log1p(-out["path_score"].fillna(out["path_score"].min()).clip(upper=0))
    return out


def task_stall(nodes: pd.DataFrame, n_boot: int, seed: int) -> dict:
    df = nodes[nodes["solved"]].reset_index(drop=True)
    probs = pd.factorize(df["problem"])[0]
    df["gfold"] = probs % FOLDS
    specs = {"depth only": ["log_depth"],
             "search score": ["log_neg_path_score", "parent_fail", "log_depth"],
             "goal shape": list(STALL_FEATURES),
             "goal shape and area readouts": list(STALL_FEATURES) + list(STALL_AREA_FEATURES),
             "search score and goal shape": ["log_neg_path_score", "parent_fail"] + list(STALL_FEATURES),
             "search score, goal shape and area readouts": ["log_neg_path_score", "parent_fail"]
             + list(STALL_FEATURES) + list(STALL_AREA_FEATURES)}
    m, info = binary_task(df, specs, probs, n_boot, seed, ref="goal shape", fold_col="gfold")
    info.update(nodes=int(len(df)), problems=int(df["problem"].nunique()), runs=sorted(df["run"].unique()),
                stalled=int(df["y"].sum()), all_nodes=int(len(nodes)),
                unsolved_problem_nodes=int((~nodes["solved"]).sum()))
    return {"metrics": m, **info,
            "export": _export_lr(df, list(STALL_FEATURES) + list(STALL_AREA_FEATURES))}


# ----------------------------------------------------------------------------- task 3: lemmas


def lemma_task(cache: Path, a: pd.DataFrame, res: dict, seqs: pd.DataFrame, areas: list[str], n_boot: int,
               seed: int, batch: int = 128, say=print) -> dict:
    from functools import lru_cache

    from .msc import CODES
    from .retrieval_check import BM25, expected_hits, row_normalise, step_recall

    corpus = pd.read_parquet(cache / "corpus.parquet")
    ev = pd.read_parquet(cache / "steps.parquet")
    tg = pd.read_parquet(cache / "targets.parquet")
    pop = np.load(cache / "popularity.npy").astype(float)
    N, K = len(corpus), len(CODES)
    code_of = {c: i for i, c in enumerate(CODES)}
    # previous labelled area of each step, as a code index
    prev = {}
    for r in seqs.itertuples():
        for t in range(1, len(r.steps)):
            prev[(r.proof_id, int(r.steps[t]))] = code_of[areas[r.seq[t - 1]]]
    ev["prev"] = [prev.get((p, int(s)), -1) for p, s in zip(ev["proof_id"], ev["step"])]
    ev["dest"] = (ev["prev"] >= 0) & (ev["goal"] >= 0) & (ev["prev"] != ev["goal"])
    tgr = tg.merge(ev[["fold", "goal", "prev", "dest"]], left_on="row", right_index=True)
    # citation counts per fold, keyed by area B, by switch into B, by switch A to B
    cnt = {lvl: [defaultdict(Counter) for _ in range(FOLDS)] for lvl in ("area", "dest", "pair")}
    for r in tgr.itertuples():
        if r.goal < 0:
            continue
        cnt["area"][r.fold][r.goal][r.doc] += 1
        if r.dest:
            cnt["dest"][r.fold][r.goal][r.doc] += 1
            cnt["pair"][r.fold][r.prev * K + r.goal][r.doc] += 1
    tot = pop.sum(0)

    def dist(level, fold, key):
        v = np.zeros(N)
        for f in range(FOLDS):
            if f != fold:
                for doc, c in cnt[level][f].get(key, {}).items():
                    v[doc] += c
        return v, v.sum()

    @lru_cache(maxsize=1500)
    def bridge(fold, A, B, level):
        """log p(doc | ...) with backoff pair -> any switch into B -> area B -> popularity (prior weight 20)."""
        g = tot - pop[fold]
        p = (g + 0.1) / (g.sum() + 0.1 * N)
        steps = {"area": ["area"], "dest": ["area", "dest"], "pair": ["area", "dest", "pair"]}[level]
        for lv in steps:
            v, n = dist(lv, fold, A * K + B if lv == "pair" else B)
            p = (v + 20 * p) / (n + 20)
        return np.log(p).astype(np.float32)

    mv, P = res["moves"], res["P"]["tool"]
    key_of_move = {}
    seq_list = list(zip(seqs["proof_id"], seqs["steps"]))
    for j, (pp, i) in enumerate(zip(mv["p"], mv["i"])):
        pid, st = seq_list[pp]
        key_of_move[(pid, int(st[i + 1]))] = j
    sel = ev[ev["dest"]].copy()
    sel["move"] = [key_of_move.get((p, int(s)), -1) for p, s in zip(sel["proof_id"], sel["step"])]
    sel = sel[sel["move"] >= 0].reset_index().rename(columns={"index": "evrow"})
    say(f"suggest-eval: lemmas: {len(sel)} steps right after a switch with a cited premise in the corpus")
    bm = BM25().fit(corpus["text"].tolist())
    infra = corpus["infra"].to_numpy()
    mcur = mv["cur"].to_numpy()

    def predicted(r):
        p = P[r.move].copy()
        p[mcur[r.move]] = 0
        top = np.argsort(-p)[:3]
        w = p[top] / p[top].sum()
        mix = sum(wi * np.exp(bridge(r.fold, r.prev, code_of[areas[b]], "pair").astype(float)) for wi, b in zip(w, top))
        return np.log(mix + 1e-300)

    def norm_prior(x):
        fin = np.where(np.isfinite(x), x, np.nan)
        mn, mx = np.nanmin(fin, 1, keepdims=True), np.nanmax(fin, 1, keepdims=True)
        return (x - mn) / np.clip(mx - mn, 1e-9, None)

    plain = ["popularity", "area B lemmas (true B)", "bridge lemmas (true B)", "bridge lemmas (predicted B)", "BM25"]
    mixed = {"BM25 + area B bonus (true B)": "area B lemmas (true B)",
             "BM25 + bridge bonus (true B)": "bridge lemmas (true B)",
             "BM25 + bridge bonus (predicted B)": "bridge lemmas (predicted B)"}
    gammas = (0.05, 0.1, 0.2, 0.3, 0.5, 1.0)
    ks = (1, 10, 50, 100)
    hits = {m: [] for m in plain}
    hits.update({(m, gm): [] for m in mixed for gm in gammas})
    T = []
    for lo in range(0, len(sel), batch):
        part = sel.iloc[lo:lo + batch]
        nb = len(part)
        S = bm.scores(bm.query_matrix(part["text"].tolist()))
        selfix = part["self_ix"].to_numpy()
        ok = selfix >= 0
        ar = np.arange(nb)[ok]
        S[ar, selfix[ok]] = -np.inf
        Sn = row_normalise(S)
        t = tg[tg["row"].isin(part["evrow"])]
        r_of = {e: i for i, e in enumerate(part["evrow"])}
        rows = t["row"].map(r_of).to_numpy()
        docs = t["doc"].to_numpy()
        pr = {"popularity": np.stack([np.log1p(tot - pop[f]) for f in part["fold"]]),
              "area B lemmas (true B)": np.stack([bridge(r.fold, r.prev, r.goal, "area") for r in part.itertuples()]),
              "bridge lemmas (true B)": np.stack([bridge(r.fold, r.prev, r.goal, "pair") for r in part.itertuples()]),
              "bridge lemmas (predicted B)": np.stack([predicted(r) for r in part.itertuples()]),
              "BM25": S}
        for x in pr.values():
            x[ar, selfix[ok]] = -np.inf
        for m in plain:
            hits[m].append(expected_hits(pr[m][rows], docs, None, ks))
        for m, src in mixed.items():
            npr = norm_prior(pr[src])
            for gm in gammas:
                hits[(m, gm)].append(expected_hits((Sn + gm * npr)[rows], docs, None, ks))
        T.append(np.column_stack([rows + lo, docs]))
        if (lo // batch) % 10 == 0:
            say(f"suggest-eval: lemmas batch {lo // batch + 1}/{(len(sel) + batch - 1) // batch}")
    T = np.concatenate(T)
    H = {m: np.concatenate(v) for m, v in hits.items()}
    step_of, nsteps = T[:, 0], len(sel)
    fold_of = sel["fold"].to_numpy()
    tune_t = fold_of[step_of] == TUNE_FOLD
    best = {}
    for m in mixed:
        best[m] = max(gammas, key=lambda gm: H[(m, gm)][tune_t, 1].mean())  # recall@10 on fold 0
        H[m] = H.pop((m, best[m]))
        for gm in gammas:
            H.pop((m, gm), None)
    methods = plain + list(mixed)
    evm = np.isin(fold_of, EVAL_FOLDS)
    non_infra = ~infra[T[:, 1]]
    per = {m: step_recall(H[m], step_of, nsteps) for m in methods}
    per_ni = {m: step_recall(H[m][non_infra], step_of[non_infra], nsteps) for m in methods}
    groups = pd.factorize(sel["pidx"])[0]

    class Rec:
        def __init__(self, R, mask):
            self.R, self.mask = np.nan_to_num(R), (mask & np.isfinite(R[:, 0])).astype(float)

        def metrics(self, w):
            ww = w * self.mask
            return {f"recall@{k}": float((ww * self.R[:, i]).sum() / ww.sum()) for i, k in enumerate(ks)}

    out = score_models({m: Rec(per[m], evm) for m in methods}, groups, n_boot, seed, ref=["BM25", "popularity"])
    out_ni = score_models({m: Rec(per_ni[m], evm) for m in methods}, groups, n_boot, seed, ref=["BM25"])
    return {"metrics": out, "metrics_non_infrastructure": out_ni, "gamma": best,
            "steps": int(evm.sum()), "targets": int(evm[step_of].sum()),
            "steps_with_non_infrastructure_target": int((evm & np.isfinite(per_ni["BM25"][:, 0])).sum())}


# ----------------------------------------------------------------------------- report


M1 = ["log_loss", "switch_auroc", "switch_ece", "dest_top1", "dest_top3", "dest_mrr", "dest_ece",
      "dest_top3_return", "dest_top3_new"]
LABELS = {"log_loss": "log loss", "switch_auroc": "switch AUROC", "switch_ece": "switch ECE", "dest_top1": "dest. top-1",
          "dest_top3": "dest. top-3", "dest_mrr": "dest. MRR", "dest_ece": "dest. ECE", "dest_top3_return": "top-3, return",
          "dest_top3_new": "top-3, new area", "auroc": "AUROC", "ece": "ECE", "brier": "Brier", "base_rate": "base rate"}


def _ci(d: dict | None, nd: int = 3) -> str:
    if not d or not np.isfinite(d["est"]):
        return "n/a"
    return f"{d['est']:.{nd}f} [{d['lo']:.{nd}f}, {d['hi']:.{nd}f}]"


def table(m: dict, names: list[str], cols: list[str], nd: int = 3) -> str:
    head = "| model | " + " | ".join(LABELS.get(c, c) for c in cols) + " |\n|---|" + "---|" * len(cols) + "\n"
    return head + "".join("| " + n + " | " + " | ".join(_ci(m.get(n, {}).get(c), nd) for c in cols) + " |\n"
                          for n in names if n in m)


def render(s: dict) -> str:
    t1 = s["task1"]
    m = t1["metrics"]
    base = ["most frequent area", "current area only", "first-order chain", "home and excursion", "goal-text model"]
    tools = list(TOOLS)
    L = ["# The saturation and next-area tool, evaluated offline", "",
         f"Inputs: {json.dumps(s['inputs'])}. No API call. Command: `{s['command']}` ({s['seconds']:.0f} s).", "",
         "Every number is held out: Mathlib files are hashed into five folds, fold 0 tunes the pooling weights, and "
         "each of folds 1 to 4 is scored by models fitted on the other four folds. Research projects are scored by "
         "models fitted on all Mathlib proofs. Brackets are 95% intervals from "
         f"{s['n_boot']} bootstrap resamples of proofs (of problems for the search trees).", "",
         "## 1. Next area (Mathlib, held out by file)", "",
         f"{t1['proofs']} proofs, {t1['moves']} moves, {t1['switches']} switches in folds 1 to 4. The model sees the "
         "areas and goals of steps 1..i and predicts the area of step i+1. *Switch AUROC*: the chance that a random "
         "switching move gets a higher switch probability than a random staying move. *ECE*, expected calibration "
         "error: the gap between predicted probability and observed frequency, averaged over ten equal-width bins "
         "weighted by their share of moves (0 is perfectly calibrated). *Dest.*: on switches, the rank of the true "
         "destination among the areas other than the current one; MRR is the mean reciprocal rank. The deployable "
         "tool tags the areas of steps 1..i itself, with no judge, and its current area can be wrong.", "",
         table(m, base + tools, M1), "",
         "Paired differences (same resamples):", "",
         table(m, [f"{t} minus first-order chain" for t in tools] + [f"{t} minus home and excursion" for t in tools],
               ["log_loss", "switch_auroc", "dest_top1", "dest_top3", "dest_mrr"]), "",
         "Pooling weights tuned on fold 0 (destination = geometric mean with weights a for the sequence model and b "
         "for the text model; switch = logistic regression on both models' switch logits):", "",
         "```", json.dumps(s["weights"], indent=1), "```", "",
         "## 2. Research projects (transfer from Mathlib)", "",
         "Claude consensus labels, the same labelling as Mathlib. Proofs whose steps fall in areas never seen in "
         "Mathlib lose those steps. *First-order chain fitted in the project* is the only model trained on the "
         "project itself (five folds by file inside the project).", ""]
    for case, r in s["projects"].items():
        L += [f"### {CASE_NAMES.get(case, case)}: {r['proofs']} proofs, {r['moves']} moves, {r['switches']} switches", "",
              table(r["metrics"], ["most frequent area", "current area only", "first-order chain",
                                    "first-order chain fitted in the project", "home and excursion", "tool",
                                    "tool, deployable (tagged areas)", "tool, deployable (confidently tagged areas)"],
                    ["log_loss", "switch_auroc", "switch_ece", "dest_top1", "dest_top3", "dest_ece"]), ""]
    d = s["detour"]
    L += ["## 3. Detour or lasting move, right after a switch (Mathlib, held out)", "",
          f"{d['switches']} switches, {d['detours']} detours (the proof comes back to the area it left). Logistic "
          "regressions with five-fold file splits; the label is censored by the end of the proof, as in the paper's "
          "detour share.", "", table(d["metrics"], list(d["metrics"]), ["auroc", "ece", "brier", "base_rate"]), ""]
    st = s.get("stall")
    if st:
        L += ["## 4. Stall detection on search trees", "",
              f"{st['nodes']} expanded non-root nodes of {st['problems']} solved miniF2F problems "
              f"({', '.join(st['runs'])}); {st['stalled']} stalled (no proof found below). Nodes of unsolved problems "
              f"({st['unsolved_problem_nodes']}) are left out, since every node there is stalled. Five folds by "
              "problem.", "",
              table(st["metrics"], list(st["metrics"]), ["auroc", "ece", "brier", "base_rate"]), ""]
    lm = s.get("lemmas")
    if lm:
        L += ["## 5. Lemmas at the first step after a switch", "",
              f"{lm['steps']} steps right after a switch, in folds 1 to 4, with at least one cited premise in the "
              f"retrieval corpus ({lm['targets']} cited premises). Recall@k: the share of a step's cited premises "
              f"among the k premises ranked highest, averaged over steps. Bonus weights tuned on fold 0: {lm['gamma']}.", "",
              table(lm["metrics"], list(lm["metrics"]), ["recall@1", "recall@10", "recall@50", "recall@100"]), "",
              f"Only premises that are not infrastructure (casts, coercions, algebra maps, basic identities, glue "
              f"folders), on the {lm['steps_with_non_infrastructure_target']} steps that cite one:", "",
              table(lm["metrics_non_infrastructure"], list(lm["metrics_non_infrastructure"]),
                    ["recall@1", "recall@10", "recall@50", "recall@100"]), ""]
    L += ["## Reading", ""] + [f"* {x}" for x in s.get("reading", [])]
    return "\n".join(L) + "\n"


def reading(s: dict) -> list[str]:
    m = s["task1"]["metrics"]
    g = lambda n, c: m[n][c]["est"]  # noqa: E731
    out = [f"Next area: the tool puts the true destination of a switch in its top three {100 * g('tool', 'dest_top3'):.1f}% "
           f"of the time, against {100 * g('first-order chain', 'dest_top3'):.1f}% for a first-order chain and "
           f"{100 * g('home and excursion', 'dest_top3'):.1f}% for the home-and-excursion model alone; deployable "
           f"(areas tagged without judges) {100 * g('tool, deployable (tagged areas)', 'dest_top3'):.1f}%.",
           f"Switch AUROC {g('tool', 'switch_auroc'):.3f} (chain {g('first-order chain', 'switch_auroc'):.3f}); "
           f"switch ECE {g('tool', 'switch_ece'):.3f}, destination ECE {g('tool', 'dest_ece'):.3f}."]
    d = s["detour"]["metrics"]
    out.append(f"Detour or lasting move: AUROC {d['all features']['auroc']['est']:.3f} with all features, "
               f"{d['time in the area before leaving']['auroc']['est']:.3f} from time in the area alone.")
    if s.get("stall"):
        st = s["stall"]["metrics"]
        out.append("Stalls: AUROC " + ", ".join(f"{n} {v['auroc']['est']:.3f}" for n, v in st.items()
                                                 if " minus " not in n) + ".")
    if s.get("lemmas"):
        lm = s["lemmas"]["metrics"]
        out.append("Lemmas, recall@10: " + ", ".join(f"{n} {v['recall@10']['est']:.3f}" for n, v in lm.items()
                                                      if " minus " not in n) + ".")
    return out


def figure(s: dict, out: Path, curves: dict | None = None) -> list[Path]:
    """A: destination in the top three, by model; B: reliability of the switch probability; C: stall AUROC."""
    import matplotlib.pyplot as plt

    from . import style

    def bars(ax, vals, labels, color):
        y = np.arange(len(vals))[::-1]
        ax.barh(y, [v["est"] for v in vals], color=color, height=0.6)
        ax.errorbar([v["est"] for v in vals], y, xerr=[[v["est"] - v["lo"] for v in vals], [v["hi"] - v["est"] for v in vals]],
                    fmt="none", ecolor="k", elinewidth=0.8, capsize=0)
        ax.set_yticks(y, labels)

    with style.context():
        fig, ax = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.1), gridspec_kw={"wspace": 1.25})
        m = s["task1"]["metrics"]
        names = ["tool", "tool, deployable (tagged areas)", "home and excursion", "first-order chain",
                 "most frequent area"]
        bars(ax[0], [m[n]["dest_top3"] for n in names], ["tool", "tool, tagged", "home-excursion", "Markov chain",
                                                         "most frequent"],
             [style.HERO, style.COLORS["red_light"], style.CONTRAST, style.CONTEXT, style.COLORS["gray_light"]])
        ax[0].set_xlim(0, 1)
        ax[0].set_xlabel("destination in top 3")
        if curves:
            for n, (c, mk) in (("first-order chain", style.ROLE["baseline"]), ("tool", style.ROLE["result"])):
                ax[1].plot(curves[n]["x"], curves[n]["y"], marker=mk, color=c, ms=3, lw=1,
                           label="tool" if n == "tool" else "chain")
            ax[1].plot([0, 1], [0, 1], **style.REFERENCE_LINE)
            ax[1].legend(frameon=False, loc="upper left")
        ax[1].set_xlabel("predicted switch probability")
        ax[1].set_ylabel("observed switch rate")
        ax[1].set_xlim(0, 1)
        ax[1].set_ylim(0, 1)
        if s.get("stall"):
            st = s["stall"]["metrics"]
            nm = ["search score", "search score and goal shape", "goal shape", "goal shape and area readouts", "depth only"]
            bars(ax[2], [st[n]["auroc"] for n in nm], ["search score", "score + shape", "goal shape", "shape + areas",
                                                        "depth"], style.CONTEXT)
            ax[2].axvline(0.5, **style.REFERENCE_LINE)
            ax[2].set_xlim(0.4, 0.9)
            ax[2].set_xlabel("stall AUROC")
        style.panel_labels(ax, xs=[-0.75, -0.3, -0.75])
        paths = style.save(fig, out / "suggest_eval")
    plt.close(fig)
    return paths


def reliability(sc: "Scored", mask: np.ndarray | None = None, min_n: int = 50) -> dict:
    p, y = sc.s, sc.sw
    b = np.minimum((p * BINS).astype(int), BINS - 1)
    keep = [k for k in range(BINS) if (b == k).sum() >= min_n]
    return {"x": [float(p[b == k].mean()) for k in keep], "y": [float(y[b == k].mean()) for k in keep],
            "n": [int((b == k).sum()) for k in keep]}


def _public(x):
    if isinstance(x, dict):
        return {str(k): _public(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_public(v) for v in x]
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    return x


# ----------------------------------------------------------------------------- driver


def run(labels: str, steps: str, out: str, rc_cache: str | None = None, cases: str | None = None,
        traces: str | None = None, n_boot: int = 1000, seed: int = 0, command: str = "", say=print) -> dict:
    from .home_model import D_MAX, HomeExcursion

    t0 = time.time()
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    a = load_steps(labels, steps)
    areas = sorted(a["area"].unique())
    k = len(areas)
    seqs = sequences(a, areas)
    say(f"suggest-eval: {len(seqs)} Mathlib proofs, {k} areas")
    res = add_tools(mathlib_folds(a, seqs, areas, say=say))
    t1 = score_task1(res, n_boot, seed)
    res["scored"] = t1.pop("scored")
    t1.pop("eval_mask")
    s = {"inputs": {"labels": labels, "steps": steps, "rc_cache": rc_cache, "cases": cases, "traces": traces},
         "command": command, "n_boot": n_boot, "areas": areas, "task1": t1, "weights": res["weights"]}
    say(f"suggest-eval: task 1 scored ({time.time() - t0:.0f}s)")
    s["detour"] = task_detour(res, seqs, n_boot, seed)
    say("suggest-eval: fitting on all Mathlib proofs for transfer and search trees")
    ix = {x: i for i, x in enumerate(areas)}
    final = {"tagger": Tagger(k).fit(a["state_before"].tolist(), a["area"].map(ix).to_numpy()),
             "base": Baselines(k).fit(list(seqs["seq"])),
             "m2": HomeExcursion(k, D_MAX).fit(list(seqs["seq"]), list(seqs["folder"]))}
    s["projects"] = projects(Path(cases), final, areas, res["weights"], n_boot, seed, say=say) if cases else {}
    if traces:
        paths = sorted(Path(traces).rglob("trace.parquet"))
        paths = [p for p in paths if "minif2f" in str(p)]
        if paths:
            nodes = search_nodes(paths, final["tagger"], final["m2"], say=say)
            s["stall"] = task_stall(nodes, n_boot, seed)
    if rc_cache:
        s["lemmas"] = lemma_task(Path(rc_cache), a, res, seqs, areas, n_boot, seed, say=say)
    # the hold-when-unsure rule did not change the deployable tool's scores, so the page uses plain tagging
    s["export"] = {"pooling": {**res["weights"]["tool, deployable (tagged areas)"], "switch_threshold": 0.0},
                   "stall": s.get("stall", {}).get("export"), "detour": s["detour"]["export"]}
    s["reading"] = reading(s)
    s["seconds"] = time.time() - t0
    s["reliability"] = {n: reliability(res["scored"][n]) for n in ("first-order chain", "tool")}
    figure(s, o, s["reliability"])
    rows = []
    for n, d in t1["metrics"].items():
        rows.append({"model": n, **{f"{c}_{x}": v[x] for c, v in d.items() for x in ("est", "lo", "hi")}})
    pd.DataFrame(rows).to_csv(o / "next_area.csv", index=False)
    (o / "summary.json").write_text(json.dumps(_public(s), indent=1))
    (o / "REPORT.md").write_text(render(s))
    say(f"suggest-eval: done ({time.time() - t0:.0f}s)")
    return s


def main(argv: list[str] | None = None) -> int:
    import sys

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--rc-cache", help="retrieval_check cache folder (lemma task)")
    ap.add_argument("--cases", help="folder holding results/cases/<case>/api/labels.parquet (project transfer)")
    ap.add_argument("--traces", help="folder searched for miniF2F search trace.parquet files (stall task)")
    ap.add_argument("--out", default="results/robustness/suggest_eval")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.out, a.rc_cache, a.cases, a.traces, a.n_boot, a.seed,
        command="python -m markov_lean.suggest_eval " + " ".join(sys.argv[1:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
