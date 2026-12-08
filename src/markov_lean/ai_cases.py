"""Exactly extracted case studies from their CSV export, added to the source-proxy case comparison.

The cloud extractions (``results/cases/<name>/csv/``: ``steps_compact.csv``, ``free_labels.csv``,
``premises.csv``, ``steps_full-NNN.csv``) carry the free labels of `markov_lean.case_study`
(``premise_area``: Mathlib premises by the folder table; ``premise_own_area``: also the project's own
lemmas by its case table). This module reads them, runs the *same* switch test as the source-proxy cases
(`source_cases.analyse_case`: `switches.analyse_source`, shuffle / pooled-Markov / noise nulls, the
2-3 ... 32+ length strata) and writes a comparison with the source-proxy cases of
``python -m markov_lean.source_cases run`` (one row per case and label source, with an ``authorship``
column from ``configs/ai_human.yaml``), a by-length table, and optionally the within-proof matched
ratio ``rho_wp`` of `markov_lean.confound` from the goal states in ``steps_full``.

    python -m markov_lean.ai_cases run --case results/cases/navier_stokes/csv --case results/cases/euler/csv \\
        --human results/cases/source --work /tmp/ai_cases --out results/review3/ai_vs_human --rho

``python -m markov_lean.ai_cases steps --case DIR [--case DIR2 ...] --out steps.parquet`` writes the full steps
table (goal states and the ``nested_parent`` flag of `case_study.nested_parents` included; CSV exports or
`case_study convert` folders) for the judges, which skip the flagged rows by default. ``run --judge LABELS``
(repeatable) adds a ``judge`` label source to every case, its group test and ``REPORT.md``
(``scripts/nim_cases.sh``); ``--human`` is optional. ``--case DIR`` reads the case config ``configs/cases/<name>.yaml`` (name = the folder above ``csv``);
``--case DIR=CONFIG`` names it. The label columns map to the proxy's names: ``premise_area`` -> ``premise``,
``premise_own_area`` -> ``premise_own``; ``disagree`` (the noise null's label error rate) is recomputed
from ``premises.csv`` with the same area maps. Nothing here calls an API.

Caveat written into every output: the AI cases' labels come from elaborated premises (exact extraction),
the proxy cases' from names cited in the source text, so the statistic and nulls are identical but the
extraction is not; ``--proxy-proofs`` (``ai_human``'s ``proofs.csv.gz``) adds both kinds for the AI cases.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


import numpy as np
import pandas as pd

from . import case_study as cs
from . import source_cases as sc
from .data import STEP_COLUMNS
from .premise_areas import AreaMap, majority

ROOT = Path(__file__).resolve().parents[2]
CSV_LABELS = {"premise": "premise_area", "premise_own": "premise_own_area"}
BIN_ORDER = ["2-3", "4-7", "8-15", "16-31", "32+"]


# --------------------------------------------------------------------------- reading one case


def case_config(folder: Path, config: str | Path | None = None) -> dict:
    name = folder.parent.name if folder.name == "csv" else folder.name
    path = Path(config) if config else ROOT / "configs" / "cases" / f"{name}.yaml"
    return sc.load_case(path)


def _parquet_layout(folder: Path) -> bool:
    """`case_study.convert`'s own output (``steps.parquet``, ``premises.parquet``, ``free_labels.parquet``,
    e.g. the Mac's human cases) rather than the CSV export."""
    return not (folder / "steps_compact.csv").exists() and (folder / "free_labels.parquet").exists()


def read_steps(folder: Path, name: str) -> pd.DataFrame:
    """The steps table (`data.STEP_COLUMNS`) without goal states, from ``steps_compact.csv`` (or
    ``steps.parquet``)."""
    if _parquet_layout(folder):
        d = pd.read_parquet(folder / "steps.parquet", columns=["proof_id", "step", "theorem", "file_path", "tactic"])
        d = d.assign(proof_id=d["proof_id"].astype(str), tactic=d["tactic"].fillna("").astype(str))
    else:
            d = pd.read_csv(folder / "steps_compact.csv", usecols=["proof_id", "step", "theorem", "file_path", "tactic"],
                        dtype={"proof_id": str, "theorem": str, "file_path": str, "tactic": str},
                        keep_default_na=False)
    d["step"] = d["step"].astype("int64")
    d = d.assign(source=name, split=name, state_before="", state_after="", true_area=None)
    return d[STEP_COLUMNS].sort_values(["proof_id", "step"], kind="stable").reset_index(drop=True)


def _disagree(areas: list[str], maj: str | None) -> float:
    return float(np.mean([a != maj for a in areas])) if len(areas) >= 2 else np.nan


def read_labels(folder: Path, cfg: dict, amap: AreaMap | None = None) -> tuple[pd.DataFrame, dict]:
    """Per step: ``premise``/``premise_own`` (``""`` = none) from ``free_labels.csv`` and ``disagree``/
    ``disagree_own`` recomputed from ``premises.csv`` with `case_study.free_labels`' area maps; also the share
    of steps where the recomputed majority differs from the CSV label (a consistency check, should be 0)."""
    amap = amap or AreaMap.load(None)
    cmap = sc.CaseMap(cfg["root"], cfg.get("areas") or {}, cfg.get("default"), cfg.get("mirrors") or (),
                      cfg.get("src_dir"))
    maps = {"premise": sc.MirrorAreaMap(amap, cmap), "premise_own": sc.OwnAreaMap(amap, cmap)}
    if _parquet_layout(folder):
        fl = pd.read_parquet(folder / "free_labels.parquet")
        fl = fl.assign(**{c: fl[c].map(lambda v: "" if v is None or v != v else str(v))
                          for c in ("file_area",) + tuple(CSV_LABELS.values())})
        pr = pd.read_parquet(folder / "premises.parquet", columns=["proof_id", "step", "premise_paths"])
        pr["premise_paths"] = pr["premise_paths"].map(lambda v: ";".join(map(str, v)) if v is not None else "")
        fl["step"] = fl["step"].astype("int64")
        pr["step"] = pr["step"].astype("int64")
        fl["proof_id"], pr["proof_id"] = fl["proof_id"].astype(str), pr["proof_id"].astype(str)
    else:
        fl = pd.read_csv(folder / "free_labels.csv", dtype=str, keep_default_na=False)
        pr = pd.read_csv(folder / "premises.csv", usecols=["proof_id", "step", "premise_paths"], dtype=str,
                         keep_default_na=False)
    lab = fl.merge(pr, on=["proof_id", "step"], how="left")
    lab["step"] = lab["step"].astype("int64")
    lab = lab.sort_values(["proof_id", "step"], kind="stable").reset_index(drop=True)
    paths = lab["premise_paths"].fillna("").map(lambda s: [p for p in s.split(";") if p])
    uniq = {p for ps in paths for p in ps}
    check = {}
    for col, m in maps.items():
        area = {p: m.area(p) for p in uniq}
        per = [[area[p] for p in ps if area[p] is not None] for ps in paths]
        maj = [majority(a) for a in per]
        lab[col] = lab[CSV_LABELS[col]].fillna("").astype(str)
        lab["disagree" if col == "premise" else "disagree_own"] = [_disagree(a, m_) for a, m_ in zip(per, maj)]
        check[col] = float(np.mean([(m_ or "") != y for m_, y in zip(maj, lab[col])]))
    return lab[["proof_id", "step", "premise", "premise_own", "disagree", "disagree_own", "file_area"]], check


