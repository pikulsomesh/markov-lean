"""How much of the whole-proof vs one-goal gap can label noise explain, and how does ``rho_wp`` depend on the lag?

    python -m markov_lean.noise_lag --out results/robustness/noise_lag --figures paper/figures

No API call.  Inputs: the pilot steps and Claude labels (``data/repro``) and the Step judge's labels
(``data/repro/error_persistence``: whole proof per call ``#batched``, one goal per call with the theorem name and
statement hidden ``#one_goal_bare``, and one goal per call with them shown ``#one_goal`` on 300 of the proofs).

The order statistic is ``confound``'s within-proof matched ratio ``rho_wp``: the adjacent switch rate over the
switch rate of far pairs (lag 3 to 10) of the same proof in the same goal-similarity cell (all three similarity
measures).  The Step judge gives 1.017 labelling one goal per call and 0.867 reading whole proofs on the same
15,258 steps; one-goal labels switch area far more often, and independent label noise pulls ``rho_wp`` towards 1.

**Part 1: noise-matched comparison.**  Independent noise is added to the whole-proof labels (and, separately, to
the Claude consensus labels on the 11,701 steps the consensus also labels): each step's label is replaced, with
probability ``q``, by the label of a random step: from all steps (*marginal*), from the same proof (*per proof*), or
the one-goal label of a random step of the same proof (*per proof, one-goal labels*: noise that lands where the
one-goal labels go).  A configuration whose target is out of reach even at ``q = 1`` is reported as not reached.  ``q`` is set so that one statistic of the noised labels equals the one-goal
labels' value, in expectation (closed form, so no search noise): the far-pair (lag 3 to 10) switch rate, the
adjacent switch rate, or the share of steps whose label differs from the one-goal label's (a disagreement of the
noised labels with the clean ones equal to the whole-proof vs one-goal disagreement, which treats all of that
disagreement as one-goal noise).  ``rho_wp`` is recomputed on ``--reps`` seeded replicates (mean and 2.5-97.5%
range over replicates), and the share of the gap ``(rho_noised - rho_clean) / (rho_one_goal - rho_clean)`` gets
a 95% interval from proof bootstrap resamples (the noised ratio there is the replicate-mean numerator over the
replicate-mean denominator, per proof).

The reverse direction: each step has one names-hidden one-goal judgment, so there is no repeated judgment of the
same request.  The 300 proofs that were also labelled one goal per call with the theorem shown give a second,
independent one-goal call for about 5,200 steps.  Two uses: (i) ``rho_wp`` on the pairs whose two steps got the
same area from both one-goal calls; (ii) a moment correction: under independent noise with a replacement
distribution equal to the label distribution, noise adds the same amount ``d`` to every switch rate, where ``d``
is the disagreement rate of two independent calls, so ``rho_denoised = (a - d) / (f - d)`` with ``a`` and ``f``
the matched adjacent and far rates.  The two calls differ in what they show, so ``d`` overstates the call-to-call
noise and the correction is an upper bound on what noise removal can do.

**Part 2: rho_wp by lag and the matched subset.**  ``rho_wp`` with lag-``k`` pairs in place of adjacent pairs,
``k = 1..10``, against far pairs of lags 3 to 10 other than ``k`` (``k = 1`` is the headline statistic); as a
sensitivity, against a fixed band of lags 11 to 20 that excludes every ``k`` (pairs up to lag 20, cells re-cut on
them).  For the Claude consensus on the whole pilot (the headline population), the Step whole-proof and one-goal
labels on their 15,258 steps, and all three on the 11,701 common steps.  Then the adjacent pairs that enter
``rho_wp`` (their proof x cell stratum has a far pair) against those that do not, for the consensus on the whole
pilot: proof length, position in the proof, goal similarity, area mix and switch rate, with proof-bootstrap
intervals.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``noise.csv``, ``lag.csv``, ``matched_subset.csv``,
``matched_by_similarity.csv``, ``run.log``, ``noise_lag.{pdf,png}`` (and ``--figures/fig_noise_lag.pdf``).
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
from scipy import sparse
from scipy.optimize import brentq

from . import confound as C
from .expert_labels import norm_code
from .context_free import interval, proof_bootstrap

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_EXTRA = "data/repro/error_persistence"
DEFAULT_OUT = "results/robustness/noise_lag"
DEFAULT_FIGURES = "paper/figures"
STEP = "nim/stepfun-ai/step-5-preview"
FAR = (3, 10)
LONG_FAR = (11, 20)
LAGS = tuple(range(1, 11))
TARGETS = ("far", "adjacent", "disagreement")
DISTS = ("marginal", "per_proof", "per_proof_one_goal")
TARGET_TEXT = {"far": "far-pair switch rate", "adjacent": "adjacent switch rate",
               "disagreement": "disagreement with clean labels"}
DIST_TEXT = {"marginal": "all steps", "per_proof": "same proof", "per_proof_one_goal": "same proof, one-goal labels"}
DIST_SHORT = {"marginal": "all steps", "per_proof": "same proof", "per_proof_one_goal": "proof, 1-goal"}
NAMES = {"batched": "Step, whole proof", "one_goal_bare": "Step, one goal", "consensus": "Claude consensus",
         "one_goal_stmt": "Step, one goal, theorem shown"}


# --------------------------------------------------------------------------- data


def _step_labels(path: Path, suffix: str, name: str) -> pd.DataFrame:
    lab = pd.read_parquet(path)
    lab = lab[(lab["step"] >= 0) & lab["judge"].astype(str).str.endswith(suffix)]
    lab = lab.assign(proof_id=lab["proof_id"].astype(str), step=lab["step"].astype("int64"))
    lab = lab.drop_duplicates(["proof_id", "step"])
    return lab.assign(**{name: lab["msc"].map(norm_code)})[["proof_id", "step", name]]


def load(labels: str = DEFAULT_LABELS, steps: str = DEFAULT_STEPS, extra: str = DEFAULT_EXTRA) -> dict:
    """The pilot steps with the consensus (``full``), and the one-goal sample's steps with the Step judge's labels
    (``sample``), each in (proof, step) order, as ``calibration.run_one_goal`` builds them."""
    D = C.load_pilot(labels, steps, None)
    full = D["steps"]
    extra = Path(extra)
    bare = pd.read_parquet(extra / "step_one_goal_bare_labels.parquet")
    proofs = set(bare["proof_id"].astype(str))          # the 1,000-proof sample: every proof has one-goal labels
    st = full[full["proof_id"].isin(proofs)].reset_index(drop=True)
    for suffix, name, f in (("#batched", "batched", "step_one_goal_bare_labels.parquet"),
                            ("#one_goal_bare", "one_goal_bare", "step_one_goal_bare_labels.parquet"),
                            ("#one_goal", "one_goal_stmt", "step_one_goal_labels.parquet")):
        if (extra / f).exists():
            st = st.merge(_step_labels(extra / f, suffix, name), on=["proof_id", "step"], how="left")
        else:
            st[name] = None
    return {"full": full, "sample": st, "judge_used": D["judge_used"]}


def design(steps: pd.DataFrame, cols: list[str], M: dict, max_lag: int = C.MAX_LAG,
           extra_cols: tuple[str, ...] = ()) -> SimpleNamespace:
    """Pairs of the steps every labeller in ``cols`` labelled (same pairs and cells for all), with each labeller's
    areas as integer codes over the design's rows.  ``extra_cols`` are carried along (codes, -1 where missing)
    without restricting the rows."""
    common = steps[cols].notna().all(axis=1).to_numpy()
    ref = C.Pairs(steps, np.where(common, steps[cols[0]].to_numpy(object), None), M, max_lag=max_lag)
    rows = ref.rows
    raw = {c: steps[c].to_numpy(object)[rows] for c in list(cols) + list(extra_cols)}
    seen = np.unique(np.concatenate([np.asarray(x[pd.notna(x)], dtype=str) for x in raw.values()]))
    codes = {}
    for c, x in raw.items():
        ok = pd.notna(x)
        k = np.full(len(x), -1, np.int64)
        k[ok] = np.searchsorted(seen, np.asarray(x[ok], dtype=str))
        codes[c] = k
    starts = np.searchsorted(ref.pidx, np.arange(ref.P))
    return SimpleNamespace(n_common=int(common.sum()), I=ref.I, J=ref.J, lag=ref.lag, proof=ref.proof, pidx=ref.pidx, P=ref.P,
                           length=ref.length, starts=starts, cell=ref.cells("all3"), codes=codes, areas=seen,
                           rows=rows, pairs=ref, proof_ids=ref.proof_ids, max_lag=max_lag)


def switches(d, codes: np.ndarray) -> np.ndarray:
    """Switch indicator of every pair for one labelling (rows in design order); ``codes`` may be ``(R, n)``."""
    codes = np.asarray(codes)
    return (codes[..., d.I] != codes[..., d.J]).astype(np.float32)


# --------------------------------------------------------------------------- matched ratio as a linear map


class Matcher:
    """``rho_wp`` for a fixed design, set of "near" pairs (``adj``) and reference pairs (``far``).  Strata are
    proof x cell; only strata with both kinds count.  The per-proof numerator ``A`` and denominator ``F`` are
    linear in the switch indicators, so they are two sparse maps; ``confound.matched_ratio`` gives the same."""

    def __init__(self, d, adj: np.ndarray, far: np.ndarray):
        adj = np.asarray(adj, bool)
        far = np.asarray(far, bool) & ~adj
        idx = np.flatnonzero(adj | far)
        a = adj[idx]
        s = C._strata(d.proof[idx], d.cell[idx]) if len(idx) else np.zeros(0, np.int64)
        S = int(s.max()) + 1 if len(s) else 0
        na = np.bincount(s, weights=a.astype(float), minlength=S)
        nf = np.bincount(s, weights=(~a).astype(float), minlength=S)
        ok = (na > 0) & (nf > 0)
        sp = np.zeros(S, np.int64)
        sp[s] = d.proof[idx]
        keep = ok[s] if len(s) else np.zeros(0, bool)
        pr = d.proof[idx]
        wa = np.where(a & keep, 1.0, 0.0)
        wf = np.where(~a & keep, na[s] / np.maximum(nf[s], 1), 0.0) if len(s) else np.zeros(0)
        n = len(idx)
        self.idx = idx
        self.GA = sparse.csr_matrix((wa, (np.arange(n), pr)), shape=(n, d.P))
        self.GF = sparse.csr_matrix((wf, (np.arange(n), pr)), shape=(n, d.P))
        self.N = np.bincount(sp[ok], weights=na[ok], minlength=d.P)        # matched near pairs per proof
        self.n_near = int(a.sum())
        self.matched = np.zeros(len(d.I), bool)                            # near pairs that enter the ratio
        self.matched[idx[a & keep]] = True
        self.near = adj

    def parts(self, sw: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        x = np.asarray(sw, float)[..., self.idx]
        if x.ndim == 1:
            return self.GA.T @ x, self.GF.T @ x
        return (self.GA.T @ x.T).T, (self.GF.T @ x.T).T

    def ratio(self, sw: np.ndarray) -> float:
        A, F = self.parts(sw)
        return float(A.sum() / F.sum()) if F.sum() > 0 else float("nan")

    def summary(self, sw: np.ndarray, W: np.ndarray | None = None) -> dict:
        A, F = self.parts(sw)
        N = self.N.sum()
        out = {"ratio": float(A.sum() / F.sum()) if F.sum() > 0 else float("nan"),
               "n_near": self.n_near, "n_near_matched": int(N), "coverage": float(N / max(self.n_near, 1)),
               "n_proofs_matched": int((self.N > 0).sum()),
               "near_rate": float(A.sum() / max(N, 1)), "far_rate": float(F.sum() / max(N, 1))}
        if W is not None:
            out["ci"] = interval(boot_ratio(W, A, F))
        return out


def boot_ratio(W: np.ndarray, A: np.ndarray, F: np.ndarray) -> np.ndarray:
    num, den = W @ A, W @ F
    return num / np.where(den > 0, den, np.nan)


def lag_masks(d, k: int, band: tuple[int, int] = FAR, exclude: bool = True) -> tuple[np.ndarray, np.ndarray]:
    near = d.lag == k
    far = (d.lag >= band[0]) & (d.lag <= band[1])
    if exclude:
        far &= d.lag != k
    return near, far


# --------------------------------------------------------------------------- noise


def pi_terms(d, codes: np.ndarray, dist: str, source: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Per row: the replacement distribution's mass on the row's own label, and that distribution's sum of
    squares (the chance two independent draws agree).  Draws come from ``source`` (default ``codes``): over all
    rows (``marginal``) or over the row's proof (``per_proof``, ``per_proof_one_goal``)."""
    source = codes if source is None else source
    K = int(max(codes.max(), source.max())) + 1
    if dist == "marginal":
        p = np.bincount(source, minlength=K) / len(source)
        return p[codes], np.full(len(codes), float((p ** 2).sum()))
    if dist in ("per_proof", "per_proof_one_goal"):
        c = np.bincount(d.pidx * K + source, minlength=d.P * K).reshape(d.P, K) / d.length[:, None]
        return c[d.pidx, codes], (c ** 2).sum(1)[d.pidx]
    raise ValueError(dist)


