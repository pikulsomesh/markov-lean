"""Simulation check of the fixed-similarity estimators in ``confound`` (review 3, estimator validation).

    python -m markov_lean.confound_sim --reps 100 --jobs 4 \\
        --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \\
        --out results/review3/calibration

Does the within-proof matched ratio ``rho_wp`` recover a known order effect, is it ~1 when there is
none, and how far off are the pooled matched ratio and the plain shuffle ratio?  The proofs, their
goal states, their labelled positions and so every pair, lag and similarity cell are the real pilot
ones; only the labels are synthetic, drawn from a model whose order effect is known.

Generative model, per proof, over its labelled positions ``t``:

* **content**: ``c_t ~ q_t``, the area distribution of step ``t``'s goal alone, from the goal-only
  classifier of ``confound`` (LinearSVC on the full state, cross-fitted by file, trained on the
  judges' consensus).  Two versions bracket how content-determined real labels are:
  ``sampled``: ``q_t = softmax(score_t / T)`` with ``T`` set so that at ``gamma = 0`` the far pairs
  (lag 3-10) switch as often as the judges' far pairs do; ``argmax``: ``q_t`` one-hot on the
  classifier's label (labels a deterministic function of the goal: the paper's classifier control);
  ``target``: one-hot on the label of the same classifier trained on the goal *target* only (text
  after the last turnstile), a labeller whose content the headline cosine cells capture less well.
* **order**: ``z_1 = c_1``; ``z_t = z_{t-1}`` with probability ``gamma``, else ``z_t = c_t``.
  ``gamma = 0``: no order effect beyond content.
* **noise**: ``x_t = z_t`` with probability ``1 - eps``, else another area drawn from the judges'
  marginal (``context_free.apply_flip``), independently per step.

The true order effect of a cell is ``tau = sum_adj P_gamma(x switches) / sum_adj P_0(x switches)``
over the same adjacent pairs (exact, by a forward recursion over each proof): how many fewer
switches neighbours make than goal content alone predicts, the quantity the paper reads into
``rho_wp``.  ``tau`` is computed on the matched adjacent pairs of each cell definition (and on all
adjacent pairs); the figure uses the all-three-measures cells.

For each replicate: ``rho_wp`` and the pooled ratio in the all-three-measures cells and in the
headline cosine cells (``confound.matched_ratio``), the plain shuffle ratio (adjacent switch share
over each proof's exact shuffle expectation, ``confound.naive_expectation``), the Mantel-Haenszel z
and a stratified permutation p for ``rho_wp`` (``confound.permutation_null``).  Replicates share
their content, copy and noise draws across ``gamma`` (common random numbers).

Outputs in ``--out``: ``grid.csv`` (one row per replicate and gamma), ``summary.json``,
``REPORT.md``, ``run.log``, ``confound_calibration.{pdf,png}`` and previews; the figure also goes to
``--figures/confound_calibration.pdf``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import confound as cf
from .context_free import (_categorical, apply_flip, count_matrix, file_folds, fold_tfidf, full_tokens,
                           target_tokens)

DEFAULT_OUT = "results/review3/calibration"
GAMMAS = (0.0, 0.025, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4)
NOISES = (0.0, 0.02, 0.135)
CONTENTS = ("sampled", "argmax", "target")
DETERMINISTIC = ("argmax", "target")
CELLS = ("all3", "headline")
KAPPA_NOISE = 0.135   # flip rate that alone would give the judges' raw agreement 0.734 (kappa 0.71)


# --------------------------------------------------------------------------- setup (real proofs and cells)


def crossfit_scores(X, y: np.ndarray, fold: np.ndarray, K: int, C: float = 0.1, seed: int = 0) -> np.ndarray:
    """``context_free.crossfit``'s out-of-fold LinearSVC, returning decision scores (``-inf`` for classes a
    fold never saw), so that ``argmax`` is exactly its prediction."""
    from sklearn.svm import LinearSVC

    S = np.full((len(y), K), -np.inf)
    for k in np.unique(fold):
        test = np.flatnonzero(fold == k)
        train = np.flatnonzero((fold != k) & (y >= 0))
        classes = np.unique(y[train])
        if len(classes) == 0:
            continue
        if len(classes) == 1:
            S[np.ix_(test, classes)] = 0.0
            continue
        tf = fold_tfidf(X, train)
        m = LinearSVC(C=C, random_state=seed).fit(tf(train), y[train])
        d = m.decision_function(tf(test))
        if d.ndim == 1:                                       # two classes
            d = np.stack([-d, d], 1)
        S[np.ix_(test, classes)] = d
    return S


def softmax(S: np.ndarray, T: float) -> np.ndarray:
    Z = S / T
    Z = Z - Z.max(1, keepdims=True)
    E = np.exp(Z)
    return E / E.sum(1, keepdims=True)


def matched_adjacent(pr, cell: np.ndarray) -> np.ndarray:
    """Adjacent pairs that ``matched_ratio`` counts: their (proof, cell) stratum also holds a far pair."""
    adj, far = pr.lag == 1, pr.lag >= cf.FAR_MIN
    use = np.flatnonzero(adj | far)
    s = cf._strata(pr.proof[use], cell[use])
    na = np.bincount(s, weights=adj[use].astype(float))
    nf = np.bincount(s, weights=far[use].astype(float))
    out = np.zeros(len(pr.lag), bool)
    out[use] = adj[use] & ((na > 0) & (nf > 0))[s]
    return out


def calibrate_temperature(S: np.ndarray, I: np.ndarray, J: np.ndarray, target: float) -> float:
    """``T`` at which independent draws from ``softmax(S / T)`` give far pairs ``(I, J)`` the switch rate ``target``."""
    def rate(T):
        Q = softmax(S, T)
        return float(1 - np.einsum("ik,ik->i", Q[I], Q[J]).mean())
    lo, hi = np.log(1e-3), np.log(1e2)
    if rate(np.exp(lo)) > target:                              # even argmax switches more often
        return float(np.exp(lo))
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if rate(np.exp(mid)) < target else (lo, mid)
    return float(np.exp((lo + hi) / 2))


def prepare(steps: pd.DataFrame, label_col: str = "consensus", *, seed: int = 0, log=print) -> SimpleNamespace:
    """Everything the replicates share: the real labelled steps' pairs and cells, the content model and the
    real labels' own estimates.  ``steps`` as ``confound.load_pilot``'s, with ``label_col`` the judges' areas."""
    st = steps
    M = cf.build_matrices(st, log)
    pr = cf.Pairs(st, st[label_col].to_numpy(object), M)
    cells = {k: pr.cells(k) for k in CELLS}
    # the goal-only classifier exactly as in confound.run (same features, folds, model)
    texts = st.state_before.fillna("").astype(str).tolist()
    X = count_matrix(texts, full_tokens)
    codes, names = pd.factorize(st[label_col].fillna("").astype(str))
    y = np.where(st[label_col].notna().to_numpy(), codes, -1)
    K = len(names)
    fold = file_folds(st.file_path.fillna("").astype(str).to_numpy(), 5, seed)
    rows_c = np.flatnonzero(y >= 0)
    S = np.full((len(y), K), -np.inf)
    S[rows_c] = crossfit_scores(X[rows_c], y[rows_c], fold[rows_c], K, seed=seed)
    S = S[pr.rows]                                             # labelled steps that enter pairs, in pair order
    Xt = count_matrix(texts, target_tokens)                    # the same classifier on the goal target only
    St = np.full((len(y), K), -np.inf)
    St[rows_c] = crossfit_scores(Xt[rows_c], y[rows_c], fold[rows_c], K, seed=seed)
    yreal = y[pr.rows]
    amax = S.argmax(1)
    tmax = St[pr.rows].argmax(1)
    mix = np.bincount(yreal, minlength=K).astype(float)
    mix /= mix.sum()
    far = pr.lag >= cf.FAR_MIN
    real_far = float((yreal[pr.I[far]] != yreal[pr.J[far]]).mean())
    T = calibrate_temperature(S, pr.I[far], pr.J[far], real_far)
    start = np.r_[0, np.cumsum(pr.length)[:-1]]
    sets = {"all": pr.lag == 1, **{k: matched_adjacent(pr, cells[k]) for k in CELLS}}
    E = SimpleNamespace(pr=pr, cells=cells, S=S, T=T, Q=softmax(S, T), argmax=amax, target=tmax, yreal=yreal,
                        mix=mix, K=K,
                        start=start, pos=np.arange(len(pr.pidx)) - start[pr.pidx], sets=sets,
                        names=np.asarray(names, dtype=object), real_far_switch=real_far,
                        classifier_accuracy=float((amax == yreal).mean()),
                        target_accuracy=float((tmax == yreal).mean()))
    E.real = estimates(E, yreal, n_perm=0, seed=seed)
    E.classifier = estimates(E, amax, n_perm=0, seed=seed)
    E.classifier_target = estimates(E, tmax, n_perm=0, seed=seed)
    return E