def read_states(folder: Path, proofs: set[str] | None = None, chunksize: int = 20000) -> pd.DataFrame:
    """``proof_id, step, state_before`` from ``steps_full-*.csv`` (only ``proofs`` when given), in chunks
    (or from ``steps.parquet``)."""
    if _parquet_layout(folder):
        d = pd.read_parquet(folder / "steps.parquet", columns=["proof_id", "step", "state_before"])
        d["proof_id"] = d["proof_id"].astype(str)
        d["state_before"] = d["state_before"].fillna("").astype(str)
        if proofs is not None:
            d = d[d["proof_id"].isin(proofs)]
        d["step"] = d["step"].astype("int64")
        return d.drop_duplicates(["proof_id", "step"])
    frames = []
    for f in sorted(folder.glob("steps_full-*.csv")):
        for ch in pd.read_csv(f, usecols=["proof_id", "step", "state_before"], dtype={"proof_id": str},
                              keep_default_na=False, chunksize=chunksize):
            if proofs is not None:
                ch = ch[ch["proof_id"].isin(proofs)]
            frames.append(ch)
    d = pd.concat(frames, ignore_index=True)
    d["step"] = d["step"].astype("int64")
    return d.drop_duplicates(["proof_id", "step"])


def full_tactics(folder: Path, steps: pd.DataFrame) -> pd.Series:
    """``steps``' tactic text, untruncated where the CSV export has it: ``steps_compact.csv`` cuts tactics at
    300 characters, ``steps_full-*.csv`` does not (long nested parents are exactly the cut ones)."""
    files = [] if _parquet_layout(folder) else sorted(folder.glob("steps_full-*.csv"))
    if not files:
        return steps["tactic"]
    frames = [ch for f in files for ch in pd.read_csv(f, usecols=["proof_id", "step", "tactic"], dtype={
        "proof_id": str, "tactic": str}, keep_default_na=False, chunksize=50000)]
    t = pd.concat(frames, ignore_index=True).drop_duplicates(["proof_id", "step"])
    t["step"] = t["step"].astype("int64")
    m = steps[["proof_id", "step"]].merge(t, on=["proof_id", "step"], how="left")
    return pd.Series(np.where(m["tactic"].isna(), steps["tactic"].to_numpy(), m["tactic"].to_numpy()),
                     index=steps.index)


def containers(steps: pd.DataFrame) -> np.ndarray:
    """Nested-parent steps: `case_study.nested_parents` (the one shared heuristic; kept here by its old name).
    ``--denest`` drops them to show how much of the adjacency coherence this nesting makes."""
    return cs.nested_parents(steps)


# --------------------------------------------------------------------------- within-proof matched ratio


def rho_wp(steps: pd.DataFrame, labels: pd.Series, *, n_boot: int = 1000, seed: int = 0,
           max_proofs: int | None = None, cells: tuple[str, ...] = ("headline", "all3"), log=print) -> dict | None:
    """`confound.matched_ratio` on one label column (``steps`` with ``state_before``, (proof, step) order;
    ``labels`` aligned, ``""``/NaN = unlabelled): the within-proof matched ratio in the headline cosine cells
    and in ``all3`` (cosine cells x goal-target Jaccard bins), with a proof bootstrap. ``max_proofs``
    keeps a random subset of the proofs with 2+ labelled steps (fixed ``seed``)."""
    from .confound import Pairs, build_matrices, matched_ratio, strip
    from .context_free import proof_bootstrap

    lab = pd.Series(labels.to_numpy(object)).replace("", None)
    ok = lab.notna().to_numpy()
    nlab = pd.Series(ok).groupby(steps["proof_id"].to_numpy()).sum()
    keep_ids = nlab.index[nlab >= 2]
    info = {"proofs_2plus": int(len(keep_ids)), "subsampled": False}
    if max_proofs and len(keep_ids) > max_proofs:
        rng = np.random.default_rng(seed)
        keep_ids = pd.Index(rng.choice(np.asarray(keep_ids), max_proofs, replace=False))
        info["subsampled"] = True
    if not len(keep_ids):
        return None   # no proof with two labelled steps: nothing to match
    m = steps["proof_id"].isin(set(keep_ids)).to_numpy()
    st = steps[m].reset_index(drop=True)
    y = lab[m].to_numpy(object)
    M = build_matrices(st, log)
    pr = Pairs(st, y, M)
    W = proof_bootstrap(pr.P, n_boot, seed)
    out = {**info, "steps": int(len(st)), "proofs": int(pr.P), "pairs": int(len(pr.lag)), "n_boot": n_boot}
    for c in cells:
        r = strip(matched_ratio(pr.switch, pr.lag, pr.cells(c), pr.proof, pr.P, W=W))
        out[c] = {k: r[k] for k in ("ratio_wp", "ratio_wp_ci", "ratio_pooled", "n_adjacent_matched", "coverage",
                                    "n_proofs_matched", "adjacent_rate", "far_rate_matched", "mh_z",
                                    "mh_p_one_sided") if k in r}
    return out


# --------------------------------------------------------------------------- comparison


def ratio_ci(proofs: pd.DataFrame, n_boot: int = 2000, seed: int = 0, sr: str = "switch_rate",
             sh: str = "shuffle_switch_rate") -> list[float]:
    """95% bootstrap interval over proofs of mean switch rate / mean shuffle switch rate."""
    a, b = proofs[sr].to_numpy(float), proofs[sh].to_numpy(float)
    if len(a) < 2:
        return [float("nan"), float("nan")]
    rng = np.random.default_rng(seed)
    r = np.empty(n_boot)
    for k in range(0, n_boot, 200):
        idx = rng.integers(0, len(a), (min(200, n_boot - k), len(a)))
        r[k:k + len(idx)] = a[idx].mean(1) / b[idx].mean(1)
    return [float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))]


def authorship(cfg_path: str | Path | None = None) -> dict[str, str]:
    from .ai_human import load_config, project_group
    g = project_group(load_config(cfg_path))
    g.setdefault("mathlib", "human")
    return g


