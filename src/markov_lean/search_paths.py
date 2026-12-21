"""Area paths of the saved proof-search attempts: do failed searches stall in one area or wander?

    python -m markov_lean.search_paths --runs results/mac_overnight_b64 results/mac_overnight \\
        --classifier results/pilot3/classifier_prior --out results/search_paths --figures paper/figures

Reads the best-first search traces that ``markov-lean search-eval`` writes (``<run>/<benchmark>/<condition>/
seed<k>/trace.parquet`` and ``summary.jsonl``; the Mac runs are on branch ``mac-results``) and labels every goal
state the search reached with free labels only, no API call:

* **classifier**: the area of the goal state from the linear classifier of ``classifier_prior`` (trained on the
  judges' consensus step labels of the pilot sample), with its probability. *Confident* labels keep only states
  whose top probability is at least ``--min-p`` (0.5); the others count as unlabelled.
* **constants**: the most common Mathlib area among the constants that the goal state names
  (``reviewer_checks.constant_labels``, scope "state"), a label that uses no judge at all.

Terms. A search *attempt* is one theorem under one condition (the prior that orders the search) and seed. The
search tree's *root* is the theorem's statement; a *node* is a goal state the search reached; an *edge* joins a
node to the node one tactic produced from it. The *expansions* are the nodes the search asked the prover to extend,
in the order it asked. A node's *target* is the part of its goal after the turnstile; an edge *keeps the target*
when only hypotheses changed (for example ``have h : ... := ...``).

Analyses (all on the miniF2F test problems unless named; PutnamBench is reported alongside):

1. **Label check.** Raw classifier switch rate on edges that keep the target against edges that change it, in
   search trees and in human Mathlib proofs (LeanDojo test split, not used to train the classifier). An edge that
   only adds a hypothesis should not change the area; its switch rate is the labeller's noise floor.
2. **Movement.** With confident labels and with constant labels: the share of attempts whose expanded nodes span
   more than one area, and the switch rate on edges with both ends labelled; the same for human proofs.
3. **Stall or wander.** Over the first ``k`` expansions of attempts still open after ``k``: share of expansions off
   the root area, distinct areas, share in the most common area, edge switch rate; failed minus solved.
4. **How much the area priors changed the search.** For each theorem, whether the sequence of expanded states
   under an area prior (and under random scores at the same weight) is the language model's own sequence, and the
   expansion at which they first part.
5. **An early signal of failure.** For attempts still open after ``k`` expansions, the area under the receiver
   operating characteristic curve (AUROC) of each measure for "the attempt ends unsolved", and logistic models
   with search-only features (depth reached, share of tactics Lean rejected, mean language-model log-probability,
   tactics tried) with and without area features, out-of-fold over five folds grouped by theorem.

Intervals are 95% percentile bootstraps over theorems (every attempt of a resampled theorem comes with it, because
the conditions share the prover's samples and are not independent). Outputs in ``--out``: ``REPORT.md``,
``summary.json``, ``attempts.csv``, ``edges.csv``; figure ``search_paths.{pdf,png}`` in ``--figures``.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path
from typing import Callable, Iterable, Sequence

import numpy as np
import pandas as pd

ATT = ["run", "bench", "cond", "seed", "proof_id"]
LABELS = ("confident", "constants")
MEASURES = {"off_root": "share off the root area", "n_areas": "distinct areas", "modal_share": "share in modal area",
            "edge_switch": "edge switch rate", "longest_run": "longest single-area run (share)"}
SEARCH_FEATS = {"depth": "depth reached", "err": "share of tactics Lean rejected", "lp": "mean LM log-probability",
                "rows": "tactics tried"}


# ----------------------------------------------------------------------------- loading


def find_runs(roots: Iterable[str | Path]) -> list[Path]:
    """Every ``<run>/<benchmark>/<condition>/seed<k>`` folder with a ``trace.parquet`` (or ``trace.jsonl``)."""
    out = []
    for r in roots:
        for d in sorted(Path(r).glob("*/*/seed*")):
            if (d / "trace.parquet").exists() or (d / "trace.jsonl").exists():
                out.append(d)
    return out


def load(roots: Iterable[str | Path]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """``(trace, summary)`` with ``run, bench, cond, seed`` columns and ``row`` (order within the run's log);
    theorems whose statement did not elaborate are dropped."""
    roots = list(roots)
    traces, sums = [], []
    for d in find_runs(roots):
        run, bench, cond, seed = d.parents[2].name, d.parents[1].name, d.parent.name, int(d.name.removeprefix("seed"))
        t = pd.read_parquet(d / "trace.parquet") if (d / "trace.parquet").exists() else \
            pd.read_json(d / "trace.jsonl", lines=True)
        traces.append(t.assign(run=run, bench=bench, cond=cond, seed=seed, row=np.arange(len(t))))
        s = pd.read_json(d / "summary.jsonl", lines=True).drop_duplicates("proof_id", keep="last")
        sums.append(s.assign(run=run, bench=bench, cond=cond, seed=seed))
    if not traces:
        raise SystemExit("no search runs found under " + ", ".join(map(str, roots)))
    T = pd.concat(traces, ignore_index=True)
    S = pd.concat(sums, ignore_index=True)
    S = S[~S["stop_reason"].astype(str).str.startswith("statement error")].reset_index(drop=True)
    T = T.merge(S[ATT], on=ATT, how="inner")
    return T, S


def node_table(T: pd.DataFrame) -> pd.DataFrame:
    """One row per search-tree node of every attempt: ``node_id, parent, depth, state, expanded, rank`` (order of
    expansion, -1 if never expanded), ``closes`` (some tactic from it closed the goal) and, for expanded nodes, the
    tactics tried (``n_rows``), the share Lean rejected (``err``) and their mean log-probability (``lp``)."""
    T = T.sort_values(ATT + ["row"], kind="stable")
    exp = T.groupby(ATT + ["node_id"], sort=False).agg(
        state=("state_before", "first"), parent=("parent_id", "first"), first_row=("row", "min"),
        closes=("solved", "max"), n_rows=("ok", "size"), err=("ok", lambda s: 1.0 - s.mean()),
        lp=("lm_logprob", "mean")).reset_index()
    exp["expanded"] = True
    kids = T[T["child_id"].notna()]
    ch = kids.groupby(ATT + ["child_id"], sort=False).agg(state=("state_after", "first"),
                                                         parent=("node_id", "first")).reset_index()
    ch = ch.rename(columns={"child_id": "node_id"})
    ch["node_id"] = ch["node_id"].astype("int64")
    ch = ch.merge(exp[ATT + ["node_id"]], on=ATT + ["node_id"], how="left", indicator=True)
    ch = ch[ch["_merge"] == "left_only"].drop(columns="_merge")
    ch["expanded"], ch["closes"] = False, False
    nodes = pd.concat([exp, ch], ignore_index=True)
    nodes["closes"] = nodes["closes"].astype(bool)
    nodes["rank"] = -1
    e = nodes["expanded"].to_numpy(bool)
    nodes.loc[e, "rank"] = (nodes[e].groupby(ATT, sort=False)["first_row"].rank(method="first") - 1).astype(int)
    nodes["parent"] = nodes["parent"].fillna(-1).astype("int64")
    depth = np.zeros(len(nodes), dtype=np.int64)
    ids, pars = nodes["node_id"].to_numpy(), nodes["parent"].to_numpy()
    for _, idx in nodes.groupby(ATT, sort=False).indices.items():
        par = dict(zip(ids[idx], pars[idx]))
        memo: dict[int, int] = {-1: -1}
        for n in ids[idx]:
            path, m = [], int(n)
            while m not in memo and len(path) < 100_000:
                path.append(m)
                m = int(par.get(m, -1))
            base = memo[m]
            for q in reversed(path):
                base += 1
                memo[q] = base
        depth[idx] = [memo[int(n)] for n in ids[idx]]
    nodes["depth"] = depth
    nodes["state"] = nodes["state"].fillna("").astype(str)
    return nodes.sort_values(ATT + ["node_id"]).reset_index(drop=True)


# ----------------------------------------------------------------------------- free labels


def goal_targets(state: str) -> str:
    from .coherence_checks import goal_targets as gt

    return gt(state)


def classifier_labels(states: Sequence[str], model_dir: str | Path) -> pd.DataFrame:
    """Arg-max area and its probability from the ``classifier_prior`` artifact, one row per state."""
    from .classifier_prior import ClassifierAreas, load_artifact

    art = load_artifact(model_dir)
    f = ClassifierAreas(art["vectorizer"], art["model"], art["classes"])
    states = list(states)
    cls = np.asarray(art["classes"])
    if not states:
        return pd.DataFrame({"state": [], "classifier": [], "classifier_p": []})
    P = np.vstack([f.proba_many(states[i:i + 4096]) for i in range(0, len(states), 4096)])
    return pd.DataFrame({"state": states, "classifier": cls[P.argmax(1)], "classifier_p": P.max(1)})


def constant_area_labels(states: Sequence[str], leandojo: str | Path, log=print) -> list:
    """The judge-free constant-provenance label of each state (``None`` when no constant resolves)."""
    from .reviewer_checks import constant_labels

    st = pd.DataFrame({"state_before": list(states), "theorem": [""] * len(states)})
    ld = pd.read_parquet(leandojo, columns=["theorem", "file_path"])
    lab, _ = constant_labels(st, ld, log, scope="state")
    return [_none(x) for x in lab.tolist()]


def _none(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else x


def label_states(states: Sequence[str], model_dir, leandojo, *, min_p: float = 0.5, log=print) -> pd.DataFrame:
    """``state, classifier, classifier_p, confident, constants, target`` for every distinct state."""
    states = list(dict.fromkeys(states))
    L = classifier_labels(states, model_dir)
    L["confident"] = pd.Series([a if p >= min_p else None for a, p in zip(L["classifier"], L["classifier_p"])],
                               dtype=object)
    L["constants"] = pd.Series(constant_area_labels(states, leandojo, log) if leandojo else [None] * len(L),
                               dtype=object)
    L["target"] = [goal_targets(s) for s in states]
    log(f"  labelled {len(states):,} distinct states")
    return L


# ----------------------------------------------------------------------------- measures


def _runs(seq: Sequence) -> int:
    best = cur = 1 if len(seq) else 0
    for a, b in zip(seq, seq[1:]):
        cur = cur + 1 if a == b else 1
        best = max(best, cur)
    return best


def window_measures(areas: Sequence, parents_area: Sequence, root) -> dict:
    """Measures over a window of expansions (``areas`` in expansion order, root first; ``parents_area`` the area of
    each one's parent, ``None`` for the root); unlabelled nodes (``None``) are skipped."""
    a = [_none(x) for x in areas]
    pa = [_none(x) for x in parents_area]
    root = _none(root)
    known = [x for x in a if x is not None]
    off = [x != root for x in a[1:] if x is not None] if root is not None else []
    edges = [(p, x) for p, x in zip(pa[1:], a[1:]) if p is not None and x is not None]
    c = Counter(known)
    return {
        "off_root": float(np.mean(off)) if off else np.nan,
        "n_areas": float(len(c)) if known else np.nan,
        "modal_share": max(c.values()) / len(known) if known else np.nan,
        "edge_switch": float(np.mean([p != x for p, x in edges])) if edges else np.nan,
        "longest_run": _runs(known) / len(known) if known else np.nan,
        "n": len(a),
    }


def attempt_table(nodes: pd.DataFrame, S: pd.DataFrame, label: str, ks: Sequence[int] = (4, 8)) -> pd.DataFrame:
    """Per attempt: outcome, size, root area, measures on all expansions and on the first ``k`` (``*_k<k>``, only
    for attempts not solved within those ``k``), and search-only features over those ``k``."""
    rows = []
    summ = S.set_index(ATT)
    lab = dict(zip(zip(*[nodes[c] for c in ATT + ["node_id"]]), nodes[label]))
    E = nodes[nodes["expanded"]].sort_values(ATT + ["rank"])
    for key, g in E.groupby(ATT, sort=False):
        ar = [lab.get(key + (n,)) for n in g["node_id"]]
        pa = [lab.get(key + (p,)) if p != -1 else None for p in g["parent"]]
        root = lab.get(key + (0,))
        s = summ.loc[key]
        r = dict(zip(ATT, key)) | {"solved": bool(s["solved"]), "stop": str(s["stop_reason"]), "n_exp": len(g),
                                   "max_depth": int(g["depth"].max()), "root_area": _none(root)}
        r.update(window_measures(ar, pa, root))
        closes = g["rank"][g["closes"]]
        first_close = int(closes.min()) if len(closes) else 10 ** 9
        for k in ks:
            if len(g) >= k and first_close >= k:
                for m, v in window_measures(ar[:k], pa[:k], root).items():
                    r[f"{m}_k{k}"] = v
                gk = g.iloc[:k]
                r[f"depth_k{k}"] = float(gk["depth"].max())
                r[f"err_k{k}"] = float(np.average(gk["err"], weights=gk["n_rows"]))
                r[f"lp_k{k}"] = float(gk["lp"].mean())
                r[f"rows_k{k}"] = float(gk["n_rows"].sum())
        rows.append(r)
    return pd.DataFrame(rows)


def edge_table(nodes: pd.DataFrame) -> pd.DataFrame:
    """Every tree edge (parent to child) with both ends' labels and whether the child keeps the parent's target."""
    cols = ["node_id", "classifier", "classifier_p", "confident", "constants", "target"]
    par = nodes[ATT + cols].rename(columns={c: f"p_{c}" for c in cols}).rename(columns={"p_node_id": "parent"})
    E = nodes[nodes["parent"] >= 0].merge(par, on=ATT + ["parent"], how="inner")
    E["keeps_target"] = E["target"] == E["p_target"]
    return E


def human_steps(leandojo_test: str | Path, model_dir, leandojo_train, *, min_p: float, log=print) -> pd.DataFrame:
    """Human Mathlib proofs (LeanDojo test split, not used to train the classifier): one row per tactic step with
    the same labels, and the previous step's labels and target (``p_*``)."""
    d = pd.read_parquet(leandojo_test, columns=["proof_id", "step", "state_before"]).sort_values(["proof_id", "step"])
    d = d[d["step"] >= 0].copy()
    d["state_before"] = d["state_before"].fillna("").astype(str)
    L = label_states(d["state_before"].tolist(), model_dir, leandojo_train, min_p=min_p, log=log)
    d = d.merge(L, left_on="state_before", right_on="state", how="left").sort_values(["proof_id", "step"])
    g = d.groupby("proof_id", sort=False)
    for c in ("classifier", "confident", "constants", "target"):
        d[f"p_{c}"] = g[c].shift().astype(object)
        d[f"p_{c}"] = [_none(x) for x in d[f"p_{c}"]]
    d["length"] = g["step"].transform("size")
    d["keeps_target"] = d["target"] == d["p_target"]
    return d.reset_index(drop=True)


# ----------------------------------------------------------------------------- judge windows


def window_steps(T: pd.DataFrame, nodes: pd.DataFrame, S: pd.DataFrame, k: int = 4) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The first ``k`` expansions of every miniF2F attempt still open after them, as a ``steps`` table for the
    judges (``markov_lean.nim_judge label --steps``): one "proof" per distinct window (attempts whose ``k``
    expanded states are identical, across priors and runs, share one), one step per expanded node in expansion
    order (and per theorem). A node's tactic is the one the search tried from it with the highest language-model log-probability,
    preferring tactics Lean accepted; the judge prompt labels the goal, not the tactic. Returns ``(steps, members)``:
    ``members`` maps each ``window_id`` to the attempts that share it."""
    nodes = nodes[nodes["bench"] == "minif2f"]
    E = nodes[nodes["expanded"] & (nodes["rank"] < k)].sort_values(ATT + ["rank"])
    first_close = nodes[nodes["closes"] & nodes["expanded"]].groupby(ATT)["rank"].min()
    T = T[T["bench"] == "minif2f"].sort_values(ATT + ["node_id", "ok", "lm_logprob"], ascending=[True] * 6 + [False, False])
    best = T.drop_duplicates(ATT + ["node_id"])[ATT + ["node_id", "tactic", "state_after", "theorem"]]
    E = E.merge(best, on=ATT + ["node_id"], how="left")
    steps, members, seen = [], [], {}
    for key, g in E.groupby(ATT, sort=False):
        if len(g) < k or first_close.get(key, 10 ** 9) < k:
            continue
        states = (str(g["theorem"].iloc[0]),) + tuple(g["state"])
        wid = seen.get(states)
        if wid is None:
            wid = seen[states] = f"w{len(seen):04d}"
            for i, r in enumerate(g.itertuples(index=False)):
                steps.append({"proof_id": wid, "step": i, "theorem": str(r.theorem), "tactic": str(r.tactic or ""),
                              "state_before": r.state, "state_after": "" if pd.isna(r.state_after) else str(r.state_after),
                              "source": "minif2f_search"})
        members.append(dict(zip(ATT, key)) | {"window_id": wid})
    return pd.DataFrame(steps), pd.DataFrame(members)


def judge_node_labels(nodes: pd.DataFrame, members: pd.DataFrame, labels: pd.DataFrame, k: int = 4) -> pd.Series:
    """Per node, the judge's area for nodes inside a judged window (``labels``: a judge's ``labels.parquet`` with
    ``proof_id`` = window id, ``step`` = expansion rank, ``msc``); ``None`` elsewhere."""
    lab = labels[labels["step"] >= 0][["proof_id", "step", "msc"]].copy()
    lab["msc"] = [_none(x) if _none(x) not in ("", "unknown", "none") else None for x in lab["msc"].astype(object)]
    lab = lab.rename(columns={"proof_id": "window_id", "step": "rank"})
    lab["rank"] = lab["rank"].astype(int)
    m = members.copy()
    for c in ATT:
        m[c] = m[c].astype(nodes[c].dtype)
    x = nodes[ATT + ["rank"]].reset_index().merge(m, on=ATT, how="left").merge(lab, on=["window_id", "rank"], how="left")
    x = x.set_index("index").reindex(nodes.index)
    return pd.Series([_none(v) for v in x["msc"]], index=nodes.index, dtype=object)


# ----------------------------------------------------------------------------- statistics


def cluster_boot(df: pd.DataFrame, stat: Callable[[pd.DataFrame], float], *, cluster: str = "proof_id",
                 n_boot: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    """Point estimate and 95% percentile interval, resampling whole clusters (theorems)."""
    if df.empty:
        return np.nan, np.nan, np.nan
    est = float(stat(df))
    rng = np.random.default_rng(seed)
    groups = list(df.groupby(cluster, sort=False).indices.values())
    vals = []
    for _ in range(n_boot):
        idx = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        v = stat(df.iloc[idx])
        if np.isfinite(v):
            vals.append(v)
    lo, hi = np.percentile(vals, [2.5, 97.5]) if vals else (np.nan, np.nan)
    return est, float(lo), float(hi)


def _ci(est, lo, hi) -> dict:
    return {"value": est, "lo": lo, "hi": hi}


def auroc(y, s) -> float:
    from scipy.stats import rankdata

    y, s = np.asarray(y, bool), np.asarray(s, float)
    ok = np.isfinite(s)
    y, s = y[ok], s[ok]
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        return np.nan
    r = rankdata(s)
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def oof_model(df: pd.DataFrame, feats: Sequence[str], *, folds: int = 5, seed: int = 0) -> np.ndarray:
    """Out-of-fold probability of failure from a logistic regression, folds grouped by theorem."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    F = df[list(feats)].astype(float)
    X = F.fillna(F.median()).fillna(0.0).to_numpy()
    y = (~df["solved"].to_numpy(bool)).astype(int)
    out = np.full(len(df), np.nan)
    g = df["proof_id"].to_numpy()
    for tr, te in GroupKFold(n_splits=min(folds, len(set(g)))).split(X, y, g):
        if len(set(y[tr])) < 2:
            continue
        m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
        m.fit(X[tr], y[tr])
        out[te] = m.predict_proba(X[te])[:, 1]
    return out


# ----------------------------------------------------------------------------- analyses


def label_check(E: pd.DataFrame, H: pd.DataFrame, *, n_boot: int, seed: int) -> dict:
    """Raw classifier switch rate on edges that keep the target and on edges that change it, and the difference
    (change minus keep), per benchmark and for human proofs."""
    out = {}
    groups = [(f"search: {b}", E[E["bench"] == b]) for b in sorted(E["bench"].unique())]
    groups.append(("human (Mathlib)", H[H["p_classifier"].notna()]))
    for name, d in groups:
        d = d.assign(sw=(d["classifier"] != d["p_classifier"]).astype(float))
        r = {"edges": int(len(d)), "keeps_target_share": float(d["keeps_target"].mean())}
        for kt, nm in ((True, "keeps_target"), (False, "changes_target")):
            x = d[d["keeps_target"] == kt]
            r[nm] = _ci(*cluster_boot(x, lambda z: z["sw"].mean(), n_boot=n_boot, seed=seed))
        r["change_minus_keep"] = _ci(*cluster_boot(
            d, lambda z: z.loc[~z["keeps_target"], "sw"].mean() - z.loc[z["keeps_target"], "sw"].mean(),
            n_boot=n_boot, seed=seed))
        out[name] = r
    return out


def coverage(nodes: pd.DataFrame, H: pd.DataFrame) -> dict:
    """Classifier confidence and label coverage over distinct states, search (per benchmark) and human."""
    out = {}
    for name, d in [(f"search: {b}", nodes[nodes["bench"] == b].drop_duplicates("state"))
                    for b in sorted(nodes["bench"].unique())] + [("human (Mathlib)", H.drop_duplicates("state"))]:
        out[name] = {"states": int(len(d)), "classifier_p_quartiles": d["classifier_p"].quantile([0.25, 0.5, 0.75]).tolist(),
                     "confident_share": float(d["confident"].notna().mean()),
                     "constants_share": float(d["constants"].notna().mean())}
    return out


def movement(att: pd.DataFrame, E: pd.DataFrame, H: pd.DataFrame, label: str, *, n_boot: int, seed: int) -> dict:
    """Share of attempts whose labelled expanded nodes span 2+ areas and edge switch rate with both ends labelled,
    by benchmark and outcome; human proofs (same labels) for reference, all and with 1 to 6 tactics."""
    out = {}
    for (b, solved), d in att.groupby(["bench", "solved"]):
        d = d[d["n_areas"].notna()]
        out[f"search: {b} {'solved' if solved else 'failed'}"] = {
            "n": int(len(d)), "unit": "attempts",
            "multi_area": _ci(*cluster_boot(d, lambda z: (z["n_areas"] > 1).mean(), n_boot=n_boot, seed=seed))}
    for b, d in E.groupby("bench"):
        d = d[d[label].notna() & d[f"p_{label}"].notna()]
        d = d.assign(sw=(d[label] != d[f"p_{label}"]).astype(float))
        out[f"search: {b} edges"] = {"n": int(len(d)), "unit": "edges",
                                     "switch_rate": _ci(*cluster_boot(d, lambda z: z["sw"].mean(), n_boot=n_boot,
                                                                      seed=seed))}
    h = H[H[label].notna()]
    per = h.groupby("proof_id").agg(n_areas=(label, "nunique"), length=("length", "first")).reset_index()
    for name, d in (("human (Mathlib) proofs", per), ("human (Mathlib) proofs, 1 to 6 tactics",
                                                       per[per["length"] <= 6])):
        out[name] = {"n": int(len(d)), "unit": "proofs",
                     "multi_area": _ci(*cluster_boot(d, lambda z: (z["n_areas"] > 1).mean(), n_boot=n_boot, seed=seed))}
    he = H[H[label].notna() & H[f"p_{label}"].notna()]
    he = he.assign(sw=(he[label] != he[f"p_{label}"]).astype(float))
    out["human (Mathlib) edges"] = {"n": int(len(he)), "unit": "edges",
                                    "switch_rate": _ci(*cluster_boot(he, lambda z: z["sw"].mean(), n_boot=n_boot,
                                                                     seed=seed))}
    return out


def _window(att: pd.DataFrame, k: int) -> pd.DataFrame:
    col = f"n_k{k}"
    if col not in att:
        return att.iloc[:0].copy()
    return att[(att["bench"] == "minif2f") & att[col].notna()].copy()


def stall_or_wander(att: pd.DataFrame, k: int, *, n_boot: int, seed: int) -> dict:
    w = _window(att, k)
    out = {"attempts": int(len(w)), "failed": int((~w["solved"]).sum()), "solved": int(w["solved"].sum()),
           "theorems": int(w["proof_id"].nunique()), "measures": {}}
    for m in MEASURES:
        col = f"{m}_k{k}"
        d = w[w[col].notna()] if col in w else w.iloc[:0]
        if d.empty or d["solved"].nunique() < 2:
            continue
        out["measures"][m] = {
            "failed": float(d.loc[~d["solved"], col].mean()), "solved": float(d.loc[d["solved"], col].mean()),
            "n": int(len(d)), "failed_minus_solved": _ci(*cluster_boot(
                d, lambda z, col=col: z.loc[~z["solved"], col].mean() - z.loc[z["solved"], col].mean(),
                n_boot=n_boot, seed=seed))}
    return out


def prior_divergence(nodes: pd.DataFrame, *, base: str = "lm", n_boot: int, seed: int) -> dict:
    """Per run, benchmark and condition: share of theorems whose expanded-state sequence equals the base condition's,
    the same among theorems with 4+ expansions under the base, and the median expansion where the two first differ."""
    out = {}
    E = nodes[nodes["expanded"]].sort_values(ATT + ["rank"])
    seq = {k: tuple(g["state"]) for k, g in E.groupby(["run", "bench", "cond", "proof_id"], sort=False)}
    for (run, bench), sub in E.groupby(["run", "bench"]):
        for c in sorted(set(sub["cond"]) - {base}):
            rows = []
            for pid in sorted(set(sub["proof_id"])):
                a, b = seq.get((run, bench, base, pid)), seq.get((run, bench, c, pid))
                if a is None or b is None:
                    continue
                n = min(len(a), len(b))
                rows.append({"proof_id": pid, "same": a == b, "base_len": len(a),
                             "first": next((i for i in range(n) if a[i] != b[i]), n)})
            d = pd.DataFrame(rows)
            if d.empty:
                continue
            long = d[d["base_len"] >= 4]
            out[f"{run}/{bench}/{c}"] = {
                "theorems": int(len(d)),
                "identical": _ci(*cluster_boot(d, lambda z: z["same"].mean(), n_boot=n_boot, seed=seed)),
                "theorems_4plus": int(len(long)),
                "identical_4plus": _ci(*cluster_boot(long, lambda z: z["same"].mean(), n_boot=n_boot, seed=seed)),
                "first_difference_median": float(d.loc[~d["same"], "first"].median()) if (~d["same"]).any() else None}
    return out


def early_signal(att: pd.DataFrame, k: int, *, n_boot: int, seed: int) -> dict:
    w = _window(att, k)
    out: dict = {}
    if w.empty or w["solved"].nunique() < 2:
        return out

    def fail(z):
        return ~z["solved"].to_numpy(bool)

    for m in list(SEARCH_FEATS) + list(MEASURES):
        col = f"{m}_k{k}"
        if col in w and w[col].notna().sum() > 10 and w[col].nunique() > 1:
            out[m] = _ci(*cluster_boot(w, lambda z, col=col: auroc(fail(z), z[col].to_numpy()), n_boot=n_boot,
                                       seed=seed))
    base = [f"{f}_k{k}" for f in SEARCH_FEATS]
    area = [f"{m}_k{k}" for m in MEASURES if w[f"{m}_k{k}"].notna().sum() > 10 and w[f"{m}_k{k}"].nunique() > 1]
    w["p_search"] = oof_model(w, base, seed=seed)
    out["search model"] = _ci(*cluster_boot(w, lambda z: auroc(fail(z), z["p_search"].to_numpy()), n_boot=n_boot,
                                            seed=seed))
    if area:
        w["p_both"] = oof_model(w, base + area, seed=seed)
        out["search + area model"] = _ci(*cluster_boot(w, lambda z: auroc(fail(z), z["p_both"].to_numpy()),
                                                       n_boot=n_boot, seed=seed))
        out["gain from area features"] = _ci(*cluster_boot(
            w, lambda z: auroc(fail(z), z["p_both"].to_numpy()) - auroc(fail(z), z["p_search"].to_numpy()),
            n_boot=n_boot, seed=seed))
    else:
        out["area features"] = "constant over these attempts (no area change); not modelled"
    out["attempts"] = int(len(w))
    out["failed"] = int((~w["solved"]).sum())
    return out


def judge_analysis(nodes: pd.DataFrame, S: pd.DataFrame, members: pd.DataFrame, label: str, *, k: int = 4,
                   n_boot: int, seed: int) -> tuple[dict, pd.DataFrame]:
    """The judged windows only: coverage, switch rate on edges that keep or change the target (both ends judged),
    share of windows spanning 2+ areas (failed vs solved later), stall or wander and early signal over the ``k``
    expansions."""
    inw = nodes.merge(members[ATT], on=ATT, how="inner")
    inw = inw[inw["expanded"] & (inw["rank"] < k)]
    out: dict = {"windows": int(len(members)), "distinct_windows": int(members["window_id"].nunique()),
                 "nodes": int(len(inw)), "labelled_share": float(inw[label].notna().mean()) if len(inw) else np.nan}
    lab = dict(zip(zip(*[inw[c] for c in ATT + ["node_id"]]), inw[label]))
    tgt = dict(zip(zip(*[inw[c] for c in ATT + ["node_id"]]), inw["target"]))
    rows = []
    for r in inw.rename(columns={label: "jlab"}).itertuples(index=False):
        key = tuple(getattr(r, c) for c in ATT)
        pl = lab.get(key + (r.parent,))
        if r.parent < 0 or pl is None or r.jlab is None:
            continue
        rows.append({"proof_id": r.proof_id, "sw": float(pl != r.jlab),
                     "keeps_target": tgt.get(key + (r.parent,)) == r.target})
    e = pd.DataFrame(rows)
    for kt, nm in ((True, "switch_keeps_target"), (False, "switch_changes_target")):
        x = e[e["keeps_target"] == kt] if len(e) else e
        out[nm] = _ci(*cluster_boot(x, lambda z: z["sw"].mean(), n_boot=n_boot, seed=seed)) | {"edges": int(len(x))}
    att = attempt_table(nodes, S, label, ks=(k,))
    att = att.merge(members[ATT], on=ATT, how="inner")
    for solved, nm in ((False, "failed"), (True, "solved_later")):
        d = att[(att["solved"] == solved) & att[f"n_areas_k{k}"].notna()]
        out[f"multi_area_{nm}"] = _ci(*cluster_boot(d, lambda z: (z[f"n_areas_k{k}"] > 1).mean(), n_boot=n_boot,
                                                    seed=seed)) | {"n": int(len(d))}
    out["stall_or_wander"] = stall_or_wander(att, k, n_boot=n_boot, seed=seed)
    out["early_signal"] = early_signal(att, k, n_boot=n_boot, seed=seed)
    return out, att


def judge_agreement(labels: dict[str, pd.DataFrame], members: pd.DataFrame, *, n_boot: int,
                    seed: int) -> dict:
    """Pairwise agreement of judges on the windows both answered: the window-level area (``step == -1``) and the
    per-step areas, with intervals over theorems."""
    thm = members.drop_duplicates("window_id").set_index("window_id")["proof_id"]
    out = {}
    names = list(labels)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            m = labels[a].merge(labels[b], on=["proof_id", "step"], suffixes=("_a", "_b"))
            m = m.assign(same=(m["msc_a"].astype(str) == m["msc_b"].astype(str)).astype(float),
                         theorem=m["proof_id"].map(thm))
            w, st = m[m["step"] == -1], m[m["step"] >= 0]
            out[f"{a} vs {b}"] = {
                "windows": int(len(w)),
                "window_area": _ci(*cluster_boot(w, lambda z: z["same"].mean(), cluster="theorem", n_boot=n_boot,
                                                 seed=seed)),
                "step_area": _ci(*cluster_boot(st, lambda z: z["same"].mean(), cluster="theorem", n_boot=n_boot,
                                               seed=seed))}
    return out


def human_window_reference(labels: pd.DataFrame, k: int = 4, *, n_boot: int, seed: int) -> dict:
    """Judge step labels of human proofs (e.g. the research-project case labels), cut to their first ``k`` steps:
    share of proofs whose ``k`` steps span 2+ areas and the switch rate per step-to-step edge. Only proofs with all
    ``k`` steps labelled count; intervals resample proofs. A rough reference: the judge saw the whole proof, and
    these are research formalisations, not competition problems."""
    d = labels[(labels["step"] >= 0) & (labels["step"] < k)]
    w = d.pivot_table(index="proof_id", columns="step", values="msc", aggfunc="first").dropna()
    if w.shape[1] < k:
        return {"proofs": 0}
    t = pd.DataFrame({"proof_id": w.index, "span": (w.nunique(axis=1) >= 2).astype(float).to_numpy(),
                      "sw": np.mean([(w[i] != w[i + 1]).astype(float).to_numpy() for i in range(k - 1)], axis=0)})
    return {"proofs": int(len(t)), "projects": sorted({str(x).split(":")[0] for x in t["proof_id"]}),
            "multi_area": _ci(*cluster_boot(t, lambda z: z["span"].mean(), n_boot=n_boot, seed=seed)),
            "switch_per_edge": _ci(*cluster_boot(t, lambda z: z["sw"].mean(), n_boot=n_boot, seed=seed))}


def read_judge_labels(paths: str) -> pd.DataFrame:
    """One judge's labels from one or more comma-separated labels.parquet files (e.g. a first run and a rerun);
    a window answered in an earlier file keeps that answer, later files only fill windows still missing."""
    out: list[pd.DataFrame] = []
    seen: set = set()
    for path in [x for x in paths.split(",") if x]:
        d = pd.read_parquet(path)
        out.append(d[~d["proof_id"].isin(seen)])
        seen |= set(d["proof_id"])
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["proof_id", "step", "judge", "msc",
                                                                                "confidence"])


