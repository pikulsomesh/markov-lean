"""Judge accuracy on the gold set, split by where each gold label came from (appendix: gold_by_source).

The judge prompt shows the theorem's name, and the gold label of a benchmark statement is derived from the
benchmark's own metadata (``data/gold/msc_gold.csv``, column ``source_label``).  For two of the three benchmarks
that metadata is in the name the judge reads:

* ``name``: miniF2F.  The 136 strict problems are ``mathd_numbertheory_*`` and ``numbertheory_*``; the name says
  "number theory", and every one has gold 11.
* ``book``: ProofNet.  The name is ``<Book>|exercise_<chapter>_<n>``; book and chapter fix the label.  For four
  books (Axler, Ireland and Rosen, Munkres part 1, Shakarchi) the book alone does (``book_alone``); for the
  others (Artin, Dummit and Foote, Herstein, Pugh, Rudin) the chapter is needed (``chapter``).
* ``tags``: PutnamBench.  The name is ``putnam_<year>_<problem>`` and carries no area; the label comes from the
  benchmark's subject tags, which the judge never sees.  Accuracy here is free of name cues.

Strict problems (one MSC class) are scored for all ten judges of ``results/gold_by_area`` (exact match).
Family problems (the metadata names a group of neighbouring classes) are scored for the two Claude judges, the
only judges that labelled them (correct = the label is one of the family's classes).

ProofNet's Herstein chapter 4 exercises are ring theory and carry the family 13/16 (ring theory); the gold set
once mapped them to 15 (linear algebra), and the problem table of ``results/gold_by_area`` still scores them as
strict 15, so ``build`` drops them from the strict rows and scores them as family for the Claude judges.

Intervals: 95% Wilson score intervals for one judge on one stratum; for differences and for the mean over
judges, a 95% percentile bootstrap that resamples problems within each stratum (2,000 draws), so a problem
keeps all of its judges' answers together.

``build`` writes ``predictions.csv`` from the label tables (no API call); ``run`` writes the report, CSVs and
figure from it::

    python -m markov_lean.gold_by_source run
    python -m markov_lean.gold_by_source build --problem-table <gold_by_area predictions_problem.csv> \
        --claude-labels <mac-results results/gold/api/labels.parquet>
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("results/gold_by_source")
FIG = Path("paper/figures/gold_by_source")
N_BOOT = 2000
SEED = 0
STRATA = ["name", "book", "tags"]
KEYS = ["all", *STRATA, "book_alone", "chapter"]   # every set with its own accuracy
STRATUM_LABEL = {"name": "miniF2F (name gives area)", "book": "ProofNet (book and chapter)",
                 "tags": "PutnamBench (name silent)"}
JUDGES = {
    "claude-haiku-5-5": "Haiku", "claude-sonnet-5-5": "Sonnet",
    "nim/nvidia/nemotron-3.5-super-vl-120b-a12b": "Nemotron 120B",
    "nim/nvidia/nemotron-3-ultra-550b-a55b": "Nemotron 550B",
    "nim/nvidia/nemotron-3.5-lightning-30b-a3b": "Nemotron 30B",
    "nim/z-ai/glm-5.3-flash": "GLM", "nim/stepfun-ai/step-5-preview": "StepFun",  # v26: name the paper uses
    "nim/mistralai/mistral-large-4-1t-a52b": "Mistral", "nim/minimaxai/minimax-m3.1-flash": "MiniMax",
    "nim/moonshotai/kimi-k3.1-pro": "Kimi",
}
CLAUDE = ["claude-haiku-5-5", "claude-sonnet-5-5"]
# area-matched contrasts: (area, stratum with a name cue, stratum without)
MATCHED = [("11", "name", "tags"), ("11", "book", "tags"), ("15", "book", "tags")]
AREA_NAMES = {"11": "number theory", "15": "linear algebra"}


# --------------------------------------------------------------------------- build


def _book(name: str) -> str:
    return name.split("|")[0] if "|" in name else ""


def build(gold_csv: str, problem_table: str, claude_labels: str, out: Path = OUT) -> Path:
    g = pd.read_csv(gold_csv, dtype=str, keep_default_na=False)
    g = g[g.status.isin(["strict", "family"])].copy()
    g["stratum"] = g.source_label.str.split(":").str[0]
    # a ProofNet book "decides alone" when every labelled problem from it is strict with one class
    pn = g[g.stratum == "book"].assign(book=lambda d: d.name.map(_book))
    alone = {b for b, d in pn.groupby("book") if (d.status == "strict").all() and d.msc.nunique() == 1}
    g["book_kind"] = ""
    is_book = g.stratum == "book"
    g.loc[is_book, "book_kind"] = np.where(g.loc[is_book, "name"].map(_book).isin(alone), "book_alone", "chapter")
    meta = g.set_index("id")[["source", "stratum", "book_kind", "status", "msc", "msc_family", "rule"]]

    p = pd.read_csv(problem_table, dtype=str, keep_default_na=False)
    p = p[p.judge.isin(JUDGES)][["judge", "item", "pred"]]
    # the problem table was built when a few items were still strict (ProofNet's Herstein chapter 4 exercises, now
    # family 13/16); only items that are strict under the current gold are scored from it
    strict = p.join(meta, on="item")
    assert strict.status.isin(["strict", "family"]).all(), "problem table holds an item the gold set excludes"
    strict = strict[strict.status == "strict"]

    lab = pd.read_parquet(claude_labels)
    lab = lab[(lab.step == -1) & lab.judge.isin(CLAUDE)].copy()
    lab["pred"] = lab.msc.astype(str).str.zfill(2)
    fam = lab.rename(columns={"proof_id": "item"})[["judge", "item", "pred"]].join(meta, on="item")
    fam = fam[fam.status == "family"]

    d = pd.concat([strict, fam], ignore_index=True)
    fam_sets = d.msc_family.str.split(";")
    d["ok"] = np.where(d.status == "strict", d.pred == d.msc,
                       [pr in s for pr, s in zip(d.pred, fam_sets)]).astype(int)
    d = d.rename(columns={"msc": "gold"})[["judge", "item", "source", "stratum", "book_kind", "status", "rule",
                                           "gold", "msc_family", "pred", "ok"]]
    out.mkdir(parents=True, exist_ok=True)
    path = out / "predictions.csv"
    d.sort_values(["judge", "status", "stratum", "item"]).to_csv(path, index=False)
    return path


# --------------------------------------------------------------------------- statistics


def wilson(k: float, n: float, z: float = 1.959964) -> tuple[float, float]:
    if n <= 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def _matrix(d: pd.DataFrame, items: list[str], judges: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """ok (items x judges, 0 where missing) and has (1 where the judge labelled the item)."""
    w = d.pivot_table(index="item", columns="judge", values="ok", aggfunc="first").reindex(index=items,
                                                                                         columns=judges)
    has = w.notna().to_numpy().astype(float)
    return np.nan_to_num(w.to_numpy(dtype=float)), has


class Boot:
    """Problem bootstrap, stratified: one resampled index set per group per draw, shared by every statistic, so
    differences between groups and means over judges come from the same draws."""

    def __init__(self, d: pd.DataFrame, groups: dict[str, list[str]], judges: list[str], B: int = N_BOOT,
                 seed: int = SEED):
        rng = np.random.default_rng(seed)
        self.judges = judges
        self.mat = {k: _matrix(d, items, judges) for k, items in groups.items()}
        self.idx = {k: rng.integers(0, len(items), size=(B, len(items))) for k, items in groups.items()}

    def acc(self, key: str) -> tuple[np.ndarray, np.ndarray]:
        """point accuracy per judge (J,) and bootstrap draws (B, J)."""
        ok, has = self.mat[key]
        point = ok.sum(0) / np.where(has.sum(0) > 0, has.sum(0), np.nan)
        ix = self.idx[key]
        num = ok[ix].sum(1)
        den = has[ix].sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            draws = num / den
        return point, draws


def ci(draws: np.ndarray) -> tuple[float, float]:
    x = draws[np.isfinite(draws)]
    return (float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))) if len(x) else (np.nan, np.nan)


def fmt(x, lo, hi, d: int = 2, sign: bool = False) -> str:
    f = f"{{:{'+' if sign else ''}.{d}f}}"
    return f"{f.format(x)} [{f.format(lo)}, {f.format(hi)}]"


# --------------------------------------------------------------------------- analysis


def run(out: Path = OUT, fig: Path | None = FIG) -> dict:
    d = pd.read_csv(out / "predictions.csv", dtype=str, keep_default_na=False)
    d["ok"] = d.ok.astype(int)
    s = d[d.status == "strict"]
    judges = [j for j in JUDGES if j in set(s.judge)]
    items = {k: sorted(set(s.item[s.stratum == k])) for k in STRATA}
    gold_of = s.drop_duplicates("item").set_index("item").gold
    groups = dict(items)
    groups["all"] = sorted(set(s.item))
    for kind in ("book_alone", "chapter"):
        groups[kind] = sorted(set(s.item[s.book_kind == kind]))
    for area, a, b in MATCHED:
        for k in (a, b):
            groups.setdefault(f"{k}:{area}", [i for i in items[k] if gold_of[i] == area])
    boot = Boot(s, groups, judges)
    res: dict = {"judges": [JUDGES[j] for j in judges], "n_boot": N_BOOT, "seed": SEED}

    # composition and majority baseline per stratum
    comp = {}
    for k, its in groups.items():
        if k in KEYS:
            vc = gold_of[its].value_counts()
            comp[k] = {"n": len(its), "areas": {a: int(c) for a, c in vc.items()},
                       "majority_area": vc.index[0], "majority_share": float(vc.iloc[0] / len(its))}
    res["composition"] = comp

    # per judge per stratum
    rows = []
    acc_pt, acc_draws = {}, {}
    for k in groups:
        acc_pt[k], acc_draws[k] = boot.acc(k)
    for j, judge in enumerate(judges):
        for k in KEYS:
            ok, has = boot.mat[k]
            n, kk = int(has[:, j].sum()), int(ok[:, j].sum())
            lo, hi = wilson(kk, n)
            rows.append({"judge": JUDGES[judge], "stratum": k, "n": n, "correct": kk, "accuracy": kk / n if n else
                         np.nan, "lo": lo, "hi": hi})
    per = pd.DataFrame(rows)
    per.to_csv(out / "accuracy_by_source.csv", index=False, float_format="%.4f")

    # mean over judges per stratum (each judge weighted equally)
    mean_rows = []
    for k in KEYS:
        m_draws = np.nanmean(acc_draws[k], axis=1)
        lo, hi = ci(m_draws)
        mean_rows.append({"stratum": k, "n": len(groups[k]), "mean_accuracy": float(np.nanmean(acc_pt[k])),
                          "lo": lo, "hi": hi, "min": float(np.nanmin(acc_pt[k])), "max": float(np.nanmax(acc_pt[k]))})
    means = pd.DataFrame(mean_rows)
    means.to_csv(out / "mean_over_judges.csv", index=False, float_format="%.4f")

    # differences: name-free minus the rest, and the reported overall minus the name-free figure
    contrasts = [("tags", "name"), ("tags", "book"), ("all", "tags"), ("book_alone", "chapter")]
    drows = []
    for a, b in contrasts:
        dp = acc_pt[a] - acc_pt[b]
        dd = acc_draws[a] - acc_draws[b]
        for j, judge in enumerate(judges):
            lo, hi = ci(dd[:, j])
            drows.append({"contrast": f"{a} - {b}", "judge": JUDGES[judge], "diff": float(dp[j]), "lo": lo, "hi": hi})
        lo, hi = ci(np.nanmean(dd, axis=1))
        drows.append({"contrast": f"{a} - {b}", "judge": "mean over judges", "diff": float(np.nanmean(dp)),
                      "lo": lo, "hi": hi})
    diffs = pd.DataFrame(drows)
    diffs.to_csv(out / "differences.csv", index=False, float_format="%.4f")

    # same area, with and without a name cue
    mrows = []
    for area, a, b in MATCHED:
        ka, kb = f"{a}:{area}", f"{b}:{area}"
        dp = acc_pt[ka] - acc_pt[kb]
        dd = acc_draws[ka] - acc_draws[kb]
        for j, judge in enumerate(list(judges) + ["mean"]):
            if judge == "mean":
                x, (lo, hi), name = float(np.nanmean(dp)), ci(np.nanmean(dd, axis=1)), "mean over judges"
                xa, xb = float(np.nanmean(acc_pt[ka])), float(np.nanmean(acc_pt[kb]))
            else:
                x, (lo, hi), name = float(dp[j]), ci(dd[:, j]), JUDGES[judge]
                xa, xb = float(acc_pt[ka][j]), float(acc_pt[kb][j])
            mrows.append({"area": area, "cue": a, "no_cue": b, "n_cue": len(groups[ka]), "n_no_cue": len(groups[kb]),
                          "judge": name, "acc_cue": xa, "acc_no_cue": xb, "diff": x, "lo": lo, "hi": hi})
    matched = pd.DataFrame(mrows)
    matched.to_csv(out / "area_matched.csv", index=False, float_format="%.4f")

    # where each judge's errors come from
    err = (s[s.ok == 0].groupby(["judge", "stratum"]).size().unstack(fill_value=0).reindex(columns=STRATA,
                                                                                         fill_value=0))
    err = err.reindex(judges).rename(index=JUDGES)
    err.to_csv(out / "errors_by_source.csv")

    # per ProofNet rule (all judges pooled) and per Putnam subject, to show where accuracy is lost
    rule = (s.groupby(["stratum", "rule"]).agg(problems=("item", "nunique"), labels=("ok", "size"),
                                               accuracy=("ok", "mean")).reset_index())
    rule.to_csv(out / "accuracy_by_rule.csv", index=False, float_format="%.4f")

    # family problems: the two Claude judges
    f = d[d.status == "family"]
    frows = []
    for judge in CLAUDE:
        for k in ("book", "tags"):
            x = f[(f.judge == judge) & (f.stratum == k)]
            lo, hi = wilson(x.ok.sum(), len(x))
            frows.append({"judge": JUDGES[judge], "set": f"family:{k}", "n": len(x), "accuracy": x.ok.mean(),
                          "lo": lo, "hi": hi})
        # every PutnamBench problem with a usable label: strict and family together
        x = d[(d.judge == judge) & (d.stratum == "tags")]
        lo, hi = wilson(x.ok.sum(), len(x))
        frows.append({"judge": JUDGES[judge], "set": "tags:strict+family", "n": len(x), "accuracy": x.ok.mean(),
                      "lo": lo, "hi": hi})
    fam = pd.DataFrame(frows)
    fam.to_csv(out / "family_claude.csv", index=False, float_format="%.4f")

    res.update({"per_judge": per.to_dict("records"), "means": means.to_dict("records"),
                "differences": diffs.to_dict("records"), "area_matched": matched.to_dict("records"),
                "errors_by_source": {k: {s_: int(v) for s_, v in r.items()} for k, r in err.iterrows()},
                "family_claude": fam.to_dict("records")})
    (out / "summary.json").write_text(json.dumps(res, indent=1, default=float))
    (out / "REPORT.md").write_text(report(res, rule))
    if fig is not None:
        figure(res, fig, out)
    return res


# --------------------------------------------------------------------------- report


def report(res: dict, rule: pd.DataFrame) -> str:
    per = pd.DataFrame(res["per_judge"])
    means = pd.DataFrame(res["means"]).set_index("stratum")
    diffs = pd.DataFrame(res["differences"])
    matched = pd.DataFrame(res["area_matched"])
    comp = res["composition"]
    L = ["# Judge accuracy on gold, by where the gold label came from", "",
         "Generated by `python -m markov_lean.gold_by_source run` from `predictions.csv`. Strata: `name` = miniF2F "
         "(the theorem name states the area), `book` = ProofNet (the name gives book and chapter), `tags` = "
         "PutnamBench (the name carries no area; label from subject tags the judge never sees). Brackets: 95% Wilson "
         "intervals for one judge on one stratum; 95% percentile bootstrap over problems, resampled within each "
         f"stratum ({res['n_boot']:,} draws, seed {res['seed']}), for differences and for means over judges.", "",
         "## Strata", "", "| stratum | strict problems | areas (count) | majority-class accuracy |", "|---|---|---|---|"]
    for k in KEYS:
        c = comp[k]
        areas = ", ".join(f"{a} ({n})" for a, n in c["areas"].items())
        L.append(f"| {k} | {c['n']} | {areas} | {c['majority_share']:.2f} ({c['majority_area']}) |")
    L += ["", "## Accuracy per judge (strict problems, exact match)", "",
          "| judge | all | name | book | tags (name-free) | book alone | chapter needed |", "|---|---|---|---|---|---|---|"]
    for jn in res["judges"]:
        r = per[per.judge == jn].set_index("stratum")
        cells = [f"{fmt(r.at[k, 'accuracy'], r.at[k, 'lo'], r.at[k, 'hi'])} ({r.at[k, 'n']})"
                 for k in KEYS]
        L.append(f"| {jn} | " + " | ".join(cells) + " |")
    cells = [f"{fmt(means.at[k, 'mean_accuracy'], means.at[k, 'lo'], means.at[k, 'hi'])}"
             for k in KEYS]
    L.append("| **mean over judges** | " + " | ".join(cells) + " |")
    L += ["", "Range over judges: " + "; ".join(f"{k} {means.at[k, 'min']:.2f} to {means.at[k, 'max']:.2f}"
                                               for k in ["all", *STRATA]), ""]
    L += ["## Differences (bootstrap over problems)", "", "| contrast | " + " | ".join(res["judges"]) +
          " | mean over judges |", "|---|" + "---|" * (len(res["judges"]) + 1)]
    for c, x in diffs.groupby("contrast", sort=False):
        x = x.set_index("judge")
        L.append(f"| {c} | " + " | ".join(fmt(x.at[j, "diff"], x.at[j, "lo"], x.at[j, "hi"], sign=True)
                                          for j in [*res["judges"], "mean over judges"]) + " |")
    L += ["", "## Same area, with and without a name cue", "",
          "| area | cue stratum (n) | no-cue stratum (n) | mean accuracy with cue | without | difference [bootstrap] |"
          " per-judge differences: min, max |", "|---|---|---|---|---|---|---|"]
    for (area, a, b), x in matched.groupby(["area", "cue", "no_cue"], sort=False):
        m = x[x.judge == "mean over judges"].iloc[0]
        pj = x[x.judge != "mean over judges"]
        L.append(f"| {area} {AREA_NAMES[area]} | {a} ({m.n_cue}) | {b} ({m.n_no_cue}) | {m.acc_cue:.2f} | "
                 f"{m.acc_no_cue:.2f} | {fmt(m['diff'], m.lo, m.hi, sign=True)} | {pj['diff'].min():+.2f}, "
                 f"{pj['diff'].max():+.2f} |")
    L += ["", "Per judge:", "", "| area | cue | judge | with cue | without | difference |", "|---|---|---|---|---|---|"]
    for r in matched.itertuples():
        L.append(f"| {r.area} | {r.cue} vs {r.no_cue} | {r.judge} | {r.acc_cue:.2f} | {r.acc_no_cue:.2f} | "
                 f"{fmt(r.diff, r.lo, r.hi, sign=True)} |")
    L += ["", "## Where errors come from (strict problems; error counts)", "", "| judge | name | book | tags |",
          "|---|---|---|---|"]
    for jn, r in res["errors_by_source"].items():
        L.append(f"| {jn} | {r['name']} | {r['book']} | {r['tags']} |")
    L += ["", "## Accuracy by benchmark rule (all judges pooled; labels, not problems)", "",
          "| stratum | rule | problems | labels | accuracy |", "|---|---|---|---|---|"]
    for r in rule.itertuples():
        L.append(f"| {r.stratum} | {r.rule} | {r.problems} | {r.labels} | {r.accuracy:.2f} |")
    L += ["", "## Family problems (Claude judges only; correct = label inside the family)", "",
          "| judge | set | n | accuracy [Wilson] |", "|---|---|---|---|"]
    for r in res["family_claude"]:
        L.append(f"| {r['judge']} | {r['set']} | {r['n']} | {fmt(r['accuracy'], r['lo'], r['hi'])} |")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- figure


def figure(res: dict, stem: Path, out: Path) -> list[Path]:
    import matplotlib.pyplot as plt

    from markov_lean import style

    per = pd.DataFrame(res["per_judge"])
    means = pd.DataFrame(res["means"]).set_index("stratum")
    matched = pd.DataFrame(res["area_matched"])
    judges = res["judges"]
    roles = {"name": style.ROLE["control"], "book": style.ROLE["baseline"], "tags": style.ROLE["result"]}
    off = {"name": -0.22, "book": 0.0, "tags": 0.22}
    with style.context():
        fig, (axA, axB) = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 3.3), layout="constrained",
                                       gridspec_kw={"width_ratios": [1.45, 1]})
        rows = [*judges, "Mean"]
        y = np.arange(len(rows))[::-1].astype(float)
        for k in STRATA:
            col, mk = roles[k]
            xs, lo, hi = [], [], []
            for jn in judges:
                r = per[(per.judge == jn) & (per.stratum == k)].iloc[0]
                xs.append(r.accuracy), lo.append(r.lo), hi.append(r.hi)
            xs.append(means.at[k, "mean_accuracy"]), lo.append(means.at[k, "lo"]), hi.append(means.at[k, "hi"])
            xs, lo, hi = map(np.asarray, (xs, lo, hi))
            axA.errorbar(xs, y + off[k], xerr=[np.clip(xs - lo, 0, None), np.clip(hi - xs, 0, None)], fmt=mk, color=col, ms=3.5, lw=1,
                         label=STRATUM_LABEL[k])
        axA.axhline(0.5, color=style.COLORS["gray_light"], lw=0.6)
        axA.set_yticks(y, rows)
        axA.get_yticklabels()[-1].set_fontweight("bold")
        axA.set_xlim(0.45, 1.01)
        axA.set_xlabel("Accuracy on strict statements")
        maj = res["composition"]["tags"]["majority_share"]
        axA.axvline(maj, **style.REFERENCE_LINE)
        # v21: the dashed line (PutnamBench majority-class accuracy) is named in the LaTeX caption
        axA.set_ylim(y[-1] - 0.6, y[0] + 0.6)


        sets = [(a, c, n) for (a, c, n) in MATCHED]
        lab = {("11", "name"): "Number theory:\nminiF2F vs Putnam", ("11", "book"): "Number theory:\nProofNet vs Putnam",
               ("15", "book"): "Linear algebra:\nProofNet vs Putnam"}
        yb = np.arange(len(sets))[::-1].astype(float)
        for i, (area, a, b) in enumerate(sets):
            x = matched[(matched.area == area) & (matched.cue == a)]
            pj = x[x.judge != "mean over judges"]
            jit = np.linspace(-0.25, 0.25, len(pj))
            axB.scatter(pj["diff"], yb[i] + jit, s=9, color=style.COLORS["gray"], marker="v", lw=0,
                        label="One judge" if i == 0 else None, zorder=2)
            m = x[x.judge == "mean over judges"].iloc[0]
            axB.errorbar([m["diff"]], [yb[i]], xerr=[[max(0, m["diff"] - m.lo)], [max(0, m.hi - m["diff"])]], fmt="o",
                         color=style.HERO, ms=4.5, lw=1.3, label="Mean over judges" if i == 0 else None, zorder=3)
        axB.axvline(0, **style.REFERENCE_LINE)
        axB.set_yticks(yb, [lab[(a, c)] for a, c, _ in sets], fontsize=8)
        axB.set_ylim(yb[-1] - 0.6, yb[0] + 0.6)
        axB.set_xlabel("Accuracy with name cue minus without")
        hA, lA = axA.get_legend_handles_labels()
        hB, lB = axB.get_legend_handles_labels()
        fig.legend(hA + hB, lA + lB, loc="outside upper center", ncol=5, frameon=False, fontsize=7,
                   handletextpad=0.2, columnspacing=0.9)
        style.panel_labels([axA, axB], xs=[-0.30, -0.62])
        paths = style.save(fig, str(stem))
        style.check(fig, str(out / "preview" / stem.name))
        plt.close(fig)
    return paths


# --------------------------------------------------------------------------- the 176-problem judge comparison


def same_set(label_paths: list[str], gold_csv: str = "data/gold/msc_gold.csv", out: Path = OUT) -> pd.DataFrame:
    """Accuracy of each judge on the strict problems of the shared judge sample (the 176 problems first labelled by
    Nemotron, ``results/gold/api_same176.parquet`` and ``results/gold/nim/*``), with 95% Wilson intervals, and on
    the problems every judge labelled.  Writes ``same_set.csv``."""
    from markov_lean.judge_accuracy import read_labels

    g = pd.read_csv(gold_csv, dtype=str, keep_default_na=False).set_index("id")
    lab = read_labels(label_paths)
    lab = lab[lab.step == -1]
    lab = lab.assign(pred=lab.msc.astype(str).str.zfill(2), status=lab.proof_id.map(g.status),
                     gold=lab.proof_id.map(g.msc))
    lab = lab[lab.status == "strict"].drop_duplicates(["judge", "proof_id"])
    lab["ok"] = (lab.pred == lab.gold).astype(int)
    common = set.intersection(*(set(x.proof_id) for _, x in lab.groupby("judge")))
    rows = []
    for judge, x in lab.groupby("judge"):
        for name, y in (("sample", x), ("common", x[x.proof_id.isin(common)])):
            lo, hi = wilson(y.ok.sum(), len(y))
            rows.append({"judge": judge, "set": name, "n": len(y), "correct": int(y.ok.sum()),
                         "accuracy": y.ok.mean(), "lo": lo, "hi": hi})
    res = pd.DataFrame(rows).sort_values(["set", "accuracy"], ascending=[False, False])
    out.mkdir(parents=True, exist_ok=True)
    res.to_csv(out / "same_set.csv", index=False, float_format="%.4f")
    return res


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.gold_by_source", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write predictions.csv from the label tables")
    b.add_argument("--gold", default="data/gold/msc_gold.csv")
    b.add_argument("--problem-table", required=True, help="results/gold_by_area/predictions_problem.csv")
    b.add_argument("--claude-labels", required=True, help="data/repro/gold/api/labels.parquet (copied from mac-results: results/gold/api/labels.parquet)")
    b.add_argument("--out", default=str(OUT))
    r = sub.add_parser("run", help="report, CSVs and figure from predictions.csv")
    r.add_argument("--out", default=str(OUT))
    r.add_argument("--no-figure", action="store_true")
    ss = sub.add_parser("same-set", help="judge accuracy on the shared 176-problem judge sample")
    ss.add_argument("--labels", nargs="+", required=True, help="api_same176.parquet and the nim labels tables")
    ss.add_argument("--gold", default="data/gold/msc_gold.csv")
    ss.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    if a.cmd == "same-set":
        print(same_set(a.labels, a.gold, Path(a.out)).to_string(index=False))
    elif a.cmd == "build":
        print(build(a.gold, a.problem_table, a.claude_labels, Path(a.out)))
    else:
        run(Path(a.out), None if a.no_figure else FIG)
        print(Path(a.out) / "REPORT.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
