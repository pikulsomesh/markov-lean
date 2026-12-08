"""AI-written against human-written Lean projects: is area coherence a property of the mathematics or of the author?

``python -m markov_lean.ai_human`` compares the area-switching statistics of projects grouped by who wrote
the Lean (``configs/ai_human.yaml``): AI-written (OpenAI's Navier–Stokes and Euler blowup proofs, Math Inc's
sphere-packing completion), human-written (PFR, PNT+, Carleson, the human sphere-packing project, FLT
regular, sphere eversion, LeanAPAP), and mixed (the Riemann hypothesis edition: written by Alpöge with
Claude, then rewritten), reported on its own.

**Inputs, per project and label source** (whatever is on disk; a missing one is listed, not an error):

| source | file | per-proof statistics |
|---|---|---|
| ``judge`` | ``<cases>/<name>/switches/proofs.csv`` (``source == judge``; PFR: ``results/pfr/switches``) | from ``markov-lean switches`` (``scripts/after_case_judges.sh``) |
| ``premise`` | ``<cases>/<name>/free_labels.parquet`` or ``<cases>/<name>/csv/free_labels.csv`` (``premise_area``), exact extraction | computed here |
| ``premise_proxy`` | ``<cases>/source/<name>/proofs_premise.csv`` (``python -m markov_lean.source_cases``) | from the source proxy |

Every per-proof row has the proof's labelled length, its switch rate (switches per move between
consecutive labelled steps), the mean switch rate under a within-proof shuffle of its own labels
(``premise``: the exact expectation ``1 - sum_k c_k (c_k - 1) / (n (n - 1))``), ``excess`` (rate minus
shuffle) and ``has_switch``. Proofs need at least two labelled steps.

**Statistics.** Per project: proofs, switch rate, shuffle, the ratio of their means (below 1 = ordered),
mean excess and the share of proofs with a switch, with 95% bootstrap intervals over proofs. Per label
source, AI against human with every project weighted equally:

* the difference in ratio and in excess (AI minus human), with a **two-level bootstrap** (projects within
  each group, then proofs within each project) — the primary interval;
* the same after **length adjustment**: each project's proofs reweighted to one reference distribution
  over the length bins 2-3, 4-7, 8-15, 16-31, 32+ (AI-written proofs can be longer or shorter);
* a **project-label permutation** p (every way of choosing which projects are "AI"; with few projects the
  smallest attainable p is large, and the report prints it);
* a proof-level permutation within length bins (ignores clustering by project; secondary);
* **equivalence** (TOST): whether the 90% two-level interval of the ratio difference lies within
  ``±equivalence_margin``;
* **matched pairs** (``pairs`` in the config, e.g. human sphere packing against Math Inc's completion of
  the same mathematics): proof-level differences, and paired differences on theorems with the same name.

Outputs in ``--out`` (default ``results/ai_human``): ``ai_human.json``, ``ai_human.md``, ``projects.csv``,
``proofs.csv.gz``; in ``--paper`` (default ``paper/figures``): ``table_ai_human.tex`` and ``ai_human.pdf``.
No API call. ``--synthetic`` writes the preview table and figure.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "ai_human.yaml"
DEFAULT_OUT = Path("results/ai_human")
DEFAULT_PAPER = Path("paper/figures")
SOURCES = ("judge", "premise", "premise_proxy")
SOURCE_TITLES = {"judge": "judge areas", "premise": "premise areas (exact steps)",
                 "premise_proxy": "premise areas (source proxy)"}
# the label source under each panel's x axis (short, at the axis label size)
SOURCE_XLABELS = {"judge": "judge areas", "premise": "premise areas, exact", "premise_proxy": "premise areas, proxy"}
BINS = [(2, 3), (4, 7), (8, 15), (16, 31), (32, 10 ** 9)]
BIN_NAMES = ["2-3", "4-7", "8-15", "16-31", "32+"]
GROUP_ORDER = ("ai", "human", "mixed")
GROUP_TITLES = {"ai": "AI-written", "human": "Human-written", "mixed": "Mixed (RH)"}


def load_config(path: str | Path | None = None) -> dict:
    return yaml.safe_load(Path(path or DEFAULT_CONFIG).read_text())


def length_bin(n) -> np.ndarray:
    n = np.asarray(n)
    out = np.full(n.shape, "", dtype=object)
    for (lo, hi), name in zip(BINS, BIN_NAMES):
        out[(n >= lo) & (n <= hi)] = name
    return out


# --------------------------------------------------------------------------- per-proof tables


def proofs_from_labels(labels: pd.DataFrame, area_col: str) -> pd.DataFrame:
    """Per-proof switching from a long table (proof_id, step, <area_col>), unlabelled steps dropped."""
    d = labels[["proof_id", "step", area_col]].dropna(subset=[area_col])
    d = d[d[area_col].astype(str).str.len() > 0]
    d = d[d["step"] >= 0].sort_values(["proof_id", "step"])
    rows = []
    for pid, g in d.groupby("proof_id", sort=False):
        a = g[area_col].astype(str).to_numpy()
        n = len(a)
        if n < 2:
            continue
        sw = int((a[1:] != a[:-1]).sum())
        _, c = np.unique(a, return_counts=True)
        shuffle = 1.0 - float((c * (c - 1)).sum()) / (n * (n - 1))
        rows.append((str(pid), n, sw / (n - 1), shuffle, float(sw > 0)))
    return pd.DataFrame(rows, columns=["proof_id", "length", "switch_rate", "shuffle", "has_switch"])


def _finish(d: pd.DataFrame, case: str, source: str) -> pd.DataFrame:
    d = d.copy()
    d["proof_id"] = d["proof_id"].astype(str)
    d["theorem"] = d["proof_id"].str.split(":", n=1).str[-1]
    d["case"] = case
    d["source"] = source
    d["excess"] = d["switch_rate"] - d["shuffle"]
    d["length_bin"] = length_bin(d["length"].to_numpy())
    d = d[d["length"] >= 2]
    return d[["case", "source", "proof_id", "theorem", "length", "length_bin", "switch_rate", "shuffle",
              "excess", "has_switch"]].reset_index(drop=True)


def _read_switches_csv(p: Path, source: str = "judge") -> pd.DataFrame | None:
    if not p.exists():
        return None
    d = pd.read_csv(p)
    if "source" in d:
        d = d[d["source"] == source]
    if d.empty or "shuffle_switch_rate" not in d:
        return None
    return d.rename(columns={"shuffle_switch_rate": "shuffle"})[["proof_id", "length", "switch_rate", "shuffle",
                                                                  "has_switch"]]


def load_case(name: str, cases_root: Path, source_root: Path, case_dirs: dict[str, Path]) -> dict[str, pd.DataFrame]:
    """Every label source available for one project, as per-proof tables."""
    out: dict[str, pd.DataFrame] = {}
    d = case_dirs.get(name, cases_root / name)
    j = _read_switches_csv(d / "switches" / "proofs.csv")
    if j is not None and len(j):
        out["judge"] = _finish(j, name, "judge")
    fl = d / "free_labels.parquet"
    fl_csv = d / "csv" / "free_labels.csv"   # the cloud extractions' CSV export (Navier–Stokes, Euler, RH)
    if fl.exists() or fl_csv.exists():
        if fl.exists():
            lab = pd.read_parquet(fl)
        else:
            lab = pd.read_csv(fl_csv, dtype={"proof_id": str}, keep_default_na=False,
                              usecols=lambda c: c in ("proof_id", "step", "premise_area"))
            lab["step"] = pd.to_numeric(lab["step"], errors="coerce").fillna(-1).astype(int)
        col = "premise_area" if "premise_area" in lab else None
        if col:
            p = proofs_from_labels(lab, col)
            if len(p):
                out["premise"] = _finish(p, name, "premise")
    sp = source_root / name / "proofs_premise.csv"
    if sp.exists():
        s = pd.read_csv(sp).rename(columns={"shuffle_switch_rate": "shuffle"})
        if len(s):
            out["premise_proxy"] = _finish(s[["proof_id", "length", "switch_rate", "shuffle", "has_switch"]],
                                           name, "premise_proxy")
    return out


def load_all(cfg: dict, cases_root: str | Path, source_root: str | Path | None = None,
             case_dirs: dict[str, str | Path] | None = None) -> tuple[pd.DataFrame, dict]:
    cases_root = Path(cases_root)
    source_root = Path(source_root) if source_root else cases_root / "source"
    dirs = {k: Path(v) for k, v in (cfg.get("case_dirs") or {}).items()}
    dirs.update({k: Path(v) for k, v in (case_dirs or {}).items()})
    frames, found = [], {}
    for name in project_group(cfg):
        got = load_case(name, cases_root, source_root, dirs)
        found[name] = sorted(got)
        frames += list(got.values())
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["case", "source", "proof_id", "theorem", "length", "length_bin", "switch_rate", "shuffle",
                 "excess", "has_switch"])
    return df, found


def project_group(cfg: dict) -> dict[str, str]:
    out = {}
    for g in GROUP_ORDER:
        for n in cfg.get("groups", {}).get(g, []) or []:
            out[n] = g
    return out


# --------------------------------------------------------------------------- statistics


def _q(x: np.ndarray, lo=0.025, hi=0.975) -> list[float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return [float(np.quantile(x, lo)), float(np.quantile(x, hi))] if len(x) else [float("nan"), float("nan")]


def project_summary(d: pd.DataFrame, n_boot: int, rng) -> dict:
    r, s, e, h = (d[c].to_numpy(float) for c in ("switch_rate", "shuffle", "excess", "has_switch"))
    n = len(d)
    idx = rng.integers(0, n, (n_boot, n))
    rb, sb = r[idx].mean(1), s[idx].mean(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio_b = rb / sb
    return {"proofs": int(n), "steps": int(d["length"].sum()), "median_length": float(d["length"].median()),
            "switch_rate": float(r.mean()), "switch_rate_ci95": _q(rb), "shuffle": float(s.mean()),
            "ratio": float(r.mean() / s.mean()) if s.mean() > 0 else float("nan"), "ratio_ci95": _q(ratio_b),
            "excess": float(e.mean()), "excess_ci95": _q(e[idx].mean(1)), "has_switch": float(h.mean())}


def _bin_weights(d: pd.DataFrame, projects: list[str]) -> np.ndarray:
    """Reference length distribution: the mean over projects of each project's bin shares (projects equal)."""
    shares = []
    for p in projects:
        b = d.loc[d["case"] == p, "length_bin"].value_counts(normalize=True)
        shares.append([float(b.get(k, 0.0)) for k in BIN_NAMES])
    w = np.mean(shares, axis=0) if shares else np.ones(len(BIN_NAMES)) / len(BIN_NAMES)
    return w / w.sum()


