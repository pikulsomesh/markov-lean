"""Can persistent judge errors alone make neighbours agree?  And a calibrated test of the order effect.

    python -m markov_lean.order_sim --labels data/repro/pilot_judge_labels.parquet \\
        --steps data/repro/pilot_steps.parquet --out results/robustness/order_sim --jobs 4

This extends the simulation check of ``confound_sim`` (paper Appendix C.1).  The proofs, their goal states,
their consensus-labelled positions and so every pair, lag and goal-similarity cell are the real pilot ones;
only the labels are synthetic.

**Part A: no order effect, errors in runs.**  Each labelled step first takes the area a *goal-only labeller*
gives its goal alone (``confound_sim``'s three: draws from the full-state classifier's softened scores,
``sampled``; the full-state classifier's own label, ``argmax``; the label of the same classifier trained on the
goal target only, ``target``).  There is no order in this content: the area of a step depends on its goal only.
Judge errors are then laid over it in *runs*: an error run starts at a labelled step that is not already in one
with probability ``s``; it lasts ``L`` labelled steps (truncated at the proof's end), and every step of the run
gets the same wrong area, drawn once from the judges' area mix without the step's own content area.  ``L`` is 1
(independent errors, the earlier simulation's noise), 2, 3, 4, or uniform on 1 to 4.  ``s`` is set so that the
share of labelled steps inside an error run equals the error rate ``eps``.  The main ``eps`` is the one implied by
the judges' gold accuracy: ``1 - (0.910 + 0.897) / 2 = 0.0965`` (Haiku and Sonnet on the 533 strict gold problems),
with 0.066 and 0.129 (the ends of the gold intervals), 0.229 (one minus the consensus's step agreement with the
expert, 0.771) and 0.35 (a stress value) as sensitivities.  Runs of a wrong area make neighbours agree, so they lower the within-proof
matched ratio ``rho_wp`` (``confound.matched_ratio``) with no order in the content.  Reported per cell: mean and
standard deviation over replicates of ``rho_wp`` (all three similarity measures, and cosine cells), and the
calibrated ratio (``rho_wp`` over the goal-only classifier's ``rho_wp`` on the real pairs, 0.957 and 0.979, as in
the paper), next to the judges' 0.897 and 0.826 (calibrated 0.937 and 0.843).

**Part B: calibrating the permutation test.**  The stratified permutation test of ``confound`` permutes the
adjacent/far tag within each proof x similarity cell.  Under the null of no order effect it is exact only if
labels are exchangeable within a cell, which fails when labels are a near-deterministic function of the goal.
For each null model (a goal-only labeller with independent errors at 0.02, as in the paper, or with error runs
at the gold rate) the replicates give (i) the permutation test's rejection rate at 5% (200 permutations per
replicate; Clopper-Pearson 95% interval), and (ii) the null distribution of ``rho_wp`` itself.  The calibrated
test compares the judges' ``rho_wp`` with that null distribution: its one-sided p-value is
``(1 + #{null rho_wp <= observed}) / (R + 1)`` and its 5% critical value is the null's 5% quantile.  The
calibrated effect is the judges' ``rho_wp`` over the null mean, with a 95% interval from the proof bootstrap of
the judges' ratio and the null's spread.  The same for the Mantel-Haenszel z.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``runs_grid.csv`` (Part A, one row per replicate),
``null_grid.csv`` (Part B), ``run.log``, ``order_sim.{pdf,png}`` (and ``--figures/fig_order_sim.pdf``).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from . import confound as cf
from . import confound_sim as cs
from .context_free import _categorical, interval, proof_bootstrap

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_OUT = "results/robustness/order_sim"
DEFAULT_FIGURES = "paper/figures"
# Corrected gold set (13 Herstein chapter 4 problems moved to ring theory): results/gold_by_source/judge_accuracy.
GOLD_ACC = {"haiku": 0.910, "sonnet": 0.897, "haiku_lo": 0.886, "haiku_hi": 0.934, "sonnet_lo": 0.871,
            "sonnet_hi": 0.921}
EPS_GOLD = round(1 - (GOLD_ACC["haiku"] + GOLD_ACC["sonnet"]) / 2, 4)        # 0.0965
EPS_LOW = round(1 - GOLD_ACC["haiku_hi"], 4)                                  # 0.066
EPS_HIGH = round(1 - GOLD_ACC["sonnet_lo"], 4)                                # 0.129
EPS_EXPERT = 0.229                                                            # 1 - 0.771 step agreement
EPS_STRESS = 0.35                                                             # well above any estimate
EPS_SMALL = (0.0, 0.01, 0.02, 0.04)                                           # for the inversion below the gold rate
RUNS = {"1": (1,), "2": (2,), "3": (3,), "4": (4,), "1-4": (1, 2, 3, 4)}
CONTENTS = cs.CONTENTS


# --------------------------------------------------------------------------- the run-error model


def wrong_cdf(mix: np.ndarray) -> np.ndarray:
    """Row ``a``: cumulative distribution of a wrong area given content ``a`` (the mix without ``a``)."""
    K = len(mix)
    off = np.broadcast_to(mix, (K, K)) * (1 - np.eye(K))
    off = off / np.where(off.sum(1, keepdims=True) > 0, off.sum(1, keepdims=True), 1)
    cdf = np.cumsum(off, 1)
    cdf[:, -1] = 1.0
    return cdf


def run_cover(pos: np.ndarray, start: np.ndarray, length: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Given per-position draws (``start``: would a run start here, ``length``: its length), which positions are
    in an error run and the position where their run started (-1 outside runs).  Positions are in (proof,
    position) order with ``pos`` the position within the proof."""
    N = len(pos)
    rem = np.zeros(N, np.int64)
    origin = np.full(N, -1, np.int64)
    for t in range(int(pos.max()) + 1 if N else 0):
        at = np.flatnonzero(pos == t)
        if t == 0:
            prev_rem = np.zeros(len(at), np.int64)
            prev_org = np.full(len(at), -1, np.int64)
        else:
            prev_rem = np.maximum(rem[at - 1] - 1, 0)
            prev_org = origin[at - 1]
        in_run = prev_rem > 0
        st = ~in_run & start[at]
        rem[at] = np.where(st, length[at], prev_rem)
        origin[at] = np.where(st, at, np.where(in_run, prev_org, -1))
    return rem > 0, origin


