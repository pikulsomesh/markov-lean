"""Judge accuracy against gold labels, area by area (appendix: gold_by_area).

Two kinds of gold, kept apart because they measure different things:

* ``problem``: the strict benchmark gold (``data/gold/msc_gold.csv``; miniF2F, ProofNet and PutnamBench
  statements whose benchmark metadata names one MSC 2020 top-level class).  One label per problem, from the
  statement.  It holds 11 areas and none of the Mathlib-heavy ones (13, 18, 28, 46).
* ``step``: the author's expert labels of 303 sampled Mathlib proof steps (``results/calibration/expert``),
  the goal before one tactic.  These steps were drawn where Haiku and Sonnet agree, so the two Claude judges
  give the same label on every one of them and appear here as one row ("Claude").

For each judge and area we report recall (share of gold-``c`` items the judge labels ``c``) and precision
(share of items the judge labels ``c`` whose gold is ``c``), each with a 95% Wilson score interval, the
interval for a binomial proportion that stays inside [0, 1] and behaves well at small counts.  Expert steps
come in clusters (303 steps from 150 proofs), so the step table also gives a 95% percentile bootstrap interval
that resamples whole proofs.

``build`` assembles the long prediction tables from the label folders (they live on data branches);
``run`` reads those tables and writes the report, CSVs and figure.  The tables are committed, so ``run`` needs
nothing but the repository::

    python -m markov_lean.gold_by_area run            # report, CSVs, figure
    python -m markov_lean.gold_by_area build --help   # rebuild the tables from the label folders
"""
from __future__ import annotations

import argparse
import json
import math
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from markov_lean import msc

OUT = Path("results/gold_by_area")
FIG = Path("paper/figures/gold_by_area")
FOCUS = ["13", "18", "28", "46"]          # the areas with the most Mathlib steps and switches
MIN_N = 10                                 # below this many gold items an area's recall is shown, not ranked
N_BOOT = 2000
SEED = 0

AREA_NAMES = {
    "03": "Logic", "05": "Combinatorics", "06": "Order, lattices", "11": "Number theory",
    "12": "Fields, polynomials", "13": "Commutative algebra", "14": "Algebraic geometry",
    "15": "Linear algebra", "16": "Associative rings", "17": "Nonassociative rings", "18": "Category theory",
    "20": "Group theory", "22": "Topological groups", "26": "Real functions", "28": "Measure, integration",
    "30": "Complex functions", "33": "Special functions", "40": "Sequences, series", "44": "Integral transforms",
    "46": "Functional analysis", "51": "Geometry", "54": "General topology", "55": "Algebraic topology",
    "57": "Manifolds", "58": "Global analysis", "60": "Probability", "68": "Computer science",
}

# display names; order is the row order in tables and figures (v26: StepFun, the name the paper uses)
PROBLEM_JUDGES = {
    "claude-haiku-5-5": "Haiku", "claude-sonnet-5-5": "Sonnet",
    "nim/nvidia/nemotron-3.5-super-vl-120b-a12b": "Nemotron 120B",
    "nim/nvidia/nemotron-3-ultra-550b-a55b": "Nemotron 550B",
    "nim/nvidia/nemotron-3.5-lightning-30b-a3b": "Nemotron 30B",
    "nim/z-ai/glm-5.3-flash": "GLM", "nim/stepfun-ai/step-5-preview": "StepFun",
    "nim/mistralai/mistral-large-4-1t-a52b": "Mistral", "nim/minimaxai/minimax-m3.1-flash": "MiniMax",
    "nim/moonshotai/kimi-k3.1-pro": "Kimi",
}
STEP_JUDGES = {
    "claude": "Claude", "step_one_goal": "StepFun, one goal", "step_whole": "StepFun, whole proof",
    "nim/nvidia/nemotron-3.5-super-vl-120b-a12b": "Nemotron 120B",
    "nim/nvidia/nemotron-3-ultra-550b-a55b": "Nemotron 550B",
    "nim/nvidia/nemotron-3.5-lightning-30b-a3b": "Nemotron 30B",
    "nim/z-ai/glm-5.3-flash": "GLM", "nim/mistralai/mistral-large-4-1t-a52b": "Mistral",
    "step_one_goal_bare": "StepFun, one goal, names hidden",
}


