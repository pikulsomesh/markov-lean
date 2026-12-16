"""Figure 4 draft: Mathlib against the research repositories written by people and by an AI system.

    PYTHONPATH=src python -m markov_lean.fig_repositories

Reads only committed result files (no API call, no labels recomputed, no number typed in):

* A, share of proofs that change area: ``results/reframe/annotation_matrix/projects.csv``
  (``markov_lean.annotation_matrix``), rows with ``labels == consensus``, fields ``prevalence``, ``prevalence_ci``
  and ``proofs`` (proofs of 8 or more tactics with two or more consensus-labelled steps; 95% percentile bootstrap
  over proofs).
* B, matched comparison: the within-proof matched ratio rho_wp of each repository over Mathlib's rho_wp with
  Mathlib's steps in the repositories' order (author order, extractor rule), as in the main text and
  Appendix repo-order-compare. Per repository and over the six pooled: ``results/reframe/repo_order_compare/
  contrasts.csv`` (``labelling == msc2``, ``against == author_extractor``, fields ``ratio``, ``ratio_lo``,
  ``ratio_hi``). The human-written and AI-written repositories pooled apart: the same file written by
  ``python -m markov_lean.repo_order_compare --out results/rebuild/fig_repositories/repo_order_pools`` (tables
  ``pooled_human`` and ``pooled_ai``); the script checks that this run reproduces every row of the first file.
* C, cross-project transfer: ``results/rebuild/transfer/differences.csv`` (``markov_lean.transfer``), switch
  destinations (``task == switch``), Mathlib's switch matrix minus the leave-one-project-out matrix
  (``baseline == lopo``), log loss in bits (``metric == logloss``), ``run == consensus`` (all switches) and
  ``run == "consensus, Mathlib areas only"`` (project steps in areas no Mathlib consensus label uses dropped).

Writes ``paper/figures/fig_repositories.pdf`` (vector, print size) and, under
``results/rebuild/fig_repositories/``, a 300 dpi PNG copy, grayscale and deuteranopia renderings and
``fig_repositories.json`` with every plotted number, its source file and the field and row it was read from.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from . import style

PROJECTS_CSV = Path("results/reframe/annotation_matrix/projects.csv")
POOLED_CSV = Path("results/reframe/annotation_matrix/projects_pooled.csv")
POOL_MEMBERS = {"pool_human": ["pnt", "carleson", "sphere_packing", "pfr"], "pool_ai": ["navier_stokes", "euler"],
                "pool_all": ["pnt", "carleson", "sphere_packing", "pfr", "navier_stokes", "euler"]}
N_BOOT_POOL, SEED_POOL = 1000, 0
ORDER_CSV = Path("results/reframe/repo_order_compare/contrasts.csv")
POOLS_CSV = Path("results/rebuild/fig_repositories/repo_order_pools/contrasts.csv")
TRANSFER_CSV = Path("results/rebuild/transfer/differences.csv")
PDF_STEM = Path("paper/figures/fig_repositories")
PNG_DIR = Path("results/rebuild/fig_repositories")

# one row order and one set of short names in every panel
REPOS = ["pnt", "carleson", "sphere_packing", "pfr", "navier_stokes", "euler"]
SHORT = {"mathlib": "Mathlib", "pnt": "PNT+", "carleson": "Carleson", "sphere_packing": "Sphere packing",
         "pfr": "PFR", "navier_stokes": "Navier–Stokes", "euler": "Euler",
         "pool_human": "Human-written, pooled", "pool_ai": "AI-written, pooled", "pool_all": "All six, pooled"}
GROUP = {"mathlib": "mathlib", "pnt": "human", "carleson": "human", "sphere_packing": "human", "pfr": "human",
         "navier_stokes": "ai", "euler": "ai", "pool_human": "human", "pool_ai": "ai", "pool_all": "all"}
ROWS = ["mathlib"] + REPOS + ["pool_human", "pool_ai", "pool_all"]
# keys of the pooled rows in each source file
ORDER_TABLE = {**{r: r for r in REPOS}, "pool_all": "pooled", "pool_human": "pooled_human", "pool_ai": "pooled_ai"}
TRANSFER_UNIT = {**{r: r for r in REPOS}, "pool_human": "human", "pool_ai": "AI"}
RUN_ALL, RUN_MATHLIB_AREAS = "consensus", "consensus, Mathlib areas only"
# drawn size; the saved PDF is cropped to its contents (style.save), which comes to the full text width, 6.75 in
FIG_WIDTH, FIG_HEIGHT = style.TEXT_WIDTH - 0.11, 2.4


def group_style() -> dict[str, dict]:
    """Colour plus marker per corpus kind: human-written blue circles and AI-written red triangles, as in the
    paper's other authorship figures (``ai_human.group_style``), Mathlib dark-gray diamonds (the control role)."""
    c, m = style.ROLE["control"]
    return {"human": {"color": style.CONTRAST, "marker": "o", "label": "human-written"},
            "ai": {"color": style.HERO, "marker": "^", "label": "AI-written"},
            "mathlib": {"color": c, "marker": m, "label": "Mathlib"},
            "all": {"color": style.COLORS["gray"], "marker": "s", "label": "all six"}}


