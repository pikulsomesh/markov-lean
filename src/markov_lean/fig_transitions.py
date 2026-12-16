"""Main-text figure of the area transitions in Mathlib proofs (Claude consensus labels), four panels.

    PYTHONPATH=src python -m markov_lean.fig_transitions \\
        --mathlib-labels data/pilot3/judge_labels.parquet --mathlib-steps data/pilot3/sample_steps.parquet \\
        --ref results/robustness/transition_structure \\
        --figure paper/figures/fig_transitions --out results/rebuild/fig_transitions

Every number comes from ``transition_structure``: the Mathlib corpus is built as its ``run()`` builds it
(``claude_corpora``, consensus of the two Claude judges, every proof with two or more labelled steps) and
``structure()`` is run with the same settings (1,000 bootstrap resamples of proofs, 200 for betweenness,
10 within-proof shuffles, seed 0). The transition counts N are not saved by that analysis, so they are
recomputed here; before drawing, the recomputed potentials, switch shares, betweenness, clusters, mixing
curve and share of asymmetry explained are checked against ``areas.csv``, ``mixing.csv`` and
``summary.json`` in ``--ref``, and the run stops if any of them differs.

Terms (as in ``transition_structure``). An *area* is the two-digit Mathematics Subject Classification
(MSC 2020) code of a proof step's goal; only the 22 *core* areas (0.5% or more of the labelled steps) are
kept. A *switch* is a move between two consecutive labelled steps whose areas differ; N[a, b] counts moves
a -> b.

* Panel A: the switch matrix Q, Q[a, b] = N[a, b] / sum over c != a of N[a, c] (diagonal excluded), i.e. the
  distribution of the destination area given that a proof leaves a. Rows and columns in the same order: the
  two clusters of ``areas.csv`` (spectral clustering of the symmetrised switch counts), then potential
  (descending) within each cluster, as ``transition_structure.draw`` orders them. Beside each row, its
  support: the number of switches out of that area.
* Panel B: the Hodge potential phi of each area with its 95% bootstrap interval (phi_lo, phi_hi), in the
  order of panel A; phi_b - phi_a approximates the log-odds of a switch a -> b rather than b -> a. The note
  gives the share of the pairwise asymmetry the potential explains (weighted R^2) with its interval.
* Panel C: the mixing curve, the average total-variation distance between the area k labelled steps later
  (given the current area) and the overall mix of areas, for lags k = 1 to 10: observed (with its 95%
  bootstrap band), predicted by the first-order chain (P^k) and under the within-proof shuffle.
* Panel D: each core area's share of switch endpoints against its betweenness on the directed switch graph
  with edge length -log Q[a, b]; marker shape and colour give the cluster.

Outputs: ``<figure>.pdf`` (vector, at print size), ``<out>/fig_transitions.png`` (a quick-look raster) and
``<out>/fig_transitions.json`` (every plotted number and the reproduction check).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import transition_structure as ts

N_BOOT, N_BOOT_CLUSTER, N_SHUFFLE, SEED = 1000, 200, 10, 0
TOL = 1e-9
LABEL_PT = 6.5          # tick labels of the 22 areas (the densest text in the figure)
N_TOP_SHARE, N_TOP_BETWEEN = 4, 3    # panel D labels: top areas by switch share and by betweenness
MIN_LABEL_SHARE = 3.5   # panel D also labels every area with at least this share of switch endpoints (%)
PRINT_SHARE = 0.30      # panel A prints the share in cells of at least this value
# areas the main text names by potential (Section 4); panel B sets their names in bold
NAMED_AREAS = ("03", "06", "26", "11", "60", "14", "18", "13", "28")
# group names: the grouping is spectral clustering of the Claude consensus labels, which judges of other families
# do not reproduce, so the figure names it as the Claude labels' grouping rather than as a property of Mathlib
GROUP_HEADER = "Claude-label groups:"
GROUP_NAMES = {"Analysis side": "analysis", "Algebra side": "other areas"}
# panel D label offsets in points (default (3, 2)), set by eye so that no two labels overlap
D_OFFSETS = {"13": (-10, 1), "06": (-10, -7), "03": (4, 0), "12": (4, -4), "05": (-10, 0), "46": (4, -7)}


class ReproductionError(RuntimeError):
    """The recomputed numbers differ from the saved results of ``transition_structure``."""


# ----------------------------------------------------------------------------- data

def mathlib_structure(labels: str, steps: str, *, n_boot: int = N_BOOT, n_boot_cluster: int = N_BOOT_CLUSTER,
                      n_shuffle: int = N_SHUFFLE, seed: int = SEED, log=print) -> ts.Structure:
    """``structure()`` of the Mathlib consensus corpus, built and run exactly as ``transition_structure.run``."""
    corp = ts.claude_corpora("mathlib", ".", {"labels": labels, "steps": steps}, log)
    c = corp["Claude consensus"]
    return ts.structure(c, n_boot=n_boot, n_boot_cluster=n_boot_cluster, n_shuffle=n_shuffle, seed=seed, log=log)


def check_against(s: ts.Structure, ref: str | Path, tol: float = TOL) -> dict:
    """Compare the recomputed structure with ``areas.csv``, ``mixing.csv`` and ``summary.json`` in ``ref``;
    return the largest absolute difference per quantity, or raise ``ReproductionError`` listing them."""
    ref = Path(ref)
    areas = pd.read_csv(ref / "areas.csv", dtype={"area": str}).set_index("area")
    mixing = pd.read_csv(ref / "mixing.csv")
    summ = json.loads((ref / "summary.json").read_text())["structure"]["mathlib / Claude consensus"]
    tab = s.table.set_index("area")
    diffs, bad = {}, []
    if sorted(tab.index) != sorted(areas.index):
        raise ReproductionError(f"core areas differ: recomputed {sorted(tab.index)}, saved {sorted(areas.index)}")
    tab = tab.loc[areas.index]
    if not (tab["cluster"].to_numpy() == areas["cluster"].to_numpy()).all():
        bad.append("cluster labels")
    diffs["cluster_mismatches"] = int((tab["cluster"].to_numpy() != areas["cluster"].to_numpy()).sum())
    for col in ("phi", "phi_lo", "phi_hi", "switch_share", "betweenness"):
        d = float(np.nanmax(np.abs(tab[col].to_numpy(float) - areas[col].to_numpy(float))))
        diffs[col] = d
        if not d <= tol:
            bad.append(f"{col} (max difference {d:.3g})")
    mix = pd.DataFrame(s.extra["mixing"]).set_index("lag").loc[mixing["lag"]]
    for col in ("observed", "chain", "shuffle", "observed_lo", "observed_hi"):
        d = float(np.nanmax(np.abs(mix[col].to_numpy(float) - mixing[col].to_numpy(float))))
        diffs["mixing_" + col] = d
        if not d <= tol:
            bad.append(f"mixing {col} (max difference {d:.3g})")
    for key, mine, theirs in (("potential_r2", [s.extra["potential_r2"]], [summ["potential_r2"]]),
                              ("potential_r2_ci", s.extra["potential_r2_ci"], summ["potential_r2_ci"]),
                              ("pairs_in_potential", [s.extra["pairs_in_potential"]], [summ["pairs_in_potential"]])):
        d = float(np.max(np.abs(np.asarray(mine, float) - np.asarray(theirs, float))))
        diffs[key] = d
        if not d <= tol:
            bad.append(f"{key} (max difference {d:.3g})")
    if bad:
        raise ReproductionError("recomputed numbers differ from " + str(ref) + ": " + "; ".join(bad))
    return diffs


def area_order(table: pd.DataFrame) -> np.ndarray:
    """Row positions of ``table`` by cluster, then potential descending (as ``transition_structure.draw``)."""
    t = table.assign(_phi=table["phi"].fillna(-9))
    return t.sort_values(["cluster", "_phi"], ascending=[True, False], kind="stable").index.to_numpy()


def switch_matrix(N: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Q (diagonal excluded, rows renormalised) and each row's support (number of switches out)."""
    off = np.asarray(N, float).copy()
    np.fill_diagonal(off, 0)
    return ts.row_norm(off), off.sum(1)


