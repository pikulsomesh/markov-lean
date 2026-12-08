"""Robustness and sensitivity of within-proof *area coherence* (review checks for ``markov-lean switches``).

The headline of ``markov-lean switches`` on the pilot is that judge-consensus area
sequences switch area less often than the same proof's labels shuffled (0.115 vs
0.162 switches per move, ratio 0.71).  This module asks whether that ratio survives
the choices a reviewer would push on.  It makes no API call and refits nothing; it
reads the raw two-judge labels and the steps table and reuses ``switches``
(``Sequences``, ``per_proof_stats``, ``expected_shuffle_rate``,
``simulate_shuffle``, ``analyse_source``) and ``bridges.judge_areas``.

    python -m markov_lean.coherence_checks \\
        --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \\
        --out results/review2/coherence_checks

**Main summary.**  For a set of proofs with per-proof switch rate ``r_p`` (switches
over moves) and exact within-proof shuffle expectation ``e_p = 1 - sum_i n_i (n_i -
1) / (L (L - 1))``, the coherence ratio is ``rho = mean_p r_p / mean_p e_p``.
``rho = 1`` means area order inside proofs is exchangeable; ``rho < 1`` means a
proof's steps of one area come in runs.  95% intervals are percentile bootstraps
over proofs (ratio of resampled means); permutation p-values compare the observed
mean switch rate with ``n_perm`` within-proof shuffles (``switches._pvals``).

**Checks** (each a set of *variants*, every one a separate sequence set or a
subset of proofs):

1. label source: consensus (agreed steps; the headline), Haiku alone, Sonnet alone,
   tie-break (every paired step; on disagreement the more confident judge, ties to
   Sonnet), and agreed steps where both judges' confidence is at least 0.5/0.7/0.8.
   In this data "agreed steps only" *is* the consensus (there is no separate
   consensus judge), so tie-break is the full-coverage consensus.
2. MSC granularity: codes merged before the consensus is formed (so steps whose
   judges differ only inside a merged group become agreed), for the top 3 and top
   10 most frequent Haiku-vs-Sonnet disagreement pairs (union-find over pairs), and
   for the six-group map ``COARSE6``; plus the coarse map applied to the headline's
   steps only (same steps, coarser labels).
3. length: labelled-length bins and tactic-length thresholds of the consensus
   sequences.
4. lag-k coherence: ``P(a_t = a_{t+k})`` for k = 1..16 against the shuffle
   expectation ``1 - e_p`` (the same for every k), on proofs with at least 17
   labelled steps; k counts labelled steps (long proofs are judged on an even
   sample of at most 48 steps, and the consensus drops disagreeing steps).  A second
   curve uses Sonnet alone on proofs where Sonnet labelled every tactic, so k counts
   tactics.  Coherence length: the k at which the excess over shuffle has halved.
5. multi-goal states: goals per ``state_before`` (lines starting with the turnstile
   ``⊢``; LeanDojo prints one per goal, ``case`` tags are optional); the headline on
   single-goal steps only and on proofs with no multi-goal state.
6. gate anchor: step-level NMI (arithmetic normalisation, as ``evaluate.agreement``)
   and Cohen's kappa between the two judges, NMI of the Mathlib top folder and of
   the proof-level label with the consensus step labels.
7. per folder: rho per top-level Mathlib folder with at least ``--min-folder``
   proofs, Holm-adjusted permutation p against the shuffle.
8. near-duplicate inputs: switch rate of moves binned by token Jaccard similarity
   of the two goal targets, against the shuffle expectation of the same moves
   (pooled over moves).  Coherence that lived only in near-identical consecutive
   goals would vanish in the low-similarity bins.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``variants.csv``,
``lag.csv``, ``coherence_checks.png``; the figure ``coherence_checks.pdf`` also
goes to ``--figure-dir`` (default ``paper/figures``).
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

from . import switches as sw
from .evaluate import folder_label
from .significance import _weights, holm, interval

KEY = ["proof_id", "step"]
DEFAULT_LABELS = "data/pilot3/judge_labels.parquet"
DEFAULT_STEPS = "data/pilot3/sample_steps.parquet"
DEFAULT_OUT = "results/review2/coherence_checks"
DEFAULT_REFERENCE = "data/pilot3/switches_a.json"
DEFAULT_SIGNIFICANCE = "data/pilot3/significance.json"
DEFAULT_FIGURE_DIR = Path(__file__).resolve().parents[2] / "paper" / "figures"
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
LENGTH_THRESHOLDS = (8, 12, 16, 24, 32, 49)
JACCARD_EDGES = (0.0, 0.25, 0.5, 0.75, 1.0)

# Six coarse groups of two-digit MSC 2020 codes.  Judgement calls: 14 (algebraic
# geometry), 18 (category theory) and 22 (topological groups) go with algebra;
# 06 (order, lattices) with algebra; 65 (numerical analysis) with analysis; 68
# (computer science), 90, 91 and 94 with discrete; 03 with logic/other.
COARSE_GROUPS = {
    "algebra_nt": ["06", "08", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "22"],
    "analysis": ["26", "28", "30", "31", "32", "33", "34", "35", "37", "39", "40", "41", "42", "43", "44",
                 "45", "46", "47", "49", "65"],
    "geometry_topology": ["51", "52", "53", "54", "55", "57", "58"],
    "discrete": ["05", "68", "90", "91", "94"],
    "probability_statistics": ["60", "62"],
    "logic_other": ["00", "01", "03", "70", "74", "76", "78", "80", "81", "82", "83", "85", "86", "92", "93",
                    "97"],
}
COARSE6 = {c: g for g, cs in COARSE_GROUPS.items() for c in cs}


# --------------------------------------------------------------------------- labels


def coarse_group(code: str) -> str:
    """The ``COARSE6`` group of a two-digit MSC code (unknown codes go to ``logic_other``)."""
    return COARSE6.get(str(code).zfill(2), "logic_other")


def n_goals(state: str | None) -> int:
    """Open goals in a LeanDojo ``state_before``: lines that start with the turnstile."""
    if not isinstance(state, str):
        return 0
    return sum(1 for line in state.split("\n") if line.startswith("⊢"))


def goal_targets(state: str | None) -> str:
    """The target part of every goal (from its turnstile line to the end of the goal block)."""
    if not isinstance(state, str):
        return ""
    out = []
    for block in state.split("\n\n"):
        i = block.find("\n⊢") + 1 if not block.startswith("⊢") else 0
        if i or block.startswith("⊢"):
            out.append(block[i:])
    return "\n".join(out)


def jaccard(a: str, b: str) -> float:
    ta, tb = set(re.findall(r"\S+", a)), set(re.findall(r"\S+", b))
    if not ta and not tb:
        return 1.0
    return len(ta & tb) / len(ta | tb)


def thin_areas(areas: pd.DataFrame, tokens: pd.Series, threshold: float) -> pd.DataFrame:
    """Keep, in each proof, a labelled step only if its goal-target token set has Jaccard similarity below
    ``threshold`` with the last kept step (the first step is always kept).  ``threshold = 1`` drops only exact
    repeats of the target; lower values thin near-duplicates too.  ``tokens`` is indexed by ``(proof_id, step)``."""
    a = areas.sort_values(KEY, kind="stable").reset_index(drop=True)
    tok = tokens.reindex(pd.MultiIndex.from_arrays([a["proof_id"], a["step"]])).to_numpy()
    keep = np.zeros(len(a), bool)
    prev_proof, prev_tok = None, None
    for i, (p, t) in enumerate(zip(a["proof_id"].to_numpy(), tok)):
        t = t if isinstance(t, frozenset) else frozenset()
        if p != prev_proof:
            keep[i], prev_proof, prev_tok = True, p, t
            continue
        u = len(t | prev_tok)
        j = len(t & prev_tok) / u if u else 1.0
        if j < threshold:
            keep[i], prev_tok = True, t
    return a[keep].reset_index(drop=True)


def paired_labels(raw: pd.DataFrame, judge_a: str = HAIKU, judge_b: str = SONNET) -> pd.DataFrame:
    """Step-level labels of two judges side by side: ``a``, ``b``, ``conf_a``, ``conf_b``."""
    lab = raw.assign(proof_id=raw["proof_id"].astype(str), step=pd.to_numeric(raw["step"]).astype("int64"),
                     msc=raw["msc"].astype(str).str.zfill(2))
    lab = lab[lab["step"] >= 0]
    a = lab[lab["judge"] == judge_a].drop_duplicates(KEY)[KEY + ["msc", "confidence"]]
    b = lab[lab["judge"] == judge_b].drop_duplicates(KEY)[KEY + ["msc", "confidence"]]
    p = a.merge(b, on=KEY, suffixes=("_a", "_b"))
    return p.rename(columns={"msc_a": "a", "msc_b": "b", "confidence_a": "conf_a", "confidence_b": "conf_b"})


def confusion_pairs(pairs: pd.DataFrame, top: int | None = None) -> list[tuple[str, str, int]]:
    """Unordered disagreement pairs ``(x, y, n)`` of the two judges, most frequent first."""
    d = pairs[pairs["a"] != pairs["b"]]
    lo = np.minimum(d["a"].to_numpy(), d["b"].to_numpy())
    hi = np.maximum(d["a"].to_numpy(), d["b"].to_numpy())
    c = pd.Series(list(zip(lo, hi))).value_counts()
    c = c.iloc[:top] if top else c
    return [(str(x), str(y), int(n)) for (x, y), n in c.items()]


def merge_map(pair_list: list[tuple]) -> dict[str, str]:
    """Union-find over code pairs; every code in a merged group maps to ``"x+y+..."``."""
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for x, y, *_ in pair_list:
        rx, ry = find(str(x)), find(str(y))
        if rx != ry:
            parent[max(rx, ry)] = min(rx, ry)
    groups: dict[str, list[str]] = {}
    for x in parent:
        groups.setdefault(find(x), []).append(x)
    return {x: "+".join(sorted(g)) for g in groups.values() for x in g}


def variant_areas(pairs: pd.DataFrame, kind: str = "consensus", mapping: dict | None = None,
                  min_conf: float = 0.0) -> pd.DataFrame:
    """``(proof_id, step, area)`` from paired labels.

    ``kind``: ``consensus`` (steps where the two judges agree, after ``mapping``),
    ``a`` / ``b`` (one judge), or ``tiebreak`` (every paired step; on disagreement the
    more confident judge, ties to ``b``).  ``min_conf`` keeps steps where both judges'
    confidence is at least that value.
    """
    a, b = pairs["a"].astype(str), pairs["b"].astype(str)
    if mapping:
        a, b = a.map(lambda c: mapping.get(c, c)), b.map(lambda c: mapping.get(c, c))
    keep = np.ones(len(pairs), bool)
    if min_conf > 0:
        keep &= (pairs["conf_a"].to_numpy() >= min_conf) & (pairs["conf_b"].to_numpy() >= min_conf)
    if kind == "consensus":
        keep &= (a == b).to_numpy()
        area = a
    elif kind == "a":
        area = a
    elif kind == "b":
        area = b
    elif kind == "tiebreak":
        area = a.where(pairs["conf_a"].to_numpy() > pairs["conf_b"].to_numpy(), b)
    else:
        raise ValueError(f"unknown kind {kind!r}")
    return pd.DataFrame({"proof_id": pairs["proof_id"].to_numpy()[keep], "step": pairs["step"].to_numpy()[keep],
                         "area": area.to_numpy()[keep]})


# --------------------------------------------------------------------------- the ratio


def switch_counts(seq: sw.Sequences, Y: np.ndarray) -> np.ndarray:
    """Per-proof switch counts for sequences ``Y`` of shape ``(R, N)``; shape ``(R, P)``."""
    s = (Y[:, 1:] != Y[:, :-1]).astype(np.float32)
    return np.asarray((seq.M_move.T @ s.T).T, dtype=float)


def shuffle_rates(seq: sw.Sequences, n_perm: int, rng: np.random.Generator) -> np.ndarray:
    """Per-proof switch rates under ``n_perm`` within-proof shuffles, shape ``(n_perm, P)``, float32."""
    out = np.empty((n_perm, seq.P), np.float32)
    chunk = int(max(1, min(100, 2e7 // max(seq.N, 1))))
    L1 = (seq.length - 1).astype(float)
    done = 0
    while done < n_perm:
        R = min(chunk, n_perm - done)
        out[done:done + R] = switch_counts(seq, sw.simulate_shuffle(seq, R, rng)) / L1
        done += R
    return out


def _ratio_boot(r: np.ndarray, e: np.ndarray, n_boot: int, rng: np.random.Generator):
    n = len(r)
    num, den = [], []
    for W in _weights(rng, n, n_boot, 250):
        num.append(W @ r / n)
        den.append(W @ e / n)
    num, den = np.concatenate(num), np.concatenate(den)
    with np.errstate(divide="ignore", invalid="ignore"):
        return num, den, num / den


def summarize(seq: sw.Sequences, mask: np.ndarray | None, draws: np.ndarray | None, n_boot: int,
              rng: np.random.Generator, obs: dict | None = None) -> dict:
    """Ratio, rates, intervals and permutation p for the proofs in ``mask``."""
    obs = obs or {k: v[0] for k, v in sw.per_proof_stats(seq, seq.y[None]).items()}
    e = sw.expected_shuffle_rate(seq)
    idx = np.flatnonzero(np.ones(seq.P, bool) if mask is None else mask)
    nan = float("nan")
    if len(idx) == 0:
        return {"n_proofs": 0, "n_steps": 0, "switch_rate": nan, "shuffle": nan, "ratio": nan}
    r, ee = obs["switch_rate"][idx], e[idx]
    num, den, rat = _ratio_boot(r, ee, n_boot, rng)
    out = {
        "n_proofs": len(idx), "n_steps": int(seq.length[idx].sum()),
        "mean_length": float(seq.length[idx].mean()),
        "switch_rate": float(r.mean()), "switch_rate_ci95": interval(num),
        "shuffle": float(ee.mean()), "shuffle_ci95": interval(den),
        "ratio": float(r.mean() / ee.mean()) if ee.mean() > 0 else nan, "ratio_ci95": interval(rat),
        "difference": float(r.mean() - ee.mean()), "difference_ci95": interval(num - den),
        "has_switch": float(obs["has_switch"][idx].mean()), "off_mode": float(obs["off_mode"][idx].mean()),
    }
    if draws is not None:
        nd = draws[:, idx].astype(float).mean(1)
        sd = float(nd.std(ddof=1)) if len(nd) > 1 else nan
        out.update({"shuffle_simulated": float(nd.mean()), "n_perm": len(nd),
                    "z": float((r.mean() - nd.mean()) / sd) if sd and sd > 0 else nan, **sw._pvals(r.mean(), nd)})
    return out


def analyse(areas: pd.DataFrame, masks: dict[str, np.ndarray] | None = None, *, n_perm: int = 1000,
            n_boot: int = 1000, seed: int = 0, proof_masks=None) -> tuple[sw.Sequences, dict[str, dict]]:
    """``summarize`` for all proofs (key ``all``) and for each named proof mask.

    ``proof_masks`` may be a callable ``seq -> {name: mask}``, built once the
    sequences (and their proof order) exist.
    """
    seq = sw.Sequences(areas)
    rng = np.random.default_rng([seed, 1])
    draws = shuffle_rates(seq, n_perm, rng) if n_perm > 0 and seq.P else None
    obs = {k: v[0] for k, v in sw.per_proof_stats(seq, seq.y[None]).items()} if seq.P else {}
    m = {"all": None, **(masks or {})}
    if proof_masks is not None and seq.P:
        m.update(proof_masks(seq))
    brng = np.random.default_rng([seed, 2])
    return seq, {k: summarize(seq, v, draws, n_boot, brng, obs) if seq.P else {"n_proofs": 0}
                 for k, v in m.items()}


# --------------------------------------------------------------------------- lag curve


def lag_matrix(seq: sw.Sequences, max_lag: int) -> tuple[np.ndarray, np.ndarray]:
    """Per proof and lag k = 1..max_lag: number of pairs ``(t, t+k)`` in one area, and of pairs."""
    eq = np.zeros((seq.P, max_lag))
    n = np.zeros((seq.P, max_lag))
    for k in range(1, max_lag + 1):
        if seq.N <= k:
            break
        same = seq.pidx[k:] == seq.pidx[:-k]
        p = seq.pidx[:-k][same]
        eq[:, k - 1] = np.bincount(p, weights=(seq.y[k:] == seq.y[:-k])[same], minlength=seq.P)
        n[:, k - 1] = np.bincount(p, minlength=seq.P)
    return eq, n


def half_length(excess: np.ndarray) -> float:
    """Lag (1-based, linearly interpolated) at which ``excess`` first falls to half its lag-1 value."""
    ex = np.asarray(excess, float)
    if not np.isfinite(ex[0]) or ex[0] <= 0:
        return float("nan")
    half = ex[0] / 2
    for k in range(1, len(ex)):
        if ex[k] <= half:
            return float(k + (ex[k - 1] - half) / (ex[k - 1] - ex[k]))   # k is lag k+1, 1-based
    return float("inf")


def exp_length(excess: np.ndarray) -> float:
    """``xi`` of a log-linear fit ``excess(k) ~ A exp(-k / xi)`` over the lags with positive excess."""
    ex = np.asarray(excess, float)
    k = np.arange(1, len(ex) + 1)
    ok = np.isfinite(ex) & (ex > 0)
    if ok.sum() < 2:
        return float("nan")
    slope = np.polyfit(k[ok], np.log(ex[ok]), 1)[0]
    return float(-1.0 / slope) if slope < 0 else float("inf")


def lag_curve(seq: sw.Sequences, max_lag: int = 16, min_length: int | None = None, n_boot: int = 1000,
              seed: int = 0, mask: np.ndarray | None = None) -> dict:
    """``P(a_t = a_{t+k})`` observed and under the within-proof shuffle, proofs weighted equally."""
    min_length = min_length or max_lag + 1
    eq, n = lag_matrix(seq, max_lag)
    sel = seq.length >= min_length
    if mask is not None:
        sel &= mask
    idx = np.flatnonzero(sel)
    if len(idx) == 0:
        return {"n_proofs": 0}
    obs = eq[idx] / n[idx]                                   # (P', K)
    shuf = 1.0 - sw.expected_shuffle_rate(seq)[idx]            # (P',)
    V = np.column_stack([obs, shuf])
    rng = np.random.default_rng([seed, 3])
    B = np.concatenate([W @ V / len(idx) for W in _weights(rng, len(idx), n_boot, 250)])
    bo, bs = B[:, :max_lag], B[:, max_lag]
    bex = bo - bs[:, None]
    o, s = obs.mean(0), float(shuf.mean())
    ex = o - s
    halves = np.array([half_length(b) for b in bex])
    xis = np.array([exp_length(b) for b in bex])
    return {
        "n_proofs": len(idx), "min_length": int(min_length), "lags": list(range(1, max_lag + 1)),
        "observed": o.tolist(), "observed_ci95": [interval(bo[:, j]) for j in range(max_lag)],
        "shuffle": s, "shuffle_ci95": interval(bs),
        "excess": ex.tolist(), "excess_ci95": [interval(bex[:, j]) for j in range(max_lag)],
        "excess_ratio_last_first": float(ex[-1] / ex[0]) if ex[0] > 0 else float("nan"),
        "half_length": half_length(ex), "half_length_ci95": interval(np.where(np.isinf(halves), max_lag + 1, halves)),
        "half_length_censored_share": float(np.isinf(halves).mean()),
        "exp_length": exp_length(ex), "exp_length_ci95": interval(xis[np.isfinite(xis)]),
    }


# --------------------------------------------------------------------------- agreement scores


def _nmi_kappa_from_counts(C: np.ndarray, Kx: int, Ky: int, kappa: bool) -> tuple[np.ndarray, np.ndarray]:
    """NMI (arithmetic) and Cohen's kappa for a stack of flattened contingency tables ``(B, Kx*Ky)``."""
    C = C.reshape(-1, Kx, Ky)
    n = C.sum((1, 2))
    px, py = C.sum(2) / n[:, None], C.sum(1) / n[:, None]
    pxy = C / n[:, None, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        mi = np.nansum(np.where(pxy > 0, pxy * np.log(pxy / (px[:, :, None] * py[:, None, :])), 0.0), (1, 2))
        hx = -np.nansum(np.where(px > 0, px * np.log(px), 0.0), 1)
        hy = -np.nansum(np.where(py > 0, py * np.log(py), 0.0), 1)
        nmi = np.where((hx + hy) > 0, 2 * mi / (hx + hy), 1.0)
        if kappa:
            po = np.trace(pxy, axis1=1, axis2=2)
            pe = (px * py).sum(1)
            kap = np.where(pe < 1, (po - pe) / (1 - pe), 1.0)
        else:
            kap = np.full(len(n), np.nan)
    return nmi, kap


def agreement_scores(proof: np.ndarray, x: np.ndarray, y: np.ndarray, *, same_space: bool = False,
                     n_boot: int = 1000, seed: int = 0) -> dict:
    """NMI (and Cohen's kappa and raw agreement when ``same_space``) of two labelings, with proof bootstrap CIs."""
    x, y = pd.Series(x).astype(str).to_numpy(), pd.Series(y).astype(str).to_numpy()
    if same_space:
        codes, _ = pd.factorize(np.concatenate([x, y]), sort=True)
        cx, cy = codes[:len(x)], codes[len(x):]
        Kx = Ky = int(codes.max()) + 1
    else:
        cx, cy = pd.factorize(x, sort=True)[0], pd.factorize(y, sort=True)[0]
        Kx, Ky = int(cx.max()) + 1, int(cy.max()) + 1
    pc, _ = pd.factorize(pd.Series(proof).astype(str), sort=True)
    P = int(pc.max()) + 1
    A = sparse.csr_matrix((np.ones(len(cx)), (pc, cx * Ky + cy)), shape=(P, Kx * Ky))
    total = np.asarray(A.sum(0)).ravel()[None]
    nmi, kap = _nmi_kappa_from_counts(total, Kx, Ky, same_space)
    rng = np.random.default_rng([seed, 4])
    bn, bk = [], []
    for W in _weights(rng, P, n_boot, 100):
        C = np.asarray((A.T @ W.T).T)
        a, b = _nmi_kappa_from_counts(C, Kx, Ky, same_space)
        bn.append(a)
        bk.append(b)
    bn, bk = np.concatenate(bn), np.concatenate(bk)
    out = {"n_steps": len(x), "n_proofs": P, "nmi": float(nmi[0]), "nmi_ci95": interval(bn)}
    if same_space:
        out.update({"kappa": float(kap[0]), "kappa_ci95": interval(bk), "raw_agreement": float((x == y).mean())})
    return out


# --------------------------------------------------------------------------- pooled-move checks


def move_table(seq: sw.Sequences, steps: pd.DataFrame | None) -> pd.DataFrame:
    """One row per move (consecutive labelled steps of one proof): switch, shuffle expectation, goals, similarity."""
    i = np.flatnonzero(seq.move_ok)
    e = sw.expected_shuffle_rate(seq)
    mv = pd.DataFrame({"proof": seq.pidx[i], "switch": (seq.y[i] != seq.y[i + 1]).astype(float),
                       "expected": e[seq.pidx[i]], "proof_id": np.asarray(seq.proofs, dtype=object)[seq.pidx[i]],
                       "step_from": seq.steps[i], "step_to": seq.steps[i + 1]})
    if steps is None or "state_before" not in steps.columns:
        return mv
    st = steps[KEY + ["state_before"]].assign(proof_id=steps["proof_id"].astype(str),
                                              step=pd.to_numeric(steps["step"]).astype("int64"))
    st = st.drop_duplicates(KEY).set_index(KEY)["state_before"]
    a = st.reindex(pd.MultiIndex.from_arrays([mv["proof_id"], mv["step_from"]])).to_numpy()
    b = st.reindex(pd.MultiIndex.from_arrays([mv["proof_id"], mv["step_to"]])).to_numpy()
    mv["goals_from"] = [n_goals(s) for s in a]
    mv["goals_to"] = [n_goals(s) for s in b]
    mv["identical_state"] = [isinstance(x, str) and x == y for x, y in zip(a, b)]
    mv["jaccard"] = [jaccard(goal_targets(x), goal_targets(y)) for x, y in zip(a, b)]
    return mv


def pooled_ratio_by(mv: pd.DataFrame, by: str, n_boot: int = 1000, seed: int = 0) -> list[dict]:
    """Pooled-over-moves switch share vs shuffle expectation in each group of ``by``, bootstrapped over proofs."""
    out = []
    mv = mv.reset_index(drop=True)
    pc, _ = pd.factorize(mv["proof"])
    P = int(pc.max()) + 1 if len(pc) else 0
    rng = np.random.default_rng([seed, 5])
    for g, d in mv.groupby(by, sort=True, observed=True):
        p = pc[d.index.to_numpy()]
        S = np.bincount(p, weights=d["switch"], minlength=P)
        E = np.bincount(p, weights=d["expected"], minlength=P)
        N = np.bincount(p, minlength=P).astype(float)
        boots = np.concatenate([np.stack([W @ S, W @ E, W @ N], 1) for W in _weights(rng, P, n_boot, 250)])
        with np.errstate(divide="ignore", invalid="ignore"):
            rat = boots[:, 0] / boots[:, 1]
        out.append({"group": str(g), "n_moves": len(d), "n_proofs": int((N > 0).sum()),
                    "switch_share": float(d["switch"].mean()), "shuffle": float(d["expected"].mean()),
                    "ratio": float(d["switch"].sum() / d["expected"].sum()) if d["expected"].sum() > 0 else None,
                    "ratio_ci95": interval(rat)})
    return out


# --------------------------------------------------------------------------- reproduction


def reproduce(raw: pd.DataFrame, steps: pd.DataFrame, reference: str | Path | None, n_perm: int = 1000,
              n_boot: int = 2000, seed: int = 0) -> dict:
    """Rerun ``switches.analyse_source`` on the consensus exactly as ``markov-lean switches`` does; compare."""
    from .bridges import judge_areas

    a, used = judge_areas(raw)
    seq = sw.Sequences(a)
    eps, note = sw.estimate_noise(raw)
    r = sw.analyse_source(seq, sw._folders(seq, steps), list(sw.NULLS), n_perm=n_perm, n_boot=n_boot, seed=seed,
                          noise_rate=eps)
    h = sw.headline({"judge": r})["judge"]
    out = {"labels_used": used, "noise_rate": eps, "noise_note": note, "n_proofs": seq.P, "n_steps": seq.N,
           "n_dropped_short": seq.n_dropped, "headline": h, "exact_shuffle_expectation":
           float(sw.expected_shuffle_rate(seq).mean())}
    if reference and Path(reference).exists():
        ref = json.loads(Path(reference).read_text())["headline"]["judge"]
        diffs = {k: float(h[k] - ref[k]) for k in h if isinstance(h[k], float) and isinstance(ref.get(k), float)}
        out["reference"] = str(reference)
        out["max_abs_difference"] = float(max(abs(v) for v in diffs.values())) if diffs else None
        out["n_proofs_reference"] = ref.get("n_proofs")
    return out


# --------------------------------------------------------------------------- report and figure


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _ci(v, d=3):
    return f"[{_f(v[0], d)}, {_f(v[1], d)}]" if v else ""


def _p(x):
    return "n/a" if x is None or not np.isfinite(x) else (f"{x:.4f}" if x >= 1e-4 else f"{x:.1e}")


def variant_rows(summary: dict) -> pd.DataFrame:
    rows = []
    for v in summary["variants"]:
        r = v["result"]
        rows.append({"group": v["group"], "variant": v["name"], "n_proofs": r.get("n_proofs"),
                     "n_steps": r.get("n_steps"), "switch_rate": r.get("switch_rate"), "shuffle": r.get("shuffle"),
                     "ratio": r.get("ratio"), "ratio_lo": (r.get("ratio_ci95") or [None, None])[0],
                     "ratio_hi": (r.get("ratio_ci95") or [None, None])[1], "has_switch": r.get("has_switch"),
                     "off_mode": r.get("off_mode"), "p_two_sided": r.get("p_two_sided"), "z": r.get("z")})
    return pd.DataFrame(rows)


def markdown(s: dict) -> str:
    L = ["# Robustness of area coherence", "",
         f"Inputs: `{s['inputs']['labels']}`, `{s['inputs']['steps']}`. {s['settings']['n_perm']} within-proof "
         f"shuffles per variant, {s['settings']['n_boot']} bootstrap resamples over proofs, seed "
         f"{s['settings']['seed']}. Ratio = mean per-proof switch rate / mean exact shuffle expectation; "
         "95% percentile bootstrap intervals over proofs; two-sided permutation p.", ""]
    rp = s.get("reproduction")
    if rp:
        h = rp["headline"]
        L += ["## 0. Reproduction of the headline", "",
              f"`switches.analyse_source` on `bridges.judge_areas` labels ({rp['labels_used']}): {rp['n_proofs']} "
              f"proofs, {rp['n_steps']} steps ({rp['n_dropped_short']} proofs with one agreed step dropped). "
              f"switch_rate {_f(h['switch_rate'], 4)}, shuffle {_f(h['switch_rate_shuffle'], 4)} (exact expectation "
              f"{_f(rp['exact_shuffle_expectation'], 4)}), has_switch {_f(h['has_switch'], 4)}, off_mode "
              f"{_f(h['off_mode'], 4)} vs noise floor {_f(h['off_mode_noise'], 4)} (epsilon "
              f"{_f(rp['noise_rate'], 4)}).",
              f"Largest absolute difference from `{rp.get('reference')}`: {rp.get('max_abs_difference')}.", ""]
    L += ["## 1-3, 5. Variants", "",
          "| group | variant | proofs | steps | switch rate [CI] | shuffle | ratio [CI] | has switch | p |",
          "|---|---|---|---|---|---|---|---|---|"]
    for v in s["variants"]:
        r = v["result"]
        if not r.get("n_proofs"):
            L.append(f"| {v['group']} | {v['name']} | 0 | | | | | | |")
            continue
        L.append(f"| {v['group']} | {v['name']} | {r['n_proofs']} | {r['n_steps']} | {_f(r['switch_rate'])} "
                 f"{_ci(r['switch_rate_ci95'])} | {_f(r['shuffle'])} | **{_f(r['ratio'])}** {_ci(r['ratio_ci95'])} | "
                 f"{_f(r['has_switch'])} | {_p(r.get('p_two_sided'))} |")
    g = s["granularity"]
    L += ["", "Top Haiku-vs-Sonnet disagreement pairs (unordered, step level): " +
          ", ".join(f"{a}/{b} ({n})" for a, b, n in g["top_pairs"]) + ".",
          "Merged groups, top 3: " + ", ".join(g["merge3_groups"]) + "; top 10: " + ", ".join(g["merge10_groups"]) + ".",
          ""]
    for name, lc in s["lag"].items():
        if not isinstance(lc, dict) or not lc.get("n_proofs"):
            continue
        L += [f"## 4. Lag-k coherence: {name}", "",
              f"{lc['n_proofs']} proofs with at least {lc['min_length']} labelled steps. Shuffle "
              f"P(same) = {_f(lc['shuffle'])} {_ci(lc['shuffle_ci95'])}. Half-excess length "
              f"{_f(lc['half_length'], 2)} {_ci(lc['half_length_ci95'], 2)} lags; exponential fit xi = "
              f"{_f(lc['exp_length'], 2)} {_ci(lc['exp_length_ci95'], 2)}; excess at k=16 / k=1 = "
              f"{_f(lc['excess_ratio_last_first'])}. {lc.get('note', '')}. Note: {s['lag']['identity']}.", "",
              "| k | observed [CI] | excess [CI] |", "|---|---|---|"]
        for k, o, oc, e, ec in zip(lc["lags"], lc["observed"], lc["observed_ci95"], lc["excess"], lc["excess_ci95"]):
            L.append(f"| {k} | {_f(o)} {_ci(oc)} | {_f(e)} {_ci(ec)} |")
        L.append("")
    mg = s["multigoal"]
    L += ["## 5. Multi-goal states", "",
          f"Goals per state = lines starting with the turnstile. {mg['n_steps']} steps: share with more than one "
          f"goal {_f(mg['share_multi_steps'], 4)}; proofs with any multi-goal state {_f(mg['share_multi_proofs'], 4)}; "
          f"labelled consensus steps with more than one goal {_f(mg['share_multi_consensus_steps'], 4)}. "
          "Goal-count distribution: " + ", ".join(f"{k}: {v}" for k, v in mg["distribution"].items()) + ".", "",
          "Moves pooled by whether either end has more than one goal:", "",
          "| group | moves | switch share | shuffle | ratio [CI] |", "|---|---|---|---|---|"]
    for r in mg["moves_by_multigoal"]:
        L.append(f"| {r['group']} | {r['n_moves']} | {_f(r['switch_share'])} | {_f(r['shuffle'])} | "
                 f"{_f(r['ratio'])} {_ci(r['ratio_ci95'])} |")
    ga = s["gate_anchor"]
    L += ["", "## 6. Gate anchor (step level)", "", "| pair | steps | NMI [CI] | kappa [CI] | raw agreement |",
          "|---|---|---|---|---|"]
    for name, r in ga["scores"].items():
        L.append(f"| {name} | {r['n_steps']} | {_f(r['nmi'])} {_ci(r['nmi_ci95'])} | "
                 f"{_f(r.get('kappa', float('nan')))} {_ci(r.get('kappa_ci95'))} | "
                 f"{_f(r.get('raw_agreement', float('nan')))} |")
    if ga.get("pilot_significance"):
        q = ga["pilot_significance"]
        L += ["", f"From the pilot's significance run (quoted): macrostate NMI {_f(q.get('macrostate_nmi'))} "
              f"{_ci(q.get('macrostate_nmi_ci95'))}, folder baseline {_f(q.get('folder_nmi'))}, gate threshold "
              f"{q.get('threshold')}."]
    pf = s["per_folder"]
    L += ["", f"## 7. Per folder (at least {pf['min_proofs']} proofs)", "",
          f"{pf['n_folders']} folders; ratio < 1 in {pf['n_below_one']}; Holm-adjusted permutation p < 0.05 in "
          f"{pf['n_holm_significant']} (z-based Holm < 0.05 in {pf['n_holm_z_significant']}); CI excludes 1 in "
          f"{pf['n_ci_below_one']}.", "",
          "| folder | proofs | switch rate | shuffle | ratio [CI] | p | Holm p | z |", "|---|---|---|---|---|---|---|---|"]
    for r in pf["folders"]:
        L.append(f"| {r['folder']} | {r['n_proofs']} | {_f(r['switch_rate'])} | {_f(r['shuffle'])} | "
                 f"{_f(r['ratio'])} {_ci(r['ratio_ci95'])} | {_p(r['p_two_sided'])} | {_p(r['holm'])} | "
                 f"{_f(r['z'], 1)} |")
    nd = s["near_duplicate"]
    L += ["", "## 8. Near-duplicate consecutive goals", "",
          f"Moves of the consensus sequences, binned by token Jaccard of the two goal targets. Identical full "
          f"states: {_f(nd['share_identical_state'], 4)} of moves, switch share there {_f(nd['switch_identical_state'], 4)}. "
          f"All moves pooled: ratio {_f(nd['all_moves']['ratio'])} {_ci(nd['all_moves']['ratio_ci95'])}.", "",
          "| Jaccard bin | moves | switch share | shuffle | ratio [CI] |", "|---|---|---|---|---|"]
    for r in nd["bins"]:
        L.append(f"| {r['group']} | {r['n_moves']} | {_f(r['switch_share'])} | {_f(r['shuffle'])} | "
                 f"{_f(r['ratio'])} {_ci(r['ratio_ci95'])} |")
    L += ["", f"Total time {s['seconds']:.0f} s.", ""]
    return "\n".join(L)


FIG_GROUPS = ("Label source", "Confidence", "Granularity", "Labelled length", "Goals", "Inputs")


def draw(summary: dict):
    """Three panels at text width: (A) ratio across variants, (B) lag-k curve, (C) ratio per folder."""
    import matplotlib.pyplot as plt

    from . import style
    from .figures import panel_letters

    # one colour and marker per variant group (colour paired with a marker for grayscale readers)
    group_look = dict(zip(FIG_GROUPS, [(style.HERO, "o"), (style.CONTRAST, "s"), (style.COLORS["gray_dark"], "D"),
                                       (style.COLORS["red_light"], "^"), (style.COLORS["blue_light"], "v"),
                                       (style.COLORS["gray"], "P")]))
    rows = [v for v in summary["variants"] if v["group"] in FIG_GROUPS and v.get("figure", True)
            and v["result"].get("n_proofs")]
    fr = sorted(summary["per_folder"]["folders"], key=lambda r: r["ratio"])[::-1]
    with style.context():   # 9 pt row labels need about 0.155 in per row
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 0.75 + 0.155 * max(len(rows), len(fr), 12)),
                                 layout="constrained", gridspec_kw={"width_ratios": [1.0, 0.8, 1.0]})
        # A: variants
        ax = axes[0]
        y = np.arange(len(rows))[::-1].astype(float)
        for yy, v in zip(y, rows):
            r = v["result"]
            c, mk = group_look[v["group"]]
            ax.errorbar(r["ratio"], yy, xerr=[[r["ratio"] - r["ratio_ci95"][0]], [r["ratio_ci95"][1] - r["ratio"]]],
                        fmt=mk, ms=3.2, color=c, capsize=0, elinewidth=1.0, mew=0.8)
        for a, b, yy in zip(rows[:-1], rows[1:], y[:-1]):   # thin rule between variant groups
            if a["group"] != b["group"]:
                ax.axhline(yy - 0.5, color=style.COLORS["gray_bg"], lw=0.8, zorder=0)
        ax.axvline(1.0, **style.REFERENCE_LINE)
        hd = next((v["result"]["ratio"] for v in rows if v["name"] == "Consensus (headline)"), None)
        if hd:
            ax.axvline(hd, ls=":", lw=0.8, color=style.HERO, alpha=0.6)
        ax.set_yticks(y, [f"{v['name']}" for v in rows])
        ax.tick_params(axis="y", length=0)
        ax.set_ylim(-0.7, len(rows) - 0.3)
        ax.set_xlabel("Switch rate / shuffle", loc="right")
        # B: lag curve
        ax = axes[1]
        curves = [("consensus", "Consensus", style.HERO, "o", "-"),
                  ("sonnet_all_tactics", "Sonnet (k = tactics)", style.CONTRAST, "s", "--")]
        for key, lab, c, mk, ls in curves:
            lc = summary["lag"].get(key) or {}
            if not lc.get("n_proofs"):
                continue
            k = np.asarray(lc["lags"])
            ec = np.asarray(lc["excess_ci95"])
            ax.fill_between(k, ec[:, 0], ec[:, 1], color=c, alpha=0.2, lw=0)
            ax.plot(k, lc["excess"], marker=mk, ms=3, lw=1.2, ls=ls, color=c, label=lab)
        ax.axhline(0.0, **style.REFERENCE_LINE)
        ax.set_xlabel("Lag k (labelled steps)")
        ax.set_ylabel(r"$P(a_t = a_{t+k})$ $-$ shuffle")
        ax.set_xticks([1, 4, 8, 12, 16])
        # C: folders
        ax = axes[2]
        y = np.arange(len(fr)).astype(float)
        for yy, r in zip(y, fr):
            sig = r["holm"] < 0.05
            c = style.HERO if sig else style.COLORS["gray"]
            ax.errorbar(r["ratio"], yy, xerr=[[r["ratio"] - r["ratio_ci95"][0]], [r["ratio_ci95"][1] - r["ratio"]]],
                        fmt="o", ms=3.2, color=c, mfc=c if sig else "white", capsize=0, elinewidth=1.0, mew=0.8)
        ax.axvline(1.0, **style.REFERENCE_LINE)
        ax.set_yticks(y, [f"{r['folder']} ({r['n_proofs']})" for r in fr])
        ax.tick_params(axis="y", length=0)
        ax.set_ylim(-0.7, len(fr) - 0.3)
        ax.set_xlabel("Switch rate / shuffle", loc="right")
        # one legend for B and C, under the panels
        hs = axes[1].get_legend_handles_labels()[0]
        hs.append(plt.Line2D([], [], ls="", marker="o", ms=3.2, color=style.HERO, label="folder: Holm $p$ < 0.05"))
        if any(r["holm"] >= 0.05 for r in fr):
            hs.append(plt.Line2D([], [], ls="", marker="o", ms=3.2, color=style.COLORS["gray"], mfc="white",
                                 label="folder: not significant"))
        fig.legend(handles=hs, loc="outside lower right", ncols=2, frameon=False, handlelength=2.0,
                   columnspacing=1.2)
        panel_letters(fig, axes)
    return fig