# --------------------------------------------------------------------------- the generative model


def content_q(E, content: str) -> np.ndarray:
    if content == "sampled":
        return E.Q
    if content in DETERMINISTIC:
        return np.eye(E.K)[getattr(E, content)]
    raise ValueError(content)


def simulate(E, content: str, noise: float, gammas, seed: int) -> np.ndarray:
    """Synthetic labels ``(len(gammas), N)`` for one replicate, with common random numbers across ``gammas``."""
    rng = np.random.default_rng(seed)
    N = len(E.pos)
    if content in DETERMINISTIC:
        c = getattr(E, content).copy()
    else:
        cdf = np.cumsum(E.Q, 1)
        cdf[:, -1] = 1.0
        c = _categorical(cdf, rng)
    u = rng.random(N)
    g = np.asarray(gammas, float)[:, None]
    Z = np.broadcast_to(c, (len(g), N)).copy()
    for t in range(1, int(E.pos.max()) + 1):
        at = np.flatnonzero(E.pos == t)
        Z[:, at] = np.where(u[at] < g, Z[:, at - 1], c[at])
    if noise > 0:
        nseed = rng.integers(2 ** 63)
        Z = np.vstack([apply_flip(Z[k:k + 1], noise, E.mix, np.random.default_rng(nseed)) for k in range(len(g))])
    return Z