# --------------------------------------------------------------------------- intervals


def wilson(k: float, n: float, z: float = 1.959964) -> tuple[float, float]:
    """95% Wilson score interval for k successes in n trials (nan, nan when n = 0)."""
    if n <= 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def cluster_boot(ok: np.ndarray, has: np.ndarray, clusters: np.ndarray, B: int = N_BOOT,
                 seed: int = SEED) -> tuple[float, float]:
    """Percentile interval of sum(ok)/sum(has) resampling whole clusters (proofs)."""
    u, inv = np.unique(clusters, return_inverse=True)
    num = np.bincount(inv, weights=ok, minlength=len(u))
    den = np.bincount(inv, weights=has, minlength=len(u))
    if den.sum() == 0:
        return (math.nan, math.nan)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(u), np.full(len(u), 1 / len(u)), size=B)
    n, d = W @ num, W @ den
    r = np.divide(n, d, out=np.full(B, np.nan), where=d > 0)
    r = r[~np.isnan(r)]
    return (float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))) if len(r) else (math.nan, math.nan)


# --------------------------------------------------------------------------- build


def _labels(path: Path, step_filter=None) -> pd.DataFrame:
    d = pd.read_parquet(path, columns=["proof_id", "step", "judge", "msc"])
    d["proof_id"] = d.proof_id.astype(str)
    d["step"] = pd.to_numeric(d.step, errors="coerce").astype("Int64")
    d["pred"] = d.msc.map(msc.normalize)
    if step_filter is not None:
        d = d[d.step == step_filter]
    return d[["proof_id", "step", "judge", "pred"]]


def build(gold_csv: str, claude_problem_csv: str, shared_problem_csv: str, nim_dirs: Sequence[str],
          expert_items: str, goal_only_items: str, expert_nim_dirs: Sequence[str], one_goal_dirs: Sequence[str],
          out: Path = OUT) -> dict:
    """Write predictions_problem.csv and predictions_step.csv (one row per judge and item)."""
    out.mkdir(parents=True, exist_ok=True)
    gold = pd.read_csv(gold_csv, dtype=str)
    gold = gold[gold.status == "strict"][["id", "source", "msc"]].rename(columns={"id": "item", "msc": "gold"})
    gold["gold"] = gold.gold.map(msc.normalize)

    # ---- problem level: statement labels (step -1)
    parts = []
    for f in (claude_problem_csv, shared_problem_csv):
        w = pd.read_csv(f, dtype=str).drop(columns=["gold"])
        parts.append(w.melt(id_vars="proof_id", var_name="judge", value_name="pred"))
    for d in map(Path, nim_dirs):
        for f in sorted(d.rglob("labels.parquet")):
            parts.append(_labels(f, -1).drop(columns="step"))
    p = pd.concat(parts, ignore_index=True).rename(columns={"proof_id": "item"})
    p["pred"] = p.pred.map(msc.normalize)
    p = p.dropna(subset=["pred"]).drop_duplicates(["judge", "item"], keep="first")
    p = p.merge(gold, on="item", how="inner")
    p = p[p.judge.isin(PROBLEM_JUDGES)]
    p[["judge", "item", "source", "gold", "pred"]].sort_values(["judge", "item"]).to_csv(
        out / "predictions_problem.csv", index=False)

    # ---- step level: the expert's labelled steps
    it = pd.read_csv(expert_items, dtype=str)
    it["step"] = it.step.astype(int)
    for c in ("expert", "consensus", "one_goal"):
        it[c] = it[c].map(msc.normalize)
    go = pd.read_csv(goal_only_items, dtype=str)[["item", "goal_only", "goal_unsure"]]
    go["goal_only"] = go.goal_only.map(msc.normalize)
    it = it.merge(go, on="item", how="left")
    base = it[["item", "proof_id", "step", "stratum", "expert", "unsure", "goal_only", "goal_unsure"]]
    rows = [it.assign(judge="claude", pred=it.consensus), it.assign(judge="step_one_goal", pred=it.one_goal)]
    keys = it[["proof_id", "step"]]
    for d in map(Path, expert_nim_dirs):
        for f in sorted(d.rglob("labels.parquet")):
            lab = _labels(f).merge(keys, on=["proof_id", "step"])
            lab["judge"] = lab.judge.where(~lab.judge.str.endswith("step-5-preview"), "step_whole")
            rows.append(lab)
    for d in map(Path, one_goal_dirs):
        for f in sorted(d.rglob("labels.parquet")):
            lab = _labels(f).merge(keys, on=["proof_id", "step"])
            lab["judge"] = lab.judge.map(lambda j: "step_whole" if j.endswith("#batched") else
                                         "step_one_goal_bare" if j.endswith("#one_goal_bare") else None)
            rows.append(lab.dropna(subset=["judge"]))
    s = pd.concat([r[["proof_id", "step", "judge", "pred"]] for r in rows], ignore_index=True)
    s["step"] = s.step.astype(int)
    s = s.dropna(subset=["pred"]).drop_duplicates(["judge", "proof_id", "step"], keep="first")
    s = base.merge(s, on=["proof_id", "step"], how="inner")
    s = s[s.judge.isin(STEP_JUDGES)]
    s[["judge", "item", "proof_id", "step", "stratum", "expert", "unsure", "goal_only", "goal_unsure", "pred"]].sort_values(
        ["judge", "item"]).to_csv(out / "predictions_step.csv", index=False)
    cov = {"problem": p.groupby("judge").size().to_dict(), "step": s.groupby("judge").size().to_dict()}
    (out / "coverage.json").write_text(json.dumps(cov, indent=1))
    return cov


