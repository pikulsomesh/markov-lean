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
* ``results/reframe/shift_joint/summary.json`` (``markov_lean.shift_joint``): panel A's dark bar, the no-order
  rho_wp range (2.5% to 97.5%) at the error and shift rates the labels allow (the reading "label restriction
  (likelihood) times switch-timing asymmetry", key ``joint.readings.joint.trace``);
* ``results/error_persistence/summary.json`` (``markov_lean.error_persistence``): panel A's light bar, the no-order
  rho_wp range over all error settings (key ``no_order_null.envelope.claude``, ``rho_lo`` to ``rho_hi``).

Writes ``<out>.pdf`` and ``.png`` and a ``<out>.json`` with every plotted value and interval, so a number in the
caption or text can be checked against what was drawn.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from . import style

AM = Path("results/reframe/annotation_matrix")
CONFOUND = Path("results/review3/confound/summary.json")
TREE = Path("results/reframe/tree_edges/edge_types.csv")
TREE_CTX = Path("results/reframe/tree_edges_contexts_de/summary.csv")
BLIND = Path("results/reframe/blind_check/summary.json")
# r32: both no-order bars of panel A are read from result files, never typed.  Light: the envelope of the consensus
# rho_wp over all error settings.  Dark: the no-order range at the error and shift rates the labels allow, if trace
# pairs off the goal tree carry no order (shift_joint's joint reading, as in the main text).
ERROR_PERSISTENCE = Path("results/error_persistence/summary.json")
SHIFT_JOINT = Path("results/reframe/shift_joint/summary.json")
ENVELOPE_ROW = 1             # the row of panel A that the envelope applies to (consensus_steps: the rho_wp row)


def no_order_ranges(ep: Path = ERROR_PERSISTENCE, sj: Path = SHIFT_JOINT) -> dict:
    """Panel A's two no-order ranges of the consensus rho_wp: ``envelope`` (all error settings) and ``joint`` (error
    and shift rates the labels allow), each a (low, high) pair with its source file and key."""
    env = json.loads(ep.read_text())["no_order_null"]["envelope"]["claude"]
    trace = json.loads(sj.read_text())["joint"]["readings"]["joint"]["trace"]   # [2.5%, median, 97.5%]
    return {"envelope": (float(env["rho_lo"]), float(env["rho_hi"])),
            "envelope_source": f"{ep}: no_order_null.envelope.claude.rho_lo/rho_hi",
            "joint": (float(trace[0]), float(trace[2])),
            "joint_source": f"{sj}: joint.readings.joint.trace[0]/[2]"}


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
# branch rows stay in Figure tree (Appendix goal_tree).  r28: consensus labels are whole-proof labels, so their rows
# take the whole-proof circle; the relation is in the row label.
TREE_ROWS = [("A+B", "Consensus, tree edge"), ("C", "Consensus, siblings"), ("F", "Consensus, trace pair")]


TREE_CTX_ROWS = [(f"haiku_{k}", f"Haiku edge, {style.context_name(k)}", k) for k in "ABCDE"]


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
    labels of the goal alone (the second, blind expert pass), on all sampled pairs (exact interval). The pairs with no
    step marked unsure are a subset the expert chose, so they are left to the appendix."""
    S = json.loads(path.read_text())
    return [
        {"label": "Judges\n(consensus)", "value": float(S["judge_switch_rate"]), "ci": None},
        {"label": "Expert,\ngoal alone", "value": float(S["corrected"]["rate"]),
         "ci": tuple(S["corrected"]["exact_ci"])},
    ]


def _hinterval(ax, x: float, y: float, ci, xlim, fmt: str, color: str, ms: float, lw: float, mfc=None) -> None:
    """A point with its horizontal 95% interval.  An interval end outside ``xlim`` is cut at the axis edge, marked
    with an arrowhead and labelled with its value, so no interval runs off the axis unmarked."""
    lo, hi = ci
    pad = 0.004
    a, b = max(lo, xlim[0] + pad), min(hi, xlim[1] - pad)
    ax.plot([a, b], [y, y], color=color, lw=lw, solid_capstyle="butt", zorder=2)
    ax.plot([x], [y], fmt, color=color, mfc=mfc or color, ms=ms, zorder=3)
    for end, cut, side in ((lo, a, "left"), (hi, b, "right")):
        if cut != end:
            ax.plot([cut], [y], "<" if side == "left" else ">", color=color, ms=3.5, zorder=3, clip_on=False)
            ax.text(cut, y + 0.12, f"{end:.2f}", ha=side, va="bottom", fontsize=6.5, color=color)


def _markers():
    # reading context -> (marker, colour, filled), the same in Figures 1 to 3 (style.READING_CONTEXTS)
    return {k: v[1:] for k, v in style.READING_CONTEXTS.items()}


def draw(A: list[dict], B: list[dict], C: list[dict], D: list[dict] | None = None, ranges: dict | None = None):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    red, blue, dark = style.COLORS["red"], style.COLORS["blue"], style.COLORS["gray_dark"]
    MK = _markers()
    with style.context():
        # r28: two rows of two panels, so every row label is written out in full and no text sits on a band.
        # v21: A (3 rows) and D (2 rows) are narrower than B and C (8 rows each), so no panel is large for few points
        fig = plt.figure(figsize=(style.TEXT_WIDTH, 4.5), layout="constrained")
        top, bottom = fig.subfigures(2, 1, height_ratios=[0.8, 1.0])
        axA, axB = top.subplots(1, 2, width_ratios=[0.8, 1.2])
        if D:
            axC, axD = bottom.subplots(1, 2, width_ratios=[1.25, 0.75])
            axes = [axA, axB, axC, axD]
        else:
            axes = [axA, axB, bottom.subplots()]
        ranges = ranges or no_order_ranges()
        # r32: one switch-ratio axis for A to C, wide enough that every interval ends inside it (an interval that
        # still would not fit is cut at the edge with an arrow and its end value written, see _hinterval)
        his = [r["ci"][1] for r in A + C] + [r[k][1] for r in B for k in ("whole_ci", "one_goal_ci")]
        xlim = (0.6, max(1.12, math.ceil((max(his) + 0.02) / 0.04) * 0.04))
        for ax in axes[:3]:
            ax.axvline(1, **style.REFERENCE_LINE)
            ax.set_xlim(*xlim)
            ticks = [round(0.6 + 0.1 * k, 1) for k in range(int((xlim[1] - 0.6) / 0.1 + 1e-9) + 1)]
            ax.set_xticks(ticks, [f"{t:.1f}" if k % 2 == 0 else "" for k, t in enumerate(ticks)])
            ax.set_xlabel("Switch ratio")
            ax.tick_params(axis="y", length=0, labelsize=8)

        # A: the no-order ranges are ranges of rho_wp, drawn as two bars under the rho_wp row (dark: error and shift
        # rates the labels allow; light: all error settings), so no label or point sits on them
        ax = axes[0]
        step = 1.4                      # rows spaced so the bars and their note sit between two rows
        ys = [step * k for k in range(len(A))][::-1]
        y_wp = ys[ENVELOPE_ROW]
        yb = y_wp - 0.36
        ax.plot(ranges["envelope"], [yb, yb], color=style.COLORS["gray_light"], lw=3.5, solid_capstyle="butt",
                zorder=0)
        ax.plot(ranges["joint"], [yb, yb], color=style.COLORS["gray"], lw=3.5, solid_capstyle="butt", zorder=1)
        # v21: what the two bars are (labels with errors, no order) is said in the LaTeX caption, not on the panel
        for y, r in zip(ys, A):
            ax.errorbar(r["value"], y, xerr=[[r["value"] - r["ci"][0]], [r["ci"][1] - r["value"]]], fmt="o",
                        color=red, ms=5, capsize=0, lw=1.2)
            ax.text(r["value"], y + 0.16, f"{r['value']:.2f}", ha="center", va="bottom", fontsize=7.5, color=red)
        ax.set_yticks(ys, [r["label"] for r in A])
        ax.set_ylim(-0.6, ys[0] + 0.6)

        # B: each judge's whole-proof rho_wp (circle) against another context on the proofs both share.  r32: the two
        # markers of a row are dodged apart (whole proof above, other context below) so neither interval hides the
        # other; faint lines between rows keep each pair with its row label
        ax = axes[1]
        ys = list(range(len(B)))[::-1]
        dy = 0.19
        for y, r in zip(ys, B):
            _hinterval(ax, r["whole"], y + dy, r["whole_ci"], xlim, fmt="o", color=red, ms=4.5, lw=1.1)
            mk, col, filled = MK[r["context"]]
            _hinterval(ax, r["one_goal"], y - dy, r["one_goal_ci"], xlim, fmt=mk, color=col,
                       mfc=col if filled else "white", ms=4.5 if mk != "D" else 4, lw=1.1)
        for y in ys[:-1]:
            ax.axhline(y - 0.5, color=style.COLORS["gray_bg"], lw=0.6, zorder=0)
        # r28: rows named by the judge and the context compared with the whole proof; proof counts in the caption
        ax.set_yticks(ys, [f"{r['judge']}, {style.context_name(r['context'])}" for r in B])
        ax.set_ylim(-0.6, len(B) - 0.4)
        fig.legend([Line2D([], [], marker=MK[c][0], color=MK[c][1], mfc=MK[c][1] if MK[c][2] else "white", ls="")
                    for c in "ABCDE"], [style.context_name(c) for c in "ABCDE"],
                   loc="outside upper center", ncol=5, frameon=False, fontsize=7.5, handletextpad=0.1,
                   columnspacing=1.0)

        # C: classifier-adjusted ratio by goal-tree relation (consensus) and Haiku's tree edges by context
        ax = axes[2]
        ys = list(range(len(C)))[::-1]
        for y, r in zip(ys, C):
            mk, col, filled = MK[r.get("context", "A")]
            _hinterval(ax, r["value"], y, r["ci"], xlim, fmt=mk, color=col, mfc=col if filled else "white",
                       ms=4.5 if mk != "D" else 4, lw=1.1)
        n_ctx = sum("context" in r for r in C)
        if n_ctx:
            ax.axhline(n_ctx - 0.5, color=style.COLORS["gray_light"], lw=0.6)
        ax.set_yticks(ys, [r["label"] for r in C])
        ax.set_ylim(-0.6, len(C) - 0.4)
        ax.set_xlabel("Classifier-adjusted switch ratio")

        xs = [-0.62, -0.75, -0.75]
        if D:
            ax = axes[3]
            ys = list(range(len(D)))[::-1]
            ax.axvline(D[0]["value"], color=style.COLORS["red_light"], lw=0.8, ls=":", zorder=0)
            for y, r in zip(ys, D):
                judge = r["ci"] is None
                col = red if judge else blue
                if judge:
                    ax.plot(r["value"], y, "o", color=col, ms=5)
                else:
                    ax.errorbar(r["value"], y, xerr=[[r["value"] - r["ci"][0]], [r["ci"][1] - r["value"]]],
                                fmt="s", color=col, mfc="white" if r.get("chosen") else col, ms=4.5, capsize=0,
                                lw=1.1)
                # value to the upper right of its point, clear of the axis and of the dotted line
                ax.text(r["value"] + 0.004, y + 0.14, f"{r['value']:.3f}", ha="left", va="bottom", fontsize=7.5,
                        color=col)
            ax.set_yticks(ys, [r["label"] for r in D])
            ax.set_ylim(-0.6, len(D) - 0.3)
            hi = max(r["ci"][1] if r["ci"] else r["value"] for r in D)
            ax.set_xlim(0, math.ceil((hi + 0.005) / 0.01) * 0.01)   # v21: the axis ends just past the data
            ax.set_xticks([0, 0.05, 0.1], ["0", "0.05", "0.10"])
            ax.set_xlabel("Adjacent switch rate")
            ax.tick_params(axis="y", length=0, labelsize=8)
            xs.append(-0.5)
        style.panel_labels(axes, xs=xs, y=1.02)
    return fig


CONTEXT_COLS = "ABCDE"
# (row label, [(context, label-set key, pair partner)]) for the table of rho_wp by judge and reading context;
# each row is one sample of proofs, and every value is the label set's rho_wp on the proofs of that row's pair
TABLE_ROWS = [
    ("Haiku", [("A", "haiku/A", "haiku/B"), ("B", "haiku/B", "haiku/A"), ("C", "haiku/C", "haiku/A")]),
    ("Haiku", [("A", "haiku/A", "haiku/D"), ("D", "haiku/D", "haiku/A"), ("E", "haiku/E", "haiku/A")]),
    ("Sonnet", [("A", "sonnet/A", "sonnet/B"), ("B", "sonnet/B", "sonnet/A"), ("C", "sonnet/C", "sonnet/A")]),
    ("StepFun", [("A", "step/A-nh", "step/C"), ("C", "step/C", "step/A-nh")]),
    ("StepFun", [("A", "step/A-og", "step/B"), ("B", "step/B", "step/A-og")]),
]


def _fmt(v: float, ci: tuple[float, float]) -> str:
    return f"{v:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"


def context_table(am: Path = AM, tree: list[dict] | None = None) -> str:
    """LaTeX rows of rho_wp by judge and reading context (Table contexts of the main text), read from pairs.csv,
    with Haiku's classifier-adjusted tree-edge ratio by context as a last row.  No number is typed."""
    pairs = {(r["a"], r["b"]): r for r in _rows(am / "pairs.csv")}

    def rho(key: str, other: str) -> tuple[float, tuple[float, float], int]:
        r = pairs.get((key, other))
        side = "a"
        if r is None:
            r, side = pairs[(other, key)], "b"
        return float(r[f"rho_{side}"]), _ci(r[f"rho_{side}_ci"]), int(float(r["proofs"]))

    lines = []
    for judge, cells in TABLE_ROWS:
        vals, n = {}, None
        for ctx, key, other in cells:
            v, ci, n = rho(key, other)
            vals[ctx] = _fmt(v, ci)
        lines.append(f"{judge} & {n:,}".replace(",", "{,}") + " & "
                     + " & ".join(vals.get(c, "--") for c in CONTEXT_COLS) + r" \\")
    if tree:
        t = {r["context"]: r for r in tree if "context" in r}
        if t:
            # the tree-edge run uses the proofs of Haiku's goal + neighbours run (tree_edges_contexts --set de)
            n = rho("haiku/D", "haiku/A")[2]
            lines.append(r"\midrule")
            lines.append(r"Haiku, tree$^{\ast}$ & " + f"{n:,}".replace(",", "{,}") + " & "
                         + " & ".join(_fmt(t[c]["value"], t[c]["ci"]) if c in t else "--" for c in CONTEXT_COLS)
                         + r" \\")
    # the closing rule sits in this file: a rule after \input inside a tabular is a misplaced \noalign
    lines.append(r"\bottomrule")
    return "\n".join(lines) + "\n"


def build(out: Path) -> dict:
    A, B, C = consensus_steps(), context_contrasts(), tree_relations()
    D = expert_rates() if BLIND.exists() else None
    ranges = no_order_ranges()
    fig = draw(A, B, C, D, ranges)
    style.save(fig, out)
    # the main text's table of rho_wp by judge and reading context, from the same files as the figure
    (out.parent / "tab_contexts.tex").write_text(
        "% Written by python -m markov_lean.progression_figure from results/reframe/annotation_matrix/pairs.csv and\n"
        "% results/reframe/tree_edges_contexts_de/summary.csv. Do not edit by hand.\n" + context_table(tree=C))
    style.check(fig, out.parent / "preview" / out.name)
    vals = {"consensus": A, "context": B, "tree": C, "expert": D, "envelope": ranges["envelope"],
            "envelope_source": ranges["envelope_source"], "no_order_joint": ranges["joint"],
            "no_order_joint_source": ranges["joint_source"], "font": style.font_in_use()}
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