def judge_retest(paths: str) -> dict | None:
    """Agreement of one judge with itself on windows answered in both of the first two files (a rerun at the same
    prompt and temperature): window-level and per-step area."""
    ps = [x for x in paths.split(",") if x]
    if len(ps) < 2:
        return None
    m = pd.read_parquet(ps[0]).merge(pd.read_parquet(ps[1]), on=["proof_id", "step"], suffixes=("_a", "_b"))
    same = m["msc_a"].astype(str) == m["msc_b"].astype(str)
    return {"windows": int(m["proof_id"].nunique()), "window_area": float(same[m["step"] == -1].mean()),
            "step_area": float(same[m["step"] >= 0].mean())}


def majority(cols: Sequence[pd.Series]) -> pd.Series:
    """Per node, the area a strict majority of judges gave (``None`` on a tie or with fewer than two labels)."""
    out = []
    for vals in zip(*cols):
        v = [x for x in vals if x is not None]
        c = Counter(v).most_common(2)
        out.append(c[0][0] if c and len(v) >= 2 and c[0][1] > len(vals) / 2 else None)
    return pd.Series(out, index=cols[0].index, dtype=object)


# ----------------------------------------------------------------------------- figure


def _err(ax, x, y, v, horizontal=False, **kw):
    lo, hi = v["value"] - v["lo"], v["hi"] - v["value"]
    if horizontal:
        ax.errorbar(v["value"], y, xerr=[[lo], [hi]], **kw)
    else:
        ax.errorbar(x, v["value"], yerr=[[lo], [hi]], **kw)