class _Proj:
    """One project's proofs as arrays, for fast resampling."""

    def __init__(self, d: pd.DataFrame):
        self.r = d["switch_rate"].to_numpy(float)
        self.s = d["shuffle"].to_numpy(float)
        self.b = pd.Categorical(d["length_bin"], categories=BIN_NAMES).codes.astype(int)
        self.n = len(d)

    def stats(self, idx: np.ndarray | None, w: np.ndarray | None) -> tuple[float, float]:
        r, s, b = (self.r, self.s, self.b) if idx is None else (self.r[idx], self.s[idx], self.b[idx])
        if w is None:
            return float(r.mean()), float(s.mean())
        cnt = np.bincount(b, minlength=len(BIN_NAMES)).astype(float)
        ok = cnt > 0
        if not ok.any():
            return float("nan"), float("nan")
        ww = w * ok
        ww = ww / ww.sum()
        rm = np.bincount(b, weights=r, minlength=len(BIN_NAMES))[ok] / cnt[ok]
        sm = np.bincount(b, weights=s, minlength=len(BIN_NAMES))[ok] / cnt[ok]
        return float((ww[ok] * rm).sum()), float((ww[ok] * sm).sum())


def _group_stat(projs: list[_Proj], idxs, w) -> tuple[float, float]:
    """(ratio, excess) of a group, projects weighted equally."""
    st = [p.stats(None if idxs is None else idxs[k], w) for k, p in enumerate(projs)]
    r = np.mean([a for a, _ in st])
    s = np.mean([b for _, b in st])
    return (r / s if s > 0 else float("nan")), r - s