def label_set(table: pd.DataFrame, n_share: int = N_TOP_SHARE, n_between: int = N_TOP_BETWEEN,
              min_share: float = MIN_LABEL_SHARE) -> list:
    top = list(table.nlargest(n_share, "switch_share")["area"])
    top += [a for a in table.nlargest(n_between, "betweenness")["area"] if a not in top]
    top += [a for a in table.loc[100 * table["switch_share"] >= min_share, "area"] if a not in top]
    return top


def panel_data(s: ts.Structure) -> dict:
    """Every number the four panels plot, in plotting order."""
    tab = s.table.reset_index(drop=True)
    order = area_order(tab)
    t = tab.loc[order].reset_index(drop=True)
    N = np.asarray(s.extra["_N"], float)[np.ix_(order, order)]
    Q, support = switch_matrix(N)
    cl = t["cluster"].to_numpy(int)
    names = ts.cluster_names(s)
    mix = pd.DataFrame(s.extra["mixing"])
    return {
        "areas": list(t["area"]), "names": list(t["name"]), "cluster": cl.tolist(), "cluster_names": names,
        "order": "clusters of areas.csv (0 first), then potential descending within each cluster; "
                 "the same order in panels A and B",
        "A": {"Q": Q, "support_switches_out": support, "switches_total": float(support.sum()),
              "cluster_boundaries_after_row": np.flatnonzero(np.diff(cl)).tolist(),
              "definition": "Q[a, b] = N(a->b) / sum over c != a of N(a->c); rows = area before the switch"},
        "B": {"phi": t["phi"].to_numpy(float), "phi_lo": t["phi_lo"].to_numpy(float),
              "phi_hi": t["phi_hi"].to_numpy(float), "order": "same as panel A",
              "share_of_asymmetry_explained": s.extra["potential_r2"],
              "share_of_asymmetry_explained_ci": list(s.extra["potential_r2_ci"]),
              "pairs_in_potential": s.extra["pairs_in_potential"]},
        "C": {k: mix[k].to_numpy(float) for k in ("lag", "observed", "observed_lo", "observed_hi", "chain",
                                                  "shuffle")},
        "D": {"switch_share_percent": 100 * t["switch_share"].to_numpy(float),
              "betweenness": t["betweenness"].to_numpy(float), "labelled": label_set(t)},
    }


