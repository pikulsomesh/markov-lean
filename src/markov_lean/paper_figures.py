"""Main-text and appendix figures of the paper, redesigned for print (Dec 2026).

Every figure here uses the shared style (:mod:`markov_lean.style`): the atlas palette (red the result, blue the
baseline, grays the context), Helvetica/Arial or Liberation Sans, 9 pt ticks and 11 pt labels at true ICML
print size, bold A/B/C panel letters, and a second cue (marker, line style or direct label) beside every colour.

Figures (``python -m markov_lean.paper_figures all --out paper/figures``):

* ``fig_area_moves`` (main text, Figure 2; Figure 1 is the schematic in ``schematic.py``).  What the paper measures, on real proofs: (A) three Mathlib proofs as
  strips of steps coloured by the judges' area, a black bar at each switch and the MSC code under each run;
  (B) switches per move against the within-proof shuffle expectation by proof length, with the overall ratio;
  (C) where steps go when they change area: a row-normalized transition heatmap of the eight largest areas, the
  stay share on the diagonal; (D) the strongest links between areas as an undirected network, edge width = moves
  both ways, translucent, no numbers on edges.  It replaces the two-column flow (``area_flow``), the chord
  diagram (``area_chord``) and the radial network (``area_network``).
* ``fig_coherence`` (main text).  The confound analysis: (A) the ratio by goal-target Jaccard bin, raw against
  matched; (B) from the raw ratio to the matched and calibrated ones, then labellers that see no proof context;
  (C) sensitivity of the matched ratio (matching cells, one judge, proof length).
* ``fig_projects`` (main text).  Research formalizations under every judge: (A) switch ratio against the
  shuffle, (B) the within-proof matched ratio, (C) the length-adjusted AI − human and RH contrasts with
  95% intervals.  Needs each judge's ``ai_cases`` run folder (on the Mac); the cloud can render a preview from a
  ``REPORT.md``.
* ``fig_area_matrix`` (appendix).  The full area-to-area move counts behind Figure 1C and D, every area with at
  least ``min_steps`` labelled steps, log colour scale.
* ``fig_coherence_folders`` (appendix).  The matched ratio per Mathlib folder with 95% bootstrap intervals.

Inputs are files, never typed numbers: the pilot's judge labels (``judge_labels.parquet``, consensus of the two
Claude judges), the pilot's steps (``sample_steps.parquet``, for tactic names), the confound run's
``summary.json`` and the ``ai_cases`` run folders.  Each figure also writes the numbers it draws as a JSON next to
it (``<name>.json``) so the text, the website and a reviewer can check them.
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import style

PILOT_DIR = Path("data/repro")
# a pilot folder holds judge_labels.parquet and sample_steps.parquet; data/repro keeps the same tables as
# pilot_judge_labels.parquet and pilot_steps.parquet
PILOT_NAMES = {"judge_labels.parquet": "pilot_judge_labels.parquet", "sample_steps.parquet": "pilot_steps.parquet"}
# per-proof switch tables of the NIM judges' ai_cases runs (work*/<case>/proofs_judge.csv) and of the Claude case
# runs (cases/<case>/switches/), copied from branch mac-results; see data/repro/README.md
PROJECTS_REPRO = Path("data/repro/projects_fig")


def _pilot(folder: str | Path, name: str) -> Path:
    """``folder/name``, else the data/repro name of the same table (``PILOT_NAMES``)."""
    p = Path(folder) / name
    return p if p.exists() or not (Path(folder) / PILOT_NAMES.get(name, name)).exists() else \
        Path(folder) / PILOT_NAMES[name]
CONSENSUS_JUDGES = ("claude-haiku-5-5", "claude-sonnet-5-5")
LENGTH_BANDS = [(2, 7, "2–7"), (8, 15, "8–15"), (16, 31, "16–31"), (32, 10_000, "32+")]
# Three proofs for Figure 1A, each titled by what it proves in plain words (the reader need not know Lean): one
# that never leaves its area (the common case), one that switches once and one that goes back and forth.  Chosen
# from ``example_candidates`` (fully labelled, 8-12 steps, no nested tactic blocks); the figure falls back to the
# first candidates if an id is missing from the labels.
EXAMPLE_PROOFS: dict[str, str] = {
    "leandojo:Real.sin_arccos": "sin(arccos x) = √(1 − x²)",
    "leandojo:Cardinal.mk_real": "The real numbers have the cardinality of the continuum",
    "leandojo:IsPGroup.card_eq_or_dvd": "A finite p-group has order 1 or a multiple of p",
}
SHORT_AREA = {"03": "Logic, set theory"}  # MSC 03 covers set theory; "Logic" alone misleads


# ------------------------------------------------------------------------------------------------ area labels
def area_name(code: str) -> str:
    from . import msc

    if code in SHORT_AREA:
        return SHORT_AREA[code]
    return "Other" if code == "other" else msc.short_title(code, with_code=False)


def consensus_steps(labels: pd.DataFrame) -> pd.DataFrame:
    """One row per step (step >= 0) that both judges label with the same two-digit code: proof_id, step, area.
    Steps the judges disagree on are dropped, as in the paper (Section 3.2)."""
    lab = labels[labels["step"] >= 0]
    wide = lab.pivot_table(index=["proof_id", "step"], columns="judge", values="msc", aggfunc="first")
    a, b = CONSENSUS_JUDGES
    wide = wide.dropna(subset=[a, b])
    agree = wide[wide[a] == wide[b]]
    out = agree[[a]].rename(columns={a: "area"}).reset_index()
    return out.sort_values(["proof_id", "step"]).reset_index(drop=True)


def proof_sequences(cons: pd.DataFrame) -> dict[str, np.ndarray]:
    return {pid: g["area"].to_numpy() for pid, g in cons.groupby("proof_id", sort=False)}


def switch_stats(seqs: dict[str, np.ndarray]) -> pd.DataFrame:
    """Per proof with >= 2 labelled steps: length L, switch rate s_p and its within-proof shuffle expectation
    (Eq. 2 of the paper: 1 - sum_a n_a (n_a - 1) / (L (L - 1)))."""
    rows = []
    for pid, y in seqs.items():
        L = len(y)
        if L < 2:
            continue
        s = float(np.mean(y[1:] != y[:-1]))
        _, n = np.unique(y, return_counts=True)
        e = 1.0 - float(np.sum(n * (n - 1))) / (L * (L - 1))
        rows.append((pid, L, s, e, int(np.sum(y[1:] != y[:-1]))))
    return pd.DataFrame(rows, columns=["proof_id", "L", "switch_rate", "shuffle", "switches"])


def move_counts(seqs: dict[str, np.ndarray]) -> pd.DataFrame:
    """Counts of consecutive labelled-step pairs (from, to), including stays."""
    pairs: dict[tuple[str, str], int] = {}
    for y in seqs.values():
        for a, b in itertools.pairwise(y):
            pairs[(a, b)] = pairs.get((a, b), 0) + 1
    df = pd.Series(pairs).rename("n").reset_index()
    df.columns = ["from", "to", "n"]
    return df


def _boot_ratio_ci(st: pd.DataFrame, n_boot: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    s, e = st["switch_rate"].to_numpy(), st["shuffle"].to_numpy()
    idx = rng.integers(0, len(st), size=(n_boot, len(st)))
    r = s[idx].mean(1) / e[idx].mean(1)
    return float(s.mean() / e.mean()), float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))


def _boot_mean_ci(x: np.ndarray, n_boot: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    m = x[rng.integers(0, len(x), size=(n_boot, len(x)))].mean(1)
    return float(x.mean()), float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def example_candidates(cons: pd.DataFrame, steps: pd.DataFrame, lo: int = 10, hi: int = 16) -> pd.DataFrame:
    """Fully labelled proofs of lo..hi steps, with their number of areas, switches and Mathlib folder."""
    n_steps = steps.groupby("proof_id")["step"].nunique()
    n_lab = cons.groupby("proof_id")["step"].nunique()
    full = n_lab[(n_lab == n_steps.reindex(n_lab.index)) & n_lab.between(lo, hi)].index
    rows = []
    folder = steps.drop_duplicates("proof_id").set_index("proof_id")["file_path"]
    for pid, g in cons[cons["proof_id"].isin(full)].groupby("proof_id"):
        y = g["area"].to_numpy()
        sw = int(np.sum(y[1:] != y[:-1]))
        rows.append((pid, len(y), len(set(y)), sw, str(folder.get(pid, "")).split("/")[1:2][0]
                     if "/" in str(folder.get(pid, "")) else "", "-".join(dict.fromkeys(y))))
    return pd.DataFrame(rows, columns=["proof_id", "L", "n_areas", "switches", "folder", "areas"])


# ------------------------------------------------------------------------------------------------ drawing helpers
def _text_color(hex_color: str) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return "white" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.55 else style.COLORS["gray_dark"]


def _short_tactic(t: str, width: int = 7) -> str:
    t = str(t).strip().split("\n")[0]
    m = re.match(r"[A-Za-z_][A-Za-z_0-9?!']*", t)
    head = m.group(0) if m else t[:width]
    return head if len(head) <= width else head[:width - 1] + "…"


def _short_theorem(name: str, width: int = 34) -> str:
    name = name.split(":", 1)[-1]
    return name if len(name) <= width else "…" + name[-(width - 1):]


MONO = ["Liberation Mono", "DejaVu Sans Mono"]


def _draw_strips(ax, examples: list[tuple[str, np.ndarray]], colors: dict[str, str], cell_in: float) -> None:
    """Each proof is a row of boxes, one per proof step: box colour = the area the judges gave the step, a thick
    black bar where the area changes, the area's name (or, if the run is too short, its MSC code) under each run,
    what the theorem says above the row and its number of switches at the right."""
    from matplotlib.patches import Rectangle

    max_len = max(len(y) for _, y in examples)
    row_h, pitch = 1.0, 2.85
    for r, (title, y) in enumerate(examples):
        y0 = -r * pitch
        n_sw = int(np.sum(y[1:] != y[:-1]))
        ax.text(0.04, y0 + row_h + 0.12, title, ha="left", va="bottom", fontsize=style.TICK_PT, color="black")
        ax.text(max_len + 0.05, y0 + row_h + 0.12, f"{n_sw} switch" + ("" if n_sw == 1 else "es"), ha="right",
                va="bottom", fontsize=8, color=style.HERO if n_sw else style.COLORS["gray"])
        for t, a in enumerate(y):
            c = colors.get(a, style.COLORS["gray_light"])
            ax.add_patch(Rectangle((t + 0.04, y0), 0.92, row_h, facecolor=c, edgecolor="none"))
        start, named = 0, set()
        for t in range(1, len(y) + 1):
            if t == len(y) or y[t] != y[start]:
                n = t - start
                name = area_name(y[start])
                fits = len(name) * 7 * 0.55 / 72 <= n * cell_in - 0.04  # 7 pt text, ~0.55 em per character
                ax.plot([start + 0.1, t - 0.1], [y0 - 0.13, y0 - 0.13], color=style.COLORS["gray"], lw=0.6)
                if fits or y[start] not in named:  # a short run of an area already named in the row needs no label
                    ax.text((start + t) / 2, y0 - 0.2, name if fits else y[start], ha="center", va="top",
                            fontsize=7, color=style.COLORS["gray_dark"])
                named.add(y[start])
                if t < len(y):
                    ax.plot([t, t], [y0 - 0.08, y0 + row_h + 0.08], color="black", lw=2.0, solid_capstyle="butt")
                start = t
    ax.set_xlim(-0.05, max_len + 0.1)
    ax.set_ylim(-(len(examples) - 1) * pitch - 0.8, row_h + 0.85)
    ax.axis("off")


def _heatmap(ax, mc: pd.DataFrame, areas: list[str], cax=None) -> dict:
    """Off-diagonal P(next area | current area) among the shown areas; diagonal cells carry the stay share as
    text on a neutral cell.  Rows are normalized over all next areas (shown or not)."""
    from matplotlib.colors import Normalize

    out_tot = mc.groupby("from")["n"].sum()
    k = len(areas)
    P = np.zeros((k, k))
    for i, a in enumerate(areas):
        for j, b in enumerate(areas):
            n = mc.loc[(mc["from"] == a) & (mc["to"] == b), "n"].sum()
            P[i, j] = n / out_tot.get(a, 1)
    off = P.copy()
    np.fill_diagonal(off, np.nan)
    vmax = float(np.ceil(np.nanmax(off) * 50) / 50)
    cmap = style.seq_cmap()
    norm = Normalize(0, vmax)
    im = ax.imshow(np.ma.masked_invalid(off), cmap=cmap, norm=norm, aspect="equal")
    for i in range(k):
        ax.add_patch(__import__("matplotlib.patches", fromlist=["Rectangle"]).Rectangle(
            (i - 0.5, i - 0.5), 1, 1, facecolor="white", edgecolor=style.COLORS["gray"], lw=0.6))
        ax.text(i, i, f"{P[i, i]:.2f}".lstrip("0"), ha="center", va="center", fontsize=6,
                color=style.COLORS["gray_dark"], fontweight="bold")
        for j in range(k):
            if i != j and off[i, j] >= 0.02:
                c = cmap(norm(off[i, j]))
                lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
                ax.text(j, i, f"{off[i, j]:.2f}".lstrip("0"), ha="center", va="center", fontsize=6,
                        color="white" if lum < 0.5 else style.COLORS["gray_dark"])
    ax.set_xticks(range(k), areas)
    ax.set_yticks(range(k), [f"{area_name(a)}  {a}" for a in areas])
    ax.xaxis.set_ticks_position("top")
    ax.xaxis.set_label_position("top")
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel("Area of the next step (MSC code)", labelpad=4)
    ax.set_ylabel("Area of the step")
    if cax is not None:
        cb = ax.figure.colorbar(im, cax=cax, orientation="vertical")
        cax.text(0.0, 1.06, "Share\nof moves", transform=cax.transAxes, fontsize=8, ha="left", va="bottom",
                 linespacing=0.95)
        cax.set_ylabel("")
        cb.outline.set_visible(False)
        cb.ax.tick_params(labelsize=style.TICK_PT, length=2)
    return {"areas": areas, "P": P.round(4).tolist(), "vmax": vmax}


def _network(ax, mc: pd.DataFrame, areas: list[str], steps_per_area: pd.Series, top_edges: int = 12) -> dict:
    """Areas on a circle (circle area = labelled steps), undirected links between them (width = moves both ways),
    translucent, the strongest ``top_edges`` only.  The circular order is the one with the fewest weighted
    crossings, so strong links are short and rarely cross.  No numbers on edges: a width key says what width
    means, and every name sits outside the circle where no link passes."""
    import textwrap

    from matplotlib.patches import Circle

    sw = mc[(mc["from"] != mc["to"]) & mc["from"].isin(areas) & mc["to"].isin(areas)].copy()
    sw["pair"] = [tuple(sorted(p)) for p in zip(sw["from"], sw["to"])]
    und = sw.groupby("pair")["n"].sum().sort_values(ascending=False)
    total_switches = int(mc.loc[mc["from"] != mc["to"], "n"].sum())
    shown = und.head(top_edges)
    areas = _circle_order(shown, areas)
    k = len(areas)
    ang = np.pi / 2 - np.pi / k - 2 * np.pi * np.arange(k) / k  # no node straight up or down: names stay clear
    pos = {a: np.array([np.cos(t), np.sin(t)]) for a, t in zip(areas, ang)}
    wmax = shown.max()
    smax = steps_per_area.reindex(areas).max()
    rad = {a: 0.08 + 0.12 * np.sqrt(steps_per_area.get(a, 0) / smax) for a in areas}  # circle radius, data units

    def width(n):
        return 0.6 + 5.4 * n / wmax

    for (a, b), n in shown.iloc[::-1].items():  # strongest drawn last, on top
        p1, p2 = pos[a], pos[b]
        ctrl = (p1 + p2) / 2 * 0.55  # bow toward the centre so links that share a node fan out
        t = np.linspace(0, 1, 60)[:, None]
        curve = (1 - t) ** 2 * p1 + 2 * (1 - t) * t * ctrl + t ** 2 * p2
        keep = (np.hypot(*(curve - p1).T) > rad[a]) & (np.hypot(*(curve - p2).T) > rad[b])  # stop at the rims
        ax.plot(curve[keep, 0], curve[keep, 1], color=style.HERO, alpha=0.5, lw=width(n), solid_capstyle="butt",
                zorder=2)
    for a, t in zip(areas, ang):
        x, y = pos[a]
        ax.add_patch(Circle((x, y), rad[a], facecolor=style.COLORS["gray_bg"], edgecolor=style.COLORS["gray_dark"], lw=0.8, zorder=3))
        nm = "\n".join(textwrap.wrap(area_name(a), 12, break_long_words=False))
        r_lab = 1 + rad[a] + 0.07
        c, sn = np.cos(t), np.sin(t)
        ax.text(r_lab * c, r_lab * sn, nm, ha="center" if abs(c) < 0.3 else ("left" if c > 0 else "right"),
                va="center" if abs(sn) < 0.5 else ("bottom" if sn > 0 else "top"), fontsize=style.TICK_PT,
                linespacing=0.95, zorder=4)
    # keys, in one row under the circle
    ref = [v for v in (100, 250, 500, 1000, 2000) if v <= wmax][-3:] or [int(wmax)]
    ax.text(-2.25, -1.78, "Moves, both ways", va="center", fontsize=8, color=style.COLORS["gray_dark"])
    for i, v in enumerate(ref):
        x0 = -0.3 + 0.85 * i
        ax.plot([x0, x0 + 0.3], [-1.78, -1.78], color=style.HERO, alpha=0.5, lw=width(v), solid_capstyle="butt")
        ax.text(x0 + 0.36, -1.78, f"{v:,}", va="center", fontsize=8)
    ax.set_xlim(-2.2, 2.2)
    ax.set_ylim(-1.95, 1.55)
    ax.set_aspect("equal")
    ax.axis("off")
    return {"order": areas, "edges": [[a, b, int(n)] for (a, b), n in shown.items()],
            "share_of_switches_shown": float(shown.sum() / max(total_switches, 1)),
            "switches_total": total_switches}


def _circle_order(links: pd.Series, areas: list[str]) -> list[str]:
    """The circular order of ``areas`` with the least weighted crossing of the links drawn (``links``: moves per
    unordered pair), ties broken by total chord length times weight, so strong links sit next to each other.
    Exhaustive over the (k-1)!/2 orders for k <= 9 areas; greedy beyond."""
    from itertools import permutations

    w = {tuple(sorted(p)): float(n) for p, n in links.items()}
    k = len(areas)
    if k > 9:
        return list(areas)

    def cost(order):
        idx = {a: i for i, a in enumerate(order)}
        es = [(min(idx[a], idx[b]), max(idx[a], idx[b]), n) for (a, b), n in w.items() if a in idx and b in idx]
        cross = 0.0
        for i in range(len(es)):
            a1, b1, n1 = es[i]
            for j in range(i + 1, len(es)):
                a2, b2, n2 = es[j]
                if (a1 < a2 < b1 < b2) or (a2 < a1 < b2 < b1):
                    cross += n1 * n2
        length = sum(n * min(b - a, k - (b - a)) for a, b, n in es)
        return cross, length

    first, rest = areas[0], areas[1:]
    best, best_cost = None, None
    for perm in permutations(rest):
        if perm and perm[0] > perm[-1]:  # a mirror image draws the same picture
            continue
        c = cost((first, *perm))
        if best_cost is None or c < best_cost:
            best, best_cost = (first, *perm), c
    return list(best)


def _by_length(ax, st: pd.DataFrame) -> dict:
    out = []
    x = np.arange(len(LENGTH_BANDS))
    for off, col, role, lab, ls in ((-0.08, "switch_rate", "result", "Observed", "-"),
                                    (0.08, "shuffle", "baseline", "Shuffled within proof", "--")):
        c, mk = style.ROLE[role]
        vals = []
        for lo, hi, _ in LENGTH_BANDS:
            sub = st[st["L"].between(lo, hi)][col].to_numpy()
            vals.append(_boot_mean_ci(sub) if len(sub) else (np.nan, np.nan, np.nan))
        v = np.array(vals)
        ax.errorbar(x + off, v[:, 0], yerr=[v[:, 0] - v[:, 1], v[:, 2] - v[:, 0]], fmt=mk, ls=ls, color=c,
                    ms=4.5, capsize=2, lw=1.2, elinewidth=1.0, label=lab,
                    mfc=c if role == "result" else "white", mew=1.0)
        out.append({"series": col, "bands": [b[2] for b in LENGTH_BANDS], "mean_ci": v.round(4).tolist()})
    ns = [int(st["L"].between(lo, hi).sum()) for lo, hi, _ in LENGTH_BANDS]
    ax.set_xticks(x, [b[2] for b in LENGTH_BANDS])
    ax.set_xlabel("Labelled steps per proof")
    ax.set_ylabel("Area switches\nper move", linespacing=1.0)
    ax.set_ylim(0, 0.36)  # headroom above the data holds the legend
    ax.set_yticks([0, 0.1, 0.2, 0.3])
    ax.legend(frameon=False, loc="upper left", handlelength=1.6, borderaxespad=0.1, labelspacing=0.25)
    return {"series": out, "n_proofs": ns}



def _null_curve(nulls: pd.DataFrame, lags: np.ndarray, series: str = "Within-proof shuffle") -> np.ndarray:
    """One home_nulls series' share of steps in the same area k labelled steps later (NaN where it is missing)."""
    sh = nulls[nulls["series"] == series].copy()
    sh = sh[sh["statistic"].str.startswith("same_area_lag_")]
    sh["lag"] = sh["statistic"].str.extract(r"lag_(\d+)").astype(int)
    return sh.set_index("lag")["value"].reindex(lags).to_numpy()


