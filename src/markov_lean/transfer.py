"""Cross-project transfer: how well do Mathlib's area transitions predict the next area in research projects?

    python -m markov_lean.transfer \\
        --mathlib-labels results/pilot3/judge/labels.parquet --mathlib-steps results/pilot3/judge/sample_steps.parquet \\
        --cases-root <case-labels checkout>/results --nim-root <case-labels checkout> \\
        --out results/rebuild/transfer

No API call, no paid model, CPU only, about a minute.  It reads the existing labels through
:func:`markov_lean.transition_structure.build_corpora` (Mathlib from the ``mac-results`` branch, the research
projects from the ``case-labels`` branch; see ``scripts/ingest.sh`` for the folder layout).

Terms.

* An *area* is the two-digit code of the Mathematics Subject Classification (MSC 2020) that a judge gives a proof
  step's goal; the *consensus* label is the code when the two Claude judges (Haiku 5.5 and Sonnet 5.5) agree.
  A proof's *labelled sequence* is its consensus areas in step order.  A *move* is a pair of consecutive labelled
  steps; a *switch* is a move between two different areas.
* P[a, b] is the share of moves out of area a that go to b (stays on the diagonal).  Q drops the diagonal and
  renormalises each row: Q[a, b] is where a proof goes when it leaves a.
* *Smoothing*: every model adds ``alpha`` (main run: 1, add-one or Laplace smoothing) to every cell over the full
  list of the 63 MSC 2020 two-digit codes before normalising (off-diagonal cells only for Q), so an area that a
  training corpus never shows still gets a small probability.  ``alpha`` = 0.1 is a sensitivity run.

Analyses.

(a) *Prediction.*  Mathlib's P and Q (all consensus-labelled Mathlib proofs) predict the next area of each research
    project's proofs of 8 or more tactics: for all moves, the next area (log loss in bits per move, top-1 and
    top-3 accuracy); for switches only, the destination given that the proof leaves its area (log loss over the 62
    other areas, top-1, top-3).  Comparisons: (i) *leave one project out* (LOPO): P and Q estimated from the five other
    research projects (8+ tactics), human- and AI-written alike, never from the project scored; (ii) *destination
    frequency*: each area's share of arrivals in Mathlib (of all moves for the all-moves task; of switches, with the
    current area removed and the rest renormalised, for the switch task); (iii) uniform over the 63 areas (62 for
    switches).  Top-k counts ties in random order, in expectation.  Per project and pooled over the human-written
    (PNT+, Carleson, sphere packing, PFR) and AI-written (Navier-Stokes, Euler) projects.
(b) *Potentials.*  The Hodge potentials of :func:`markov_lean.transition_structure.hodge_potential` on each corpus's
    core areas (0.5% or more of its labelled steps; non-core steps dropped; area pairs with 20 or more switches),
    as in ``transition_structure``; Spearman correlation between Mathlib's and each pooled corpus's potentials on
    the areas both give a potential (each project alone as well).
(c) *Deviations.*  For each project and each source area with 20 or more switches out of it both in the project and
    in Mathlib, the Jensen-Shannon divergence (JSD, in bits, 0 to 1) between the project's empirical destination
    distribution and Mathlib's; the *floor* is the mean JSD between two samples of the same sizes drawn from
    Mathlib's distribution itself (200 draws), so JSD minus floor is the part that sampling noise alone does not
    give.  The destination whose share differs most is reported with it.

Intervals: 95% bias-corrected percentile intervals (the bootstrap's 2.5% and 97.5% quantiles shifted by its mean
bias, as in ``transition_structure``) from 1,000 bootstrap resamples of proofs.  Each resample redraws the proofs of
every corpus at once (Mathlib, every project), re-estimates every model from its resampled training proofs and
scores the resampled evaluation proofs, so the intervals carry the uncertainty of the training and the evaluation
data.  Differences between models are paired on the same resamples.

A supplementary run repeats (a) on the StepFun judge's labels of the projects (the only judge whose labels of the
mixed Riemann hypothesis project are in the tables read here; that project has no Claude labels), with Mathlib still
under the Claude consensus: the Mathlib model then also crosses judges, so its gap to LOPO mixes project and judge
differences.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``prediction.csv``, ``differences.csv``, ``potentials.csv``,
``potential_spearman.csv``, ``deviations.csv``, ``absent_areas.csv``.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from . import transition_structure as ts

HUMAN = list(ts.HUMAN)
AI = list(ts.AI)
PROJECTS = HUMAN + AI
STEP_PROJECTS = {"human": ["pnt", "carleson", "sphere_packing"], "AI": ["navier_stokes", "euler"], "mixed": ["rh"]}
MODELS = ("mathlib", "lopo", "marginal", "uniform")
MODEL_NAMES = {"mathlib": "Mathlib", "lopo": "leave one project out", "marginal": "destination frequency (Mathlib)",
               "uniform": "uniform"}
TASKS = ("all", "switch")
METRICS = ("logloss", "top1", "top3")
MIN_SW = 20
NAMES = dict(ts.CORPUS_NAMES, **{"human": "Human-written projects", "AI": "AI-written projects",
                                 "mixed": "Riemann hypothesis (mixed)"})


def codes() -> list[str]:
    from .msc import CODES

    return list(CODES)


# ----------------------------------------------------------------------------- counts and models

def cell_counts(seqs: list, areas: list[str]) -> np.ndarray:
    """Per-proof move counts, proofs x K*K (dense float; a few thousand proofs at most)."""
    enc = ts.encode(seqs, areas)
    K = len(areas)
    return np.asarray(ts.counts(enc, K).trans.todense(), float)


def p_model(N: np.ndarray, alpha: float) -> np.ndarray:
    M = N + alpha
    return M / M.sum(1, keepdims=True)


def q_model(N: np.ndarray, alpha: float) -> np.ndarray:
    K = len(N)
    off = N * (1 - np.eye(K)) + alpha * (1 - np.eye(K))
    return off / off.sum(1, keepdims=True)


def marginal_all(N: np.ndarray, alpha: float) -> np.ndarray:
    m = N.sum(0) + alpha
    return np.tile(m / m.sum(), (len(N), 1))


def marginal_switch(N: np.ndarray, alpha: float) -> np.ndarray:
    K = len(N)
    off = N * (1 - np.eye(K))
    m = off.sum(0) + alpha
    M = np.tile(m, (K, 1)) * (1 - np.eye(K))
    return M / M.sum(1, keepdims=True)


def uniform(K: int, switch: bool) -> np.ndarray:
    if not switch:
        return np.full((K, K), 1.0 / K)
    return (1 - np.eye(K)) / (K - 1)


def cell_scores(M: np.ndarray, switch: bool, ks=(1, 3)) -> dict:
    """Per cell (a, b), flattened to K*K: log loss in bits and the expected top-k hit when the truth is b.

    With g candidates above b in row a and m others tied with it, P(b in top k) = clip((k - g) / (m + 1), 0, 1).
    For switches the current area is not a candidate."""
    K = len(M)
    with np.errstate(divide="ignore"):
        L = -np.log2(M)
    R = M.copy()
    if switch:
        R[np.eye(K, dtype=bool)] = -np.inf
    gt = (R[:, None, :] > R[:, :, None]).sum(2).astype(float)   # [a, b] = # c with R[a, c] > R[a, b]
    eq = (R[:, None, :] == R[:, :, None]).sum(2).astype(float) - 1
    out = {"logloss": L.ravel()}
    for k in ks:
        out[f"top{k}"] = np.clip((k - gt) / (eq + 1), 0, 1).ravel()
    return out


def models_for(N_train: np.ndarray, N_mathlib: np.ndarray, alpha: float, switch: bool) -> dict:
    K = len(N_mathlib)
    if switch:
        return {"mathlib": q_model(N_mathlib, alpha), "lopo": q_model(N_train, alpha),
                "marginal": marginal_switch(N_mathlib, alpha), "uniform": uniform(K, True)}
    return {"mathlib": p_model(N_mathlib, alpha), "lopo": p_model(N_train, alpha),
            "marginal": marginal_all(N_mathlib, alpha), "uniform": uniform(K, False)}


# ----------------------------------------------------------------------------- analysis (a)

class Transfer:
    """Mathlib's model and the baselines scored on each project, with a joint bootstrap over proofs."""

    def __init__(self, mathlib_seqs: list, projects: dict, groups: dict, areas: list[str]):
        self.areas = areas
        self.K = len(areas)
        self.TM = cell_counts(mathlib_seqs, areas)
        self.TP = {p: cell_counts(s, areas) for p, s in projects.items()}
        self.groups = groups          # {group: [projects]}; LOPO trains on all other projects
        self.offmask = (1 - np.eye(self.K)).ravel()

    def _score(self, wM: np.ndarray | None, wP: dict | None, alpha: float) -> dict:
        """{(unit, task, model, metric): value} for one set of proof weights (None = all ones)."""
        cM = self.TM.sum(0) if wM is None else wM @ self.TM
        cP = {p: (T.sum(0) if wP is None else wP[p] @ T) for p, T in self.TP.items()}
        NM = cM.reshape(self.K, self.K)
        sums = {}  # (unit, task, model, metric) -> [numerator, denominator]
        shared = {}
        for task in TASKS:
            sw = task == "switch"
            ms = models_for(NM, NM, alpha, sw)
            shared[task] = {k: cell_scores(v, sw) for k, v in ms.items() if k != "lopo"}
        for p in self.TP:
            Ntr = sum(cP[q] for q in self.TP if q != p).reshape(self.K, self.K)
            for task in TASKS:
                sw = task == "switch"
                c = cP[p] * self.offmask if sw else cP[p]
                n = c.sum()
                lopo = q_model(Ntr, alpha) if sw else p_model(Ntr, alpha)
                for mname in MODELS:
                    cs = cell_scores(lopo, sw) if mname == "lopo" else shared[task][mname]
                    for met in METRICS:
                        num = float(c @ np.where(c > 0, cs[met], 0.0))
                        units = [p] + [g for g, ps in self.groups.items() if p in ps]
                        for u in units:
                            s = sums.setdefault((u, task, mname, met), [0.0, 0.0])
                            s[0] += num
                            s[1] += n
        return {k: (v[0] / v[1] if v[1] > 0 else np.nan) for k, v in sums.items()}

    def run(self, alpha: float, n_boot: int, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
        point = self._score(None, None, alpha)
        rng = np.random.default_rng(seed)
        keys = list(point)
        B = np.full((n_boot, len(keys)), np.nan)
        for b in range(n_boot):
            wM = rng.multinomial(len(self.TM), np.full(len(self.TM), 1 / len(self.TM))).astype(float)
            wP = {p: rng.multinomial(len(T), np.full(len(T), 1 / len(T))).astype(float) for p, T in self.TP.items()}
            r = self._score(wM, wP, alpha)
            B[b] = [r.get(k, np.nan) for k in keys]
        rows = []
        for i, (u, task, m, met) in enumerate(keys):
            lo, hi = ts._basic(point[keys[i]], B[:, i])
            rows.append({"unit": u, "task": task, "model": m, "metric": met, "est": point[keys[i]], "lo": lo,
                         "hi": hi})
        pred = pd.DataFrame(rows)
        # paired differences: Mathlib minus each baseline (log loss: negative = Mathlib better;
        # accuracy: positive = Mathlib better)
        idx = {k: i for i, k in enumerate(keys)}
        drows = []
        for (u, task, m, met) in keys:
            if m != "mathlib":
                continue
            for base in ("lopo", "marginal", "uniform"):
                j, i = idx[(u, task, "mathlib", met)], idx[(u, task, base, met)]
                d = B[:, j] - B[:, i]
                est = point[(u, task, "mathlib", met)] - point[(u, task, base, met)]
                lo, hi = ts._basic(est, d)
                drows.append({"unit": u, "task": task, "baseline": base, "metric": met, "est": est, "lo": lo,
                              "hi": hi})
        return pred, pd.DataFrame(drows)

    def moves(self) -> dict:
        out = {}
        for p, T in self.TP.items():
            c = T.sum(0)
            out[p] = {"proofs": int(len(T)), "moves": int(c.sum()), "switches": int((c * self.offmask).sum())}
        for g, ps in self.groups.items():
            out[g] = {k: int(sum(out[p][k] for p in ps)) for k in ("proofs", "moves", "switches")}
        c = self.TM.sum(0)
        out["mathlib"] = {"proofs": int(len(self.TM)), "moves": int(c.sum()), "switches": int((c * self.offmask).sum())}
        return out


def _q(x) -> list:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return [float(np.quantile(x, 0.025)), float(np.quantile(x, 0.975))] if len(x) else [np.nan, np.nan]


def absent_areas(mathlib_seqs: list, projects: dict) -> tuple[pd.DataFrame, dict]:
    """Project moves whose source or destination area never appears in Mathlib's consensus labels."""
    seen = {a for s in mathlib_seqs for a in s}
    rows, tot = [], {}
    for p, seqs in projects.items():
        mv = [(a, b) for s in seqs for a, b in zip(s, s[1:])]
        bad = [(a, b) for a, b in mv if a not in seen or b not in seen]
        tot[p] = {"moves": len(mv), "moves_with_absent_area": len(bad),
                  "share": len(bad) / max(len(mv), 1),
                  "absent_areas": sorted({x for ab in bad for x in ab if x not in seen})}
        for x, n in Counter(x for ab in bad for x in ab if x not in seen).items():
            rows.append({"project": p, "area": x, "moves_touching": n})
    return pd.DataFrame(rows, columns=["project", "area", "moves_touching"]), tot


# ----------------------------------------------------------------------------- analysis (b)

def core_counts(seqs: list) -> tuple[list[str], np.ndarray]:
    """Core areas (0.5% or more of labelled steps) and per-proof move counts among them, non-core steps dropped,
    as in :func:`markov_lean.transition_structure.structure`."""
    allc = Counter(a for s in seqs for a in s)
    tot = sum(allc.values())
    core = sorted(a for a, v in allc.items() if v / tot >= ts.CORE_SHARE)
    cs = set(core)
    sq = [[a for a in s if a in cs] for s in seqs]
    sq = [s for s in sq if len(s) >= 2]
    return core, cell_counts(sq, core)


def potential_spearman(mathlib_seqs: list, others: dict, n_boot: int, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Spearman correlation of Mathlib's potentials with each corpus's on shared areas (pairs fixed from the full
    data, as in ``transition_structure``), with a joint bootstrap over the proofs of both corpora."""
    cM, TM = core_counts(mathlib_seqs)
    KM = len(cM)
    NM = TM.sum(0).reshape(KM, KM)
    phiM, _, pairsM = ts.hodge_potential(NM)
    rng = np.random.default_rng(seed)
    WM = rng.multinomial(len(TM), np.full(len(TM), 1 / len(TM)), size=n_boot).astype(float)
    phiMb = np.array([ts.hodge_potential((w @ TM).reshape(KM, KM), pairs=pairsM)[0] for w in WM])
    rows, prow = [], []
    for a, v in zip(cM, phiM):
        prow.append({"corpus": "mathlib", "area": a, "phi": v})
    for name, seqs in others.items():
        cO, TO = core_counts(seqs)
        KO = len(cO)
        phiO, _, pairsO = ts.hodge_potential(TO.sum(0).reshape(KO, KO))
        for a, v in zip(cO, phiO):
            prow.append({"corpus": name, "area": a, "phi": v})
        shared = [a for a in cM if a in cO]
        im = [cM.index(a) for a in shared]
        io = [cO.index(a) for a in shared]
        ok = np.isfinite(phiM[im]) & np.isfinite(phiO[io])
        n = int(ok.sum())
        est = _spearman(phiM[im][ok], phiO[io][ok]) if n >= 4 else np.nan
        WO = rng.multinomial(len(TO), np.full(len(TO), 1 / len(TO)), size=n_boot).astype(float)
        bs = []
        for b in range(n_boot):
            po = ts.hodge_potential((WO[b] @ TO).reshape(KO, KO), pairs=pairsO)[0]
            x, y = phiMb[b][im][ok], po[io][ok]
            g = np.isfinite(x) & np.isfinite(y)
            bs.append(_spearman(x[g], y[g]) if g.sum() >= 4 else np.nan)
        lo, hi = np.clip(ts._basic(est, bs), -1, 1) if n >= 4 else (np.nan, np.nan)
        rows.append({"corpus": name, "shared_core_areas": len(shared), "areas_with_both_potentials": n,
                     "spearman": est, "lo": lo, "hi": hi,
                     "areas": " ".join(np.array(shared)[ok])})
    return pd.DataFrame(rows), pd.DataFrame(prow)


def _spearman(x, y) -> float:
    if len(x) < 2:
        return np.nan
    return float(pd.Series(x).corr(pd.Series(y), method="spearman"))


# ----------------------------------------------------------------------------- analysis (c)

def jsd(p: np.ndarray, q: np.ndarray) -> float:
    p = p / p.sum()
    q = q / q.sum()
    m = 0.5 * (p + q)

    def kl(a, b):
        nz = a > 0
        return float((a[nz] * np.log2(a[nz] / b[nz])).sum())

    return 0.5 * kl(p, m) + 0.5 * kl(q, m)


def deviations(mathlib_seqs: list, projects: dict, areas: list[str], n_boot: int, seed: int,
               n_floor: int = 200) -> pd.DataFrame:
    from . import msc

    K = len(areas)
    TM = cell_counts(mathlib_seqs, areas)
    NM = TM.sum(0).reshape(K, K) * (1 - np.eye(K))
    rng = np.random.default_rng(seed)
    WM = rng.multinomial(len(TM), np.full(len(TM), 1 / len(TM)), size=n_boot).astype(float)
    NMb = (WM @ TM).reshape(n_boot, K, K) * (1 - np.eye(K))[None]
    rows = []
    for p, seqs in projects.items():
        T = cell_counts(seqs, areas)
        N = T.sum(0).reshape(K, K) * (1 - np.eye(K))
        W = rng.multinomial(len(T), np.full(len(T), 1 / len(T)), size=n_boot).astype(float)
        Nb = (W @ T).reshape(n_boot, K, K) * (1 - np.eye(K))[None]
        for a in range(K):
            n_p, n_m = N[a].sum(), NM[a].sum()
            if n_p < MIN_SW or n_m < MIN_SW:
                continue
            est = jsd(N[a], NM[a])
            bs = [jsd(Nb[b, a], NMb[b, a]) for b in range(n_boot) if Nb[b, a].sum() > 0 and NMb[b, a].sum() > 0]
            qm = NM[a] / n_m
            fl = np.mean([jsd(rng.multinomial(int(n_p), qm).astype(float), rng.multinomial(int(n_m), qm).astype(float))
                          for _ in range(n_floor)])
            diff = N[a] / n_p - qm
            j = int(np.argmax(np.abs(diff)))
            lo, hi = np.clip(ts._basic(est, bs), 0, 1)
            rows.append({"project": p, "source": areas[a], "source_name": msc.short_title(areas[a], with_code=False),
                         "switches_project": int(n_p), "switches_mathlib": int(n_m), "jsd": est, "lo": lo, "hi": hi,
                         "floor": fl, "excess": est - fl, "top_destination_mathlib": areas[int(np.argmax(qm))],
                         "top_destination_project": areas[int(np.argmax(N[a]))],
                         "largest_gap_destination": areas[j],
                         "largest_gap_share_project": float(N[a, j] / n_p), "largest_gap_share_mathlib": float(qm[j])})
    return pd.DataFrame(rows).sort_values(["project", "excess"], ascending=[True, False]).reset_index(drop=True)


# ----------------------------------------------------------------------------- the run

def corpora(mathlib_labels: str, mathlib_steps: str, cases_root: str, nim_root: str, log=print) -> dict:
    mathlib = {"labels": mathlib_labels, "steps": mathlib_steps}
    return ts.build_corpora(mathlib, cases_root, nim_root, log)


def run(mathlib_labels: str, mathlib_steps: str, cases_root: str, nim_root: str, out: str, *, n_boot: int = 1000,
        seed: int = 0, alpha: float = 1.0, alpha_sens: float = 0.1, command: str = "", log=print) -> dict:
    t0 = time.time()
    outp = Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    corp = corpora(mathlib_labels, mathlib_steps, cases_root, nim_root, log)
    areas = codes()
    m = corp[("mathlib", "Claude consensus")]
    mseqs = m.seqs
    proj = {}
    for p in PROJECTS:
        c = corp.get((p, "Claude consensus"))
        if c is not None:
            proj[p] = c.filter(c.ntac >= 8).seqs
    groups = {"human": [p for p in HUMAN if p in proj], "AI": [p for p in AI if p in proj]}
    log(f"transfer: Mathlib {len(mseqs)} proofs; projects " + ", ".join(f"{p} {len(s)}" for p, s in proj.items()))

    tr = Transfer(mseqs, proj, groups, areas)
    pred, diff = tr.run(alpha, n_boot, seed)
    pred["alpha"], diff["alpha"] = alpha, alpha
    log(f"transfer: (a) done, {time.time() - t0:.0f} s")
    pred_s, diff_s = tr.run(alpha_sens, n_boot, seed)
    pred_s["alpha"], diff_s["alpha"] = alpha_sens, alpha_sens

    # moves whose areas Mathlib never shows: drop them and score again (point estimate and intervals)
    seen = {a for s in mseqs for a in s}
    absent_tab, absent = absent_areas(mseqs, proj)
    proj_seen = {p: [[x for x in s if x in seen] for s in seqs] for p, seqs in proj.items()}
    proj_seen = {p: [s for s in seqs if len(s) >= 2] for p, seqs in proj_seen.items()}
    pred_seen, diff_seen = Transfer(mseqs, proj_seen, groups, areas).run(alpha, n_boot, seed)
    pred_seen["alpha"], diff_seen["alpha"] = alpha, alpha

    # supplementary: StepFun judge labels of the projects (with the mixed RH project)
    step = {}
    for g, ps in STEP_PROJECTS.items():
        for p in ps:
            c = corp.get((p, "Step"))
            if c is not None and (c.ntac >= 8).sum() >= 30:
                step[p] = c.filter(c.ntac >= 8).seqs
    sgroups = {g: [p for p in ps if p in step] for g, ps in STEP_PROJECTS.items() if g != "mixed"}
    if step:
        trs = Transfer(mseqs, step, sgroups, areas)
        pred_st, diff_st = trs.run(alpha, n_boot, seed)
        pred_st["alpha"], diff_st["alpha"] = alpha, alpha
        step_moves = trs.moves()
    else:
        pred_st = diff_st = pd.DataFrame()
        step_moves = {}
    log(f"transfer: supplementary runs done, {time.time() - t0:.0f} s")

    # (b) potentials
    pooled = {"human": [s for p in groups["human"] for s in proj[p]], "AI": [s for p in groups["AI"] for s in proj[p]]}
    sp, phis = potential_spearman(mseqs, dict(pooled, **proj), n_boot, seed)
    # (c) deviations
    dev = deviations(mseqs, dict(proj, **pooled), areas, n_boot, seed)
    log(f"transfer: (b) and (c) done, {time.time() - t0:.0f} s")

    for df, tag in ((pred, "consensus"), (pred_s, "consensus, alpha sensitivity"), (pred_seen, "consensus, Mathlib areas only"),
                    (pred_st, "StepFun judge (supplementary)")):
        if len(df):
            df["run"] = tag
    for df, tag in ((diff, "consensus"), (diff_s, "consensus, alpha sensitivity"), (diff_seen, "consensus, Mathlib areas only"),
                    (diff_st, "StepFun judge (supplementary)")):
        if len(df):
            df["run"] = tag
    P_all = pd.concat([pred, pred_s, pred_seen, pred_st], ignore_index=True)
    D_all = pd.concat([diff, diff_s, diff_seen, diff_st], ignore_index=True)
    P_all.to_csv(outp / "prediction.csv", index=False)
    D_all.to_csv(outp / "differences.csv", index=False)
    sp.to_csv(outp / "potential_spearman.csv", index=False)
    phis.to_csv(outp / "potentials.csv", index=False)
    dev.to_csv(outp / "deviations.csv", index=False)
    absent_tab.to_csv(outp / "absent_areas.csv", index=False)

    summary = {"command": command, "seconds": round(time.time() - t0), "n_boot": n_boot, "seed": seed,
               "alpha": alpha, "alpha_sensitivity": alpha_sens, "areas": len(areas),
               "counts": tr.moves(), "counts_step_supplementary": step_moves,
               "mathlib_areas_seen": len(seen), "absent_from_mathlib": absent,
               "prediction": _nest(pred), "differences": _nest(diff, base="baseline"),
               "prediction_alpha_sensitivity": _nest(pred_s), "differences_alpha_sensitivity": _nest(diff_s, base="baseline"),
               "prediction_mathlib_areas_only": _nest(pred_seen),
               "differences_mathlib_areas_only": _nest(diff_seen, base="baseline"),
               "prediction_step_supplementary": _nest(pred_st) if len(pred_st) else {},
               "differences_step_supplementary": _nest(diff_st, base="baseline") if len(diff_st) else {},
               "potential_spearman": sp.drop(columns="areas").set_index("corpus").to_dict(orient="index"),
               "deviations_top": {p: g.head(3).to_dict(orient="records") for p, g in dev.groupby("project")}}
    (outp / "summary.json").write_text(json.dumps(ts._jsonable(summary), indent=1))
    (outp / "REPORT.md").write_text(render(summary, pred, diff, pred_s, pred_seen, diff_seen, pred_st, diff_st, sp, dev))
    log(f"transfer: wrote {outp}, {time.time() - t0:.0f} s")
    return summary


def _nest(df: pd.DataFrame, base: str = "model") -> dict:
    out: dict = {}
    for r in df.itertuples(index=False):
        d = r._asdict()
        out.setdefault(d["unit"], {}).setdefault(d["task"], {}).setdefault(d[base], {})[d["metric"]] = \
            {"est": d["est"], "lo": d["lo"], "hi": d["hi"]}
    return out


# ----------------------------------------------------------------------------- report

def _c(x: dict | None, d: int = 2, pct: bool = False, signed: bool = False) -> str:
    if not x or x.get("est") is None or not np.isfinite(x["est"]):
        return "n/a"
    f = 100.0 if pct else 1.0
    s = "+" if signed else ""
    return f"{x['est'] * f:{s}.{d}f} [{x['lo'] * f:{s}.{d}f}, {x['hi'] * f:{s}.{d}f}]"


def _low(u: str) -> str:
    n = NAMES.get(u, u)
    return n if n.startswith("AI") else n[0].lower() + n[1:]


def _verdict(d: dict | None, lower_is_better: bool = True) -> str:
    """Which side of zero a paired difference's interval lies on (Mathlib minus a baseline)."""
    if not d or not np.isfinite(d.get("lo", np.nan)):
        return "no estimate"
    if d["hi"] < 0:
        return "Mathlib better" if lower_is_better else "baseline better"
    if d["lo"] > 0:
        return "baseline better" if lower_is_better else "Mathlib better"
    return "interval includes zero"


def _get(df: pd.DataFrame, **kw) -> dict | None:
    m = np.ones(len(df), bool)
    for k, v in kw.items():
        m &= (df[k] == v).to_numpy()
    if not m.any():
        return None
    r = df[m].iloc[0]
    return {"est": r["est"], "lo": r["lo"], "hi": r["hi"]}


def _units(pred: pd.DataFrame, order: list[str]) -> list[str]:
    have = set(pred["unit"])
    return [u for u in order if u in have]


def _pred_table(pred: pd.DataFrame, diff: pd.DataFrame, units: list[str], counts: dict) -> list[str]:
    L = []
    for task, what in (("all", "next area, all moves"), ("switch", "destination of switches")):
        L += [f"**{what}** (log loss in bits per move, lower is better; top-1 and top-3 accuracy in %)", "",
              f"| corpus | {'moves' if task == 'all' else 'switches'} | model | log loss | top-1 | top-3 |",
              "|---|---|---|---|---|---|"]
        for u in units:
            n = counts.get(u, {}).get("moves" if task == "all" else "switches", "")
            for i, mdl in enumerate(MODELS):
                L.append(f"| {NAMES.get(u, u) if i == 0 else ''} | {f'{n:,}' if i == 0 and n != '' else ''} | "
                         f"{MODEL_NAMES[mdl]} | {_c(_get(pred, unit=u, task=task, model=mdl, metric='logloss'))} | "
                         f"{_c(_get(pred, unit=u, task=task, model=mdl, metric='top1'), 1, True)} | "
                         f"{_c(_get(pred, unit=u, task=task, model=mdl, metric='top3'), 1, True)} |")
        L += ["", f"Mathlib minus each baseline, paired ({what}; log loss in bits, negative = Mathlib better; "
                  "accuracy in percentage points, positive = Mathlib better):", "",
              "| corpus | baseline | log loss | top-1 | top-3 |", "|---|---|---|---|---|"]
        for u in units:
            for i, b in enumerate(("lopo", "marginal", "uniform")):
                L.append(f"| {NAMES.get(u, u) if i == 0 else ''} | {MODEL_NAMES[b]} | "
                         f"{_c(_get(diff, unit=u, task=task, baseline=b, metric='logloss'), 2, False, True)} | "
                         f"{_c(_get(diff, unit=u, task=task, baseline=b, metric='top1'), 1, True, True)} | "
                         f"{_c(_get(diff, unit=u, task=task, baseline=b, metric='top3'), 1, True, True)} |")
        L.append("")
    return L


def render(S: dict, pred, diff, pred_s, pred_seen, diff_seen, pred_st, diff_st, sp: pd.DataFrame,
           dev: pd.DataFrame) -> str:
    from . import msc

    order = ["human", "AI"] + PROJECTS
    units = _units(pred, order)
    cnt = S["counts"]
    g = lambda u, t, m, met, df=pred: _get(df, unit=u, task=t, model=m, metric=met)  # noqa: E731
    gd = lambda u, t, b, met, df=diff: _get(df, unit=u, task=t, baseline=b, metric=met)  # noqa: E731
    L = ["# Cross-project transfer of Mathlib's area transitions", "",
         f"Existing labels only, no API call. Command: `{S['command']}`. {S['n_boot']} bootstrap resamples of proofs "
         f"(every corpus redrawn at once, every model re-estimated); 95% bias-corrected percentile intervals. Run time {S['seconds']} s.",
         "",
         "Terms. An *area* is a two-digit MSC 2020 (Mathematics Subject Classification) code given to a proof step's "
         "goal; labels are the Claude consensus (steps where Haiku 5.5 and Sonnet 5.5 give the same code). A *move* is "
         "a pair of consecutive labelled steps; a *switch* is a move between two different areas. P is the move "
         "matrix (share of moves out of a that go to b, stays included); Q is the switch matrix (P without its "
         "diagonal, rows renormalised). *Log loss* is the mean of -log2 of the probability a model gives the area that "
         "actually comes next (bits per move; uniform over the 63 codes gives 5.98 bits, over 62 codes for switches "
         "5.95). *Top-k* is the share of moves whose true next area is among the model's k most probable (ties in "
         "random order, in expectation).", "",
         f"Training and evaluation data. Mathlib: all {cnt['mathlib']['proofs']:,} consensus-labelled proofs of the "
         f"pilot sample ({cnt['mathlib']['moves']:,} moves, {cnt['mathlib']['switches']:,} switches). Research "
         "projects: proofs of 8 or more tactics. The mixed Riemann hypothesis (RH) project has no Claude labels, so it "
         "enters only the supplementary run on the StepFun judge's labels.", "",
         f"Models. *Mathlib*: P (all moves) or Q (switches) estimated on Mathlib. *Leave one project out* (LOPO): the "
         "same estimated on the other five research projects (8+ tactics, human- and AI-written alike, so "
         "Navier-Stokes is scored by a model that includes Euler and the reverse), never on the project scored. *Destination "
         "frequency*: each area's share of arrivals in Mathlib (all moves; for switches, the share of switch arrivals "
         "with the current area removed and the rest renormalised), the same for every current area. *Uniform*: 1/63 "
         "(1/62 for switches). Smoothing: add-one (alpha = "
         f"{S['alpha']:g}) on every cell over the 63 MSC 2020 codes before normalising, off-diagonal cells only for Q "
         f"and for the switch frequency; alpha = {S['alpha_sensitivity']:g} as a sensitivity run.", "",
         ]
    # plain summary (every sentence built from the numbers; the direction words come from the intervals)
    L += ["## Plain-language summary", ""]
    for u in ("human", "AI"):
        if u not in units:
            continue
        L.append(f"* **Switch destinations, {_low(u)}.** Mathlib's Q: {_c(g(u, 'switch', 'mathlib', 'logloss'))} "
                 f"bits of log loss per switch; LOPO {_c(g(u, 'switch', 'lopo', 'logloss'))}; Mathlib's destination "
                 f"frequency {_c(g(u, 'switch', 'marginal', 'logloss'))}; uniform {_c(g(u, 'switch', 'uniform', 'logloss'))}. "
                 f"Mathlib minus LOPO {_c(gd(u, 'switch', 'lopo', 'logloss'), 2, False, True)} bits "
                 f"({_verdict(gd(u, 'switch', 'lopo', 'logloss'))}); Mathlib minus frequency "
                 f"{_c(gd(u, 'switch', 'marginal', 'logloss'), 2, False, True)} "
                 f"({_verdict(gd(u, 'switch', 'marginal', 'logloss'))}). Top-3 accuracy: Mathlib "
                 f"{_c(g(u, 'switch', 'mathlib', 'top3'), 1, True)}%, LOPO {_c(g(u, 'switch', 'lopo', 'top3'), 1, True)}%, "
                 f"frequency {_c(g(u, 'switch', 'marginal', 'top3'), 1, True)}%.")
        L.append(f"* **All moves, {_low(u)}.** Mathlib's P: {_c(g(u, 'all', 'mathlib', 'logloss'))} bits per "
                 f"move, LOPO {_c(g(u, 'all', 'lopo', 'logloss'))} (Mathlib minus LOPO "
                 f"{_c(gd(u, 'all', 'lopo', 'logloss'), 2, False, True)}, {_verdict(gd(u, 'all', 'lopo', 'logloss'))}); "
                 f"top-1 {_c(g(u, 'all', 'mathlib', 'top1'), 1, True)}% (mostly the stay prediction).")
    ab = S["absent_from_mathlib"]
    tot_bad = sum(v["moves_with_absent_area"] for v in ab.values())
    tot_mv = sum(v["moves"] for v in ab.values())
    worst = [f"{NAMES.get(p, p)} {100 * v['share']:.0f}% ({', '.join(v['absent_areas'])})" for p, v in ab.items()
             if v["moves_with_absent_area"]]
    L.append(f"* **Areas absent from Mathlib.** {tot_bad:,} of {tot_mv:,} project moves ({100 * tot_bad / max(tot_mv, 1):.1f}%) "
             "touch an area that no Mathlib consensus label uses: " + "; ".join(worst) + ". Add-one smoothing gives "
             "those areas a small probability under every Mathlib-based model. With those steps dropped (sensitivity "
             "below), Mathlib minus LOPO on switches is "
             + ", ".join(f"{_c(gd(u, 'switch', 'lopo', 'logloss', diff_seen), 2, False, True)} bits ({_low(u)})"
                         for u in ("human", "AI") if u in units) + ".")
    for _, r in sp[sp["corpus"].isin(["human", "AI"])].iterrows():
        L.append(f"* **Potentials, {_low(r['corpus'])}.** Spearman correlation with Mathlib's potentials "
                 f"{_c({'est': r['spearman'], 'lo': r['lo'], 'hi': r['hi']})} on {r['areas_with_both_potentials']} shared "
                 "areas.")
    L.append("")

    L += ["## (a) Next-area prediction", ""]
    L += _pred_table(pred, diff, units, cnt)
    L += ["### Sensitivity: smoothing", "",
          f"Switch destinations with alpha = {S['alpha_sensitivity']:g} (log loss, bits):", "",
          "| corpus | Mathlib | LOPO | destination frequency |", "|---|---|---|---|"]
    for u in units:
        L.append(f"| {NAMES.get(u, u)} | {_c(g(u, 'switch', 'mathlib', 'logloss', pred_s))} | "
                 f"{_c(g(u, 'switch', 'lopo', 'logloss', pred_s))} | {_c(g(u, 'switch', 'marginal', 'logloss', pred_s))} |")
    L += ["", "### Sensitivity: moves between areas Mathlib uses", "",
          "Project steps whose area no Mathlib consensus label uses are dropped before forming moves; log loss in bits, "
          "Mathlib minus LOPO paired:", "",
          "| corpus | task | Mathlib | LOPO | Mathlib minus LOPO |", "|---|---|---|---|---|"]
    for u in units:
        for t in TASKS:
            L.append(f"| {NAMES.get(u, u)} | {t} | {_c(g(u, t, 'mathlib', 'logloss', pred_seen))} | "
                     f"{_c(g(u, t, 'lopo', 'logloss', pred_seen))} | "
                     f"{_c(gd(u, t, 'lopo', 'logloss', diff_seen), 2, False, True)} |")
    L += ["", "Areas absent from Mathlib's consensus labels, per project:", "", "| project | moves | touching an absent area | areas |",
          "|---|---|---|---|"]
    for p, v in ab.items():
        L.append(f"| {NAMES.get(p, p)} | {v['moves']:,} | {v['moves_with_absent_area']:,} ({100 * v['share']:.1f}%) | "
                 f"{', '.join(v['absent_areas']) or 'none'} |")
    L.append("")

    if len(pred_st):
        su = _units(pred_st, ["human", "AI", "pnt", "carleson", "sphere_packing", "navier_stokes", "euler", "rh"])
        L += ["### Supplementary: StepFun judge labels of the projects", "",
              "The projects' labels here are the StepFun judge's (the only judge whose labels of the mixed RH project "
              "are in the tables read here; PFR has none), proofs of 8+ tactics; Mathlib's model is still the Claude consensus, so it "
              "crosses judges and its gap to LOPO mixes project and judge differences; LOPO is estimated on the other StepFun-labelled "
              "projects (same judge). Log loss in bits.", "",
              "| corpus | moves | switches | all moves: Mathlib | all moves: LOPO | switches: Mathlib | switches: LOPO | "
              "switches: frequency | switches: Mathlib minus LOPO |", "|---|---|---|---|---|---|---|---|---|"]
        sc = S["counts_step_supplementary"]
        for u in su:
            L.append(f"| {NAMES.get(u, u)} | {sc.get(u, {}).get('moves', 0):,} | {sc.get(u, {}).get('switches', 0):,} | "
                     f"{_c(g(u, 'all', 'mathlib', 'logloss', pred_st))} | {_c(g(u, 'all', 'lopo', 'logloss', pred_st))} | "
                     f"{_c(g(u, 'switch', 'mathlib', 'logloss', pred_st))} | {_c(g(u, 'switch', 'lopo', 'logloss', pred_st))} | "
                     f"{_c(g(u, 'switch', 'marginal', 'logloss', pred_st))} | "
                     f"{_c(gd(u, 'switch', 'lopo', 'logloss', diff_st), 2, False, True)} |")
        L.append("")

    L += ["## (b) Potentials", "",
          "Hodge potentials (least-squares fit of the pairwise log-odds log(N(a to b) / N(b to a)) over area pairs with "
          "20 or more switches, on each corpus's core areas; a high potential marks an area proofs flow into). Spearman "
          "correlation between Mathlib's and each corpus's potentials on the areas both give one; intervals redraw the "
          "proofs of both corpora (area pairs fixed).", "",
          "| corpus | shared core areas | areas with both potentials | Spearman [95% CI] | areas |", "|---|---|---|---|---|"]
    for _, r in sp.iterrows():
        L.append(f"| {NAMES.get(r['corpus'], r['corpus'])} | {r['shared_core_areas']} | {r['areas_with_both_potentials']} | "
                 f"{_c({'est': r['spearman'], 'lo': r['lo'], 'hi': r['hi']})} | {r['areas']} |")
    L += ["", "With six or fewer areas a rank correlation has a wide interval; read those rows as indicative.", ""]

    L += ["## (c) Where each project's destinations differ from Mathlib's", "",
          f"Source areas with {MIN_SW} or more switches out of them in both the project and Mathlib. JSD: Jensen-Shannon "
          "divergence (bits, 0 = same destination distribution, 1 = disjoint) between the project's and Mathlib's "
          "empirical destination distributions; floor: the mean JSD between two samples of the same sizes drawn from "
          "Mathlib's own distribution, the part sampling noise alone gives; excess = JSD minus floor. The three largest "
          "excesses per corpus (all rows in `deviations.csv`):", "",
          "| corpus | source area | switches (project / Mathlib) | JSD [95% CI] | floor | excess | largest gap: destination, "
          "project vs Mathlib share |", "|---|---|---|---|---|---|---|"]
    for u in ["human", "AI"] + PROJECTS:
        d = dev[dev["project"] == u].head(3)
        for i, (_, r) in enumerate(d.iterrows()):
            L.append(f"| {NAMES.get(u, u) if i == 0 else ''} | {r['source']} {r['source_name']} | "
                     f"{r['switches_project']:,} / {r['switches_mathlib']:,} | "
                     f"{_c({'est': r['jsd'], 'lo': r['lo'], 'hi': r['hi']})} | {r['floor']:.2f} | {r['excess']:.2f} | "
                     f"{r['largest_gap_destination']} {msc.short_title(r['largest_gap_destination'], with_code=False)}: "
                     f"{100 * r['largest_gap_share_project']:.0f}% vs {100 * r['largest_gap_share_mathlib']:.0f}% |")
    L += ["", "## Files", "",
          "* `prediction.csv`: every corpus, task, model and metric (`run`: main, smoothing sensitivity, Mathlib areas "
          "only, StepFun supplementary).",
          "* `differences.csv`: Mathlib minus each baseline, paired.",
          "* `potential_spearman.csv`, `potentials.csv`: (b).",
          "* `deviations.csv`: (c), every eligible source area.",
          "* `absent_areas.csv`: project areas absent from Mathlib's labels, by moves touched.", ""]
    return "\n".join(L)


def render_from(out: str) -> str:
    """Rebuild REPORT.md from the files a run wrote (no recomputation)."""
    o = Path(out)
    S = json.loads((o / "summary.json").read_text())
    P_all, D_all = pd.read_csv(o / "prediction.csv"), pd.read_csv(o / "differences.csv")
    part = lambda df, tag: df[df["run"] == tag].reset_index(drop=True)  # noqa: E731
    text = render(S, part(P_all, "consensus"), part(D_all, "consensus"), part(P_all, "consensus, alpha sensitivity"),
                  part(P_all, "consensus, Mathlib areas only"), part(D_all, "consensus, Mathlib areas only"),
                  part(P_all, "StepFun judge (supplementary)"), part(D_all, "StepFun judge (supplementary)"),
                  pd.read_csv(o / "potential_spearman.csv", dtype={"areas": str}),
                  pd.read_csv(o / "deviations.csv", dtype={"source": str, "largest_gap_destination": str,
                                                           "top_destination_mathlib": str,
                                                           "top_destination_project": str}))
    (o / "REPORT.md").write_text(text)
    return text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mathlib-labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--mathlib-steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--cases-root", default="data/repro/case_labels/results", help="folder holding cases/<name>/ and pfr/")
    ap.add_argument("--nim-root", default="data/repro/case_labels",
                    help="folder holding results/ai_vs_human_nim and data/cases/nim (StepFun judge, supplementary)")
    ap.add_argument("--out", default="results/rebuild/transfer")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--alpha", type=float, default=1.0)
    ap.add_argument("--alpha-sensitivity", type=float, default=0.1)
    ap.add_argument("--render-only", action="store_true", help="rebuild REPORT.md from the files in --out")
    a = ap.parse_args(argv)
    if a.render_only:
        render_from(a.out)
        return 0
    cmd = "python -m markov_lean.transfer " + " ".join(argv if argv is not None else __import__("sys").argv[1:])
    run(a.mathlib_labels, a.mathlib_steps, a.cases_root, a.nim_root, a.out, n_boot=a.n_boot, seed=a.seed,
        alpha=a.alpha, alpha_sens=a.alpha_sensitivity, command=cmd, log=lambda m: print(m, flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