def figure(summary: dict, stems: list[Path]) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    fig = draw(summary)
    out = []
    for stem in stems:
        out += style.save(fig, stem)
    plt.close(fig)
    return out


# --------------------------------------------------------------------------- run


def run(labels: str | Path = DEFAULT_LABELS, steps_path: str | Path = DEFAULT_STEPS, out: str | Path = DEFAULT_OUT, *,
        figure_dir: str | Path | None = DEFAULT_FIGURE_DIR, reference: str | Path | None = DEFAULT_REFERENCE,
        significance: str | Path | None = DEFAULT_SIGNIFICANCE, n_perm: int = 1000, n_boot: int = 1000,
        seed: int = 0, min_folder: int = 100, max_lag: int = 16, do_reproduce: bool = True,
        figures: bool = True, verbose: bool = True) -> dict:
    t0 = time.time()
    say = print if verbose else (lambda *a, **k: None)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    raw = pd.read_parquet(labels) if str(labels).endswith(".parquet") else pd.read_csv(labels, dtype={"msc": str})
    raw = raw.assign(proof_id=raw["proof_id"].astype(str), msc=raw["msc"].astype(str).str.zfill(2))
    cols = ["proof_id", "step", "file_path", "state_before"]
    steps = pd.read_parquet(steps_path, columns=cols) if str(steps_path).endswith(".parquet") \
        else pd.read_csv(steps_path, usecols=cols)
    steps = steps.assign(proof_id=steps["proof_id"].astype(str), step=pd.to_numeric(steps["step"]).astype("int64"))
    judges = sorted(set(raw["judge"].astype(str)) - {"consensus"})
    ja, jb = (HAIKU, SONNET) if {HAIKU, SONNET} <= set(judges) else (judges[0], judges[1])
    pairs = paired_labels(raw, ja, jb)
    kw = {"n_perm": n_perm, "n_boot": n_boot}
    summary: dict = {"inputs": {"labels": str(labels), "steps": str(steps_path), "judges": [ja, jb]},
                     "settings": {"n_perm": n_perm, "n_boot": n_boot, "seed": seed, "min_folder": min_folder,
                                  "max_lag": max_lag, "resampling_unit": "proof", "coarse_groups": COARSE_GROUPS,
                                  "length_thresholds": list(LENGTH_THRESHOLDS), "jaccard_edges": list(JACCARD_EDGES)},
                     "variants": []}

    if do_reproduce:
        say("coherence: reproducing the switches headline")
        summary["reproduction"] = reproduce(raw, steps, reference, seed=seed)
        h = summary["reproduction"]["headline"]
        say(f"  switch_rate {h['switch_rate']:.4f} shuffle {h['switch_rate_shuffle']:.4f} has_switch "
            f"{h['has_switch']:.4f} n {h['n_proofs']} (max diff {summary['reproduction'].get('max_abs_difference')})")

    # per-proof facts from the steps table
    goals = steps["state_before"].map(n_goals)
    steps = steps.assign(n_goals=goals)
    tac_len = steps.groupby("proof_id").size()
    multi_proof = steps.groupby("proof_id")["n_goals"].max() > 1
    folder_of = steps.drop_duplicates("proof_id").set_index("proof_id")["file_path"]

    def add(group, name, res, figure_row=True, **extra):
        summary["variants"].append({"group": group, "name": name, "result": res, "figure": figure_row, **extra})
        if res.get("n_proofs"):
            say(f"  {group:16s} {name:28s} n={res['n_proofs']:5d} rate={res['switch_rate']:.4f} "
                f"shuf={res['shuffle']:.4f} ratio={res['ratio']:.3f} {_ci(res['ratio_ci95'])}")

    # 1. label source, plus the length and goal strata of the consensus (one shuffle run)
    say("coherence: label source")
    cons_areas = variant_areas(pairs, "consensus")
    lbins = sw.length_bin

    def cons_masks(seq):
        m = {}
        lb = lbins(seq.length)
        for name in [f"{a}-{b - 1}" for a, b in zip(sw.LENGTH_EDGES[:-1], sw.LENGTH_EDGES[1:])] + \
                [f"{sw.LENGTH_EDGES[-1]}+"]:
            m[f"len:{name}"] = lb == name
        tl = tac_len.reindex(seq.proofs).to_numpy()
        for t in LENGTH_THRESHOLDS:
            m[f"tac>={t}"] = tl >= t
        m["single_goal_proofs"] = ~multi_proof.reindex(seq.proofs).fillna(False).to_numpy(bool)
        fol = np.asarray([folder_label(folder_of.get(p)) for p in seq.proofs], dtype=object)
        vc = pd.Series(fol).value_counts()
        for f in sorted(x for x in vc.index if x is not None and vc[x] >= min_folder):
            m[f"folder:{f}"] = fol == f
        return m

    cons_seq, cres = analyse(cons_areas, seed=seed, proof_masks=cons_masks, **kw)
    add("Label source", "Consensus (headline)", cres["all"])
    for kind, name in (("a", "Haiku alone"), ("b", "Sonnet alone"), ("tiebreak", "Tie-break (all steps)")):
        _, r = analyse(variant_areas(pairs, kind), seed=seed + 10, **kw)
        add("Label source", name, r["all"])
    say("coherence: confidence")
    for t in (0.5, 0.7, 0.8):
        _, r = analyse(variant_areas(pairs, "consensus", min_conf=t), seed=seed + 20, **kw)
        add("Confidence", f"Both conf >= {t}", r["all"])

    # 2. granularity
    say("coherence: granularity")
    top = confusion_pairs(pairs, 15)
    m3, m10 = merge_map(top[:3]), merge_map(top[:10])
    summary["granularity"] = {
        "top_pairs": top, "merge3_groups": sorted(set(m3.values())), "merge10_groups": sorted(set(m10.values()))}
    for mp, name in ((m3, "Merge top-3 pairs"), (m10, "Merge top-10 pairs"), (COARSE6, "Coarse 6 groups")):
        _, r = analyse(variant_areas(pairs, "consensus", mapping=mp), seed=seed + 30, **kw)
        add("Granularity", name, r["all"])
    same = cons_areas.assign(area=cons_areas["area"].map(coarse_group))
    _, r = analyse(same, seed=seed + 31, **kw)
    add("Granularity", "Coarse 6, headline steps", r["all"])
    _, r = analyse(variant_areas(pairs, "b", mapping=COARSE6), seed=seed + 32, **kw)
    add("Granularity", "Coarse 6, Sonnet alone", r["all"])

    # 3. length
    for k, v in cres.items():
        if k.startswith("len:"):
            add("Labelled length", f"{k[4:]} labelled", v)
    for t in LENGTH_THRESHOLDS:
        add("Tactic length", f">= {t} tactics" if t < 49 else ">= 49 (subsampled)", cres[f"tac>={t}"],
            figure_row=False)

    # 5. multi-goal
    say("coherence: multi-goal")
    single = steps.loc[steps["n_goals"] <= 1, KEY]
    sg_areas = cons_areas.merge(single, on=KEY)
    _, r = analyse(sg_areas, seed=seed + 40, **kw)
    add("Goals", "Single-goal steps only", r["all"])
    add("Goals", "Proofs never >1 goal", cres["single_goal_proofs"])
    mv = move_table(cons_seq, steps)
    mv["multigoal"] = np.where((mv["goals_from"] > 1) | (mv["goals_to"] > 1), "either end >1 goal", "both single")
    cons_steps = cons_areas.merge(steps[KEY + ["n_goals"]], on=KEY, how="left")
    summary["multigoal"] = {
        "rule": "goals = lines of state_before starting with the turnstile",
        "n_steps": len(steps), "share_multi_steps": float((steps["n_goals"] > 1).mean()),
        "share_multi_proofs": float(multi_proof.mean()),
        "share_multi_consensus_steps": float((cons_steps["n_goals"] > 1).mean()),
        "distribution": {str(k): int(v) for k, v in steps["n_goals"].clip(upper=5).value_counts().sort_index().items()},
        "moves_by_multigoal": pooled_ratio_by(mv, "multigoal", n_boot, seed)}

    # 4. lag curve
    say("coherence: lag curve")
    lag = {"consensus": lag_curve(cons_seq, max_lag, n_boot=n_boot, seed=seed)}
    sonnet = variant_areas(pairs, "b")
    full = sonnet.groupby("proof_id").size().reindex(tac_len.index).fillna(0) == tac_len
    s_seq = sw.Sequences(sonnet[sonnet["proof_id"].isin(full[full].index)])
    lag["sonnet_all_tactics"] = lag_curve(s_seq, max_lag, n_boot=n_boot, seed=seed)
    lag["sonnet_all_tactics"]["note"] = "Sonnet alone on proofs where it labelled every tactic, so k counts tactics"
    lag["consensus"]["note"] = "k counts labelled (agreed, subsampled) steps, not tactics"
    lag["identity"] = ("per proof, sum_k (L - k) * excess(k) over k = 1..L-1 is exactly 0 (the shuffle P(same) is "
                       "the mean over all pairs), so excess must turn negative at long lags when it is positive at "
                       "short ones")
    summary["lag"] = lag

    # 6. gate anchor
    say("coherence: gate anchor")
    scores = {}
    scores["Haiku vs Sonnet (MSC)"] = agreement_scores(pairs["proof_id"], pairs["a"], pairs["b"], same_space=True,
                                                       n_boot=n_boot, seed=seed)
    scores["Haiku vs Sonnet (coarse 6)"] = agreement_scores(pairs["proof_id"], pairs["a"].map(coarse_group),
                                                            pairs["b"].map(coarse_group), same_space=True,
                                                            n_boot=n_boot, seed=seed)
    fol = cons_areas["proof_id"].map(lambda p: folder_label(folder_of.get(p)))
    ok = fol.notna().to_numpy()
    scores["Folder vs consensus"] = agreement_scores(cons_areas["proof_id"][ok], fol[ok], cons_areas["area"][ok],
                                                     n_boot=n_boot, seed=seed)
    for col, nm in (("a", "Haiku"), ("b", "Sonnet")):
        f2 = pairs["proof_id"].map(lambda p: folder_label(folder_of.get(p)))
        ok2 = f2.notna().to_numpy()
        scores[f"Folder vs {nm}"] = agreement_scores(pairs["proof_id"][ok2], f2[ok2], pairs[col][ok2],
                                                     n_boot=n_boot, seed=seed)
    plab = raw[(raw["step"] == -1) & (raw["judge"] == jb)].drop_duplicates("proof_id").set_index("proof_id")["msc"]
    pl = cons_areas["proof_id"].map(plab)
    ok3 = pl.notna().to_numpy()
    scores["Sonnet proof label vs consensus"] = agreement_scores(cons_areas["proof_id"][ok3], pl[ok3],
                                                                 cons_areas["area"][ok3], same_space=True,
                                                                 n_boot=n_boot, seed=seed)
    ga = {"scores": scores}
    if significance and Path(significance).exists():
        sj = json.loads(Path(significance).read_text())
        g1 = sj.get("pilot_score", {}).get("gate1", {})
        ms = sj.get("partitions", {}).get("msm", {}).get("nmi", {})
        ga["pilot_significance"] = {"source": str(significance), "macrostate_nmi": ms.get("value"),
                                    "macrostate_nmi_ci95": ms.get("ci95"), "folder_nmi": g1.get("folder_nmi"),
                                    "threshold": g1.get("threshold"), "label_col": sj.get("label_col"),
                                    "n_steps": sj.get("n_steps")}
    summary["gate_anchor"] = ga

    # 7. per folder
    fr = []
    for k, v in cres.items():
        if k.startswith("folder:"):
            fr.append({"folder": k[7:], **v})
    for r, h in zip(fr, holm([r["p_two_sided"] for r in fr])):
        r["holm"] = h
    from scipy.stats import norm

    pz = [float(2 * norm.sf(abs(r["z"]))) if np.isfinite(r["z"]) else 1.0 for r in fr]
    for r, p, h in zip(fr, pz, holm(pz)):
        r["p_z"], r["holm_z"] = p, h
    fr.sort(key=lambda r: -r["n_proofs"])
    summary["per_folder"] = {
        "min_proofs": min_folder, "n_folders": len(fr), "n_below_one": int(sum(r["ratio"] < 1 for r in fr)),
        "n_ci_below_one": int(sum(r["ratio_ci95"][1] < 1 for r in fr)),
        "n_holm_significant": int(sum(r["holm"] < 0.05 for r in fr)),
        "n_holm_z_significant": int(sum(r["holm_z"] < 0.05 for r in fr)),
        "ratio_range": [float(min(r["ratio"] for r in fr)), float(max(r["ratio"] for r in fr))] if fr else None,
        "folders": [{k: r[k] for k in ("folder", "n_proofs", "n_steps", "switch_rate", "shuffle", "ratio",
                                       "ratio_ci95", "p_two_sided", "holm", "z", "p_z", "holm_z", "has_switch")}
                    for r in fr]}

    # 8. near-duplicate inputs
    say("coherence: near-duplicate goals")
    edges = list(JACCARD_EDGES)
    names = [f"[{a:.2f}, {b:.2f})" for a, b in itertools.pairwise(edges)]
    jb_bins = np.where(mv["jaccard"] >= 1.0, "identical target", pd.cut(mv["jaccard"], edges, right=False,
                                                                       labels=names).astype(str))
    mv["jbin"] = pd.Categorical(jb_bins, categories=names + ["identical target"], ordered=True)
    mv["all"] = "all"
    summary["near_duplicate"] = {
        "similarity": "token Jaccard of the goal targets (turnstile line to end of goal) of the two steps",
        "share_identical_state": float(mv["identical_state"].mean()),
        "switch_identical_state": float(mv.loc[mv["identical_state"], "switch"].mean())
        if mv["identical_state"].any() else None,
        "median_jaccard": float(mv["jaccard"].median()),
        "bins": pooled_ratio_by(mv, "jbin", n_boot, seed), "all_moves": pooled_ratio_by(mv, "all", n_boot, seed)[0]}

    # 8b. sequences thinned on goal similarity (a step counts only when its goal target changed)
    say("coherence: thinned sequences")
    tokens = pd.Series([frozenset(re.findall(r"\S+", goal_targets(x))) for x in steps["state_before"]],
                       index=pd.MultiIndex.from_frame(steps[KEY]))
    tokens = tokens[~tokens.index.duplicated()]
    for thr, name in ((1.0, "Drop repeated targets"), (0.5, "Thin to Jaccard < 0.5")):
        th = thin_areas(cons_areas, tokens, thr)
        _, r = analyse(th, seed=seed + 50, **kw)
        add("Inputs", name, r["all"], threshold=thr)

    summary["seconds"] = time.time() - t0
    variant_rows(summary).to_csv(out / "variants.csv", index=False)
    lrows = []
    for name, lc in summary["lag"].items():
        if isinstance(lc, dict) and lc.get("n_proofs"):
            for j, k in enumerate(lc["lags"]):
                lrows.append({"curve": name, "k": k, "observed": lc["observed"][j], "lo": lc["observed_ci95"][j][0],
                              "hi": lc["observed_ci95"][j][1], "shuffle": lc["shuffle"], "excess": lc["excess"][j],
                              "excess_lo": lc["excess_ci95"][j][0], "excess_hi": lc["excess_ci95"][j][1],
                              "n_proofs": lc["n_proofs"]})
    pd.DataFrame(lrows).to_csv(out / "lag.csv", index=False)
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=sw._jsonable))
    (out / "REPORT.md").write_text(markdown(summary))
    if figures:
        stems = [out / "coherence_checks"]
        written = figure(summary, stems)
        if figure_dir:
            fd = Path(figure_dir)
            fd.mkdir(parents=True, exist_ok=True)
            import shutil

            shutil.copyfile(out / "coherence_checks.pdf", fd / "coherence_checks.pdf")
            written.append(fd / "coherence_checks.pdf")
        say("wrote " + ", ".join(str(p) for p in written if p.exists()))
    say(f"coherence: done in {time.time() - t0:.0f} s; wrote {out}")
    return summary


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m markov_lean.coherence_checks",
                                description="Robustness and sensitivity of within-proof area coherence.")
    p.add_argument("--labels", default=DEFAULT_LABELS, help="two-judge labels (proof_id, step, judge, msc, confidence)")
    p.add_argument("--steps", default=DEFAULT_STEPS, help="steps table (proof_id, step, file_path, state_before)")
    p.add_argument("--out", default=DEFAULT_OUT, help="output folder")
    p.add_argument("--figure-dir", default=str(DEFAULT_FIGURE_DIR),
                   help="where coherence_checks.pdf also goes ('' to skip)")
    p.add_argument("--reference", default=DEFAULT_REFERENCE, help="switches.json to compare the reproduction with")
    p.add_argument("--significance", default=DEFAULT_SIGNIFICANCE, help="pilot significance.json (quoted only)")
    p.add_argument("--n-perm", type=int, default=1000)
    p.add_argument("--n-boot", type=int, default=1000)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--min-folder", type=int, default=100)
    p.add_argument("--max-lag", type=int, default=16)
    p.add_argument("--no-reproduce", action="store_true")
    p.add_argument("--no-figures", action="store_true")
    a = p.parse_args(argv)
    run(a.labels, a.steps, a.out, figure_dir=a.figure_dir or None, reference=a.reference or None,
        significance=a.significance or None, n_perm=a.n_perm, n_boot=a.n_boot, seed=a.seed,
        min_folder=a.min_folder, max_lag=a.max_lag, do_reproduce=not a.no_reproduce, figures=not a.no_figures)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