def figure(summary: dict, stem: str | Path, check_stem: str | Path | None = None, k: int = 4) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.5), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.0, 1.1, 1.0]})
        # A: the labeller's noise floor
        ax = axes[0]
        lc = summary["label_check"]
        groups = [("search: minif2f", "Search", "result"), ("human (Mathlib)", "Human", "baseline")]
        for i, (g, _, role) in enumerate(groups):
            col, mk = style.ROLE[role]
            for j, (kt, name, fill) in enumerate((("keeps_target", "Target kept", "white"),
                                                   ("changes_target", "Target changed", col))):
                _err(ax, i + (j - 0.5) * 0.32, None, lc[g][kt], fmt=mk, color=col, mfc=fill, ms=5.5, capsize=2,
                     lw=1.2)
        ax.plot([], [], "o", color=style.COLORS["gray_dark"], mfc="white", label="Kept")
        ax.plot([], [], "o", color=style.COLORS["gray_dark"], label="Changed")
        ax.set_xticks(range(len(groups)), [n for _, n, _ in groups])
        ax.set_xlim(-0.6, len(groups) - 0.4)
        ax.set_ylim(bottom=0)
        ax.set_ylabel("Raw classifier switch\nrate per edge")
        ax.legend(frameon=False, loc="upper right", title="Target", handletextpad=0.1, borderaxespad=0.1)
        # B: share spanning 2+ areas, both free labels
        ax = axes[1]
        items = [("search: minif2f failed", "Failed\nsearch"), ("search: minif2f solved", "Solved\nsearch"),
                 ("human (Mathlib) proofs, 1 to 6 tactics", "Human\nproof")]
        for j, (lab, name, role) in enumerate((("confident", "Classifier", "result"),
                                               ("constants", "Constants", "baseline"))):
            if lab not in summary:
                continue
            col, mk = style.ROLE[role]
            for i, (key, _) in enumerate(items):
                v = summary[lab]["movement"].get(key, {}).get("multi_area")
                if isinstance(v, dict) and v.get("value") is not None:
                    _err(ax, i + (j - 0.5) * 0.3, None, v, fmt=mk, color=col, ms=5, capsize=2, lw=1.2,
                         label=name if i == 0 else None)
        ax.set_xticks(range(len(items)), [n for _, n in items])
        ax.set_xlim(-0.6, len(items) - 0.4)
        ax.set_ylim(bottom=-0.005)
        ax.set_ylabel("Share spanning\n2+ areas")
        ax.legend(frameon=False, loc="upper right", handletextpad=0.1, borderaxespad=0.1)
        # C: early signal of failure
        ax = axes[2]
        sig = summary["confident"]["early_signal"][str(k)]
        rows = [("err", "Rejected share", "result"), ("depth", "Depth", "baseline"),
                ("lp", "Language-model\nlog-prob.", "baseline"), ("rows", "Tactics tried", "baseline"),
                ("search model", "All four", "control")]
        rows = [r for r in rows if isinstance(sig.get(r[0]), dict)]
        for i, (key, _, role) in enumerate(rows):
            col, mk = style.ROLE[role]
            _err(ax, None, i, sig[key], horizontal=True, fmt=mk, color=col, ms=5, capsize=2, lw=1.2)
        ax.axvline(0.5, **style.REFERENCE_LINE)
        ax.set_yticks(range(len(rows)), [n for _, n, _ in rows])
        ax.invert_yaxis()
        ax.set_xlabel(f"AUROC, unsolved\n(after {k} expansions)")
        style.panel_labels(axes, xs=[-0.42, -0.42, -0.72])
        out = style.save(fig, stem)
        if check_stem:
            style.check(fig, check_stem)
        plt.close(fig)
    return out