def start_prob(pos: np.ndarray, eps: float, lengths, rng_seed: int = 12345) -> float:
    """``s`` such that the share of positions inside an error run is ``eps`` on these proofs (bisection on one
    fixed draw; the share rises with ``s``)."""
    if eps <= 0:
        return 0.0
    rng = np.random.default_rng(rng_seed)
    u = rng.random(len(pos))
    L = rng.choice(np.asarray(lengths), len(pos))
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        cover = run_cover(pos, u < mid, L)[0].mean()
        lo, hi = (mid, hi) if cover < eps else (lo, mid)
    return (lo + hi) / 2


def simulate_runs(E, content: str, eps: float, lengths, s: float, seed: int) -> tuple[np.ndarray, float]:
    """One replicate: goal-only content with error runs.  Returns the labels and the realised share of labels
    that differ from the content."""
    rng = np.random.default_rng(seed)
    if content in cs.DETERMINISTIC:
        c = getattr(E, content).copy()
    else:
        cdf = np.cumsum(E.Q, 1)
        cdf[:, -1] = 1.0
        c = _categorical(cdf, rng)
    if eps <= 0:
        return c, 0.0
    u = rng.random(len(c))
    L = rng.choice(np.asarray(lengths), len(c))
    inrun, origin = run_cover(E.pos, u < s, L)
    wc = wrong_cdf(E.mix)
    w = np.full(len(c), -1, np.int64)
    starts = np.flatnonzero(inrun & (origin == np.arange(len(c))))
    w[starts] = _categorical(wc[c[starts]], rng)
    x = c.copy()
    x[inrun] = w[origin[inrun]]
    return x, float((x != c).mean())


# --------------------------------------------------------------------------- jobs

_E = None


def _job(args):
    part, content, eps, runs, rep, s, n_perm, seed = args
    t0 = time.time()
    sd = int(np.random.SeedSequence([seed, CONTENTS.index(content), int(round(eps * 1e4)),
                                     list(RUNS).index(runs), rep, 0 if part == "A" else 1]).generate_state(1)[0])
    y, err = simulate_runs(_E, content, eps, RUNS[runs], s, sd)
    r = cs.estimates(_E, y, n_perm=n_perm, seed=sd)
    return {"part": part, "content": content, "eps": eps, "runs": runs, "rep": rep, "error_share": err, **r}, \
        time.time() - t0


