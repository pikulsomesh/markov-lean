"""What would the judges' within-proof matched ratio be with no order effect and measured label errors alone?
A sensitivity analysis (partial identification), not a test.

    python -m markov_lean.no_order_null --cache E.pkl --out results/error_persistence --reps 400 --jobs 2

Run after ``python -m markov_lean.error_persistence`` (it reads that run's ``summary.json`` and, with ``--cache``,
the simulation inputs it pickled).  No API call.

**Model.**  Proofs are simulated with no order effect (``tau = 1``): each consensus-labelled step of the real pilot
proofs takes the area that one of ``confound_sim``'s three goal-only labellers gives its goal alone (``sampled``,
``argmax``, ``target``), as in ``order_sim`` and ``error_persistence``.  Label errors are then laid over this
content, each kind at rates *measured* elsewhere in the repository rather than assumed:

* **error share** ``eps``, the share of steps whose label is wrong: for the Claude consensus, one minus the gold
  accuracy of Haiku and Sonnet (0.0965; 0.066 to 0.129, ``order_sim.GOLD_ACC``) and the consensus against the expert
  (``error_persistence`` Part 1); for the Step judge, one minus its gold accuracy
  (``results/gold_by_source/accuracy_by_source.csv``);
* **persistence** ``pi``, the probability that an error run continues to the next labelled step, from the adjacent
  excess measured in ``error_persistence`` Part 1 (its precision-weighted average and the range of the
  comparisons' 95% bounds, on the ``pi`` scale);
* **off-by-one shifts**, the share of labels that belong to the previous or next step, from the switch-timing
  asymmetry of ``label_alignment`` (point estimate, and the largest shares its 95% interval leaves open; consensus
  labels).  A label one step early takes the next labelled step's label, one step late the previous one's, after
  errors (the judge attaches a possibly wrong label to the wrong slot).  The one-goal labels are made one goal per
  request, so they cannot be shifted.

Each *calibration setting* fixes or draws ``(eps, pi, shift)``: ``weakest`` (lowest error share, independent
errors, no shift), ``central`` (point estimates), ``strongest`` (highest error share, highest ``pi``, the largest
open early shift) and ``drawn`` (each replicate draws ``eps`` and ``pi`` uniformly over their measured ranges, a
shift direction with probability 1/2 and its share uniformly up to the open bound); the central setting is also
split into its errors alone and its shift alone.  Weakest and strongest bound
what calibrated errors can do; drawn spreads the calibration uncertainty.

**Output.**  For each goal-only labeller and setting, over replicates: the mean and the 2.5% and 97.5% quantiles of
``rho_wp`` (all three similarity measures), on all pilot proofs and on the pilot proofs of the Step judge's
names-hidden sample (the proofs where its whole-proof and one-goal labels can be compared); where three observed
values fall (the share of replicates at or below each, a position and not a verdict); and the share of the
observed gap below 1 that calibrated errors account for, ``(1 - mean null rho_wp) / (1 - observed)``, with an
interval over the calibration settings (weakest to strongest) and the observed value's 95% interval.  Results are
added to ``--out``'s ``summary.json`` (key ``no_order_null``) and ``REPORT.md`` (Part 3), with
``no_order_null.csv`` (one row per labeller and setting) and ``no_order_null_reps.csv.gz`` (one row per replicate).
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound as cf
from . import confound_sim as cs
from . import error_persistence as ep
from . import order_sim as osim

DEFAULT_OUT = "results/error_persistence"
DEFAULT_ALIGNMENT = "results/robustness/label_alignment/summary.json"
DEFAULT_GOLD = "results/gold_by_source/accuracy_by_source.csv"
DEFAULT_STEP_LABELS = "data/repro/error_persistence/step_one_goal_bare_labels.parquet"
CONTENTS = cs.CONTENTS

# Observed rho_wp (all three measures).  The Claude consensus value is read from error_persistence's summary; the
# Step judge's are the ingest macros of paper/numbers/one-goal-bare.tex (branch claude/ingest-one-goal-bare at
# 3b004c4, final labels of one-goal-bare-labels at dd68b38): resOGBRhoAllBatched and resOGBRhoAllOneGoalBare, with
# their 95% ends.  This is the only place these values are set.
STEP_OBSERVED = {"step_whole": (0.867, 0.809, 0.928), "step_one_goal": (1.017, 0.964, 1.069)}
OBS_NAME = {"claude": "Claude consensus, whole proofs", "step_whole": "Step judge, whole proofs",
            "step_one_goal": "Step judge, one goal per request, names hidden"}
SETTINGS = ("weakest", "central", "strongest", "drawn")
DECOMP = ("errors_only", "shift_only")                     # the central setting split into its two parts
ALL_SETTINGS = ("none",) + SETTINGS + DECOMP
SET_NAME = {"none": "no errors", "weakest": "weakest", "central": "central", "strongest": "strongest",
            "drawn": "drawn", "errors_only": "central, no shift", "shift_only": "central shift only"}
EPS_TABLE = np.round(np.linspace(0.04, 0.20, 9), 3)       # start-probability table for drawn error shares
PI_TABLE = np.round(np.linspace(0.0, 0.20, 9), 3)


# --------------------------------------------------------------------------- calibration


def shift_point(alignment: dict, labels: str = "consensus") -> tuple[float, float]:
    """Point estimate of the share of labels one step early and one step late: the switch-timing asymmetry over its
    slope per unit share moved (``label_alignment``), on the side its sign points to, the other side 0."""
    row = next(r for r in alignment["lag"] if r["labels"] == labels and r["scorer"] == "constants")
    a = row["asym_p1_minus_m1"]["est"]
    b = alignment["bounds"][labels]
    if a >= 0:
        return float(min(a / b["slope_early"], b["early_max"])), 0.0
    return 0.0, float(min(a / b["slope_late"], b["late_max"]))


def calibration(ep_summary: dict, alignment: dict, gold: pd.DataFrame) -> dict:
    """Measured ranges for every kind of error, per observed labelling."""
    ph = ep_summary["pi_hat"]
    ex = ep_summary["measures"]["expert"]
    early, late = shift_point(alignment)
    b = alignment["bounds"]["consensus"]
    shift = {"early_point": early, "late_point": late, "early_max": float(b["early_max"]),
             "late_max": float(b["late_max"])}
    claude_eps = {"central": osim.EPS_GOLD, "lo": min(osim.EPS_LOW, ex["error_share_ci"][0]),
                  "hi": max(osim.EPS_HIGH, ex["error_share_ci"][1]), "gold": osim.EPS_GOLD,
                  "gold_ci": [osim.EPS_LOW, osim.EPS_HIGH], "expert": ex["error_share"],
                  "expert_ci": ex["error_share_ci"]}
    g = gold[(gold.judge == "Step") & (gold.stratum == "all")].iloc[0]
    step_eps = {"central": round(1 - float(g.accuracy), 4), "lo": round(1 - float(g.hi), 4),
                "hi": round(1 - float(g.lo), 4), "gold_n": int(g.n)}
    pi = {"central": ph["pi_pooled"], "lo": 0.0, "hi": ph["pi_hi"], "excess_pooled": ph["pooled"],
          "excess_hi": ph["hi"]}
    return {"claude": {"eps": claude_eps, "pi": pi, "shift": shift},
            "step_whole": {"eps": step_eps, "pi": pi, "shift": shift},
            "step_one_goal": {"eps": step_eps, "pi": pi, "shift": {k: 0.0 for k in shift}}}


def fixed_setting(cal: dict, name: str) -> dict:
    """``eps, pi, early, late`` of a fixed calibration setting."""
    e, p, s = cal["eps"], cal["pi"], cal["shift"]
    if name == "weakest":
        return {"eps": e["lo"], "pi": 0.0, "early": 0.0, "late": 0.0}
    if name == "central":
        return {"eps": e["central"], "pi": p["central"], "early": s["early_point"], "late": s["late_point"]}
    if name == "strongest":
        return {"eps": e["hi"], "pi": p["hi"], "early": s["early_max"], "late": 0.0}
    if name == "errors_only":
        return {"eps": e["central"], "pi": p["central"], "early": 0.0, "late": 0.0}
    if name == "shift_only":
        return {"eps": 0.0, "pi": 0.0, "early": s["early_point"], "late": s["late_point"]}
    raise ValueError(name)


def draw_setting(cal: dict, rng: np.random.Generator) -> dict:
    """One draw over the measured ranges: ``eps`` and ``pi`` uniform, a shift direction w.p. 1/2, its share
    uniform up to the largest open share in that direction."""
    e, p, s = cal["eps"], cal["pi"], cal["shift"]
    eps = float(rng.uniform(e["lo"], e["hi"]))
    pi = float(rng.uniform(p["lo"], p["hi"]))
    early = late = 0.0
    if rng.random() < 0.5:
        early = float(rng.uniform(0, s["early_max"]))
    else:
        late = float(rng.uniform(0, s["late_max"]))
    return {"eps": eps, "pi": pi, "early": early, "late": late}


def start_table(pos: np.ndarray, eps_grid=EPS_TABLE, pi_grid=PI_TABLE) -> np.ndarray:
    """Run start probability ``s`` on an (eps, pi) grid, for interpolation of drawn settings."""
    return np.array([[osim.start_prob(pos, e, ep.length_pool(p, 20_000)) for p in pi_grid] for e in eps_grid])


def interp_start(table: np.ndarray, eps: float, pi: float, eps_grid=EPS_TABLE, pi_grid=PI_TABLE) -> float:
    """Bilinear interpolation of ``start_table`` (clamped to the grid)."""
    e = float(np.clip(eps, eps_grid[0], eps_grid[-1]))
    p = float(np.clip(pi, pi_grid[0], pi_grid[-1]))
    i = min(int(np.searchsorted(eps_grid, e, side="right")) - 1, len(eps_grid) - 2)
    j = min(int(np.searchsorted(pi_grid, p, side="right")) - 1, len(pi_grid) - 2)
    fe = (e - eps_grid[i]) / (eps_grid[i + 1] - eps_grid[i])
    fp = (p - pi_grid[j]) / (pi_grid[j + 1] - pi_grid[j])
    t = table
    return float((1 - fe) * (1 - fp) * t[i, j] + fe * (1 - fp) * t[i + 1, j] + (1 - fe) * fp * t[i, j + 1]
                 + fe * fp * t[i + 1, j + 1])


# --------------------------------------------------------------------------- the replicate


def shift_labels(x: np.ndarray, pos: np.ndarray, early: float, late: float, rng: np.random.Generator) -> np.ndarray:
    """Off-by-one labels: with probability ``early`` a step takes the next labelled step's label (if the proof has
    one), with probability ``late`` the previous step's (if any).  Positions are contiguous per proof with ``pos``
    the position within the proof; labels are read from ``x`` before any shift."""
    N = len(x)
    if N == 0 or (early <= 0 and late <= 0):
        return x.copy()
    has_next = np.r_[pos[1:] == pos[:-1] + 1, False]
    has_prev = pos > 0
    u = rng.random(N)
    y = x.copy()
    e = has_next & (u < early)
    lt = has_prev & (u >= early) & (u < early + late)
    idx = np.flatnonzero(e)
    y[idx] = x[idx + 1]
    idx = np.flatnonzero(lt)
    y[idx] = x[idx - 1]
    return y


def rho_parts(E, y: np.ndarray, keep: np.ndarray | None) -> dict:
    """``rho_wp`` (all three measures) and the far switch rate on all pairs and on pairs with ``keep``."""
    pr = E.pr
    sw = (y[pr.I] != y[pr.J]).astype(np.int8)
    cell = E.cells["all3"]
    out = {"rho_all": cf.matched_ratio(sw, pr.lag, cell, pr.proof, pr.P)["ratio_wp"],
           "far_all": float(sw[pr.lag >= cf.FAR_MIN].mean())}
    if keep is not None:
        out["rho_step"] = cf.matched_ratio(sw, pr.lag, cell, pr.proof, pr.P, keep=keep)["ratio_wp"]
        f = keep & (pr.lag >= cf.FAR_MIN)
        out["far_step"] = float(sw[f].mean()) if f.any() else float("nan")
    return out


def replicate(E, content: str, par: dict, s: float, seed: int, keep: np.ndarray | None) -> dict:
    """One replicate: goal-only content with no order effect, error runs, then off-by-one shifts."""
    rng = np.random.default_rng([seed, 1])
    X, c = ep.simulate(E, content, (0.0,), par["eps"], par["pi"], s, seed)
    y = shift_labels(X[0], E.pos, par["early"], par["late"], rng)
    return {**rho_parts(E, y, keep), "departure_share": float((y != c).mean()),
            "error_share_realised": float((X[0] != c).mean())}


_E, _KEEP, _TABLE, _CAL = None, None, None, None


def _job(args):
    group, setting, content, rep, seed = args
    sd = int(np.random.SeedSequence([seed, list(OBS_NAME).index(group) if group in OBS_NAME else 9,
                                     ALL_SETTINGS.index(setting), CONTENTS.index(content),
                                     rep]).generate_state(1)[0])
    if setting == "none":
        par = {"eps": 0.0, "pi": 0.0, "early": 0.0, "late": 0.0}
    elif setting == "drawn":
        par = draw_setting(_CAL[group], np.random.default_rng([sd, 2]))
    else:
        par = fixed_setting(_CAL[group], setting)
    s = interp_start(_TABLE, par["eps"], par["pi"]) if par["eps"] > 0 else 0.0
    r = replicate(_E, content, par, s, sd, _KEEP)
    return {"group": group, "setting": setting, "content": content, "rep": rep, **par, "s": s, **r}


def tasks_for(reps: int, seed: int, groups=tuple(OBS_NAME)) -> list[tuple]:
    t = [("none", "none", c, r, seed) for c in CONTENTS for r in range(1 if c in cs.DETERMINISTIC else reps)]
    t += [(g, s, c, r, seed) for g in groups for s in SETTINGS for c in CONTENTS for r in range(reps)]
    t += [(g, s, c, r, seed) for g in groups if g != "step_one_goal" for s in DECOMP for c in CONTENTS
          for r in range(reps)]
    return t


def run_null(E, cal: dict, keep: np.ndarray, tasks, jobs: int, table: np.ndarray, log=print) -> pd.DataFrame:
    global _E, _KEEP, _TABLE, _CAL
    _E, _KEEP, _TABLE, _CAL = E, keep, table, cal
    rows, t0 = [], time.time()
    if jobs > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(jobs) as pool:
            for k, r in enumerate(pool.imap_unordered(_job, tasks, chunksize=8), 1):
                rows.append(r)
                if k % 500 == 0 or k == len(tasks):
                    log(f"  {k}/{len(tasks)} replicates ({time.time() - t0:.0f}s)")
    else:
        for k, t in enumerate(tasks, 1):
            rows.append(_job(t))
            if k % 500 == 0 or k == len(tasks):
                log(f"  {k}/{len(tasks)} replicates ({time.time() - t0:.0f}s)")
    return pd.DataFrame(rows).sort_values(["group", "setting", "content", "rep"]).reset_index(drop=True)


# --------------------------------------------------------------------------- summaries


def cell_summary(R: pd.DataFrame) -> pd.DataFrame:
    """Mean, Monte Carlo standard error, and 2.5% / 97.5% quantiles of rho_wp per group, setting and labeller."""
    rows = []
    for (g, s, c), d in R.groupby(["group", "setting", "content"], sort=False):
        row = {"group": g, "setting": s, "content": c, "reps": len(d)}
        for k in ("rho_all", "rho_step"):
            v = d[k].to_numpy(float)
            v = v[np.isfinite(v)]
            row[f"{k}_mean"] = float(v.mean())
            row[f"{k}_mcse"] = float(v.std(ddof=1) / np.sqrt(len(v))) if len(v) > 1 else 0.0
            row[f"{k}_q025"], row[f"{k}_q975"] = (float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975)))
        for k in ("far_all", "far_step", "departure_share", "eps", "pi", "early", "late"):
            row[k] = float(d[k].mean())
        rows.append(row)
    return pd.DataFrame(rows)


def position(null: np.ndarray, obs: float) -> float:
    """Share of null replicates at or below the observed value (its position in the null distribution)."""
    v = np.asarray(null, float)
    v = v[np.isfinite(v)]
    return float((v <= obs).mean()) if len(v) else float("nan")


def gap_share(null_mean: float, obs: float) -> float:
    """Share of the observed gap below 1 that a null mean accounts for; NaN when the observed value is not below 1."""
    return float((1 - null_mean) / (1 - obs)) if obs < 1 else float("nan")


def errors_share(null_mean: float, no_errors: float, obs: float) -> float:
    """The part of the gap share due to the errors alone: the drop from the no-error content's rho_wp to the null
    mean, over the observed gap."""
    return float((no_errors - null_mean) / (1 - obs)) if obs < 1 else float("nan")


def share_interval(m_weak: float, m_strong: float, obs_lo: float, obs_hi: float) -> list[float]:
    """Partial-identification interval of the gap share: the weakest setting at the observed value's lower 95% end
    (largest gap) to the strongest at its upper end (smallest gap); NaN where that end is not below 1."""
    return [gap_share(m_weak, obs_lo), gap_share(m_strong, obs_hi)]


def observed(ep_summary: dict) -> dict:
    return {"claude": (ep_summary["real_rho"], *ep_summary["real_rho_ci"]), **STEP_OBSERVED}


def placements(R: pd.DataFrame, C: pd.DataFrame, obs: dict) -> list[dict]:
    """Per observed value, labeller and setting: its position in the null and the share of its gap explained."""
    out = []
    for g, (o, lo, hi) in obs.items():
        col = "rho_all" if g == "claude" else "rho_step"
        for c in CONTENTS:
            cc = C[(C.group == g) & (C.content == c)].set_index("setting")
            none = C[(C.group == "none") & (C.content == c)].iloc[0][f"{col}_mean"]
            for s in SETTINGS + DECOMP:
                if s not in cc.index:
                    continue
                d = R[(R.group == g) & (R.setting == s) & (R.content == c)]
                m = float(cc.loc[s, f"{col}_mean"])
                out.append({"observed": g, "content": c, "setting": s, "obs": o, "obs_lo": lo, "obs_hi": hi,
                            "null_mean": m, "null_q025": float(cc.loc[s, f"{col}_q025"]),
                            "null_q975": float(cc.loc[s, f"{col}_q975"]), "null_no_errors": float(none),
                            "position": position(d[col], o), "position_lo": position(d[col], lo),
                            "position_hi": position(d[col], hi), "gap_share": gap_share(m, o),
                            "gap_share_ci": [gap_share(m, lo), gap_share(m, hi)],
                            "errors_share": errors_share(m, none, o),
                            "errors_share_ci": [errors_share(m, none, lo), errors_share(m, none, hi)]})
            mw = float(cc.loc["weakest", f"{col}_mean"])
            ms = float(cc.loc["strongest", f"{col}_mean"])
            out.append({"observed": g, "content": c, "setting": "bounds", "obs": o, "obs_lo": lo, "obs_hi": hi,
                        "null_mean": float("nan"),
                        "null_q025": float(cc.loc[["weakest", "central", "strongest", "drawn"], f"{col}_q025"].min()),
                        "null_q975": float(cc.loc[["weakest", "central", "strongest", "drawn"], f"{col}_q975"].max()),
                        "null_no_errors": float(none), "position": float("nan"),
                        "gap_share": gap_share(float(cc.loc["central", f"{col}_mean"]), o),
                        "gap_share_ci": share_interval(mw, ms, lo, hi),
                        "errors_share": errors_share(float(cc.loc["central", f"{col}_mean"]), none, o),
                        "errors_share_ci": [errors_share(mw, none, lo), errors_share(ms, none, hi)]})
    return out


def envelope(P: list[dict]) -> dict:
    """Per observed value, over labellers and settings: the range of null rho_wp (lowest 2.5% to highest 97.5%
    quantile) and of the gap share (lowest to highest end of the bounds intervals)."""
    out = {}
    for g in OBS_NAME:
        b = [r for r in P if r["observed"] == g and r["setting"] == "bounds"]
        f = [r for r in P if r["observed"] == g and r["setting"] in SETTINGS]
        dr = [r["position"] for r in f if r["setting"] == "drawn"]
        sh = np.array([v for r in b for v in r["gap_share_ci"]], float)
        cen = np.array([r["gap_share"] for r in f if r["setting"] == "central"], float)
        cen_e = np.array([r["errors_share"] for r in f if r["setting"] == "central"], float)
        ebs = np.array([v for r in b for v in r["errors_share_ci"]], float)
        out[g] = {"rho_lo": float(min(r["null_q025"] for r in b)), "rho_hi": float(max(r["null_q975"] for r in b)),
                  "mean_lo": float(min(r["null_mean"] for r in f)), "mean_hi": float(max(r["null_mean"] for r in f)),
                  "share_lo": float(np.nanmin(sh)) if np.isfinite(sh).any() else float("nan"),
                  "share_hi": float(np.nanmax(sh)) if np.isfinite(sh).any() else float("nan"),
                  "share_central_lo": float(np.nanmin(cen)) if np.isfinite(cen).any() else float("nan"),
                  "share_central_hi": float(np.nanmax(cen)) if np.isfinite(cen).any() else float("nan"),
                  "position_drawn": [float(min(dr)), float(max(dr))],
                  "errors_central_lo": float(np.nanmin(cen_e)) if np.isfinite(cen_e).any() else float("nan"),
                  "errors_central_hi": float(np.nanmax(cen_e)) if np.isfinite(cen_e).any() else float("nan"),
                  "errors_lo": float(np.nanmin(ebs)) if np.isfinite(ebs).any() else float("nan"),
                  "errors_hi": float(np.nanmax(ebs)) if np.isfinite(ebs).any() else float("nan"),
                  "obs": b[0]["obs"], "obs_ci": [b[0]["obs_lo"], b[0]["obs_hi"]]}
    return out


# --------------------------------------------------------------------------- report


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def headline(N: dict) -> list[str]:
    h = []
    for g, e in N["envelope"].items():
        o = e["obs"]
        s = (f"{OBS_NAME[g]}, observed {_f(o)} [{_f(e['obs_ci'][0])}, {_f(e['obs_ci'][1])}]: with no order effect, goal-only content and calibrated errors "
             f"give rho_wp between {_f(e['rho_lo'])} and {_f(e['rho_hi'])} (lowest 2.5% to highest 97.5% quantile "
             f"over labellers and settings; means {_f(e['mean_lo'])} to {_f(e['mean_hi'])})")
        s += (f"; at the drawn setting {_f(e['position_drawn'][0])} to {_f(e['position_drawn'][1])} of replicates "
              "lie at or below the observed value")
        if o < 1:
            s += (f"; content and errors with no order effect account for {_f(e['share_central_lo'], 2)} to "
                  f"{_f(e['share_central_hi'], 2)} of the gap below 1 at the central setting, and "
                  f"{_f(e['share_lo'], 2)} to {_f(e['share_hi'], 2)} over the calibration bounds and the observed 95% "
                  f"interval; the errors' own part (beyond the error-free content) is {_f(e['errors_central_lo'], 2)} "
                  f"to {_f(e['errors_central_hi'], 2)} at the central setting and {_f(e['errors_lo'], 2)} to "
                  f"{_f(e['errors_hi'], 2)} over the bounds.")
        else:
            s += "; the observed value is not below 1, so there is no gap to account for."
        h.append(s)
    return h


def markdown_part3(N: dict) -> list[str]:
    """Part 3 of ``error_persistence``'s REPORT.md."""
    cal = N["calibration"]
    L = ["", "## Part 3: a no-order null with measured label errors (sensitivity analysis)", "",
         "Proofs simulated with no order effect (tau = 1): goal-only content on the consensus-labelled steps of the "
         "real pilot proofs, then error runs (share eps, continuation pi) and off-by-one shifts (a label taking the "
         "next or previous labelled step's label), all at measured rates. This is not a test: it asks how far "
         "calibrated errors alone can move rho_wp below 1. "
         f"{N['reps']} replicates per labeller and setting (one for the deterministic labellers without errors), "
         f"seed {N['seed']}. Step sample: {N['step_proofs']} pilot proofs of the names-hidden comparison.", "",
         "Calibration (measured ranges):", "",
         f"- Claude consensus: error share {_f(cal['claude']['eps']['central'], 4)} (gold, 1 minus the mean of "
         f"Haiku's and Sonnet's accuracy; interval {_f(cal['claude']['eps']['gold_ci'][0])} to "
         f"{_f(cal['claude']['eps']['gold_ci'][1])}), consensus against expert {_f(cal['claude']['eps']['expert'])} "
         f"[{_f(cal['claude']['eps']['expert_ci'][0])}, {_f(cal['claude']['eps']['expert_ci'][1])}]; range used "
         f"{_f(cal['claude']['eps']['lo'])} to {_f(cal['claude']['eps']['hi'])}.",
         f"- Step judge: error share {_f(cal['step_whole']['eps']['central'], 4)} (1 minus its gold accuracy on "
         f"{cal['step_whole']['eps']['gold_n']} problems); range {_f(cal['step_whole']['eps']['lo'])} to "
         f"{_f(cal['step_whole']['eps']['hi'])}. The one-goal names-hidden labels have no gold accuracy of their own; "
         "the same range is used.",
         f"- Persistence pi: {_f(cal['claude']['pi']['central'])} (precision-weighted average excess "
         f"{_f(cal['claude']['pi']['excess_pooled'])}), range 0 to {_f(cal['claude']['pi']['hi'])} (excess up to "
         f"{_f(cal['claude']['pi']['excess_hi'])}), Part 1.",
         f"- Off-by-one shifts (label_alignment, consensus): point estimate {_f(cal['claude']['shift']['early_point'])} "
         f"early and {_f(cal['claude']['shift']['late_point'])} late; open up to "
         f"{_f(cal['claude']['shift']['early_max'])} early or {_f(cal['claude']['shift']['late_max'])} late. Used for "
         "the Step judge's whole-proof labels too (not measured for it); none for one-goal labels.", "",
         "Settings: weakest = lowest error share, pi 0, no shift; central = point estimates; strongest = highest "
         "error share, highest pi, largest open early shift; drawn = eps and pi uniform over their ranges, a shift "
         "direction with probability 1/2 and its share uniform up to the open bound, drawn anew for each replicate. "
         "The central setting is also split into its errors alone (no shift) and its shift alone (no errors). In the "
         "placement table a gap share above 1 means the setting puts rho_wp below the observed value.", "",
         "| null for | labeller | setting | eps | pi | shift early / late | rho_wp mean | 2.5% | 97.5% | far switch |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    C = pd.DataFrame(N["cells"])
    for g, col in (("none", "rho_all"), ("none", "rho_step"), ("claude", "rho_all"), ("step_whole", "rho_step"),
                   ("step_one_goal", "rho_step")):
        fcol = "far_all" if col == "rho_all" else "far_step"
        who = OBS_NAME.get(g, "no errors, all pilot proofs" if col == "rho_all" else "no errors, Step sample")
        for c in CONTENTS:
            for s in (("none",) if g == "none" else SETTINGS + DECOMP):
                r = C[(C.group == g) & (C.content == c) & (C.setting == s)]
                if not len(r):
                    continue
                r = r.iloc[0]
                L.append(f"| {who} | {ep.NAME[c]} | {SET_NAME[s]} | "
                         f"{_f(r.eps)} | {_f(r.pi)} | {_f(r.early)} / {_f(r.late)} | {_f(r[col + '_mean'])} | "
                         f"{_f(r[col + '_q025'])} | {_f(r[col + '_q975'])} | {_f(r[fcol])} |")
    L += ["", "Means are means of replicates (drawn: of the drawn parameters too). The no-errors row's 'far switch' "
          f"can be compared with the judges' {_f(N['real_far'])}: errors on top of the goal-only content raise far "
          "switching above the judges' rate, so measured error shares partly count again what the goal-only "
          "labellers already get wrong.", "",
          "Where the observed values fall (position = share of null replicates at or below the observed value; gap "
          "share = (1 - null mean) / (1 - observed), the share of the gap below 1 that no-order labels reach; errors' "
          "part = (no-error null mean - null mean) / (1 - observed), the part of it due to the errors beyond the "
          "error-free goal-only content; intervals from the observed value's 95% interval; bounds row: weakest "
          "setting at the observed lower end to strongest at the upper end; n/a where the observed value or that "
          "end is not below 1):", "",
          "| observed | labeller | setting | null mean | null 2.5% to 97.5% | position | gap share | errors' part |",
          "|---|---|---|---|---|---|---|---|"]
    for r in N["placements"]:
        gs = r["gap_share_ci"]
        L.append(f"| {OBS_NAME[r['observed']]} {_f(r['obs'])} | {ep.NAME[r['content']]} | {r['setting']} | "
                 f"{_f(r['null_mean'])} | {_f(r['null_q025'])} to {_f(r['null_q975'])} | {_f(r['position'], 3)} | "
                 f"{_f(r['gap_share'], 2)} [{_f(gs[0], 2)}, {_f(gs[1], 2)}] | "
                 f"{_f(r['errors_share'], 2)} [{_f(r['errors_share_ci'][0], 2)}, {_f(r['errors_share_ci'][1], 2)}] |")
    L += ["", "Summary:", ""] + [f"- {h}" for h in N["headline"]]
    L += ["", "Notes:", ""] + [f"- {n}" for n in N["notes"]]
    return L


def draw(N: dict, R: pd.DataFrame, out: Path, figures) -> None:
    import matplotlib.pyplot as plt

    from . import style

    sty = {"sampled": (style.COLORS["red"], "o"), "argmax": (style.COLORS["blue"], "s"),
           "target": (style.COLORS["gray_dark"], "^")}
    obs = {g: N["envelope"][g] for g in OBS_NAME}
    short = {"claude": "Claude consensus", "step_whole": "Step, whole proofs", "step_one_goal": "Step, one goal"}
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.45), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.0, 1.0, 0.9]})
        for ax, groups in ((axes[0], ("claude",)), (axes[1], ("step_whole", "step_one_goal"))):
            col = "rho_all" if groups == ("claude",) else "rho_step"
            g = groups[0]
            y = 0
            ticks, labels = [], []
            for s in SETTINGS[::-1]:
                for k, c in enumerate(CONTENTS):
                    yy = y + (k - 1) * 0.22
                    d = R[(R.group == g) & (R.setting == s) & (R.content == c)][col].to_numpy(float)
                    lo, hi = np.quantile(d, [0.025, 0.975])
                    color, m = sty[c]
                    ax.plot([lo, hi], [yy, yy], color=color, lw=1.2)
                    ax.plot(d.mean(), yy, marker=m, color=color, ms=3.5, ls="",
                            label=ep.NAME[c] if (s == SETTINGS[-1] and ax is axes[0]) else None)
                ticks.append(y)
                labels.append(SET_NAME[s])
                y += 1
            if g != "claude":
                # one-goal labels have no shifts: its own null, drawn setting only, below
                d1 = [R[(R.group == "step_one_goal") & (R.setting == "drawn") & (R.content == c)][col].to_numpy(float)
                      for c in CONTENTS]
                for k, (c, d) in enumerate(zip(CONTENTS, d1)):
                    yy = y + (k - 1) * 0.22
                    lo, hi = np.quantile(d, [0.025, 0.975])
                    color, m = sty[c]
                    ax.plot([lo, hi], [yy, yy], color=color, lw=1.2, ls=(0, (2, 1)))
                    ax.plot(d.mean(), yy, marker=m, color=color, ms=3.5, ls="", mfc="white")
                ticks.append(y)
                labels.append("drawn,\nno shift")
                y += 1
            for gg in groups:
                e = obs[gg]
                ax.axvspan(e["obs_ci"][0], e["obs_ci"][1], color=style.COLORS["gray_bg"], zorder=0)
                ax.axvline(e["obs"], color=style.COLORS["gray_dark"], lw=0.9, ls="--")
                ha = {"claude": "left", "step_whole": "right", "step_one_goal": "left"}[gg]
                dx = {"center": 0.0, "right": -0.006, "left": 0.006}[ha]
                ax.text(e["obs"] + dx, y - 0.35, f"{short[gg]}\n{e['obs']:.3f}", fontsize=6.5, ha=ha, va="bottom",
                        color=style.COLORS["gray_dark"])
            ax.axvline(1, **style.REFERENCE_LINE)
            ax.set_yticks(ticks, labels, fontsize=7.5)
            ax.set_ylim(-0.6, y + 0.55)
            ax.set_xlabel(r"$\rho_{\mathrm{wp}}$ with no order effect")
        ax = axes[2]
        P = pd.DataFrame(N["placements"])
        XMIN, XMAX = -0.2, 1.6
        yy = 0
        ticks, labels = [], []
        for g in ("claude", "step_whole"):
            for k, c in enumerate(CONTENTS):
                b = P[(P.observed == g) & (P.content == c) & (P.setting == "bounds")].iloc[0]
                cen = P[(P.observed == g) & (P.content == c) & (P.setting == "central")].iloc[0]
                y = yy + (k - 1) * 0.22
                color, m = sty[c]
                lo, hi = b.gap_share_ci
                ax.plot([max(lo, XMIN), min(hi, XMAX)], [y, y], color=color, lw=1.2)
                if hi > XMAX:
                    ax.plot(XMAX, y, marker=">", color=color, ms=3, ls="")
                if lo < XMIN:
                    ax.plot(XMIN, y, marker="<", color=color, ms=3, ls="")
                ax.plot(cen.gap_share, y, marker=m, color=color, ms=3.5, ls="")
            ticks.append(yy)
            labels.append(short[g])
            yy += 1
        ax.axvline(0, **style.REFERENCE_LINE)
        ax.axvline(1, color=style.COLORS["gray"], lw=0.8, ls=":")
        ax.set_yticks(ticks, labels, fontsize=7.5)
        ax.set_ylim(-1.75, yy - 0.4)
        h, lab = axes[0].get_legend_handles_labels()
        ax.legend(h, lab, frameon=False, fontsize=7, loc="lower right", handlelength=1.2, borderaxespad=0.1,
                  labelspacing=0.2)
        ax.set_xlim(XMIN - 0.05, XMAX + 0.05)
        ax.set_xlabel("share of the gap below 1")
        style.panel_labels(axes, xs=[-0.42, -0.42, -0.62])
    style.save(fig, out / "no_order_null")
    style.check(fig, out / "no_order_null")
    if figures:
        style.save(fig, Path(figures) / "fig_no_order_null", png=False)
    plt.close(fig)