def _two_level(projs: list[_Proj], rng) -> tuple[list[_Proj], list[np.ndarray]]:
    pick = rng.integers(0, len(projs), len(projs)) if len(projs) > 1 else np.zeros(1, int)
    chosen = [projs[i] for i in pick]
    return chosen, [rng.integers(0, p.n, p.n) for p in chosen]


def group_comparison(d: pd.DataFrame, groups: dict[str, str], n_boot: int, n_perm: int, margin: float,
                     seed: int) -> dict:
    """AI against human on one label source (projects weighted equally)."""
    rng = np.random.default_rng(seed)
    ai = [p for p in dict.fromkeys(d["case"]) if groups.get(p) == "ai"]
    hu = [p for p in dict.fromkeys(d["case"]) if groups.get(p) == "human"]
    out: dict[str, Any] = {"ai_projects": ai, "human_projects": hu}
    if not ai or not hu:
        out["status"] = "pending"
        out["reason"] = "needs at least one AI-written and one human-written project"
        return out
    P = {p: _Proj(d[d["case"] == p]) for p in ai + hu}
    w = _bin_weights(d, ai + hu)
    out["length_reference"] = dict(zip(BIN_NAMES, map(float, w)))
    for adj, ww in (("plain", None), ("length_adjusted", w)):
        ra, ea = _group_stat([P[p] for p in ai], None, ww)
        rh, eh = _group_stat([P[p] for p in hu], None, ww)
        bd_r, bd_e = [], []
        for _ in range(n_boot):
            ca, ia = _two_level([P[p] for p in ai], rng)
            ch, ih = _two_level([P[p] for p in hu], rng)
            ra_, ea_ = _group_stat(ca, ia, ww)
            rh_, eh_ = _group_stat(ch, ih, ww)
            bd_r.append(ra_ - rh_)
            bd_e.append(ea_ - eh_)
        bd_r, bd_e = np.array(bd_r), np.array(bd_e)
        out[adj] = {
            "ai": {"ratio": ra, "excess": ea}, "human": {"ratio": rh, "excess": eh},
            "ratio_difference": ra - rh, "ratio_difference_ci95": _q(bd_r), "ratio_difference_ci90": _q(bd_r, 0.05, 0.95),
            "excess_difference": ea - eh, "excess_difference_ci95": _q(bd_e),
            "equivalent_within_margin": bool(_q(bd_r, 0.05, 0.95)[0] > -margin and _q(bd_r, 0.05, 0.95)[1] < margin),
            "ci95_excludes_zero": bool(_q(bd_r)[0] > 0 or _q(bd_r)[1] < 0),
        }
    out["equivalence_margin"] = margin
    out["project_permutation"] = project_permutation(P, ai, hu, w, n_perm, rng)
    out["proof_permutation"] = proof_permutation(d[d["case"].isin(ai + hu)], set(ai), n_perm, rng)
    return out