def expected_switch(d, codes: np.ndarray, dist: str, q: float, mask: np.ndarray | None = None,
                    source: np.ndarray | None = None) -> np.ndarray:
    """Expected switch of each pair after independent replacement with probability ``q``: kept-kept switches as
    before; one replaced, a switch unless the draw hits the other's label; both replaced, unless the draws agree."""
    own, s2 = pi_terms(d, codes, dist, source)
    I, J = (d.I, d.J) if mask is None else (d.I[mask], d.J[mask])
    dd = (codes[I] != codes[J]).astype(float)
    return (1 - q) ** 2 * dd + q * (1 - q) * (2 - own[I] - own[J]) + q ** 2 * (1 - s2[I])


def expected_stat(d, codes: np.ndarray, dist: str, target: str, q: float, source: np.ndarray | None = None) -> float:
    if target == "disagreement":
        own, _ = pi_terms(d, codes, dist, source)
        return float(q * (1 - own).mean())
    return float(expected_switch(d, codes, dist, q, target_mask(d, target), source).mean())


def target_mask(d, target: str) -> np.ndarray:
    if target == "adjacent":
        return d.lag == 1
    if target == "far":
        return (d.lag >= FAR[0]) & (d.lag <= FAR[1])
    raise ValueError(target)


def observed_stat(d, codes: np.ndarray, target: str, clean: np.ndarray | None = None) -> float:
    if target == "disagreement":
        return float((codes != clean).mean())
    return float(switches(d, codes)[target_mask(d, target)].mean())