def flip_matrix(mix: np.ndarray, eps: float) -> np.ndarray:
    """``F[a, b] = P(x = b | z = a)`` of ``apply_flip``."""
    K = len(mix)
    off = np.broadcast_to(mix, (K, K)) * (1 - np.eye(K))
    off = off / np.where(off.sum(1, keepdims=True) > 0, off.sum(1, keepdims=True), 1)
    return (1 - eps) * np.eye(K) + eps * off


def adjacent_switch_prob(E, content: str, noise: float, gamma: float) -> np.ndarray:
    """Exact ``P(x_i != x_{i+1})`` for every labelled position ``i`` that has a successor in its proof (NaN
    elsewhere): forward marginals ``pi_t = gamma pi_{t-1} + (1 - gamma) q_t`` of the latent chain, then
    ``P(eq) = gamma sum_a pi_a G_aa + (1 - gamma) pi G q_next`` with ``G = F F^T`` for the flips."""
    q = content_q(E, content)
    pi = q.copy()
    for t in range(1, int(E.pos.max()) + 1):
        at = np.flatnonzero(E.pos == t)
        pi[at] = gamma * pi[at - 1] + (1 - gamma) * q[at]
    F = flip_matrix(E.mix, noise)
    G = F @ F.T
    out = np.full(len(q), np.nan)
    i = np.flatnonzero(E.pos[:-1] + 1 == E.pos[1:])
    peq = gamma * (pi[i] * np.diag(G)).sum(1) + (1 - gamma) * np.einsum("ik,ik->i", pi[i] @ G, q[i + 1])
    out[i] = 1 - peq
    return out


def true_ratios(E, content: str, noise: float, gamma: float) -> dict:
    p1 = adjacent_switch_prob(E, content, noise, gamma)
    p0 = adjacent_switch_prob(E, content, noise, 0.0)
    out = {}
    for name, m in E.sets.items():
        i = E.pr.I[m]
        out[f"tau_{name}"] = float(p1[i].sum() / p0[i].sum())
        out[f"adj_switch_{name}"] = float(p1[i].mean())
    return out


# --------------------------------------------------------------------------- estimators on one label vector


def estimates(E, y: np.ndarray, *, n_perm: int, seed: int) -> dict:
    pr = E.pr
    sw = (y[pr.I] != y[pr.J]).astype(np.int8)
    naive = cf.naive_expectation(SimpleNamespace(pidx=pr.pidx, y=y, length=pr.length, P=pr.P))
    out = {}
    for k in CELLS:
        r = cf.matched_ratio(sw, pr.lag, E.cells[k], pr.proof, pr.P, naive_expect=naive if k == "all3" else None)
        out[f"rho_wp_{k}"] = r["ratio_wp"]
        out[f"pooled_{k}"] = r["ratio_pooled"]
        out[f"mh_z_{k}"] = r["mh_z"]
        out[f"mh_p_{k}"] = r["mh_p_one_sided"]
        if k == "all3":
            out["shuffle"] = r["naive_ratio"]
            out["adj_switch"] = r["naive_switch_share"]
            out["far_switch"] = float(sw[pr.lag >= cf.FAR_MIN].mean())
    if n_perm:
        nn = cf.permutation_null(sw, pr.lag, E.cells["all3"], pr.proof, n_perm=n_perm, seed=seed)
        out["perm_p_all3"] = float((1 + (nn <= out["rho_wp_all3"]).sum()) / (n_perm + 1))
        out["perm_null_mean_all3"] = float(nn.mean())
    return out


# --------------------------------------------------------------------------- the grid

_E = None


def _job(args):
    content, noise, rep, gammas, n_perm, seed = args
    t0 = time.time()
    s = int(np.random.SeedSequence([seed, CONTENTS.index(content), int(round(noise * 1e4)), rep]).generate_state(1)[0])
    Y = simulate(_E, content, noise, gammas, s)
    rows = []
    for k, g in enumerate(gammas):
        r = estimates(_E, Y[k], n_perm=n_perm, seed=s + k)
        rows.append({"content": content, "noise": noise, "gamma": g, "rep": rep, **r})
    return rows, time.time() - t0