def project_permutation(P: dict[str, _Proj], ai: list[str], hu: list[str], w, n_perm: int, rng) -> dict:
    """Two-sided p for the ratio difference over relabellings of which projects are AI-written."""
    names = ai + hu
    k = len(ai)
    stat = {p: P[p].stats(None, w) for p in names}

    def diff(sel):
        a = [stat[p] for p in sel]
        h = [stat[p] for p in names if p not in sel]
        ra = np.mean([x for x, _ in a]) / np.mean([y for _, y in a])
        rh = np.mean([x for x, _ in h]) / np.mean([y for _, y in h])
        return ra - rh

    obs = diff(set(ai))
    n_comb = math.comb(len(names), k)
    if n_comb <= max(n_perm, 1):
        combos = [set(c) for c in itertools.combinations(names, k)]
        exact = True
    else:
        combos = [set(rng.choice(names, k, replace=False)) for _ in range(n_perm)]
        exact = False
    vals = np.array([diff(c) for c in combos])
    hits = int((np.abs(vals) >= abs(obs) - 1e-12).sum())
    p = hits / len(vals) if exact else (hits + 1) / (len(vals) + 1)
    return {"observed_ratio_difference_length_adjusted": float(obs), "p_two_sided": float(p), "exact": exact,
            "relabellings": int(len(vals)), "smallest_attainable_p": float(1 / n_comb if exact else 1 / (len(vals) + 1))}


def proof_permutation(d: pd.DataFrame, ai: set[str], n_perm: int, rng) -> dict:
    """Two-sided p for the difference in mean excess, group labels shuffled among proofs within length bins.
    Proof-weighted and blind to project clustering, so secondary to the project-level results."""
    e = d["excess"].to_numpy(float)
    g = d["case"].isin(ai).to_numpy()
    b = d["length_bin"].to_numpy()
    obs = e[g].mean() - e[~g].mean()
    blocks = [np.flatnonzero(b == k) for k in BIN_NAMES]
    hits = 0
    gg = g.copy()
    for _ in range(n_perm):
        for idx in blocks:
            if len(idx) > 1:
                gg[idx] = rng.permutation(gg[idx])
        if gg.all() or not gg.any():
            continue
        hits += abs(e[gg].mean() - e[~gg].mean()) >= abs(obs) - 1e-12
    return {"excess_difference_proof_weighted": float(obs), "p_two_sided": float((hits + 1) / (n_perm + 1)),
            "n_proofs": int(len(d))}