def run_jobs(E, tasks, jobs: int, log=print, every: int = 50) -> pd.DataFrame:
    global _E
    _E = E
    rows, t0 = [], time.time()
    if jobs > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(jobs) as pool:
            for k, (r, dt) in enumerate(pool.imap_unordered(_job, tasks), 1):
                rows.append(r)
                if k % every == 0 or k == len(tasks):
                    log(f"  {k}/{len(tasks)} replicates ({time.time() - t0:.0f}s)")
    else:
        for k, t in enumerate(tasks, 1):
            rows.append(_job(t)[0])
            if k % every == 0 or k == len(tasks):
                log(f"  {k}/{len(tasks)} replicates ({time.time() - t0:.0f}s)")
    return pd.DataFrame(rows).sort_values(["content", "eps", "runs", "rep"]).reset_index(drop=True)


def _key(content, eps, runs, rep):
    return (str(content), round(float(eps), 6), str(runs), int(rep))


def cached_jobs(E, tasks, jobs: int, path: Path, log=print, every: int = 50) -> pd.DataFrame:
    """``run_jobs`` that keeps the replicates already in ``path`` (same seeds give the same rows) and runs the rest;
    rows of ``path`` not among ``tasks`` are dropped."""
    want = {_key(t[1], t[2], t[3], t[4]) for t in tasks}
    old = pd.DataFrame()
    if Path(path).exists():
        old = pd.read_csv(path, dtype={"runs": str})
        k = [_key(*r) for r in old[["content", "eps", "runs", "rep"]].itertuples(index=False)]
        old = old[[x in want for x in k]]
    have = {_key(*r) for r in old[["content", "eps", "runs", "rep"]].itertuples(index=False)} if len(old) else set()
    todo = [t for t in tasks if _key(t[1], t[2], t[3], t[4]) not in have]
    log(f"  {len(have)} replicates reused from {path}, {len(todo)} to run")
    new = run_jobs(E, todo, jobs, log, every) if todo else pd.DataFrame()
    G = pd.concat([old, new], ignore_index=True).sort_values(["content", "eps", "runs", "rep"]).reset_index(drop=True)
    G.to_csv(path, index=False)
    return G


# --------------------------------------------------------------------------- summaries


def inversion(A: pd.DataFrame, real_rho: float, real_far: float) -> list[dict]:
    """Per labeller and run length: the error rate at which the mean rho_wp (all three) reaches the judges' value,
    and the error rate at which the far switch rate reaches the judges' (with rho_wp there); linear interpolation
    over the error-rate grid, None when the grid does not reach the value."""
    out = []
    for (content, runs), d in A.groupby(["content", "runs"]):
        d = d.sort_values("eps")
        e, rho, far = d.eps.to_numpy(), d.rho_wp_all3_mean.to_numpy(), d.far_switch_mean.to_numpy()
        r = {"content": content, "runs": runs, "rho_at_0": float(rho[0]), "far_at_0": float(far[0])}
        k = np.flatnonzero((rho[:-1] - real_rho) * (rho[1:] - real_rho) <= 0)
        r["eps_for_judges_rho"] = None if not len(k) else float(np.interp(
            real_rho, rho[[k[0] + 1, k[0]]], e[[k[0] + 1, k[0]]]))
        k = np.flatnonzero((far[:-1] - real_far) * (far[1:] - real_far) <= 0)
        if len(k):
            ef = float(np.interp(real_far, far[[k[0], k[0] + 1]], e[[k[0], k[0] + 1]]))
            r["eps_for_judges_far_switch"] = ef
            r["rho_at_judges_far_switch"] = float(np.interp(ef, e, rho))
        else:
            r["eps_for_judges_far_switch"] = None
            r["rho_at_judges_far_switch"] = None
        out.append(r)
    return out


def summarize_runs(E, G: pd.DataFrame) -> pd.DataFrame:
    rows = []
    cl3, clh = E.classifier["rho_wp_all3"], E.classifier["rho_wp_headline"]
    for (content, eps, runs), d in G.groupby(["content", "eps", "runs"]):
        r = {"content": content, "eps": eps, "runs": runs, "reps": len(d), "error_share": d.error_share.mean()}
        for k in ("rho_wp_all3", "rho_wp_headline", "adj_switch", "far_switch", "mh_z_all3"):
            r[f"{k}_mean"] = float(d[k].mean())
            r[f"{k}_sd"] = float(d[k].std(ddof=1)) if len(d) > 1 else 0.0
        r["calibrated_all3_mean"] = r["rho_wp_all3_mean"] / cl3
        r["calibrated_headline_mean"] = r["rho_wp_headline_mean"] / clh
        r["reject_mh_05"] = float((d.mh_p_all3 < 0.05).mean())
        rows.append(r)
    return pd.DataFrame(rows)


def cp(k: int, n: int) -> list[float]:
    lo = 0.0 if k == 0 else float(stats.beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(0.975, k + 1, n - k))
    return [lo, hi]


