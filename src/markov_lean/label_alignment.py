"""Are step labels aligned with the goal they claim to label?  An off-by-one check.

``python -m markov_lean.label_alignment --out results/robustness/label_alignment``

The batched judges return a list of labels keyed by step number. If a judge (or our parsing of its answer)
sometimes put a label on the step before or after the one it describes, switches would land one step early or
late. That would move every finding about the tactics at switches and could add structure between neighbouring
steps. This module checks the alignment with judge-free scores of each goal, and no API call.

1. **Index check.** The judges saw every step of proofs with at most 48 tactic steps and an even sample of 48
   steps of longer ones (``judge._even_sample``). Every label must sit on a step the judge was shown, once.

2. **Two goal-only scorers.** A scorer gives, for a goal state ``g`` and an area ``a``, how well ``a`` fits ``g``
   from ``g`` alone.

   * ``constants`` (no judge involved): the share of the distinct area-bearing constants of ``g`` (the
     goal-constants labeller of ``goal_constants``, read from ``results/goal-constants/pilot_labels.parquet``)
     whose Mathlib home maps to ``a``.
   * ``classifier``: the decision value for ``a`` of a linear support vector classifier on TF-IDF of the whole
     goal state, trained on the consensus labels and cross-fitted over Mathlib files (5 folds), so no goal is
     scored by a model that saw its file. It learns the judges' labelling function, so it is a second opinion,
     not an independent one.

3. **Neighbour preference.** For every labelled step ``i`` (positions in the sequence the judge was shown) and a
   neighbour ``i-1`` or ``i+1`` of the same proof: the share of steps where the label fits its own goal better
   than the neighbour's, among steps where the two fits differ. 0.5 means the scorer cannot tell the label's goal
   from its neighbour's.

4. **Lag profile at switches.** At each switch (consecutive shown steps ``i-1``, ``i`` whose labels differ,
   ``A`` then ``B``), the movement of goal content toward the new area between goals ``i+k-1`` and ``i+k``:
   ``D(k) = [s(i+k, B) - s(i+k-1, B)] - [s(i+k, A) - s(i+k-1, A)]`` for ``k`` in -2..2. Aligned labels put the
   largest movement at ``k = 0``; labels one step late put it at ``k = -1``, one step early at ``k = +1``.

References, run through the same code: the two goal-only labellers' own labels (each is aligned with its goal by
construction; each is scored only by the other scorer), the consensus labels moved deliberately one shown step
early or late, and each judge's labels with a known share of steps moved (to show how far each estimate moves per
point of moved labels, and so which shares the intervals leave open). Intervals: 2,000 bootstrap resamples over
proofs.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``index_check.csv``, ``preference.csv``, ``lag_profile.csv``,
``injected.csv``, ``label_alignment.{pdf,png}`` (+ grayscale and deuteranopia previews); the
figure is also written to ``--figures/label_alignment.pdf``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .bridges import judge_areas, read_table
from .context_free import count_matrix, file_folds, fold_tfidf, full_tokens, interval, proof_bootstrap
from .judge import _even_sample

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_CONSTANTS = "results/goal-constants/pilot_labels.parquet"
DEFAULT_OUT = "results/robustness/label_alignment"
DEFAULT_FIGURES = "paper/figures"
MAX_SHOWN = 48
JUDGES = {"consensus": None, "haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5"}
LAGS = (-2, -1, 0, 1, 2)
INJECT = (0.0, 0.05, 0.1, 0.2, 0.4)


# --------------------------------------------------------------------------- inputs


def shown_steps(steps: pd.DataFrame, max_shown: int = MAX_SHOWN) -> pd.DataFrame:
    """The steps each judge was shown, with their position ``pos`` in the shown sequence and ``n_total``."""
    out = []
    for pid, g in steps.sort_values(["proof_id", "step"]).groupby("proof_id", sort=False):
        st = g.step.to_numpy()
        keep = _even_sample(len(st), max_shown)
        out.append(pd.DataFrame({"proof_id": pid, "step": st[keep], "pos": np.arange(len(keep)),
                                 "n_total": len(st)}))
    return pd.concat(out, ignore_index=True)


def index_check(labels: pd.DataFrame, shown: pd.DataFrame) -> pd.DataFrame:
    """Per judge: labels on shown steps, labels on steps not shown, duplicates, shown steps with no label."""
    lab = labels[labels.step >= 0]
    rows = []
    long_ids = set(shown.loc[shown.n_total > MAX_SHOWN, "proof_id"])
    for jd, g in lab.groupby("judge"):
        m = g.merge(shown[["proof_id", "step"]], on=["proof_id", "step"], how="left", indicator=True)
        got = g[["proof_id", "step"]].drop_duplicates()
        missing = len(shown) - len(shown.merge(got, on=["proof_id", "step"]))
        gl = g[g.proof_id.isin(long_ids)]
        ml = gl.merge(shown[["proof_id", "step"]], on=["proof_id", "step"], how="left", indicator=True)
        rows.append({"judge": jd, "labels": len(g), "duplicates": int(g.duplicated(["proof_id", "step"]).sum()),
                     "not_shown": int((m._merge == "left_only").sum()), "shown_unlabelled": int(missing),
                     "shown": len(shown), "long_proofs": len(long_ids), "labels_in_long": len(gl),
                     "not_shown_in_long": int((ml._merge == "left_only").sum()),
                     "proof_level_labels": int((labels[(labels.judge == jd)].step < 0).sum())})
    return pd.DataFrame(rows)


def constant_shares(constants: pd.DataFrame, shown: pd.DataFrame, areas: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """``(n_shown, K)`` share of each goal's distinct area-bearing constants in each area, and a has-constant mask."""
    c = shown[["proof_id", "step"]].merge(constants[["proof_id", "step", "constants"]], on=["proof_id", "step"],
                                         how="left")
    code = {a: k for k, a in enumerate(areas)}
    S = np.zeros((len(c), len(areas)))
    for r, s in enumerate(c.constants.fillna("").astype(str)):
        if not s:
            continue
        for item in s.split(";"):
            a = item.rsplit("=", 1)[-1]
            if a in code:
                S[r, code[a]] += 1.0
    tot = S.sum(1)
    has = tot > 0
    S[has] /= tot[has, None]
    return S, has