# ----------------------------------------------------------------------------- figure

def _ax(fig, l, b, w, h):
    """Axes placed in inches from the bottom-left corner of the figure."""
    W, H = fig.get_size_inches()
    return fig.add_axes([l / W, b / H, w / W, h / H])


def draw(d: dict, pdf_stem: str | Path, png: str | Path | None = None, colour_checks: str | Path | None = None):
    import matplotlib
    import matplotlib.patches
    import matplotlib.pyplot as plt
    from matplotlib.colors import LogNorm

    from . import style

    K = len(d["areas"])
    lab = [f"{a} {n}" for a, n in zip(d["areas"], d["names"])]
    cl = np.asarray(d["cluster"])
    roles = [style.ROLE["result"], style.ROLE["baseline"], style.ROLE["control"], style.ROLE["secondary"]]
    W, H = style.TEXT_WIDTH, 4.9
    with style.context():
        fig = plt.figure(figsize=(W, H))
        # ---------------------------------------------------------------- A: switch matrix
        cell = 2.29 / K      # the matrix is 2.29 in square whatever the number of areas
        a_l, a_b = 1.2, 2.33
        axA = _ax(fig, a_l, a_b, cell * K, cell * K)
        Q = np.array(d["A"]["Q"], float)
        M = np.ma.masked_array(Q, mask=np.eye(K, dtype=bool))
        cmap = style.seq_cmap()
        cmap = cmap.with_extremes(bad="white", under=cmap(0.0))
        im = axA.imshow(np.ma.masked_where(np.eye(K, dtype=bool) | (Q <= 0), np.maximum(M.filled(1), 1e-4)),
                        cmap=cmap, norm=LogNorm(vmin=1e-3, vmax=1), aspect="equal", interpolation="nearest")
        # cells with no switch at all: a flat grey under the colour map (the colour map's own low end is lighter)
        none = np.where((Q <= 0) & ~np.eye(K, dtype=bool), 1.0, np.nan)
        axA.imshow(none, cmap=matplotlib.colors.ListedColormap([style.COLORS["gray_light"]]), vmin=0, vmax=1,
                   aspect="equal", interpolation="nearest", zorder=0)
        for i, j in zip(*np.nonzero(Q >= PRINT_SHARE)):
            axA.text(j, i, f"{100 * Q[i, j]:.0f}", ha="center", va="center", fontsize=4.6, color="white",
                     zorder=4)
        axA.set_yticks(range(K), lab, fontsize=LABEL_PT)
        axA.set_xticks(range(K), d["areas"], rotation=90, fontsize=LABEL_PT)
        axA.tick_params(length=1.5, pad=1)
        axA.set_xlabel("Area after the switch (code, same order as rows)", fontsize=8, labelpad=2)
        axA.set_ylabel("Area before the switch", fontsize=8, labelpad=2)
        for e in np.asarray(d["A"]["cluster_boundaries_after_row"]) + 0.5:
            axA.axhline(e, color="black", lw=1.0)
            axA.axvline(e, color="black", lw=1.0)
        gnames = [GROUP_NAMES.get(n, n) for n in d["cluster_names"]]
        axA.text(-0.9, -0.9, GROUP_HEADER, ha="right", va="bottom", fontsize=7, color=style.COLORS["gray_dark"])
        for g, name in enumerate(gnames):
            idx = np.flatnonzero(cl == g)
            axA.text(idx.mean(), -0.9, name, ha="center", va="bottom", fontsize=7.5, color=roles[g][0],
                     fontweight="bold")
        for sp in axA.spines.values():
            sp.set_visible(True)
            sp.set_linewidth(0.6)
        # row support beside the rows
        axS = _ax(fig, a_l + cell * K + 0.04, a_b, 0.36, cell * K)
        axS.set_ylim(K - 0.5, -0.5)
        axS.set_xlim(0, 1)
        axS.axis("off")
        for i, v in enumerate(d["A"]["support_switches_out"]):
            axS.text(0.95, i, f"{int(round(v)):,}", ha="right", va="center", fontsize=LABEL_PT)
        axS.text(0.95, -0.9, "Switches\nout", ha="right", va="bottom", fontsize=6.5)
        cax = _ax(fig, a_l + cell * K + 0.44, a_b + 0.35, 0.07, cell * K - 0.7)
        cb = fig.colorbar(im, cax=cax, extend="min")
        cb.set_ticks([1e-3, 1e-2, 1e-1, 1], labels=["0.1%", "1%", "10%", "100%"], fontsize=LABEL_PT)
        cb.ax.minorticks_off()
        # Label above the bar, so that it is not read as the y label of panel B.
        fig.text((a_l + cell * K + 0.44) / W, (a_b + cell * K - 0.3) / H, "Share of\nrow's\nswitches",
                 fontsize=LABEL_PT, va="bottom", ha="left", linespacing=1.0)
        cb.outline.set_linewidth(0.5)
        gx = a_l + cell * K + 0.44
        fig.patches.append(matplotlib.patches.Rectangle((gx / W, (a_b + 0.06) / H), 0.07 / W, 0.07 / H,
                                                        transform=fig.transFigure, facecolor=style.COLORS["gray_light"],
                                                        edgecolor="none"))
        fig.text((gx + 0.1) / W, (a_b + 0.095) / H, "none\nobserved", fontsize=LABEL_PT, va="center", ha="left",
                 linespacing=1.0)
        # ---------------------------------------------------------------- B: potentials
        axB = _ax(fig, 5.62, a_b, W - 5.62 - 0.15, cell * K)
        phi, lo, hi = (np.asarray(d["B"][k], float) for k in ("phi", "phi_lo", "phi_hi"))
        y = np.arange(K)
        for g, name in enumerate(gnames):
            col, mk = roles[g]
            sel = cl == g
            axB.errorbar(phi[sel], y[sel], xerr=[phi[sel] - lo[sel], hi[sel] - phi[sel]], fmt=mk, color=col,
                         ms=3.2, lw=0.9, capsize=0, label=name)
        axB.axvline(0, **style.REFERENCE_LINE)
        axB.set_ylim(K - 0.5, -0.5)
        axB.set_yticks(y, lab, fontsize=LABEL_PT)
        for t, a in zip(axB.get_yticklabels(), d["areas"]):
            if a in NAMED_AREAS:
                t.set_fontweight("bold")
        axB.tick_params(axis="y", length=1.5, pad=1)
        axB.tick_params(axis="x", labelsize=7)
        axB.set_xlabel("Potential (ln odds; weighted mean 0)", fontsize=8, labelpad=2)
        for e in np.asarray(d["A"]["cluster_boundaries_after_row"]) + 0.5:
            axB.axhline(e, color=style.COLORS["gray_light"], lw=0.6)
        r2, (r2lo, r2hi) = d["B"]["share_of_asymmetry_explained"], d["B"]["share_of_asymmetry_explained_ci"]
        axB.text(1.0, 1.02, f"Share of pairwise asymmetry\nexplained: {r2:.2f} [{r2lo:.2f}, {r2hi:.2f}]",
                 transform=axB.transAxes, fontsize=6.5, ha="right", va="bottom")
        # ---------------------------------------------------------------- C: mixing curve
        C = d["C"]
        axC = _ax(fig, 0.72, 0.42, 2.45, 1.32)
        col, mk = style.ROLE["result"]
        axC.fill_between(C["lag"], C["observed_lo"], C["observed_hi"], color=col, alpha=0.25, lw=0)
        axC.plot(C["lag"], C["observed"], marker=mk, color=col, ms=3, label="Observed (95% interval)")
        col, mk = style.ROLE["baseline"]
        axC.plot(C["lag"], C["chain"], marker=mk, color=col, ms=3, ls="--", label="First-order chain")
        col, mk = style.ROLE["control"]
        axC.plot(C["lag"], C["shuffle"], marker=mk, color=col, ms=3, ls=":", label="Within-proof shuffle")
        axC.set_xticks(np.asarray(C["lag"], int))
        axC.tick_params(labelsize=7)
        axC.set_xlabel("Lag k (labelled steps)", fontsize=8, labelpad=2)
        axC.set_ylabel("Average total-variation distance\nto the overall area mix", fontsize=8, labelpad=2)
        axC.legend(frameon=False, fontsize=6.5, loc="lower left", handlelength=2.2, borderaxespad=0.2)
        # ---------------------------------------------------------------- D: hubs and bridges
        D = d["D"]
        axD = _ax(fig, 4.15, 0.42, W - 4.15 - 0.21, 1.32)
        x, yb = np.asarray(D["switch_share_percent"], float), np.asarray(D["betweenness"], float)
        for g, name in enumerate(gnames):
            col, mk = roles[g]
            sel = cl == g
            axD.scatter(x[sel], yb[sel], marker=mk, color=col, s=16, lw=0,
                        label=f"{name[0].upper()}{name[1:]} (Claude-label group)" if g == 0 else name[0].upper() + name[1:],
                        zorder=3)
        for a in D["labelled"]:
            i = d["areas"].index(a)
            axD.annotate(a, (x[i], yb[i]), fontsize=7, xytext=D_OFFSETS.get(a, (3, 2)), textcoords="offset points")
        axD.set_xlim(0, None)
        axD.set_ylim(-0.006, None)
        axD.tick_params(labelsize=7)
        axD.set_xlabel("Share of switch endpoints (%)", fontsize=8, labelpad=2)
        axD.set_ylabel("Betweenness", fontsize=8, labelpad=2)
        axD.legend(frameon=False, fontsize=6.5, loc="upper left", handletextpad=0.1, borderaxespad=0.2)
        # ---------------------------------------------------------------- panel letters
        for letter, (xi, yi) in {"A": (0.02, H - 0.05), "B": (4.5, H - 0.05), "C": (0.02, 1.95),
                                 "D": (3.55, 1.95)}.items():
            fig.text(xi / W, yi / H, letter, fontweight="bold", fontsize=style.LETTER_PT, va="top", ha="left")
        out = style.save(fig, pdf_stem, png=False)
        if png:
            Path(png).parent.mkdir(parents=True, exist_ok=True)
            with plt.rc_context(style.rc()):
                fig.savefig(png, dpi=200, bbox_inches="tight", pad_inches=0.02)
            out.append(Path(png))
        if colour_checks:
            out += style.check(fig, Path(colour_checks) / "fig_transitions")
        plt.close(fig)
    return out