def calibrated_tests(E, N: pd.DataFrame, obs_boot: dict, seed: int = 0) -> list[dict]:
    """Per null model: permutation rejection rate, and the judges' statistics against the null distribution."""
    rng = np.random.default_rng(seed)
    out = []
    for (content, eps, runs), d in N.groupby(["content", "eps", "runs"]):
        R = len(d)
        r = {"content": content, "eps": eps, "runs": runs, "reps": R}
        if "perm_p_all3" in d and d.perm_p_all3.notna().any():
            k = int((d.perm_p_all3 < 0.05).sum())
            r["perm_reject_05"] = k / R
            r["perm_reject_05_ci"] = cp(k, R)
        r["far_switch_null_mean"] = float(d.far_switch.mean())
        r["adj_switch_null_mean"] = float(d.adj_switch.mean())
        km = int((d.mh_p_all3 < 0.05).sum())
        r["mh_reject_05"] = km / R
        r["mh_reject_05_ci"] = cp(km, R)
        for stat, obs_key in (("rho_wp_all3", "rho_wp_all3"), ("rho_wp_headline", "rho_wp_headline"),
                              ("mh_z_all3", "mh_z_all3")):
            null = d[stat].to_numpy(float)
            obs = E.real[obs_key]
            r[f"{stat}_null_mean"] = float(null.mean())
            r[f"{stat}_null_sd"] = float(null.std(ddof=1))
            r[f"{stat}_null_q05"] = float(np.quantile(null, 0.05))
            r[f"{stat}_observed"] = float(obs)
            r[f"{stat}_p_calibrated"] = float((1 + (null <= obs).sum()) / (R + 1))
            # normal approximation to the null, for p-values below 1 / (R + 1)
            r[f"{stat}_z_vs_null"] = float((obs - null.mean()) / null.std(ddof=1)) if null.std() > 0 else float("nan")
            if stat in obs_boot:
                b = obs_boot[stat]
                ratio = b / rng.choice(null, len(b))
                r[f"{stat}_calibrated_effect"] = float(obs / null.mean())
                r[f"{stat}_calibrated_effect_ci"] = interval(ratio)
        out.append(r)
    return out


def observed_bootstrap(E, n_boot: int, seed: int) -> dict:
    """Proof bootstrap draws of the judges' rho_wp (both cell definitions) on the real pairs."""
    pr = E.pr
    W = proof_bootstrap(pr.P, n_boot, seed)
    sw = (E.yreal[pr.I] != E.yreal[pr.J]).astype(np.int8)
    out = {}
    for k, key in (("all3", "rho_wp_all3"), ("headline", "rho_wp_headline")):
        r = cf.matched_ratio(sw, pr.lag, E.cells[k], pr.proof, pr.P)
        A, _, F, _ = r["_per_proof"]
        out[key] = (W @ A) / (W @ F)
    return out


# --------------------------------------------------------------------------- report


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _iv(v, d=3):
    return "n/a" if not v else f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


NAME = {"sampled": "soft full-state", "argmax": "full-state argmax", "target": "target argmax"}