def _rows(path: Path) -> list[dict]:
    with path.open() as f:
        return list(csv.DictReader(f))


def _ci(s: str) -> tuple[float, float]:
    a, b = s.strip("[]").split(",")
    return float(a), float(b)


def prevalence(path: Path = PROJECTS_CSV) -> dict:
    """Panel A: consensus share of proofs that change area, its 95% interval and the number of proofs."""
    out = {}
    for r in _rows(path):
        if r["labels"] != "consensus" or r["project"] not in SHORT:
            continue
        lo, hi = _ci(r["prevalence_ci"])
        out[r["project"]] = {"value": float(r["prevalence"]), "lo": lo, "hi": hi, "n": int(r["proofs"]),
                             "source": str(path),
                             "field": f"project={r['project']}, labels=consensus: prevalence, prevalence_ci, proofs"}
    return out


def pooled_prevalence(A: dict, pooled_csv: Path = POOLED_CSV, n_boot: int = N_BOOT_POOL,
                      seed: int = SEED_POOL) -> dict:
    """Panel A's pooled rows: the share of the pooled proofs that change area, from each repository's count of
    proofs with a switch (prevalence times proofs in ``projects.csv``), with a 95% percentile bootstrap over the
    pooled proofs (each resample redraws the pooled proofs with replacement, so its share is binomial).  The
    six-repository pool must reproduce ``projects_pooled.csv`` (pool 'research projects', nothing dropped): the
    same share, and an interval within 0.005 of it."""
    import numpy as np

    rng = np.random.default_rng(seed)
    out = {}
    for pool, members in POOL_MEMBERS.items():
        k = n = 0
        for m in members:
            km = A[m]["value"] * A[m]["n"]
            if abs(km - round(km)) > 1e-6:
                raise ValueError(f"{m}: prevalence times proofs is not a whole number of proofs")
            k += round(km)
            n += A[m]["n"]
        draws = rng.binomial(n, k / n, size=n_boot) / n
        lo, hi = (float(x) for x in np.percentile(draws, [2.5, 97.5]))
        out[pool] = {"value": k / n, "lo": lo, "hi": hi, "n": n, "source": str(PROJECTS_CSV),
                     "field": f"labels=consensus, projects {'+'.join(members)}: sum of prevalence*proofs over sum "
                              f"of proofs; 95% percentile bootstrap over pooled proofs ({n_boot} resamples, seed "
                              f"{seed})"}
    if pooled_csv.exists():
        ref = [r for r in _rows(pooled_csv) if r["pool"] == "research projects" and r["dropped"] == "none"][0]
        lo, hi = _ci(ref["prevalence_ci"])
        a = out["pool_all"]
        if int(ref["proofs"]) != a["n"] or abs(float(ref["prevalence"]) - a["value"]) > 1e-9 \
                or abs(lo - a["lo"]) > 0.005 or abs(hi - a["hi"]) > 0.005:
            raise ValueError(f"pooled prevalence does not reproduce {pooled_csv}")
    return out


def _order_rows(path: Path) -> dict:
    return {r["table"]: r for r in _rows(path) if r["labelling"] == "msc2" and r["against"] == "author_extractor"}