def _shuffle_curve(nulls: pd.DataFrame, lags: np.ndarray) -> np.ndarray:
    """The within-proof shuffle's share of steps in the same area k labelled steps later (home_nulls run)."""
    return _null_curve(nulls, lags, "Within-proof shuffle")


def _home_panel(ax, sim: pd.DataFrame, detours: dict | None = None, max_lag: int = 8,
                nulls: pd.DataFrame | None = None) -> dict:
    """Same area k labelled steps later: observed, a chain baseline, the home-and-excursion model and,
    when ``nulls`` (results/robustness/home_nulls/simulation.csv) is given, the within-proof shuffle.

    The chain baseline is the per-proof cache chain of the home_nulls run (the pooled first-order chain mixed with
    the proof's own past areas) when ``nulls`` holds it, else the pooled first-order chain. With the cache chain
    every curve stays between about 0.79 and 0.90, so the y axis is zoomed to that band and the baselines are
    offset slightly in x so that overlapping markers stay visible."""
    rows = sim[sim["statistic"].str.startswith("same area at lag")].copy()
    rows["lag"] = rows["statistic"].str.extract(r"lag (\d+)").astype(int)
    rows = rows[rows["lag"] <= max_lag].sort_values("lag")
    k = rows["lag"].to_numpy()
    out = {"lag": k.tolist()}
    cache = None
    if nulls is not None and (nulls["series"] == "Cache chain").any():
        cache = _null_curve(nulls, k, "Cache chain")
        if np.isnan(cache).any():
            cache = None
    series = [("observed", "result", "Observed", "-", 0.0)]
    if cache is not None:
        rows["per-proof cache chain"] = cache
        series.append(("per-proof cache chain", "baseline", "Per-proof chain", "--", -0.12))
    else:
        series.append(("M0 first-order chain", "baseline", "First-order area chain", "--", 0.0))
    series.append(("M2 home and excursion", "control", "Home-area model", ":", 0.12 if cache is not None else 0.0))
    if nulls is not None:
        rows["within-proof shuffle"] = _shuffle_curve(nulls, k)
        series.append(("within-proof shuffle", "context", "Shuffled within proof", "-.",
                       0.24 if cache is not None else 0.0))
    for col, role, lab, ls, dx in series:
        c, mk = style.ROLE[role]
        y = rows[col].to_numpy()
        if role == "result":
            lo, hi = rows[f"{col} lo"].to_numpy(), rows[f"{col} hi"].to_numpy()
            ax.fill_between(k, lo, hi, color=c, alpha=0.18, lw=0)
        ax.plot(k + dx, y, ls=ls, marker=mk, color=c, ms=3.5 if role == "context" else 4, lw=1.3, label=lab,
                mfc=c if role == "result" else "white", mew=1.0)
        out[col] = np.round(y, 4).tolist()
    # axis words follow the caption: the share of steps in the area of the step k labelled steps earlier
    ax.set_xlabel(r"Lag $k$ (labelled steps)")
    ax.set_ylabel(r"Same area as $k$ earlier")
    ax.set_xticks(range(1, max_lag + 1))
    if cache is not None:
        ax.set_ylim(0.77, 1.0)  # zoomed: every curve lies in 0.79 to 0.90; the legend sits above them
        ax.set_yticks([0.8, 0.85, 0.9])
        ax.legend(frameon=False, loc="upper right", handlelength=1.8, borderaxespad=0.0, labelspacing=0.15)
    else:
        ax.set_ylim(0.2, 1.02)  # headroom above the curves (the detour note moved to the caption)
        ax.set_yticks([0.2, 0.4, 0.6, 0.8])
        ax.legend(frameon=False, loc="lower left", handlelength=1.8, borderaxespad=0.1, labelspacing=0.25)
    if detours:
        # The detour shares belong to Section 4.3, not to this lag curve: they are kept in the numbers JSON and
        # stated in the caption, not drawn on the panel.
        o, sh = detours["observed"], detours["shuffle"]
        out["detours"] = {"observed": o, "shuffle": sh}
    return out