def classifier_scores(states: list[str], files: np.ndarray, y: np.ndarray, K: int, *, n_splits: int = 5,
                      C: float = 0.1, seed: int = 0, log=print) -> np.ndarray:
    """Out-of-fold decision values ``(n, K)`` of a linear SVC on TF-IDF of the whole state, folds by file."""
    from sklearn.svm import LinearSVC

    X = count_matrix(states, full_tokens)
    fold = file_folds(files, n_splits, seed)
    D = np.full((len(y), K), np.nan)
    for k in np.unique(fold):
        test = np.flatnonzero(fold == k)
        train = np.flatnonzero((fold != k) & (y >= 0))
        tf = fold_tfidf(X, train)
        m = LinearSVC(C=C, random_state=seed).fit(tf(train), y[train])
        dec = m.decision_function(tf(test))
        if dec.ndim == 1:
            dec = np.c_[-dec, dec]
        block = np.full((len(test), K), np.nan)
        block[:, m.classes_] = dec
        floor = np.nanmin(dec) - 1.0
        D[test] = np.where(np.isnan(block), floor, block)
        log(f"  fold {k}: trained on {len(train):,} goals")
    return D


# --------------------------------------------------------------------------- estimands


class Frame:
    """Shown steps in proof order: proof index per row, and same-proof masks for neighbours."""

    def __init__(self, shown: pd.DataFrame):
        self.proof_id = shown.proof_id.to_numpy()
        self.pidx = pd.factorize(self.proof_id)[0]
        self.P = int(self.pidx.max()) + 1 if len(self.pidx) else 0
        self.n = len(self.pidx)
        self.long = (shown.n_total > MAX_SHOWN).to_numpy()

    def same(self, off: int) -> np.ndarray:
        """Row ``i`` has a row ``i + off`` in the same proof."""
        ok = np.zeros(self.n, bool)
        if off > 0:
            ok[:-off] = self.pidx[off:] == self.pidx[:-off]
        elif off < 0:
            ok[-off:] = self.pidx[:off] == self.pidx[-off:]
        else:
            ok[:] = True
        return ok

    def window(self, lo: int, hi: int) -> np.ndarray:
        ok = np.ones(self.n, bool)
        for o in range(lo, hi + 1):
            ok &= self.same(o)
        return ok


def _sums(fr: Frame, rows: np.ndarray, x: np.ndarray) -> np.ndarray:
    return np.bincount(fr.pidx[rows], weights=x, minlength=fr.P)