def run_grid(E, *, reps: int, gammas=GAMMAS, noises=NOISES, contents=CONTENTS, n_perm: int = 200, jobs: int = 1,
             seed: int = 0, log=print, on_rows=None) -> pd.DataFrame:
    global _E
    _E = E
    tasks = [(c, n, r, tuple(gammas), n_perm, seed) for r in range(reps) for c in contents for n in noises
             if not (c in DETERMINISTIC and n == 0 and r > 0)]        # deterministic: one replicate is all there is
    rows, t0 = [], time.time()
    if jobs > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(jobs) as pool:
            it = pool.imap_unordered(_job, tasks)
            for k, (rr, dt) in enumerate(it, 1):
                rows += rr
                if on_rows and (k % 20 == 0 or k == len(tasks)):
                    on_rows(rows)
                if k % 10 == 0 or k == len(tasks):
                    log(f"  {k}/{len(tasks)} replicate sets ({time.time() - t0:.0f}s, last {dt:.0f}s)")
    else:
        for k, t in enumerate(tasks, 1):
            rr, dt = _job(t)
            rows += rr
            if k % 10 == 0 or k == len(tasks):
                log(f"  {k}/{len(tasks)} replicate sets ({time.time() - t0:.0f}s)")
    return pd.DataFrame(rows).sort_values(["content", "noise", "gamma", "rep"]).reset_index(drop=True)


ESTIMATORS = ("rho_wp_all3", "rho_wp_headline", "pooled_all3", "pooled_headline", "shuffle")
TAU_FOR = {"rho_wp_all3": "tau_all3", "pooled_all3": "tau_all3", "rho_wp_headline": "tau_headline",
           "pooled_headline": "tau_headline", "shuffle": "tau_all"}


def summarize(E, grid: pd.DataFrame, target_tau: float = 0.90) -> tuple[dict, pd.DataFrame]:
    cells = []
    for (content, noise, gamma), d in grid.groupby(["content", "noise", "gamma"]):
        tr = true_ratios(E, content, noise, gamma)
        row = {"content": content, "noise": noise, "gamma": gamma, "n_reps": len(d), **tr}
        for e in ESTIMATORS:
            v = d[e].to_numpy(float)
            row[f"{e}_mean"] = float(np.nanmean(v))
            row[f"{e}_sd"] = float(np.nanstd(v, ddof=1)) if len(v) > 1 else 0.0
            row[f"{e}_bias"] = row[f"{e}_mean"] - tr[TAU_FOR[e]]
        row["rho_wp_all3_rmse"] = float(np.sqrt(np.nanmean((d.rho_wp_all3 - tr["tau_all3"]) ** 2)))
        row["calibrated_all3_mean"] = row["rho_wp_all3_mean"] / E.classifier["rho_wp_all3"]
        row["calibrated_all3_bias"] = row["calibrated_all3_mean"] - tr["tau_all3"]
        row["reject_perm_05"] = float((d.perm_p_all3 < 0.05).mean()) if "perm_p_all3" in d else float("nan")
        row["reject_mh_05"] = float((d.mh_p_all3 < 0.05).mean())
        row["reject_mh_05_headline"] = float((d.mh_p_headline < 0.05).mean())
        row["far_switch_mean"] = float(d.far_switch.mean())
        row["adj_switch_mean"] = float(d.adj_switch.mean())
        cells.append(row)
    C = pd.DataFrame(cells)
    S = {"real": E.real, "classifier_control": E.classifier, "classifier_accuracy": E.classifier_accuracy,
         "target_classifier_control": E.classifier_target, "target_classifier_accuracy": E.target_accuracy,
         "temperature": E.T, "real_far_switch": E.real_far_switch,
         "matched_adjacent": {k: int(m.sum()) for k, m in E.sets.items()}, "cells": C.to_dict("records")}
    S["null"], S["bias_at_tau"], S["inversion"] = {}, {"tau": target_tau}, {}
    for (content, noise), d in C.groupby(["content", "noise"]):
        d = d.sort_values("gamma")
        key = f"{content}/noise={noise:g}"
        z = d[d.gamma == 0]
        if len(z):
            z = z.iloc[0]
            S["null"][key] = {"n_reps": int(z.n_reps), "rho_wp_all3_mean": z.rho_wp_all3_mean,
                              "rho_wp_all3_sd": z.rho_wp_all3_sd, "rho_wp_headline_mean": z.rho_wp_headline_mean,
                              "pooled_all3_mean": z.pooled_all3_mean, "pooled_headline_mean": z.pooled_headline_mean,
                              "shuffle_mean": z.shuffle_mean, "reject_perm_05": z.reject_perm_05,
                              "reject_mh_05": z.reject_mh_05, "reject_mh_05_headline": z.reject_mh_05_headline}
        # bias of each estimator where the true effect is target_tau (interpolated over gamma)
        t = d.tau_all3.to_numpy()
        if t.min() <= target_tau <= t.max():
            o = np.argsort(t)
            S["bias_at_tau"][key] = {e: float(np.interp(target_tau, t[o], d[f"{e}_bias"].to_numpy()[o]))
                                     for e in ESTIMATORS + ("calibrated_all3",)}
        # what true effect do the judges' observed values correspond to?
        S["inversion"][key] = {}
        for est in ESTIMATORS:
            obs = E.real[est]
            x, tt = d[f"{est}_mean"].to_numpy(), d[TAU_FOR[est]].to_numpy()
            o = np.argsort(x)
            if obs < x.min() or obs > x.max():
                S["inversion"][key][est] = {"observed": obs, "tau": None,
                                            "note": f"outside the grid's range [{x.min():.3f}, {x.max():.3f}]"}
            else:
                S["inversion"][key][est] = {"observed": obs, "tau": float(np.interp(obs, x[o], tt[o])),
                                            "gamma": float(np.interp(obs, x[o], d.gamma.to_numpy()[o]))}
    return S, C


