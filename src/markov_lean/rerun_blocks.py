"""Two identical whole-proof calls of Claude Haiku: off-by-one labels, blocks of disagreement, and rho_wp.

    PYTHONPATH=src python -m markov_lean.rerun_blocks --out results/reframe/rerun_blocks

No API call.  Inputs (``data/repro``): the pilot steps, Haiku's production whole-proof labels (call 1,
``pilot_judge_labels.parquet``, label set ``haiku/A``) and the fresh in-order run of the same request on the 300
control proofs (call 2, ``context_control/claude_labels.parquet``, judge ``claude-haiku-5-5#ordered``, label set
``haiku/A-rerun``).  Sonnet's two calls of the same files give the Claude consensus used in Part 3.  Positions are
the steps both calls labelled, in step order within each proof (the two calls label the same 5,166 steps); "adjacent"
means consecutive labelled positions, as in ``confound.Pairs``.

1. **Off-by-one labels between the calls.**  At a disagreement step ``i`` (``a[i] != b[i]``; ``a`` call 1, ``b``
   call 2) and an offset ``d`` (``|d|`` = 1 to 5, both signs), the step has an *opportunity* when ``b[i+d] != b[i]``
   (only then can ``a[i] == b[i+d]`` hold) and a *match* when ``a[i] == b[i+d]``.  The conditional match rate
   ``r_k`` = matches / opportunities at ``|d| = k`` removes the plain fact that neighbouring steps of call 2 often
   share a label.  Three references for ``r_1`` without shifting: the pooled rate at ``|d|`` = 2 to 5, the straight
   line through ``r_2 .. r_5`` evaluated at ``k = 1``, and a within-proof permutation of the disagreement positions
   (the wrong labels call 1 gave in that proof put at random positions of the same proof, ``--n-perm`` draws).
   Excess matches ``E = M_1 - r_null O_1``; a label moved to a neighbour is visible only where that neighbour
   differs, so the relative shift share is ``E / V`` with ``V`` the expected number of visible moves per moved
   label (half the next-differs plus half the previous-differs indicator of call 2, summed over positions).  The
   estimator's response to known shifts is measured by moving a known share of call 1's labels to a neighbour's
   (``no_order_null.shift_labels``, half early, half late) and re-estimating; dividing by that slope gives the
   calibrated relative share.  Two calls that shift independently at share ``s`` each give a relative share of
   about ``2 s``, so the per-call share is half the relative one.  A shift both calls make the same way is
   invisible here, and a step on an area boundary that the two calls simply give to different sides looks
   exactly like a shift, so the per-call figure bounds only the call-to-call part of shifting, from above.
2. **Blocks of disagreement.**  Disagreement indicator along each proof: adjacent concordance
   ``P(d_{i+1} = 1 | d_i = 1)`` and mean run length, against a within-proof permutation of the disagreement
   positions (closed form: ``E[pairs] = m (m - 1) / n`` for ``m`` disagreements among ``n`` positions), and the
   share of disagreement steps in runs of length 1, 2 and 3 or more (permutation draws).
3. **rho_wp of each call.**  ``rho_wp`` (``headline_checks.wp``: all-three-measures cells, adjacent = lag 1, far =
   lags 3 to 10, goal-text matrices of all pilot steps as in ``judge_checks.shuffled_control``) of call 1, call 2
   and the steps where both calls agree, with paired differences; for the Claude consensus, the production and the
   fresh run on the steps with consensus labels in every run of ``judge_checks`` (the 257 proofs), and on its steps
   where the two runs' consensus labels are equal.

Intervals: 95% percentile bootstrap over proofs (``--n-boot`` resamples, ``--seed``).  Outputs in ``--out``:
``REPORT.md``, ``summary.json``, ``offsets.csv``, ``boundary.csv``, ``runs.csv``, ``rho.csv``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .context_free import interval, proof_bootstrap

KEY = ["proof_id", "step"]
REPRO = Path("data/repro")
DEFAULT_OUT = "results/reframe/rerun_blocks"
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
OFFSETS = (1, 2, 3, 4, 5)
NULL_OFFSETS = (2, 3, 4, 5)
INJECT = (0.05, 0.10)          # known shift shares moved into call 1 for the estimator's slope
ASSUMED = 0.046                # the paper's inferred share of labels one step off
EXPLAINS_ALL = (0.073, 0.101)  # shares at which the no-order reference reaches the observed consensus value


# =========================================================================== loading


def _labels(path: Path, judge: str, ids: set | None = None) -> pd.DataFrame:
    from .expert_labels import norm_code

    d = pd.read_parquet(path)
    d = d[(d["judge"].astype(str) == judge) & (pd.to_numeric(d["step"]) >= 0)]
    d = d.assign(proof_id=d["proof_id"].astype(str), step=pd.to_numeric(d["step"]).astype("int64"),
                 area=d["msc"].map(norm_code))
    if ids is not None:
        d = d[d["proof_id"].isin(ids)]
    return d.dropna(subset=["area"]).drop_duplicates(KEY)[KEY + ["area"]]


def load_calls(repro: Path = REPRO) -> pd.DataFrame:
    """One row per step of the control proofs (pilot step order) with columns ``h1, h2, s1, s2, s_shuf, h_shuf``:
    Haiku and Sonnet production (1), fresh in-order (2) and shuffled-order labels (NaN where missing)."""
    cc = repro / "context_control" / "claude_labels.parquet"
    prod = repro / "pilot_judge_labels.parquet"
    ids = set(pd.read_parquet(cc, columns=["proof_id"])["proof_id"].astype(str))
    out = None
    for name, path, judge in (("h1", prod, HAIKU), ("s1", prod, SONNET), ("h2", cc, f"{HAIKU}#ordered"),
                              ("s2", cc, f"{SONNET}#ordered"), ("h_shuf", cc, f"{HAIKU}#shuffled"),
                              ("s_shuf", cc, f"{SONNET}#shuffled")):
        d = _labels(path, judge, ids).rename(columns={"area": name})
        out = d if out is None else out.merge(d, on=KEY, how="outer")
    return out.sort_values(KEY).reset_index(drop=True)


def proof_arrays(df: pd.DataFrame, a: str, b: str) -> tuple[list[str], list[np.ndarray], list[np.ndarray]]:
    """Per proof (sorted ids), the integer-coded labels of columns ``a`` and ``b`` on the steps both labelled."""
    d = df.dropna(subset=[a, b]).sort_values(KEY)
    codes = {c: i for i, c in enumerate(sorted(set(d[a]) | set(d[b])))}
    ids, A, B = [], [], []
    for pid, g in d.groupby("proof_id", sort=True):
        ids.append(pid)
        A.append(g[a].map(codes).to_numpy(np.int64))
        B.append(g[b].map(codes).to_numpy(np.int64))
    return ids, A, B


# =========================================================================== Part 1: off-by-one labels


def offset_counts(a: np.ndarray, b: np.ndarray, k: int) -> tuple[int, int, int]:
    """At disagreement steps of one proof and offsets +k and -k: (opportunities, matches, disagreements with at
    least one valid offset whose call-1 label equals call 2's label at i-k or i+k)."""
    n = len(a)
    dis = np.flatnonzero(a != b)
    opp = mat = anym = 0
    for i in dis:
        hit = False
        for j in (i - k, i + k):
            if 0 <= j < n:
                if b[j] != b[i]:
                    opp += 1
                if a[i] == b[j]:
                    mat += 1
                    hit = True
        anym += hit
    return opp, mat, anym


def visible(b: np.ndarray) -> float:
    """Expected visible moves per moved label of one proof: a label moved early (half) or late (half) changes
    anything only where that neighbour's label differs."""
    # half the steps whose next label differs plus half those whose previous label differs: both count the
    # proof's boundaries between areas once
    return float((b[1:] != b[:-1]).sum()) if len(b) > 1 else 0.0


def permuted_wrong(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Call 1 with its disagreements moved to random positions of the same proof: the same number of disagreement
    steps, each taking a wrong label drawn from the labels call 1 gave at its real disagreements (one that differs
    from call 2 there; another of the proof's labels when none does)."""
    dis = np.flatnonzero(a != b)
    y = b.copy()
    if len(dis) == 0:
        return y
    wrong = a[dis]
    pool = np.unique(np.r_[a, b])
    for j in rng.choice(len(b), size=len(dis), replace=False):
        cand = wrong[wrong != b[j]]
        if len(cand) == 0:
            cand = pool[pool != b[j]]
        y[j] = rng.choice(cand)
    return y


def per_proof_offsets(A: list[np.ndarray], B: list[np.ndarray]) -> dict[str, np.ndarray]:
    """Per proof: disagreements, positions, visibility, and opportunities / matches / any-match at each offset."""
    P = len(A)
    out = {"n": np.array([len(x) for x in A], float), "dis": np.array([(x != y).sum() for x, y in zip(A, B)], float),
           "vis": np.array([visible(y) for y in B])}
    for k in OFFSETS:
        c = np.array([offset_counts(x, y, k) for x, y in zip(A, B)], float).reshape(P, 3)
        out[f"opp{k}"], out[f"mat{k}"], out[f"any{k}"] = c[:, 0], c[:, 1], c[:, 2]
    return out


def shift_estimates(C: dict[str, np.ndarray], W: np.ndarray, null_perm: np.ndarray | None = None) -> dict:
    """Point and bootstrap values (rows of ``W``; a point row of ones is prepended) of the conditional match rates,
    the three no-shift references for r_1 and the relative shift share implied by each."""
    Wp = np.vstack([np.ones(W.shape[1]), W])
    S = {k: Wp @ v for k, v in C.items()}
    r = {k: S[f"mat{k}"] / S[f"opp{k}"] for k in OFFSETS}
    null_pool = sum(S[f"mat{k}"] for k in NULL_OFFSETS) / sum(S[f"opp{k}"] for k in NULL_OFFSETS)
    ks = np.array(NULL_OFFSETS, float)
    R = np.column_stack([r[k] for k in NULL_OFFSETS])
    slope = ((ks - ks.mean()) * (R - R.mean(1, keepdims=True))).sum(1) / ((ks - ks.mean()) ** 2).sum()
    null_line = R.mean(1) + slope * (1 - ks.mean())
    res = {"r": r, "null": {"offsets_2_5": null_pool, "line_2_5": null_line}}
    if null_perm is not None:
        res["null"]["permutation"] = (Wp @ null_perm[:, 1]) / (Wp @ null_perm[:, 0])
    res["share"] = {nm: (S["mat1"] - v * S["opp1"]) / S["vis"] for nm, v in res["null"].items()}
    res["any"] = {k: S[f"any{k}"] / S["dis"] for k in OFFSETS}
    res["disagreement"] = S["dis"] / S["n"]
    return res


def perm_null_counts(A, B, n_perm: int, seed: int) -> np.ndarray:
    """Per proof, the mean (opportunities, matches) at offset 1 over ``n_perm`` within-proof permutations."""
    rng = np.random.default_rng(seed)
    out = np.zeros((len(A), 2))
    for p, (a, b) in enumerate(zip(A, B)):
        if (a != b).sum() == 0:
            continue
        acc = np.zeros(2)
        for _ in range(n_perm):
            o, m, _ = offset_counts(permuted_wrong(a, b, rng), b, 1)
            acc += (o, m)
        out[p] = acc / n_perm
    return out


def injection_slope(A, B, *, draws: int, seed: int, n_perm: int = 20) -> dict:
    """Move a known share of call 1's labels to a neighbour's (half early, half late) and re-estimate the relative
    shift share with each reference: mean estimate per injected share and the slope through them."""
    from .no_order_null import shift_labels

    rng = np.random.default_rng(seed)
    none = np.zeros((0, len(A)))
    base = shift_estimates(per_proof_offsets(A, B), none, perm_null_counts(A, B, n_perm, seed))
    rows = {nm: [float(v[0])] for nm, v in base["share"].items()}
    for s in INJECT:
        acc = {nm: [] for nm in rows}
        for r in range(draws):
            A2 = [shift_labels(a, np.arange(len(a)), s / 2, s / 2, rng) for a in A]
            est = shift_estimates(per_proof_offsets(A2, B), none, perm_null_counts(A2, B, n_perm, seed + 1 + r))
            for nm, v in est["share"].items():
                acc[nm].append(float(v[0]))
        for nm in rows:
            rows[nm].append(float(np.mean(acc[nm])))
    x = np.array((0.0,) + INJECT)
    return {"injected": x.tolist(), "estimates": rows,
            "slope": {nm: float(np.polyfit(x, np.array(v), 1)[0]) for nm, v in rows.items()}}


# --------------------------------------------------------------------------- boundary profile


def boundary_counts(a: np.ndarray, b: np.ndarray, K: int = max(OFFSETS)) -> np.ndarray:
    """``(4, K)`` counts along call 2's runs of one proof: steps ``k`` steps before the end of a run that is followed
    by another (row 0) and those of them where call 1 gives the following run's area (row 1); steps ``k`` steps after
    the start of a run that follows another (row 2) and those where call 1 gives the preceding run's area (row 3).
    ``k = 1`` is the run's last (first) step.  Only boundaries between two runs of two or more steps count, and a
    step counts on a side only if it is not also the run's step on the other side, so a lone label of call 2 (often
    its own error) can pass neither for the area a label was moved from nor for one it was moved to."""
    out = np.zeros((4, K))
    n = len(b)
    if n < 2:
        return out
    starts = np.r_[0, np.flatnonzero(b[1:] != b[:-1]) + 1]
    ends = np.r_[starts[1:], n]
    for r, (s0, e0) in enumerate(zip(starts, ends)):
        L = e0 - s0
        if L < 2:
            continue
        for i in range(s0, e0):
            dL, dR = i - s0 + 1, e0 - i
            if r + 1 < len(starts) and ends[r + 1] - starts[r + 1] >= 2 and dL >= 2 and dR <= K:
                out[0, dR - 1] += 1
                out[1, dR - 1] += a[i] == b[e0]
            if r > 0 and ends[r - 1] - starts[r - 1] >= 2 and dR >= 2 and dL <= K:
                out[2, dL - 1] += 1
                out[3, dL - 1] += a[i] == b[s0 - 1]
    return out


def per_proof_boundary(A, B) -> np.ndarray:
    """``(P, 4, K)`` boundary counts per proof."""
    return np.stack([boundary_counts(a, b) for a, b in zip(A, B)])


def boundary_estimates(Cb: np.ndarray, W: np.ndarray, perm: np.ndarray | None = None) -> dict:
    """Rates per distance from call 2's area boundaries (row 0 of the result is the point value, the rest the
    bootstrap rows of ``W``) and the moved-label shares they imply: the rate at distance 1 minus a no-shift
    reference, early (call 1 gives the next run's area) plus late (the previous run's).  ``perm`` (``(P, 4)``):
    per proof, expected distance-1 counts under the within-proof permutation of disagreement positions."""
    Wp = np.vstack([np.ones(Cb.shape[0]), W])
    S = np.einsum("bp,pjk->bjk", Wp, Cb)
    qR, qL = S[:, 1] / S[:, 0], S[:, 3] / S[:, 2]
    ks = np.array(NULL_OFFSETS, float)
    idx = [k - 1 for k in NULL_OFFSETS]

    def refs(n_row, e_row, q):
        pool = S[:, e_row, idx].sum(1) / S[:, n_row, idx].sum(1)
        Q = q[:, idx]
        sl = ((ks - ks.mean()) * (Q - Q.mean(1, keepdims=True))).sum(1) / ((ks - ks.mean()) ** 2).sum()
        out = {"offsets_2_5": pool, "line_2_5": Q.mean(1) + sl * (1 - ks.mean())}
        if perm is not None:
            out["permutation"] = (Wp @ perm[:, e_row]) / (Wp @ perm[:, n_row])
        return out

    nR, nL = refs(0, 1, qR), refs(2, 3, qL)
    res = {"q_early": qR, "q_late": qL, "null_early": nR, "null_late": nL,
           "early": {k: qR[:, 0] - v for k, v in nR.items()}, "late": {k: qL[:, 0] - v for k, v in nL.items()},
           "n_early": S[0, 0], "n_late": S[0, 2]}
    res["relative"] = {k: res["early"][k] + res["late"][k] for k in nR}
    return res


def perm_boundary(A, B, n_perm: int, seed: int) -> np.ndarray:
    """Per proof, the mean distance-1 boundary counts (both sides) over within-proof permutations of call 1's
    disagreement positions (``permuted_wrong``)."""
    rng = np.random.default_rng(seed)
    out = np.zeros((len(A), 4))
    for p, (a, b) in enumerate(zip(A, B)):
        if (a != b).sum() == 0:
            out[p] = boundary_counts(a, b)[:, 0]
            continue
        acc = np.zeros(4)
        for _ in range(n_perm):
            acc += boundary_counts(permuted_wrong(a, b, rng), b)[:, 0]
        out[p] = acc / n_perm
    return out


def boundary_injection(A, B, *, draws: int, seed: int, n_perm: int = 20) -> dict:
    """The boundary estimator's response to a known share of call 1's labels moved to a neighbour's."""
    from .no_order_null import shift_labels

    rng = np.random.default_rng(seed)
    none = np.zeros((0, len(A)))
    base = boundary_estimates(per_proof_boundary(A, B), none, perm_boundary(A, B, n_perm, seed))
    rows = {nm: [float(v[0])] for nm, v in base["relative"].items()}
    for s in INJECT:
        acc = {nm: [] for nm in rows}
        for r in range(draws):
            A2 = [shift_labels(a, np.arange(len(a)), s / 2, s / 2, rng) for a in A]
            est = boundary_estimates(per_proof_boundary(A2, B), none, perm_boundary(A2, B, n_perm, seed + 1 + r))
            for nm, v in est["relative"].items():
                acc[nm].append(float(v[0]))
        for nm in rows:
            rows[nm].append(float(np.mean(acc[nm])))
    x = np.array((0.0,) + INJECT)
    return {"injected": x.tolist(), "estimates": rows,
            "slope": {nm: float(np.polyfit(x, np.array(v), 1)[0]) for nm, v in rows.items()}}


# =========================================================================== Part 2: blocks


def run_lengths(d: np.ndarray) -> np.ndarray:
    """Lengths of the runs of ones in a 0/1 vector."""
    if not d.any():
        return np.zeros(0, int)
    x = np.r_[0, d.astype(int), 0]
    starts = np.flatnonzero(np.diff(x) == 1)
    ends = np.flatnonzero(np.diff(x) == -1)
    return ends - starts


def per_proof_runs(A, B) -> dict[str, np.ndarray]:
    """Per proof: positions n, disagreements m, adjacent pairs both disagreeing c, disagreements with a next
    position, and the closed-form expectations of the last two under a within-proof permutation."""
    n = np.array([len(a) for a in A], float)
    D = [(a != b).astype(int) for a, b in zip(A, B)]
    m = np.array([d.sum() for d in D], float)
    c = np.array([(d[1:] & d[:-1]).sum() for d in D], float)
    nl = np.array([d[:-1].sum() for d in D], float)
    nn = np.maximum(n, 1)
    return {"n": n, "m": m, "c": c, "m_nonlast": nl, "c_null": m * (m - 1) / nn, "m_nonlast_null": m * (n - 1) / nn}


def run_stats(R: dict[str, np.ndarray], W: np.ndarray) -> dict:
    Wp = np.vstack([np.ones(W.shape[1]), W])
    S = {k: Wp @ v for k, v in R.items()}
    conc, conc0 = S["c"] / S["m_nonlast"], S["c_null"] / S["m_nonlast_null"]
    mrl, mrl0 = S["m"] / (S["m"] - S["c"]), S["m"] / (S["m"] - S["c_null"])
    return {"concordance": conc, "concordance_null": conc0, "concordance_ratio": conc / conc0,
            "mean_run": mrl, "mean_run_null": mrl0, "mean_run_ratio": mrl / mrl0, "disagreement": S["m"] / S["n"]}


def run_shares(A, B, n_perm: int, seed: int) -> dict:
    """Share of disagreement steps in runs of length 1, 2 and 3+, observed and under within-proof permutation of
    the disagreement positions (mean over draws); per proof counts for the observed shares."""
    rng = np.random.default_rng(seed)
    obs = np.zeros((len(A), 3))
    null = np.zeros(3)
    for p, (a, b) in enumerate(zip(A, B)):
        d = (a != b).astype(int)
        for L in run_lengths(d):
            obs[p, min(L, 3) - 1] += L
        m = int(d.sum())
        if m == 0:
            continue
        for _ in range(n_perm):
            z = np.zeros(len(d), int)
            z[rng.choice(len(d), m, replace=False)] = 1
            for L in run_lengths(z):
                null[min(L, 3) - 1] += L / n_perm
    return {"per_proof": obs, "null": null / null.sum()}


# =========================================================================== Part 3: rho_wp


class RhoSets:
    """``rho_wp`` parts (``A``, ``F`` per proof) of several label columns, aligned on one list of proofs."""

    def __init__(self, st: pd.DataFrame, M: dict, max_lag: int = 10):
        self.st, self.M, self.max_lag = st, M, max_lag
        self.parts: dict[str, tuple[np.ndarray, np.ndarray, int, int]] = {}

    def add(self, name: str, label: pd.Series) -> None:
        from .headline_checks import PairSet, wp

        ps = PairSet(self.st, label, self.M, self.max_lag)
        pr = ps.pr
        m = pr.lag <= self.max_lag
        r = wp(pr.switch[m], pr.lag[m] == 1, pr.lag[m] >= 3, ps.cells("all3", m), pr.proof[m], pr.P)
        A, _, F = r["_parts"]
        self.parts[name] = (pd.Series(A, index=pr.proof_ids), pd.Series(F, index=pr.proof_ids),
                            int(label.notna().sum()), r["n_adjacent_matched"])

    def table(self, names: list[str], pairs: list[tuple[str, str]], n_boot: int, seed: int) -> pd.DataFrame:
        ids = sorted(set().union(*[set(self.parts[n][0].index) for n in names]))
        W = proof_bootstrap(len(ids), n_boot, seed)
        val, rows = {}, []
        for n in names:
            A = self.parts[n][0].reindex(ids, fill_value=0).to_numpy(float)
            F = self.parts[n][1].reindex(ids, fill_value=0).to_numpy(float)
            val[n] = (A.sum() / F.sum(), (W @ A) / (W @ F))
            rows.append({"set": n, "proofs": int(self.parts[n][0].size), "steps": self.parts[n][2],
                         "adjacent_matched": self.parts[n][3], "rho_wp": val[n][0], "ci": interval(val[n][1])})
        for x, y in pairs:
            rows.append({"set": f"{y} - {x}", "proofs": len(ids), "rho_wp": val[y][0] - val[x][0],
                         "ci": interval(val[y][1] - val[x][1])})
        return pd.DataFrame(rows)


def rho_part(df: pd.DataFrame, repro: Path, n_boot: int, seed: int, log=print) -> dict:
    from .confound import build_matrices

    st = pd.read_parquet(repro / "pilot_steps.parquet",
                         columns=["proof_id", "step", "file_path", "tactic", "state_before", "theorem"])
    st = st.assign(proof_id=st.proof_id.astype(str), step=pd.to_numeric(st.step).astype("int64"))
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    log(f"goal-text matrices for {len(st):,} pilot steps")
    M = build_matrices(st, lambda *_: None)
    w = st[KEY].merge(df, on=KEY, how="left")
    both = w.h1.notna() & w.h2.notna()
    hs = RhoSets(st, M)
    hs.add("Haiku call 1", w.h1.where(both))
    hs.add("Haiku call 2", w.h2.where(both))
    hs.add("Haiku, both calls agree", w.h1.where(both & (w.h1 == w.h2)))
    haiku = hs.table(["Haiku call 1", "Haiku call 2", "Haiku, both calls agree"],
                     [("Haiku call 1", "Haiku call 2"), ("Haiku call 1", "Haiku, both calls agree"),
                      ("Haiku call 2", "Haiku, both calls agree")], n_boot, seed)
    # Claude consensus as in judge_checks.shuffled_control: steps with consensus labels in every run
    c1 = w.h1.where(w.h1 == w.s1)
    c2 = w.h2.where(w.h2 == w.s2)
    c3 = w.h_shuf.where(w.h_shuf == w.s_shuf)
    every = c1.notna() & c2.notna() & c3.notna()
    cs = RhoSets(st, M)
    cs.add("Consensus call 1 (production)", c1.where(every))
    cs.add("Consensus call 2 (fresh run)", c2.where(every))
    cs.add("Consensus, both calls agree", c1.where(every & (c1 == c2)))
    cons = cs.table(["Consensus call 1 (production)", "Consensus call 2 (fresh run)", "Consensus, both calls agree"],
                    [("Consensus call 1 (production)", "Consensus call 2 (fresh run)"),
                     ("Consensus call 1 (production)", "Consensus, both calls agree"),
                     ("Consensus call 2 (fresh run)", "Consensus, both calls agree")], n_boot, seed)
    changed = int((every & (c1 != c2)).sum())
    log(f"consensus: {int(every.sum()):,} steps, {changed} with different labels in the two runs")
    return {"haiku": haiku, "consensus": cons, "consensus_steps": int(every.sum()), "consensus_changed": changed,
            "consensus_changed_proofs": int(w.loc[every & (c1 != c2), "proof_id"].nunique())}


# =========================================================================== run


def _pt(x) -> float:
    return float(np.asarray(x)[0])


def _iv(x) -> list[float]:
    return interval(np.asarray(x)[1:])


def run(out=DEFAULT_OUT, *, repro: Path = REPRO, n_boot: int = 2000, seed: int = 0, n_perm: int = 200,
        inject_draws: int = 20, rho: bool = True, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    df = load_calls(Path(repro))
    ids, A, B = proof_arrays(df, "h1", "h2")
    P = len(ids)
    W = proof_bootstrap(P, n_boot, seed)
    log(f"{P} proofs, {sum(map(len, A)):,} steps both calls labelled")
    S: dict = {"n_boot": n_boot, "seed": seed, "n_perm": n_perm, "proofs": P, "steps": int(sum(map(len, A))),
               "assumed_shift_share": ASSUMED, "shift_share_explaining_all": list(EXPLAINS_ALL)}

    # Part 1, both directions (call 1 against call 2, and the reverse)
    S["offsets"] = {}
    off_rows = []
    for view, (X, Y) in {"call1_vs_call2": (A, B), "call2_vs_call1": (B, A)}.items():
        C = per_proof_offsets(X, Y)
        perm = perm_null_counts(X, Y, n_perm, seed)
        e = shift_estimates(C, W, perm)
        log(f"{view}: injection slope")
        inj = injection_slope(X, Y, draws=inject_draws, seed=seed)
        V = {"disagreement": [_pt(e["disagreement"]), _iv(e["disagreement"])],
             "r": {k: [_pt(v), _iv(v)] for k, v in e["r"].items()},
             "any_match": {k: [_pt(v), _iv(v)] for k, v in e["any"].items()},
             "null_r1": {k: [_pt(v), _iv(v)] for k, v in e["null"].items()},
             "relative_share": {k: [_pt(v), _iv(v)] for k, v in e["share"].items()},
             "injection": inj,
             "relative_share_calibrated": {k: [_pt(v) / inj["slope"][k], [x / inj["slope"][k] for x in _iv(v)]]
                                           for k, v in e["share"].items()},
             "counts": {k: float(v.sum()) for k, v in C.items()}}
        V["per_call_share"] = {k: [v[0] / 2, [x / 2 for x in v[1]]] for k, v in V["relative_share_calibrated"].items()}
        S["offsets"][view] = V
        for k in OFFSETS:
            off_rows.append({"view": view, "offset": k, "opportunities": C[f"opp{k}"].sum(),
                             "matches": C[f"mat{k}"].sum(), "r": V["r"][k][0], "r_lo": V["r"][k][1][0],
                             "r_hi": V["r"][k][1][1], "any_match_share": V["any_match"][k][0],
                             "any_lo": V["any_match"][k][1][0], "any_hi": V["any_match"][k][1][1]})
        log(f"  r_1 {V['r'][1][0]:.3f}, refs " + ", ".join(f"{k} {v[0]:.3f}" for k, v in V["null_r1"].items())
            + "; per-call share " + ", ".join(f"{k} {v[0]:.4f}" for k, v in V["per_call_share"].items()))

    # Part 1b: boundary profile, both directions and their mean
    S["boundary"] = {}
    b_rows, rel = [], {}
    for view, (X, Y) in {"call1_vs_call2": (A, B), "call2_vs_call1": (B, A)}.items():
        Cb = per_proof_boundary(X, Y)
        e = boundary_estimates(Cb, W, perm_boundary(X, Y, n_perm, seed))
        log(f"{view}: boundary injection slope")
        inj = boundary_injection(X, Y, draws=inject_draws, seed=seed)
        rel[view] = {k: v / inj["slope"][k] for k, v in e["relative"].items()}   # calibrated by the slope
        S["boundary"][view] = {
            "n_early": e["n_early"].tolist(), "n_late": e["n_late"].tolist(),
            "q_early": {k: [_pt(e["q_early"][:, k - 1]), _iv(e["q_early"][:, k - 1])] for k in OFFSETS},
            "q_late": {k: [_pt(e["q_late"][:, k - 1]), _iv(e["q_late"][:, k - 1])] for k in OFFSETS},
            "null_early": {k: [_pt(v), _iv(v)] for k, v in e["null_early"].items()},
            "null_late": {k: [_pt(v), _iv(v)] for k, v in e["null_late"].items()},
            "early": {k: [_pt(v), _iv(v)] for k, v in e["early"].items()},
            "late": {k: [_pt(v), _iv(v)] for k, v in e["late"].items()},
            "relative": {k: [_pt(v), _iv(v)] for k, v in e["relative"].items()},
            "relative_calibrated": {k: [_pt(v), _iv(v)] for k, v in rel[view].items()},
            "injection": inj}
        for k in OFFSETS:
            b_rows.append({"view": view, "distance": k, "steps_before_end": e["n_early"][k - 1],
                           "rate_next_area": _pt(e["q_early"][:, k - 1]),
                           "rate_next_lo": _iv(e["q_early"][:, k - 1])[0],
                           "rate_next_hi": _iv(e["q_early"][:, k - 1])[1],
                           "steps_after_start": e["n_late"][k - 1], "rate_previous_area": _pt(e["q_late"][:, k - 1]),
                           "rate_prev_lo": _iv(e["q_late"][:, k - 1])[0],
                           "rate_prev_hi": _iv(e["q_late"][:, k - 1])[1]})
        log(f"  distance-1 rates next {_pt(e['q_early'][:, 0]):.3f} / previous {_pt(e['q_late'][:, 0]):.3f}; "
            "relative share " + ", ".join(f"{k} {_pt(v):.4f}" for k, v in e["relative"].items())
            + "; slopes " + ", ".join(f"{k} {v:.2f}" for k, v in inj["slope"].items()))
    nb = np.mean([sum(visible(y) for y in Y) for Y in (B, A)])   # area boundaries of the reference call
    S["boundary"]["boundaries_mean"] = float(nb)
    S["boundary"]["implied_disagreement_share"] = {   # disagreement steps a relative share s_rel would make: s_rel * nb
        k: float(np.mean([_pt(rel[v][k]) for v in rel]) * nb / sum(int((a != b).sum()) for a, b in zip(A, B)))
        for k in rel["call1_vs_call2"]}
    S["boundary"]["mean_of_views"] = {     # calibrated relative share, mean of the two directions; per call half
        k: {"relative_calibrated": [_pt(v), _iv(v)],
            "per_call": [_pt(v) / 2, [x / 2 for x in _iv(v)]]}
        for k, v in ((k, (rel["call1_vs_call2"][k] + rel["call2_vs_call1"][k]) / 2) for k in rel["call1_vs_call2"])}
    pd.DataFrame(b_rows).to_csv(out / "boundary.csv", index=False)

    # Part 2
    R = per_proof_runs(A, B)
    rs = run_stats(R, W)
    S["runs"] = {k: [_pt(v), _iv(v)] for k, v in rs.items()}
    sh = run_shares(A, B, n_perm, seed)
    Wp = np.vstack([np.ones(P), W])
    tot = Wp @ sh["per_proof"].sum(1)
    obs = [(Wp @ sh["per_proof"][:, j]) / tot for j in range(3)]
    S["run_shares"] = {lab: {"observed": [_pt(o), _iv(o)], "permutation": float(sh["null"][j])}
                       for j, (lab, o) in enumerate(zip(("1", "2", "3+"), obs))}
    pd.DataFrame([{"statistic": k, "value": v[0], "lo": v[1][0], "hi": v[1][1]} for k, v in S["runs"].items()]
                 + [{"statistic": f"share_in_runs_{k}", "value": v["observed"][0], "lo": v["observed"][1][0],
                     "hi": v["observed"][1][1], "permutation": v["permutation"]} for k, v in S["run_shares"].items()]
                 ).to_csv(out / "runs.csv", index=False)
    log(f"runs: concordance {S['runs']['concordance'][0]:.3f} vs null {S['runs']['concordance_null'][0]:.3f}; "
        f"mean run {S['runs']['mean_run'][0]:.2f} vs {S['runs']['mean_run_null'][0]:.2f}")
    pd.DataFrame(off_rows).to_csv(out / "offsets.csv", index=False)

    # Part 3
    if rho:
        rp = rho_part(df, Path(repro), n_boot, seed, log)
        S["rho"] = {"haiku": rp["haiku"].to_dict("records"), "consensus": rp["consensus"].to_dict("records"),
                    "consensus_steps": rp["consensus_steps"], "consensus_changed": rp["consensus_changed"],
                    "consensus_changed_proofs": rp["consensus_changed_proofs"]}
        pd.concat([rp["haiku"].assign(labels="Haiku"), rp["consensus"].assign(labels="consensus")]).to_csv(
            out / "rho.csv", index=False)
    S["seconds"] = time.time() - t0
    S = _jsonable(S)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(report(S))
    log(f"done in {S['seconds']:.0f}s")
    return S


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    return o


# =========================================================================== report


def _v(x, d=3, pct=False) -> str:
    f = 100 if pct else 1
    return f"{f * x[0]:.{d}f} [{f * x[1][0]:.{d}f}, {f * x[1][1]:.{d}f}]"


NULL_TEXT = {"offsets_2_5": "pooled rate at offsets 2 to 5", "line_2_5": "line through offsets 2 to 5, at 1",
             "permutation": "within-proof permutation of disagreement positions"}


def report(S: dict) -> str:
    L = ["# Two identical whole-proof Haiku calls: off-by-one labels, blocks, rho_wp", "",
         f"Call 1: production labels (haiku/A); call 2: fresh run of the same request (haiku/A-rerun). {S['proofs']} "
         f"proofs, {S['steps']:,} steps both calls labelled. 95% percentile intervals from {S['n_boot']} bootstrap "
         f"resamples over proofs (seed {S['seed']}); permutation references from {S['n_perm']} draws per proof.", ""]
    for view, V in S["offsets"].items():
        L += [f"## 1. Off-by-one labels ({view.replace('_', ' ')})", "",
              f"Disagreement {_v(V['disagreement'], 1, True)}% of steps.", "",
              "| offset k | share of disagreements matching the other call at i-k or i+k | conditional match rate "
              "r_k (matches / opportunities) |", "|---|---|---|"]
        for k in OFFSETS:
            k = str(k)
            L.append(f"| {k} | {_v(V['any_match'][k], 1, True)}% | {_v(V['r'][k])} |")
        L += ["", "| reference for r_1 without shifts | r_1 reference | relative shift share (raw) | estimator slope | "
              "relative share, calibrated | per-call share |", "|---|---|---|---|---|---|"]
        for k, txt in NULL_TEXT.items():
            L.append(f"| {txt} | {_v(V['null_r1'][k])} | {_v(V['relative_share'][k], 2, True)}% | "
                     f"{V['injection']['slope'][k]:.2f} | {_v(V['relative_share_calibrated'][k], 2, True)}% | "
                     f"{_v(V['per_call_share'][k], 2, True)}% |")
        L.append("")
    for view, V in S["boundary"].items():
        if not view.startswith("call"):
            continue
        L += [f"## 1b. Area boundaries of the other call ({view.replace('_', ' ')})", "",
              "Rate at which the first call gives the area of the other call's next run (steps k before the run's "
              "end) or previous run (steps k after its start).", "",
              "| k | steps before end | next area | steps after start | previous area |", "|---|---|---|---|---|"]
        for k in OFFSETS:
            k = str(k)
            L.append(f"| {k} | {int(V['n_early'][int(k) - 1]):,} | {_v(V['q_early'][k])} | "
                     f"{int(V['n_late'][int(k) - 1]):,} | {_v(V['q_late'][k])} |")
        L += ["", "| reference at k = 1 | next-area excess | previous-area excess | relative moved share | "
              "estimator slope | calibrated |", "|---|---|---|---|---|---|"]
        for k, txt in NULL_TEXT.items():
            L.append(f"| {txt} | {_v(V['early'][k], 2, True)}% | {_v(V['late'][k], 2, True)}% | "
                     f"{_v(V['relative'][k], 2, True)}% | {V['injection']['slope'][k]:.2f} | "
                     f"{_v(V['relative_calibrated'][k], 2, True)}% |")
        L.append("")
    L += ["Mean of the two directions (calibrated):", "", "| reference | relative moved share | per-call share |",
          "|---|---|---|"]
    for k, v in S["boundary"]["mean_of_views"].items():
        L.append(f"| {NULL_TEXT[k]} | {_v(v['relative_calibrated'], 2, True)}% | {_v(v['per_call'], 2, True)}% |")
    L += ["", "Share of disagreement steps that relative share would make (relative share x area boundaries of the "
          f"reference call, {S['boundary']['boundaries_mean']:.0f} on average): "
          + "; ".join(f"{NULL_TEXT[k]} {100 * v:.1f}%" for k, v in S["boundary"]["implied_disagreement_share"].items())
          + ".", ""]
    r = S["runs"]
    L += ["## 2. Blocks of disagreement", "",
          f"Adjacent concordance P(disagree at i+1 | disagree at i): {_v(r['concordance'])}; within-proof "
          f"permutation {_v(r['concordance_null'])}; ratio {_v(r['concordance_ratio'], 2)}.", "",
          f"Mean run length of disagreements: {_v(r['mean_run'], 2)}; permutation {_v(r['mean_run_null'], 2)}; "
          f"ratio {_v(r['mean_run_ratio'], 2)}.", "",
          "| run length | share of disagreement steps | permutation |", "|---|---|---|"]
    for k, v in S["run_shares"].items():
        L.append(f"| {k} | {_v(v['observed'], 1, True)}% | {100 * v['permutation']:.1f}% |")
    if "rho" in S:
        L += ["", "## 3. rho_wp of each call", "", "| labels | proofs | steps | rho_wp [95% CI] |", "|---|---|---|---|"]
        for row in S["rho"]["haiku"] + S["rho"]["consensus"]:
            st = row.get("steps")
            st = "" if st is None or (isinstance(st, float) and not np.isfinite(st)) else f"{int(st):,}"
            L.append(f"| {row['set']} | {row['proofs']} | {st} | {row['rho_wp']:.3f} "
                     f"[{row['ci'][0]:.3f}, {row['ci'][1]:.3f}] |")
        L += ["", f"Consensus steps in every run: {S['rho']['consensus_steps']:,}; the two runs' consensus labels "
              f"differ on {S['rho']['consensus_changed']} of them ({S['rho']['consensus_changed_proofs']} proofs)."]
    L += ["", f"Run time {S.get('seconds', 0):.0f} s.", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--repro", default=str(REPRO))
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--n-perm", type=int, default=200)
    ap.add_argument("--inject-draws", type=int, default=20)
    ap.add_argument("--no-rho", action="store_true", help="skip Part 3 (goal-text matrices of all pilot steps)")
    a = ap.parse_args(argv)
    run(a.out, repro=Path(a.repro), n_boot=a.n_boot, seed=a.seed, n_perm=a.n_perm, inject_draws=a.inject_draws,
        rho=not a.no_rho)
    return 0


if __name__ == "__main__":
    sys.exit(main())