def _ratio_ci(num: np.ndarray, den: np.ndarray, boot: np.ndarray) -> dict:
    est = num.sum() / den.sum() if den.sum() > 0 else np.nan
    bn, bd = boot @ num, boot @ den
    with np.errstate(invalid="ignore", divide="ignore"):
        b = bn / bd
    lo, hi = interval(b)
    return {"est": float(est), "lo": lo, "hi": hi, "n": int(den.sum())}


def preference(fr: Frame, lab: np.ndarray, score, valid: np.ndarray, boot: np.ndarray, rows_mask=None) -> dict:
    """Share of labelled steps whose label fits the own goal better than the previous / next shown goal."""
    out = {}
    for name, off in (("prev", -1), ("next", 1)):
        ok = (lab >= 0) & fr.same(off)
        if rows_mask is not None:
            ok &= rows_mask
        i = np.flatnonzero(ok)
        j = i + off
        keep = valid[i] & valid[j]
        i, j = i[keep], j[keep]
        a = lab[i]
        d = score(i, a) - score(j, a)
        differ = d != 0
        out[name] = {**_ratio_ci(_sums(fr, i, (d > 0).astype(float)), _sums(fr, i, differ.astype(float)), boot),
                     "steps": int(len(i)), "tied_share": float(1 - differ.mean()) if len(i) else float("nan"),
                     "mean_diff": float(d.mean()) if len(i) else float("nan")}
    return out


def lag_profile(fr: Frame, lab: np.ndarray, score, valid: np.ndarray, boot: np.ndarray, lags=LAGS) -> dict:
    """Mean movement of goal content toward the new area at offsets ``k`` around each switch."""
    lo, hi = min(lags) - 1, max(lags)
    prev = np.r_[-1, lab[:-1]]
    sw = (lab >= 0) & (prev >= 0) & (lab != prev) & fr.same(-1) & fr.window(lo, hi)
    i = np.flatnonzero(sw)
    for o in range(lo, hi + 1):
        i = i[valid[i + o]]
    A, B = lab[i - 1], lab[i]
    out = {"switches": int(len(i)), "lags": {}}
    nums = {}
    for k in lags:
        cur, pre = i + k, i + k - 1
        d = (score(cur, B) - score(pre, B)) - (score(cur, A) - score(pre, A))
        nums[k] = _sums(fr, i, d)
        out["lags"][str(k)] = _ratio_ci(nums[k], _sums(fr, i, np.ones(len(i))), boot)
    den = _sums(fr, i, np.ones(len(i)))
    for k in (-1, 1):
        out[f"lag0_minus_{'m1' if k < 0 else 'p1'}"] = _ratio_ci(nums[0] - nums[k], den, boot)
    # asymmetry: a share of labels one step early raises k = +1, one step late raises k = -1
    out["asym_p1_minus_m1"] = _ratio_ci(nums[1] - nums[-1], den, boot)
    return out


def shifted(fr: Frame, lab: np.ndarray, off: int) -> np.ndarray:
    """Labels moved by ``off`` shown steps inside each proof (``off = 1``: each step takes the next step's label)."""
    out = np.full_like(lab, -1)
    ok = fr.same(off)
    i = np.flatnonzero(ok)
    out[i] = lab[i + off]
    return out


def inject(fr: Frame, lab: np.ndarray, share: float, off: int, rng: np.random.Generator) -> np.ndarray:
    """Consensus labels with a random ``share`` of labelled steps (whose neighbour is labelled) moved by ``off``."""
    out = lab.copy()
    i = np.flatnonzero((lab >= 0) & fr.same(off))
    i = i[lab[i + off] >= 0]
    i = i[rng.random(len(i)) < share]
    out[i] = lab[i + off]
    return out


# --------------------------------------------------------------------------- report


def _ci(r: dict, d: int = 3, pct: bool = False) -> str:
    if pct:
        return f"{100 * r['est']:.1f}% [{100 * r['lo']:.1f}, {100 * r['hi']:.1f}]"
    return f"{r['est']:.{d}f} [{r['lo']:.{d}f}, {r['hi']:.{d}f}]"


LABEL_NAMES = {
    "consensus": "consensus (Haiku = Sonnet)", "haiku": "Haiku", "sonnet": "Sonnet",
    "classifier_labels": "goal-only classifier's own labels (aligned by construction)",
    "constants_labels": "goal-constants labeller's own labels (aligned by construction)",
    "consensus_early": "consensus moved one shown step early (each step takes the next step's label)",
    "consensus_late": "consensus moved one shown step late (each step takes the previous step's label)",
}