# ----------------------------------------------------------------------------- report


def _f(v, f: str = "{:.3f}") -> str:
    if not isinstance(v, dict) or v.get("value") is None or not np.isfinite(v["value"]):
        return "n/a"
    return f"{f.format(v['value'])} [{v['lo']:.3f}, {v['hi']:.3f}]"


def report(s: dict) -> str:
    m = s["meta"]
    L = ["# Area paths of saved proof-search attempts", "",
         f"Runs: {', '.join(m['runs'])}. {m['attempts']:,} attempts {m['attempts_by_bench']}, solved share "
         f"{ {b: round(v, 3) for b, v in m['solved_share'].items()} }, {m['nodes']:,} search-tree nodes. Free labels "
         f"only. Intervals: 95% bootstrap over theorems ({m['n_boot']} resamples). Confident = classifier top "
         f"probability >= {m['min_p']}. Generated {m['generated']}.",
         "", "## 1. Label check", "", "| distinct states | classifier p quartiles | confident share | constants share |",
         "|---|---|---|---|"]
    for g, v in s["coverage"].items():
        q = ", ".join(f"{x:.2f}" for x in v["classifier_p_quartiles"])
        L.append(f"| {g} ({v['states']:,}) | {q} | {v['confident_share']:.3f} | {v['constants_share']:.3f} |")
    L += ["", "Raw classifier switch rate per edge:", "",
          "| group | edges | share keeping the target | switch, target kept | switch, target changed | changed minus kept |",
          "|---|---|---|---|---|---|"]
    for g, v in s["label_check"].items():
        L.append(f"| {g} | {v['edges']:,} | {v['keeps_target_share']:.3f} | {_f(v['keeps_target'])} | "
                 f"{_f(v['changes_target'])} | {_f(v['change_minus_keep'], '{:+.3f}')} |")
    for lab in LABELS:
        r = s.get(lab)
        if not r:
            continue
        L += ["", f"## 2. Movement ({lab} labels)", "", "| group | n | share spanning 2+ areas, or switch rate |",
              "|---|---|---|"]
        for g, v in r["movement"].items():
            L.append(f"| {g} | {v['n']:,} {v['unit']} | {_f(v.get('multi_area', v.get('switch_rate')))} |")
        for kk, w in r["stall_or_wander"].items():
            L += ["", f"### 3. Stall or wander, first {kk} expansions ({lab} labels)", "",
                  f"{w['attempts']} miniF2F attempts still open ({w['failed']} end unsolved, {w['solved']} solved "
                  f"later), {w['theorems']} theorems.", "", "| measure | failed | solved | failed minus solved |",
                  "|---|---|---|---|"]
            for mm, v in w["measures"].items():
                L.append(f"| {MEASURES[mm]} | {v['failed']:.3f} | {v['solved']:.3f} | "
                         f"{_f(v['failed_minus_solved'], '{:+.3f}')} |")
    L += ["", "## 4. How much the area priors changed the search", "",
          "| run / benchmark / condition (vs language model alone) | theorems | identical expansion sequence | "
          "theorems with 4+ expansions | identical, 4+ | median first difference |", "|---|---|---|---|---|---|"]
    for g, v in s["prior_divergence"].items():
        L.append(f"| {g} | {v['theorems']} | {_f(v['identical'])} | {v['theorems_4plus']} | "
                 f"{_f(v['identical_4plus'])} | {v['first_difference_median']} |")
    for lab in LABELS:
        r = s.get(lab)
        if not r:
            continue
        for kk, sig in r["early_signal"].items():
            L += ["", f"## 5. Early signal of failure after {kk} expansions ({lab} labels; AUROC for ending unsolved)",
                  "", f"{sig.get('attempts', 0)} miniF2F attempts still open, {sig.get('failed', 0)} end unsolved.", "",
                  "| predictor | AUROC |", "|---|---|"]
            for name, v in sig.items():
                if name in ("attempts", "failed"):
                    continue
                L.append(f"| {MEASURES.get(name, SEARCH_FEATS.get(name, name))} | "
                         f"{_f(v) if isinstance(v, dict) else v} |")
    if s.get("judges"):
        L += ["", "## 6. Judge labels on the four-expansion windows", "",
              "Free NVIDIA judges, one request per distinct window (attempts with identical windows share one). "
              "Majority = area a strict majority of judges gave.", "",
              "| judge | windows (distinct) | judged share of nodes | switch, target kept | switch, target changed | "
              "2+ areas, ends unsolved | 2+ areas, solved later |", "|---|---|---|---|---|---|---|"]
        for j, v in s["judges"].items():
            L.append(f"| {j} | {v['windows']} ({v['distinct_windows']}) | {v['labelled_share']:.3f} | "
                     f"{_f(v['switch_keeps_target'])} ({v['switch_keeps_target']['edges']}) | "
                     f"{_f(v['switch_changes_target'])} ({v['switch_changes_target']['edges']}) | "
                     f"{_f(v['multi_area_failed'])} | {_f(v['multi_area_solved_later'])} |")
        if s.get("judge_agreement"):
            L += ["", "Judge agreement on the windows both answered (majority is defined only where they agree):", "",
                  "| judges | windows | same window area | same step area |", "|---|---|---|---|"]
            for pr, v in s["judge_agreement"].items():
                L.append(f"| {pr} | {v['windows']} | {_f(v['window_area'])} | {_f(v['step_area'])} |")
        if s.get("judge_retest"):
            L += ["", "Each judge against its own rerun (same prompt, temperature 0), windows answered in both:", "",
                  "| judge | windows | same window area | same step area |", "|---|---|---|---|"]
            for j, v in s["judge_retest"].items():
                L.append(f"| {j} | {v['windows']} | {v['window_area']:.3f} | {v['step_area']:.3f} |")
        if s.get("human_reference"):
            L += ["", "Rough reference, same judges on human proofs (research-project case labels, first 4 steps; "
                  "the judge saw the whole proof):", "",
                  "| judge | proofs | projects | 2+ areas | switch per edge |", "|---|---|---|---|---|"]
            for j, v in s["human_reference"].items():
                if v.get("proofs"):
                    L.append(f"| {j} | {v['proofs']} | {', '.join(v['projects'])} | {_f(v['multi_area'])} | "
                             f"{_f(v['switch_per_edge'])} |")
        for j, v in s["judges"].items():
            w = v["stall_or_wander"]
            L += ["", f"### {j}: stall or wander and early signal (first 4 expansions)", "",
                  "| measure | ends unsolved | solved later | difference | AUROC for ending unsolved |", "|---|---|---|---|---|"]
            for mm, x in w["measures"].items():
                L.append(f"| {MEASURES[mm]} | {x['failed']:.3f} | {x['solved']:.3f} | "
                         f"{_f(x['failed_minus_solved'], '{:+.3f}')} | {_f(v['early_signal'].get(mm))} |")
            for nm in ("search model", "search + area model", "gain from area features", "area features"):
                if nm in v["early_signal"]:
                    x = v["early_signal"][nm]
                    L.append(f"| {nm} |  |  |  | {_f(x) if isinstance(x, dict) else x} |")
    return "\n".join(L) + "\n"


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    return o