def calibrate(d, codes: np.ndarray, dist: str, target: str, value: float,
              source: np.ndarray | None = None) -> tuple[float, bool]:
    """The replacement probability at which the expected statistic equals ``value`` (``(1, False)`` when even
    full replacement falls short)."""
    f = lambda q: expected_stat(d, codes, dist, target, q, source) - value  # noqa: E731
    if f(0.0) >= 0:
        return 0.0, True
    if f(1.0) < 0:
        return 1.0, False
    return float(brentq(f, 0.0, 1.0, xtol=1e-10)), True


def noisy(d, codes: np.ndarray, q: float, dist: str, rng: np.random.Generator, reps: int,
          source: np.ndarray | None = None) -> np.ndarray:
    """``(reps, n)`` labellings: each label replaced with probability ``q`` by the ``source`` label (default: the
    same labelling) of a random step: any step, or one of the same proof."""
    source = codes if source is None else source
    n = len(codes)
    out = np.tile(codes, (reps, 1))
    m = rng.random((reps, n)) < q
    r, i = np.nonzero(m)
    if dist == "marginal":
        src = rng.integers(0, n, len(i))
    else:
        p = d.pidx[i]
        src = d.starts[p] + np.floor(rng.random(len(i)) * d.length[p]).astype(np.int64)
    out[r, i] = source[src]
    return out


def noise_config(d, clean: str, ref: str, W: np.ndarray, dist: str, target: str, *, reps: int, seed: int,
                 chunk: int = 50, value: float | None = None) -> dict:
    """Noise added to labeller ``clean`` until ``target`` matches labeller ``ref``; ``rho_wp`` over replicates and
    the share of the ``clean``-``ref`` gap it closes.  ``value`` overrides the target value (default: ``ref``'s),
    and then gets its own random stream."""
    m = Matcher(d, d.lag == 1, (d.lag >= FAR[0]) & (d.lag <= FAR[1]))
    cx, rx = d.codes[clean], d.codes[ref]
    given = value is not None
    value = float(value) if given else observed_stat(d, rx, target, cx)
    source = rx if dist == "per_proof_one_goal" else cx
    q, reached = calibrate(d, cx, dist, target, value, source)
    rng = np.random.default_rng([seed, TARGETS.index(target), DISTS.index(dist)] + ([1] if given else []))
    As, Fs, stats = [], [], {"adjacent": [], "far": [], "disagreement": []}
    for start in range(0, reps, chunk):
        L = noisy(d, cx, q, dist, rng, min(chunk, reps - start), source)
        sw = switches(d, L)
        A, F = m.parts(sw)
        As.append(A), Fs.append(F)
        stats["adjacent"] += list(sw[:, d.lag == 1].mean(1))
        stats["far"] += list(sw[:, target_mask(d, "far")].mean(1))
        stats["disagreement"] += list((L != cx).mean(1))
    A, F = np.vstack(As), np.vstack(Fs)
    rho = A.sum(1) / F.sum(1)
    Ac, Fc = m.parts(switches(d, cx))
    Ar, Fr = m.parts(switches(d, rx))
    Ab, Fb = A.mean(0), F.mean(0)
    bc, br, bn = boot_ratio(W, Ac, Fc), boot_ratio(W, Ar, Fr), boot_ratio(W, Ab, Fb)
    rc, rr = Ac.sum() / Fc.sum(), Ar.sum() / Fr.sum()
    share = (rho.mean() - rc) / (rr - rc)
    return {"clean": clean, "ref": ref, "dist": dist, "target": target, "target_value": value, "q": q,
            "reached": reached, "reps": reps,
            "achieved": {k: float(np.mean(v)) for k, v in stats.items()},
            "rho_clean": float(rc), "rho_clean_ci": interval(bc), "rho_ref": float(rr), "rho_ref_ci": interval(br),
            "rho_noised_mean": float(rho.mean()), "rho_noised_range": interval(rho),
            "rho_noised_expected": float(Ab.sum() / Fb.sum()), "rho_noised_ci": interval(bn),
            "shift": float(rho.mean() - rc), "shift_ci": interval(bn - bc),
            "gap_left": float(rr - rho.mean()), "gap_left_ci": interval(br - bn),
            "share": float(share), "share_ci": interval((bn - bc) / (br - bc)),
            "share_full_noise": float((1 - rc) / (rr - rc)), "share_full_noise_ci": interval((1 - bc) / (br - bc))}