# ------------------------------------------------------------------------------------------------ Figure 1
def fig_area_moves(labels: pd.DataFrame, steps: pd.DataFrame, n_areas: int = 8, top_edges: int = 10,
                   examples: list[str] | None = None, home_sim: pd.DataFrame | None = None,
                   detours: dict | None = None, home_nulls: pd.DataFrame | None = None):
    import matplotlib.pyplot as plt

    cons = consensus_steps(labels)
    seqs = proof_sequences(cons)
    st = switch_stats(seqs)
    mc = move_counts(seqs)
    steps_per_area = cons["area"].value_counts()
    areas = list(steps_per_area.index[:n_areas])
    # examples
    titles = dict(EXAMPLE_PROOFS) if examples is None else dict(examples)
    ids = [p for p in titles if p in seqs]
    if len(ids) < 3:
        cand = example_candidates(cons, steps)
        stay = cand[(cand["switches"] == 0)].head(1)["proof_id"].tolist()
        move = cand[(cand["switches"].between(1, 3)) & (cand["n_areas"].between(2, 3))]
        move = move.drop_duplicates("folder").head(3 - len(stay))["proof_id"].tolist()
        ids = (ids + stay + move)[:3]
    thm = steps.drop_duplicates("proof_id").set_index("proof_id")["theorem"]
    ex = [(titles.get(pid) or thm.get(pid, pid), cons.loc[cons["proof_id"] == pid, "area"].to_numpy()) for pid in ids]
    ex_areas = list(dict.fromkeys(a for _, y in ex for a in y))
    order = ["red", "blue", "gray_light", "red_light", "blue_light", "gray", "red_dark", "gray_dark"]
    colors = {a: style.COLORS[order[i % len(order)]] for i, a in enumerate(ex_areas)}

    ratio, lo, hi = _boot_ratio_ci(st)
    W, H = style.TEXT_WIDTH, 3.98
    fig = plt.figure(figsize=(W, H))

    def box(x, y, w, h):  # inches from the bottom-left corner
        return fig.add_axes([x / W, y / H, w / W, h / H])

    # top row: A (strips) and B (by length); bottom row: C (heatmap) and D (home area), no empty bands between
    axA = box(0.0, 2.29, 4.0, 1.47)
    axD = box(4.83, 2.62, 1.84, 1.22)
    axB = box(1.76, 0.02, 1.56, 1.56)
    cax = box(3.42, 0.08, 0.07, 1.22)
    axC = box(4.3, 0.0, 2.4, 2.0)
    # the key for A (box = step, colour = area, bar = switch) and the ratio of B are in the LaTeX caption
    max_len = max(len(y) for _, y in ex)
    _draw_strips(axA, ex, colors, cell_in=4.0 / (max_len + 0.15))
    hm = _heatmap(axB, mc, areas, cax=cax)
    if home_sim is not None:  # panel D: memory of a home area (results/robustness/home_model, area_dynamics)
        axC.set_position([4.85 / W, 0.42 / H, 1.82 / W, 1.5 / H])
        net = _home_panel(axC, home_sim, detours, nulls=home_nulls)
    else:
        net = _network(axC, mc, areas, steps_per_area, top_edges=top_edges)
    bl = _by_length(axD, st)
    for x, y, letter in ((0.0, H - 0.19, "A"), (4.1, H - 0.19, "B"), (0.0, 2.0, "C"), (4.2, 2.0, "D")):
        fig.text(x / W, y / H, letter, fontweight="bold", fontsize=style.LETTER_PT, va="bottom", ha="left")
    meta = {
        "source": "pilot judge labels, consensus of claude-haiku-5-5 and claude-sonnet-5-5 (steps where they agree)",
        "n_proofs_2plus_labelled": len(st), "n_labelled_steps": len(cons),
        "switches_per_move": float(st["switch_rate"].mean()), "shuffle_per_move": float(st["shuffle"].mean()),
        "raw_ratio": [ratio, lo, hi], "share_proofs_with_switch": float((st["switches"] > 0).mean()),
        "areas_shown": areas, "share_steps_in_shown_areas": float(steps_per_area[areas].sum() / len(cons)),
        "examples": {pid: t for pid, (t, _) in zip(ids, ex)}, "heatmap": hm,
        ("home" if home_sim is not None else "network"): net, "by_length": bl,
    }
    fig.meta = meta
    return fig


