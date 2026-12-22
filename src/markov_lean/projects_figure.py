"""Research formalizations under every judge that counts: the projects figure and its numbers.

``collect(results)`` reads, for the Claude judges, ``ai_human/ai_human.json`` (``sources.judge``: per-project
switch ratios, the length-adjusted AI - human comparison and the mixed RH project) and, for each NIM judge
that passes the judge check in ``three_judges/three_judges.json`` (``venue.judge_roster``),
``ai_vs_human_nim/<slug>/analysis_mixed/`` (else ``analysis/``): ``comparison.csv`` (judge rows, exact
extraction: ratio and rho_wp per project) and ``ai_cases.json`` (``group_test``: AI - human, RH - human,
RH - AI, length adjusted).  ``draw(data)`` makes one atlas-style 1x3 figure at full ICML width:

* A: switch rate over its shuffle expectation per project, one marker per judge;
* B: within-proof matched ratio rho_wp (all three similarity measures) per project, where a judge has it;
* C: length-adjusted group differences per judge with 95% intervals (no equivalence band: with two
  AI-written projects the comparison is descriptive).

``macros(data)`` gives the numbers the text quotes, as ``\\resPJ<Judge><Project>`` and friends.

    python -m markov_lean.projects_figure --results results --out paper/figures/projects
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np

from . import style

# project key -> (macro tag, label in the figure, group); order is the figure's top-to-bottom order
PROJECTS = {
    "carleson": ("Carleson", "Carleson", "human"),
    "pnt": ("PNT", "PNT+", "human"),
    "sphere_packing": ("Sphere", "Sphere packing", "human"),
    "pfr": ("PFR", "PFR", "human"),
    "navier_stokes": ("NS", "Navier–Stokes", "ai"),
    "euler": ("Euler", "Euler", "ai"),
    "rh": ("RH", "RH", "mixed"),
}
GROUP_LABEL = {"human": "human-written", "ai": "AI-written", "mixed": "mixed"}
# contrast key -> (macro tag, label, group_test key suffix for NIM judges)
CONTRASTS = {
    "ai_human": ("AIH", "AI − human", "exact:judge"),
    "rh_human": ("RHH", "RH − human", "exact:judge:mixed_vs_human"),
    "rh_ai": ("RHA", "RH − AI", "exact:judge:mixed_vs_ai"),
}
# judge -> (macro tag, label, colour, marker); colour and marker stay fixed in every figure
JUDGES = {
    "claude": ("Claude", "Claude (consensus)", style.COLORS["red"], "o"),
    "nemotron": ("Nemotron", "Nemotron", style.COLORS["blue"], "s"),
    "step": ("Step", "Step", style.COLORS["gray_dark"], "D"),
    "glm": ("GLM", "GLM", style.COLORS["red_light"], "^"),
    "minimax": ("MiniMax", "MiniMax", style.COLORS["blue_light"], "v"),
    "mistral": ("Mistral", "Mistral", style.COLORS["gray"], "P"),
}
EQUIVALENCE_MARGIN = 0.05


def judge_key(model_or_slug: str) -> str | None:
    low = model_or_slug.lower()
    for k in JUDGES:
        if k in low:
            return k
    return None


def _num(x) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return float("nan")
    return v


def _pair(x) -> tuple[float, float]:
    if isinstance(x, (list, tuple)) and len(x) == 2:
        return _num(x[0]), _num(x[1])
    return float("nan"), float("nan")


def _contrast(g: dict | None) -> dict | None:
    if not g:
        return None
    la = g.get("length_adjusted") or {}
    if "ratio_difference" not in la:
        return None
    lo, hi = _pair(la.get("ratio_difference_ci95"))
    lo90, hi90 = _pair(la.get("ratio_difference_ci90"))
    p = (g.get("project_permutation") or {}).get("p_two_sided")
    return {"diff": _num(la["ratio_difference"]), "lo": lo, "hi": hi, "lo90": lo90, "hi90": hi90, "p": _num(p),
            "equivalent": bool(la.get("equivalent_within_margin")), "excludes_zero": bool(la.get("ci95_excludes_zero"))}


def _claude(results: Path) -> dict | None:
    for rel in ("ai_human/ai_human.json",):
        p = results / rel
        if not p.exists():
            continue
        rep = json.loads(p.read_text())
        src = (rep.get("sources") or {}).get("judge")
        if not src:
            return None
        proj = {}
        for k, v in {**(src.get("projects") or {}), **(src.get("mixed") or {})}.items():
            if k in PROJECTS and _num(v.get("ratio")) == _num(v.get("ratio")):
                lo, hi = _pair(v.get("ratio_ci95"))
                proj[k] = {"ratio": _num(v["ratio"]), "lo": lo, "hi": hi, "proofs": v.get("proofs")}
        comp = src.get("comparison") or {}
        contrasts = {"ai_human": _contrast(comp)}
        mix = src.get("mixed_comparison") or {}
        for ck, key in (("rh_human", "vs_human"), ("rh_ai", "vs_ai")):
            contrasts[ck] = _contrast(mix.get(key))
        return {"projects": proj, "contrasts": {k: v for k, v in contrasts.items() if v}, "file": str(p)}
    return None


def _nim(d: Path) -> dict | None:
    proj, contrasts, files = {}, {}, []
    for sub in ("analysis", "analysis_mixed"):   # mixed last: its rows (RH among them) win
        cp = d / sub / "comparison.csv"
        if cp.exists():
            files.append(str(cp))
            with cp.open() as fh:
                for r in csv.DictReader(fh):
                    if r.get("labels") != "judge" or r.get("extraction") != "exact" or r.get("case") not in PROJECTS:
                        continue
                    proj[r["case"]] = {
                        "ratio": _num(r.get("switch_ratio_shuffle")), "lo": _num(r.get("switch_ratio_shuffle_ci95_lo")),
                        "hi": _num(r.get("switch_ratio_shuffle_ci95_hi")), "proofs": r.get("n_proofs"),
                        "rho": _num(r.get("rho_wp_all3")), "rho_lo": _num(r.get("rho_wp_all3_lo")),
                        "rho_hi": _num(r.get("rho_wp_all3_hi"))}
        jp = d / sub / "ai_cases.json"
        if jp.exists():
            gt = json.loads(jp.read_text()).get("group_test") or {}
            for ck, (_, _, key) in CONTRASTS.items():
                c = _contrast(gt.get(key))
                if c:
                    contrasts[ck] = c
    if not proj and not contrasts:
        return None
    return {"projects": proj, "contrasts": contrasts, "file": ", ".join(files)}


# copies of ai_vs_human_nim/<slug>/analysis*/ (comparison.csv, ai_cases.json) committed on main by ingest
INGEST_ANALYSES = Path("ingest") / "ai-cases" / "analyses"


def collect(results: str | Path, venue_config: str | Path | None = None) -> dict:
    """Everything the figure and the text need; judges that fail the judge check are left out."""
    results = Path(results)
    from . import venue

    cfg = venue.load_config(venue_config)
    root = results / ((cfg.get("judges") or {}).get("nim_root") or "ai_vs_human_nim")
    if not root.exists() and (results / INGEST_ANALYSES).exists():
        # main keeps the judges' analysis folders (analysis/, analysis_mixed/) under results/ingest
        root = results / INGEST_ANALYSES
    roster = venue.judge_roster(cfg, results / "three_judges" / "three_judges.json")
    nim = [j for j in roster if j["judge"] != venue.CLAUDE]
    if nim:
        slugs = [(j["slug"], j["qualifies"]) for j in nim]
    else:  # no agreement report yet: every judge folder there, marked as unchecked
        slugs = [(p.name, None) for p in sorted(root.glob("*")) if p.is_dir()] if root.exists() else []
    out: dict = {"judges": {}, "excluded": {}}
    c = _claude(results)
    if c:
        out["judges"]["claude"] = {**c, "qualifies": True}
    for slug, ok in slugs:
        key = judge_key(slug)
        if key is None or not (root / slug).exists():
            continue
        if ok is False:
            out["excluded"][key] = slug
            continue
        r = _nim(root / slug)
        if r:
            out["judges"][key] = {**r, "slug": slug, "qualifies": ok}
    return out



def synthetic(seed: int = 0) -> dict:
    """Made-up ratios for the preview figure: every judge, every project, a few contrasts."""
    rng = np.random.default_rng(seed)
    data: dict = {"judges": {}, "excluded": {}}
    for j in ("claude", "nemotron", "step"):
        proj = {}
        for p, (_, _, g) in PROJECTS.items():
            r = {"human": 0.70, "ai": 0.78, "mixed": 0.85}[g] + rng.normal(0, 0.02)
            rho = 0.85 + rng.normal(0, 0.03)
            proj[p] = {"ratio": r, "lo": r - 0.04, "hi": r + 0.04, "proofs": 300,
                       "rho": rho, "rho_lo": rho - 0.06, "rho_hi": rho + 0.06}
        d = 0.03 + rng.normal(0, 0.01)
        con = {"ai_human": {"diff": d, "lo": d - 0.035, "hi": d + 0.035, "lo90": d - 0.03, "hi90": d + 0.03,
                            "p": 0.067, "equivalent": False, "excludes_zero": False}}
        data["judges"][j] = {"projects": proj, "contrasts": con, "file": "synthetic", "qualifies": True}
    return data

# --------------------------------------------------------------------------- figure


def _ordered(data: dict) -> list[str]:
    return [k for k in JUDGES if k in data["judges"]]


def _projects_present(data: dict) -> list[str]:
    have = {p for j in data["judges"].values() for p in j["projects"]}
    return [p for p in PROJECTS if p in have]


def draw(data: dict):
    import matplotlib.pyplot as plt

    judges = _ordered(data)
    projects = _projects_present(data)
    if not judges or not projects:
        raise ValueError("no judge has project ratios yet")
    n_j = len(judges)
    off = {j: (k - (n_j - 1) / 2) * min(0.18, 0.7 / max(n_j, 1)) for k, j in enumerate(judges)}
    # one row per project, groups separated by a gap
    ypos, y, prev = {}, 0.0, None
    for p in projects:
        g = PROJECTS[p][2]
        if prev is not None and g != prev:
            y += 0.6
        ypos[p] = y
        y += 1.0
        prev = g
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.75), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.25, 1.0, 1.15]})
        axA, axB, axC = axes
        for ax, field in ((axA, ""), (axB, "rho")):
            for j in judges:
                col, mk = JUDGES[j][2], JUDGES[j][3]
                for p in projects:
                    r = data["judges"][j]["projects"].get(p)
                    if not r:
                        continue
                    v, lo, hi = (r.get("rho"), r.get("rho_lo"), r.get("rho_hi")) if field else \
                        (r.get("ratio"), r.get("lo"), r.get("hi"))
                    if v is None or not math.isfinite(v):
                        continue
                    yy = ypos[p] + off[j]
                    if math.isfinite(lo) and math.isfinite(hi):
                        ax.plot([lo, hi], [yy, yy], color=col, lw=1.0, solid_capstyle="butt", zorder=2)
                    ax.plot(v, yy, mk, color=col, ms=4.2, mec="white", mew=0.4, zorder=3)
            ax.axvline(1.0, **style.REFERENCE_LINE, zorder=1)
            ax.set_yticks([ypos[p] for p in projects])
            ax.set_ylim(max(ypos.values()) + 0.6, -0.6)
        axA.set_yticklabels([PROJECTS[p][1] for p in projects])
        lo_x = min([axA.get_xlim()[0], axB.get_xlim()[0]])
        for ax in (axA, axB):
            ax.set_xlim(lo_x, max(1.03, ax.get_xlim()[1]))
        axB.set_yticklabels([])
        axA.set_xlabel("Switch rate / shuffle")
        axB.set_xlabel(r"Matched ratio $\rho_{\mathrm{wp}}$")
        # groups: a thin rule between them and the group's name at the top right of panel A
        groups = [g for g in ("human", "ai", "mixed") if any(PROJECTS[p][2] == g for p in projects)]
        for g in groups:
            ys = [ypos[p] for p in projects if PROJECTS[p][2] == g]
            if len(groups) > 1:
                axA.text(0.975, min(ys) - 0.42, GROUP_LABEL[g], ha="right",
                         va="center", fontsize=style.TICK_PT - 1, style="italic", color=style.COLORS["gray"])
            if g != groups[0]:
                for ax in (axA, axB):
                    ax.axhline(min(ys) - 0.8, color=style.COLORS["gray_light"], lw=0.6, zorder=0)
        if not any(math.isfinite(r.get("rho", float("nan"))) for j in judges
                   for r in data["judges"][j]["projects"].values()):
            axB.text(0.5, 0.5, "no matched ratios yet", transform=axB.transAxes, ha="center",
                     color=style.COLORS["gray"])
        # C: contrasts
        cks = [c for c in CONTRASTS if any(c in data["judges"][j]["contrasts"] for j in judges)]
        axC.axvline(0.0, **style.REFERENCE_LINE, zorder=1)
        for k, ck in enumerate(cks):
            here = [j for j in judges if data["judges"][j]["contrasts"].get(ck)]
            for i, j in enumerate(here):
                c = data["judges"][j]["contrasts"][ck]
                col, mk = JUDGES[j][2], JUDGES[j][3]
                yy = k + (i - (len(here) - 1) / 2) * 0.22
                if math.isfinite(c["lo"]):
                    axC.plot([c["lo"], c["hi"]], [yy, yy], color=col, lw=1.2, solid_capstyle="butt", zorder=2)
                axC.plot(c["diff"], yy, mk, color=col, ms=4.2, mec="white", mew=0.4, zorder=3)
        hi_x = max([c[k] for j in judges for c in data["judges"][j]["contrasts"].values()
                    for k in ("diff", "hi") if math.isfinite(c[k])] + [0.0])
        axC.set_xlim(right=hi_x + 0.025)
        axC.set_yticks(range(len(cks)))
        axC.set_yticklabels([CONTRASTS[c][1] for c in cks])
        axC.set_ylim(len(cks) - 0.5, -0.5)
        axC.set_xlabel("Ratio difference")
        style.panel_labels(axes, xs=[-0.47, -0.08, -0.47])
        handles = [plt.Line2D([], [], marker=JUDGES[j][3], color=JUDGES[j][2], ls="none", ms=5, label=JUDGES[j][1])
                   for j in judges]
        fig.legend(handles=handles, loc="outside upper center", ncol=len(handles), frameon=False,
                   handletextpad=0.2, columnspacing=1.0)
    return fig


# --------------------------------------------------------------------------- numbers for the text


def macro_names() -> dict[str, str]:
    out = {}
    for j, (jt, jl, _, _) in JUDGES.items():
        for p, (pt, pl, g) in PROJECTS.items():
            out[f"resPJ{jt}{pt}"] = f"{jl}: {pl} ({g}), judge switch rate over its shuffle expectation"
            out[f"resPJ{jt}{pt}Lo"] = "lower end of its 95% bootstrap interval over proofs"
            out[f"resPJ{jt}{pt}Hi"] = "upper end of that interval"
            out[f"resPJ{jt}{pt}Rho"] = f"{jl}: {pl}, within-proof matched ratio (all three similarity measures)"
            out[f"resPJ{jt}{pt}RhoLo"] = "lower end of its 95% bootstrap interval over proofs"
            out[f"resPJ{jt}{pt}RhoHi"] = "upper end of that interval"
            out[f"resPJ{jt}{pt}Proofs"] = f"{jl}: {pl}, proofs with at least two labelled steps"
        for c, (ct, cl, _) in CONTRASTS.items():
            out[f"resPJ{jt}{ct}"] = f"{jl}: {cl} switch-ratio difference, length adjusted"
            out[f"resPJ{jt}{ct}Lo"] = "lower end of its 95% interval"
            out[f"resPJ{jt}{ct}Hi"] = "upper end of its 95% interval"
            out[f"resPJ{jt}{ct}LoNinety"] = "lower end of its 90% interval"
            out[f"resPJ{jt}{ct}HiNinety"] = "upper end of its 90% interval"
            out[f"resPJ{jt}{ct}P"] = "project-label permutation p (two-sided)"
    out["resPJJudges"] = "number of judges with project ratios (Claude consensus counted once)"
    return out


def _f2(v: float) -> str:
    return f"{v:.2f}"


def _s3(v: float) -> str:
    return ("+" if v > 0 else "$-$" if v < 0 else "") + f"{abs(v):.3f}"


def _p(v: float) -> str:
    return f"{v:.2g}" if v >= 0.01 else f"{v:.3f}"


def macros(data: dict, source: str = "") -> dict[str, tuple[str, str]]:
    out: dict[str, tuple[str, str]] = {}
    for j, d in data["judges"].items():
        jt = JUDGES[j][0]
        src = source or d.get("file", "")
        for p, r in d["projects"].items():
            pt = PROJECTS[p][0]
            for sfx, k, fmt in (("", "ratio", _f2), ("Lo", "lo", _f2), ("Hi", "hi", _f2), ("Rho", "rho", _f2),
                                 ("RhoLo", "rho_lo", _f2), ("RhoHi", "rho_hi", _f2)):
                v = r.get(k)
                if v is not None and math.isfinite(v):
                    out[f"resPJ{jt}{pt}{sfx}"] = (fmt(v), src)
            if r.get("proofs") not in (None, ""):
                out[f"resPJ{jt}{pt}Proofs"] = (f"{int(float(r['proofs'])):,}".replace(",", "{,}"), src)
        for c, r in d["contrasts"].items():
            ct = CONTRASTS[c][0]
            for sfx, k, fmt in (("", "diff", _s3), ("Lo", "lo", _s3), ("Hi", "hi", _s3), ("LoNinety", "lo90", _s3),
                                ("HiNinety", "hi90", _s3), ("P", "p", _p)):
                v = r.get(k)
                if v is not None and math.isfinite(v):
                    out[f"resPJ{jt}{ct}{sfx}"] = (fmt(v), src)
    n = sum(bool(d["projects"]) for d in data["judges"].values())
    if n:
        out["resPJJudges"] = (str(n), source)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--results", default="results")
    ap.add_argument("--out", default="paper/figures/projects", help="figure stem (PDF and PNG)")
    ap.add_argument("--check", help="also write grayscale and deuteranopia previews at this stem")
    a = ap.parse_args(argv)
    data = collect(a.results)
    for j, d in data["judges"].items():
        print(f"{j}: {len(d['projects'])} projects, contrasts {sorted(d['contrasts'])} ({d.get('file')})")
    if data["excluded"]:
        print("not counted (judge check):", ", ".join(data["excluded"].values()))
    fig = draw(data)
    print("wrote", *style.save(fig, a.out))
    if a.check:
        print("wrote", *style.check(fig, a.check))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
