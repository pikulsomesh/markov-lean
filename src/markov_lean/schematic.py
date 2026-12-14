"""Figure 1 of the paper: a schematic of the whole analysis (no data drawn except the headline ratio).

One illustrative proof runs left to right through four stages, redrawn at each stage with only the change shown
(the layout rule of overview figures in the Nature Methods *Points of View* column, 2011):

A. Trace proofs into goals: Mathlib and research formalizations, traced step by step; the goal before each tactic.
B. Label each goal's area: two LLM judges give each goal a top-level MSC 2020 code; a step is kept only where
   they agree; the labels are checked on gold benchmark statements, judges from other model families and expert
   labels.
C. Compare neighbours: adjacent labelled steps against far steps (3 to 10 apart) of the same proof with equally
   similar goals; the within-proof matched ratio is their switch-rate ratio (1 = no order, below 1 = runs).
D. Describe the moves: a dominant area, detours that return to it and lasting moves that do not.

The proof is illustrative (its codes are invented to show the stages); the one number drawn, the matched ratio and
its interval, is read from the confound run's ``summary.json``, never typed.  Drawn at print size (6.75 in) in the
shared style; colour is always paired with the MSC code written in the cell.

``python -m markov_lean.schematic --out paper/figures`` writes ``fig_overview.pdf``, ``.png`` and ``.json``.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import style

CONFOUND = Path(__file__).resolve().parents[2] / "results" / "review3" / "confound" / "summary.json"

# The illustrative proof: nine goals; the two judges disagree on one (dropped), leaving eight labelled steps with a
# detour (26 -> 03 -> 26) and a lasting move (26 -> 54).  Colours follow Figure 2A (real functions red, logic and
# set theory blue).
JUDGE_1 = ["26", "26", "03", "03", "26", "26", "26", "54", "54"]
JUDGE_2 = ["26", "26", "03", "03", "26", "11", "26", "54", "54"]
AREA_NAMES = {"26": "real functions", "03": "logic, set theory", "54": "general topology"}
CELL_COLOR = {"26": style.COLORS["red"], "03": style.COLORS["blue"], "54": style.COLORS["gray_light"]}

W, H = style.TEXT_WIDTH, 2.25
Y0 = 0.24                               # nothing is drawn below this; the figure is H - Y0 tall
FS, FS_SMALL, FS_HEAD = 8, 7, 8.5       # body, notes, panel headers (pt)
CELL, GAP = 0.142, 0.022                # strip cells (inches)
STRIP_Y = 0.98                          # bottom of the strip, the same in every panel (continuity)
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

    def cell(x, y, code, w=CELL, h=CELL, label=True, dropped=False):
        if dropped:
            ax.add_patch(Rectangle((x, y), w, h, facecolor="white", edgecolor=MUTED, lw=0.5, hatch="//////"))
            return
        if code is None:   # an unlabelled goal (panel A): white box
            ax.add_patch(Rectangle((x, y), w, h, facecolor="white", edgecolor=MUTED, lw=0.6))
            return
        c = CELL_COLOR[code]
        ax.add_patch(Rectangle((x, y), w, h, facecolor=c, edgecolor="white", lw=0.4))
        if label:
            text(x + w / 2, y + h / 2, code, size=5.6, color=_text_color(c), ha="center", fontweight="bold")

    def strip(x0, codes, y=STRIP_Y, dropped=(), **kw):
        xs = []
        for i, c in enumerate(codes):
            x = x0 + i * (CELL + GAP)
            cell(x, y, c, dropped=i in dropped, **kw)
            xs.append(x + CELL / 2)
        return xs

    def bracket(x0, x1, y, label, below=True, color=INK, size=FS_SMALL):
        d = -0.04 if below else 0.04
        ax.plot([x0, x0, x1, x1], [y, y + d, y + d, y], color=color, lw=0.6, solid_capstyle="butt")
        text((x0 + x1) / 2, y + d + (-0.075 if below else 0.075), label, size=size, color=color, ha="center")

    def header(x, letter, title):
        text(x, HEAD_Y, letter, size=style.LETTER_PT, fontweight="bold", va="top")
        text(x + 0.17, HEAD_Y - 0.03, title, size=FS_HEAD, fontweight="bold", va="top")

    n = len(JUDGE_1)
    span = n * CELL + (n - 1) * GAP
    cons = consensus(JUDGE_1, JUDGE_2)
    kept = [c for c in cons if c is not None]
    dropped = [i for i, c in enumerate(cons) if c is None]

    # panel x ranges (inches); arrows between panels sit in the gutters
    XA, XB, XC, XD = 0.02, 1.76, 3.84, 5.44
    span_k = len(kept) * CELL + (len(kept) - 1) * GAP
    gut = [(XA + span + 0.05, XB - 0.04), (XB + 0.30 + span + 0.05, XC - 0.05), (XC + span_k + 0.05, XD - 0.05)]

    # ------------------------------------------------------------------ A: trace proofs into goals
    header(XA, "A", "Trace proofs")
    # two sources, drawn as stacks of files
    for k, (lab, sub) in enumerate((("Mathlib", "library"), ("Research", "projects"))):
        bx = XA + 0.12 + k * 0.78
        for j in range(3):
            ax.add_patch(FancyBboxPatch((bx + 0.04 * j, 1.70 - 0.035 * j), 0.24, 0.25,
                                        boxstyle="round,pad=0,rounding_size=0.025", facecolor="white",
                                        edgecolor=MUTED, lw=0.6, zorder=3 + j))
        for r in range(3):  # lines of text on the top file
            ax.plot([bx + 0.13, bx + 0.25], [1.81 - 0.055 * r] * 2, color=style.COLORS["gray_light"], lw=0.9,
                    zorder=6, solid_capstyle="butt")
        text(bx + 0.34, 1.775, f"{lab}\n{sub}", size=FS_SMALL, linespacing=1.1)
    text(XA + span / 2, 1.49, "proofs of 8 or more tactics", size=FS_SMALL, color=NOTE, ha="center")
    arrow(XA + span / 2, 1.41, XA + span / 2, STRIP_Y + CELL + 0.06)
    text(XA + span / 2 - 0.06, 1.27, "trace the goal\nbefore each tactic", size=FS_SMALL, color=NOTE, ha="right",
         linespacing=1.1)
    xa = strip(XA, [None] * n)
    for i, x in enumerate(xa):
        text(x, STRIP_Y + CELL / 2, f"$s_{i}$", size=6.5, ha="center", color=INK)
    bracket(xa[0] - CELL / 2, xa[-1] + CELL / 2, STRIP_Y - 0.03, "one proof: goals $s_0, s_1, \\dots$")
    text(XA, 0.70, "Goal: what is left to prove.\nTactic: a command that turns\none goal into new goals.",
         size=FS_SMALL, color=NOTE, va="top", linespacing=1.25)

    # ------------------------------------------------------------------ B: label each goal's area
    header(XB, "B", "Label areas")
    xb0 = XB + 0.30
    text(XB, 1.80, "Two LLM judges give each goal\nan MSC 2020 area code", size=FS_SMALL, color=NOTE, va="center",
         linespacing=1.15)
    for r, (name, codes) in enumerate((("J1", JUDGE_1), ("J2", JUDGE_2))):
        y = 1.50 - r * 0.19
        text(XB, y + 0.01, name, size=FS_SMALL, color=INK, fontweight="bold")
        for i, c in enumerate(codes):
            text(xb0 + i * (CELL + GAP) + CELL / 2, y, c, size=6.5, ha="center",
                 color=style.COLORS["red"] if (i in dropped) else INK,
                 fontweight="bold" if i in dropped else "normal")
    xb = strip(xb0, cons, dropped=dropped)
    x_d = xb[dropped[0]]
    # the arrow sits over the column the judges disagree on, so its head points at the hatched (dropped) box
    arrow(x_d, 1.20, x_d, STRIP_Y + CELL + 0.05)
    text(XB, STRIP_Y + CELL / 2, "Kept", size=FS_SMALL, fontweight="bold", color=INK)
    ax.plot([x_d, x_d], [STRIP_Y - 0.02, STRIP_Y - 0.09], color=MUTED, lw=0.5)
    text(x_d, STRIP_Y - 0.15, "judges disagree: dropped", size=FS_SMALL - 0.5, color=NOTE, ha="center")
    text(XB, 0.70, "Checked on gold benchmark\nstatements, judges from other\nmodel families, expert labels",
         size=FS_SMALL, color=NOTE, va="top", linespacing=1.25)

    # ------------------------------------------------------------------ C: compare neighbours at matched similarity
    header(XC, "C", "Test for runs")
    xc = strip(XC, kept)
    top, bot = STRIP_Y + CELL, STRIP_Y
    # adjacent pairs above (hero red), far pairs below (contrast blue, dashed)
    for i in range(len(kept) - 1):
        sw = kept[i] != kept[i + 1]
        arrow(xc[i], top + 0.02, xc[i + 1], top + 0.02, color=style.HERO if sw else style.COLORS["red_light"],
              lw=1.7 if sw else 0.6, rad=-0.9, head=False)
    for i, j in ((0, 3), (2, 6), (4, 7)):
        arrow(xc[i], bot - 0.02, xc[j], bot - 0.02, color=style.CONTRAST, lw=0.8, rad=0.45, ls=(0, (2.2, 1.4)),
              head=False)
    text(XC, 1.44, "Adjacent steps", size=FS_SMALL, color=style.HERO, fontweight="bold")
    text(XC + 0.86, 1.44, "thick: a switch", size=FS_SMALL, color=NOTE)
    text(XC, 0.79, "Far steps, 3 to 10 apart,\nwith equally similar goals", size=FS_SMALL,
         color=style.CONTRAST, fontweight="bold", va="top", linespacing=1.15)
    # the statistic
    text(XC, 1.835, r"$\rho_{\mathrm{wp}}$ = $\dfrac{\mathrm{switch\ rate,\ adjacent}}{\mathrm{switch\ rate,\ far}}$",
         size=FS, va="center")
    hl = headline(summary)
    if hl is not None:
        v, lo, hi = hl
        text(XC, 0.525, "Mathlib proofs:", size=FS_SMALL, color=NOTE, va="top")
        text(XC, 0.395, f"$\\rho_{{\\mathrm{{wp}}}}$ = {v:.2f} [{lo:.2f}, {hi:.2f}]", size=FS, color=style.HERO,
             fontweight="bold", va="top")
    text(XC, 1.60, "1: no order; below 1: runs", size=FS_SMALL, color=NOTE, va="center")

    # ------------------------------------------------------------------ D: describe the moves
    header(XD, "D", "Describe moves")
    xd = strip(XD, kept)
    home = max(set(kept), key=kept.count)
    # dominant area band over the whole proof ("home area" is only the hidden state of the home model)
    bracket(xd[0] - CELL / 2, xd[-1] + CELL / 2, STRIP_Y + CELL + 0.03, f"dominant area {home}", below=False)
    det = [i for i, c in enumerate(kept) if c == "03"]
    lst = [i for i, c in enumerate(kept) if c == "54"]
    bracket(xd[det[0]] - CELL / 2, xd[det[-1]] + CELL / 2, STRIP_Y - 0.03, "detour")
    bracket(xd[lst[0]] - CELL / 2, xd[lst[-1]] + CELL / 2, STRIP_Y - 0.03, "lasting")
    text(XD, 1.72, "Detour: the proof later\nreturns to the area it left.\nLasting move: it never does.", size=FS_SMALL,
         color=NOTE,
         linespacing=1.15)
    text(XD, 0.70, "Next area: hard to predict\nwithout look-ahead labels.\nCited lemmas: mix areas.",
         size=FS_SMALL, color=NOTE, va="top", linespacing=1.25)

    # ------------------------------------------------------------------ progression arrows between stages
    ymid = STRIP_Y + CELL / 2
    for x0, x1 in gut:
        arrow(x0, ymid, x1, ymid, color=INK, lw=1.0)

    fig.meta = {
        "illustrative_proof": {"judge_1": JUDGE_1, "judge_2": JUDGE_2, "consensus": cons,
                               "area_names": AREA_NAMES},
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
