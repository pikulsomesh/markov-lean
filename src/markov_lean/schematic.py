"""Figure 1 of the paper: a schematic of the study (no data drawn except the headline ratio).

One illustrative proof runs left to right through four stages:

A. Trace a Lean proof into goals: the goal before each tactic, in trace order (Mathlib and research projects).
B. Recover the goal tree: each step's goal is linked to the step that produced it.
C. Label each goal with an LLM in one of five reading contexts (what the labeller reads in one request), printed
   by name (``style.READING_CONTEXTS``): whole proof; goal + statement (one goal with the theorem's name and
   statement); goal only (both hidden); goal + neighbours (one goal with its two neighbouring goals); goal +
   lemmas (one goal with the names of the lemmas its tactic cites).  Each goal gets a top-level MSC 2020 area.
D. Count switches along tree edges and adjacent steps, and compare them with equally similar far pairs of the
   same proof (the within-proof matched ratio) and with labels that have no order.

The proof, its tree and its codes are invented to show the stages; the one number drawn, the matched ratio of the
consensus labels and its interval, is read from the confound run's ``summary.json``, never typed.  Drawn at print
size (6.75 in) in the shared style; colour is always paired with the MSC code written in the node.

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
AREA_NAMES = {"26": "real functions", "28": "measure and integration", "54": "general topology"}
CELL_COLOR = {"26": style.COLORS["blue"], "28": style.COLORS["red"], "54": style.COLORS["gray_light"]}
# kept for the tests and for callers of the earlier schematic: two judges' labels and their consensus
JUDGE_1 = ["28", "28", "26", "26", "28", "28", "54"]
JUDGE_2 = ["28", "28", "26", "26", "28", "11", "54"]
# the reading contexts by data key and printed name (style.READING_CONTEXTS); the figure prints names, not letters
CONTEXTS = [(k, v[0]) for k, v in style.READING_CONTEXTS.items()]

W, H = style.TEXT_WIDTH, 2.40
Y0 = 0.24                               # nothing is drawn below this; the figure is H - Y0 tall
FS, FS_SMALL, FS_HEAD = 8, 7, 8.5       # body, notes, panel headers (pt)
CELL, GAP = 0.142, 0.022                # strip cells (inches)
STRIP_Y = 1.30                          # bottom of the strip, the same in every panel (continuity)
HEAD_Y = H - 0.06
INK, MUTED = style.COLORS["gray_dark"], style.COLORS["gray"]
NOTE = style.COLORS["gray_dark"]           # explanatory notes: dark gray, regular weight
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


def fig_overview(summary: Path | None = CONFOUND):
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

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

    def cell(x, y, code=None, w=CELL, h=CELL, on=True, label=True):
        if code is None:
            ax.add_patch(Rectangle((x, y), w, h, facecolor="white" if on else style.COLORS["gray_bg"],
                                   edgecolor=MUTED if on else style.COLORS["gray_light"], lw=0.6))
            return
        c = CELL_COLOR[code]
        ax.add_patch(Rectangle((x, y), w, h, facecolor=c, edgecolor="white", lw=0.4))
        if label:
            text(x + w / 2, y + h / 2, code, size=5.6, color=_text_color(c), ha="center", fontweight="bold")

    def node(x, y, code=None, name=None, r=0.085):
        from matplotlib.patches import Circle
        if code is None:
            ax.add_patch(Circle((x, y), r, facecolor="white", edgecolor=MUTED, lw=0.7, zorder=3))
            if name:
                text(x, y, name, size=6, ha="center", zorder=4)
            return
        c = CELL_COLOR[code]
        ax.add_patch(Circle((x, y), r, facecolor=c, edgecolor="white", lw=0.6, zorder=3))
        text(x, y, code, size=5.8, ha="center", color=_text_color(c), fontweight="bold", zorder=4)

    def header(x, letter, title):
        text(x, HEAD_Y, letter, size=style.LETTER_PT, fontweight="bold", va="top")
        text(x + 0.17, HEAD_Y - 0.03, title, size=FS_HEAD, fontweight="bold", va="top")

    n = len(PARENT)
    # tree layout shared by panels B and D: depth down, leaves across (x in units of one leaf gap)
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

    def tree(x0, y0, dx, dy, coloured):
        pos = [(x0 + tx[t] * dx, y0 - depth[t] * dy) for t in range(n)]
        for t in range(1, n):
            (xa, ya), (xb, yb) = pos[PARENT[t]], pos[t]
            sw = coloured and AREAS[t] != AREAS[PARENT[t]]
            ax.plot([xa, xb], [ya, yb], color=INK if sw else style.COLORS["gray_light"], lw=2.0 if sw else 0.8,
                    zorder=1, solid_capstyle="round")
        for t, (x, y) in enumerate(pos):
            node(x, y, AREAS[t] if coloured else None, None if coloured else f"$s_{t}$")
        return pos

    XA, XB, XC, XD = 0.02, 1.62, 3.02, 5.02
    TOP, DX, DY = 1.98, 0.28, 0.25        # root of the drawn trees, leaf gap and level gap (inches)
    NOTE_Y = 0.98                           # top of the explanatory notes under each panel

    # ------------------------------------------------------------------ A: trace a proof into goals
    header(XA, "A", "Trace a proof")
    for k, (lab, sub) in enumerate((("Mathlib", "library"), ("Research", "projects"))):
        bx = XA + 0.06 + k * 0.74
        for j in range(3):
            ax.add_patch(FancyBboxPatch((bx + 0.04 * j, 1.86 - 0.035 * j), 0.22, 0.24,
                                        boxstyle="round,pad=0,rounding_size=0.025", facecolor="white",
                                        edgecolor=MUTED, lw=0.6, zorder=3 + j))
        for r in range(3):
            ax.plot([bx + 0.12, bx + 0.23], [1.97 - 0.055 * r] * 2, color=style.COLORS["gray_light"], lw=0.9,
                    zorder=6, solid_capstyle="butt")
        text(bx + 0.32, 1.94, f"{lab}\n{sub}", size=FS_SMALL, linespacing=1.1)
    arrow(XA + 0.25, 1.74, XA + 0.25, STRIP_Y + CELL + 0.05)
    text(XA + 0.33, 1.58, "goal before each tactic,\nin trace order", size=FS_SMALL, color=NOTE,
         linespacing=1.1)
    for i in range(n):
        x = XA + i * (CELL + GAP)
        cell(x, STRIP_Y)
        text(x + CELL / 2, STRIP_Y + CELL / 2, f"$s_{i}$", size=6.3, ha="center")
    text(XA, NOTE_Y, "Goal: what is left to prove.\nTactic: a command that turns\none goal into new goals.",
         size=FS_SMALL, color=NOTE, va="top", linespacing=1.25)

    # ------------------------------------------------------------------ B: the goal tree
    header(XB, "B", "Recover the tree")
    tree(XB + 0.20, TOP, DX, DY, coloured=False)
    text(XB, NOTE_Y, "Edge: a goal to the goals\nits tactic produces. The trace\nis one way to write it down.",
         size=FS_SMALL, color=NOTE, va="top", linespacing=1.25)

    # ------------------------------------------------------------------ C: what the labeller reads
    header(XC, "C", "Label each goal")
    text(XC, 2.04, "What an LLM reads per request:", size=FS_SMALL, color=NOTE)
    focus = 3
    c_cell, c_gap = 0.085, 0.014
    for r, (key, name) in enumerate(CONTEXTS):
        y = 1.78 - r * 0.17
        _, mk, col, filled = style.READING_CONTEXTS[key]
        ax.plot(XC + 0.05, y + c_cell / 2, mk, color=col, mfc=col if filled else "white", ms=4.2 if mk != "D" else 3.8,
                mew=0.9, clip_on=False)
        read = {"A": set(range(n)), "B": {focus}, "C": {focus}, "D": {focus - 1, focus, focus + 1},
                "E": {focus}}[key]
        x0 = XC + 0.13
        for i in range(n):
            on = i in read
            ax.add_patch(Rectangle((x0 + i * (c_cell + c_gap), y), c_cell, c_cell,
                                   facecolor=style.COLORS["gray_dark"] if on else "white",
                                   edgecolor=MUTED if on else style.COLORS["gray_light"], lw=0.5))
        text(x0 + n * (c_cell + c_gap) + 0.05, y + c_cell / 2, name, size=6, color=INK)
    text(XC, NOTE_Y, "Each goal gets one area, a top-\nlevel MSC 2020 class (28, 26).\nStatement: the theorem's"
         " name\nand statement; lemmas: the\nnames of the lemmas it cites.", size=FS_SMALL, color=NOTE, va="top",
         linespacing=1.25)

    # ------------------------------------------------------------------ D: count switches
    header(XD, "D", "Count switches")
    tree(XD + 0.12, TOP, DX, DY, coloured=True)
    text(XD + 1.05, 1.90, "thick edge:\narea changes", size=FS_SMALL, color=NOTE, linespacing=1.1, va="top")
    hl = headline(summary)
    if hl is not None:
        v, lo, hi = hl
        text(XD + 1.05, 1.47, "Mathlib, $\\rho_{\\mathrm{wp}}$:", size=FS_SMALL, color=NOTE, va="center")
        text(XD + 1.05, 1.33, f"{v:.2f} [{lo:.2f}, {hi:.2f}]", size=FS_SMALL, color=style.HERO,
             fontweight="bold", va="center")
    text(XD, NOTE_Y - 0.08, r"$\rho_{\mathrm{wp}}$ = $\dfrac{\mathrm{switch\ rate,\ adjacent\ steps}}"
         r"{\mathrm{same,\ equally\ similar\ far\ pairs}}$", size=FS_SMALL, va="center")
    text(XD, NOTE_Y - 0.28, "1: no order; below 1: runs. Also\ncompared with labels that have\nerrors but no order.",
         size=FS_SMALL, color=NOTE, va="top", linespacing=1.2)

    # ------------------------------------------------------------------ arrows between stages
    ymid = 1.62
    for x0, x1 in ((XA + 1.44, XB - 0.06), (XB + 1.12, XC - 0.06), (XC + 1.82, XD - 0.06)):
        arrow(x0, ymid, x1, ymid, color=INK, lw=1.0)

    fig.meta = {
        "illustrative_proof": {"parent": PARENT, "areas": AREAS, "area_names": AREA_NAMES,
                               "contexts": [f"{a}: {b}" for a, b in CONTEXTS]},
        "headline_matched_ratio": list(hl) if hl else None,
        "headline_source": str(summary) if hl else None,
    }
    return fig


def save(fig, out: Path, name: str = "fig_overview", checks: Path | None = None) -> list[Path]:
    paths = style.save(fig, Path(out) / name)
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
