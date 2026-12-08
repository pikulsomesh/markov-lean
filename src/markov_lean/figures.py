"""Paper figures over the shared tables in ``docs/schema.md``.

Every public plotting function takes arrays or DataFrames, draws on a new
Figure (or on an ``ax`` you pass), and returns the Figure. Nothing here reads
files or runs the pipeline; call :func:`save_pdf` to write a figure.

Style: seaborn's ``ticks`` look at ``paper`` scale with a sans-serif font
(Arial, falling back to Helvetica, Liberation Sans and DejaVu Sans where Arial
is not installed). Every figure is drawn inside :func:`paper_rc`, so importing
this module changes no global matplotlib settings; call :func:`use_paper_style`
to apply the same look to your own plots. PDFs embed TrueType fonts, never
Type 3, which the ICML instructions warn against. Every figure is drawn at the
size it prints, the ICML column (3.25 in) or the full text width (6.75 in), and
the paper includes it at that width, so its 8 pt text (7 pt tick labels) prints
at 8 pt; :func:`save_pdf` keeps the drawn size instead of cropping. The ICML
instructions put captions under figures and no titles inside the graphic, so
no figure draws a title by default; figures that compute a headline number
(NMI, the share of moves a flow plot covers) attach it to the Figure for the
caption instead.

Color: the validated default categorical order (light mode, since the paper
prints on white) and a one-hue blue ramp for magnitudes. Colors follow the
entity: macrostate ``i`` always gets slot ``i`` so a figure that drops a state
does not repaint the rest.

matplotlib and seaborn are optional dependencies (the ``figures`` extra), so
they are imported lazily.
"""
from __future__ import annotations

import functools
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
import pandas as pd

# Atlas palette from the shared style module (deep red hero, blue contrast, grays for context).
from .style import COLORS as _ATLAS, PALETTE as _PALETTE, SANS_SERIF as _SANS, TICK_PT as _TICK, LABEL_PT as _LABEL

CATEGORICAL = tuple(_PALETTE)
# second cues that go with the categorical colours (grayscale and colour-blind readers)
MARKERS = ("o", "s", "D", "^", "v", "P", "X", "*")
HATCHES = ("", "////", "....", "xxxx", "\\\\\\\\", "++++")
OTHER = _ATLAS["gray_light"]
TEXT = "#191919"
TEXT_SECONDARY = _ATLAS["gray_dark"]
GRID = _ATLAS["gray_bg"]
# Sequential ramp for heatmaps: atlas gray_bg -> red_light -> red -> red_dark.
BLUE_RAMP = (_ATLAS["gray_bg"], _ATLAS["red_light"], _ATLAS["red"], _ATLAS["red_dark"])
SANS_SERIF = tuple(_SANS)
# ICML 2027 two-column layout, inches.
COLUMN_WIDTH = 3.25
TEXT_WIDTH = 6.75
# Printed text sizes in points (atlas guide): axis labels at BASE_PT, ticks, legends and annotations at SMALL_PT.
BASE_PT = float(_LABEL)
SMALL_PT = float(_TICK)

__all__ = [
    "CATEGORICAL",
    "COLUMN_WIDTH",
    "TEXT_WIDTH",
    "SANS_SERIF",
    "color_for",
    "paper_rc",
    "use_paper_style",
    "nmi",
    "area_transitions",
    "implied_timescales",
    "chapman_kolmogorov",
    "chapman_kolmogorov_diagonal",
    "transition_heatmap",
    "judge_cluster_confusion",
    "area_flow",
    "area_chord",
    "area_network",
    "search_ablation",
    "search_paired",
    "panel_letters",
    "save_pdf",
    "save_all",
]


# ---------------------------------------------------------------- style
def _plt():
    import matplotlib

    import matplotlib.pyplot as plt

    return matplotlib, plt


def _sns():
    import seaborn as sns

    return sns


def color_for(i: int) -> str:
    """Categorical color for entity ``i``; past the eighth slot everything is "Other" gray."""
    return CATEGORICAL[i] if 0 <= i < len(CATEGORICAL) else OTHER


def paper_rc(font_scale: float = 1.0) -> dict:
    """matplotlib rc settings for the paper: seaborn ``ticks`` + ``paper`` context, sans-serif.

    Text sizes are set in points, not scaled from seaborn's defaults: axis
    labels and titles 8 pt, tick labels and legends 7 pt, a little under the
    9 pt ICML caption size. They are the printed sizes as long as the figure is
    included at the width it was drawn. ``font_scale`` multiplies them all.
    """
    from cycler import cycler

    sns = _sns()
    rc: dict = {}
    rc.update(sns.axes_style("ticks"))
    rc.update(sns.plotting_context("paper"))
    base, small = BASE_PT * font_scale, SMALL_PT * font_scale
    rc.update({
        "font.size": base,
        "axes.labelsize": base,
        "axes.titlesize": base,
        "figure.titlesize": base,
        "figure.labelsize": base,
        "legend.title_fontsize": base,
        "xtick.labelsize": small,
        "ytick.labelsize": small,
        "legend.fontsize": small,
    })
    rc.update({
        "font.family": "sans-serif",
        "font.sans-serif": list(SANS_SERIF),
        # math in the same sans-serif as the text; symbols the font lacks
        # (arrows, Greek in some fonts) fall back to STIX Sans
        "mathtext.fontset": "custom",
        "mathtext.rm": "sans",
        "mathtext.it": "sans:italic",
        "mathtext.bf": "sans:bold",
        "mathtext.fallback": "stixsans",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "axes.prop_cycle": cycler(color=list(CATEGORICAL)),
        "axes.edgecolor": TEXT_SECONDARY,
        "axes.labelcolor": TEXT,
        "axes.titlecolor": TEXT,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "text.color": TEXT,
        "xtick.color": TEXT_SECONDARY,
        "ytick.color": TEXT_SECONDARY,
        "xtick.labelcolor": TEXT,
        "ytick.labelcolor": TEXT,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "legend.frameon": False,
        "savefig.dpi": 300,
    })
    return rc


def use_paper_style(font_scale: float = 1.0) -> None:
    """Apply :func:`paper_rc` globally (for notebooks and one-off plots)."""
    _plt()[0].rcParams.update(paper_rc(font_scale))