# ----------------------------------------------------------------------------- command

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mathlib-labels", required=True)
    ap.add_argument("--mathlib-steps", required=True)
    ap.add_argument("--ref", default="results/robustness/transition_structure")
    ap.add_argument("--figure", default="paper/figures/fig_transitions")
    ap.add_argument("--out", default="results/rebuild/fig_transitions")
    ap.add_argument("--colour-checks", default=None, help="folder for grayscale and deuteranopia copies to look at")
    a = ap.parse_args(argv)
    s = mathlib_structure(a.mathlib_labels, a.mathlib_steps)
    diffs = check_against(s, a.ref)
    print("reproduces", a.ref, "(largest absolute differences):", json.dumps(diffs))
    d = panel_data(s)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    files = draw(d, a.figure, out / "fig_transitions.png", a.colour_checks)
    from . import style

    args = sys.argv[1:] if argv is None else argv
    rec = {"command": "PYTHONPATH=src python -m markov_lean.fig_transitions " + " ".join(args),
           "inputs": "Mathlib pilot steps and Claude labels from branch mac-results "
                     "(results/pilot3/judge/sample_steps.parquet, results/pilot3/judge/labels.parquet)",
           "corpus": "Mathlib, Claude consensus labels (transition_structure.claude_corpora)",
           "settings": {"n_boot": N_BOOT, "n_boot_cluster": N_BOOT_CLUSTER, "n_shuffle": N_SHUFFLE, "seed": SEED},
           "reproduction_check": {"reference": str(a.ref), "tolerance": TOL, "max_abs_difference": diffs},
           "font": style.font_in_use(), "files": [str(f) for f in files], **d}
    (out / "fig_transitions.json").write_text(json.dumps(ts._jsonable(rec), indent=1))
    print("wrote", ", ".join(str(f) for f in files), "and", out / "fig_transitions.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