def markdown(S: dict, A: pd.DataFrame) -> str:
    L = ["# Persistent judge errors without order, and a calibrated test of the order effect", "", S["inputs"], "",
         "## Headline", ""] + [f"- {h}" for h in S["headline"]] + [""]
    real, cl = S["real"], S["classifier_control"]
    L += ["## Reference values (real pairs)", "",
          f"- Judges' consensus: rho_wp {_f(real['rho_wp_all3'])} (all three measures), {_f(real['rho_wp_headline'])} "
          f"(cosine cells); proof bootstrap {_iv(S['observed_ci']['rho_wp_all3'])} and "
          f"{_iv(S['observed_ci']['rho_wp_headline'])}.",
          f"- Goal-only classifier on the same pairs: {_f(cl['rho_wp_all3'])} and {_f(cl['rho_wp_headline'])}; "
          f"judges' calibrated ratio {_f(real['rho_wp_all3'] / cl['rho_wp_all3'])} and "
          f"{_f(real['rho_wp_headline'] / cl['rho_wp_headline'])}.",
          f"- Error rates: gold-implied {S['eps']['gold']}, gold interval ends {S['eps']['low']} and {S['eps']['high']}, "
          f"expert step disagreement {S['eps']['expert']}, stress value {S['eps']['stress']}.", "",
          "## Part A: no order effect, errors in runs", "",
          "Means over replicates (standard deviation in brackets). Calibrated = rho_wp over the goal-only classifier's "
          "rho_wp on the real pairs. Run length 1 = independent errors.", "",
          "| labeller | error rate | run length | reps | realised error share | rho_wp all three (sd) | calibrated | "
          "rho_wp cosine (sd) | calibrated | adjacent switch | far switch |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in A.sort_values(["content", "eps", "runs"]).itertuples():
        L.append(f"| {NAME[r.content]} | {r.eps:g} | {r.runs} | {r.reps} | {r.error_share:.3f} | "
                 f"{r.rho_wp_all3_mean:.3f} ({r.rho_wp_all3_sd:.3f}) | {r.calibrated_all3_mean:.3f} | "
                 f"{r.rho_wp_headline_mean:.3f} ({r.rho_wp_headline_sd:.3f}) | {r.calibrated_headline_mean:.3f} | "
                 f"{r.adj_switch_mean:.3f} | {r.far_switch_mean:.3f} |")
    L += ["", "## Error rate in runs that matches the judges", "",
          f"Error rate at which the mean rho_wp (all three) equals the judges' {_f(real['rho_wp_all3'])}, and the error "
          f"rate at which far pairs switch as often as the judges' far pairs ({_f(real['far_switch'])}), with rho_wp at "
          "that rate (linear interpolation over the error-rate grid; n/a: not reached in the grid).", "",
          "| labeller | run length | rho_wp without errors | error rate for judges' rho_wp | far switch without errors | "
          "error rate for judges' far switch | rho_wp there |", "|---|---|---|---|---|---|---|"]
    for r in S["inversion"]:
        L.append(f"| {NAME[r['content']]} | {r['runs']} | {_f(r['rho_at_0'])} | {_f(r['eps_for_judges_rho'])} | "
                 f"{_f(r['far_at_0'])} | {_f(r['eps_for_judges_far_switch'])} | {_f(r['rho_at_judges_far_switch'])} |")
    L += ["", "## Part B: the permutation test under the null, and a calibrated test", "",
          "Rejection = share of null replicates with one-sided p < 0.05 (Clopper-Pearson 95% interval). Calibrated "
          "p = (1 + #null rho_wp <= judges') / (R + 1); z = (judges' - null mean) / null sd.", "",
          f"Judges' far switch rate: {_f(real['far_switch'])}; adjacent: {_f(real['adj_switch'])}.", "",
          "| null model | reps | null far / adjacent switch | permutation test rejects [CI] | MH test rejects [CI] | null rho_wp all three mean (sd) | "
          "null 5% quantile | calibrated p | z vs null | calibrated effect [CI] | same, cosine cells [CI] |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in S["calibrated"]:
        L.append(f"| {NAME[r['content']]}, error rate {r['eps']:g}, runs {r['runs']}"
                 f"{' (far switching matched)' if r.get('far_matched') else ''} | {r['reps']} | "
                 f"{_f(r['far_switch_null_mean'])} / {_f(r['adj_switch_null_mean'])} | "
                 f"{_f(r.get('perm_reject_05'), 2)} {_iv(r.get('perm_reject_05_ci'), 2)} | "
                 f"{_f(r['mh_reject_05'], 2)} {_iv(r['mh_reject_05_ci'], 2)} | {_f(r['rho_wp_all3_null_mean'])} "
                 f"({_f(r['rho_wp_all3_null_sd'])}) | {_f(r['rho_wp_all3_null_q05'])} | "
                 f"{_f(r['rho_wp_all3_p_calibrated'], 4)} | {_f(r['rho_wp_all3_z_vs_null'], 1)} | "
                 f"{_f(r.get('rho_wp_all3_calibrated_effect'))} {_iv(r.get('rho_wp_all3_calibrated_effect_ci'))} | "
                 f"{_f(r.get('rho_wp_headline_calibrated_effect'))} {_iv(r.get('rho_wp_headline_calibrated_effect_ci'))} |")
    L += ["", "## Notes", ""] + [f"- {n}" for n in S["notes"]] + [""]
    return "\n".join(L)


def headline(S: dict, A: pd.DataFrame) -> list[str]:
    real = S["real"]
    g = A[(A.eps == S["eps"]["gold"])]
    H = []
    for runs in ("1", "1-4", "4"):
        d = g[g.runs == runs]
        if len(d):
            H.append(f"Error rate {S['eps']['gold']:g}, run length {runs}: rho_wp (all three measures) "
                     f"{d.rho_wp_all3_mean.min():.3f} to {d.rho_wp_all3_mean.max():.3f} over the three goal-only "
                     f"labellers (calibrated {d.calibrated_all3_mean.min():.3f} to {d.calibrated_all3_mean.max():.3f}); "
                     f"cosine cells {d.rho_wp_headline_mean.min():.3f} to {d.rho_wp_headline_mean.max():.3f}.")
    inv = [r for r in S.get("inversion", []) if r["runs"] == "1-4"]
    if inv:
        H.append("Error rate in runs of 1 to 4 at which rho_wp reaches the judges' value: " + ", ".join(
            f"{NAME[r['content']]} {_f(r['eps_for_judges_rho'])}" for r in inv) + "; far pairs reach the judges' far "
            "switch rate at " + ", ".join(f"{NAME[r['content']]} {_f(r['eps_for_judges_far_switch'])}" for r in inv)
            + " (n/a: already above it without errors).")
    a = A[A.runs == "4"]
    if len(a):
        lo = a.loc[a.rho_wp_all3_mean.idxmin()]
        H.append(f"Lowest rho_wp in the grid: {lo.rho_wp_all3_mean:.3f} ({NAME[lo.content]}, error rate {lo.eps:g}, "
                 f"runs of 4), against the judges' {real['rho_wp_all3']:.3f}.")
    for r in S["calibrated"]:
        if r["runs"] == "1" and abs(r["eps"] - 0.02) < 1e-9 and "perm_reject_05" in r:
            H.append(f"Permutation test under the null ({NAME[r['content']]}, independent errors 0.02): rejects in "
                     f"{r['perm_reject_05']:.0%} {_iv(r['perm_reject_05_ci'], 2)} of replicates.")
    for r in S["calibrated"]:
        if r["runs"] == "1" and abs(r["eps"] - 0.02) < 1e-9:
            H.append(f"Calibrated test against the null of {NAME[r['content']]} with independent errors 0.02: p = "
                     f"{r['rho_wp_all3_p_calibrated']:.4f} (judges {r['rho_wp_all3_observed']:.3f} against null mean "
                     f"{r['rho_wp_all3_null_mean']:.3f}, sd {r['rho_wp_all3_null_sd']:.4f}, z = "
                     f"{r['rho_wp_all3_z_vs_null']:.1f}); calibrated effect {r['rho_wp_all3_calibrated_effect']:.3f} "
                     f"{_iv(r['rho_wp_all3_calibrated_effect_ci'])}.")
    for r in S["calibrated"]:
        if r.get("far_matched"):
            H.append(f"Null with error runs of 1 to 4 at the rate that matches the judges' far switching "
                     f"({NAME[r['content']]}, error rate {r['eps']:.4f}): null rho_wp {r['rho_wp_all3_null_mean']:.3f} "
                     f"(sd {r['rho_wp_all3_null_sd']:.4f}) against the judges' {r['rho_wp_all3_observed']:.3f}; "
                     f"calibrated p = {r['rho_wp_all3_p_calibrated']:.4f}; permutation test rejects in "
                     f"{r['perm_reject_05']:.0%} of null replicates.")
    return H
    return H


# --------------------------------------------------------------------------- figure


def draw(S: dict, A: pd.DataFrame, out: Path, figures) -> None:
    import matplotlib.pyplot as plt

    from . import style

    sty = {"sampled": (style.COLORS["red"], "o", "-"), "argmax": (style.COLORS["blue"], "s", "--"),
           "target": (style.COLORS["gray_dark"], "^", ":")}
    order = ["1", "2", "3", "4"]
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.15), layout="constrained")
        gold = A[A.eps == S["eps"]["gold"]]
        ref = S["real"]["rho_wp_all3"]
        ax = axes[0]
        for c in CONTENTS:
            d = gold[(gold.content == c) & gold.runs.isin(order)].set_index("runs").reindex(order)
            col, mk, ls = sty[c]
            ax.plot(np.arange(1, 5), d["rho_wp_all3_mean"].to_numpy(), color=col, marker=mk, ls=ls, ms=4,
                    label=NAME[c])
        ax.set_xticks([1, 2, 3, 4])
        ax.set_xlabel("error run length")
        ax = axes[1]
        for c in CONTENTS:
            d = A[(A.content == c) & (A.runs == "1-4")].sort_values("eps")
            col, mk, ls = sty[c]
            ax.plot(d.eps, d.rho_wp_all3_mean, color=col, marker=mk, ls=ls, ms=3.5, label=NAME[c])
        ax.axvline(S["eps"]["gold"], color=style.COLORS["gray_light"], lw=0.8)
        ax.set_xlabel("error rate (runs of 1 to 4)")
        for ax in axes[:2]:
            ax.axhline(ref, color=style.HERO, lw=0.9, ls="-.")
            ax.axhline(1, **style.REFERENCE_LINE)
            ax.set_ylabel(r"$\rho_{\mathrm{wp}}$, all three")
            ax.set_ylim(0.33, 1.05)
        short = {"sampled": "soft full-state", "argmax": "full-state", "target": "target only"}
        h, _ = axes[1].get_legend_handles_labels()
        # v21: the judges' line is named in the legend, not by text on panel B
        from matplotlib.lines import Line2D
        # in C's empty right half, where no line of A or B runs under it
        axes[2].legend(h + [Line2D([], [], color=style.HERO, lw=0.9, ls="-.")],
                       [short[c] for c in CONTENTS] + ["judges"], frameon=False, loc="center right", fontsize=8,
                       handlelength=1.6, borderaxespad=0.1, labelspacing=0.25)
        ax = axes[2]
        groups = [("independent\n0.02", lambda r: r["runs"] == "1"),
                  ("runs, far\nmatched", lambda r: bool(r.get("far_matched"))),
                  (f"runs\n{S['eps']['gold']:.3f}", lambda r: r["runs"] == "1-4" and not r.get("far_matched"))]
        off = {"sampled": -0.22, "argmax": 0.0, "target": 0.22}
        for g, (_, keep) in enumerate(groups):
            for r in S["calibrated"]:
                if not keep(r) or "perm_reject_05" not in r:
                    continue
                col, mk, _ = sty[r["content"]]
                x = g + off[r["content"]]
                ci = r["perm_reject_05_ci"]
                ax.plot([x, x], ci, color=col, lw=1)
                ax.plot(x, r["perm_reject_05"], marker=mk, color=col, ms=4.5, ls="")
        ax.axhline(0.05, **style.REFERENCE_LINE)
        ax.set_xticks(range(len(groups)), [g for g, _ in groups], fontsize=8)
        ax.set_xlim(-0.5, len(groups) - 0.5)
        # v26 (Dec 20): neutral axis label (was "rejection rate"): share of replicates below the null's 5% quantile
        ax.set_ylabel("below null 5% quantile")
        ax.set_ylim(-0.03, 1.05)
        style.panel_labels(axes, xs=[-0.24, -0.24, -0.24])
    style.save(fig, out / "order_sim")
    style.check(fig, out / "order_sim")
    if figures:
        style.save(fig, Path(figures) / "fig_order_sim", png=False)
    plt.close(fig)


