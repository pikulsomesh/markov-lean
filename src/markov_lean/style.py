"""Shared figure style for the paper (one style for every figure).

Import it in every new figure instead of setting fonts, sizes or colours by hand::

    from markov_lean import style
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.6), layout="constrained")
        ...
        style.panel_labels(axes)
        style.save(fig, "paper/figures/my_figure")     # PDF (vector, TrueType) + 300 dpi PNG
        style.check(fig, "results/.../my_figure")       # grayscale and deuteranopia previews

Rules it encodes:

* seaborn ``paper`` context, ``ticks`` style; 9 pt ticks and legends, 11 pt axis labels and titles;
  sans-serif (Helvetica Neue, Helvetica, Arial, then the metric-compatible Liberation Sans); TrueType
  embedded in PDF and PS (``fonttype 42``); top and right spines off.
* ICML two-column sizes at print size: 3.25 in (one column), 6.75 in (full width); never scale in LaTeX.
* Palette: deep red is the hero (the main result), blue the contrast (baselines, the earlier analysis),
  grays the context (controls).  It is not a standard colourblind set, so every colour is paired with a
  second cue (marker or line style); ``check`` writes grayscale and deuteranopia previews to look at.
* Panel letters: bold uppercase A, B, C, no parentheses, 12 pt, at each panel's top-left corner.

``figures.py`` keeps its own older style for the figures already in the paper; new figures use this.
"""
from __future__ import annotations

import contextlib
from pathlib import Path

import numpy as np

COLORS = {
    "red": "#A31F34", "red_dark": "#750014", "red_light": "#D88A96",
    "gray_dark": "#4B4B4B", "gray": "#8A8B8C", "gray_light": "#C2C0BF", "gray_bg": "#EDEDED",
    "blue": "#1F5A96", "blue_light": "#8FB3D9",
}
PALETTE = [COLORS[k] for k in ("red", "blue", "gray_dark", "red_light", "blue_light", "gray", "red_dark",
                               "gray_light")]
HERO, CONTRAST, CONTEXT = COLORS["red"], COLORS["blue"], COLORS["gray"]
# a role keeps its colour and marker in every figure
ROLE = {"result": (COLORS["red"], "o"), "baseline": (COLORS["blue"], "s"), "control": (COLORS["gray_dark"], "D"),
        "secondary": (COLORS["red_light"], "^"), "context": (COLORS["gray"], "v")}
# The five reading contexts (what an LLM labeller reads per request).  The data keep the letters A to E as keys;
# every figure and table prints the name, never the letter, so a context is never confused with a panel letter.
# Each context keeps one marker in every figure: (name, marker, colour, filled).
READING_CONTEXTS = {
    "A": ("whole proof", "o", COLORS["red"], True),
    "B": ("goal + statement", "s", COLORS["blue"], True),
    "C": ("goal only", "^", COLORS["gray_dark"], False),
    "D": ("goal + neighbours", "D", COLORS["red_light"], True),
    "E": ("goal + lemmas", "s", COLORS["blue"], False),
}


def context_name(key: str) -> str:
    """The printed name of a reading context from its data key (``A`` to ``E``)."""
    return READING_CONTEXTS[key][0]


SANS_SERIF = ["Helvetica Neue", "Helvetica", "Arial", "Liberation Sans", "DejaVu Sans"]
COLUMN_WIDTH = 3.25
TEXT_WIDTH = 6.75
TICK_PT, LABEL_PT, LETTER_PT = 9, 11, 12
REFERENCE_LINE = {"ls": "--", "lw": 0.8, "color": COLORS["gray"]}   # thin grey dashed reference, label once


def rc() -> dict:
    return {
        "font.family": "sans-serif", "font.sans-serif": SANS_SERIF,
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
        "xtick.labelsize": TICK_PT, "ytick.labelsize": TICK_PT,
        "axes.labelsize": LABEL_PT, "axes.titlesize": LABEL_PT, "font.size": TICK_PT,
        "legend.fontsize": TICK_PT, "legend.title_fontsize": TICK_PT,
        "axes.linewidth": 0.8, "lines.linewidth": 1.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "savefig.dpi": 300, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
        # math in the same sans-serif as the text; symbols it lacks fall back to STIX Sans
        "mathtext.fontset": "custom", "mathtext.rm": "sans", "mathtext.it": "sans:italic",
        "mathtext.bf": "sans:bold", "mathtext.fallback": "stixsans",
    }