# --------------------------------------------------------------------------- analysis


def per_area(d: pd.DataFrame, gold_col: str, names: dict, cluster_col: str | None = None) -> pd.DataFrame:
    """Recall and precision per judge and area, Wilson intervals (+ cluster bootstrap when clustered)."""
    rows = []
    for j, g in d.groupby("judge"):
        g = g.dropna(subset=[gold_col, "pred"])
        for a in sorted(set(g[gold_col]) | set(g.pred)):
            isg, isp = (g[gold_col] == a).to_numpy(), (g.pred == a).to_numpy()
            tp, ng, npred = int((isg & isp).sum()), int(isg.sum()), int(isp.sum())
            r = {"judge": j, "name": names[j], "area": a, "n_gold": ng, "n_pred": npred, "tp": tp,
                 "recall": tp / ng if ng else math.nan, "precision": tp / npred if npred else math.nan}
            r["recall_lo"], r["recall_hi"] = wilson(tp, ng)
            r["precision_lo"], r["precision_hi"] = wilson(tp, npred)
            if cluster_col:
                cl = g[cluster_col].to_numpy()
                r["recall_boot_lo"], r["recall_boot_hi"] = cluster_boot((isg & isp).astype(float), isg.astype(float), cl)
                r["precision_boot_lo"], r["precision_boot_hi"] = cluster_boot((isg & isp).astype(float),
                                                                              isp.astype(float), cl)
            rows.append(r)
    return pd.DataFrame(rows)


def overall(d: pd.DataFrame, gold_col: str, names: dict, cluster_col: str | None = None) -> pd.DataFrame:
    rows = []
    for j, g in d.groupby("judge"):
        g = g.dropna(subset=[gold_col, "pred"])
        ok = (g[gold_col] == g.pred).to_numpy()
        r = {"judge": j, "name": names[j], "n": len(g), "correct": int(ok.sum()), "accuracy": ok.mean()}
        r["lo"], r["hi"] = wilson(ok.sum(), len(g))
        if cluster_col:
            r["boot_lo"], r["boot_hi"] = cluster_boot(ok.astype(float), np.ones(len(g)), g[cluster_col].to_numpy())
            r["proofs"] = g[cluster_col].nunique()
        rows.append(r)
    o = pd.DataFrame(rows)
    o["order"] = o.judge.map(list(names).index)
    return o.sort_values("order").drop(columns="order")