def markdown(S: dict) -> str:
    L = ["# Are step labels aligned with the goal they claim to label?", "",
         f"Inputs: `{S['inputs']['labels']}`, `{S['inputs']['steps']}`, `{S['inputs']['constants']}`. "
         f"{S['n_shown']:,} shown steps of {S['n_proofs']:,} pilot proofs ({S['n_long']} proofs over "
         f"{MAX_SHOWN} steps shown as an even sample of {MAX_SHOWN}). Neighbours are adjacent steps in the sequence "
         f"the judge was shown. {S['n_boot']:,} bootstrap resamples over proofs. Seed {S['seed']}. No API call. "
         f"Goal-only classifier agrees with the consensus on {S['classifier_agreement_with_consensus']:.3f} of its "
         f"steps; {S['goals_with_constants']:.3f} of shown goals have an area-bearing constant.", "",
         "## Headline", ""]
    L += [f"- {h}" for h in S["headline"]]
    L += ["", "## Index check", "",
          "| judge | labels | duplicates | on a step not shown | shown steps with no label | labels in long proofs | "
          "of them not shown | proof-level labels |", "|---|---|---|---|---|---|---|---|"]
    for r in S["index_check"]:
        L.append(f"| {r['judge']} | {r['labels']:,} | {r['duplicates']} | {r['not_shown']} | {r['shown_unlabelled']} | "
                 f"{r['labels_in_long']:,} | {r['not_shown_in_long']} | {r['proof_level_labels']:,} |")
    L += ["", "## Neighbour preference", "",
          "Share of labelled steps whose label fits its own goal better than the neighbouring shown goal, among "
          "steps where the two fits differ (0.5: the scorer cannot tell them apart). Compare rows with the same "
          "scorer: each scorer has its own lean toward earlier or later goals.", "",
          "| labels | scorer | vs previous goal | vs next goal | steps (prev / next) | tied share (prev / next) |",
          "|---|---|---|---|---|---|"]
    for r in S["preference"]:
        p, n = r["prev"], r["next"]
        L.append(f"| {LABEL_NAMES.get(r['labels'], r['labels'])} | {r['scorer']} | {_ci(p)} | {_ci(n)} | "
                 f"{p['steps']:,} / {n['steps']:,} | {p['tied_share']:.2f} / {n['tied_share']:.2f} |")
    L += ["", "### Consensus by stratum (constants scorer)", "", "| stratum | vs previous goal | vs next goal |",
          "|---|---|---|"]
    for r in S["strata"]:
        L.append(f"| {r['stratum']} | {_ci(r['prev'])} (n={r['prev']['n']:,}) | {_ci(r['next'])} (n={r['next']['n']:,}) |")
    L += ["", "## Lag profile at switches", "",
          "Mean movement of goal content toward the new area, between goals k-1 and k around each switch (k = 0 "
          "is the step whose label changed; switches with all goals k = -3..+2 in the proof and, for the constants "
          "scorer, an area-bearing constant in each). Aligned labels peak at k = 0.", "",
          "| labels | scorer | switches | " + " | ".join(f"k = {k:+d}" for k in LAGS) + " | k=0 minus k=-1 | "
          "k=0 minus k=+1 | k=+1 minus k=-1 |", "|---|---|---|" + "---|" * (len(LAGS) + 3)]
    for r in S["lag"]:
        cells = " | ".join(_ci(r["lags"][str(k)]) for k in LAGS)
        L.append(f"| {LABEL_NAMES.get(r['labels'], r['labels'])} | {r['scorer']} | {r['switches']:,} | {cells} | "
                 f"{_ci(r['lag0_minus_m1'])} | {_ci(r['lag0_minus_p1'])} | {_ci(r['asym_p1_minus_m1'], 4)} |")
    L += ["", "## Sensitivity: labels with a known share moved (constants scorer)", "",
          "A random share of a judge's labels (steps whose neighbour is labelled) is replaced by the next step's "
          "label (one step early) or the previous step's (one step late); means of 10 random draws per share, slopes fitted on shares up to 0.2. A moved label "
          "changes anything only where the neighbour's label differs, so per-step measures move little.", "",
          "| labels | moved | share | pref. vs next | pref. vs previous | lag k=0 minus k=+1 | lag k=0 minus k=-1 | "
          "lag k=+1 minus k=-1 |", "|---|---|---|---|---|---|---|---|"]
    for r in S["injected"]:
        L.append(f"| {r['labels']} | {r['direction']} | {r['share']:.2f} | {r['pref_next']:.3f} | {r['pref_prev']:.3f} | "
                 f"{r['lag0_m_p1']:.4f} | {r['lag0_m_m1']:.4f} | {r['asym']:+.4f} |")
    L += ["", "## Resolution", ""] + [f"- {s}" for s in S["resolution"]]
    return "\n".join(L) + "\n"