def fig_area_matrix(labels: pd.DataFrame, min_steps: int = 300):
    """Appendix: every area with >= min_steps labelled steps, counts of consecutive moves (log colour)."""
    import matplotlib.pyplot as plt
    from matplotlib.colors import LogNorm

    cons = consensus_steps(labels)
    mc = move_counts(proof_sequences(cons))
    cnt = cons["area"].value_counts()
    areas = sorted(cnt[cnt >= min_steps].index)
    M = mc.pivot_table(index="from", columns="to", values="n", aggfunc="sum").reindex(index=areas, columns=areas)
    M = M.fillna(0).to_numpy()
    with style.context():
        # the column labels are the codes alone (the row labels name them), so the matrix gets the room the rotated
        # names took and its cell counts can be printed at a readable size
        fig, ax = plt.subplots(figsize=(style.TEXT_WIDTH, 5.9), layout="constrained")
        Z = np.ma.masked_where(M == 0, M)
        im = ax.imshow(Z, cmap=style.seq_cmap(), norm=LogNorm(1, M.max()), aspect="equal")
        for i in range(len(areas)):
            for j in range(len(areas)):
                if M[i, j] >= 1:
                    c = im.cmap(im.norm(M[i, j]))
                    lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
                    v = int(M[i, j])
                    ax.text(j, i, f"{v / 1000:.0f}k" if v >= 10_000 else (f"{v / 1000:.1f}k" if v >= 1000 else v),
                            ha="center", va="center", fontsize=6.5, color="white" if lum < 0.5 else "black")
        names = [f"{a} {area_name(a)}" for a in areas]
        ax.set_xticks(range(len(areas)), areas)
        ax.xaxis.tick_top()
        ax.xaxis.set_label_position("top")
        ax.set_yticks(range(len(areas)), names)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_xlabel("Area of the next labelled step (MSC code)")
        ax.set_ylabel("Area of the step")
        cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.01)
        cb.set_label("Consecutive pairs (log scale)")
        cb.outline.set_visible(False)
    fig.meta = {"areas": areas, "counts": M.astype(int).tolist(), "min_steps": min_steps}
    return fig