def denoise(d, W: np.ndarray, one: str = "one_goal_bare", second: str = "one_goal_stmt", clean: str = "batched") -> dict:
    """The reverse direction, from the second one-goal call on part of the steps."""
    m = Matcher(d, d.lag == 1, (d.lag >= FAR[0]) & (d.lag <= FAR[1]))
    o, s2, b = d.codes[one], d.codes[second], d.codes[clean]
    have = s2 >= 0
    dis = np.bincount(d.pidx[have], weights=(o[have] != s2[have]).astype(float), minlength=d.P)
    nn = np.bincount(d.pidx[have], minlength=d.P).astype(float)
    dd = float(dis.sum() / nn.sum())
    db = (W @ dis) / (W @ nn)
    A, F = m.parts(switches(d, o))
    N = m.N
    Ab, Fb = A - N * dd, F - N * dd
    rho = float(Ab.sum() / Fb.sum())
    boot = ((W @ A) - (W @ N) * db) / ((W @ F) - (W @ N) * db)
    Ac, Fc = m.parts(switches(d, b))
    bc = boot_ratio(W, Ac, Fc)
    bo = boot_ratio(W, A, F)
    out = {"steps_with_second_call": int(have.sum()), "proofs_with_second_call": int((nn > 0).sum()),
           "disagreement_two_calls": dd, "disagreement_two_calls_ci": interval(db),
           "agreement_clean_vs_one": float((o == b).mean()),
           "rho_one": float(A.sum() / F.sum()), "rho_one_ci": interval(bo),
           "matched_adjacent_rate": float(A.sum() / N.sum()), "matched_far_rate": float(F.sum() / N.sum()),
           "rho_denoised": rho, "rho_denoised_ci": interval(boot),
           "gap_denoised": float(rho - Ac.sum() / Fc.sum()), "gap_denoised_ci": interval(boot - bc),
           "gap": float(A.sum() / F.sum() - Ac.sum() / Fc.sum()), "gap_ci": interval(bo - bc)}
    # pairs whose two steps both got the same area from both one-goal calls
    agree = have & (o == s2)
    both = have[d.I] & have[d.J]
    keep_agree = agree[d.I] & agree[d.J]
    for name, keep in (("pairs_both_second_call", both), ("pairs_both_agree", keep_agree)):
        mk = Matcher(d, (d.lag == 1) & keep, (d.lag >= FAR[0]) & (d.lag <= FAR[1]) & keep)
        r = {}
        for lab, x in ((clean, b), (one, o), (second, s2)):
            r[lab] = mk.summary(switches(d, x), W)
        r["paired_clean_over_one"] = _paired(mk, switches(d, b), switches(d, o), W)
        out[name] = r
    return out


def _paired(m: Matcher, sw1: np.ndarray, sw2: np.ndarray, W: np.ndarray) -> dict:
    A1, F1 = m.parts(sw1)
    A2, F2 = m.parts(sw2)
    return {"ratio": float((A1.sum() / F1.sum()) / (A2.sum() / F2.sum())),
            "ci": interval(boot_ratio(W, A1, F1) / boot_ratio(W, A2, F2))}


# --------------------------------------------------------------------------- lag profile and matched subset


def lag_profile(d, W: np.ndarray, labellers: list[str], band: tuple[int, int] = FAR, exclude: bool = True,
                lags=LAGS) -> list[dict]:
    rows = []
    for k in lags:
        near, far = lag_masks(d, k, band, exclude)
        if not near.any() or not far.any():
            continue
        m = Matcher(d, near, far)
        for lab in labellers:
            r = m.summary(switches(d, d.codes[lab]), W)
            rows.append({"labeller": lab, "lag": k, "reference": f"{band[0]}-{band[1]}" + (" except k" if exclude
                         and band[0] <= k <= band[1] else ""), **{x: r[x] for x in ("ratio", "n_near", "n_near_matched",
                         "coverage", "n_proofs_matched", "near_rate", "far_rate")},
                         "lo": r["ci"][0], "hi": r["ci"][1]})
    return rows


def _boot_mean(W: np.ndarray, proof: np.ndarray, x: np.ndarray, P: int) -> tuple[float, list[float]]:
    s = np.bincount(proof, weights=x.astype(float), minlength=P)
    n = np.bincount(proof, minlength=P).astype(float)
    return float(s.sum() / n.sum()), interval((W @ s) / (W @ n))