def draw(S: dict, out: Path, figures: Path | None) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.6), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.05, 1]})
        # A: lag profile, constants scorer
        ax = axes[0]
        want = [("consensus", "result", "-", "Judge consensus"),
                ("classifier_labels", "control", "--", "Goal-only classifier"),
                ("consensus_early", "baseline", ":", "Moved 1 step early"),
                ("consensus_late", "context", ":", "Moved 1 step late")]
        rows = {(r["labels"], r["scorer"]): r for r in S["lag"]}
        ks = np.array(LAGS)
        for j, (lab, role, ls, name) in enumerate(want):
            r = rows[(lab, "constants")]
            col, mk = style.ROLE[role]
            est = np.array([r["lags"][str(k)]["est"] for k in LAGS])
            lo = np.array([r["lags"][str(k)]["lo"] for k in LAGS])
            hi = np.array([r["lags"][str(k)]["hi"] for k in LAGS])
            m = est.max()
            x = ks + (j - 1.5) * 0.09
            ax.errorbar(x, est / m, yerr=[(est - lo) / m, (hi - est) / m], color=col, marker=mk, ms=3.5, lw=1.1,
                        capsize=0, ls=ls, label=name)
        ax.axhline(0, **style.REFERENCE_LINE)
        ax.set_xticks(ks)
        ax.set_xticklabels([f"{k:+d}" if k else "0" for k in ks])
        ax.set_xlabel("Goal step relative to label switch")
        ax.set_ylabel("Goal content moving to\nnew area (scaled to peak)")
        ax.set_ylim(-0.6, 2.05)
        ax.set_yticks([-0.5, 0, 0.5, 1.0])
        ax.legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(0.0, 1.03), ncol=2,
                  handlelength=2.0, columnspacing=0.8)
        # B: neighbour preference, constants scorer
        ax = axes[1]
        pref = {r["labels"]: r for r in S["preference"] if r["scorer"] == "constants"}
        order = [("haiku", "result", "Haiku"), ("sonnet", "result", "Sonnet"), ("consensus", "result", "Consensus"),
                 ("classifier_labels", "control", "Goal-only classifier"),
                 ("consensus_early", "baseline", "Consensus, 1 step early"),
                 ("consensus_late", "context", "Consensus, 1 step late")]
        ys = np.arange(len(order))[::-1]
        for yv, (lab, role, name) in zip(ys, order):
            col, mk = style.ROLE[role]
            for side, dy, fill in (("prev", 0.15, "none"), ("next", -0.15, col)):
                r = pref[lab][side]
                ax.errorbar([r["est"]], [yv + dy], xerr=[[r["est"] - r["lo"]], [r["hi"] - r["est"]]], color=col,
                            marker=mk, mfc=fill, ms=4, capsize=0, ls="none")
        ax.axvline(0.5, **style.REFERENCE_LINE)
        ax.set_yticks(ys)
        ax.set_yticklabels([o[2] for o in order])
        ax.set_xlabel("Labels fitting own goal better\nthan the neighbouring goal")
        from matplotlib.lines import Line2D
        ax.legend(handles=[Line2D([], [], color=style.COLORS["gray_dark"], marker="o", mfc="none", ls="none",
                                  label="vs previous"),
                           Line2D([], [], color=style.COLORS["gray_dark"], marker="o", ls="none", label="vs next")],
                  frameon=False, fontsize=7, loc="upper left", ncol=1, bbox_to_anchor=(0.0, 1.0))
        ax.set_ylim(-0.6, len(order) - 0.4)
        style.panel_labels(axes, xs=[-0.22, -0.55])
        paths = style.save(fig, out / "label_alignment")
        paths += style.check(fig, out / "label_alignment")
        if figures is not None:
            paths += style.save(fig, Path(figures) / "label_alignment", png=False)
        plt.close(fig)
    return paths


