"""Figure 1 of the paper: a schematic of the study (no data drawn except the headline ratio).

One illustrative proof runs left to right through five stages:

A. Trace a Lean proof into goals: the goal before each tactic, in trace order (Mathlib or a research repository).
B. Recover the goal tree: each step's goal is linked to the step that produced it.
C. Label each goal with an LLM in one of five reading contexts (what the labeller reads in one request), printed
   by name (``style.READING_CONTEXTS``): whole proof; goal + statement (one goal with the theorem's name and
   statement); goal only (both hidden); goal + neighbours (one goal with its two neighbouring goals); goal +
   lemmas (one goal with the names of the lemmas its tactic cites).  Each goal gets a two-digit MSC 2020 area.
D. The labels in trace order form an ordered area sequence.  The fork from C shows that one proof gives a
   different sequence under each reading context (two contexts drawn: whole proof and goal only).
E. Transition statistics of a sequence: the counts of moves between areas (stays on the diagonal, switches off
   it), from which the switch matrix, the direction of switching, persistence and hubs are computed, and the
   within-proof matched ratio, which compares adjacent steps with equally similar far pairs of the same proof.

The proof, its tree and its codes are invented to show the stages; the one number drawn, the matched ratio of the
consensus labels and its interval, is read from the confound run's ``summary.json``, never typed.  Drawn at print
size (6.75 in) in the shared style; colour is always paired with the MSC code written in the cell.

``python -m markov_lean.schematic --out paper/figures`` writes ``fig_overview.pdf``, ``.png`` and ``.json``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import style

CONFOUND = Path(__file__).resolve().parents[2] / "results" / "review3" / "confound" / "summary.json"

# The illustrative proof: seven goals in trace order, the parent of each (the goal tree), and the area an LLM
# labeller gives each.  Step 1 splits into two goals; the first branch moves from 28 to 26, the second stays.
PARENT = [-1, 0, 1, 2, 1, 4, 4]
AREAS = ["28", "28", "26", "26", "28", "28", "54"]
# the same proof as a labeller reading one goal at a time might label it (invented): a different sequence with fewer
# switches, as Haiku's goal-only labels switch less than its whole-proof labels
AREAS_GOAL_ONLY = ["28", "28", "26", "26", "26", "28", "28"]
AREA_NAMES = {"26": "real functions", "28": "measure and integration", "54": "general topology"}
CELL_COLOR = {"26": style.COLORS["blue"], "28": style.COLORS["red"], "54": style.COLORS["gray_light"]}
# kept for the tests and for callers of the earlier schematic: two judges' labels and their consensus
JUDGE_1 = ["28", "28", "26", "26", "28", "28", "54"]
JUDGE_2 = ["28", "28", "26", "26", "28", "11", "54"]
# the reading contexts by data key and printed name (style.READING_CONTEXTS); the figure prints names, not letters
CONTEXTS = [(k, v[0]) for k, v in style.READING_CONTEXTS.items()]

W, H = style.TEXT_WIDTH, 2.22
Y0 = 0.89                               # nothing is drawn below this; the figure is H - Y0 tall (one note line)
FS, FS_SMALL, FS_HEAD = 7.5, 6.5, 8       # body, notes, panel headers (pt)
CELL, GAP = 0.128, 0.020                # strip cells (inches)
STRIP_Y = 1.24                          # bottom of the strip, the same in every panel (continuity)
HEAD_Y = H - 0.06
INK, MUTED = style.COLORS["gray_dark"], style.COLORS["gray"]
NOTE = style.COLORS["gray_dark"]           # explanatory notes: dark gray, regular weight
NOTE_Y = 1.03                           # top of the explanatory notes under each panel
LW = 0.75                               # arrow stem (pt), as in Points of View "Arrows"


def headline(summary: Path | None = CONFOUND) -> tuple[float, float, float] | None:
    """The within-proof matched ratio on all three similarity measures, with its 95% interval."""
    if summary is None or not Path(summary).exists():
        return None
    S = json.loads(Path(summary).read_text())
    r = (S.get("matched") or {}).get("consensus@all3")
    if not r:
        return None
    ci = r.get("ratio_wp_ci") or [r.get("ratio_wp_lo"), r.get("ratio_wp_hi")]
    return float(r["ratio_wp"]), float(ci[0]), float(ci[1])


def consensus(j1: list[str], j2: list[str]) -> list[str | None]:
    return [a if a == b else None for a, b in zip(j1, j2)]


def _text_color(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return "white" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.5 else "black"


def switches(seq: list[str]) -> int:
    """Number of switches (consecutive labels in two different areas) of an area sequence."""
    return sum(a != b for a, b in zip(seq, seq[1:]))


def move_counts(seq: list[str], order: list[str]) -> list[list[int]]:
    """Counts of moves from each area (rows) to each area (columns) along an area sequence."""
    k = {a: i for i, a in enumerate(order)}
    M = [[0] * len(order) for _ in order]
    for a, b in zip(seq, seq[1:]):
        M[k[a]][k[b]] += 1
    return M


def fig_overview(summary: Path | None = CONFOUND):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, FancyArrowPatch, Rectangle

    fig = plt.figure(figsize=(W, H - Y0))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(Y0, H)
    ax.set_axis_off()

    def text(x, y, s, size=FS, color=INK, **kw):
        kw.setdefault("ha", "left")
        kw.setdefault("va", "center")
        return ax.text(x, y, s, fontsize=size, color=color, **kw)

    def arrow(x0, y0, x1, y1, color=MUTED, lw=LW, rad=0.0, ls="-", head=True):
        a = FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>,head_length=3.2,head_width=1.8" if head else "-",
                            mutation_scale=1, lw=lw, color=color, ls=ls, shrinkA=0, shrinkB=0,
                            connectionstyle=f"arc3,rad={rad}")
        ax.add_patch(a)
        return a

    def cell(x, y, code=None, w=CELL, h=CELL, label=None):
        if code is None:
            ax.add_patch(Rectangle((x, y), w, h, facecolor="white", edgecolor=MUTED, lw=0.6))
            if label:
                text(x + w / 2, y + h / 2, label, size=5.6, ha="center")
            return
        c = CELL_COLOR[code]
        ax.add_patch(Rectangle((x, y), w, h, facecolor=c, edgecolor="white", lw=0.4))
        text(x + w / 2, y + h / 2, code, size=5.4, color=_text_color(c), ha="center", fontweight="bold")

    def node(x, y, name, r=0.072):
        ax.add_patch(Circle((x, y), r, facecolor="white", edgecolor=MUTED, lw=0.7, zorder=3))
        text(x, y, name, size=5.6, ha="center", zorder=4)

    def header(x, letter, title):
        text(x, HEAD_Y, letter, size=style.LETTER_PT, fontweight="bold", va="top")
        text(x + 0.16, HEAD_Y - 0.025, title, size=FS_HEAD, fontweight="bold", va="top")

    def note(x, s):
        # one short line per panel; the caption carries the explanation
        text(x, NOTE_Y, s, size=FS_SMALL, color=NOTE, va="top")

    def marker(x, y, key, ms=4.0):
        _, mk, col, filled = style.READING_CONTEXTS[key]
        ax.plot(x, y, mk, color=col, mfc=col if filled else "white", ms=ms if mk != "D" else ms - 0.4, mew=0.9,
                clip_on=False)

    n = len(PARENT)
    kids = {i: [t for t in range(n) if PARENT[t] == i] for i in range(n)}
    depth = [0] * n
    for t in range(1, n):
        depth[t] = depth[PARENT[t]] + 1
    tx = [0.0] * n
    nxt = [0.0]

    def walk(u):
        if not kids[u]:
            tx[u] = nxt[0]
            nxt[0] += 1
            return
        for v in kids[u]:
            walk(v)
        tx[u] = sum(tx[v] for v in kids[u]) / len(kids[u])

    walk(0)

    XA, XB, XC, XD, XE = 0.012, 1.31, 2.26, 4.02, 5.33
    ymid = 1.50                         # height of the arrows between stages

    # ------------------------------------------------------------------ A: trace a proof into goals
    header(XA, "A", "Trace a Lean proof")
    text(XA, 1.86, "Mathlib or a research\nrepository", size=FS_SMALL, color=NOTE, linespacing=1.1)
    arrow(XA + 0.10, 1.70, XA + 0.10, STRIP_Y + CELL + 0.04)
    text(XA + 0.17, 1.56, "goal before each\ntactic, in trace order", size=FS_SMALL, color=NOTE, linespacing=1.1)
    for i in range(n):
        cell(XA + i * (CELL + GAP), STRIP_Y, label=f"$s_{i}$")
    note(XA, "Goal: what is left to prove")

    # ------------------------------------------------------------------ B: the goal tree
    header(XB, "B", "Goal tree")
    DX, DY, TOP = 0.25, 0.20, 1.90
    pos = [(XB + 0.12 + tx[t] * DX, TOP - depth[t] * DY) for t in range(n)]
    for t in range(1, n):
        (xa, ya), (xb, yb) = pos[PARENT[t]], pos[t]
        ax.plot([xa, xb], [ya, yb], color=style.COLORS["gray_light"], lw=0.8, zorder=1)
    for t, (x, y) in enumerate(pos):
        node(x, y, f"$s_{t}$")
    note(XB, "Edge: goal \u2192 subgoal")

    # ------------------------------------------------------------------ C: what the labeller reads
    header(XC, "C", "Label each goal")
    text(XC, 1.88, "What the LLM reads per request:", size=FS_SMALL, color=NOTE)
    focus = 3
    c_cell, c_gap = 0.072, 0.012
    rows = {}
    # what one request shows besides goals: the theorem's statement (an extra cell before the goals, "S") or the
    # names of the lemmas the tactic cites (an extra cell after them, "L"), so the five rows all differ
    extra = {"B": "before", "E": "after"}
    for r, (key, name) in enumerate(CONTEXTS):
        y = 1.68 - r * 0.15
        marker(XC + 0.03, y + c_cell / 2, key)
        read = {"A": set(range(n)), "B": {focus}, "C": {focus}, "D": {focus - 1, focus, focus + 1},
                "E": {focus}}[key]
        x0 = XC + 0.19
        for i in range(n):
            on = i in read
            ax.add_patch(Rectangle((x0 + i * (c_cell + c_gap), y), c_cell, c_cell,
                                   facecolor=style.COLORS["gray_dark"] if on else "white",
                                   edgecolor=MUTED if on else style.COLORS["gray_light"], lw=0.5))
        x_end = x0 + n * (c_cell + c_gap)
        if key in extra:
            xs = x0 - c_cell - 0.03 if extra[key] == "before" else x_end + 0.018
            ax.add_patch(Rectangle((xs, y), c_cell, c_cell, facecolor=style.COLORS["blue"], edgecolor="none"))
            text(xs + c_cell / 2, y + c_cell / 2, "S" if extra[key] == "before" else "L", size=5, color="white",
                 ha="center", fontweight="bold")
            if extra[key] == "after":
                x_end += c_cell + 0.03
        text(x_end + 0.04, y + c_cell / 2, name, size=6, color=INK)
        rows[key] = y + c_cell / 2
    note(XC, "One two-digit MSC 2020 class per goal")

    # ------------------------------------------------------------------ D: ordered area sequences (the fork)
    header(XD, "D", "Area sequences")
    seqs = (("A", AREAS, 1.70), ("C", AREAS_GOAL_ONLY, 1.30))
    for key, seq, y in seqs:
        marker(XD + 0.04, y + 0.17, key, ms=3.6)
        text(XD + 0.11, y + 0.17, f"{style.context_name(key)}: {switches(seq)} switches", size=6, color=INK)
        for i, code in enumerate(seq):
            cell(XD + i * (CELL + GAP), y, code)
        arrow(XC + 1.44, rows[key], XD - 0.05, y + CELL / 2, color=INK, lw=0.9,
              rad=0.0 if key == "A" else 0.12)
    note(XD, "One proof, two sequences")

    # ------------------------------------------------------------------ E: transition statistics
    header(XE, "E", "Transitions")
    order = ["28", "26", "54"]
    M = move_counts(AREAS, order)
    m = 0.145
    mx, my = XE + 0.30, 1.86
    text(mx + 1.5 * m, my + 0.08, "to", size=6, color=NOTE, ha="center")
    text(mx - 0.22, my - 1.5 * m, "from", size=6, color=NOTE, ha="center", rotation=90)
    for j, a in enumerate(order):
        text(mx + (j + 0.5) * m, my - 3 * m - 0.07, a, size=5.6, ha="center", color=INK)
        text(mx - 0.07, my - (j + 0.5) * m, a, size=5.6, ha="center", color=INK)
    vmax = max(max(r) for r in M)
    for i in range(len(order)):
        for j in range(len(order)):
            v = M[i][j]
            face = "white" if v == 0 else (style.COLORS["gray_bg"] if i == j else style.COLORS["red_light"])
            ax.add_patch(Rectangle((mx + j * m, my - (i + 1) * m), m, m, facecolor=face, edgecolor=MUTED, lw=0.5))
            if v:
                text(mx + (j + 0.5) * m, my - (i + 0.5) * m, str(v), size=5.6, ha="center", color=INK)
    text(mx + 3 * m + 0.06, my - 0.03, "diagonal:\nstays;\noff it:\nswitches", size=FS_SMALL, color=NOTE,
         va="top", linespacing=1.1)
    hl = headline(summary)
    if hl is not None:
        v, lo, hi = hl
        text(XE, 1.26, "Mathlib consensus, $\\rho_{\\mathrm{wp}}$:", size=FS_SMALL, color=NOTE)
        text(XE, 1.12, f"{v:.2f} [{lo:.2f}, {hi:.2f}]", size=FS_SMALL, color=style.HERO, fontweight="bold")
    note(XE, "$\\rho_{\\mathrm{wp}}$ below 1: runs of one area")

    # ------------------------------------------------------------------ arrows between stages
    for x0, x1 in ((XA + 1.10, XB - 0.06), (XB + 0.80, XC - 0.06)):
        arrow(x0, ymid, x1, ymid, color=INK, lw=1.0)
    arrow(XD + 1.18, ymid, XE - 0.05, ymid, color=INK, lw=1.0)

    fig.meta = {
        "illustrative_proof": {"parent": PARENT, "areas": AREAS, "areas_goal_only": AREAS_GOAL_ONLY,
                               "area_names": AREA_NAMES,
                               "contexts": [f"{a}: {b}" for a, b in CONTEXTS],
                               "switches": {"whole proof": switches(AREAS), "goal only": switches(AREAS_GOAL_ONLY)},
                               "move_counts_whole_proof": {"order": order, "counts": M}},
        "headline_matched_ratio": list(hl) if hl else None,
        "headline_source": str(summary) if hl else None,
    }
    return fig


def save(fig, out: Path, name: str = "fig_overview", checks: Path | None = None) -> list[Path]:
    # The schematic is drawn on one axes that spans the figure, so it is saved at its exact size (6.75 in wide)
    # rather than with style.save's tight bounding box, which adds a margin and would make it wider than the text.
    import matplotlib

    stem = Path(out) / name
    stem.parent.mkdir(parents=True, exist_ok=True)
    paths = [stem.with_suffix(".pdf"), stem.with_suffix(".png")]
    with matplotlib.rc_context({**style.rc(), "savefig.bbox": "standard"}):
        fig.savefig(paths[0])
        fig.savefig(paths[1], dpi=300)
    meta = dict(fig.meta)
    if meta.get("headline_source"):
        meta["headline_source"] = str(Path(meta["headline_source"]).relative_to(CONFOUND.parents[3])) \
            if Path(meta["headline_source"]).is_relative_to(CONFOUND.parents[3]) else meta["headline_source"]
    (Path(out) / f"{name}.json").write_text(json.dumps(meta, indent=1) + "\n")
    if checks is not None:
        paths += style.check(fig, Path(checks) / name)
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=Path("paper/figures"))
    ap.add_argument("--summary", type=Path, default=CONFOUND, help="confound run summary.json (headline ratio)")
    ap.add_argument("--checks", type=Path, default=None, help="folder for grayscale and deuteranopia previews")
    a = ap.parse_args(argv)
    import matplotlib

    matplotlib.use("Agg")
    with style.context():
        fig = fig_overview(a.summary)
        for p in save(fig, a.out, checks=a.checks):
            print(p)
    print("font:", style.font_in_use())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