def matched_subset(d, W: np.ndarray, lab: str = "consensus", top: int = 6) -> dict:
    """Adjacent pairs that enter ``rho_wp`` (matched) against those that do not."""
    m = Matcher(d, d.lag == 1, (d.lag >= FAR[0]) & (d.lag <= FAR[1]))
    adj = d.lag == 1
    I = d.I[adj]
    proof = d.proof[adj]
    mt = m.matched[adj]
    pr = d.pairs
    sw = switches(d, d.codes[lab])[adj]
    L = d.length[proof]
    pos = (I - d.starts[proof]) / np.maximum(L - 1, 1)
    feats = {"switch rate": sw, "labelled length of the proof": L.astype(float),
             "relative position in the proof (0 first, 1 last)": pos,
             "full-goal cosine distance": pr.dfull[adj], "last-target cosine distance": pr.dtarg[adj],
             "target token Jaccard": pr.jac[adj], "identical target": pr.identical[adj].astype(float),
             "structural tactic": pr.structural[adj].astype(float)}
    rows = []
    for name, x in feats.items():
        r = {"feature": name}
        for g, sel in (("matched", mt), ("unmatched", ~mt)):
            v, ci = _boot_mean(W, proof[sel], x[sel], d.P)
            r[g], r[g + "_lo"], r[g + "_hi"] = v, ci[0], ci[1]
        sm = np.bincount(proof[mt], weights=x[mt].astype(float), minlength=d.P)
        nm = np.bincount(proof[mt], minlength=d.P).astype(float)
        su = np.bincount(proof[~mt], weights=x[~mt].astype(float), minlength=d.P)
        nu = np.bincount(proof[~mt], minlength=d.P).astype(float)
        diff = (W @ sm) / (W @ nm) - (W @ su) / (W @ nu)
        r["difference"] = r["matched"] - r["unmatched"]
        r["difference_lo"], r["difference_hi"] = interval(diff)
        rows.append(r)
    # area mix of the first step of the pair
    a = d.codes[lab][I]
    K = len(d.areas)
    pm = np.bincount(a[mt], minlength=K) / max(mt.sum(), 1)
    pu = np.bincount(a[~mt], minlength=K) / max((~mt).sum(), 1)
    order = np.argsort(-(pm + pu))[:top]
    areas = [{"area": str(d.areas[k]), "matched": float(pm[k]), "unmatched": float(pu[k])} for k in order]
    tvd = 0.5 * np.abs(pm - pu).sum()
    tv_boot = []
    rng = np.random.default_rng(5)
    for w in W[: min(len(W), 500)]:
        ww = w[proof]
        bm = np.bincount(a[mt], weights=ww[mt], minlength=K)
        bu = np.bincount(a[~mt], weights=ww[~mt], minlength=K)
        tv_boot.append(0.5 * np.abs(bm / bm.sum() - bu / bu.sum()).sum())
    del rng
    # coverage by goal-similarity decile and by proof length
    dec = C.qbin(pr.dfull[adj], 10)
    by_sim = []
    for b in range(int(dec.max()) + 1):
        sel = dec == b
        by_sim.append({"decile": b + 1, "n": int(sel.sum()), "dfull_median": float(np.median(pr.dfull[adj][sel])),
                       "coverage": float(mt[sel].mean()),
                       "switch_matched": float(sw[sel & mt].mean()) if (sel & mt).any() else float("nan"),
                       "switch_unmatched": float(sw[sel & ~mt].mean()) if (sel & ~mt).any() else float("nan")})
    lbins = [(2, 7), (8, 11), (12, 15), (16, 23), (24, 10 ** 6)]
    by_len = [{"length": f"{lo}-{hi}" if hi < 10 ** 6 else f"{lo}+", "n": int(((L >= lo) & (L <= hi)).sum()),
               "coverage": float(mt[(L >= lo) & (L <= hi)].mean()) if ((L >= lo) & (L <= hi)).any() else float("nan")}
              for lo, hi in lbins]
    proofs_with = np.bincount(proof[mt], minlength=d.P) > 0
    return {"labeller": lab, "n_adjacent": int(adj.sum()), "n_matched": int(mt.sum()), "coverage": float(mt.mean()),
            "n_proofs": int(d.P), "n_proofs_with_matched": int(proofs_with.sum()),
            "rho_wp": m.summary(switches(d, d.codes[lab]), W),
            "features": rows, "areas": areas, "area_tvd": float(tvd), "area_tvd_ci": interval(np.array(tv_boot)),
            "by_similarity": by_sim, "by_length": by_len}


# --------------------------------------------------------------------------- report


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{round(float(x), d) + 0.0:.{d}f}"


def _ci(c, d=3):
    return f"[{_f(c[0], d)}, {_f(c[1], d)}]"


def _pct(x, d=1):
    return f"{100 * x:.{d}f}%"