def run(runs: Sequence[str], classifier: str, leandojo_train: str | None, leandojo_test: str, out: str,
        figures: str | None, *, k: int = 8, min_p: float = 0.5, n_boot: int = 2000, seed: int = 0,
        judges: dict[str, str] | None = None, human_judges: dict[str, str] | None = None, log=print) -> dict:
    t0 = time.time()
    outp = Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    T, S = load(runs)
    nodes = node_table(T)
    log(f"{len(S):,} attempts, {len(T):,} tactic rows, {len(nodes):,} nodes ({time.time() - t0:.0f}s)")
    L = label_states(nodes["state"].tolist(), classifier, leandojo_train, min_p=min_p, log=log)
    nodes = nodes.merge(L, on="state", how="left")
    H = human_steps(leandojo_test, classifier, leandojo_train, min_p=min_p, log=log)
    E = edge_table(nodes)
    ks = sorted({4, k})
    meta = {"runs": [str(r) for r in runs], "n_boot": n_boot, "seed": seed, "k": k, "min_p": min_p,
            "generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "attempts": int(len(S)),
            "attempts_by_bench": {b: int(n) for b, n in S["bench"].value_counts().items()}, "nodes": int(len(nodes)),
            "solved_share": {b: float(g["solved"].mean()) for b, g in S.groupby("bench")}}
    summary: dict = {"meta": meta, "coverage": coverage(nodes, H),
                     "label_check": label_check(E, H, n_boot=n_boot, seed=seed),
                     "prior_divergence": prior_divergence(nodes, n_boot=n_boot, seed=seed)}
    log(f"  label check and prior divergence ({time.time() - t0:.0f}s)")
    atts = []
    for lab in LABELS:
        if nodes[lab].notna().sum() == 0:
            continue
        att = attempt_table(nodes, S, lab, ks=ks)
        summary[lab] = {"movement": movement(att, E, H, lab, n_boot=n_boot, seed=seed),
                        "stall_or_wander": {kk: stall_or_wander(att, kk, n_boot=n_boot, seed=seed) for kk in ks},
                        "early_signal": {kk: early_signal(att, kk, n_boot=n_boot, seed=seed) for kk in ks}}
        atts.append(att.assign(label=lab))
        log(f"  {lab} labels done ({time.time() - t0:.0f}s)")
    if judges:
        _, members = window_steps(T, nodes, S, k=4)
        cols = {}
        for name, path in judges.items():
            nodes[f"judge:{name}"] = cols[name] = judge_node_labels(nodes, members, read_judge_labels(path), k=4)
        if len(cols) >= 2:
            nodes["judge:majority"] = majority(list(cols.values()))
            summary["judge_agreement"] = judge_agreement({n: read_judge_labels(p) for n, p in judges.items()},
                                                         members, n_boot=n_boot, seed=seed)
        rt = {n: judge_retest(p) for n, p in judges.items()}
        if any(rt.values()):
            summary["judge_retest"] = {n: v for n, v in rt.items() if v}
        summary["judges"] = {}
        for c in [c for c in nodes.columns if c.startswith("judge:")]:
            summary["judges"][c.removeprefix("judge:")], att = judge_analysis(nodes, S, members, c, k=4,
                                                                             n_boot=n_boot, seed=seed)
            atts.append(att.assign(label=c))
        log(f"  judge labels done ({time.time() - t0:.0f}s)")
    if human_judges:
        summary["human_reference"] = {n: human_window_reference(pd.read_parquet(p), k=4, n_boot=n_boot, seed=seed)
                                      for n, p in human_judges.items()}
    pd.concat(atts).to_csv(outp / "attempts.csv", index=False)
    E.drop(columns=["state", "target", "p_target"], errors="ignore").to_csv(outp / "edges.csv", index=False)
    summary = _jsonable(summary)
    (outp / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (outp / "REPORT.md").write_text(report(summary))
    if figures and "confident" in summary:
        files = figure(summary, Path(figures) / "search_paths", outp / "search_paths", k=4)
        log("  figure: " + ", ".join(map(str, files)))
    log(f"wrote {outp} ({time.time() - t0:.0f}s)")
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.search_paths", description=__doc__.split("\n\n")[0])
    ap.add_argument("--runs", nargs="+", required=True, help="search-eval output folders (run roots)")
    ap.add_argument("--classifier", default="results/pilot3/classifier_prior",
                    help="classifier_prior artifact folder (python -m markov_lean.classifier_prior train)")
    ap.add_argument("--leandojo-train", default="data/leandojo/leandojo_train.parquet",
                    help="LeanDojo train table, for the constant-provenance index ('' skips constant labels)")
    ap.add_argument("--leandojo-test", default="data/leandojo/leandojo_test.parquet",
                    help="LeanDojo test table, for the human proofs")
    ap.add_argument("--out", default="results/search_paths")
    ap.add_argument("--figures", default=None, help="folder for search_paths.pdf/.png (default: no figure)")
    ap.add_argument("--k", type=int, default=8, help="expansions in the longer matched window (4 is always run)")
    ap.add_argument("--min-p", type=float, default=0.5, help="classifier probability for a confident label")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--judge-labels", nargs="*", default=[], metavar="NAME=PATH",
                    help="judge labels.parquet for the four-expansion windows (window_steps), e.g. nemotron=...; "
                         "comma-separate a first run and a rerun (the rerun fills missing windows only)")
    ap.add_argument("--human-judge-labels", nargs="*", default=[], metavar="NAME=PATH",
                    help="the same judges' step labels of human proofs (rough reference for the windows)")
    a = ap.parse_args(argv)
    judges = dict(x.split("=", 1) for x in a.judge_labels)
    human = dict(x.split("=", 1) for x in a.human_judge_labels)
    run(a.runs, a.classifier, a.leandojo_train or None, a.leandojo_test, a.out, a.figures, k=a.k, min_p=a.min_p,
        n_boot=a.n_boot, seed=a.seed, judges=judges, human_judges=human)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