def pair_comparison(d: pd.DataFrame, human: str, ai: str, n_boot: int, n_perm: int, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    a, h = d[d["case"] == ai], d[d["case"] == human]
    out: dict[str, Any] = {"human": human, "ai": ai}
    if a.empty or h.empty:
        return {**out, "status": "pending"}
    from .case_study import _boot_diff, _perm_p

    for s in ("switch_rate", "excess", "has_switch"):
        x, y = a[s].to_numpy(float), h[s].to_numpy(float)
        out[s] = {"ai": float(x.mean()), "human": float(y.mean()), "difference": float(x.mean() - y.mean()),
                  "ci95": _boot_diff(x, y, rng, n_boot), "p_two_sided": _perm_p(x, y, rng, n_perm)}
    out["ratio"] = {"ai": float(a["switch_rate"].mean() / a["shuffle"].mean()),
                    "human": float(h["switch_rate"].mean() / h["shuffle"].mean())}
    m = a.merge(h, on="theorem", suffixes=("_ai", "_human"))
    out["same_theorem"] = {"n": int(len(m))}
    if len(m) >= 10:
        dif = (m["excess_ai"] - m["excess_human"]).to_numpy(float)
        idx = rng.integers(0, len(dif), (n_boot, len(dif)))
        flips = rng.choice([-1.0, 1.0], (n_perm, len(dif)))
        p = float(((np.abs((flips * dif).mean(1)) >= abs(dif.mean()) - 1e-12).sum() + 1) / (n_perm + 1))
        out["same_theorem"].update({"excess_difference": float(dif.mean()), "ci95": _q(dif[idx].mean(1)),
                                    "p_sign_flip": p,
                                    "length_ai": float(m["length_ai"].mean()), "length_human": float(m["length_human"].mean())})
    return out


def analyse(df: pd.DataFrame, cfg: dict, n_boot: int = 2000, n_perm: int = 2000, seed: int = 0) -> dict:
    groups = project_group(cfg)
    margin = float(cfg.get("equivalence_margin", 0.05))
    min_proofs = int(cfg.get("min_proofs", 30))
    rng = np.random.default_rng(seed)
    rep: dict[str, Any] = {"groups": groups, "settings": {"n_boot": n_boot, "n_perm": n_perm, "seed": seed,
                                                          "min_proofs": min_proofs, "equivalence_margin": margin},
                           "sources": {}}
    for k, src in enumerate(SOURCES):
        d = df[df["source"] == src]
        if d.empty:
            continue
        small = [c for c, n in d.groupby("case").size().items() if n < min_proofs]
        d = d[~d["case"].isin(small)]
        projects = {c: {"group": groups.get(c), **project_summary(g, n_boot, rng)}
                    for c, g in d.groupby("case", sort=False)}
        res = {"projects": projects, "dropped_small": small,
               "comparison": group_comparison(d, groups, n_boot, n_perm, margin, seed + 13 * k),
               "pairs": [pair_comparison(d, h, a, n_boot, n_perm, seed + 101 + i)
                         for i, (h, a) in enumerate(cfg.get("pairs") or [])
                         if h in projects and a in projects]}
        mixed = [c for c in projects if groups.get(c) == "mixed"]
        if mixed:
            res["mixed"] = {c: projects[c] for c in mixed}
        rep["sources"][src] = res
    rep["primary_source"] = primary_source(rep, cfg)
    return rep


def primary_source(rep: dict, cfg: dict) -> str | None:
    """The source the verdict reads: the first in ``primary_order`` whose AI/human comparison ran."""
    for s in cfg.get("primary_order", ["judge", "premise", "premise_proxy"]):
        c = rep["sources"].get(s, {}).get("comparison", {})
        if c and c.get("status") != "pending":
            return s
    return None


# --------------------------------------------------------------------------- output


def _f(x, d=3):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "–"
    return f"{x:.{d}f}" if np.isfinite(x) else "–"


def _ci(ci, d=3):
    return f"[{_f(ci[0], d)}, {_f(ci[1], d)}]" if ci else ""


def markdown(rep: dict, cfg: dict) -> str:
    names = cfg.get("names", {})
    L = ["# AI-written against human-written projects", "",
         f"Primary label source for the verdict: **{rep.get('primary_source') or 'none yet'}**. Intervals: 95% "
         f"bootstrap ({rep['settings']['n_boot']} resamples); ratio = mean switch rate / mean shuffle (below 1 = ordered).", ""]
    for src, res in rep["sources"].items():
        L += [f"## {SOURCE_TITLES[src]}", "",
              "| project | group | proofs | median length | switches/move | shuffle | ratio [95% CI] | excess [95% CI] | has switch |",
              "|---|---|---|---|---|---|---|---|---|"]
        for c, p in sorted(res["projects"].items(), key=lambda kv: (GROUP_ORDER.index(kv[1]["group"] or "mixed"), kv[0])):
            L.append(f"| {names.get(c, c)} | {GROUP_TITLES.get(p['group'], '?')} | {p['proofs']} | {p['median_length']:.0f} | "
                     f"{_f(p['switch_rate'])} | {_f(p['shuffle'])} | {_f(p['ratio'])} {_ci(p['ratio_ci95'])} | "
                     f"{_f(p['excess'])} {_ci(p['excess_ci95'])} | {_f(p['has_switch'], 2)} |")
        if res["dropped_small"]:
            L.append(f"\nLeft out (fewer than {rep['settings']['min_proofs']} proofs): {', '.join(res['dropped_small'])}.")
        c = res["comparison"]
        L.append("")
        if c.get("status") == "pending":
            L += [f"AI vs human: pending ({c['reason']}).", ""]
        else:
            for adj in ("plain", "length_adjusted"):
                a = c[adj]
                L.append(f"- **AI − human, {adj.replace('_', ' ')}**: ratio {_f(a['ai']['ratio'])} vs {_f(a['human']['ratio'])}, "
                         f"difference {_f(a['ratio_difference'])} {_ci(a['ratio_difference_ci95'])} (90%: "
                         f"{_ci(a['ratio_difference_ci90'])}); excess difference {_f(a['excess_difference'])} "
                         f"{_ci(a['excess_difference_ci95'])}. Equivalent within ±{c['equivalence_margin']}: "
                         f"{'yes' if a['equivalent_within_margin'] else 'no'}.")
            pp = c["project_permutation"]
            L.append(f"- **Project-label permutation** (length adjusted): p = {_f(pp['p_two_sided'])} over "
                     f"{pp['relabellings']} relabellings ({'exact' if pp['exact'] else 'sampled'}); smallest attainable "
                     f"p = {_f(pp['smallest_attainable_p'])}.")
            pr = c["proof_permutation"]
            L.append(f"- Proof-level permutation within length bins (secondary): excess difference "
                     f"{_f(pr['excess_difference_proof_weighted'])}, p = {_f(pr['p_two_sided'])} ({pr['n_proofs']} proofs).")
            L.append("")
        for p in res["pairs"]:
            if p.get("status") == "pending":
                continue
            st = p["same_theorem"]
            L.append(f"- **Matched pair {names.get(p['human'], p['human'])} vs {names.get(p['ai'], p['ai'])}**: "
                     f"ratio {_f(p['ratio']['human'])} vs {_f(p['ratio']['ai'])}; excess difference "
                     f"{_f(p['excess']['difference'])} {_ci(p['excess']['ci95'])}, p = {_f(p['excess']['p_two_sided'])}; "
                     f"{st['n']} theorems with the same name"
                     + (f", paired excess difference {_f(st['excess_difference'])} {_ci(st['ci95'])}, sign-flip p = "
                        f"{_f(st['p_sign_flip'])}." if "excess_difference" in st else "."))
        L.append("")
    return "\n".join(L)


def _tex(x, d=2):
    from .paper import tex_num

    return tex_num(x, d)


def _tex_ci(ci, d=2):
    try:
        if ci and all(np.isfinite(float(v)) for v in ci):
            return rf" {{\scriptsize[{_tex(ci[0], d)}, {_tex(ci[1], d)}]}}"
    except (TypeError, ValueError):
        pass
    return ""


def _int(n) -> str:
    return f"{int(n):,}".replace(",", "{,}")


def latex_table(rep: dict | None, cfg: dict, preview: bool = False) -> str:
    """Per project: proofs and ratio [CI] under free premise areas and under judge areas; then AI − human."""
    from .paper import tex_escape

    names = cfg.get("names", {})
    groups = project_group(cfg)
    L = ["% Generated by `python -m markov_lean.ai_human`" + (" (preview: red dashes wait on a run)." if preview else "."),
         "% Premise columns use exact steps where extracted, else the source proxy (marked with a dagger).",
         r"\begin{tabular}{lrcrc}", r"  \toprule",
         r"  & \multicolumn{2}{c}{Premise areas (free)} & \multicolumn{2}{c}{Judge areas} \\",
         r"  \cmidrule(lr){2-3}\cmidrule(lr){4-5}",
         r"  Project & Proofs & Ratio & Proofs & Ratio \\"]
    srcs = (rep or {}).get("sources", {})

    def cell(src, c):
        p = srcs.get(src, {}).get("projects", {}).get(c) if not preview else None
        if not p:
            return None
        return p

    for g in GROUP_ORDER:
        members = [c for c, gg in groups.items() if gg == g]
        if not members:
            continue
        L += [r"  \midrule", rf"  \multicolumn{{5}}{{l}}{{\emph{{{GROUP_TITLES[g]}}}}} \\"]
        for c in members:
            pe = cell("premise", c)
            dag = ""
            if pe is None:
                pe = cell("premise_proxy", c)
                dag = r"$^\dagger$" if pe is not None else ""
            ju = cell("judge", c)
            pcols = (rf"{_int(pe['proofs'])}{dag} & {_tex(pe['ratio'])}{_tex_ci(pe['ratio_ci95'])}"
                     if pe else r"\tbd & \tbd")
            jcols = (rf"{_int(ju['proofs'])} & {_tex(ju['ratio'])}{_tex_ci(ju['ratio_ci95'])}"
                     if ju else r"\tbd & \tbd")
            L.append(rf"  {tex_escape(names.get(c, c))} & {pcols} & {jcols} \\")
    L += [r"  \midrule"]

    def diff_cells(src_list):
        for s in src_list:
            comp = srcs.get(s, {}).get("comparison", {}) if not preview else {}
            if comp and comp.get("status") != "pending":
                a = comp["length_adjusted"]
                return rf"\multicolumn{{2}}{{c}}{{{_tex(a['ratio_difference'])}{_tex_ci(a['ratio_difference_ci95'])}}}"
        return r"\multicolumn{2}{c}{\tbd}"

    L.append(rf"  AI $-$ human (length-adj.) & {diff_cells(['premise', 'premise_proxy'])} & {diff_cells(['judge'])} \\")

    def perm_cells(src_list):
        for s in src_list:
            comp = srcs.get(s, {}).get("comparison", {}) if not preview else {}
            if comp and comp.get("status") != "pending":
                return rf"\multicolumn{{2}}{{c}}{{{_tex(comp['project_permutation']['p_two_sided'], 2)}}}"
        return r"\multicolumn{2}{c}{\tbd}"

    L.append(rf"  \quad project permutation $p$ & {perm_cells(['premise', 'premise_proxy'])} & {perm_cells(['judge'])} \\")
    L += [r"  \bottomrule", r"\end{tabular}", ""]
    return "\n".join(L)


def group_style() -> dict[str, dict]:
    """AI-written in the hero red (triangles), human-written in the contrast blue (circles), mixed authorship
    in dark gray (squares, dashed): every color has a second cue for grayscale and colorblind readers."""
    from . import style as S

    return {"ai": {"color": S.HERO, "marker": "^", "ls": "-", "label": "AI-written"},
            "human": {"color": S.CONTRAST, "marker": "o", "ls": "-", "label": "Human-written"},
            "mixed": {"color": S.COLORS["gray_dark"], "marker": "s", "ls": "--", "label": "Mixed authorship"}}


def figure(rep: dict, cfg: dict):
    """One panel per label source (A, B, C): each project's ratio with its 95% CI, color and marker by who
    wrote it, the group means as thin lines and the length-adjusted AI − human difference in the corner."""
    from . import style as S

    import matplotlib.pyplot as plt

    names = cfg.get("names", {})
    srcs = [s for s in SOURCES if s in rep["sources"]]
    GROUP_STYLE = group_style()
    with S.context():
        width = S.TEXT_WIDTH if len(srcs) > 1 else S.COLUMN_WIDTH
        height = 1.15 + 0.21 * max(len(rep["sources"][s]["projects"]) for s in srcs)
        fig, axes = plt.subplots(1, len(srcs), figsize=(width, height), layout="constrained", squeeze=False,
                                 sharex=True)
        for k, (ax, s) in enumerate(zip(axes[0], srcs)):
            pr = rep["sources"][s]["projects"]
            order = sorted(pr, key=lambda c: (GROUP_ORDER.index(pr[c]["group"] or "mixed"), pr[c]["ratio"]))
            for i, c in enumerate(order):
                p = pr[c]
                st = GROUP_STYLE.get(p["group"] or "mixed", GROUP_STYLE["mixed"])
                lo, hi = p["ratio_ci95"]
                ax.plot([lo, hi], [i, i], color=st["color"], lw=1.2, ls=st["ls"])
                ax.plot(p["ratio"], i, st["marker"], color=st["color"], ms=5)
            ax.axvline(1.0, **S.REFERENCE_LINE)
            comp = rep["sources"][s]["comparison"]
            if comp.get("status") != "pending":
                for gname in ("ai", "human"):
                    ax.axvline(comp["plain"][gname]["ratio"], color=GROUP_STYLE[gname]["color"], lw=0.8,
                               alpha=0.5, ls=":")
                a = comp["length_adjusted"]
                lo, hi = a["ratio_difference_ci95"]
                ax.text(0.97, 0.98, f"AI − human\n{a['ratio_difference']:+.3f}\n[{lo:+.3f}, {hi:+.3f}]",
                        transform=ax.transAxes, color=S.COLORS["gray_dark"], va="top", ha="right",
                        bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.0})
            ax.set_yticks(range(len(order)), [names.get(c, c) for c in order])
            ax.invert_yaxis()
            ax.set_xlabel(f"Switch rate / shuffle\n({SOURCE_XLABELS.get(s, s)})", loc="right")
            ax.tick_params(axis="y", length=0)
        present = {rep["sources"][s]["projects"][c].get("group") for s in srcs for c in rep["sources"][s]["projects"]}
        handles = [plt.Line2D([], [], color=GROUP_STYLE[g]["color"], marker=GROUP_STYLE[g]["marker"],
                              ls=GROUP_STYLE[g]["ls"], lw=1.2, ms=5, label=GROUP_STYLE[g]["label"])
                   for g in GROUP_ORDER if g in present]
        fig.legend(handles=handles, loc="outside lower center", ncols=len(handles), frameon=False)
        if len(srcs) > 1:
            from .figures import panel_letters

            panel_letters(fig, axes[0])
    return fig