def report(S: dict) -> str:
    L = ["# Label noise, lag profile and the matched subset of rho_wp", "", S["inputs"], ""]
    L += ["## 1. Noise-matched comparison", "",
          "Independent noise added to the clean labels: each label replaced with probability q by the label of a random "
          "step (marginal: any step of the set; per proof: a step of the same proof).  q is set in closed form so that the "
          "expected value of the matching target equals the one-goal labels' value.  rho_wp over "
          f"{S['reps']} seeded replicates (mean, 2.5-97.5% range over replicates); 95% intervals from "
          f"{S['n_boot']} proof bootstrap resamples (noised ratio: replicate-mean numerator over denominator per proof).  "
          "Share of gap = (rho noised - rho clean) / (rho one goal - rho clean); 'all noise' is the share reached at "
          "q = 1 (labels drawn at random, rho_wp = 1 in expectation), the most independent noise can explain.  "
          "The far-pair switch rate is the main matching target: independent noise raises the switch rate at every lag, "
          "while reading neighbouring goals should act mostly on near pairs, so the far rate is the statistic least "
          "shaped by the effect being measured.  The adjacent rate is the statistic the noise concern is stated in.  The disagreement "
          "target treats every whole-proof vs one-goal disagreement as noise and overshoots the one-goal switch rates, "
          "so it is an upper bound.", ""]
    for key, title in (("step", "Step whole proof vs Step one goal"), ("cons", "Claude consensus vs Step one goal")):
        N = S["noise"][key]
        b = N["base"]
        L += [f"### {title} ({b['steps']:,} steps, {b['proofs']} proofs)", "",
              f"Steps labelled by both: {b['steps']:,} ({b['steps_in_pairs']:,} in proofs with two or more).  "
              f"Clean rho_wp {_f(b['rho_clean'])} {_ci(b['rho_clean_ci'])}; one goal {_f(b['rho_ref'])} "
              f"{_ci(b['rho_ref_ci'])}; gap {_f(b['gap'])} {_ci(b['gap_ci'])}.  Clean labels: adjacent switch "
              f"{_pct(b['clean_adjacent'])}, far switch {_pct(b['clean_far'])}; one goal: adjacent "
              f"{_pct(b['ref_adjacent'])}, far {_pct(b['ref_far'])}; step disagreement {_pct(b['disagreement'])}.", "",
              "| target | noise from | q | adjacent / far switch, disagreement after noise | rho_wp mean [2.5-97.5% of replicates] | rho_wp [95% CI] | share of gap [95% CI] | gap left [95% CI] |",
              "|---|---|---|---|---|---|---|---|"]
        for r in N["configs"]:
            a = r["achieved"]
            if not r["reached"]:
                L.append(f"| {TARGET_TEXT[r['target']]} = {_pct(r['target_value'])} | {DIST_TEXT[r['dist']]} | "
                         f"not reached: q = 1 gives {_pct(a['adjacent'])} / {_pct(a['far'])}, {_pct(a['disagreement'])} "
                         "| | | | |")
                continue
            L.append(f"| {TARGET_TEXT[r['target']]} = {_pct(r['target_value'])} | {DIST_TEXT[r['dist']]} | "
                     f"{_f(r['q'])} | {_pct(a['adjacent'])} / {_pct(a['far'])}, {_pct(a['disagreement'])} | "
                     f"{_f(r['rho_noised_mean'])} {_ci(r['rho_noised_range'])} | {_f(r['rho_noised_expected'])} "
                     f"{_ci(r['rho_noised_ci'])} | {_pct(r['share'], 0)} {_ci([100 * x for x in r['share_ci']], 0)} | "
                     f"{_f(r['gap_left'])} {_ci(r['gap_left_ci'])} |")
        r0 = N["configs"][0]
        L += ["", f"All noise (q = 1): share {_pct(r0['share_full_noise'], 0)} "
                  f"{_ci([100 * x for x in r0['share_full_noise_ci']], 0)}.", ""]
    dn = S["denoise"]
    L += ["### Reverse direction: one-goal labels with a second call", "",
          "No step has two names-hidden one-goal judgments.  A second, independent one-goal call (the same judge with "
          f"the theorem name and statement shown) exists for {dn['steps_with_second_call']:,} of the steps "
          f"({dn['proofs_with_second_call']} proofs).  The two calls disagree on {_pct(dn['disagreement_two_calls'])} "
          f"{_ci([100 * x for x in dn['disagreement_two_calls_ci']], 1)} of steps; the whole-proof and names-hidden "
          f"one-goal labels disagree on {_pct(1 - dn['agreement_clean_vs_one'])}.", "",
          f"- Moment correction (noise adds d = the two-call disagreement to every switch rate): one-goal rho_wp "
          f"{_f(dn['rho_one'])} {_ci(dn['rho_one_ci'])} becomes {_f(dn['rho_denoised'])} {_ci(dn['rho_denoised_ci'])}"
          f" (matched adjacent rate {_pct(dn['matched_adjacent_rate'])}, far {_pct(dn['matched_far_rate'])}, both less d).  "
          f"Gap to the whole-proof labels {_f(dn['gap'])} {_ci(dn['gap_ci'])} before, {_f(dn['gap_denoised'])} "
          f"{_ci(dn['gap_denoised_ci'])} after.  The calls differ in what they show, so d overstates call-to-call noise "
          "and this is the largest correction independent noise allows; it moves the ratio away from 1, as removing "
          "independent noise always does.", ""]
    L += ["| pairs | labeller | matched adjacent pairs | proofs | rho_wp [95% CI] |", "|---|---|---|---|---|"]
    for key, title in (("pairs_both_second_call", "both steps have a second call"),
                       ("pairs_both_agree", "both steps: the two one-goal calls agree")):
        for lab in ("batched", "one_goal_bare", "one_goal_stmt"):
            if key == "pairs_both_agree" and lab == "one_goal_stmt":
                continue                                  # the same labels as the names-hidden call on these pairs
            r = dn[key][lab]
            L.append(f"| {title} | {NAMES[lab]} | {r['n_near_matched']:,} | {r['n_proofs_matched']} | "
                     f"{_f(r['ratio'])} {_ci(r['ci'])} |")
        p = dn[key]["paired_clean_over_one"]
        L.append(f"| {title} | whole proof / one goal | | | {_f(p['ratio'])} {_ci(p['ci'])} |")
    L += ["", "## 2. rho_wp by lag", "",
          "Lag-k pairs in place of adjacent pairs; reference: far pairs of the same proof and cell at lags 3-10 other "
          "than k (k = 1 is the headline statistic), and a fixed band of lags 11-20 (pairs up to lag 20; cells re-cut "
          f"on them).  95% intervals from {S['n_boot']} proof bootstrap resamples.", ""]
    lag = pd.DataFrame(S["lag"])
    for band in lag["band"].unique():
        sub = lag[lag["band"] == band]
        L += [f"### Reference {band}", "", "| set | labeller | " + " | ".join(f"k={k}" for k in LAGS) + " |",
              "|---|---|" + "---|" * len(LAGS)]
        for (setname, lab), g in sub.groupby(["set", "labeller"], sort=False):
            g = g.set_index("lag")
            cells = [f"{_f(g.loc[k, 'ratio'], 2)} {_ci([g.loc[k, 'lo'], g.loc[k, 'hi']], 2)}" if k in g.index else "" for k in LAGS]
            L.append(f"| {setname} | {NAMES[lab]} | " + " | ".join(cells) + " |")
        cov = sub.groupby(["set", "lag"])["coverage"].first().unstack()
        L += ["", "Coverage (share of lag-k pairs with a matched reference pair): " + "; ".join(
            f"{s}: " + ", ".join(f"{_pct(cov.loc[s, k], 0)}" for k in LAGS if k in cov.columns) for s in cov.index), ""]
    ms = S["matched"]
    L += ["## 3. The matched subset (Claude consensus, whole pilot)", "",
          f"rho_wp uses {ms['n_matched']:,} of {ms['n_adjacent']:,} adjacent pairs ({_pct(ms['coverage'])}), from "
          f"{ms['n_proofs_with_matched']:,} of {ms['n_proofs']:,} proofs; rho_wp {_f(ms['rho_wp']['ratio'])} "
          f"{_ci(ms['rho_wp']['ci'])}.  Means per adjacent pair with 95% proof-bootstrap intervals.", "",
          "| feature | matched | unmatched | matched - unmatched |", "|---|---|---|---|"]
    for r in ms["features"]:
        L.append(f"| {r['feature']} | {_f(r['matched'])} {_ci([r['matched_lo'], r['matched_hi']])} | "
                 f"{_f(r['unmatched'])} {_ci([r['unmatched_lo'], r['unmatched_hi']])} | {_f(r['difference'])} "
                 f"{_ci([r['difference_lo'], r['difference_hi']])} |")
    L += ["", f"Area of the pair's first step (most common areas; total variation distance between the two mixes "
              f"{_f(ms['area_tvd'])} {_ci(ms['area_tvd_ci'])}):", "", "| area | matched | unmatched |", "|---|---|---|"]
    for a in ms["areas"]:
        L.append(f"| {a['area']} | {_pct(a['matched'])} | {_pct(a['unmatched'])} |")
    L += ["", "Coverage by decile of the pair's full-goal cosine distance (1 = most similar):", "",
          "| decile | pairs | median distance | coverage | switch, matched | switch, unmatched |", "|---|---|---|---|---|---|"]
    for r in ms["by_similarity"]:
        L.append(f"| {r['decile']} | {r['n']:,} | {_f(r['dfull_median'])} | {_pct(r['coverage'], 0)} | "
                 f"{_pct(r['switch_matched'])} | {_pct(r['switch_unmatched'])} |")
    L += ["", "Coverage by labelled proof length: " + "; ".join(f"{r['length']}: {_pct(r['coverage'], 0)} "
                                                              f"({r['n']:,} pairs)" for r in ms["by_length"]), ""]
    L += [f"Run time {S['seconds']:.0f} s.", ""]
    return "\n".join(L)


