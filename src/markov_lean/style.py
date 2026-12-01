"""Shared figure style (atlas-figures guide): palette, colormaps, print sizes, panel letters, saving.

Every figure that adopts it calls ``with style.context(): ...`` and draws at ICML print size
(``COL_W`` = 3.25 in single column, ``FULL_W`` = 6.75 in full width), so 9 pt ticks and 11 pt labels are
the printed sizes; the paper includes the PDF at that width and never scales it.

Colors: red is the hero (the result a figure is about), blue the contrast (baselines, references), grays
carry context. The palette is not a standard colorblind set, so every color is paired with a second cue
(marker, line style or a direct label); ``GROUP_STYLE`` does this for AI-written / human-written / mixed.
"""
from __future__ import annotations

import contextlib
from pathlib import Path

import matplotlib as mpl

ATLAS = {
    "red": "#A31F34", "red_dark": "#750014", "red_light": "#D88A96",
    "gray_dark": "#4B4B4B", "gray": "#8A8B8C", "gray_light": "#C2C0BF", "gray_bg": "#EDEDED",
    "blue": "#1F5A96", "blue_light": "#8FB3D9",
}
PALETTE = [ATLAS[k] for k in ("red", "blue", "gray_dark", "red_light", "blue_light", "gray", "red_dark", "gray_light")]
COL_W = 3.25
FULL_W = 6.75
SANS = ["Helvetica Neue", "Helvetica", "Arial", "Liberation Sans", "DejaVu Sans"]

RC = {
    "font.family": "sans-serif",
    "font.sans-serif": SANS,
    "mathtext.fontset": "custom", "mathtext.rm": "sans", "mathtext.it": "sans:italic", "mathtext.bf": "sans:bold",
    "pdf.fonttype": 42, "ps.fonttype": 42,
    "xtick.labelsize": 9, "ytick.labelsize": 9,
    "axes.labelsize": 11, "axes.titlesize": 11,
    "legend.fontsize": 9, "legend.title_fontsize": 9,
    "axes.linewidth": 0.8, "lines.linewidth": 1.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "savefig.dpi": 300,
}

# Fixed mappings: the same category keeps its color and marker in every figure.
GROUP_STYLE = {
    "ai": {"color": ATLAS["red"], "marker": "^", "ls": "-", "label": "AI-written"},
    "human": {"color": ATLAS["blue"], "marker": "o", "ls": "-", "label": "Human-written"},
    "mixed": {"color": ATLAS["gray_dark"], "marker": "s", "ls": "--", "label": "Mixed authorship"},
}
REFERENCE = {"color": ATLAS["gray"], "lw": 0.8, "ls": "--"}  # thin grey dashed reference line, labelled once


def seq_cmap():
    import seaborn as sns
    return sns.blend_palette([ATLAS["gray_bg"], ATLAS["red_light"], ATLAS["red"], ATLAS["red_dark"]], as_cmap=True)


def div_cmap():
    import seaborn as sns
    return sns.blend_palette([ATLAS["blue"], ATLAS["gray_bg"], ATLAS["red"]], as_cmap=True)


def rc() -> dict:
    """seaborn ``paper`` context + ``ticks`` style with the atlas settings on top."""
    import seaborn as sns
    from cycler import cycler

    out: dict = {}
    out.update(sns.axes_style("ticks"))
    out.update(sns.plotting_context("paper"))
    out.update(RC)
    out["axes.prop_cycle"] = cycler(color=PALETTE)
    return out


@contextlib.contextmanager
def context():
    import matplotlib.pyplot as plt
    with plt.rc_context(rc()):
        yield


def panel_label(ax, letter: str, x: float = -0.12, y: float = 1.04) -> None:
    """Bold uppercase panel letter at the top-left corner of the panel's full area (no parentheses)."""
    ax.text(x, y, letter, transform=ax.transAxes, fontweight="bold", fontsize=12, va="bottom", ha="left")


def font_used() -> str:
    from matplotlib import font_manager
    with mpl.rc_context(RC):
        return Path(font_manager.findfont(mpl.font_manager.FontProperties(family=["sans-serif"]))).stem


def save(fig, path: str | Path, png: str | Path | None = None) -> Path:
    """Vector PDF (fonts embedded as TrueType) cropped with a 0.02 in pad; optional 300 dpi PNG."""
    path = Path(path).with_suffix(".pdf")
    path.parent.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context(RC):
        fig.savefig(path, bbox_inches="tight", pad_inches=0.02)
        if png is not None:
            Path(png).parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(png, dpi=300, bbox_inches="tight", pad_inches=0.02)
    return path