# ------------------------------------------------------------------------------------------------ coherence
COHERENCE_CHAIN = [  # panel B: from the raw ratio to the classifier-adjusted one, then labellers without proof context
    ("Raw to adjusted", "Raw: against the shuffle", "raw", "baseline"),
    ("Raw to adjusted", "Matched, all 3 measures", "matched:consensus@all3", "result"),
    ("Raw to adjusted", "Classifier-adjusted", "calibrated:judge/classifier@all3", "result"),
    ("No proof context", "Goal-only classifier", "matched:control:classifier@all3", "control"),
    ("No proof context", "Own tactic", "matched:control:tactic@all3", "control"),
    ("No proof context", "Premise folders", "matched:premise_leandojo@all3", "control"),
]
COHERENCE_ROWS = [  # panel C: sensitivity of the matched ratio
    ("Matching", "Cosine cells only", "matched:consensus", "secondary"),
    ("Matching", "Jaccard cells only", "matched:consensus@jaccard", "secondary"),
    ("Matching", "Coarse cells", "matched:consensus@coarse", "secondary"),
    ("One judge", "Haiku 5.5", "matched:haiku@all3", "secondary"),
    ("One judge", "Sonnet 5.5", "matched:sonnet@all3", "secondary"),
    ("Proof length", "2–7 steps", "matched:length 2-7", "secondary"),
    ("Proof length", "8–15 steps", "matched:length 8-15", "secondary"),
    ("Proof length", "16–31 steps", "matched:length 16-31", "secondary"),
    ("Proof length", "32+ steps", "matched:length 32+", "secondary"),
]


def _coh_value(S: dict, key: str) -> tuple[float, float, float] | None:
    if key == "raw":
        r = S.get("_raw")
        return tuple(r) if r else None
    kind, name = key.split(":", 1)
    if kind == "matched":
        r = (S.get("matched") or {}).get(name)
        if not r:
            return None
        ci = r.get("ratio_wp_ci") or [r.get("ratio_wp_lo"), r.get("ratio_wp_hi")]
        return float(r["ratio_wp"]), float(ci[0]), float(ci[1])
    r = (S.get("calibrated") or {}).get(name)
    if not r:
        return None
    v = r.get("ratio") if isinstance(r, dict) else None
    ci = (r.get("ci") or r.get("ratio_ci") or [None, None]) if isinstance(r, dict) else [None, None]
    if v is None:
        return None
    return float(v), float(ci[0]), float(ci[1])


def _forest(ax, rows: list[tuple[str, str, tuple, str]], ref: float | None = None,
            head_x: float = -1.0, group_refs: dict[str, float] | None = None) -> list[float]:
    """Grouped forest plot: group headings as bold tick labels, rows indented under them.

    ``ref`` is drawn as a dotted line over every group except those in ``group_refs``, whose rows are drawn
    against their own reference value (a group matched on other cells has another pooled value)."""
    labels, ys, y = [], [], 0.0
    heads = []
    prev = None
    span: dict[str, list[float]] = {}
    for g, lab, v, role in rows:
        if g != prev:
            heads.append((y, g))
            y -= 1.0
            prev = g
        span.setdefault(g, []).append(y)  # the y of each row in the group, below its heading
        c, mk = style.ROLE[role]
        if role == "secondary":  # open red triangles: the light red alone is too faint at print size
            c = style.HERO
        if v is not None:
            m, lo, hi = v
            filled = role in ("result", "control")
            ax.errorbar(m, y, xerr=[[m - lo], [hi - m]], fmt=mk, ms=4.5 if role == "result" else 4, color=c,
                        capsize=2, elinewidth=1.0, mew=0.9, mfc=c if filled else "white")
        labels.append(lab)
        ys.append(y)
        y -= 1.0
    ax.set_yticks(ys, labels)
    for yy, g in heads:
        ax.text(head_x, yy, g, transform=ax.get_yaxis_transform(), ha="left", va="center",
                fontsize=style.TICK_PT, fontweight="bold")
    ax.axvline(1.0, **style.REFERENCE_LINE)
    group_refs = {g: r for g, r in (group_refs or {}).items() if r is not None and g in span}
    dotted = {"color": style.HERO, "lw": 0.8, "ls": ":", "alpha": 0.8}
    if ref is not None and not group_refs:
        ax.axvline(ref, **dotted)
    elif ref is not None:
        # the shared reference spans the other groups; each listed group gets its own short line
        for g, yy in span.items():  # from the group's heading down to half a row below its last row
            ax.vlines(group_refs.get(g, ref), min(yy) - 0.5, max(yy) + 1.5, **dotted)
    ax.set_ylim(y + 0.4, 0.6)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    return ys


def fig_coherence(S: dict, raw: tuple[float, float, float] | None = None):
    """(A) the ratio by goal-target Jaccard bin, raw against matched; (B) from the raw ratio to the matched and
    calibrated ones, and labellers that see no proof context; (C) sensitivity of the matched ratio.  ``raw`` is
    the raw switch ratio of Figure 1D (mean switch rate over its shuffle mean, with a bootstrap interval)."""
    import matplotlib.pyplot as plt

    S = dict(S, _raw=raw)
    head = _coh_value(S, "matched:consensus@all3")
    W, H = style.TEXT_WIDTH, 2.3
    fig = plt.figure(figsize=(W, H))

    def box(x, y, w, h):
        return fig.add_axes([x / W, y / H, w / W, h / H])

    top = H - 0.18  # panel tops; the letters sit just above
    axA = box(0.45, 0.64, 1.55, top - 0.64)
    axB = box(3.55, 0.42, 0.9, top - 0.42)
    axC = box(5.78, 0.42, 0.82, top - 0.42)
    # A: by goal-target Jaccard bin
    bins = S.get("bins", [])
    x = np.arange(len(bins))
    handles = []
    for off, key, cikey, role in ((-0.14, "naive_ratio", "naive_ratio_ci", "baseline"),
                                  (0.14, "ratio_wp", "ratio_wp_ci", "result")):
        c, mk = style.ROLE[role]
        yv = np.array([b.get(key, np.nan) for b in bins], float)
        ci = np.array([b.get(cikey) or [np.nan, np.nan] for b in bins], float)
        h = axA.errorbar(x + off, yv, yerr=[yv - ci[:, 0], ci[:, 1] - yv], fmt=mk, ms=4.5, color=c, capsize=2,
                         elinewidth=1.0, mew=0.9, mfc=c if role == "result" else "white")
        handles.append(h)
    axA.axhline(1.0, **style.REFERENCE_LINE)
    # one line per tick label, set at an angle so neighbours do not collide (two-line labels read badly)
    names = {"[0.00, 0.25)": "<.25", "[0.25, 0.50)": ".25–.5", "[0.50, 0.75)": ".5–.75",
             "[0.75, 1.00)": "≥.75", "identical target": "same"}
    axA.set_xticks(x, [names.get(b["bin"], b["bin"]) for b in bins], rotation=30, ha="right",
                   rotation_mode="anchor")
    axA.set_xlabel("Similarity of the two targets", labelpad=2)
    axA.set_ylabel("Switch ratio")
    axA.set_ylim(0.2, 1.5)
    axA.set_yticks([0.2, 0.6, 1.0, 1.4])
    # the legend sits in the headroom above 1.1 on the right, where no marker or interval reaches
    axA.legend(handles, ["vs. shuffle", "vs. far steps"], loc="upper right", ncol=1, frameon=False, handlelength=1.0,
               borderaxespad=0.1, handletextpad=0.3, labelspacing=0.3)
    # B and C: grouped forests
    rowsB = [(g, lab, _coh_value(S, k), role) for g, lab, k, role in COHERENCE_CHAIN]
    _forest(axB, rowsB, ref=head[0] if head else None, head_x=-(3.55 - 2.2) / 0.9)
    axB.set_xlim(0.66, 1.06)
    axB.set_xticks([0.7, 0.8, 0.9, 1.0], ["0.7", "", "0.9", "1.0"])
    axB.set_xlabel("Switch ratio")
    rowsC = [(g, lab, _coh_value(S, k), role) for g, lab, k, role in COHERENCE_ROWS]
    # the proof-length rows use cosine cells, so their reference is the pooled cosine-cell value, not the
    # all-three-measures headline drawn for the other rows
    cos = _coh_value(S, "matched:consensus")
    _forest(axC, rowsC, ref=head[0] if head else None, head_x=-(5.78 - 4.62) / 0.82,
            group_refs={"Proof length": cos[0] if cos else None})
    axC.set_xlim(0.72, 1.04)
    axC.set_xticks([0.8, 0.9, 1.0], ["0.8", "0.9", "1.0"])
    axC.set_xlabel(r"Matched ratio $\rho_{\mathrm{wp}}$")
    for xx, yy, letter in ((0.0, top + 0.01, "A"), (2.2, top + 0.01, "B"), (4.62, top + 0.01, "C")):
        fig.text(xx / W, yy / H, letter, fontweight="bold", fontsize=style.LETTER_PT, va="bottom", ha="left")
    fig.meta = {"panel_B": [(g, lab, _coh_value(S, k)) for g, lab, k, _ in COHERENCE_CHAIN],
                "panel_C": [(g, lab, _coh_value(S, k)) for g, lab, k, _ in COHERENCE_ROWS]}
    return fig