def confusions(d: pd.DataFrame, gold_col: str, names: dict) -> pd.DataFrame:
    """Wrong answers by (gold area, judge area): count per judge and pooled over judges."""
    e = d.dropna(subset=[gold_col, "pred"])
    e = e[e[gold_col] != e.pred]
    c = e.groupby([gold_col, "pred", "judge"]).size().unstack("judge", fill_value=0)
    c = c.reindex(columns=[j for j in names if j in c.columns])
    c.columns = [names[j] for j in c.columns]
    c.insert(0, "judges_wrong_total", c.sum(axis=1))
    n_gold = d.dropna(subset=[gold_col]).groupby(gold_col).item.nunique()
    c.insert(1, "items_of_gold_area", c.index.get_level_values(0).map(n_gold).astype(int))
    return c.sort_values("judges_wrong_total", ascending=False).reset_index().rename(
        columns={gold_col: "gold", "pred": "judge_said"})


def item_confusions(d: pd.DataFrame, gold_col: str) -> pd.DataFrame:
    """Distinct items behind each (gold, judge) confusion, so one hard item does not count once per judge."""
    e = d.dropna(subset=[gold_col, "pred"])
    e = e[e[gold_col] != e.pred]
    return (e.groupby([gold_col, "pred"]).agg(items=("item", "nunique"), judges=("judge", "nunique"))
            .reset_index().rename(columns={gold_col: "gold", "pred": "judge_said"})
            .sort_values(["items", "judges"], ascending=False))


def _fmt(x, lo, hi, d=2) -> str:
    if x != x:
        return "--"
    return f"{x:.{d}f} [{lo:.{d}f}, {hi:.{d}f}]"


def weakest(pa: pd.DataFrame, names: dict, k: int = 3, min_n: int = MIN_N) -> pd.DataFrame:
    """Each judge's k areas with the lowest recall among areas with at least min_n gold items."""
    w = pa[pa.n_gold >= min_n].sort_values(["judge", "recall", "recall_hi"])
    w = w.groupby("judge").head(k)
    w["order"] = w.judge.map(list(names).index)
    return w.sort_values(["order", "recall"]).drop(columns="order")