# --------------------------------------------------------------------------- run


def step_proofs(path: str | Path) -> set:
    """Pilot proofs of the Step names-hidden comparison: two or more steps labelled in both conditions."""
    d = pd.read_parquet(path)
    d = d[pd.to_numeric(d.step) >= 0]
    j = d.judge.astype(str)
    a = d[j.str.endswith("#batched")][["proof_id", "step"]].drop_duplicates()
    b = d[j.str.endswith("#one_goal_bare")][["proof_id", "step"]].drop_duplicates()
    m = a.merge(b, on=["proof_id", "step"])
    n = m.groupby("proof_id").size()
    return set(n[n >= 2].index.astype(str))


def step_keep(E, proofs: set) -> np.ndarray:
    """Pairs of ``E`` whose proof is in ``proofs``."""
    inside = np.isin(np.asarray(E.pr.proof_ids).astype(str), list(proofs))
    return inside[E.pr.proof]


def run(out=DEFAULT_OUT, cache: str | None = None, alignment=DEFAULT_ALIGNMENT, gold=DEFAULT_GOLD,
        step_labels=DEFAULT_STEP_LABELS, figures=ep.DEFAULT_FIGURES, *, reps: int = 400, jobs: int = 1,
        seed: int = 0, from_reps: bool = False, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    S = json.loads((out / "summary.json").read_text())
    if cache and Path(cache).exists():
        E = pickle.loads(Path(cache).read_bytes())
        log(f"simulation inputs from {cache}")
    else:
        log("the real pairs, cells and goal-only classifiers")
        D = cf.load_pilot(ep.DEFAULT_LABELS, ep.DEFAULT_STEPS)
        E = cs.prepare(D["steps"], seed=seed, log=log)
    cal = calibration(S, json.loads(Path(alignment).read_text()), pd.read_csv(gold))
    proofs = step_proofs(step_labels)
    keep = step_keep(E, proofs)
    n_step = int(len(np.unique(E.pr.proof[keep])))
    log(f"Step sample: {len(proofs)} proofs with two or more steps in both conditions, {n_step} among the "
        f"simulated pilot proofs ({int(keep.sum())} pairs)")
    table = None
    if not from_reps:
        log("start-probability table")
        table = start_table(E.pos)
    if from_reps:
        R = pd.read_csv(out / "no_order_null_reps.csv.gz")
        reps = int(R.rep.max()) + 1
        log(f"{len(R)} replicates read from {out / 'no_order_null_reps.csv.gz'}")
    else:
        tasks = tasks_for(reps, seed)
        log(f"{len(tasks)} replicates")
        R = run_null(E, cal, keep, tasks, jobs, table, log)
        R.to_csv(out / "no_order_null_reps.csv.gz", index=False)
    C = cell_summary(R)
    C.to_csv(out / "no_order_null.csv", index=False)
    obs = observed(S)
    P = placements(R, C, obs)
    N = {"reps": reps, "seed": seed, "step_proofs": n_step, "step_pairs": int(keep.sum()),
         "real_far": S["real_far"], "calibration": cal, "observed": {k: list(v) for k, v in obs.items()},
         "cells": C.to_dict("records"), "placements": P, "envelope": envelope(P)}
    N["headline"] = headline(N)
    N["notes"] = [
        "A sensitivity analysis: the weakest and strongest settings bound what errors at the measured rates can do "
        "to rho_wp with no order effect; the share of replicates at or below an observed value places it in that "
        "distribution and is not used as a verdict.",
        "The Step judge's values are measured on its own labelled steps of the names-hidden sample; the null for "
        "them is computed on the consensus-labelled steps of the same pilot proofs, so the spread is close to, but "
        "not exactly, that of the observed sample.",
        "Off-by-one shifts are applied between neighbouring consensus-labelled steps, while label_alignment measured "
        "them between neighbouring shown steps; where a step without a consensus label lies between, a shift here "
        "copies from two shown steps away.",
        "The goal-only labellers' content already differs from the judges' labels (the far-switch column); errors "
        "on top add to it, so the measured error shares may count some disagreement twice. This makes the null's "
        "errors, if anything, larger than the judges'.",
        "The one-goal labels are made without the neighbouring goals, so error runs (pi above 0) are generous for "
        "them; the weakest setting (pi 0, no shift) is the closest to how they are made.",
        "Drawn settings use start probabilities interpolated on a grid of error shares 0.04 to 0.20 and pi 0 to "
        "0.20; the realised share of labels in error is in no_order_null_reps.csv.gz.",
    ]
    N["seconds"] = time.time() - t0
    S["no_order_null"] = ep._jsonable(N)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(ep.markdown(S))
    try:
        draw(S["no_order_null"], R, out, figures)
    except Exception as e:  # pragma: no cover
        log(f"figure failed: {e!r}")
    for h in N["headline"]:
        log(h)
    return N


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--cache", default=None, help="pickle of the simulation inputs (from error_persistence --cache)")
    ap.add_argument("--alignment", default=DEFAULT_ALIGNMENT)
    ap.add_argument("--gold", default=DEFAULT_GOLD)
    ap.add_argument("--step-labels", default=DEFAULT_STEP_LABELS)
    ap.add_argument("--figures", default=ep.DEFAULT_FIGURES)
    ap.add_argument("--reps", type=int, default=400)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--from-reps", action="store_true",
                    help="summarise the replicates already in --out instead of simulating them again")
    a = ap.parse_args(argv)
    out = Path(a.out)
    logf = open(out / "no_order_null.log", "a" if a.from_reps else "w")

    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    run(a.out, a.cache, a.alignment, a.gold, a.step_labels, a.figures, reps=a.reps, jobs=a.jobs, seed=a.seed,
        from_reps=a.from_reps, log=log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