def _themed(fn):
    """Draw ``fn``'s figure inside the paper style without touching global rcParams."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        matplotlib, _ = _plt()
        with matplotlib.rc_context(paper_rc()):
            return fn(*args, **kwargs)

    return wrapper


def _new_ax(ax, figsize):
    _, plt = _plt()
    if ax is not None:
        return ax.figure, ax
    fig, ax = plt.subplots(figsize=figsize, layout="constrained")
    return fig, ax


def _area_label(a, area_names: dict | None = None) -> str:
    """``area_names[a]`` if given, else "28 Measure, integration" for an MSC code, else ``str(a)``."""
    if area_names and a in area_names:
        return str(area_names[a])
    from .msc import short_title

    return short_title(a)


def _flow_label(a, area_names: dict | None = None, width: int = 15) -> str:
    """:func:`_area_label` broken into lines of at most ``width`` characters (flow plots at column width)."""
    import textwrap

    text = _area_label(a, area_names)
    return "\n".join(textwrap.wrap(text, width)) or text


def _natural_key(x) -> list:
    import re

    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"(\d+)", str(x)) if t]


def _blue_cmap():
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list("atlas_seq", BLUE_RAMP)


def _style_colorbar(ax) -> None:
    if ax.collections and getattr(ax.collections[0], "colorbar", None) is not None:
        cb = ax.collections[0].colorbar
        cb.outline.set_visible(False)
        cb.ax.tick_params(length=0)


def nmi(a: Sequence, b: Sequence) -> float:
    """Normalized mutual information with arithmetic-mean normalization.

    Matches ``sklearn.metrics.normalized_mutual_info_score`` with its default
    ``average_method="arithmetic"``. Returns 1.0 when both labelings are a
    single class (the sklearn convention) and 0.0 when only one is.
    """
    a = np.asarray(a)
    b = np.asarray(b)
    if a.shape != b.shape or a.ndim != 1:
        raise ValueError("a and b must be 1-D and the same length")
    if a.size == 0:
        raise ValueError("empty labelings")
    _, ai = np.unique(a, return_inverse=True)
    _, bi = np.unique(b, return_inverse=True)
    ka, kb = ai.max() + 1, bi.max() + 1
    if ka == 1 and kb == 1:
        return 1.0
    joint = np.zeros((ka, kb))
    np.add.at(joint, (ai, bi), 1)
    joint /= joint.sum()
    pa, pb = joint.sum(1), joint.sum(0)

    def h(p):
        p = p[p > 0]
        return float(-(p * np.log(p)).sum())

    nz = joint > 0
    mi = float((joint[nz] * np.log(joint[nz] / np.outer(pa, pb)[nz])).sum())
    denom = 0.5 * (h(pa) + h(pb))
    if denom == 0:
        return 0.0
    return float(np.clip(mi / denom, 0.0, 1.0))


def area_transitions(
    assignments: pd.DataFrame,
    area_col: str = "macrostate",
    changes_only: bool = True,
) -> pd.DataFrame:
    """Count step-to-step moves between areas within each proof.

    ``assignments`` follows the schema (``proof_id``, ``step`` and the area
    column, e.g. ``macrostate`` or a judge's ``msc``). Returns columns
    ``from_area``, ``to_area``, ``count`` sorted by count, descending.
    """
    for col in ("proof_id", "step", area_col):
        if col not in assignments.columns:
            raise KeyError(f"assignments is missing column {col!r}")
    df = assignments.sort_values(["proof_id", "step"])
    nxt = df.groupby("proof_id", sort=False)[area_col].shift(-1)
    pairs = pd.DataFrame({"from_area": df[area_col].to_numpy(), "to_area": nxt.to_numpy()})
    pairs = pairs.dropna(subset=["to_area"])
    if changes_only:
        pairs = pairs[pairs["from_area"] != pairs["to_area"]]
    if pairs.empty:
        return pd.DataFrame({"from_area": [], "to_area": [], "count": []}).astype({"count": int})
    out = pairs.groupby(["from_area", "to_area"]).size().rename("count").reset_index()
    try:  # shift() turns int areas into floats; put the original dtype back
        out["to_area"] = out["to_area"].astype(df[area_col].dtype)
    except (TypeError, ValueError):
        pass
    return out.sort_values("count", ascending=False, kind="stable").reset_index(drop=True)


# ---------------------------------------------------------------- figures
@_themed
def implied_timescales(
    lags: Sequence[float],
    timescales: np.ndarray,
    lower: np.ndarray | None = None,
    upper: np.ndarray | None = None,
    *,
    lag_unit: str = "proof steps",
    ax=None,
    figsize=(COLUMN_WIDTH, 2.4),
):
    """Implied timescales against lag time.

    ``timescales`` has shape ``(n_lags, n_timescales)``; ``lower``/``upper``
    (same shape) draw a confidence band. The shaded region under the diagonal
    is where a timescale is faster than the lag and cannot be resolved.
    """
    sns = _sns()
    lags = np.asarray(lags, dtype=float)
    ts = np.asarray(timescales, dtype=float)
    if ts.ndim == 1:
        ts = ts[:, None]
    if ts.shape[0] != lags.size:
        raise ValueError("timescales must have one row per lag")
    for name, arr in (("lower", lower), ("upper", upper)):
        if arr is not None and np.asarray(arr).reshape(ts.shape[0], -1).shape != ts.shape:
            raise ValueError(f"{name} must have the same shape as timescales")
    n = ts.shape[1]
    names = [f"$t_{{{k + 2}}}$" for k in range(n)]
    long = pd.DataFrame({
        "lag": np.repeat(lags, n),
        "timescale": ts.ravel(),
        "process": np.tile(names, lags.size),
    })
    fig, ax = _new_ax(ax, figsize)
    ax.fill_between(lags, np.full_like(lags, 1e-12), lags, color=GRID, lw=0, zorder=0)
    ax.plot(lags, lags, color=TEXT_SECONDARY, lw=1, ls="--", zorder=1)
    if lower is not None and upper is not None:
        lo = np.asarray(lower, float).reshape(ts.shape)
        hi = np.asarray(upper, float).reshape(ts.shape)
        for k in range(n):
            ax.fill_between(lags, lo[:, k], hi[:, k], color=color_for(k), alpha=0.18, lw=0)
    sns.lineplot(
        data=long, x="lag", y="timescale", hue="process", hue_order=names, style="process", style_order=names,
        palette={nm: color_for(k) for k, nm in enumerate(names)},
        markers={nm: MARKERS[k % len(MARKERS)] for k, nm in enumerate(names)}, dashes=False,
        markersize=4, markeredgewidth=0, linewidth=1.5, ax=ax, legend=n > 1,
    )
    ax.set_yscale("log")
    positive = ts[np.isfinite(ts) & (ts > 0)]
    if positive.size:
        ax.set_ylim(min(lags.min(), positive.min()) * 0.7, positive.max() * 1.5)
    ax.set_xlabel(f"lag $\\tau$ ({lag_unit})")
    ax.set_ylabel("implied timescale" if len(lag_unit) > 6 else f"implied timescale ({lag_unit})")
    ax.grid(axis="y")
    if n > 1:  # above the plot, where it cannot sit on a line; at most 6 per row so 7 pt fits the column
        ax.legend(title=None, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=min(n, 6),
                  borderaxespad=0.2, handlelength=1.2, handletextpad=0.4, columnspacing=0.9,
                  fontsize=SMALL_PT)
    return fig


def _ck_arrays(lags, predicted, estimated, estimated_err, labels):
    lags = np.asarray(lags, dtype=float)
    pred = np.asarray(predicted, dtype=float)
    est = np.asarray(estimated, dtype=float)
    if pred.shape != est.shape or pred.ndim != 3 or pred.shape[1] != pred.shape[2]:
        raise ValueError("predicted and estimated must both be (n_lags, m, m)")
    if pred.shape[0] != lags.size:
        raise ValueError("one matrix per lag")
    m = pred.shape[1]
    labels = list(labels) if labels is not None else [str(i) for i in range(m)]
    if len(labels) != m:
        raise ValueError("labels must have one entry per macrostate")
    err = None if estimated_err is None else np.asarray(estimated_err, float).reshape(pred.shape)
    return lags, pred, est, err, m, labels


def _ck_panel(ax, lags, pred, est, err, i, l) -> None:
    ax.plot(lags, pred[:, i, l], color=color_for(0), lw=1.2, label="model $T(\\tau)^k$")
    if err is not None:
        ax.errorbar(lags, est[:, i, l], yerr=err[:, i, l], fmt="none", ecolor=color_for(1), elinewidth=0.8)
    ax.plot(lags, est[:, i, l], ls="none", marker="o", ms=2.5, mew=0, color=color_for(1),
            label="estimate $T(k\\tau)$")
    ax.set_ylim(-0.05, 1.05)
    ax.set_yticks([0, 0.5, 1])
    ax.set_yticklabels(["0", "", "1"])
    ax.tick_params(length=2, pad=1.5)


@_themed
def chapman_kolmogorov(
    lags: Sequence[float],
    predicted: np.ndarray,
    estimated: np.ndarray,
    estimated_err: np.ndarray | None = None,
    *,
    labels: Sequence[str] | None = None,
    lag_unit: str = "proof steps",
    figsize: tuple[float, float] | None = None,
):
    """Chapman-Kolmogorov test as an ``m x m`` grid (the appendix figure).

    ``predicted[j]`` is the model's ``T(tau)^k`` and ``estimated[j]`` is
    ``T(k tau)`` estimated directly, both ``(m, m)`` macrostate transition
    matrices at ``lags[j] = k tau``. Panel ``(i, l)`` shows the transition probability ``P(i -> l)``;
    rows are labelled "from" down the left and columns "to" along the top, so
    the panels carry no text of their own. ``estimated_err`` (same shape)
    draws error bars on the estimate. The default size is the full text width,
    for a ``figure*``. :func:`chapman_kolmogorov_diagonal` draws the main-text
    version at the column width.
    """
    lags, pred, est, err, m, labels = _ck_arrays(lags, predicted, estimated, estimated_err, labels)
    _, plt = _plt()
    if figsize is None:  # full text width (the appendix figure*), panels about 0.6 in wide
        figsize = (TEXT_WIDTH, min(8.5, 0.9 + 0.55 * m))
    fig, axes = plt.subplots(m, m, sharex=True, sharey=True, figsize=figsize, layout="constrained", squeeze=False)
    fig.get_layout_engine().set(w_pad=0.01, h_pad=0.01, wspace=0.02, hspace=0.02)
    for i in range(m):
        for l in range(m):
            ax = axes[i, l]
            _ck_panel(ax, lags, pred, est, err, i, l)
            if i == 0:
                ax.set_title(f"to {labels[l]}", fontsize=SMALL_PT, pad=2)
            if l == 0:
                ax.set_ylabel(f"from {labels[i]}", fontsize=SMALL_PT, labelpad=2)
    # no figure-wide y label: it would sit on the "from" row labels; the caption says what is plotted
    fig.supxlabel(f"lag $k\\tau$ ({lag_unit})")
    handles, names = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, names, loc="outside upper center", ncol=2)
    return fig


@_themed
def chapman_kolmogorov_diagonal(
    lags: Sequence[float],
    predicted: np.ndarray,
    estimated: np.ndarray,
    estimated_err: np.ndarray | None = None,
    *,
    labels: Sequence[str] | None = None,
    lag_unit: str = "proof steps",
    ncols: int | None = None,
    figsize: tuple[float, float] | None = None,
):
    """Chapman-Kolmogorov test, stay-in-place panels only: ``P(i -> i)`` for each macrostate.

    The same inputs as :func:`chapman_kolmogorov`, drawn as ``m`` panels in
    rows of ``ncols`` (default 5) at the column width, for the main text.
    """
    lags, pred, est, err, m, labels = _ck_arrays(lags, predicted, estimated, estimated_err, labels)
    _, plt = _plt()
    ncols = ncols or min(m, 5)
    nrows = -(-m // ncols)
    if figsize is None:
        figsize = (COLUMN_WIDTH, 0.62 + 0.78 * nrows)
    fig, axes = plt.subplots(nrows, ncols, sharex=True, sharey=True, figsize=figsize, layout="constrained",
                             squeeze=False)
    fig.get_layout_engine().set(w_pad=0.01, h_pad=0.01, wspace=0.02, hspace=0.02)
    for k, ax in enumerate(axes.flat):
        if k >= m:
            ax.set_visible(False)
            continue
        _ck_panel(ax, lags, pred, est, err, k, k)
        ax.set_title(labels[k], fontsize=SMALL_PT, pad=2)   # the y label says these are stays
    fig.supxlabel(f"lag $k\\tau$ ({lag_unit})")
    fig.supylabel("P(stay)")
    handles, names = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, names, loc="outside upper center", ncol=2)
    return fig


@_themed
def transition_heatmap(
    T: np.ndarray,
    labels: Sequence[str] | None = None,
    *,
    annotate: bool = False,
    check_stochastic: bool = True,
    ax=None,
    figsize=(COLUMN_WIDTH, 2.6),
):
    """Macrostate transition matrix as a heatmap (rows: from, columns: to).

    Cells carry no numbers by default (the colour scale reads them); pass
    ``annotate=True`` for a small matrix on a slide.
    """
    sns = _sns()
    T = np.asarray(T, dtype=float)
    if T.ndim != 2 or T.shape[0] != T.shape[1]:
        raise ValueError("T must be square")
    if check_stochastic and not np.allclose(T.sum(1), 1.0, atol=1e-6):
        raise ValueError("rows of T must sum to 1")
    m = T.shape[0]
    labels = list(labels) if labels is not None else [str(i) for i in range(m)]
    if len(labels) != m:
        raise ValueError("labels must have one entry per macrostate")
    frame = pd.DataFrame(T, index=pd.Index(labels, name="from"), columns=pd.Index(labels, name="to"))
    fig, ax = _new_ax(ax, figsize)
    sns.heatmap(
        frame, ax=ax, cmap=_blue_cmap(), vmin=0, vmax=1, square=True,
        annot=annotate, fmt=".2f", annot_kws={"fontsize": SMALL_PT},
        linewidths=1, linecolor="white", cbar_kws={"shrink": 0.85},
    )
    ax.tick_params(length=0)
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    if m > 8:  # 9 pt labels such as "M10" would touch side by side
        ax.set_xticklabels(ax.get_xticklabels(), rotation=90)
    _style_colorbar(ax)
    return fig


@_themed
def judge_cluster_confusion(
    clusters: Sequence | pd.Series,
    judge_labels: Sequence | pd.Series,
    *,
    normalize: str | None = "row",
    annotate: bool | None = None,
    cluster_name: str = "macrostate",
    judge_name: str = "judge MSC",
    area_names: dict | None = None,
    ax=None,
    figsize=(COLUMN_WIDTH, 3.0),
):
    """Contingency of macrostates (rows) against judge MSC codes (columns).

    The NMI between the two labelings is attached as ``fig.nmi`` for the
    caption (the figure draws no title).

    ``normalize`` is ``"row"`` (each macrostate sums to 1), ``"all"`` or
    ``None`` (raw counts). Pass the ``macrostate`` column of ``assignments``
    and the ``msc`` column of ``labels`` after merging on ``proof_id, step``.
    ``annotate`` defaults to no numbers in the cells (the colour scale reads
    them). MSC codes on the columns are labelled with their short names
    (:func:`markov_lean.msc.short_title`); ``area_names`` (code -> label)
    overrides that, and labels that are not MSC codes are left as they are.
    """
    sns = _sns()
    c = pd.Series(np.asarray(clusters), name=cluster_name)
    j = pd.Series(np.asarray(judge_labels), name=judge_name)
    if len(c) != len(j):
        raise ValueError("clusters and judge_labels must be the same length")
    keep = c.notna() & j.notna()
    c, j = c[keep], j[keep]
    if c.empty:
        raise ValueError("no rows with both a cluster and a judge label")
    score = nmi(c.to_numpy(), j.astype(str).to_numpy())
    table = pd.crosstab(c, j)
    table = table.loc[sorted(table.index, key=_natural_key)]  # M1, M2, ..., M10, not M1, M10, M2
    if normalize == "row":
        shown = table.div(table.sum(axis=1), axis=0)
    elif normalize == "all":
        shown = table / table.to_numpy().sum()
    elif normalize is None:
        shown = table.astype(float)
    else:
        raise ValueError("normalize must be 'row', 'all' or None")
    if annotate is None:
        annotate = False
    shown.index = shown.index.map(str)
    shown.columns = shown.columns.map(lambda a: _area_label(a, area_names))
    vmax = 1.0 if normalize else max(float(shown.to_numpy().max()), 1.0)
    fig, ax = _new_ax(ax, figsize)
    sns.heatmap(
        shown, ax=ax, cmap=_blue_cmap(), vmin=0, vmax=vmax,
        annot=annotate, fmt=".2f" if normalize else ".0f", annot_kws={"fontsize": SMALL_PT},
        linewidths=0.5, linecolor="white", cbar_kws={"shrink": 0.85}, xticklabels=1, yticklabels=1,
    )
    ax.set_xticklabels(ax.get_xticklabels(), rotation=90)
    ax.set_xlabel(judge_name)
    ax.set_ylabel(cluster_name)
    ax.tick_params(length=0)
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    _style_colorbar(ax)
    fig.nmi = score  # for the caption
    return fig


@_themed
def area_flow(
    transitions: pd.DataFrame,
    *,
    top: int | None = 12,
    area_names: dict | None = None,
    gap: float = 0.02,
    ax=None,
    figsize=(COLUMN_WIDTH, 2.8),
):
    """Sankey-style flow between areas: a stacked "from" bar, a stacked "to" bar, bands between.

    ``transitions`` has columns ``from_area``, ``to_area``, ``count`` (see
    :func:`area_transitions`). Only the ``top`` largest flows are drawn. For
    the caption, ``fig.flows_shown``, ``fig.moves_shown`` and ``fig.moves_total``
    say how much of the table that covers (the figure draws no title). Band
    color follows the source area. Areas that are MSC codes are labelled "code short name" (:func:`markov_lean.msc.short_title`);
    ``area_names`` (area -> label) overrides that, and other labels such as
    macrostates are left as they are.
    seaborn has no flow plot, so this one is drawn with matplotlib patches in
    the same style.
    """
    from matplotlib.patches import PathPatch, Rectangle
    from matplotlib.path import Path as MPath

    for col in ("from_area", "to_area", "count"):
        if col not in transitions.columns:
            raise KeyError(f"transitions is missing column {col!r}")
    df = transitions[transitions["count"] > 0].copy()
    if df.empty:
        raise ValueError("no flows to draw")
    total = float(df["count"].sum())
    df = df.sort_values("count", ascending=False, kind="stable")
    if top is not None:
        df = df.head(top)
    shown = float(df["count"].sum())
    # a stable area order (and so a stable color) from the full table, not the cut
    order = sorted(set(transitions["from_area"]) | set(transitions["to_area"]), key=lambda x: str(x))
    color = {a: color_for(i) for i, a in enumerate(order)}

    def stack(col):
        sums = df.groupby(col)["count"].sum()
        sums = sums.reindex([a for a in order if a in sums.index])
        n = len(sums)
        scale = (1 - gap * max(n - 1, 0)) / shown
        pos, y = {}, 1.0
        for a, v in sums.items():
            h = v * scale
            pos[a] = [y - h, y, y]  # bottom, top, cursor (bands fill top-down)
            y -= h + gap
        return pos, scale

    left, scale = stack("from_area")
    right, _ = stack("to_area")
    fig, ax = _new_ax(ax, figsize)
    xl, xr, w = 0.0, 1.0, 0.05
    for a, (b, t, _) in left.items():
        ax.add_patch(Rectangle((xl - w, b), w, t - b, color=color[a], lw=0))
        ax.text(xl - w - 0.02, (b + t) / 2, _flow_label(a, area_names), ha="right", va="center", fontsize=SMALL_PT,
                linespacing=1.0)
    for a, (b, t, _) in right.items():
        ax.add_patch(Rectangle((xr, b), w, t - b, color=color[a], lw=0))
        ax.text(xr + w + 0.02, (b + t) / 2, _flow_label(a, area_names), ha="left", va="center", fontsize=SMALL_PT,
                linespacing=1.0)
    for _, row in df.iterrows():
        h = row["count"] * scale
        lt = left[row["from_area"]][2]
        rt = right[row["to_area"]][2]
        left[row["from_area"]][2] -= h
        right[row["to_area"]][2] -= h
        xm = (xl + xr) / 2
        verts = [
            (xl, lt), (xm, lt), (xm, rt), (xr, rt),
            (xr, rt - h), (xm, rt - h), (xm, lt - h), (xl, lt - h), (xl, lt),
        ]
        codes = [MPath.MOVETO, MPath.CURVE4, MPath.CURVE4, MPath.CURVE4,
                 MPath.LINETO, MPath.CURVE4, MPath.CURVE4, MPath.CURVE4, MPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MPath(verts, codes), facecolor=color[row["from_area"]], alpha=0.35, lw=0))
    ax.set_xlim(-1.0, 2.0)  # room for two-line labels ("28 Measure," / "integration") at 9 pt on both sides
    ax.set_ylim(-0.08, 1.02)
    ax.axis("off")
    ax.text(xl - w / 2, -0.03, "from", ha="center", va="top", fontsize=SMALL_PT, color=TEXT_SECONDARY)
    ax.text(xr + w / 2, -0.03, "to", ha="center", va="top", fontsize=SMALL_PT, color=TEXT_SECONDARY)
    fig.flows_shown, fig.moves_shown, fig.moves_total = len(df), int(shown), int(total)
    return fig


def _area_groups(transitions: pd.DataFrame, top: int | None, other: str | None) -> tuple[pd.DataFrame, list, float]:
    """Keep the ``top`` areas with the most moves in or out and fold the rest into ``other``.

    With ``other=None`` the rest are dropped instead, with every move that touches them.

    Returns the folded table (moves within ``other`` dropped, since they are
    not drawn), the area order around the circle (MSC order, so neighbouring
    fields sit together, ``other`` last) and the total number of moves.
    """
    for col in ("from_area", "to_area", "count"):
        if col not in transitions.columns:
            raise KeyError(f"transitions is missing column {col!r}")
    df = transitions[(transitions["count"] > 0) & (transitions["from_area"] != transitions["to_area"])]
    if df.empty:
        raise ValueError("no flows to draw")
    total = float(df["count"].sum())
    vol = df.groupby("from_area")["count"].sum().add(df.groupby("to_area")["count"].sum(), fill_value=0)
    vol = vol.sort_values(ascending=False, kind="stable")
    keep = list(vol.index if top is None else vol.index[:top])
    if len(keep) < len(vol) and other is None:
        df = df[df["from_area"].isin(keep) & df["to_area"].isin(keep)]
    elif len(keep) < len(vol):
        fold = lambda a: a if a in keep else other  # noqa: E731
        df = df.assign(from_area=df["from_area"].map(fold), to_area=df["to_area"].map(fold))
        df = df[df["from_area"] != df["to_area"]]
        df = df.groupby(["from_area", "to_area"], as_index=False)["count"].sum()
    order = sorted(keep, key=_natural_key)
    if other is not None and (df["from_area"] == other).any() or (df["to_area"] == other).any():
        order.append(other)
    return df.reset_index(drop=True), order, total


def _wrap_label(text: str, width: int = 14) -> str:
    """Break "13 Commutative algebra" after the code, and long names once more, for labels around a circle."""
    import textwrap

    code, _, name = text.partition(" ")
    if not name or not code.isdigit():
        return "\n".join(textwrap.wrap(text, width)) or text
    return code + "\n" + "\n".join(textwrap.wrap(name, width))


def _ring_label(ax, angle: float, r: float, text: str) -> None:
    """Horizontal label just outside a circle at ``angle`` (radians), aligned away from the centre."""
    x, y = r * np.cos(angle), r * np.sin(angle)
    c, s = np.cos(angle), np.sin(angle)
    ha = "center" if abs(c) < 0.25 else ("left" if c > 0 else "right")
    va = "center" if abs(s) < 0.5 else ("bottom" if s > 0 else "top")
    ax.text(x, y, text, ha=ha, va=va, fontsize=SMALL_PT, linespacing=1.0)


@_themed
def area_chord(
    transitions: pd.DataFrame,
    *,
    top: int | None = 8,
    area_names: dict | None = None,
    other: str = "Other",
    gap_deg: float = 2.5,
    tick: float | None = 0.01,
    show_share: bool = True,
    wrap: int = 14,
    ax=None,
    figsize=(COLUMN_WIDTH, 2.9),
):
    """Directed chord diagram of moves between areas within proofs.

    ``transitions`` has columns ``from_area``, ``to_area``, ``count`` (see
    :func:`area_transitions`). The ``top`` areas with the most moves in or out
    get their own arc and color; the rest are folded into ``other`` (gray) and
    moves inside ``other`` are dropped. Each arc's length is the area's moves
    out plus moves in. A ribbon is one directed flow: it leaves its source
    flat at the ring, in the source's color, and ends in a point at its
    target. A ribbon's opacity also grows with its size. Areas go round
    clockwise from the top in MSC order, so related fields sit side by side.
    For scale, a tick marks every ``tick`` of the circle (1% by default; every
    fifth tick is longer) and, with ``show_share``, each label gives the area's
    share of the circle, i.e. of all move ends (each move drawn has a start and
    an end, so the shares add to 100%). For the caption, ``fig.areas_shown``,
    ``fig.moves_shown`` and ``fig.moves_total`` say how much is drawn.
    seaborn has no chord plot, so this is drawn with matplotlib patches.
    """
    from matplotlib.patches import PathPatch, Wedge
    from matplotlib.path import Path as MPath

    df, order, total = _area_groups(transitions, top, other)
    shown = float(df["count"].sum())
    idx = {a: i for i, a in enumerate(order)}
    color = {a: (OTHER if a == other else color_for(i)) for i, a in enumerate(order)}
    n = len(order)
    out = df.groupby("from_area")["count"].sum()
    inn = df.groupby("to_area")["count"].sum()
    vol = np.array([out.get(a, 0) + inn.get(a, 0) for a in order], dtype=float)
    gap = np.deg2rad(gap_deg)
    span = 2 * np.pi - gap * n
    unit = span / vol.sum()
    # clockwise from 12 o'clock: area k covers angles [start_k - vol_k * unit, start_k]
    starts, ang = {}, np.pi / 2
    for a, v in zip(order, vol):
        starts[a] = (ang - v * unit, ang)
        ang -= v * unit + gap
    # within an area, ends are ordered by the partner's position clockwise, out before in,
    # which keeps ribbons from crossing near the ring
    ends: dict = {}
    for a in order:
        k = idx[a]
        items = []
        for _, row in df[(df["from_area"] == a) | (df["to_area"] == a)].iterrows():
            is_out = row["from_area"] == a
            partner = row["to_area"] if is_out else row["from_area"]
            items.append(((idx[partner] - k) % n, 0 if is_out else 1, partner, is_out, float(row["count"])))
        items.sort(key=lambda t: (-t[0], t[1]))  # counter-clockwise partners first: they sit at the arc's start
        cur = starts[a][1]
        for _, _, partner, is_out, c in items:
            ends[(a, partner, is_out)] = (cur - c * unit, cur)
            cur -= c * unit

    fig, ax = _new_ax(ax, figsize)
    R, ring = 1.0, 0.07

    def pt(t, r=R):
        return (r * np.cos(t), r * np.sin(t))

    def arc(t0, t1, r=R):
        # cubic Bezier pieces for an arc from t0 to t1 (any direction), at most 90 degrees each
        k = max(1, int(np.ceil(abs(t1 - t0) / (np.pi / 2))))
        ts = np.linspace(t0, t1, k + 1)
        verts = []
        for a0, a1 in zip(ts[:-1], ts[1:]):
            h = 4 / 3 * np.tan((a1 - a0) / 4) * r
            p0, p3 = np.array(pt(a0, r)), np.array(pt(a1, r))
            p1 = p0 + h * np.array([-np.sin(a0), np.cos(a0)])
            p2 = p3 - h * np.array([-np.sin(a1), np.cos(a1)])
            verts += [tuple(p1), tuple(p2), tuple(p3)]
        return verts

    # ribbons, largest last so they are drawn on top; opacity grows with the flow too
    cmax = float(df["count"].max())
    for _, row in df.sort_values("count", kind="stable").iterrows():
        s, t = row["from_area"], row["to_area"]
        s0, s1 = ends[(s, t, True)]
        t0, t1 = ends[(t, s, False)]
        tip = R - 0.03
        tm = (t0 + t1) / 2
        verts = [pt(s0)]
        codes = [MPath.MOVETO]
        a = arc(s0, s1)
        verts += a
        codes += [MPath.CURVE4] * len(a)
        verts += [(0.0, 0.0), pt(t0, tip)]
        codes += [MPath.CURVE3, MPath.CURVE3]
        verts += [pt(tm)]
        codes += [MPath.LINETO]
        verts += [pt(t1, tip)]
        codes += [MPath.LINETO]
        verts += [(0.0, 0.0), pt(s0)]
        codes += [MPath.CURVE3, MPath.CURVE3]
        verts.append(pt(s0))
        codes.append(MPath.CLOSEPOLY)
        ax.add_patch(PathPatch(MPath(verts, codes), facecolor=color[s], lw=0.25, edgecolor="white",
                               alpha=0.15 + 0.7 * float(row["count"]) / cmax))
    for a in order:
        t0, t1 = starts[a]
        ax.add_patch(Wedge((0, 0), R + ring, np.rad2deg(t0), np.rad2deg(t1), width=ring,
                           facecolor=color[a], lw=0))
        label = _wrap_label(other if a == other else _area_label(a, area_names), wrap)
        if show_share:
            label += f"\n{vol[idx[a]] / vol.sum():.0%}"
        _ring_label(ax, (t0 + t1) / 2, R + ring + 0.07, label)
        if tick:
            step = tick * vol.sum()
            for k in range(int(np.floor(vol[idx[a]] / step + 1e-9)) + 1):
                ang = t1 - k * step * unit
                ln = 0.045 if k % 5 == 0 else 0.022
                (xa, ya), (xb, yb) = pt(ang, R + ring + 0.005), pt(ang, R + ring + 0.005 + ln)
                ax.plot([xa, xb], [ya, yb], color=TEXT_SECONDARY, lw=0.4, solid_capstyle="butt")
    lim = R + ring
    ax.set_xlim(-lim * 1.02, lim * 1.02)
    ax.set_ylim(-lim * 1.02, lim * 1.02)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.areas_shown = sum(a != other for a in order)
    fig.moves_shown, fig.moves_total = int(shown), int(total)
    return fig


@_themed
def area_network(
    transitions: pd.DataFrame,
    *,
    top: int | None = 8,
    edges: int | None = 16,
    steps: pd.Series | None = None,
    area_names: dict | None = None,
    other: str | None = None,
    weight: str = "prob",
    labels: bool = True,
    label_min: float = 0.0,
    wrap: int = 14,
    ax=None,
    figsize=(COLUMN_WIDTH, 2.9),
):
    """Radial network of moves between areas: areas on a circle, curved arrows between them.

    The ``top`` areas with the most moves in or out are placed clockwise from
    the top in MSC order; moves touching any other area are left out, unless
    ``other`` names a node to fold them into as in :func:`area_chord`. Node area is
    proportional to ``steps`` (area -> number of steps) when given, else to
    moves in and out. The ``edges`` largest directed flows (by count) are drawn
    as arrows in the source's color; a flow and its reverse bend to opposite
    sides. Each arrow's width and opacity grow with its ``weight``: ``"prob"``
    (default) is the transition probability P(next area = target | the proof
    leaves the source area), i.e. the flow's count over every area change out of
    the source in the full table, and ``"count"`` is the raw number of moves.
    With ``labels`` the probability is printed on every drawn arrow whose
    probability is at least ``label_min``. For the caption, ``fig.areas_shown``,
    ``fig.flows_shown``, ``fig.moves_shown``, ``fig.moves_total`` and
    ``fig.prob_range`` (smallest and largest probability drawn).
    """
    from matplotlib.patches import Circle, FancyArrowPatch

    if weight not in ("prob", "count"):
        raise ValueError("weight must be 'prob' or 'count'")
    df, order, total = _area_groups(transitions, top, other)
    df = df.sort_values("count", ascending=False, kind="stable")
    # leaving an area counts every change out of it in the full table, not only those drawn
    raw = transitions[(transitions["count"] > 0) & (transitions["from_area"] != transitions["to_area"])]
    leaving = raw.groupby("from_area")["count"].sum()
    folded_out = df.groupby("from_area")["count"].sum()
    out_total = {a: float(folded_out.get(a, 0) if a == other else leaving.get(a, 0)) for a in order}
    df = df.assign(prob=[c / max(out_total[f], 1.0) for f, c in zip(df["from_area"], df["count"])])
    drawn = df if edges is None else df.head(edges)
    color = {a: (OTHER if a == other else color_for(i)) for i, a in enumerate(order)}
    n = len(order)
    theta = {a: np.pi / 2 - 2 * np.pi * i / n for i, a in enumerate(order)}
    R = 1.0
    pos = {a: (R * np.cos(t), R * np.sin(t)) for a, t in theta.items()}
    if steps is not None:
        st = pd.Series(steps)
        size = {a: float(st[~st.index.isin([x for x in order if x != other])].sum()) if a == other
                else float(st.get(a, 0)) for a in order}
    else:
        out = df.groupby("from_area")["count"].sum()
        inn = df.groupby("to_area")["count"].sum()
        size = {a: float(out.get(a, 0) + inn.get(a, 0)) for a in order}
    smax = max(max(size.values()), 1.0)
    rad = {a: 0.05 + 0.11 * np.sqrt(size[a] / smax) for a in order}  # node radius, data units

    fig, ax = _new_ax(ax, figsize)
    nodes = {}
    for a in order:
        nodes[a] = Circle(pos[a], rad[a], facecolor=color[a], edgecolor="white", lw=0.8, zorder=2)
        ax.add_patch(nodes[a])
        label = other if a == other else _area_label(a, area_names)
        _ring_label(ax, theta[a], R + rad[a] + 0.05, _wrap_label(label, wrap))
    val = drawn["prob"] if weight == "prob" else drawn["count"].astype(float)
    vmax = float(val.max())
    bend = 0.22
    for (_, row), v in zip(drawn.iloc[::-1].iterrows(), val.iloc[::-1]):  # strongest drawn last, on top
        s, t = row["from_area"], row["to_area"]
        frac = float(v) / vmax
        w = 0.3 + 3.4 * frac
        # clipped to the two nodes' rims, so the head sits on the target's edge
        ax.add_patch(FancyArrowPatch(
            pos[s], pos[t], connectionstyle=f"arc3,rad={bend}", arrowstyle="-|>",
            mutation_scale=5 + 1.5 * w, lw=w, color=color[s], alpha=0.25 + 0.65 * frac,
            patchA=nodes[s], patchB=nodes[t], shrinkA=0.5, shrinkB=1.0, zorder=1,
        ))
        if labels and row["prob"] >= label_min:
            # the midpoint of matplotlib's arc3 curve (a quadratic Bezier)
            (x1, y1), (x2, y2) = pos[s], pos[t]
            mx, my = (x1 + x2) / 2 + bend / 2 * (y2 - y1), (y1 + y2) / 2 - bend / 2 * (x2 - x1)
            ax.text(mx, my, f"{row['prob']:.2f}".lstrip("0") if row["prob"] < 1 else "1",
                    ha="center", va="center", fontsize=SMALL_PT, color=TEXT, zorder=3,
                    bbox={"boxstyle": "round,pad=0.12", "facecolor": "white", "edgecolor": "none",
                          "alpha": 0.85})
    lim = R + 0.17
    ax.set_xlim(-lim * 1.05, lim * 1.05)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.areas_shown = sum(a != other for a in order)
    fig.flows_shown = len(drawn)
    fig.moves_shown, fig.moves_total = int(drawn["count"].sum()), int(total)
    fig.prob_range = (float(drawn["prob"].min()), float(drawn["prob"].max()))
    return fig


@_themed
def search_ablation(
    results: pd.DataFrame,
    *,
    method_col: str = "method",
    metric_col: str = "solved",
    group_col: str | None = None,
    err_col: str | None = None,
    errorbar=("ci", 95),
    metric_label: str = "problems solved (%)",
    ax=None,
    figsize=(COLUMN_WIDTH, 2.4),
):
    """Bars for a search ablation: one bar per method, grouped by benchmark if ``group_col`` is set.

    ``results`` is long-form: one row per method (and benchmark), or one row
    per run when there are several seeds, in which case seaborn draws the mean
    with ``errorbar`` (default a 95% bootstrap CI). Pass ``err_col`` instead to
    draw errors you computed yourself; that needs exactly one row per bar.
    Method color follows the method's first appearance in ``results`` so the
    same method keeps its color across benchmarks and figures.
    """
    sns = _sns()
    cols = [method_col, metric_col] + [c for c in (group_col, err_col) if c]
    for col in cols:
        if col not in results.columns:
            raise KeyError(f"results is missing column {col!r}")
    methods = list(dict.fromkeys(results[method_col]))
    data = results.copy()
    gcol = group_col or "__group__"
    if group_col is None:
        data[gcol] = ""
    groups = list(dict.fromkeys(data[gcol]))
    if err_col and data.duplicated([method_col, gcol]).any():
        raise ValueError("err_col needs exactly one row per method (and group)")
    fig, ax = _new_ax(ax, figsize)
    sns.barplot(
        data=data, x=gcol, y=metric_col, hue=method_col, order=groups, hue_order=methods,
        palette={m: color_for(i) for i, m in enumerate(methods)},
        errorbar=None if err_col else errorbar, err_kws={"linewidth": 1, "color": TEXT_SECONDARY},
        capsize=0.1, saturation=1, width=0.8, ax=ax,
    )
    if err_col:
        from matplotlib.container import BarContainer

        lookup = data.set_index([method_col, gcol])[err_col]
        bar_containers = [c for c in ax.containers if isinstance(c, BarContainer)]
        for meth, container in zip(methods, bar_containers):
            for bar in container:
                if not np.isfinite(bar.get_height()):
                    continue
                xc = bar.get_x() + bar.get_width() / 2
                g = groups[int(round(xc))]
                if (meth, g) not in lookup.index:
                    continue
                ax.errorbar(xc, bar.get_height(), yerr=float(lookup[(meth, g)]), fmt="none",
                            ecolor=TEXT_SECONDARY, elinewidth=1, capsize=2)
    from matplotlib.container import BarContainer

    for k, container in enumerate(c for c in ax.containers if isinstance(c, BarContainer)):
        for bar in container:  # a hatch per method, so the bars read in grayscale too
            bar.set_hatch(HATCHES[k % len(HATCHES)])
            bar.set_edgecolor("white")
            bar.set_linewidth(0.5)
    ax.set_xlabel("")
    ax.set_ylabel(metric_label)
    if group_col is None:
        ax.set_xticks([])
    ax.grid(axis="y")
    ax.set_axisbelow(True)
    legend = ax.get_legend()
    if len(methods) > 1:  # above the bars, where it cannot cover one
        sns.move_legend(ax, "lower left", bbox_to_anchor=(0, 1.0), title=None,
                        ncol=min(len(methods), 2), borderaxespad=0.2, handlelength=1.6, columnspacing=1.0)
        for k, h in enumerate(ax.get_legend().legend_handles):
            h.set_hatch(HATCHES[k % len(HATCHES)])
            h.set_edgecolor("white")
    elif legend is not None:
        legend.remove()
    return fig


@_themed
def search_paired(
    rates: pd.DataFrame,
    diffs: pd.DataFrame,
    *,
    baseline: str,
    group_col: str = "benchmark",
    method_col: str = "method",
    figsize=None,
):
    """Problems solved per search prior, and each prior's paired difference from ``baseline``.

    One row of two panels per group (benchmark). Left: the share solved under each
    method, a point with its interval. Right: the paired difference from ``baseline``
    on the problems both ran, in points, with its interval and a line at zero, so a
    null result reads as intervals across that line. The right-hand tick labels give
    the discordant problems, ``+a −b``: solved only with that prior / only with the
    baseline.

    ``rates`` has ``group_col``, ``method_col``, ``rate``, ``lo``, ``hi`` (percent);
    ``diffs`` has ``group_col``, ``method_col``, ``diff``, ``lo``, ``hi`` (points),
    ``only_cond`` and ``only_base``. Methods are drawn top to bottom in their order
    in ``rates``, and keep their color across groups.
    """
    _, plt = _plt()
    for name, frame, need in (("rates", rates, ("rate", "lo", "hi")),
                              ("diffs", diffs, ("diff", "lo", "hi", "only_cond", "only_base"))):
        for col in (group_col, method_col, *need):
            if col not in frame.columns:
                raise KeyError(f"{name} is missing column {col!r}")
    methods = list(dict.fromkeys(rates[method_col]))
    if baseline not in methods:
        raise ValueError(f"baseline {baseline!r} is not among the methods in rates")
    groups = list(dict.fromkeys(rates[group_col]))
    color = {m: color_for(i) for i, m in enumerate(methods)}
    n = len(methods)
    if figsize is None:
        figsize = (COLUMN_WIDTH, len(groups) * (0.32 + 0.24 * n) + 0.42)
    fig, axes = plt.subplots(len(groups), 2, figsize=figsize, layout="constrained", sharey=True,
                             squeeze=False, gridspec_kw={"width_ratios": [1, 1]})
    y = {m: n - 1 - i for i, m in enumerate(methods)}  # first method on top
    span = 0.0
    for g, (ax_r, ax_d) in zip(groups, axes):
        rg = rates[rates[group_col] == g].set_index(method_col)
        dg = diffs[diffs[group_col] == g].set_index(method_col)
        for m in methods:
            if m in rg.index and np.isfinite(rg.at[m, "rate"]):
                r = rg.loc[m]
                xerr = [[max(r["rate"] - r["lo"], 0)], [max(r["hi"] - r["rate"], 0)]] \
                    if np.isfinite(r["lo"]) and np.isfinite(r["hi"]) else None
                ax_r.errorbar(r["rate"], y[m], xerr=xerr, fmt="o", ms=4, color=color[m],
                              ecolor=color[m], elinewidth=1.2, capsize=2)
            if m == baseline:
                ax_d.plot(0, y[m], marker="o", ms=4, mfc="white", mec=color[m], ls="none")
                continue
            if m in dg.index and np.isfinite(dg.at[m, "diff"]):
                d = dg.loc[m]
                ok = np.isfinite(d["lo"]) and np.isfinite(d["hi"])
                xerr = [[max(d["diff"] - d["lo"], 0)], [max(d["hi"] - d["diff"], 0)]] if ok else None
                ax_d.errorbar(d["diff"], y[m], xerr=xerr, fmt="o", ms=4, color=color[m],
                              ecolor=color[m], elinewidth=1.2, capsize=2)
                span = max(span, *(abs(v) for v in (d["diff"], d["lo"], d["hi"]) if np.isfinite(v)))
        ax_d.axvline(0, color=TEXT_SECONDARY, lw=0.8, ls=(0, (3, 2)), zorder=0)
        ax_r.set_yticks([y[m] for m in methods], methods)
        ax_r.set_ylim(-0.6, n - 0.4)
        if len(groups) > 1:
            ax_r.set_ylabel(str(g))
        # discordant counts as right-hand tick labels, so the layout makes room for them
        right = ax_d.secondary_yaxis("right")
        labels = []
        for m in methods:
            if m == baseline or m not in dg.index:
                labels.append("")
            else:
                labels.append(f"+{int(dg.at[m, 'only_cond'])} \u2212{int(dg.at[m, 'only_base'])}")
        right.set_yticks([y[m] for m in methods], labels)
        right.tick_params(length=0)
        right.spines["right"].set_visible(False)
        for ax in (ax_r, ax_d):
            ax.grid(axis="x")
            ax.set_axisbelow(True)
        ax_d.tick_params(axis="y", left=False)
        ax_d.spines["left"].set_visible(False)  # the dashed zero line is the reference here
    lim = max(1.0, 1.15 * span)
    for ax_r, ax_d in axes:
        ax_d.set_xlim(-lim, lim)
    axes[-1][0].set_xlabel("solved (%)")
    axes[-1][1].set_xlabel(f"change from {baseline} (pts)")
    fig.methods = methods
    return fig


def panel_letters(fig, axes, letters: str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ", y: float = 1.02, pad_pt: float = 1.0) -> list:
    """Atlas panel letters (bold uppercase, 12 pt, :func:`markov_lean.style.panel_labels`) placed at the left edge
    of each panel's own labels, so they line up with the tick labels whatever their length.

    Draws the figure a few times under the atlas rc to measure the panels (constrained layout moves them when
    the letters are added); returns the letter texts.
    """
    from . import style

    matplotlib, _ = _plt()
    axes = list(np.ravel(axes))
    style.panel_labels(axes, letters, x=0.0, y=y)
    texts = [ax.texts[-1] for ax in axes]
    with matplotlib.rc_context(style.rc()):
        for _ in range(3):
            fig.canvas.draw()
            r = fig.canvas.get_renderer()
            for ax, t in zip(axes, texts):
                t.set_visible(False)
                left = ax.get_tightbbox(r).x0 - pad_pt * fig.dpi / 72
                t.set_visible(True)
                box = ax.get_window_extent(r)
                t.set_x((left - box.x0) / box.width)
    return texts


def save_pdf(fig, path: str | Path, **kwargs) -> Path:
    """Save ``fig`` as a PDF (creating parent folders) and return the path."""
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        path = path.with_suffix(".pdf")
    path.parent.mkdir(parents=True, exist_ok=True)
    # No tight cropping: the figure is included at the width it was drawn, so
    # cropping would rescale it and its text. constrained layout already fits
    # every label inside the figure.
    matplotlib, _ = _plt()
    # Font families resolve when the figure is drawn, so save under the paper's
    # font settings too; otherwise text falls back to the global default font.
    rc = {k: v for k, v in paper_rc().items() if k.startswith(("font.family", "font.sans-serif", "mathtext."))}
    rc["pdf.fonttype"] = 42  # embed TrueType, never Type 3
    with matplotlib.rc_context(rc):
        fig.savefig(path, format="pdf", **kwargs)
    return path


def save_all(figures: Iterable[tuple[str, object]], outdir: str | Path) -> list[Path]:
    """Save ``(name, fig)`` pairs as ``outdir/name.pdf``."""
    return [save_pdf(fig, Path(outdir) / name) for name, fig in figures]