def run(out: Path = OUT, fig: Path | None = FIG) -> dict:
    p = pd.read_csv(out / "predictions_problem.csv", dtype=str)
    s = pd.read_csv(out / "predictions_step.csv", dtype={"expert": str, "pred": str, "goal_only": str,
                                                          "unsure": str, "goal_unsure": str, "step": int})
    s = s[s.expert.notna()]
    s_sure = s[s.unsure == "0"]
    s_go = s[(s.goal_unsure == "0") & s.goal_only.notna()]
    res: dict = {}

    tabs = {
        "problem": (p, "gold", PROBLEM_JUDGES, None),
        "step_sure": (s_sure, "expert", STEP_JUDGES, "proof_id"),
        "step_all": (s, "expert", STEP_JUDGES, "proof_id"),
        "step_goal_only": (s_go, "goal_only", STEP_JUDGES, "proof_id"),
    }
    for name, (d, gc, names, cl) in tabs.items():
        o = overall(d, gc, names, cl)
        pa = per_area(d, gc, names, cl)
        o.to_csv(out / f"accuracy_{name}.csv", index=False)
        pa.to_csv(out / f"per_area_{name}.csv", index=False)
        res[name] = {"overall": o, "per_area": pa}
    for name in ("problem", "step_sure"):
        d, gc, names, _ = tabs[name]
        confusions(d, gc, names).to_csv(out / f"confusions_{name}.csv", index=False)
        item_confusions(d, gc).to_csv(out / f"confusion_items_{name}.csv", index=False)
        res[name]["confusions"] = item_confusions(d, gc)
        res[name]["weakest"] = weakest(res[name]["per_area"], names)
        res[name]["weakest"].to_csv(out / f"weakest_{name}.csv", index=False)

    # focus areas: what gold exists, and recall/precision there
    foc = res["step_sure"]["per_area"]
    foc = foc[foc.area.isin(FOCUS)].copy()
    foc.to_csv(out / "focus_areas_step_sure.csv", index=False)
    res["focus"] = foc
    res["problem_gold_areas"] = sorted(p.gold.unique())
    res["step_gold_counts"] = s_sure[s_sure.judge == "claude"].expert.value_counts().to_dict()
    res["step_proofs"] = int(s_sure[s_sure.judge == "claude"].proof_id.nunique())

    # stays inside one gold area vs moves between: is a wrong step label a near miss (same MSC neighbourhood)?
    from markov_lean.judge_families import NEIGHBOURHOODS
    nb = {a: k for k, v in NEIGHBOURHOODS.items() for a in v}
    near = []
    for name in ("problem", "step_sure"):
        d, gc, names, _ = tabs[name]
        e = d.dropna(subset=[gc, "pred"])
        e = e[e[gc] != e.pred]
        for j, g in e.groupby("judge"):
            n = (g[gc].map(nb) == g.pred.map(nb)).sum()
            near.append({"set": name, "judge": j, "name": names[j], "errors": len(g), "near": int(n),
                         "near_share": n / len(g) if len(g) else math.nan})
    res["near"] = pd.DataFrame(near)
    res["near"].to_csv(out / "near_misses.csv", index=False)

    # accuracy at switch endpoints (strata A1, F1: the Claude consensus changes area across the sampled pair)
    # against stays (A0, F0), and each judge minus Claude on the steps both labelled (proof bootstrap)
    ss = s_sure.assign(kind=np.where(s_sure.stratum.isin(["A1", "F1"]), "switch endpoint", "stay"))
    rows = []
    for (j, k), g in ss.groupby(["judge", "kind"]):
        ok = (g.expert == g.pred).to_numpy()
        lo, hi = wilson(ok.sum(), len(ok))
        rows.append({"judge": j, "name": STEP_JUDGES[j], "kind": k, "n": len(ok), "accuracy": ok.mean(), "lo": lo, "hi": hi})
    res["by_kind"] = pd.DataFrame(rows)
    res["by_kind"].to_csv(out / "accuracy_step_sure_by_kind.csv", index=False)
    c = ss[ss.judge == "claude"].set_index("item")
    rows = []
    for j, g in ss[ss.judge != "claude"].groupby("judge"):
        g = g.set_index("item")
        ci = c.loc[g.index]
        dj = (g.expert == g.pred).astype(float).to_numpy() - (ci.expert == ci.pred).astype(float).to_numpy()
        u, inv = np.unique(g.proof_id.to_numpy(), return_inverse=True)
        num = np.bincount(inv, weights=dj, minlength=len(u))
        den = np.bincount(inv, minlength=len(u)).astype(float)
        W = np.random.default_rng(SEED).multinomial(len(u), np.full(len(u), 1 / len(u)), size=N_BOOT)
        bt = (W @ num) / (W @ den)
        rows.append({"judge": j, "name": STEP_JUDGES[j], "n": len(g), "judge_acc": float((g.expert == g.pred).mean()),
                     "claude_acc": float((ci.expert == ci.pred).mean()), "diff": float(dj.mean()),
                     "lo": float(np.quantile(bt, 0.025)), "hi": float(np.quantile(bt, 0.975))})
    res["vs_claude"] = pd.DataFrame(rows)
    res["vs_claude"]["order"] = res["vs_claude"].judge.map(list(STEP_JUDGES).index)
    res["vs_claude"] = res["vs_claude"].sort_values("order").drop(columns="order")
    res["vs_claude"].to_csv(out / "step_sure_vs_claude.csv", index=False)
    # benchmark items given one of the focus codes: no gold item is in these areas, so every such label is wrong
    fp = p[p.pred.isin(FOCUS)].groupby(["pred", "judge"]).agg(items=("item", "nunique"),
                                                               gold=("gold", lambda x: ", ".join(
                                                                   f"{a} ({n})" for a, n in x.value_counts().items())))
    fp = fp.reset_index()
    fp["name"] = fp.judge.map(PROBLEM_JUDGES)
    fp["of_items"] = fp.judge.map(p.groupby("judge").size())
    res["focus_problem"] = fp
    fp.to_csv(out / "focus_labels_problem.csv", index=False)

    (out / "REPORT.md").write_text(report(res))
    summ = {k: {"overall": v["overall"].to_dict(orient="records")} for k, v in res.items()
            if isinstance(v, dict) and "overall" in v}
    summ["focus"] = res["focus"].to_dict(orient="records")
    summ["problem_gold_areas"] = res["problem_gold_areas"]
    summ["step_gold_counts"] = res["step_gold_counts"]
    (out / "summary.json").write_text(json.dumps(summ, indent=1, default=float))
    if fig is not None:
        figure(res, fig, out)
    return res


# --------------------------------------------------------------------------- report