def combine(human_dir: Path, ai_dirs: dict[str, tuple[str, str, Path]], *, groups: dict[str, str], n_boot: int = 2000,
            seed: int = 0, proxy_proofs: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One comparison table (case x label source) and one by-length table over the source-proxy cases in
    ``human_dir`` (its ``summary.json``), the exact cases in ``ai_dirs`` (key -> (case, extraction, folder with
    ``report.json``)) and, from
    ``proxy_proofs``, any extra source-proxy cases (``ai_human``'s per-proof table, AI cases' proxy rows)."""
    hs = Path(human_dir) / "summary.json" if human_dir else None
    summary = json.loads(hs.read_text()) if hs and hs.exists() else {}
    rows = []
    for nm, rep in summary.items():
        for src, res in rep["sources"].items():
            rows.append({"case": nm, "extraction": "source_proxy", "labels": src, **sc._flat(res),
                         "_proofs": human_dir / nm / f"proofs_{src}.csv"})
    for nm, ex, d in ai_dirs.values():
        rep = json.loads((d / "report.json").read_text())
        for src, res in rep["sources"].items():
            rows.append({"case": nm, "extraction": ex, "labels": src, **sc._flat(res),
                         "_proofs": d / f"proofs_{src}.csv"})
    for i, r in enumerate(rows):
        p = r.pop("_proofs")
        r["switch_ratio_shuffle_ci95"] = ratio_ci(pd.read_csv(p), n_boot, seed + i) if p.exists() else None
    extra = None
    if proxy_proofs and Path(proxy_proofs).exists():
        extra = pd.read_csv(proxy_proofs)
        extra = extra[(extra["source"] == "premise_proxy") & ~extra["case"].isin(summary)]
        for i, (nm, g) in enumerate(extra.groupby("case", sort=False)):
            rows.append({"case": nm, "extraction": "source_proxy", "labels": "premise", "stratum": "all",
                         "n_proofs": len(g), "n_steps": int(g["length"].sum()),
                         "has_switch": g["has_switch"].mean(), "switch_rate": g["switch_rate"].mean(),
                         "switch_rate_shuffle": g["shuffle"].mean(),
                         "switch_ratio_shuffle": g["switch_rate"].mean() / g["shuffle"].mean(),
                         "switch_ratio_shuffle_ci95": ratio_ci(g, n_boot, seed + 500 + i, sh="shuffle"),
                         "note": "from ai_human proofs.csv.gz (exact shuffle expectation, no Markov/noise nulls)"})
    tab = pd.DataFrame(rows)
    tab.insert(1, "authorship", tab["case"].map(groups).fillna("human"))
    keep = ["case", "authorship", "extraction", "labels", "n_proofs", "n_steps", "switch_rate", "switch_rate_ci95",
            "switch_rate_shuffle", "switch_rate_shuffle_p", "switch_ratio_shuffle", "switch_ratio_shuffle_ci95",
            "switch_rate_markov", "switch_rate_markov_p", "has_switch", "mean_dwell", "mean_dwell_shuffle"]
    tab = tab[[c for c in keep if c in tab.columns] + [c for c in ("note",) if c in tab.columns]]
    for c in ("switch_rate_ci95", "switch_ratio_shuffle_ci95"):
        tab[c + "_lo"] = tab[c].map(lambda v: v[0] if isinstance(v, (list, tuple)) else np.nan)
        tab[c + "_hi"] = tab[c].map(lambda v: v[1] if isinstance(v, (list, tuple)) else np.nan)
    tab = tab.drop(columns=["switch_rate_ci95", "switch_ratio_shuffle_ci95"])
    # by length: premise labels only, like the proxy's figure
    lt = sc.length_table(human_dir or Path("."), list(summary), dirs=None).assign(extraction="source_proxy")
    for k, (nm, ex, d) in ai_dirs.items():
        lt = pd.concat([lt, sc.length_table(Path("."), [k], dirs={k: d}).assign(case=nm, extraction=ex)],
                       ignore_index=True)
    if extra is not None and len(extra):
        er = []
        for (nm, lb), g in extra.groupby(["case", "length_bin"]):
            er.append({"case": nm, "length_bin": lb, "n_proofs": len(g), "switch_rate": g["switch_rate"].mean(),
                       "shuffle": g["shuffle"].mean(), "n_areas": np.nan, "extraction": "source_proxy"})
        lt = pd.concat([lt, pd.DataFrame(er)], ignore_index=True)
    if lt.empty:
        lt = pd.DataFrame(columns=["case", "length_bin", "n_proofs", "switch_rate", "shuffle", "n_areas", "extraction"])
    lt.insert(1, "authorship", lt["case"].map(groups).fillna("human"))
    lt["ratio"] = lt["switch_rate"] / lt["shuffle"]
    lt["_o"] = lt["length_bin"].map({b: i for i, b in enumerate(BIN_ORDER)})
    lt = lt.sort_values(["extraction", "case", "_o"]).drop(columns="_o").reset_index(drop=True)
    return tab, lt


def group_test(ai_dirs: dict[str, tuple[str, str, Path]], human_dir: Path | None, groups: dict[str, str], cfg_path=None,
               *, n_boot: int = 2000, n_perm: int = 2000, seed: int = 0, labels: str = "premise") -> dict | None:
    """`ai_human.group_comparison` (two-level bootstrap, length adjustment, TOST, project permutation) on the
    ``labels`` proofs (``premise``, or ``judge`` with ``--judge``) of the exact cases in ``ai_dirs``. When they include human-written cases the test uses
    them alone (like for like, ``basis = exact``); otherwise the exact AI cases are compared with the
    source-proxy human cases (``basis = mixed``, a rough view; Mathlib left out, as in ``ai_human``)."""
    from .ai_human import _finish, group_comparison, load_config
    cfg = load_config(cfg_path)
    frames = []
    for nm, _, d in ai_dirs.values():
        if not (d / f"proofs_{labels}.csv").exists():
            continue
        p = pd.read_csv(d / f"proofs_{labels}.csv").rename(columns={"shuffle_switch_rate": "shuffle"})
        frames.append(_finish(p[["proof_id", "length", "switch_rate", "shuffle", "has_switch"]], nm, "mixed"))
    exact_human = any(groups.get(nm) == "human" for nm, _, _ in ai_dirs.values())
    for nm, g in ({} if exact_human or labels != "premise" or human_dir is None else groups).items():
        p = Path(human_dir) / nm / "proofs_premise.csv"
        if g == "human" and nm != "mathlib" and p.exists():
            q = pd.read_csv(p).rename(columns={"shuffle_switch_rate": "shuffle"})
            frames.append(_finish(q[["proof_id", "length", "switch_rate", "shuffle", "has_switch"]], nm, "mixed"))
    if not frames:
        return None
    d = pd.concat(frames, ignore_index=True)
    small = [c for c, n in d.groupby("case").size().items() if n < int(cfg.get("min_proofs", 30))]
    d = d[~d["case"].isin(small)]
    out = group_comparison(d, {k: v for k, v in groups.items() if k in set(d["case"])}, n_boot, n_perm,
                           float(cfg.get("equivalence_margin", 0.05)), seed)
    return {"basis": "exact" if exact_human else "mixed", "labels": labels, **out}


def mixed_tests(ai_dirs: dict[str, tuple[str, str, Path]], groups: dict[str, str], cfg_path, labels: list[str],
                *, n_boot: int = 2000, n_perm: int = 2000, seed: int = 0) -> dict[str, dict | None]:
    """The mixed-authorship cases (``groups`` value ``mixed``, e.g. RH) against the human-written and against
    the AI-written exact cases, with `group_test` on each label source and extraction. In each result the
    ``ai`` side is the mixed group, so ``ratio_difference`` reads mixed - human (``mixed_vs_human``) or
    mixed - AI (``mixed_vs_ai``). Keys: ``<extraction>:mixed_vs_<other>`` (premise labels) and
    ``<extraction>:judge:mixed_vs_<other>``; the AI - human keys are left as they are."""
    out: dict[str, dict | None] = {}
    for ex in dict.fromkeys(v[1] for v in ai_dirs.values()):
        sel = {k: v for k, v in ai_dirs.items() if v[1] == ex}
        for lab in labels:
            pre = f"{ex}:judge:" if lab == "judge" else f"{ex}:"
            for other in ("human", "ai"):
                g2 = {k: ("ai" if v == "mixed" else "human" if v == other else "other") for k, v in groups.items()}
                g = group_test(sel, None, g2, cfg_path, n_boot=n_boot, n_perm=n_perm, seed=seed, labels=lab)
                if g is not None:
                    g = {**g, "comparison": f"mixed - {other}", "mixed_projects": g.get("ai_projects"),
                         f"{other}_side_projects": g.get("human_projects")}
                out[f"{pre}mixed_vs_{other}"] = g
    return out


# --------------------------------------------------------------------------- figure


NAMES = {"mathlib": "Mathlib", "pfr": "PFR", "sphere_packing": "Sphere packing", "sphere_packing_gauss":
         "Sphere packing (Math Inc)", "pnt": "PNT+", "apap": "LeanAPAP", "sphere_eversion": "Sphere eversion",
         "carleson": "Carleson", "flt_regular": "FLT regular", "navier_stokes": "Navier–Stokes", "euler": "Euler",
         "rh": "Riemann hyp."}


def figure(tab: pd.DataFrame, lt: pd.DataFrame, rho: dict | None, stem: Path | None, check_stem: Path | None = None,
           rho_ref: dict | None = None):
    """A: switch rate / shuffle per case (premise labels, 95% CI); B: switches per move by proof length,
    observed (solid) and shuffle (dashed); C: within-proof matched ratio (premise labels) of the exact AI cases,
    with the Mathlib pilot's premise and judge values for reference. With ``stem=None`` the figure itself is
    returned unsaved (scripts/preview_figures.py); otherwise the saved paths."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from . import style
    from .figures import panel_letters

    t = tab[tab["labels"] == "premise"].copy()
    ex, ai = t["extraction"], t["authorship"] == "ai"
    t["kind"] = np.select([(ex == "exact") & ai, (ex == "exact_denested") & ai, ex == "exact", ex == "exact_denested",
                           ai, t["authorship"] == "mixed", t["case"] == "mathlib"],
                          ["ai_exact", "ai_denested", "human_exact", "human_denested", "ai_proxy", "mixed", "mathlib"],
                          "human")
    order = {"ai_exact": 0, "ai_denested": 1, "human_exact": 2, "human_denested": 3, "ai_proxy": 4, "mixed": 5,
             "human": 6, "mathlib": 7}
    # rows by kind; a "no nesting" row sits right under its exact row, labelled only "– no nesting"
    t = t.assign(_o=t["kind"].map(order).replace({1: 0, 3: 2}),
                 _d=t["kind"].isin(["ai_denested", "human_denested"]).astype(int))
    exact_ratio = t[t["kind"].isin(["ai_exact", "human_exact"])].set_index("case")["switch_ratio_shuffle"]
    t["_r"] = [exact_ratio.get(c, v) if d else v for c, v, d in zip(t["case"], t["switch_ratio_shuffle"], t["_d"])]
    t = t.sort_values(["_o", "_r", "case", "_d"])
    look = {"ai_exact": (style.HERO, "o", "AI, exact steps"),
            "ai_denested": (style.COLORS["red_dark"], "^", "AI, exact, no nesting"),
            "human_exact": (style.CONTRAST, "o", "human, exact steps"),
            "human_denested": (style.COLORS["blue_light"], "^", "human, exact, no nesting"),
            "ai_proxy": (style.COLORS["red_light"], "v", "AI, source proxy"),
            "mixed": (style.COLORS["gray"], "P", "mixed (RH), source proxy"),
            "human": (style.CONTRAST, "s", "human, source proxy"),
            "mathlib": (style.COLORS["gray_dark"], "D", "Mathlib, source proxy")}
    exact_cases = set(t.loc[t["extraction"].str.startswith("exact"), "case"])

    def row_label(case, kind):
        if kind in ("ai_denested", "human_denested"):
            return "– no nesting"
        return NAMES.get(case, case) + (" (proxy)" if case in exact_cases and kind in ("ai_proxy", "human")
                                        else "")

    with style.context():
        ncol = 3 if rho else 2
        fig, axes = plt.subplots(1, ncol, figsize=(style.TEXT_WIDTH, 0.95 + 0.155 * len(t)), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.0, 1.25, 0.75][:ncol]})
        ax = axes[0]
        for i, r in enumerate(t.itertuples(index=False)):
            c, mk, lb = look[r.kind]
            v = r.switch_ratio_shuffle
            ax.errorbar(v, i, xerr=[[v - r.switch_ratio_shuffle_ci95_lo], [r.switch_ratio_shuffle_ci95_hi - v]],
                        fmt=mk, color=c, ms=4, lw=1, capsize=0)
        ax.axvline(1.0, **style.REFERENCE_LINE)
        ax.set_yticks(range(len(t)), [row_label(c, k) for c, k in zip(t["case"], t["kind"])])
        ax.tick_params(axis="y", length=0)
        ax.invert_yaxis()
        ax.set_xlabel("Switch rate / shuffle", loc="right")
        ax = axes[1]
        lp = lt[lt["n_proofs"] >= 10].copy()
        lp["x"] = lp["length_bin"].map({b: i for i, b in enumerate(BIN_ORDER)})
        human_exact = (lp["extraction"].str.startswith("exact") & (lp["authorship"] == "human")).any()
        for (nm, ex, au), g in lp.groupby(["case", "extraction", "authorship"]):
            g = g.sort_values("x")
            if ex == "exact" and au == "ai":
                c, mk, lw, z = style.HERO, "o", 1.5, 3
            elif ex == "exact_denested" and au == "ai":
                c, mk, lw, z = style.COLORS["red_dark"], "^", 1.0, 3
            elif ex.startswith("exact"):
                c, mk, lw, z = (style.CONTRAST, "o", 1.5, 2) if ex == "exact" else (style.COLORS["blue_light"], "^", 1.0, 2)
            elif nm in ("carleson", "pnt", "sphere_packing") and not human_exact:
                c, mk, lw, z = style.CONTRAST, "s", 1.0, 2
            else:
                continue
            ax.plot(g["x"], g["switch_rate"], marker=mk, ms=3.5, lw=lw, color=c, zorder=z)
            ax.plot(g["x"], g["shuffle"], ls="--", lw=0.8, color=c, alpha=0.7, zorder=z)
        ax.set_xticks(range(len(BIN_ORDER)), BIN_ORDER)
        ax.set_xlabel("Labelled steps in proof")
        ax.set_ylabel("Switches per move")
        if rho:
            ax = axes[2]
            labels, i = [], 0
            for key, rr in rho.items():
                nm, _, ex = key.partition("~")
                e = (rr.get("premise") or {}).get("all3")
                if not e:
                    continue
                is_ai = set(t.loc[t["case"] == nm, "authorship"]) == {"ai"}
                c, mk = ((style.HERO, "o") if not ex else (style.COLORS["red_dark"], "^")) if is_ai else \
                    ((style.CONTRAST, "o") if not ex else (style.COLORS["blue_light"], "^"))
                v, (lo, hi) = e["ratio_wp"], e["ratio_wp_ci"]
                ax.errorbar(v, i, xerr=[[v - lo], [hi - v]], fmt=mk, color=c, ms=4, lw=1)
                labels.append("– no nesting" if ex else NAMES.get(nm, nm))
                i += 1
            for lb, (v, c, mk) in (rho_ref or {}).items():
                ax.errorbar(v[0], i, xerr=[[v[0] - v[1]], [v[2] - v[0]]], fmt=mk, color=c, ms=4, lw=1)
                labels.append(lb)
                i += 1
            ax.axvline(1.0, **style.REFERENCE_LINE)
            ax.set_yticks(range(len(labels)), labels)
            ax.tick_params(axis="y", length=0)
            ax.invert_yaxis()
            ax.set_xlabel(r"$\rho_{\mathrm{wp}}$, goal-matched", loc="right")
        # one legend for the figure: the kinds of rows (A, and the same marks in B and C) and B's shuffle lines
        kinds = [k for k in look if k in set(t["kind"])]
        hs = [plt.Line2D([], [], ls="", marker=look[k][1], ms=4, color=look[k][0], label=look[k][2]) for k in kinds]
        hs.append(plt.Line2D([], [], ls="--", lw=0.8, color=style.COLORS["gray"], label="shuffle (B)"))
        fig.legend(handles=hs, loc="outside lower center", ncols=3, frameon=False, handletextpad=0.3,
                   columnspacing=1.2)
        panel_letters(fig, axes)
        if stem is None:
            return fig
        paths = style.save(fig, stem)
        if check_stem:
            style.check(fig, check_stem)
        plt.close(fig)
    return paths