def write(rep: dict, df: pd.DataFrame, cfg: dict, out: str | Path, paper: str | Path | None,
          figures: bool = True) -> list[Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    w = [out / "ai_human.json", out / "ai_human.md", out / "projects.csv", out / "proofs.csv.gz"]
    w[0].write_text(json.dumps(rep, indent=2, default=_jsonable) + "\n")
    w[1].write_text(markdown(rep, cfg))
    rows = [{"source": s, "project": c, **{k: v for k, v in p.items() if not k.endswith("_ci95")},
             "ratio_lo": p["ratio_ci95"][0], "ratio_hi": p["ratio_ci95"][1]}
            for s, r in rep["sources"].items() for c, p in r["projects"].items()]
    pd.DataFrame(rows).to_csv(w[2], index=False)
    df.to_csv(w[3], index=False)
    if paper is not None:
        paper = Path(paper)
        paper.mkdir(parents=True, exist_ok=True)
        t = paper / "table_ai_human.tex"
        t.write_text(latex_table(rep, cfg))
        w.append(t)
        if figures and rep["sources"]:
            import matplotlib.pyplot as plt

            from . import style as S

            fig = figure(rep, cfg)
            with S.context():  # fonts resolve when the file is written, so save under the style too
                w += S.save(fig, paper / "ai_human", png=False)
                fig.savefig(out / "ai_human.png", dpi=300, bbox_inches="tight", pad_inches=0.02)
            w.append(out / "ai_human.png")
            plt.close(fig)
    return w


def _jsonable(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


# --------------------------------------------------------------------------- synthetic


def synthetic(cfg: dict, seed: int = 0, stay: dict[str, float] | None = None, n: int = 150) -> pd.DataFrame:
    """Per-proof tables for every configured project, from sticky label sequences: each step keeps the
    previous area with probability ``stay[group]`` (AI 0.5, human 0.4, mixed 0.45 by default)."""
    rng = np.random.default_rng(seed)
    stay = stay or {"ai": 0.5, "human": 0.4, "mixed": 0.45}
    frames = []
    for c, g in project_group(cfg).items():
        rows = []
        for p in range(n):
            L = int(np.clip(rng.geometric(0.15) + 1, 2, 60))
            mix = rng.dirichlet(np.ones(4) * 0.7)
            a = [rng.choice(4, p=mix)]
            for _ in range(L - 1):
                a.append(a[-1] if rng.random() < stay[g] else rng.choice(4, p=mix))
            for s, x in enumerate(a):
                rows.append((f"{c}:thm{p}", s, str(x)))
        lab = pd.DataFrame(rows, columns=["proof_id", "step", "area"])
        for src in ("premise", "judge"):
            frames.append(_finish(proofs_from_labels(lab, "area"), c, src))
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.ai_human", description=__doc__.split("\n\n")[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--cases", default="results/cases", help="case folders (<cases>/<name>/...)")
    ap.add_argument("--source", help="source-proxy folder (default <cases>/source)")
    ap.add_argument("--case-dir", action="append", default=[], metavar="NAME=DIR", help="override one case's folder")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--paper", default=str(DEFAULT_PAPER), help="paper figures folder ('' to skip)")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--n-perm", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--synthetic", action="store_true", help="synthetic projects: write the preview table and figure")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    paper = Path(a.paper) if a.paper else None
    if a.synthetic:
        df = synthetic(cfg, a.seed)
        rep = analyse(df, cfg, min(a.n_boot, 300), min(a.n_perm, 300), a.seed)
        if paper is not None:
            prev = paper / "preview"
            prev.mkdir(parents=True, exist_ok=True)
            (prev / "table_ai_human.tex").write_text(latex_table(None, cfg, preview=True))
            if not a.no_figures:
                import matplotlib.pyplot as plt

                from . import style as S

                fig = figure(rep, cfg)
                with S.context():
                    S.save(fig, prev / "ai_human", png=False)
                plt.close(fig)
        print(markdown(rep, cfg))
        return 0
    dirs = dict(x.split("=", 1) for x in a.case_dir)
    df, found = load_all(cfg, a.cases, a.source, dirs)
    if df.empty:
        print(f"no case data under {a.cases}; nothing to do", file=sys.stderr)
        return 2
    rep = analyse(df, cfg, a.n_boot, a.n_perm, a.seed)
    rep["found"] = found
    written = write(rep, df, cfg, a.out, paper, figures=not a.no_figures)
    print(markdown(rep, cfg))
    print("wrote " + ", ".join(str(x) for x in written))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