def report(res: dict) -> str:
    L = ["# Judge accuracy against gold, by area", "",
         "Generated by `python -m markov_lean.gold_by_area run` from `predictions_problem.csv` and "
         "`predictions_step.csv`. Recall = share of gold-c items labelled c; precision = share of items "
         "labelled c whose gold is c. Brackets: 95% Wilson score intervals; step tables add a 95% percentile "
         "bootstrap that resamples whole proofs (2,000 draws).", ""]
    L += [f"Problem-level gold covers areas {', '.join(res['problem_gold_areas'])}; none of 13, 18, 28 or 46.",
          f"Step-level gold (expert, sure): {sum(res['step_gold_counts'].values())} steps from "
          f"{res['step_proofs']} proofs; counts by area: "
          + ", ".join(f"{a} ({n})" for a, n in sorted(res['step_gold_counts'].items(), key=lambda t: -t[1])), ""]
    for name, title in (("problem", "Problem level: strict benchmark statements"),
                        ("step_sure", "Step level: expert labels the author was sure of"),
                        ("step_all", "Step level: all expert labels (unsure included)"),
                        ("step_goal_only", "Step level: the author's goal-only relabel, sure items (switch "
                                           "endpoints only, so not comparable with the tables above)")):
        o = res[name]["overall"]
        L += [f"## {title}", "", "| judge | n | accuracy [Wilson] | proof bootstrap |", "|---|---|---|---|"]
        for r in o.itertuples():
            b = _fmt(r.accuracy, r.boot_lo, r.boot_hi) if "boot_lo" in o.columns else ""
            L.append(f"| {r.name} | {r.n} | {_fmt(r.accuracy, r.lo, r.hi)} | {b} |")
        L.append("")
        if name in ("problem", "step_sure"):
            pa = res[name]["per_area"]
            names = PROBLEM_JUDGES if name == "problem" else STEP_JUDGES
            areas = pa.groupby("area").n_gold.max()
            areas = [a for a in sorted(areas.index) if areas[a] >= (5 if name == "step_sure" else 2)]
            L += ["Recall per gold area (gold items of the most-covered judge in brackets):", "",
                  "| judge | " + " | ".join(f"{a} ({int(pa[pa.area == a].n_gold.max())})" for a in areas) + " |",
                  "|---|" + "---|" * len(areas)]
            for j in [j for j in names if j in set(pa.judge)]:
                g = pa[pa.judge == j].set_index("area")
                L.append(f"| {names[j]} | " + " | ".join(
                    f"{g.recall[a]:.2f}" if a in g.index and g.n_gold[a] > 0 else "--" for a in areas) + " |")
            L += ["", f"Weakest areas per judge (lowest recall among areas with at least {MIN_N} gold items):", "",
                  "| judge | area | gold items | recall [Wilson] | precision [Wilson] |", "|---|---|---|---|---|"]
            for r in res[name]["weakest"].itertuples():
                L.append(f"| {r.name} | {r.area} {AREA_NAMES.get(r.area, '')} | {r.n_gold} | "
                         f"{_fmt(r.recall, r.recall_lo, r.recall_hi)} | {_fmt(r.precision, r.precision_lo, r.precision_hi)} |")
            L += ["", "Most common confusions (distinct items, judges that make them):", "",
                  "| gold | judge said | items | judges |", "|---|---|---|---|"]
            for r in res[name]["confusions"].head(12).itertuples():
                L.append(f"| {r.gold} {AREA_NAMES.get(r.gold, '')} | {r.judge_said} {AREA_NAMES.get(r.judge_said, '')} | "
                         f"{r.items} | {r.judges} |")
            L.append("")
    f = res["focus"]
    L += ["## Areas 13, 18, 28, 46 (expert steps, sure)", "",
          "| judge | area | gold items | recall [Wilson] | proof bootstrap | labelled c | precision [Wilson] |",
          "|---|---|---|---|---|---|---|"]
    for r in f.sort_values(["area", "judge"]).itertuples():
        L.append(f"| {r.name} | {r.area} | {r.n_gold} | {_fmt(r.recall, r.recall_lo, r.recall_hi)} | "
                 f"{_fmt(r.recall, r.recall_boot_lo, r.recall_boot_hi)} | {r.n_pred} | "
                 f"{_fmt(r.precision, r.precision_lo, r.precision_hi)} |")
    fp = res["focus_problem"]
    L += ["", "Benchmark statements given one of these codes (no gold item is in them, so each label is wrong):", "",
          "| code | judge | items labelled | of items | their gold areas |", "|---|---|---|---|---|"]
    for r in fp.itertuples():
        L.append(f"| {r.pred} | {r.name} | {r.items} | {r.of_items} | {r.gold} |")
    k = res["by_kind"]
    L += ["", "## Expert steps (sure) by kind: switch endpoints (strata A1, F1) and stays (A0, F0)", "",
          "| judge | kind | n | accuracy [Wilson] |", "|---|---|---|---|"]
    for r in k.itertuples():
        L.append(f"| {r.name} | {r.kind} | {r.n} | {_fmt(r.accuracy, r.lo, r.hi)} |")
    v = res["vs_claude"]
    L += ["", "## Each judge minus Claude on the expert steps both labelled (sure; proof bootstrap)", "",
          "| judge | steps | judge | Claude | difference [95% CI] |", "|---|---|---|---|---|"]
    for r in v.itertuples():
        L.append(f"| {r.name} | {r.n} | {r.judge_acc:.2f} | {r.claude_acc:.2f} | {r.diff:+.2f} [{r.lo:+.2f}, {r.hi:+.2f}] |")
    n = res["near"]
    L += ["", "## Near misses (wrong answers inside the gold area's MSC neighbourhood)", "",
          "| set | judge | errors | near share |", "|---|---|---|---|"]
    for r in n.itertuples():
        L.append(f"| {r.set} | {r.name} | {r.errors} | {r.near_share:.2f} |")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- figure