def matched(order: Path = ORDER_CSV, pools: Path = POOLS_CSV) -> dict:
    """Panel B: rho_wp of each repository (and pool) over Mathlib's in the repositories' order, 95% interval.
    Rows present in both files must agree (the pools run reproduces the paper's run)."""
    base = _order_rows(order)
    extra = _order_rows(pools) if pools.exists() else {}
    for t, r in base.items():
        if t in extra:
            for k in ("ratio", "ratio_lo", "ratio_hi"):
                if not math.isclose(float(r[k]), float(extra[t][k]), rel_tol=1e-9):
                    raise ValueError(f"{pools} does not reproduce {order} for {t}: {k}")
    out = {}
    for row, table in ORDER_TABLE.items():
        src, rows = (order, base) if table in base else (pools, extra)
        if table not in rows:
            continue
        r = rows[table]
        out[row] = {"value": float(r["ratio"]), "lo": float(r["ratio_lo"]), "hi": float(r["ratio_hi"]),
                    "source": str(src),
                    "field": f"labelling=msc2, table={table}, against=author_extractor: ratio, ratio_lo, ratio_hi"}
    return out


def transfer(path: Path = TRANSFER_CSV) -> dict:
    """Panel C: Mathlib's switch matrix minus the leave-one-project-out matrix, switch-destination log loss in
    bits, with all switches and with steps in areas absent from Mathlib dropped."""
    out: dict = {RUN_ALL: {}, RUN_MATHLIB_AREAS: {}}
    want = {u: row for row, u in TRANSFER_UNIT.items()}
    for r in _rows(path):
        if (r["task"], r["baseline"], r["metric"]) != ("switch", "lopo", "logloss") or r["run"] not in out:
            continue
        if r["unit"] not in want:
            continue
        out[r["run"]][want[r["unit"]]] = {
            "value": float(r["est"]), "lo": float(r["lo"]), "hi": float(r["hi"]), "source": str(path),
            "field": f"unit={r['unit']}, task=switch, baseline=lopo, metric=logloss, run={r['run']}: est, lo, hi"}
    return out


def _err(ax, v, y, lo, hi, gs, filled=True, ms=4.5):
    ax.errorbar(v, y, xerr=[[v - lo], [hi - v]], fmt=gs["marker"], color=gs["color"],
                mfc=gs["color"] if filled else "white", mec=gs["color"], ms=ms, capsize=0, lw=1.1, mew=1.0)