# --------------------------------------------------------------------------- report and figure

CONTENT_NAME = {"sampled": "soft full-state", "argmax": "full-state argmax", "target": "target argmax"}
EST_NAME = {"rho_wp_all3": "rho_wp, all three", "rho_wp_headline": "rho_wp, headline cells",
            "pooled_all3": "pooled, all three", "pooled_headline": "pooled, headline cells", "shuffle": "plain shuffle",
            "calibrated_all3": "rho_wp / classifier's, all three"}
MAIN_NOISE = 0.02


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def markdown(S: dict, C: pd.DataFrame) -> str:
    L = ["# Simulation check of the fixed-similarity estimators", "", S.get("inputs", ""), ""]
    L += ["## Headline", ""] + [f"- {h}" for h in S.get("headline", [])] + [""]
    L += ["## Content models and the real labels", "",
          f"Goal-only classifiers (cross-fitted LinearSVC by file, as the paper's control): full state accuracy "
          f"{_f(S['classifier_accuracy'])}, goal target only {_f(S['target_classifier_accuracy'])}. Soft full-state "
          f"content draws from softmax(score / T), T = {S['temperature']:.3f}, set so that at gamma = 0 and no noise "
          f"far pairs (lag 3-10) switch {_f(S['real_far_switch'])} of the time, as the judges' do. The two argmax models "
          f"are deterministic in the goal. Their real labels (no synthetic order, no noise) are the gamma = 0, noise = 0 "
          f"cells below.", "",
          "| labels | rho_wp all3 | rho_wp headline | pooled all3 | pooled headline | shuffle | adjacent switch | far switch |",
          "|---|---|---|---|---|---|---|---|"]
    for name, r in (("judges' consensus (real)", S["real"]), ("full-state classifier", S["classifier_control"]),
                    ("target classifier", S["target_classifier_control"])):
        L.append(f"| {name} | {_f(r['rho_wp_all3'])} | {_f(r['rho_wp_headline'])} | {_f(r['pooled_all3'])} | "
                 f"{_f(r['pooled_headline'])} | {_f(r['shuffle'])} | {_f(r['adj_switch'])} | {_f(r['far_switch'])} |")
    L += ["", "## No order effect (gamma = 0)", "",
          "Rejection = share of replicates with one-sided p < 0.05 (permutation: 200 stratified permutations, "
          "all-three cells; MH: Mantel-Haenszel z).", "",
          "| condition | reps | rho_wp all3 mean (sd) | rho_wp headline | pooled all3 | pooled headline | shuffle | "
          "reject perm (all3) | reject MH (all3) | reject MH (headline) |", "|---|---|---|---|---|---|---|---|---|---|"]
    for key, z in S["null"].items():
        L.append(f"| {key} | {z['n_reps']} | {_f(z['rho_wp_all3_mean'])} ({_f(z['rho_wp_all3_sd'])}) | "
                 f"{_f(z['rho_wp_headline_mean'])} | {_f(z['pooled_all3_mean'])} | {_f(z['pooled_headline_mean'])} | "
                 f"{_f(z['shuffle_mean'])} | {_f(z['reject_perm_05'], 2)} | {_f(z['reject_mh_05'], 2)} | "
                 f"{_f(z['reject_mh_05_headline'], 2)} |")
    tau = S["bias_at_tau"]["tau"]
    ests = list(ESTIMATORS) + ["calibrated_all3"]
    L += ["", f"## Bias where the true effect is {tau:.2f}", "",
          "Mean estimate minus tau, interpolated over gamma at tau (all-three matched adjacent pairs) = "
          f"{tau:.2f}.", "", "| condition | " + " | ".join(EST_NAME[e] for e in ests) + " |",
          "|---|" + "---|" * len(ests)]
    for key, b in S["bias_at_tau"].items():
        if key != "tau":
            L.append(f"| {key} | " + " | ".join(f"{b[e]:+.3f}" for e in ests) + " |")
    L += ["", "## Every cell", "",
          "tau = true ratio of adjacent switches to what goal content alone gives on the same pairs (exact; matched "
          "adjacent pairs of the same cells, all adjacent pairs for the shuffle ratio). Means over replicates; "
          "bias = mean - tau.", "",
          "| content | noise | gamma | reps | tau (all3) | rho_wp all3 (sd) | bias | tau (headline) | rho_wp headline | bias | "
          "pooled all3 | bias | pooled headline | bias | tau (all adj.) | shuffle | bias | reject (perm) | reject (MH) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in C.itertuples():
        L.append(f"| {r.content} | {r.noise:g} | {r.gamma:g} | {r.n_reps} | {_f(r.tau_all3)} | "
                 f"{_f(r.rho_wp_all3_mean)} ({_f(r.rho_wp_all3_sd)}) | {r.rho_wp_all3_bias:+.3f} | {_f(r.tau_headline)} | "
                 f"{_f(r.rho_wp_headline_mean)} | {r.rho_wp_headline_bias:+.3f} | {_f(r.pooled_all3_mean)} | "
                 f"{r.pooled_all3_bias:+.3f} | {_f(r.pooled_headline_mean)} | {r.pooled_headline_bias:+.3f} | "
                 f"{_f(r.tau_all)} | {_f(r.shuffle_mean)} | {r.shuffle_bias:+.3f} | {_f(r.reject_perm_05, 2)} | "
                 f"{_f(r.reject_mh_05, 2)} |")
    L += ["", "## What the judges' observed ratios correspond to", "",
          "True effect tau at which the simulated mean estimator equals the judges' observed value "
          "(linear interpolation over gamma).", "", "| condition | estimator | observed | tau | gamma |",
          "|---|---|---|---|---|"]
    for key, d in S["inversion"].items():
        for est, v in d.items():
            L.append(f"| {key} | {EST_NAME[est]} | {_f(v['observed'])} | "
                     f"{_f(v['tau']) if v['tau'] is not None else v['note']} | "
                     f"{_f(v.get('gamma')) if v.get('gamma') is not None else ''} |")
    L += ["", "## Caveats", ""] + [f"- {n}" for n in S.get("notes", [])] + [""]
    return "\n".join(L)


def _content_style(style):
    return {"sampled": (style.COLORS["red"], "o", "-", True), "argmax": (style.COLORS["blue"], "s", "--", False),
            "target": (style.COLORS["gray_dark"], "^", ":", False)}


def draw(S: dict, C: pd.DataFrame, grid: pd.DataFrame, noise: float = MAIN_NOISE):
    import matplotlib.pyplot as plt

    from . import style

    from .figures import panel_letters

    CS = _content_style(style)
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.75), layout="constrained")
        ax = axes[0]                                   # A: rho_wp against the true effect
        lo = 0.6
        ax.plot([lo, 1.02], [lo, 1.02], **style.REFERENCE_LINE)
        for content in CONTENTS:
            d = C[(C.content == content) & np.isclose(C.noise, noise)].sort_values("gamma")
            if d.empty:
                continue
            col, mk, ls, fill = CS[content]
            ax.errorbar(d.tau_all3, d.rho_wp_all3_mean, yerr=d.rho_wp_all3_sd, color=col, marker=mk, ls=ls, ms=3.5,
                        lw=1.2, capsize=0, mfc=col if fill else "white", label=CONTENT_NAME[content])
        obs = S["real"]["rho_wp_all3"]
        ax.axhline(obs, color=style.COLORS["gray"], lw=0.8, ls="-.")
        # v21: the judges' value (dash-dotted line) is given in the LaTeX caption, not on the panel
        ax.set_xlim(lo, 1.02)
        ax.set_ylim(lo, 1.02)
        ax.set_xlabel(r"true effect $\tau$")
        ax.set_ylabel(r"$\rho_{\mathrm{wp}}$ (all three measures)")

        ax = axes[1]                                   # B: rho_wp with no order effect
        z = grid[np.isclose(grid.noise, noise) & (grid.gamma == 0)]
        lo_b = float(z.rho_wp_all3.min()) - 0.004 if len(z) else 0.94
        hi_b = float(z.rho_wp_all3.max()) + 0.004 if len(z) else 1.04
        bins = np.linspace(lo_b, hi_b, 30)
        for content in CONTENTS:
            d = z[z.content == content]
            if d.empty:
                continue
            col, mk, ls, fill = CS[content]
            fpr = float((d.perm_p_all3 < 0.05).mean())
            ax.hist(d.rho_wp_all3, bins=bins, color=col, alpha=0.7 if fill else 1.0,
                    histtype="stepfilled" if fill else "step", lw=1.2, ls="-" if fill else ls,
                    label=f"{fpr:.0%}")
        ax.axvline(1.0, **style.REFERENCE_LINE)
        ax.set_xlabel(r"$\rho_{\mathrm{wp}}$ at $\gamma=0$ (no order effect)")
        ax.set_ylabel("replicates")
        # v26 (Dec 20): neutral legend title (was "rejected at 5%"): share of replicates below the null's 5% quantile
        ax.legend(frameon=False, loc="upper left", title="below null 5% quantile", alignment="left", handlelength=1.6,
                  borderaxespad=0.1)
        ax.set_ylim(top=ax.get_ylim()[1] * 2.0)

        ax = axes[2]                                   # C: bias of each estimator at tau = 0.90
        ests = ("rho_wp_all3", "rho_wp_headline", "pooled_all3", "pooled_headline", "shuffle")
        labels = [r"$\rho_{\mathrm{wp}}$, all 3", r"$\rho_{\mathrm{wp}}$, cosine", "pooled, all 3",
                  "pooled, cosine", "shuffle"]
        ax.axvline(0, **style.REFERENCE_LINE)
        for k, content in enumerate(CONTENTS):
            b = S["bias_at_tau"].get(f"{content}/noise={noise:g}")
            if not b:
                continue
            col, mk, ls, fill = CS[content]
            yy = np.arange(len(ests)) + (k - 1) * 0.22
            ax.plot([b[e] for e in ests], yy, ls="none", marker=mk, ms=4, color=col, mfc=col if fill else "white",
                    label=CONTENT_NAME[content])
        ax.set_yticks(np.arange(len(ests)), labels)
        ax.invert_yaxis()
        ax.set_xlabel(r"bias at $\tau=%.2f$" % S["bias_at_tau"]["tau"])
        ax.tick_params(axis="y", length=0)
        # one legend for the three content models (same colour, marker and line in every panel)
        fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=3, frameon=False,
                   handlelength=2.4, columnspacing=1.5)
        panel_letters(fig, axes)
    return fig