def fig_coherence_folders(S: dict):
    """Appendix: the matched ratio (cosine cells) per Mathlib folder, largest effect first."""
    import matplotlib.pyplot as plt

    head = _coh_value(S, "matched:consensus")
    fol = sorted(S.get("folders", []), key=lambda r: r["ratio_wp"])
    # full text width and short: the appendix is one column, so the figure prints at this size
    fig, ax = plt.subplots(figsize=(style.TEXT_WIDTH, 0.135 * len(fol) + 0.75), layout="constrained")
    yc = np.arange(len(fol))[::-1]
    for yy, r in zip(yc, fol):
        c = style.HERO
        ax.errorbar(r["ratio_wp"], yy, xerr=[[r["ratio_wp"] - r["ratio_wp_ci"][0]],
                                             [r["ratio_wp_ci"][1] - r["ratio_wp"]]],
                    fmt="o", ms=4, color=c, capsize=1.5, elinewidth=0.9, mew=0.9)
    ax.set_yticks(yc, [f"{_split_camel(r['folder'])} ({r['n_proofs_matched']:,})" for r in fol])
    ax.axvline(1.0, **style.REFERENCE_LINE)
    if head:
        ax.axvline(head[0], color=style.HERO, lw=0.8, ls=":", alpha=0.8)
    ax.set_ylim(-1.4, len(fol) - 0.4)  # an empty row at the bottom holds the legend
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Matched ratio, cosine cells")
    fig.meta = {"folders": [(r["folder"], r["ratio_wp"], r["ratio_wp_ci"], r.get("holm"), r["n_proofs_matched"])
                            for r in fol], "all_folders_cosine": head}
    return fig


def _split_camel(s: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)


# ------------------------------------------------------------------------------------------------ projects
PROJECTS = [  # (key, label, authorship)
    ("carleson", "Carleson", "human"), ("pnt", "PNT+", "human"), ("sphere_packing", "Sphere packing", "human"),
    ("pfr", "PFR", "human"), ("navier_stokes", "Navier–Stokes", "ai"), ("euler", "Euler", "ai"),
    ("rh", "Riemann hyp.", "mixed")]
GROUP_NAME = {"human": "Human-written", "ai": "AI-written", "mixed": "Mixed authorship"}
JUDGE_STYLE = {"Claude": (style.COLORS["red"], "o"), "Nemotron": (style.COLORS["blue"], "s"),
               "Step": (style.COLORS["gray_dark"], "D"), "GLM": (style.COLORS["red_light"], "^"),
               "MiniMax": (style.COLORS["blue_light"], "v")}


def projects_from_run(judge: str, run: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tidy rows from an ``ai_cases`` judge run folder (comparison.csv + ai_cases.json), plus the AI - human
    and mixed contrasts.  Also reads ``analysis_mixed/`` under it when present (the RH run)."""
    rows, diffs = [], []
    folders = [run, run / "analysis", run / "analysis_mixed", run.parent / "analysis_mixed"]
    for folder in dict.fromkeys(folders):
        if not (folder / "comparison.csv").exists():
            continue
        tab = pd.read_csv(folder / "comparison.csv")
        res = json.loads((folder / "ai_cases.json").read_text()) if (folder / "ai_cases.json").exists() else {}
        t = tab[(tab["labels"] == "judge") & (tab["extraction"] == "exact")]
        for r in t.itertuples():
            rw = (((res.get("rho_wp") or {}).get(r.case) or {}).get("judge") or {}).get("all3") or {}
            ci = rw.get("ratio_wp_ci") or [np.nan, np.nan]
            rows.append((judge, r.case, r.switch_ratio_shuffle, r.switch_ratio_shuffle_ci95_lo,
                         r.switch_ratio_shuffle_ci95_hi, rw.get("ratio_wp", np.nan), ci[0], ci[1]))
        for k, g in (res.get("group_test") or {}).items():
            if not k.startswith("exact:judge") or not g or "length_adjusted" not in g:
                continue
            e = g["length_adjusted"]
            name = "AI − human" if ":mixed_vs_" not in k else f"RH − {k.split(':mixed_vs_')[-1]}"
            name = name.replace("RH − ai", "RH − AI")
            diffs.append((judge, name, e["ratio_difference"], *e["ratio_difference_ci95"][:2]))
    cols = ["judge", "case", "ratio", "ratio_lo", "ratio_hi", "rho", "rho_lo", "rho_hi"]
    return (pd.DataFrame(rows, columns=cols).drop_duplicates(["judge", "case"]),
            pd.DataFrame(diffs, columns=["judge", "contrast", "diff", "lo", "hi"]).drop_duplicates(["judge",
                                                                                                    "contrast"]))


def projects_from_claude(cases_root: Path, ai_human_json: Path | None = None,
                         judge: str = "Claude") -> tuple[pd.DataFrame, pd.DataFrame]:
    """The Claude case judges: ``<cases_root>/<case>/switches/switches.json`` (judge source, all proofs) for the
    switch ratio, its interval the observed rate's bootstrap interval over the shuffle mean; and the AI - human
    length-adjusted difference from ``ai_human.json`` (``python -m markov_lean.ai_human``).  These runs have no
    within-proof matched ratio, so panel B shows no Claude point."""
    rows, diffs = [], []
    for k, _, _ in PROJECTS:
        p = cases_root / k / "switches" / "switches.json"
        if not p.exists():
            continue
        src = (json.loads(p.read_text()).get("sources") or {}).get("judge") or {}
        strata = src.get("strata") or []
        allst = next((x for x in strata if x.get("kind") == "all" or x.get("stratum") == "all"),
                     strata[0] if strata else None)
        sr = ((allst or {}).get("statistics") or {}).get("switch_rate") or {}
        null = ((sr.get("nulls") or {}).get("shuffle") or {}).get("null_mean")
        if not null or sr.get("observed") is None:
            continue
        lo, hi = (sr.get("ci95") or [np.nan, np.nan])[:2]
        rows.append((judge, k, sr["observed"] / null, lo / null, hi / null, np.nan, np.nan, np.nan))
    if ai_human_json is not None and Path(ai_human_json).exists():
        rep = json.loads(Path(ai_human_json).read_text())
        src = rep.get("primary_source")
        comp = (((rep.get("sources") or {}).get(src) or {}).get("comparison") or {}).get("length_adjusted")
        if comp:
            diffs.append((judge, "AI − human", comp["ratio_difference"], *comp["ratio_difference_ci95"][:2]))
    cols = ["judge", "case", "ratio", "ratio_lo", "ratio_hi", "rho", "rho_lo", "rho_hi"]
    return pd.DataFrame(rows, columns=cols), pd.DataFrame(diffs, columns=["judge", "contrast", "diff", "lo", "hi"])


def project_proofs_claude(cases_root: Path, judge: str = "Claude") -> pd.DataFrame:
    """Per-proof judge-label switching of the Claude case runs (``<case>/switches/proofs.csv``, source judge)."""
    out = []
    for k, _, au in PROJECTS:
        p = cases_root / k / "switches" / "proofs.csv"
        if p.exists():
            d = pd.read_csv(p)
            d = d[d["source"] == "judge"] if "source" in d else d
            out.append(d.assign(judge=judge, case=k, group=au))
    return _proof_cols(out)


def project_proofs_run(judge: str, run: Path) -> pd.DataFrame:
    """Per-proof judge-label switching of one NIM judge's ``ai_cases`` run (``work_mixed/<case>/proofs_judge.csv``,
    else ``work/<case>/proofs_judge.csv``; exact extraction)."""
    base = run.parent if run.name.startswith("analysis") else run
    if not any((base / w).is_dir() for w in ("work_mixed", "work")):
        # an analysis-only folder (results/ingest/ai-cases/analyses/<slug>): the committed per-proof tables
        base = PROJECTS_REPRO / "ai_vs_human_nim" / base.name
    out = []
    for k, _, au in PROJECTS:
        for w in ("work_mixed", "work"):
            p = base / w / k / "proofs_judge.csv"
            if p.exists():
                out.append(pd.read_csv(p).assign(judge=judge, case=k, group=au))
                break
    return _proof_cols(out)


def _proof_cols(frames: list[pd.DataFrame]) -> pd.DataFrame:
    cols = ["judge", "case", "group", "proof_id", "length", "switch_rate", "shuffle_switch_rate"]
    if not frames:
        return pd.DataFrame(columns=cols)
    return pd.concat(frames, ignore_index=True)[cols]


def projects_from_report(judge: str, report: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The same rows parsed from an ``ai_cases`` judge REPORT.md (for a preview when only the report is at hand)."""
    key = {lab: k for k, lab, _ in PROJECTS}
    key.update({"Riemann hyp.": "rh", "Sphere packing": "sphere_packing"})
    rows, diffs = [], []
    num = r"([-+]?\d*\.\d+)"
    for line in report.read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 11 and cells[2] == "exact" and cells[3] == "judge" and cells[0] in key:
            m = re.findall(num, cells[8])
            mr = re.findall(num, cells[10])
            rows.append((judge, key[cells[0]], *map(float, m[:3]), *(map(float, mr[:3]) if len(mr) >= 3
                                                                     else (np.nan,) * 3)))
        m = re.search(r"^- exact:judge .*length-adjusted AI - human ratio difference " + num + r" \[" + num + ", "
                      + num + r"\]", line)
        if m:
            diffs.append((judge, "AI − human", *map(float, m.groups())))
    cols = ["judge", "case", "ratio", "ratio_lo", "ratio_hi", "rho", "rho_lo", "rho_hi"]
    return pd.DataFrame(rows, columns=cols), pd.DataFrame(diffs, columns=["judge", "contrast", "diff", "lo", "hi"])