def figure(res: dict, stem: Path, out: Path) -> list[Path]:
    import matplotlib.pyplot as plt
    from markov_lean import style

    pa = res["step_sure"]["per_area"]
    judges = [j for j in STEP_JUDGES if j in set(pa.judge) and j != "step_one_goal_bare"]
    cnt = res["step_gold_counts"]
    areas = sorted([a for a, n in cnt.items() if n >= 5], key=lambda a: -cnt[a])
    focus_judges = ["claude", "step_one_goal", "nim/nvidia/nemotron-3.5-super-vl-120b-a12b"]
    with style.context():
        fig = plt.figure(figsize=(style.TEXT_WIDTH, 5.4), layout="constrained")
        gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.15], width_ratios=[1.25, 1.0])
        axA = fig.add_subplot(gs[0, :])
        axB = fig.add_subplot(gs[1, 0])
        axC = fig.add_subplot(gs[1, 1])

        # A: recall per expert area, three judges with full coverage, Wilson intervals
        x = np.arange(len(areas))
        roles = [style.ROLE["result"], style.ROLE["baseline"], style.ROLE["control"]]
        for k, (j, (col, mk)) in enumerate(zip(focus_judges, roles)):
            g = pa[pa.judge == j].set_index("area").reindex(areas)
            off = (k - 1) * 0.24
            axA.errorbar(x + off, g.recall, yerr=[np.clip(g.recall - g.recall_lo, 0, None), np.clip(g.recall_hi - g.recall, 0, None)],
                         fmt=mk, color=col, ms=4, lw=1, capsize=0, label=STEP_JUDGES[j])
        axA.set_xticks(x, [f"{a}\n({cnt[a]})" for a in areas])
        for t in axA.get_xticklabels():
            if t.get_text()[:2] in FOCUS:
                t.set_fontweight("bold")
        axA.set_ylim(-0.03, 1.05)
        axA.set_ylabel("Recall vs expert")
        axA.set_xlabel("Expert area (MSC code; sure steps in brackets; bold, the areas with the most Mathlib steps)")
        axA.legend(ncol=3, loc="lower left", frameon=False)

        # B: confusion matrix, expert area x Claude label, row-normalised, for areas with >= 5 steps
        s = pd.read_csv(out / "predictions_step.csv", dtype={"expert": str, "pred": str, "unsure": str})
        c = s[(s.judge == "claude") & (s.unsure == "0")]
        cols = areas + ["other"]
        cm = pd.crosstab(c.expert, c.pred.where(c.pred.isin(areas), "other")).reindex(index=areas, columns=cols,
                                                                                     fill_value=0)
        rn = cm.div(cm.sum(axis=1), axis=0)
        axB.imshow(rn.to_numpy(), cmap=style.seq_cmap(), vmin=0, vmax=1, aspect="auto")
        for i in range(rn.shape[0]):
            for k in range(rn.shape[1]):
                v = cm.iat[i, k]
                if v:
                    axB.text(k, i, str(v), ha="center", va="center", fontsize=6,
                             color="white" if rn.iat[i, k] > 0.55 else style.COLORS["gray_dark"])
        axB.set_xticks(range(len(cols)), cols, rotation=90, fontsize=7)
        axB.set_yticks(range(len(areas)), areas, fontsize=7)
        axB.set_xlabel("Claude label")
        axB.set_ylabel("Expert area")

        # C: weakest problem-level areas per judge is in judge_families; here: overall accuracy, both gold kinds
        o1 = res["problem"]["overall"].set_index("judge")
        o2 = res["step_sure"]["overall"].set_index("judge")
        rows = [j for j in PROBLEM_JUDGES if j in o1.index]
        rowsC = rows + ["claude", "step_one_goal", "step_whole"]
        ys = np.arange(len(rowsC))[::-1]
        for y, j in zip(ys, rowsC):
            if j in o1.index:
                r = o1.loc[j]
                axC.errorbar(r.accuracy, y + 0.15, xerr=[[max(r.accuracy - r.lo, 0)], [max(r.hi - r.accuracy, 0)]],
                             fmt="s", color=style.CONTRAST, ms=3.5, lw=1)
            if j in o2.index:   # Haiku and Sonnet agree on every expert step: their row is "Claude"
                r = o2.loc[j]
                axC.errorbar(r.accuracy, y - 0.15, xerr=[[max(r.accuracy - r.lo, 0)], [max(r.hi - r.accuracy, 0)]],
                             fmt="o", color=style.HERO, ms=3.5, lw=1)
        lab = [PROBLEM_JUDGES.get(j, STEP_JUDGES.get(j)) for j in rowsC]
        axC.set_yticks(ys, lab, fontsize=7)
        axC.set_xlim(0.4, 1.0)
        axC.set_xlabel("Accuracy")
        axC.plot([], [], "s", color=style.CONTRAST, label="Benchmark statements")
        axC.plot([], [], "o", color=style.HERO, label="Expert steps")
        axC.legend(loc="lower left", frameon=False, fontsize=7)
        style.panel_labels([axA, axB, axC])
        paths = style.save(fig, str(stem))
        try:
            style.check(fig, str(out / "preview" / stem.name))
        except Exception:  # previews are a convenience
            pass
        plt.close(fig)
    return paths


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.gold_by_area")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="assemble the prediction tables from label folders")
    b.add_argument("--gold-csv", default="data/gold/msc_gold.csv")
    b.add_argument("--claude-problem-csv", default="results/judge_families/analysis/predictions_all_strict.csv")
    b.add_argument("--shared-problem-csv", default="results/judge_families/analysis/predictions_shared.csv")
    b.add_argument("--nim-dirs", nargs="*", default=[],
                   help="gold_strict and gold_strict_rest folders of the judge-families run")
    b.add_argument("--expert-items", default="results/calibration/expert/items.csv")
    b.add_argument("--goal-only-items", default="results/calibration/goal_only/items.csv")
    b.add_argument("--expert-nim-dirs", nargs="*", default=[], help="expert folder of the judge-families run")
    b.add_argument("--one-goal-dirs", nargs="*", default=[], help="results/one_goal folders (one-goal runs)")
    b.add_argument("--out", default=str(OUT))
    r = sub.add_parser("run", help="report, CSVs and figure from the committed tables")
    r.add_argument("--out", default=str(OUT))
    r.add_argument("--fig", default=str(FIG))
    r.add_argument("--no-fig", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        print(json.dumps(build(a.gold_csv, a.claude_problem_csv, a.shared_problem_csv, a.nim_dirs, a.expert_items,
                               a.goal_only_items, a.expert_nim_dirs, a.one_goal_dirs, Path(a.out)), indent=1))
    else:
        run(Path(a.out), None if a.no_fig else Path(a.fig))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