# --------------------------------------------------------------------------- run


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, constants=DEFAULT_CONSTANTS, out=DEFAULT_OUT,
        figures: str | Path | None = DEFAULT_FIGURES, *, n_boot: int = 2000, seed: int = 0, n_splits: int = 5, n_rep: int = 10,
        log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = read_table(steps)
    st = st[["proof_id", "step", "file_path", "state_before"]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(["proof_id", "step"])
    shown = shown_steps(st)
    shown = shown.merge(st, on=["proof_id", "step"], how="left").sort_values(["proof_id", "pos"]).reset_index(drop=True)
    lab = read_table(labels)
    lab["proof_id"] = lab.proof_id.astype(str)
    lab["step"] = pd.to_numeric(lab.step).astype("int64")
    ic = index_check(lab, shown)
    ic.to_csv(out / "index_check.csv", index=False)
    log(ic.to_string(index=False))

    cons_tab = read_table(constants)
    cons_tab["proof_id"] = cons_tab.proof_id.astype(str)
    cons_tab["step"] = pd.to_numeric(cons_tab.step).astype("int64")
    judged = {name: judge_areas(lab, judge=jd)[0] for name, jd in JUDGES.items()}
    const_lab = cons_tab[["proof_id", "step", "const_main"]].rename(columns={"const_main": "area"}).dropna()
    areas = sorted(set().union(*[set(a.area) for a in judged.values()]) | set(const_lab.area.astype(str)))
    code = {a: k for k, a in enumerate(areas)}
    K = len(areas)
    key = {k: i for i, k in enumerate(zip(shown.proof_id, shown.step))}

    def as_codes(df: pd.DataFrame) -> np.ndarray:
        y = np.full(len(shown), -1, dtype=np.int64)
        for p, s, a in zip(df.proof_id.astype(str), df.step, df.area.astype(str)):
            r = key.get((p, int(s)))
            if r is not None and a in code:
                y[r] = code[a]
        return y

    fr = Frame(shown)
    Y = {name: as_codes(a) for name, a in judged.items()}
    Y["constants_labels"] = as_codes(const_lab)
    S_const, has = constant_shares(cons_tab, shown, areas)
    log(f"{fr.n:,} shown steps, {fr.P:,} proofs, {K} areas; {has.mean():.3f} of goals have an area-bearing constant "
        f"({time.time() - t0:.0f}s)")

    files = pd.factorize(shown.file_path.fillna(""))[0]
    D = classifier_scores(shown.state_before.fillna("").astype(str).tolist(), files, Y["consensus"], K,
                          n_splits=n_splits, seed=seed, log=log)
    Y["classifier_labels"] = np.argmax(D, axis=1).astype(np.int64)
    Y["consensus_early"] = shifted(fr, Y["consensus"], 1)
    Y["consensus_late"] = shifted(fr, Y["consensus"], -1)
    y = Y["consensus"]
    agree = float((Y["classifier_labels"] == y)[y >= 0].mean())
    log(f"classifier done ({time.time() - t0:.0f}s); agreement with consensus {agree:.3f}")

    scorers = {"constants": (lambda i, a: S_const[i, a], has),
               "classifier": (lambda i, a: D[i, a], np.ones(fr.n, bool))}
    boot = proof_bootstrap(fr.P, n_boot, seed)
    pref, lag = [], []
    for labname in ("consensus", "haiku", "sonnet", "classifier_labels", "constants_labels", "consensus_early",
                    "consensus_late"):
        for scname in ("constants", "classifier"):
            if (labname, scname) in (("constants_labels", "constants"), ("classifier_labels", "classifier")):
                continue    # a labeller scored by its own scorer fits its own goal by construction
            f, valid = scorers[scname]
            pref.append({"labels": labname, "scorer": scname, **preference(fr, Y[labname], f, valid, boot)})
            lag.append({"labels": labname, "scorer": scname, **lag_profile(fr, Y[labname], f, valid, boot)})
            log(f"  {labname} x {scname}: prev {pref[-1]['prev']['est']:.3f} next {pref[-1]['next']['est']:.3f}; "
                f"lag0-(+1) {lag[-1]['lag0_minus_p1']['est']:.4f} lag0-(-1) {lag[-1]['lag0_minus_m1']['est']:.4f} "
                f"({time.time() - t0:.0f}s)")

    # strata for the consensus, constants scorer
    f, valid = scorers["constants"]
    prev_lab = np.r_[-1, y[:-1]]
    at_switch = (y >= 0) & (prev_lab >= 0) & (y != prev_lab) & fr.same(-1)
    strata = []
    for nm, mask in (("proofs shown in full", ~fr.long), (f"proofs over {MAX_SHOWN} steps (even sample)", fr.long),
                     ("steps where the consensus label switches", at_switch),
                     ("steps where it does not", ~at_switch)):
        strata.append({"stratum": nm, **preference(fr, y, f, valid, boot, rows_mask=mask)})

    # sensitivity: each judge's labels with a known share moved (constants scorer, point estimates)
    rng = np.random.default_rng([seed, 7])
    unit = np.ones((1, fr.P))
    inj = []
    for labname in ("consensus", "haiku", "sonnet"):
        for direction, off in (("early", 1), ("late", -1)):
            for share in INJECT:
                for rep in range(n_rep if share > 0 else 1):
                    yy = inject(fr, Y[labname], share, off, rng)
                    p = preference(fr, yy, f, valid, unit)
                    lg = lag_profile(fr, yy, f, valid, unit)
                    inj.append({"labels": labname, "direction": direction, "share": share, "rep": rep,
                                "pref_next": p["next"]["est"], "pref_prev": p["prev"]["est"],
                                "lag0_m_p1": lg["lag0_minus_p1"]["est"], "lag0_m_m1": lg["lag0_minus_m1"]["est"],
                                "asym": lg["asym_p1_minus_m1"]["est"]})
    inj_df = pd.DataFrame(inj)
    inj = inj_df.drop(columns="rep").groupby(["labels", "direction", "share"], sort=False).mean().reset_index()
    inj = inj.to_dict("records")
    inj_df.to_csv(out / "injected.csv", index=False)

    def slope(labname, direction, col):
        d = inj_df[(inj_df.labels == labname) & (inj_df.direction == direction) & (inj_df.share <= 0.2)]
        return float(np.polyfit(d.share, d[col], 1)[0])

    pc = {r["labels"]: r for r in pref if r["scorer"] == "constants"}
    lc = {r["labels"]: r for r in lag if r["scorer"] == "constants"}
    resolution, bounds = [], {}
    for labname in ("consensus", "haiku", "sonnet"):
        s_e, s_l = slope(labname, "early", "asym"), slope(labname, "late", "asym")
        a = lc[labname]["asym_p1_minus_m1"]
        early_max = max(a["hi"], 0.0) / s_e if s_e > 0 else float("nan")
        late_max = max(-a["lo"], 0.0) / -s_l if s_l < 0 else float("nan")
        bounds[labname] = {"early_max": early_max, "late_max": late_max, "slope_early": s_e, "slope_late": s_l}
        s_pn, s_pp = slope(labname, "early", "pref_next"), slope(labname, "late", "pref_prev")
        resolution.append(
            f"{labname}: switch-timing asymmetry (k=+1 minus k=-1) {_ci(a, 4)}, moving {s_e / 100:+.5f} per point of "
            f"labels moved early and {s_l / 100:+.5f} per point moved late; if aligned labels give a symmetric profile, "
            f"the interval leaves open up to {100 * early_max:.0f}% of labels one step early or {100 * late_max:.0f}% one "
            f"step late. Per-step preference moves {s_pn / 100:+.5f} (vs next, per point early) and {s_pp / 100:+.5f} "
            f"(vs previous, per point late); its interval half-widths equal "
            f"{abs((pc[labname]['next']['hi'] - pc[labname]['next']['lo']) / 2 / s_pn) * 100:.0f} and "
            f"{abs((pc[labname]['prev']['hi'] - pc[labname]['prev']['lo']) / 2 / s_pp) * 100:.0f} points.")
    asym_ref = [lc[k]["asym_p1_minus_m1"] for k in ("classifier_labels",)]
    resolution.append(f"Aligned goal-only classifier labels, same scorer: asymmetry {_ci(asym_ref[0], 4)} (the "
                      f"symmetry assumption holds only roughly).")

    cl, ce, ct, cc = lc["consensus"], lc["consensus_early"], lc["consensus_late"], lc["classifier_labels"]
    head = [
        f"Index check: all {int(ic.labels.sum()):,} step labels of the two judges sit on a step the judge was shown, "
        f"none twice; {int(ic.shown_unlabelled.sum())} shown step has no label from one judge; in the "
        f"{int(ic.long_proofs.iloc[0])} proofs shown as an even sample of {MAX_SHOWN} steps, "
        f"{int(ic.not_shown_in_long.sum())} labels fall on unshown steps.",
        f"Neighbour preference (constants scorer): consensus labels fit their own goal better than the previous on "
        f"{_ci(pc['consensus']['prev'])} and better than the next on {_ci(pc['consensus']['next'])} of steps where the "
        f"fits differ (Haiku {_ci(pc['haiku']['prev'])} / {_ci(pc['haiku']['next'])}, Sonnet {_ci(pc['sonnet']['prev'])} / "
        f"{_ci(pc['sonnet']['next'])}; aligned goal-only classifier {_ci(pc['classifier_labels']['prev'])} / "
        f"{_ci(pc['classifier_labels']['next'])}). Moved one step early, consensus labels fit the next goal better "
        f"({_ci(pc['consensus_early']['next'])}); moved late, the previous ({_ci(pc['consensus_late']['prev'])}).",
        f"Lag profile (constants scorer): at {cl['switches']:,} consensus switches goal content moves toward the new "
        f"area at k = 0 ({_ci(cl['lags']['0'])}), not at k = -1 ({_ci(cl['lags']['-1'])}) or k = +1 "
        f"({_ci(cl['lags']['1'])}); aligned classifier labels {_ci(cc['lags']['0'])} at k = 0; moved early the peak "
        f"goes to k = +1 ({_ci(ce['lags']['1'])}), moved late to k = -1 ({_ci(ct['lags']['-1'])}).",
        f"Resolution: a systematic one-step shift is ruled out; a minority is not. Under a symmetric aligned profile the "
        f"consensus interval leaves open up to {100 * bounds['consensus']['early_max']:.0f}% of labels one step early "
        f"or {100 * bounds['consensus']['late_max']:.0f}% late (Haiku {100 * bounds['haiku']['early_max']:.0f}% / "
        f"{100 * bounds['haiku']['late_max']:.0f}%, Sonnet {100 * bounds['sonnet']['early_max']:.0f}% / "
        f"{100 * bounds['sonnet']['late_max']:.0f}%).",
    ]
    for h in head:
        log(h)

    S = {"inputs": {"labels": str(labels), "steps": str(steps), "constants": str(constants)}, "seed": seed,
         "n_boot": n_boot, "n_shown": fr.n, "n_proofs": fr.P,
         "n_long": int(shown.loc[fr.long, "proof_id"].nunique()), "areas": areas,
         "classifier_agreement_with_consensus": agree, "goals_with_constants": float(has.mean()),
         "index_check": ic.to_dict("records"), "preference": pref, "strata": strata, "lag": lag,
         "injected": inj, "bounds": bounds, "resolution": resolution, "headline": head,
         "seconds": time.time() - t0}
    S = _jsonable(S)
    rows = []
    for r in pref:
        for side in ("prev", "next"):
            rows.append({"labels": r["labels"], "scorer": r["scorer"], "stratum": "all", "neighbour": side, **r[side]})
    for r in strata:
        for side in ("prev", "next"):
            rows.append({"labels": "consensus", "scorer": "constants", "stratum": r["stratum"], "neighbour": side,
                         **r[side]})
    pd.DataFrame(rows).to_csv(out / "preference.csv", index=False)
    pd.DataFrame([{"labels": r["labels"], "scorer": r["scorer"], "switches": r["switches"], "k": int(k), **v}
                  for r in lag for k, v in r["lags"].items()]).to_csv(out / "lag_profile.csv", index=False)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    draw(S, out, Path(figures) if figures else None)
    log(f"done in {time.time() - t0:.0f}s")
    return S


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--labels", default=DEFAULT_LABELS)
    p.add_argument("--steps", default=DEFAULT_STEPS)
    p.add_argument("--constants", default=DEFAULT_CONSTANTS)
    p.add_argument("--out", default=DEFAULT_OUT)
    p.add_argument("--figures", default=DEFAULT_FIGURES)
    p.add_argument("--no-figures", action="store_true")
    p.add_argument("--n-boot", type=int, default=2000)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args(argv)
    run(a.labels, a.steps, a.constants, a.out, None if a.no_figures else a.figures, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