def write_figure(S, C, grid, out: Path, figures: Path | None) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    fig = draw(S, C, grid)
    paths = style.save(fig, out / "confound_calibration")
    paths += style.check(fig, out / "confound_calibration")
    if figures:
        paths += style.save(fig, Path(figures) / "confound_calibration", png=False)
    plt.close(fig)
    return paths


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def headline(S: dict, C: pd.DataFrame) -> tuple[list[str], list[str]]:
    H, N = [], []
    for key, z in S["null"].items():
        if z["n_reps"] > 1 and key.endswith(f"noise={MAIN_NOISE:g}"):
            H.append(f"No order effect, {key} ({z['n_reps']} replicates): rho_wp (all three) {z['rho_wp_all3_mean']:.3f} "
                     f"(sd {z['rho_wp_all3_sd']:.3f}), rejected at 5% in {z['reject_perm_05']:.0%} (permutation); headline "
                     f"cells {z['rho_wp_headline_mean']:.3f} (MH rejects {z['reject_mh_05_headline']:.0%}); pooled "
                     f"{z['pooled_all3_mean']:.3f} / {z['pooled_headline_mean']:.3f}; shuffle {z['shuffle_mean']:.3f}.")
    tau = S["bias_at_tau"]["tau"]
    for key, b in S["bias_at_tau"].items():
        if key != "tau" and key.endswith(f"noise={MAIN_NOISE:g}"):
            H.append(f"Bias at tau = {tau:.2f}, {key}: " + "; ".join(f"{EST_NAME[e]} {b[e]:+.3f}" for e in
                                                                      ESTIMATORS + ("calibrated_all3",)) + ".")
    for key, v in S["inversion"].items():
        a, h = v.get("rho_wp_all3", {}), v.get("rho_wp_headline", {})
        H.append(f"{key}: the judges' rho_wp {a.get('observed', float('nan')):.3f} (all three) corresponds to tau "
                 f"{_f(a.get('tau')) if a.get('tau') is not None else a.get('note')}; headline "
                 f"{h.get('observed', float('nan')):.3f} to tau {_f(h.get('tau')) if h.get('tau') is not None else h.get('note')}.")
    N.append("Labels are synthetic; proofs, goal states, labelled positions, pairs and similarity cells are real, so "
             "matching coverage and the residual content differences inside a cell are those of the paper's analysis.")
    N.append("The content models are goal-only classifiers trained on the judges' labels; a residue that only "
             "features neither classifier uses could create is not tested. The full-state and target models bracket "
             "the judges on the Jaccard-bin switch profile but neither reproduces the judges' strong lag gradient "
             "(real shuffle ratio 0.65).")
    N.append("The order effect is a first-order copy of the previous latent label; stickiness that reaches lag 3+ would "
             "also lower the far pairs' switch rate, so rho_wp under-states it (here the copy chain reaches lag 3 with "
             "weight gamma^3).")
    N.append("Independent flip noise at the kappa-matched rate (0.135, the rate that alone would give the judges' raw "
             "agreement of 0.73) is a stress test: it gives switch rates far above the judges' (far pairs in the most "
             "similar Jaccard bin switch 5-7%), so most of the judges' disagreement must be consistent across "
             "near-identical goals, i.e. part of 'content' here. 0.02 is about the largest independent noise those "
             "pairs allow, and is the figure's level.")
    return H, N