PROJECT_BINS = [(2, 3, "2–3"), (4, 7, "4–7"), (8, 15, "8–15"), (16, 10_000, "16+")]
GROUP_STYLE = {"human": (style.COLORS["gray_dark"], "o", "-"), "ai": (style.COLORS["gray"], "s", "--"),
               "mixed": (style.COLORS["gray_dark"], "^", ":")}  # grays: red, blue and dark gray name the judges


GROUP_SHORT = {"human": "Human", "ai": "AI", "mixed": "Mixed (RH)"}


def _project_by_length(proofs: pd.DataFrame, n_boot: int = 2000, seed: int = 0) -> pd.DataFrame:
    """Mean switch rate over mean shuffle rate per authorship group and length band, every judge's proofs
    pooled; 95% interval from a bootstrap over proofs within each judge."""
    rng = np.random.default_rng(seed)
    rows = []
    for g in GROUP_STYLE:
        for lo_, hi_, lab in PROJECT_BINS:
            d = proofs[(proofs["group"] == g) & proofs["length"].between(lo_, hi_)]
            if len(d) < 10:
                continue
            parts = [(x["switch_rate"].to_numpy(float), x["shuffle_switch_rate"].to_numpy(float))
                     for _, x in d.groupby("judge")]
            obs = sum(a.sum() for a, _ in parts) / sum(b.sum() for _, b in parts)
            boots = []
            for _ in range(n_boot):
                sa = sb = 0.0
                for a, b in parts:
                    i = rng.integers(0, len(a), len(a))
                    sa += a[i].sum()
                    sb += b[i].sum()
                boots.append(sa / sb)
            rows.append({"group": g, "bin": lab, "n_proofs": len(d), "ratio": obs,
                         "lo": float(np.quantile(boots, 0.025)), "hi": float(np.quantile(boots, 0.975))})
    return pd.DataFrame(rows, columns=["group", "bin", "n_proofs", "ratio", "lo", "hi"])


def fig_project_gaps(diffs: pd.DataFrame):
    """Appendix: the length-adjusted ratio differences between authorship groups (AI − human, RH − human,
    RH − AI) under each judge, with 95% intervals."""
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    judges = [j for j in JUDGE_STYLE if j in set(diffs["judge"])] + sorted(set(diffs["judge"]) - set(JUDGE_STYLE))
    contrasts = [c for c in ("AI − human", "RH − human", "RH − AI") if c in set(diffs["contrast"])]
    yc = {c: -i for i, c in enumerate(contrasts)}
    nj = max(len(judges), 1)
    offc = {j: (i - (nj - 1) / 2) * 0.2 for i, j in enumerate(judges)}
    # full text width and short: the appendix is one column, so the figure prints at this size
    fig, ax = plt.subplots(figsize=(style.TEXT_WIDTH, 0.6 + 0.36 * len(contrasts)), layout="constrained")
    for r in diffs.itertuples():
        if r.contrast not in yc:
            continue
        c, mk = JUDGE_STYLE.get(r.judge, (style.COLORS["gray"], "o"))
        yy = yc[r.contrast] + offc.get(r.judge, 0)
        if np.isfinite(r.lo):
            ax.plot([r.lo, r.hi], [yy, yy], color=c, lw=1.0)
        ax.plot([r.diff], [yy], marker=mk, color=c, ms=4.2, ls="", mec="white", mew=0.4)
    ax.axvline(0.0, **style.REFERENCE_LINE)
    ax.set_yticks(list(yc.values()), list(yc))
    ax.set_ylim(-len(contrasts) + 0.5, 0.5)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Ratio difference, length-adjusted")
    fig.legend([Line2D([], [], marker=JUDGE_STYLE.get(j, ("k", "o"))[1], color=JUDGE_STYLE.get(j, ("k", "o"))[0],
                       ls="-", lw=1.0, ms=4.2) for j in judges], judges, loc="outside right upper", ncol=1,
               frameon=False, handlelength=1.4, labelspacing=0.3)
    fig.meta = {"diffs": diffs.to_dict("records")}
    return fig


