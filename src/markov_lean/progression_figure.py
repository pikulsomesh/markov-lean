"""Figure 3 of the paper (the main result): how the measured area coherence changes as each source of apparent
order is removed, as the labeller's reading context changes, and along the goal tree, and what an expert's blind
labels do to the switch rate.

    PYTHONPATH=src python -m markov_lean.progression_figure [--out paper/figures/fig_progression]

Reads only committed result files (no API call, no labels recomputed):

* ``results/reframe/annotation_matrix/label_sets.csv`` and ``pairs.csv`` (``markov_lean.annotation_matrix``):
  the consensus raw and within-proof matched ratios, and the same-proof contrasts between whole-proof and one-goal
  labels of one judge (Haiku's contexts D and E against A on the 2,000 proofs that have them);
* ``results/review3/confound/summary.json`` (``markov_lean.confound``): the classifier-adjusted ratio;
* ``results/reframe/tree_edges/edge_types.csv`` (``markov_lean.tree_edges``): calibrated ratios by goal-tree
  relation;
* ``results/reframe/tree_edges_contexts_de/summary.csv`` (``markov_lean.tree_edges_contexts --set de``): the
  calibrated tree-edge ratio of Haiku's labels in five reading contexts (A to E) on the same 2,000 proofs;
* ``results/reframe/blind_check/summary.json`` (``markov_lean.blind_check``): the judges' adjacent switch rate and
  the rate corrected with one expert's labels of the goal alone (exact 95% intervals).

Writes ``<out>.pdf`` and ``.png`` and a ``<out>.json`` with every plotted value and interval, so a number in the
caption or text can be checked against what was drawn.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from . import style

AM = Path("results/reframe/annotation_matrix")
CONFOUND = Path("results/review3/confound/summary.json")
TREE = Path("results/reframe/tree_edges/edge_types.csv")
TREE_CTX = Path("results/reframe/tree_edges_contexts_de/summary.csv")
BLIND = Path("results/reframe/blind_check/summary.json")
ENVELOPE = (0.745, 1.011)   # no-order envelope of the consensus rho_wp: results/error_persistence/REPORT.md, Part 3
# r24: the central setting (measured point rates) drawn darker inside the full range: means of the three goal-only
# labellers, results/error_persistence/no_order_null.csv (claude, central: 0.923, 0.935, 0.946)
ENVELOPE_CENTRAL = (0.923, 0.946)
ENVELOPE_ROW = 1             # the row of panel A that the envelope applies to (consensus_steps: the rho_wp row)


def _ci(s: str) -> tuple[float, float]:
    a, b = s.strip("[]").split(",")
    return float(a), float(b)


def _rows(path: Path) -> list[dict]:
    with path.open() as f:
        return list(csv.DictReader(f))


def consensus_steps(am: Path = AM, confound: Path = CONFOUND) -> list[dict]:
    ls = {r["key"]: r for r in _rows(am / "label_sets.csv")}
    c = ls["consensus/A"]
    cal = json.loads(confound.read_text())["calibrated"]["judge/classifier@all3"]
    return [
        {"label": "Raw ratio\n(against shuffle)", "value": float(c["raw_macro"]), "ci": _ci(c["raw_macro_ci"])},
        {"label": "Matched within\nproof ($\\rho_{\\mathrm{wp}}$)", "value": float(c["rho_wp_all3"]),
         "ci": _ci(c["rho_wp_all3_ci"])},
        {"label": "Over a goal-only\nclassifier", "value": float(cal["ratio"]), "ci": tuple(cal["ci"])},
    ]


# (judge label, whole-proof key, [(context, one-goal key)]) ; each contrast is on the proofs both label sets share
CONTEXT_ROWS = [
    ("Haiku", "haiku/A", [("B", "haiku/B"), ("C", "haiku/C")]),
    ("Haiku ", "haiku/A", [("D", "haiku/D"), ("E", "haiku/E")]),
    ("Sonnet", "sonnet/A", [("B", "sonnet/B"), ("C", "sonnet/C")]),
    ("StepFun", "step/A-nh", [("C", "step/C")]),
    ("StepFun ", "step/A-og", [("B", "step/B")]),
]


def context_contrasts(am: Path = AM) -> list[dict]:
    pairs = {(r["a"], r["b"]): r for r in _rows(am / "pairs.csv")}
    out = []
    for judge, whole, ones in CONTEXT_ROWS:
        for ctx, key in ones:
            r = pairs.get((whole, key)) or pairs.get((key, whole))
            if r is None:
                continue
            flip = r["a"] == key
            a, b = ("b", "a") if flip else ("a", "b")
            out.append({"judge": judge.strip(), "context": ctx, "proofs": int(float(r["proofs"])),
                        "whole": float(r[f"rho_{a}"]), "whole_ci": _ci(r[f"rho_{a}_ci"]),
                        "one_goal": float(r[f"rho_{b}"]), "one_goal_ci": _ci(r[f"rho_{b}_ci"]),
                        "ratio": float(r["rho_ratio"]) if not flip else 1 / float(r["rho_ratio"]),
                        "ratio_ci": _ci(r["rho_ratio_ci"]) if not flip else
                        tuple(sorted(1 / x for x in _ci(r["rho_ratio_ci"])))})
    return out


# r27: the main-text figure keeps the tree edge and the two relations that bound it; the continuation, split and
# branch rows stay in Figure tree (Appendix goal_tree).
TREE_ROWS = [("A+B", "Tree edge"), ("C", "Siblings"), ("F", "Trace pair, no edge")]


TREE_CTX_ROWS = [("haiku_A", "Haiku edge, A", "A"), ("haiku_B", "Haiku edge, B", "B"),
                 ("haiku_C", "Haiku edge, C", "C"), ("haiku_D", "Haiku edge, D", "D"),
                 ("haiku_E", "Haiku edge, E", "E")]


def tree_relations(path: Path = TREE, ctx_path: Path = TREE_CTX) -> list[dict]:
    rows = {r["type"]: r for r in _rows(path)}
    out = [{"type": t, "label": lab, "value": float(rows[t]["calibrated"]),
            "ci": (float(rows[t]["calibrated_ci_lo"]), float(rows[t]["calibrated_ci_hi"])),
            "pairs": int(rows[t]["pairs"])} for t, lab in TREE_ROWS if t in rows]
    if ctx_path.exists():
        ctx = {r["context"]: r for r in _rows(ctx_path)}
        out += [{"type": f"ctx{c}", "context": c, "label": lab, "value": float(ctx[k]["calibrated"]),
                 "ci": _ci(ctx[k]["calibrated_ci"]), "pairs": int(ctx[k]["tree_edge_pairs"])}
                for k, lab, c in TREE_CTX_ROWS if k in ctx]
    return out


def expert_rates(path: Path = BLIND) -> list[dict]:
    """The judges' adjacent switch rate (consensus, all Mathlib moves) and the rate corrected with one expert's
    labels of the goal alone: all sampled pairs, and the pairs with no step the expert marked unsure (exact
    intervals)."""
    S = json.loads(path.read_text())
    return [
        {"label": "Judges\n(consensus)", "value": float(S["judge_switch_rate"]), "ci": None},
        {"label": "Expert,\ngoal alone", "value": float(S["corrected"]["rate"]),
         "ci": tuple(S["corrected"]["exact_ci"])},
        {"label": "Expert,\nsure steps", "value": float(S["corrected_sure_only"]["rate"]),
         "ci": tuple(S["corrected_sure_only"]["exact_ci"])},
    ]


def _markers(red, blue, dark, red_light):
    # context -> (marker, colour, filled); A to C as before, D and E added for the Dec 15 Haiku run
    return {"A": ("o", red, True), "B": ("s", blue, True), "C": ("^", dark, False),
            "D": ("D", red_light, True), "E": ("s", blue, False)}


def draw(A: list[dict], B: list[dict], C: list[dict], D: list[dict] | None = None):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    red, blue, dark = style.COLORS["red"], style.COLORS["blue"], style.COLORS["gray_dark"]
    MK = _markers(red, blue, dark, style.COLORS["red_light"])
    n = 4 if D else 3
    with style.context():
        fig, axes = plt.subplots(1, n, figsize=(style.TEXT_WIDTH, 3.4), layout="constrained",
                                 gridspec_kw={"width_ratios": [0.85, 1.1, 1.0, 0.7][:n]})
        xlim = (0.6, 1.12)
        for ax in axes[:3]:
            ax.axvline(1, **style.REFERENCE_LINE)
            ax.set_xlim(*xlim)
            ax.set_xticks([0.6, 0.8, 1.0])
            ax.set_xlabel("Switch ratio")
            ax.tick_params(axis="y", length=0, labelsize=8)

        def band(ax, y0, y1, central_only=False):
            if not central_only:
                ax.fill_betweenx([y0, y1], *ENVELOPE, color=style.COLORS["gray_bg"], lw=0, zorder=0)
            ax.fill_betweenx([y0, y1], *ENVELOPE_CENTRAL, color=style.COLORS["gray_light"], lw=0, zorder=0)

        ax = axes[0]
        ys = list(range(len(A)))[::-1]
        # the no-order range is a range of rho_wp, so the band spans only the rho_wp row
        y_wp = ys[ENVELOPE_ROW]
        band(ax, y_wp - 0.42, y_wp + 0.42)
        for y, r in zip(ys, A):
            ax.errorbar(r["value"], y, xerr=[[r["value"] - r["ci"][0]], [r["ci"][1] - r["value"]]], fmt="o",
                        color=red, ms=5, capsize=0, lw=1.2)
            ax.text(r["value"], y + 0.22, f"{r['value']:.2f}", ha="center", va="bottom", fontsize=8, color=red)
        ax.set_yticks(ys, [r["label"] for r in A])
        ax.set_ylim(-0.6, len(A) - 0.3)
        ax.text(ENVELOPE[0] + 0.005, y_wp - 0.40, "no order", fontsize=7, color=style.COLORS["gray_dark"],
                va="bottom")

        ax = axes[1]
        ys = list(range(len(B)))[::-1]
        # r27: the consensus no-order range at measured error rates, drawn as a reference for every row
        band(ax, -0.6, len(B) - 0.4, central_only=True)
        for y, r in zip(ys, B):
            ax.plot([r["whole"], r["one_goal"]], [y, y], color=style.COLORS["gray_light"], lw=1, zorder=1)
            ax.errorbar(r["whole"], y, xerr=[[r["whole"] - r["whole_ci"][0]], [r["whole_ci"][1] - r["whole"]]],
                        fmt="o", color=red, ms=5, capsize=0, lw=1.2, zorder=3)
            mk, col, filled = MK[r["context"]]
            ax.errorbar(r["one_goal"], y,
                        xerr=[[r["one_goal"] - r["one_goal_ci"][0]], [r["one_goal_ci"][1] - r["one_goal"]]],
                        fmt=mk, color=col, mfc=col if filled else "white", ms=5 if mk != "D" else 4.5, capsize=0,
                        lw=1.2, zorder=3)
        # r24: rows named by the context pair they compare, so no two rows share a label
        ax.set_yticks(ys, [f"{r['judge']}, A vs {r['context']} ({r['proofs']:,})" for r in B])
        ax.set_ylim(-0.6, len(B) - 0.4)
        names = {"A": "A whole proof", "B": "B one goal", "C": "C one goal, statement hidden",
                 "D": "D goal and two neighbours", "E": "E goal and cited lemma names"}
        fig.legend([Line2D([], [], marker=MK[c][0], color=MK[c][1], mfc=MK[c][1] if MK[c][2] else "white", ls="")
                    for c in "ABCDE"], [names[c] for c in "ABCDE"],
                   loc="outside upper center", ncol=5, frameon=False, fontsize=7, handletextpad=0.1,
                   columnspacing=0.8)

        ax = axes[2]
        ys = list(range(len(C)))[::-1]
        for y, r in zip(ys, C):
            xerr = [[r["value"] - r["ci"][0]], [r["ci"][1] - r["value"]]]
            if "context" in r:   # Haiku's tree edges by reading context, markers as in panel B
                mk, col, filled = MK[r["context"]]
                ax.errorbar(r["value"], y, xerr=xerr, fmt=mk, color=col, mfc=col if filled else "white",
                            ms=4.5 if mk != "D" else 4, capsize=0, lw=1.2)
                continue
            hero = r["type"] in ("A+B", "A", "B")
            col = red if hero else dark
            ax.errorbar(r["value"], y, xerr=xerr,
                        fmt="o" if hero else "D", color=col, mfc=col if r["type"] != "F" else "white",
                        ms=5 if r["type"] == "A+B" else 4, capsize=0, lw=1.2)
        n_ctx = sum("context" in r for r in C)
        if n_ctx:
            ax.axhline(n_ctx - 0.5, color=style.COLORS["gray_light"], lw=0.6)
        ax.set_yticks(ys, [r["label"] for r in C])
        ax.set_ylim(-0.6, len(C) - 0.4)
        ax.set_xlabel("Adjusted switch ratio")

        xs = [-0.78, -0.66, -0.62]
        if D:
            ax = axes[3]
            ys = list(range(len(D)))[::-1]
            for y, r in zip(ys, D):
                judge = r["ci"] is None
                col = red if judge else blue
                if judge:
                    ax.plot(r["value"], y, "o", color=col, ms=5)
                else:
                    ax.errorbar(r["value"], y, xerr=[[r["value"] - r["ci"][0]], [r["ci"][1] - r["value"]]],
                                fmt="s", color=col, ms=4.5, capsize=0, lw=1.2)
                ax.text(max(r["value"], 0.03), y + 0.2, f"{r['value']:.3f}", ha="center", va="bottom", fontsize=7,
                        color=col)
            ax.axvline(D[0]["value"], color=style.COLORS["red_light"], lw=0.8, ls=":", zorder=0)
            ax.set_yticks(ys, [r["label"] for r in D])
            ax.set_ylim(-0.6, len(D) - 0.3)
            ax.set_xlim(-0.005, 0.15)
            ax.set_xticks([0, 0.1], ["0", "0.1"])
            ax.set_xlabel("Switch rate")
            ax.tick_params(axis="y", length=0, labelsize=8)
            xs.append(-0.9)
        style.panel_labels(axes, xs=xs)
    return fig


def build(out: Path) -> dict:
    A, B, C = consensus_steps(), context_contrasts(), tree_relations()
    D = expert_rates() if BLIND.exists() else None
    fig = draw(A, B, C, D)
    style.save(fig, out)
    style.check(fig, out.parent / "preview" / out.name)
    vals = {"consensus": A, "context": B, "tree": C, "expert": D, "envelope": ENVELOPE,
            "envelope_central": ENVELOPE_CENTRAL, "font": style.font_in_use()}
    out.with_suffix(".json").write_text(json.dumps(vals, indent=1, default=list))
    return vals


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=Path("paper/figures/fig_progression"))
    a = ap.parse_args(argv)
    v = build(a.out)
    print(json.dumps({k: v[k] for k in ("consensus", "context")}, indent=1, default=list)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