# --------------------------------------------------------------------------- figure


def draw(S: dict):
    import matplotlib.pyplot as plt

    from . import style

    with style.context():
        fig = plt.figure(figsize=(style.TEXT_WIDTH, 5.0), layout="constrained")
        gs = fig.add_gridspec(2, 2)
        axes = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 0]),
                fig.add_subplot(gs[1, 1])]
        short = {"far": "far rate", "adjacent": "adjacent rate", "disagreement": "disagreement"}
        for ax, key, clean_name in ((axes[0], "step", "StepFun, whole proof"), (axes[1], "cons", "Claude consensus")):
            N = S["noise"][key]
            b = N["base"]
            rows = [(clean_name, b["rho_clean"], b["rho_clean_ci"], None, style.ROLE["baseline"])]
            for r in N["configs"]:
                if not r["reached"] or r["q"] < 1e-3:
                    continue
                lab = f"+ noise, {short[r['target']]}, {DIST_SHORT[r['dist']]}"
                rows.append((lab, r["rho_noised_expected"], r["rho_noised_ci"], r["rho_noised_range"],
                             style.ROLE["context"]))
            rows.append(("StepFun, one goal", b["rho_ref"], b["rho_ref_ci"], None, style.ROLE["result"]))
            if key == "step":
                dn = S["denoise"]
                rows.append(("StepFun, one goal, denoised", dn["rho_denoised"], dn["rho_denoised_ci"], None,
                             style.ROLE["secondary"]))
            y = np.arange(len(rows))[::-1]
            for yy, (lab, v, ci, rng_, (col, mk)) in zip(y, rows):
                ax.plot(ci, [yy, yy], color=col, lw=1.2)
                if rng_ is not None:
                    ax.plot(rng_, [yy, yy], color=col, lw=4, alpha=0.45, solid_capstyle="butt")
                ax.plot([v], [yy], marker=mk, color=col, ms=5, ls="none")
            ax.axvline(1, **style.REFERENCE_LINE)
            ax.set_yticks(y, [r[0] for r in rows], fontsize=7)
            ax.set_xlabel(r"$\rho_{\mathrm{wp}}$")
            ax.set_title(("StepFun judge" if key == "step" else "consensus subset") + f", {b['steps']:,} steps", fontsize=9)
        lag = pd.DataFrame(S["lag"])
        ax = axes[2]
        main = lag[lag["band"] == f"{FAR[0]}-{FAR[1]}"]
        for (setname, lab), role, txt in ((("pilot", "consensus"), "baseline", "Claude consensus (pilot)"),
                                           (("step", "batched"), "context", "StepFun, whole proof"),
                                           (("step", "one_goal_bare"), "result", "StepFun, one goal")):
            g = main[(main["set"] == setname) & (main["labeller"] == lab)].sort_values("lag")
            col, mk = style.ROLE[role]
            off = {"baseline": -0.15, "context": 0.0, "result": 0.15}[role]
            ax.fill_between(g["lag"] + off, g["lo"], g["hi"], color=col, alpha=0.15, lw=0)
            ax.plot(g["lag"] + off, g["ratio"], marker=mk, color=col, ms=4, label=txt)
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xticks(list(LAGS))
        ax.set_xlabel("lag k of the compared pairs")
        ax.set_ylabel(r"$\rho_{\mathrm{wp}}$ at lag k")
        ax.set_ylim(0.6, 1.14)
        ax.legend(frameon=False, fontsize=7, loc="lower right")
        ax = axes[3]
        ms = S["matched"]
        sim = pd.DataFrame(ms["by_similarity"])
        col_b, mk_b = style.ROLE["baseline"]
        col_r, mk_r = style.ROLE["result"]
        col_c, mk_c = style.ROLE["context"]
        ax.plot(sim["decile"], sim["switch_matched"], marker=mk_r, color=col_r, ms=4, label="switch, matched")
        ax.plot(sim["decile"], sim["switch_unmatched"], marker=mk_b, color=col_b, ms=4, ls="--",
                label="switch, unmatched")
        ax.set_xlabel("decile of adjacent goal distance")
        ax.set_ylabel("adjacent switch rate")
        ax2 = ax.twinx()
        ax2.bar(sim["decile"], sim["coverage"], color=style.COLORS["gray_light"], alpha=0.6, width=0.7, zorder=0)
        ax2.set_ylabel("share matched", color=style.COLORS["gray_dark"])
        ax2.set_ylim(0, 1)
        ax2.spines["right"].set_visible(True)
        ax.set_zorder(ax2.get_zorder() + 1)
        ax.patch.set_visible(False)
        ax.set_xticks(range(1, 11))
        ax.set_ylim(0.0, 0.24)
        ax.legend(frameon=False, fontsize=7, loc="upper left")
        style.panel_labels(axes, xs=[-0.62, -0.62, -0.16, -0.16])
    return fig


def write_figure(S: dict, out: Path, figures: Path | None) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    fig = draw(S)
    paths = style.save(fig, out / "noise_lag")
    style.check(fig, out / "noise_lag")
    if figures is not None:
        paths += style.save(fig, Path(figures) / "fig_noise_lag", png=False)
    plt.close(fig)
    return paths