def draw(A: dict, B: dict, C: dict):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    GS = group_style()
    # rows from top to bottom; a gap separates the single corpora from the pooled rows
    y = {}
    pos = 0.0
    for k in ROWS:
        if k == "pool_human":
            pos += 0.5
        y[k] = -pos
        pos += 1
    y_min, y_max = min(y.values()) - 0.6, 0.6
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(FIG_WIDTH, FIG_HEIGHT), layout="constrained", sharey=True,
                                 gridspec_kw={"width_ratios": [1.0, 1.0, 1.15]})
        for ax in axes:
            for k in ROWS[:-1]:
                ax.axhline(y[k] - 0.5, color=style.COLORS["gray_bg"], lw=0.5, zorder=0)
            ax.set_ylim(y_min, y_max)
            ax.tick_params(axis="y", length=0)
        rows_drawn = [k for k in ROWS if k in A or k in B or any(k in C[r] for r in C)]
        axes[0].set_yticks([y[k] for k in rows_drawn], [SHORT[k] for k in rows_drawn], fontsize=8)

        # A: share of proofs that change area, with the number of proofs to the right of each interval
        ax = axes[0]
        for k, r in A.items():
            gs = GS[GROUP[k]]
            _err(ax, 100 * r["value"], y[k], 100 * r["lo"], 100 * r["hi"], gs)
            ax.text(100 * r["hi"] + 2.0, y[k], f"{r['n']:,}", va="center", ha="left", fontsize=6.5,
                    color=style.COLORS["gray_dark"])
        ax.set_xlim(20, 100)
        ax.set_xticks([20, 40, 60, 80, 100])
        ax.set_xlabel("Proofs that change area (%)", fontsize=9)

        # B: matched ratio over Mathlib (repositories' step order), reference line at 1
        ax = axes[1]
        ax.axvline(1.0, **style.REFERENCE_LINE, zorder=0)
        for k, r in B.items():
            _err(ax, r["value"], y[k], r["lo"], r["hi"], GS[GROUP[k]])
        ax.set_xlabel(r"Matched ratio $\rho_{\mathrm{wp}}$ / Mathlib", fontsize=9)
        ax.text(1.0, y["mathlib"], "Mathlib = 1", ha="center", va="center", fontsize=6.5,
                color=style.COLORS["gray_dark"], bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8})

        # C: Mathlib's switch matrix minus leave-one-project-out, switch-destination log loss (bits)
        ax = axes[2]
        ax.axvline(0.0, **style.REFERENCE_LINE, zorder=0)
        dy = 0.17
        for run, off, filled in ((RUN_ALL, dy, True), (RUN_MATHLIB_AREAS, -dy, False)):
            for k, r in C[run].items():
                _err(ax, r["value"], y[k] + off, r["lo"], r["hi"], GS[GROUP[k]], filled=filled, ms=4)
        ax.set_xlabel("Mathlib − leave-one-out log loss (bits)", fontsize=9)
        ax.text(0.0, y["mathlib"], "0: equal", ha="center", va="center", fontsize=6.5,
                color=style.COLORS["gray_dark"], bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8})
        gray = style.COLORS["gray_dark"]
        handles = [Line2D([], [], marker=GS[g]["marker"], color=GS[g]["color"], ls="")
                   for g in ("mathlib", "human", "ai")]
        handles += [Line2D([], [], marker="o", color=gray, ls=""),
                    Line2D([], [], marker="o", color=gray, mfc="white", ls="")]
        labels = [GS[g]["label"] for g in ("mathlib", "human", "ai")]
        labels += ["C: all switches", "C: areas absent from Mathlib dropped"]
        fig.legend(handles, labels, loc="outside upper center", ncol=5, frameon=False, fontsize=7.5,
                   handletextpad=0.1, columnspacing=1.0)
        style.panel_labels(axes, xs=[-0.62, -0.06, -0.06], y=1.0)
    return fig


def values(A: dict, B: dict, C: dict) -> list[dict]:
    """Every plotted number with its source file and field, one entry per point."""
    out = []
    for k, r in A.items():
        out.append({"panel": "A", "row": SHORT[k], "quantity": "share of proofs that change area", **r})
    for k, r in B.items():
        out.append({"panel": "B", "row": SHORT[k],
                    "quantity": "rho_wp over Mathlib's rho_wp (author order, extractor rule)", **r})
    for run, name in ((RUN_ALL, "all switches"), (RUN_MATHLIB_AREAS, "areas absent from Mathlib dropped")):
        for k, r in C[run].items():
            out.append({"panel": "C", "row": SHORT[k],
                        "quantity": f"Mathlib minus leave-one-project-out switch log loss, bits ({name})", **r})
    return out


def build(pdf_stem: Path = PDF_STEM, png_dir: Path = PNG_DIR) -> dict:
    A, B, C = prevalence(), matched(), transfer()
    A.update(pooled_prevalence(A))
    fig = draw(A, B, C)
    style.save(fig, pdf_stem, png=False)
    png_dir.mkdir(parents=True, exist_ok=True)
    style.save(fig, png_dir / pdf_stem.name, png=True)
    (png_dir / f"{pdf_stem.name}.pdf").unlink(missing_ok=True)
    style.check(fig, png_dir / pdf_stem.name)
    vals = {"figure": str(pdf_stem.with_suffix(".pdf")), "font": style.font_in_use(), "points": values(A, B, C)}
    (png_dir / f"{pdf_stem.name}.json").write_text(json.dumps(vals, indent=1))
    return vals


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=PDF_STEM, help="stem of the vector PDF")
    ap.add_argument("--png-dir", type=Path, default=PNG_DIR)
    a = ap.parse_args(argv)
    v = build(a.out, a.png_dir)
    print(f"{len(v['points'])} points written; font {v['font']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