def synthetic(seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Made-up inputs in the shape `figure` reads, for the figure preview (no real numbers)."""
    rng = np.random.default_rng(seed)
    rows = []
    for case, au, ex, v in [("navier_stokes", "ai", "exact", 0.89), ("navier_stokes", "ai", "exact_denested", 0.95),
                            ("euler", "ai", "exact", 0.91), ("euler", "ai", "exact_denested", 0.95),
                            ("carleson", "human", "source_proxy", 0.94), ("pnt", "human", "source_proxy", 0.96),
                            ("rh", "mixed", "source_proxy", 0.97), ("mathlib", "human", "source_proxy", 0.98)]:
        v = v + rng.normal(0, 0.005)
        rows.append({"labels": "premise", "case": case, "authorship": au, "extraction": ex, "switch_ratio_shuffle": v,
                     "switch_ratio_shuffle_ci95_lo": v - 0.01, "switch_ratio_shuffle_ci95_hi": v + 0.01})
    tab = pd.DataFrame(rows)
    lt = pd.DataFrame([{"case": r["case"], "authorship": r["authorship"], "extraction": r["extraction"],
                        "length_bin": b, "n_proofs": 50, "shuffle": 0.5 + 0.03 * i,
                        "switch_rate": (0.5 + 0.03 * i) * r["switch_ratio_shuffle"]}
                       for r in rows for i, b in enumerate(BIN_ORDER)])
    rho = {f"{c}~{ex}": {"premise": {"all3": {"ratio_wp": v, "ratio_wp_ci": [v - 0.02, v + 0.02]}}}
           for c, ex, v in [("navier_stokes", "exact", 0.79), ("navier_stokes", "exact_denested", 0.90),
                            ("euler", "exact", 0.83), ("euler", "exact_denested", 0.95)]}
    return tab, lt, rho


# --------------------------------------------------------------------------- CLI


def _parse_case(spec: str) -> tuple[Path, str | None]:
    if "=" in spec:
        a, b = spec.split("=", 1)
        return Path(a), b
    return Path(spec), None


def rho_reference(path: str | Path | None) -> dict | None:
    """The Mathlib pilot's goal-matched ratios (`confound` summary.json): premise labels on all LeanDojo
    proofs and the judge consensus, ``all3`` cells, as reference rows for panel C."""
    if not path or not Path(path).exists():
        return None
    from . import style
    m = json.loads(Path(path).read_text())["matched"]
    return {lb: ((m[k]["ratio_wp"], *m[k]["ratio_wp_ci"]), c, mk)
            for k, lb, c, mk in (("premise_leandojo@all3", "Mathlib premise", style.COLORS["gray_dark"], "D"),
                                 ("consensus@all3", "Mathlib judges", style.CONTRAST, "s")) if k in m}


def redraw(out: str | Path, stem: str | Path, check: str | Path | None = None, rho_ref=None) -> list[Path]:
    """The figure again from a finished run's ``comparison.csv``, ``by_length.csv`` and ``ai_cases.json``."""
    out = Path(out)
    rho = json.loads((out / "ai_cases.json").read_text()).get("rho_wp") or None
    return figure(pd.read_csv(out / "comparison.csv"), pd.read_csv(out / "by_length.csv"), rho, Path(stem),
                  Path(check) if check else None, rho_reference(rho_ref))


def judge_labels(paths: list[str | Path], judge: str | None = None) -> tuple[pd.DataFrame, str]:
    """Step-level judge areas (``proof_id, step, judge``) from one or more labels tables (e.g. the NIM judge's
    AI-side and human-side runs), one judge (`bridges.judge_areas`: ``judge`` when given, else the only one)."""
    from .bridges import judge_areas
    from .judge import _read_table
    lab = pd.concat([_read_table(str(p)) for p in paths], ignore_index=True)
    names = list(dict.fromkeys(lab.loc[lab["step"].astype(int) >= 0, "judge"].astype(str)))
    if judge is None and len(names) > 1:
        raise SystemExit(f"--judge labels hold several judges ({', '.join(names)}); name one with --judge-name")
    a, used = judge_areas(lab, judge)
    a = a.assign(proof_id=a["proof_id"].astype(str), step=a["step"].astype("int64"))
    return a.rename(columns={"area": "judge"})[["proof_id", "step", "judge"]], used


def run(args) -> int:
    work = Path(args.work)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    groups = authorship(args.groups)
    amap = AreaMap.load(args.map)
    ai_dirs, checks, rho, meta = {}, {}, {}, {}
    jl, judge_used = (judge_labels(args.judge, args.judge_name) if getattr(args, "judge", None) else (None, None))
    label_cols = list(CSV_LABELS) + (["judge"] if jl is not None else [])
    for spec in args.case:
        folder, cfgp = _parse_case(spec)
        cfg = case_config(folder, cfgp)
        nm = cfg["name"]
        steps = read_steps(folder, nm)
        lab, chk = read_labels(folder, cfg, amap)
        assert len(lab) == len(steps) and (lab["proof_id"].to_numpy() == steps["proof_id"].to_numpy()).all()
        checks[nm] = chk
        print(f"{nm}: {steps['proof_id'].nunique()} proofs, {len(steps)} steps; relabel mismatch {chk}", flush=True)
        if jl is not None:
            lab = lab.merge(jl, on=["proof_id", "step"], how="left")
            lab["judge"] = lab["judge"].fillna("").astype(str)
            print(f"  judge labels ({judge_used}): {int((lab['judge'] != '').sum())} steps in "
                  f"{lab.loc[lab['judge'] != '', 'proof_id'].nunique()} proofs", flush=True)
        from .pfr import switch_stats
        meta[nm] = {c: switch_stats(lab.assign(**{c: lab[c].replace("", None)}), c) for c in label_cols}
        variants = [("exact", np.ones(len(steps), bool))]
        cont = containers(steps.assign(tactic=full_tactics(folder, steps)))
        meta[nm]["nested_parent_share"] = float(cont.mean()) if len(cont) else 0.0
        if jl is not None:
            meta[nm]["judge_labelled_nested_parents"] = int((cont & (lab["judge"] != "").to_numpy()).sum())
        if args.denest:
            meta[nm]["containers_dropped"] = int(cont.sum())
            variants.append(("exact_denested", ~cont))
        full = None
        if args.rho:
            ids = set()
            for c in label_cols:
                ids |= set(lab.loc[lab[c] != "", "proof_id"])
            stt = read_states(folder, ids)
            full = steps.drop(columns="state_before").merge(stt, on=["proof_id", "step"], how="left")
            full["state_before"] = full["state_before"].fillna("")
            del stt
        for ex, keep in variants:
            key = nm if ex == "exact" else f"{nm}~{ex}"
            sc.analyse_case(nm, steps[keep].reset_index(drop=True),
                            lab[keep].drop(columns="file_area").reset_index(drop=True), n_perm=args.n_perm,
                            n_boot=args.n_boot, seed=args.seed, out=work / key)
            ai_dirs[key] = (nm, ex, work / key)
            if full is not None:
                rho[key] = {}
                for col in label_cols:
                    if not (lab.loc[keep, col] != "").any():   # e.g. judge labels for a case the judge never saw
                        print(f"  {key} rho_wp {col}: no labelled steps; skipped", flush=True)
                        continue
                    r = rho_wp(full[keep].reset_index(drop=True), lab.loc[keep, col].reset_index(drop=True),
                               n_boot=args.rho_boot, seed=args.seed, max_proofs=args.rho_max_proofs)
                    if r is None:
                        print(f"  {key} rho_wp {col}: no proof with two labelled steps; skipped", flush=True)
                        continue
                    rho[key][col] = r
                    print(f"  {key} rho_wp {col}: {rho[key][col]['headline']['ratio_wp']:.3f} (headline) "
                          f"{rho[key][col]['all3']['ratio_wp']:.3f} (all3) on {rho[key][col]['proofs']} proofs",
                          flush=True)
        del full
    human = Path(args.human) if args.human else None
    if human is not None and not (human / "summary.json").exists():
        print(f"no source-proxy run at {human} (summary.json); exact cases only", flush=True)
        human = None
    tab, lt = combine(human, ai_dirs, groups=groups, n_boot=args.n_boot, seed=args.seed,
                      proxy_proofs=args.proxy_proofs)
    if rho:
        def get(r, c):
            key = r.case if r.extraction == "exact" else f"{r.case}~{r.extraction}"
            return rho.get(key, {}).get(r.labels, {}).get(c, {})
        for c in ("headline", "all3"):
            tab[f"rho_wp_{c}"] = [get(r, c).get("ratio_wp", np.nan) for r in tab.itertuples()]
            for k, s in ((0, "lo"), (1, "hi")):
                tab[f"rho_wp_{c}_{s}"] = [(get(r, c).get("ratio_wp_ci") or [np.nan, np.nan])[k]
                                         for r in tab.itertuples()]
    tab.to_csv(out / "comparison.csv", index=False, float_format="%.5g")
    lt.to_csv(out / "by_length.csv", index=False, float_format="%.5g")
    gt = {ex: group_test({k: v for k, v in ai_dirs.items() if v[1] == ex}, human, groups, args.groups,
                         n_boot=args.n_boot, n_perm=args.n_perm, seed=args.seed)
          for ex in dict.fromkeys(v[1] for v in ai_dirs.values())}
    if jl is not None:   # judge labels: exact cases only (the proxy has none), like for like when both sides are in
        for ex in dict.fromkeys(v[1] for v in ai_dirs.values()):
            gt[f"{ex}:judge"] = group_test({k: v for k, v in ai_dirs.items() if v[1] == ex}, None, groups,
                                           args.groups, n_boot=args.n_boot, n_perm=args.n_perm, seed=args.seed,
                                           labels="judge")
    mixed = [nm for nm, _, _ in ai_dirs.values() if groups.get(nm) == "mixed"]
    if mixed:   # the third group (configs/ai_human.yaml `mixed`, e.g. RH) against each of the other two
        gt.update(mixed_tests(ai_dirs, groups, args.groups, ["premise"] + (["judge"] if jl is not None else []),
                              n_boot=args.n_boot, n_perm=args.n_perm, seed=args.seed))
    res = {"relabel_mismatch": checks, "exact_pooled_switches": meta, "rho_wp": rho, "group_test": gt,
           "judge": judge_used, "judge_labels": [str(p) for p in (getattr(args, "judge", None) or [])],
           "settings": {"n_perm": args.n_perm, "n_boot": args.n_boot, "seed": args.seed, "denest": args.denest,
                        "rho_boot": args.rho_boot, "rho_max_proofs": args.rho_max_proofs}}
    (out / "ai_cases.json").write_text(json.dumps(res, indent=1, default=sc.sw._jsonable))
    if jl is not None:
        (out / "REPORT.md").write_text(judge_report(tab, res, groups))
    if args.figure:
        figure(tab, lt, rho or None, Path(args.figure), Path(args.check) if args.check else None,
               rho_reference(args.rho_ref))
    print(tab[["case", "authorship", "extraction", "labels", "n_proofs", "switch_rate", "switch_rate_shuffle",
               "switch_ratio_shuffle"]].to_string(index=False))
    return 0


def case_steps(folder: Path, min_steps: int = 2) -> pd.DataFrame:
    """The full steps table (goal states included) of one case, from the CSV export (``steps_full-*.csv``)
    or a `case_study convert` folder (``steps.parquet``), with the ``nested_parent`` flag
    (`case_study.nested_parents`; every row kept); proofs with fewer than ``min_steps`` steps left out."""
    if _parquet_layout(folder):
        st = pd.read_parquet(folder / "steps.parquet")
        for c in ("theorem", "file_path", "tactic", "state_before", "state_after"):
            st[c] = st[c].fillna("").astype(str)
        st["proof_id"] = st["proof_id"].astype(str)
    else:
        frames = [pd.read_csv(f, dtype={"proof_id": str, "theorem": str, "file_path": str, "tactic": str},
                              keep_default_na=False) for f in sorted(folder.glob("steps_full-*.csv"))]
        if not frames:
            raise SystemExit(f"no steps_full-*.csv or steps.parquet in {folder}")
        st = pd.concat(frames, ignore_index=True)
    st["step"] = st["step"].astype("int64")
    st["true_area"] = None
    n = st.groupby("proof_id")["step"].transform("size")
    st = st[n >= min_steps][STEP_COLUMNS].sort_values(["proof_id", "step"], kind="stable").reset_index(drop=True)
    return cs.with_nested_flag(st)


def judge_sample(steps: pd.DataFrame, cases_root: Path, *, n_steps: int = 20000, seed: int = 0,
                 config: str | Path | None = None) -> dict[str, int]:
    """The NIM judges' AI-case sample (``scripts/nim_cases.sh``: ``--stratify-by source --sample-steps
    20000 --seed 0`` on the pooled AI steps table, nested parents skipped), written per case to
    ``<cases_root>/<case>/judge_sample/steps.parquet`` for the Claude judges, so Claude labels the same
    proofs. Returns proofs per case."""
    from . import judge as J, ollama_judge as oj

    cfg = J.load_config(config or J.DEFAULT_CONFIG)
    kept, _ = cs.skip_flagged(steps, False)
    kept = kept.assign(proof_id=kept["proof_id"].astype(str))
    ids = {p.proof_id for p in oj.plan_sample(kept, cfg, None, "source", n_steps, seed)}
    st = steps.assign(proof_id=steps["proof_id"].astype(str))
    st = st[st["proof_id"].isin(ids)]
    out = {}
    for case, g in st.groupby("source"):
        d = Path(cases_root) / str(case) / "judge_sample"
        d.mkdir(parents=True, exist_ok=True)
        g.reset_index(drop=True).to_parquet(d / "steps.parquet", index=False)
        out[str(case)] = int(g["proof_id"].nunique())
    return out


def export_steps(folder: Path | list[Path], out: Path, name: str | None = None, min_steps: int = 2) -> pd.DataFrame:
    """`case_steps` of one or more cases as one parquet, for the judges (``markov-lean nim-judge label
    --steps``, which skips the flagged nested parents by default). Proof ids carry the case name, so cases
    can share one table (stratify the judge sample with ``--stratify-by source``)."""
    folders = [folder] if isinstance(folder, (str, Path)) else list(folder)
    st = pd.concat([case_steps(Path(f), min_steps) for f in folders], ignore_index=True)
    if st["proof_id"].duplicated().any() and st.groupby("proof_id")["source"].nunique().max() > 1:
        raise SystemExit("two cases share proof ids; export them separately")
    out.parent.mkdir(parents=True, exist_ok=True)
    st.to_parquet(out, index=False)
    return st


def _fmt(v, d=3) -> str:
    return "–" if v is None or (isinstance(v, float) and not np.isfinite(v)) else f"{v:.{d}f}"


def judge_report(tab: pd.DataFrame, res: dict, groups: dict[str, str]) -> str:
    """REPORT.md of a run with ``--judge``: judge-label rows per case (raw exact steps and, with ``--denest``,
    without nested parents), rho_wp, and the AI - human group test on judge labels."""
    t = tab[tab["labels"].isin(["judge", "premise"]) & tab["extraction"].str.startswith("exact")]
    lines = [f"# AI-written against human-written exact cases, judge labels ({res.get('judge')})", "",
             "`python -m markov_lean.ai_cases run --judge ...` (scripts/nim_cases.sh). Every case below is an "
             "exact extraction (same extractor on both sides); judge labels come from one pinned model on a "
             "stratified sample whose nested-parent steps were skipped before judging, so the judge rows are "
             "de-nested by construction (raw and no-nesting judge rows differ only in which premise-free steps "
             "sit between labelled ones). Premise rows are given for reference.", "",
             "| case | authorship | steps | labels | proofs | labelled steps | switch rate | shuffle | ratio [95% CI] "
             "| shuffle p | rho_wp all3 [95% CI] |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    rho = res.get("rho_wp") or {}
    for r in t.itertuples():
        key = r.case if r.extraction == "exact" else f"{r.case}~{r.extraction}"
        rw = (rho.get(key, {}).get(r.labels) or {}).get("all3") or {}
        ci = rw.get("ratio_wp_ci") or [None, None]
        rws = f"{_fmt(rw.get('ratio_wp'))} [{_fmt(ci[0])}, {_fmt(ci[1])}]" if rw else "–"
        lines.append(f"| {NAMES.get(r.case, r.case)} | {r.authorship} | "
                     f"{'exact, no nesting' if r.extraction == 'exact_denested' else 'exact'} | {r.labels} | "
                     f"{int(r.n_proofs):,} | {int(r.n_steps):,} | {_fmt(r.switch_rate)} | {_fmt(r.switch_rate_shuffle)} | "
                     f"{_fmt(r.switch_ratio_shuffle)} [{_fmt(getattr(r, 'switch_ratio_shuffle_ci95_lo', None))}, "
                     f"{_fmt(getattr(r, 'switch_ratio_shuffle_ci95_hi', None))}] | "
                     f"{_fmt(getattr(r, 'switch_rate_shuffle_p', None))} | {rws} |")
    lines += ["", "## AI - human on judge labels", ""]
    for k, g in (res.get("group_test") or {}).items():
        if not k.endswith(":judge"):
            continue
        if not g or g.get("status") == "pending" or "ai_projects" not in (g or {}):
            lines.append(f"- {k}: not enough projects ({(g or {}).get('reason', 'no judge-labelled proofs')})")
            continue
        parts = []
        for adj in ("plain", "length_adjusted"):
            e = g.get(adj)
            if e:
                parts.append(f"{adj.replace('_', '-')} AI - human ratio difference {e['ratio_difference']:+.3f} "
                             f"[{e['ratio_difference_ci95'][0]:+.3f}, {e['ratio_difference_ci95'][1]:+.3f}]"
                             + (", equivalent within the margin" if e.get("equivalent_within_margin") else ""))
        pp = (g.get("project_permutation") or {}).get("p_two_sided")
        lines.append(f"- {k} ({g.get('basis')}): AI {', '.join(g['ai_projects'])} against human "
                     f"{', '.join(g['human_projects'])}; " + "; ".join(parts)
                     + (f"; project-permutation p = {pp:.3g}" if pp is not None else ""))
    mx = {k: g for k, g in (res.get("group_test") or {}).items() if ":judge:mixed_vs_" in k}
    if mx:
        lines += ["", "## Mixed authorship (RH) against human and AI on judge labels", "",
                  "The mixed group is one project, so its bootstrap is over proofs only."]
        for k, g in mx.items():
            if not g or g.get("status") == "pending" or "ai_projects" not in g:
                lines.append(f"- {k}: not enough projects ({(g or {}).get('reason', 'no judge-labelled proofs')})")
                continue
            other = g.get("comparison", "mixed - ?").split(" - ")[-1]
            parts = []
            for adj in ("plain", "length_adjusted"):
                e = g.get(adj)
                if e:
                    parts.append(f"{adj.replace('_', '-')} mixed - {other} ratio difference "
                                 f"{e['ratio_difference']:+.3f} [{e['ratio_difference_ci95'][0]:+.3f}, "
                                 f"{e['ratio_difference_ci95'][1]:+.3f}] (mixed {e['ai']['ratio']:.3f}, "
                                 f"{other} {e['human']['ratio']:.3f})"
                                 + (", equivalent within the margin" if e.get("equivalent_within_margin") else ""))
            lines.append(f"- {k}: mixed {', '.join(g['ai_projects'])} against {other} "
                         f"{', '.join(g['human_projects'])}; " + "; ".join(parts))
    meta = res.get("exact_pooled_switches") or {}
    lines += ["", "## Nesting", ""]
    for nm, m in meta.items():
        lines.append(f"- {NAMES.get(nm, nm)}: nested parents {m.get('nested_parent_share', 0):.1%} of steps; "
                     f"judge-labelled parents {m.get('judge_labelled_nested_parents', 0)} (0 when the judge "
                     "sample skipped them)")
    lines += ["", "Bounds: AI side = one repository, one authoring system, one field (PDE); the human cases are "
              "other fields, so topic and authorship stay confounded. One judge model; the Claude case judges "
              "are a different labeller and are not mixed in.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.ai_cases", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="switch test on exactly extracted CSV cases, compared with the proxy cases")
    r.add_argument("--case", action="append", required=True, metavar="CSV_DIR[=CONFIG]")
    r.add_argument("--human", help="source_cases run output (summary.json, <case>/proofs_*.csv); "
                                   "without it (or when missing) only the exact cases are compared")
    r.add_argument("--work", required=True, help="per-case outputs (steps/labels parquet, report.json, proofs csv)")
    r.add_argument("--out", required=True, help="comparison.csv, by_length.csv, ai_cases.json")
    r.add_argument("--proxy-proofs", help="ai_human proofs.csv.gz: proxy rows for cases not in --human")
    r.add_argument("--groups", help="authorship config (default configs/ai_human.yaml)")
    r.add_argument("--map", help="Mathlib folder-to-MSC table (default configs/premise_msc.yaml)")
    r.add_argument("--n-perm", type=int, default=1000)
    r.add_argument("--n-boot", type=int, default=2000)
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--denest", action="store_true", help="also each case without nested-parent steps (`containers`)")
    r.add_argument("--rho", action="store_true", help="also the within-proof matched ratio (needs steps_full)")
    r.add_argument("--judge", action="append", metavar="LABELS",
                   help="judge labels.parquet (repeat, e.g. the AI and the human run of one NIM model): adds a "
                        "'judge' label source to every case, the group test on it and REPORT.md")
    r.add_argument("--judge-name", help="which judge in --judge (default: the only one)")
    r.add_argument("--rho-boot", type=int, default=1000)
    r.add_argument("--rho-max-proofs", type=int, default=None)
    r.add_argument("--rho-ref", help="confound summary.json for the Mathlib reference rows of panel C")
    r.add_argument("--figure", help="figure stem (PDF + PNG), e.g. paper/figures/ai_vs_human")
    r.add_argument("--check", help="stem for grayscale/deuteranopia previews")
    e = sub.add_parser("steps", help="write cases' full steps tables (goal states, nested_parent flag) as one parquet")
    e.add_argument("--case", required=True, action="append", metavar="DIR",
                   help="CSV export folder or case_study convert folder; repeat to combine cases")
    e.add_argument("--out", required=True)
    e.add_argument("--min-steps", type=int, default=2)
    js = sub.add_parser("judge-sample", help="write the NIM judges' AI-case sample per case for the Claude judges "
                                             "(<cases>/<case>/judge_sample/steps.parquet); local, no key")
    js.add_argument("--steps", required=True, help="pooled AI steps table (data/cases/nim/ai_steps.parquet)")
    js.add_argument("--cases", default="results/cases")
    js.add_argument("--sample-steps", type=int, default=20000)
    js.add_argument("--seed", type=int, default=0)
    f = sub.add_parser("figure", help="redraw the figure from a finished run's --out folder")
    f.add_argument("--out", required=True)
    f.add_argument("--figure", required=True)
    f.add_argument("--check")
    f.add_argument("--rho-ref")
    args = ap.parse_args(argv)
    if args.cmd == "figure":
        redraw(args.out, args.figure, args.check, args.rho_ref)
        return 0
    if args.cmd == "steps":
        st = export_steps([Path(c) for c in args.case], Path(args.out), min_steps=args.min_steps)
        print(f"{st['proof_id'].nunique()} proofs, {len(st)} steps ({st[cs.NESTED].mean():.1%} flagged "
              f"{cs.NESTED}, kept) -> {args.out}")
        return 0
    if args.cmd == "judge-sample":
        got = judge_sample(pd.read_parquet(args.steps), Path(args.cases), n_steps=args.sample_steps, seed=args.seed)
        for case, n in got.items():
            print(f"{case}: {n} proofs -> {Path(args.cases) / case / 'judge_sample' / 'steps.parquet'}")
        return 0
    return run(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