# --------------------------------------------------------------------------- run


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, extra=DEFAULT_EXTRA, out=DEFAULT_OUT, figures=DEFAULT_FIGURES,
        *, reps: int = 1000, n_boot: int = 2000, seed: int = 0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    data = load(labels, steps, extra)
    st, full = data["sample"], data["full"]
    S: dict = {"reps": reps, "n_boot": n_boot, "seed": seed,
               "inputs": (f"Inputs: `{steps}`, `{labels}` (Claude consensus), `{extra}` (Step judge "
                          f"{STEP}).  One-goal sample: {st.proof_id.nunique():,} proofs.  Pairs of labelled steps of one "
                          f"proof up to {C.MAX_LAG} labelled positions apart; cells: confound's all-three-measures cells; "
                          f"seed {seed}.")}
    log("matrices: one-goal sample")
    Ms = C.build_matrices(st, log)
    ds = design(st, ["batched", "one_goal_bare"], Ms, extra_cols=("one_goal_stmt",))
    dc = design(st, ["batched", "one_goal_bare", "consensus"], Ms)
    Ws = proof_bootstrap(ds.P, n_boot, seed)
    Wc = proof_bootstrap(dc.P, n_boot, seed)
    S["noise"] = {}
    for key, d, W, clean in (("step", ds, Ws, "batched"), ("cons", dc, Wc, "consensus")):
        m = Matcher(d, d.lag == 1, (d.lag >= FAR[0]) & (d.lag <= FAR[1]))
        swc, swr = switches(d, d.codes[clean]), switches(d, d.codes["one_goal_bare"])
        Ac, Fc = m.parts(swc)
        Ar, Fr = m.parts(swr)
        bc, br = boot_ratio(W, Ac, Fc), boot_ratio(W, Ar, Fr)
        base = {"steps": d.n_common, "steps_in_pairs": len(d.rows), "proofs": int(d.P), "rho_clean": float(Ac.sum() / Fc.sum()),
                "rho_clean_ci": interval(bc), "rho_ref": float(Ar.sum() / Fr.sum()), "rho_ref_ci": interval(br),
                "gap": float(Ar.sum() / Fr.sum() - Ac.sum() / Fc.sum()), "gap_ci": interval(br - bc),
                "clean_adjacent": observed_stat(d, d.codes[clean], "adjacent"),
                "clean_far": observed_stat(d, d.codes[clean], "far"),
                "ref_adjacent": observed_stat(d, d.codes["one_goal_bare"], "adjacent"),
                "ref_far": observed_stat(d, d.codes["one_goal_bare"], "far"),
                "disagreement": float((d.codes[clean] != d.codes["one_goal_bare"]).mean()),
                "coverage": m.N.sum() / m.n_near}
        configs = []
        for target in TARGETS:
            for dist in DISTS:
                log(f"noise {key}: {target}, {dist}")
                configs.append(noise_config(d, clean, "one_goal_bare", W, dist, target, reps=reps, seed=seed))
        S["noise"][key] = {"base": base, "configs": configs}
    log("reverse direction")
    S["denoise"] = denoise(ds, Ws)
    log("lag profile")
    lag = []
    lag += [dict(r, set="step", band="3-10") for r in lag_profile(ds, Ws, ["batched", "one_goal_bare"])]
    lag += [dict(r, set="common", band="3-10") for r in lag_profile(dc, Wc, ["consensus", "batched", "one_goal_bare"])]
    log("matrices: whole pilot")
    Mf = C.build_matrices(full, log)
    dp = design(full, ["consensus"], Mf)
    Wp = proof_bootstrap(dp.P, n_boot, seed)
    lag += [dict(r, set="pilot", band="3-10") for r in lag_profile(dp, Wp, ["consensus"])]
    log("matched subset")
    S["matched"] = matched_subset(dp, Wp)
    log("lag profile, fixed band 11-20")
    for setname, frame, cols, labs in (("step", st, ["batched", "one_goal_bare"], ["batched", "one_goal_bare"]),
                                       ("common", st, ["batched", "one_goal_bare", "consensus"],
                                        ["consensus", "batched", "one_goal_bare"]),
                                       ("pilot", full, ["consensus"], ["consensus"])):
        d20 = design(frame, cols, Mf if setname == "pilot" else Ms, max_lag=LONG_FAR[1])
        W20 = proof_bootstrap(d20.P, n_boot, seed)
        lag += [dict(r, set=setname, band="11-20") for r in lag_profile(d20, W20, labs, band=LONG_FAR, exclude=False)]
        del d20, W20
    S["lag"] = lag
    S["seconds"] = time.time() - t0
    S = _jsonable(S)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(report(S))
    rows = []
    for key, N in S["noise"].items():
        for r in N["configs"]:
            rows.append({"set": key, **{k: v for k, v in r.items() if not isinstance(v, (list, dict))},
                         **{f"{k}_lo": v[0] for k, v in r.items() if isinstance(v, list)},
                         **{f"{k}_hi": v[1] for k, v in r.items() if isinstance(v, list)},
                         **{f"achieved_{k}": v for k, v in r["achieved"].items()}})
    pd.DataFrame(rows).to_csv(out / "noise.csv", index=False)
    pd.DataFrame(lag).to_csv(out / "lag.csv", index=False)
    pd.DataFrame(S["matched"]["features"]).to_csv(out / "matched_subset.csv", index=False)
    pd.DataFrame(S["matched"]["by_similarity"]).to_csv(out / "matched_by_similarity.csv", index=False)
    write_figure(S, out, Path(figures) if figures else None)
    log(f"done in {time.time() - t0:.0f}s")
    return S


def redraw(out: str | Path = DEFAULT_OUT, figures: str | Path | None = DEFAULT_FIGURES) -> list[Path]:
    S = json.loads((Path(out) / "summary.json").read_text())
    return write_figure(S, Path(out), Path(figures) if figures else None)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--extra", default=DEFAULT_EXTRA)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES)
    ap.add_argument("--reps", type=int, default=1000)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--redraw", action="store_true", help="only redraw the figure from summary.json")
    a = ap.parse_args(argv)
    if a.redraw:
        redraw(a.out, a.figures)
        return 0
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logf = open(out / "run.log", "w")

    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    run(a.labels, a.steps, a.extra, a.out, a.figures, reps=a.reps, n_boot=a.n_boot, seed=a.seed, log=log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