def fig_projects(rows: pd.DataFrame, proofs: pd.DataFrame):
    import matplotlib.pyplot as plt

    judges = [j for j in JUDGE_STYLE if j in set(rows["judge"])] + sorted(set(rows["judge"]) - set(JUDGE_STYLE))
    present = [p for p in PROJECTS if p[0] in set(rows["case"])]
    # y positions with a gap between authorship groups
    ypos, labels, y, groups = {}, [], 0.0, []
    prev = None
    for k, lab, au in present:
        if au != prev:
            if prev is not None:
                y -= 0.6
            groups.append((y, au))
            prev = au
        ypos[k] = y
        labels.append((y, lab))
        y -= 1.0
    nj = max(len(judges), 1)
    off = {j: (i - (nj - 1) / 2) * 0.22 for i, j in enumerate(judges)}
    from matplotlib.lines import Line2D

    W, H = style.TEXT_WIDTH, 2.75
    fig = plt.figure(figsize=(W, H))

    def box(x, y, w, h):
        return fig.add_axes([x / W, y / H, w / W, h / H])

    top = 2.2
    axes = [box(1.0, 0.42, 1.75, top - 0.42), box(2.9, 0.42, 1.5, top - 0.42), box(5.1, 0.42, 1.45, top - 0.42)]
    for ax, col, xlabel, lim in ((axes[0], "ratio", "Switch ratio (against shuffle)", (0.58, 1.04)),
                                 (axes[1], "rho", "Matched ratio", (0.58, 1.1))):
        for j in judges:
            c, mk = JUDGE_STYLE.get(j, (style.COLORS["gray"], "o"))
            d = rows[rows["judge"] == j]
            for r in d.itertuples():
                if r.case not in ypos or not np.isfinite(getattr(r, col)):
                    continue
                m, lo, hi = getattr(r, col), getattr(r, col + "_lo"), getattr(r, col + "_hi")
                yy = ypos[r.case] + off[j]
                if np.isfinite(lo) and np.isfinite(hi):
                    ax.plot([lo, hi], [yy, yy], color=c, lw=1.0, alpha=0.9)
                ax.plot([m], [yy], marker=mk, color=c, ms=4.2, ls="", mec="white", mew=0.4)
        ax.axvline(1.0, **style.REFERENCE_LINE)
        for gy, au in groups[1:]:
            ax.axhline(gy + 1.15, color=style.COLORS["gray_light"], lw=0.6)
        ax.set_ylim(y + 0.4, 1.0)
        ax.set_xlim(*lim)
        ax.set_xticks([0.6, 0.8, 1.0])
        ax.set_xlabel(xlabel)
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
    axes[0].set_yticks([p for p, _ in labels], [lab for _, lab in labels])
    for gy, au in groups:
        axes[0].text(-0.02, gy + 0.62, GROUP_NAME[au], transform=axes[0].get_yaxis_transform(), ha="right",
                     va="center", fontweight="bold")
    axes[1].set_yticks([p for p, _ in labels], [])
    # C: the ratio by proof length in each authorship group, all judges pooled
    ax = axes[2]
    bl = _project_by_length(proofs)
    xs = np.arange(len(PROJECT_BINS))
    goff = {g: (i - 1) * 0.12 for i, g in enumerate(GROUP_STYLE)}
    for g, (c, mk, ls) in GROUP_STYLE.items():
        d = bl[bl["group"] == g].set_index("bin").reindex([b[2] for b in PROJECT_BINS])
        if d["ratio"].notna().sum() == 0:
            continue
        x = xs + goff[g]
        ax.plot(x, d["ratio"], color=c, ls=ls, lw=1.2)
        ax.errorbar(x, d["ratio"], yerr=[d["ratio"] - d["lo"], d["hi"] - d["ratio"]], fmt=mk, ms=4.2, color=c,
                    mfc="white" if g == "mixed" else c, mew=0.9, capsize=1.5, elinewidth=0.9, ls="none")
    ax.axhline(1.0, **style.REFERENCE_LINE)
    ax.set_xticks(xs, [b[2] for b in PROJECT_BINS])
    ax.set_xlabel("Proof length (steps)")
    ax.set_ylabel("Switch ratio", labelpad=2)
    ax.set_xlim(-0.35, len(PROJECT_BINS) - 0.65)
    ax.set_ylim(0.4, 1.08)
    ax.set_yticks([0.4, 0.6, 0.8, 1.0])
    ax.legend([Line2D([], [], color=c, ls=ls, marker=mk, ms=4.2, mfc="white" if g == "mixed" else c)
               for g, (c, mk, ls) in GROUP_STYLE.items() if g in set(bl["group"])],
              [GROUP_SHORT[g] for g in GROUP_STYLE if g in set(bl["group"])], loc="lower left", frameon=False,
              handlelength=1.8, borderaxespad=0.1, labelspacing=0.25, handletextpad=0.4)
    handles = [Line2D([], [], marker=JUDGE_STYLE.get(j, ("k", "o"))[1], color=JUDGE_STYLE.get(j, ("k", "o"))[0],
                      ls="-", lw=1.0, ms=4.2) for j in judges]
    fig.legend(handles, [f"{j} judge" for j in judges], loc="upper left", bbox_to_anchor=(1.0 / W, 1.0),
               ncol=len(judges), frameon=False, handlelength=1.4, columnspacing=1.2, borderaxespad=0.1)
    for xx, letter in ((0.0, "A"), (2.82, "B"), (4.5, "C")):
        fig.text(xx / W, (top + 0.12) / H, letter, fontweight="bold", fontsize=style.LETTER_PT, va="bottom")
    fig.meta = {"rows": rows.to_dict("records"), "by_length": bl.to_dict("records"),
                "proofs_per_judge": proofs.groupby(["judge", "group"]).size().reset_index().values.tolist()}
    return fig


# ------------------------------------------------------------------------------------------------ CLI
def _save(fig, out: Path, name: str, checks: Path | None) -> list[Path]:
    import matplotlib.pyplot as plt

    paths = style.save(fig, out / name)  # inside style.context(): text resolves its font when drawn
    if checks is not None:
        paths += style.check(fig, checks / name)
    meta = getattr(fig, "meta", None)
    if meta is not None:
        p = (checks or out) / f"{name}.json"
        p.write_text(json.dumps(meta, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
        paths.append(p)
    plt.close(fig)
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("which", nargs="*", default=["all"],
                    help="all, area_moves, area_matrix, coherence, projects")
    ap.add_argument("--out", default="paper/figures", help="PDF + PNG go here")
    ap.add_argument("--checks", default=None, help="grayscale/deuteranopia previews and the numbers JSON")
    ap.add_argument("--pilot", default=str(PILOT_DIR), help="judge_labels.parquet and sample_steps.parquet")
    ap.add_argument("--confound", default="results/review3/confound/summary.json")
    ap.add_argument("--home-model", default="results/robustness/home_model",
                    help="Figure 1D: simulation.csv of the home-and-excursion models ('' for the area network)")
    ap.add_argument("--home-nulls", default="results/robustness/home_nulls",
                    help="Figure 1D: simulation.csv with the within-proof shuffle curve ('' to leave it out)")
    ap.add_argument("--area-dynamics", default="results/robustness/area_dynamics",
                    help="Figure 1D: summary.json with the detour shares")
    ap.add_argument("--judge-run", action="append", default=[], metavar="NAME=DIR",
                    help="an ai_cases judge run folder (comparison.csv, ai_cases.json), e.g. Step=results/"
                         "ai_vs_human_nim/step; repeat per judge")
    ap.add_argument("--judge-report", action="append", default=[], metavar="NAME=REPORT.md",
                    help="preview only: parse a judge REPORT.md instead of a run folder")
    ap.add_argument("--claude-cases", metavar="DIR",
                    help="the Claude case judges: DIR/<case>/switches/switches.json (e.g. results/cases)")
    ap.add_argument("--claude-ai-human", metavar="JSON",
                    help="the Claude AI - human comparison (e.g. results/ai_human/ai_human.json)")
    a = ap.parse_args(argv)
    which = set(a.which)
    if "all" in which:
        which = {"area_moves", "area_matrix", "coherence"} | ({"projects"} if a.judge_run or a.judge_report
                                                              or a.claude_cases else set())
    out = Path(a.out)
    checks = Path(a.checks) if a.checks else None
    with style.context():
        print("font:", style.font_in_use())
    made: list[Path] = []
    ctx = style.context()
    ctx.__enter__()
    if which & {"area_moves", "area_matrix"}:
        labels = pd.read_parquet(_pilot(a.pilot, "judge_labels.parquet"))
        if "area_moves" in which:
            steps = pd.read_parquet(_pilot(a.pilot, "sample_steps.parquet"),
                                    columns=["proof_id", "step", "theorem", "file_path", "tactic"])
            home = Path(a.home_model) / "simulation.csv" if a.home_model else None
            dyn = Path(a.area_dynamics) / "summary.json" if a.area_dynamics else None
            nul = Path(a.home_nulls) / "simulation.csv" if a.home_nulls else None
            made += _save(fig_area_moves(labels, steps,
                                         home_sim=pd.read_csv(home) if home and home.exists() else None,
                                         home_nulls=pd.read_csv(nul) if nul and nul.exists() else None,
                                         detours=json.loads(dyn.read_text())["detours"] if dyn and dyn.exists()
                                         else None), out, "fig_area_moves", checks)
        if "area_matrix" in which:
            made += _save(fig_area_matrix(labels), out, "fig_area_matrix", checks)
    if "coherence" in which:
        S = json.loads(Path(a.confound).read_text())
        labels = pd.read_parquet(_pilot(a.pilot, "judge_labels.parquet"))
        raw = _boot_ratio_ci(switch_stats(proof_sequences(consensus_steps(labels))))
        made += _save(fig_coherence(S, raw), out, "fig_coherence", checks)
        made += _save(fig_coherence_folders(S), out, "fig_coherence_folders", checks)
    if "projects" in which:
        rs, ds, ps = [], [], []
        if a.claude_cases:
            r, dd = projects_from_claude(Path(a.claude_cases), Path(a.claude_ai_human) if a.claude_ai_human else None)
            rs.append(r)
            ds.append(dd)
            ps.append(project_proofs_claude(Path(a.claude_cases)))
        for spec in a.judge_run:
            n, d = spec.split("=", 1)
            r, dd = projects_from_run(n, Path(d))
            rs.append(r)
            ds.append(dd)
            ps.append(project_proofs_run(n, Path(d)))
        for spec in a.judge_report:
            n, d = spec.split("=", 1)
            r, dd = projects_from_report(n, Path(d))
            rs.append(r)
            ds.append(dd)
        made += _save(fig_projects(pd.concat(rs), pd.concat(ps)), out, "fig_projects", checks)
        made += _save(fig_project_gaps(pd.concat(ds)), out, "fig_project_gaps", checks)
    ctx.__exit__(None, None, None)
    for p in made:
        print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