def seq_cmap():
    import seaborn as sns
    return sns.blend_palette([COLORS["gray_bg"], COLORS["red_light"], COLORS["red"], COLORS["red_dark"]], as_cmap=True)


def div_cmap():
    import seaborn as sns
    return sns.blend_palette([COLORS["blue"], COLORS["gray_bg"], COLORS["red"]], as_cmap=True)


@contextlib.contextmanager
def context():
    """seaborn paper/ticks theme with the palette and rc above, restored on exit."""
    import matplotlib
    import seaborn as sns

    with matplotlib.rc_context():
        sns.set_theme(context="paper", style="ticks", palette=PALETTE)
        matplotlib.rcParams.update(rc())
        yield


def font_in_use() -> str:
    """The font matplotlib actually resolves for the sans-serif family (log it; never fall back silently)."""
    from matplotlib import font_manager
    return Path(font_manager.findfont(font_manager.FontProperties(family=SANS_SERIF))).stem


def panel_labels(axes, letters: str = "ABCDEFGH", x: float = -0.12, y: float = 1.04, xs=None) -> None:
    """Bold uppercase letters at the top-left corner of each panel (``xs`` overrides x per panel, so
    panels with long y tick labels can push their letter further left and the letters still line up)."""
    for k, ax in enumerate(np.ravel(axes)):
        ax.text(xs[k] if xs else x, y, letters[k], transform=ax.transAxes, fontweight="bold", fontsize=LETTER_PT,
                va="bottom", ha="left")


def save(fig, stem: str | Path, png: bool = True) -> list[Path]:
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    out = [stem.with_suffix(".pdf")]
    # explicit, because save() is usually called after the style context has closed: the font type is read when
    # the file is written, so without this rc the PDF falls back to Type 3 fonts (ICML asks for Type 1 or TrueType)
    import matplotlib

    kw = {"bbox_inches": "tight", "pad_inches": 0.02}
    # the whole rc, because a text's font family ("sans-serif") is resolved against the rc at draw time
    with matplotlib.rc_context(rc()):
        fig.savefig(out[0], **kw)
        if png:
            out.append(stem.with_suffix(".png"))
            fig.savefig(out[1], dpi=300, **kw)
    return out


# Machado et al. (2009) deuteranopia matrix, severity 1, on linear RGB.
_DEUTAN = np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413],
                    [-0.011820, 0.042940, 0.968881]])


def _to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def check(fig, stem: str | Path) -> list[Path]:
    """Write ``<stem>_gray.png`` and ``<stem>_deutan.png`` previews of a drawn figure to look at before
    committing (legible in grayscale, distinguishable for deuteranopia)."""
    import matplotlib
    import matplotlib.pyplot as plt

    with matplotlib.rc_context(rc()):   # fonts resolve at draw time
        fig.canvas.draw()
    rgb = np.asarray(fig.canvas.buffer_rgba(), dtype=float)[..., :3] / 255.0
    gray = rgb @ np.array([0.2126, 0.7152, 0.0722])
    deu = _to_srgb(_to_linear(rgb) @ _DEUTAN.T)
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    out = [stem.parent / f"{stem.name}_gray.png", stem.parent / f"{stem.name}_deutan.png"]
    plt.imsave(out[0], gray, cmap="gray", vmin=0, vmax=1)
    plt.imsave(out[1], deu)
    return out


def palette_distances() -> dict:
    """Smallest pairwise CIE76 distance among the first five palette colours, in normal vision, grayscale
    (lightness only) and deuteranopia; a quick numeric check that roles stay apart."""
    def lab(rgb):
        lin = _to_linear(np.asarray(rgb))
        M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
        xyz = lin @ M.T / np.array([0.95047, 1.0, 1.08883])
        f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
        return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)

    cols = np.array([[int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)] for h in PALETTE[:5]])
    out = {}
    for name, c in (("normal", cols), ("deuteranopia", _to_srgb(_to_linear(cols) @ _DEUTAN.T))):
        L = lab(c)
        d = np.linalg.norm(L[:, None] - L[None], axis=-1)
        out[name] = float(d[np.triu_indices(len(c), 1)].min())
    L = lab(cols)[:, 0]
    out["lightness_only"] = float(np.abs(L[:, None] - L[None])[np.triu_indices(len(cols), 1)].min())
    return out