# --------------------------------------------------------------------------- run


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    return o


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, out=DEFAULT_OUT, figures=DEFAULT_FIGURES, *, reps_a: int = 100,
        reps_b: int = 100, n_perm: int = 200, jobs: int = 1, seed: int = 0, n_boot: int = 2000,
        eps_list=None, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    D = cf.load_pilot(labels, steps)
    log("building the real pairs, cells and the goal-only classifiers")
    E = cs.prepare(D["steps"], seed=seed, log=log)
    log(f"real rho_wp {E.real['rho_wp_all3']:.3f} / {E.real['rho_wp_headline']:.3f}; classifier "
        f"{E.classifier['rho_wp_all3']:.3f} / {E.classifier['rho_wp_headline']:.3f}")
    eps_list = eps_list or [*EPS_SMALL, EPS_LOW, EPS_GOLD, EPS_HIGH, EPS_EXPERT, EPS_STRESS]
    svals = {}
    for e in sorted(set(eps_list) | {0.02}):
        for runs, lens in RUNS.items():
            svals[(e, runs)] = start_prob(E.pos, e, lens)
    log("start probabilities: " + ", ".join(f"{k}: {v:.4f}" for k, v in svals.items()))
    # Part A
    tasks = [("A", c, e, runs, r, svals[(e, runs)], 0, seed) for c in CONTENTS for e in eps_list for runs in RUNS
             for r in range(reps_a)]
    log(f"Part A: {len(tasks)} replicates")
    GA = cached_jobs(E, tasks, jobs, out / "runs_grid.csv", log)
    A = summarize_runs(E, GA)
    # Part B: null models with permutations
    nulls = [(c, 0.02, "1") for c in CONTENTS] + [(c, EPS_GOLD, "1-4") for c in CONTENTS]
    inv = inversion(A, E.real["rho_wp_all3"], E.real["far_switch"])
    far_matched = []
    for r in inv:
        if r["runs"] == "1-4" and r["eps_for_judges_far_switch"] is not None:
            e = round(r["eps_for_judges_far_switch"], 4)
            svals[(e, "1-4")] = start_prob(E.pos, e, RUNS["1-4"])
            nulls.append((r["content"], e, "1-4"))
            far_matched.append((r["content"], e))
    tasks = [("B", c, e, runs, r, svals[(e, runs)], n_perm, seed) for c, e, runs in nulls for r in range(reps_b)]
    log(f"Part B: {len(tasks)} replicates with {n_perm} permutations each")
    GB = cached_jobs(E, tasks, jobs, out / "null_grid.csv", log, every=20)
    boot = observed_bootstrap(E, n_boot, seed)
    S = {"seed": seed, "reps_a": reps_a, "reps_b": reps_b, "n_perm": n_perm, "n_boot": n_boot,
         "eps": {"gold": EPS_GOLD, "low": EPS_LOW, "high": EPS_HIGH, "expert": EPS_EXPERT, "stress": EPS_STRESS, "gold_accuracy": GOLD_ACC},
         "start_prob": {f"{k[0]}|{k[1]}": v for k, v in svals.items()},
         "real": E.real, "classifier_control": E.classifier, "target_classifier_control": E.classifier_target,
         "classifier_accuracy": E.classifier_accuracy, "target_accuracy": E.target_accuracy,
         "observed_ci": {k: interval(v) for k, v in boot.items()}}
    # Part B also uses Part A's error-run replicates at the gold rate as null draws (no permutations there)
    S["calibrated"] = calibrated_tests(E, GB, boot, seed)
    for r in S["calibrated"]:
        r["far_matched"] = any(r["content"] == c and abs(r["eps"] - e) < 1e-9 and r["runs"] == "1-4"
                               for c, e in far_matched)
    extra = GA[(GA.eps == EPS_GOLD) & (GA.runs.isin(["4"]))]
    S["calibrated_runs4_from_part_a"] = calibrated_tests(E, extra, boot, seed)
    S["cells"] = A.to_dict("records")
    S["inversion"] = inversion(A, E.real["rho_wp_all3"], E.real["far_switch"])
    S["inputs"] = (f"Inputs: `{labels}`, `{steps}`. {len(E.pos)} consensus-labelled steps of {E.pr.P} pilot proofs, "
                   f"{len(E.pr.lag)} pairs (lag 1-{cf.MAX_LAG}). Part A: {reps_a} replicates per cell, no "
                   f"permutations. Part B: {reps_b} replicates per null model, {n_perm} stratified permutations each. "
                   f"Judges' intervals: {n_boot} bootstrap resamples over proofs. Seed {seed}.")
    S["headline"] = headline(S, A)
    S["notes"] = [
        "The content of every synthetic label is a function of its own goal (or a draw from a distribution that is), "
        "so no synthetic labeller has an order effect in its content; any rho_wp below the content-only value comes "
        "from the error runs (or, for the deterministic labellers, from what the similarity cells fail to match).",
        "The error rate is the share of labelled steps inside an error run; a run's wrong area is held for the whole "
        "run. Real judge errors may be partly independent and partly persistent; these runs put the whole error "
        "budget into runs, an upper end for how much persistence can do at a given rate.",
        "The gold accuracy is measured on whole problems (statements), not on proof steps, so the implied step error "
        "rate is a rough guide; the expert's 0.771 step agreement with the consensus gives the 0.229 sensitivity.",
        "The calibrated test's p-value is bounded below by 1 / (R + 1) with R replicates; the z against the null "
        "distribution gives a scale beyond that.",
        "The calibrated effect's interval combines the proof bootstrap of the judges' ratio with a random null "
        "replicate per bootstrap draw.",
    ]
    S["seconds"] = time.time() - t0
    S = _jsonable(S)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(markdown(S, A))
    A.to_csv(out / "cells.csv", index=False)
    try:
        draw(S, A, out, figures)
    except Exception as e:  # pragma: no cover
        log(f"figure failed: {e!r}")
    for h in S["headline"]:
        log(h)
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES, help="also write fig_order_sim.pdf here ('' to skip)")
    ap.add_argument("--reps-a", type=int, default=100)
    ap.add_argument("--reps-b", type=int, default=100)
    ap.add_argument("--n-perm", type=int, default=200)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--redraw", action="store_true", help="only redraw the figure from --out")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if a.redraw:
        draw(json.loads((out / "summary.json").read_text()), pd.read_csv(out / "cells.csv", dtype={"runs": str}), out,
             a.figures or None)
        return 0
    out.mkdir(parents=True, exist_ok=True)
    logf = open(out / "run.log", "a")

    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    run(a.labels, a.steps, out, a.figures or None, reps_a=a.reps_a, reps_b=a.reps_b, n_perm=a.n_perm, jobs=a.jobs,
        seed=a.seed, n_boot=a.n_boot, log=log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