def run(labels=cf.DEFAULT_LABELS, steps=cf.DEFAULT_STEPS, out=DEFAULT_OUT, figures=cf.DEFAULT_FIGURES, *,
        reps: int = 100, jobs: int = 1, n_perm: int = 200, gammas=GAMMAS, noises=NOISES, contents=CONTENTS,
        seed: int = 0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    D = cf.load_pilot(labels, steps)
    log("building the real pairs, cells and the goal-only classifier")
    E = prepare(D["steps"], seed=seed, log=log)
    log(f"T = {E.T:.3f}; classifier accuracy {E.classifier_accuracy:.3f}; real rho_wp all3 "
        f"{E.real['rho_wp_all3']:.3f}, headline {E.real['rho_wp_headline']:.3f}; classifier "
        f"{E.classifier['rho_wp_all3']:.3f} / {E.classifier['rho_wp_headline']:.3f}")
    grid = run_grid(E, reps=reps, gammas=gammas, noises=noises, contents=contents, n_perm=n_perm, jobs=jobs, seed=seed,
                    log=log, on_rows=lambda rows: pd.DataFrame(rows).to_csv(out / "grid.partial.csv", index=False))
    grid.to_csv(out / "grid.csv", index=False)
    (out / "grid.partial.csv").unlink(missing_ok=True)
    return finish(E, grid, out, figures, inputs=dict(labels=str(labels), steps=str(steps), reps=reps, n_perm=n_perm,
                                                      seed=seed, jobs=jobs, run_seconds=time.time() - t0),
                  t0=t0, log=log)


def finish(E, grid, out, figures, *, inputs: dict, t0: float, log=print) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    S, C = summarize(E, grid)
    S["inputs"] = (f"Inputs: `{inputs['labels']}`, `{inputs['steps']}`. {len(E.pos)} labelled steps of {E.pr.P} pilot "
                   f"proofs, {len(E.pr.lag)} pairs (lag 1-{cf.MAX_LAG}). Up to {inputs['reps']} replicates per cell, "
                   f"{inputs['n_perm']} stratified permutations each, seed {inputs['seed']}.")
    S["settings"] = inputs
    S["headline"], S["notes"] = headline(S, C)
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S, C))
    paths = write_figure(S, C, grid, out, figures)
    log(f"wrote {out}/summary.json, REPORT.md, grid.csv; figure {[str(p) for p in paths]}")
    for h in S["headline"]:
        log(h)
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", default=cf.DEFAULT_LABELS)
    ap.add_argument("--steps", default=cf.DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=cf.DEFAULT_FIGURES, help="also write the figure PDF here ('' to skip)")
    ap.add_argument("--reps", type=int, default=100)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--n-perm", type=int, default=200)
    ap.add_argument("--gammas", type=float, nargs="+", default=list(GAMMAS))
    ap.add_argument("--noises", type=float, nargs="+", default=list(NOISES))
    ap.add_argument("--contents", nargs="+", default=list(CONTENTS), choices=CONTENTS)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--redraw", action="store_true", help="re-summarize and redraw from --out/grid.csv")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logf = open(out / "run.log", "a")

    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    if a.redraw:
        t0 = time.time()
        D = cf.load_pilot(a.labels, a.steps)
        E = prepare(D["steps"], seed=a.seed, log=log)
        grid = pd.read_csv(out / "grid.csv")
        prev = json.loads((out / "summary.json").read_text()).get("settings", {}) if (out / "summary.json").exists() else {}
        finish(E, grid, out, a.figures or None, t0=t0, log=log,
               inputs=prev or dict(labels=a.labels, steps=a.steps, reps=a.reps, n_perm=a.n_perm, seed=a.seed, jobs=a.jobs))
        return 0
    run(a.labels, a.steps, out, a.figures or None, reps=a.reps, jobs=a.jobs, n_perm=a.n_perm, gammas=a.gammas,
        noises=a.noises, contents=a.contents, seed=a.seed, log=log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
