"""Home area or heterogeneity? The home-and-excursion model against heterogeneity-aware area chains.

    python -m markov_lean.home_nulls --labels data/repro/pilot_judge_labels.parquet \\
        --steps data/repro/pilot_steps.parquet --out results/robustness/home_nulls

No API call: counting, expectation-maximisation (EM) and simulation in numpy, about 45 minutes on one core (most of it choosing K for the mixture).
The input is the sequence of consensus areas of each Mathlib proof (the two-digit Mathematics Subject
Classification (MSC) code on which both Claude judges agree, in step order), rebuilt from the saved judge labels
exactly as ``area_dynamics.py`` does; a proof's Mathlib file and folder come from the step table. These are the
same 7,781 sequences that ``home_model.py`` reads from its consensus table.

The question. The home-and-excursion model (M2 of ``home_model.py``) says each proof keeps a hidden home area it
returns to. A simpler reading is heterogeneity alone: each proof has a dominant area (64% of proofs never switch),
and the slow decay of the same-area curve comes from mixing proofs with different dominant areas, not from a memory
of where the proof has been. This module fits models that know about heterogeneity but have no home state:

* **Folder chain.** A first-order chain fitted separately for each Mathlib folder; each row backs off to the pooled
  chain with ``lam`` pseudo-moves (``lam`` chosen on the training folds).
* **Mixture of chains.** K first-order chains, each with its own first-area distribution and transition matrix,
  mixed per proof (fitted by EM, three restarts; K from 1 to 64 and the smoothing chosen on the training folds). The prediction uses
  the posterior over chains given the proof so far.
* **Dominant-area model.** Each proof has a fixed area distribution and draws every labelled step from it with no
  ordering (an exchangeable Polya urn). Online, the next area is predicted from the counts of the proof's own past
  areas plus ``beta`` pseudo-steps from a prior (the folder's area mix shrunk to the pooled mix).
* **Cache chain.** The pooled first-order chain mixed with the proof's own past-area frequencies (weight ``w``;
  the frequencies smoothed as in the dominant-area model).

They are compared with the first-order chain (M0), the second-order chain (M1) and M2, all taken unchanged from
``home_model.py``, on the same five folds grouped by Mathlib file and the same metrics (held-out log loss of the
next area, top-1 and top-3 accuracy, destination accuracy for switches, switch area under the receiver operating
characteristic curve (AUROC); 95% intervals from 1000 bootstrap resamples of proofs, with paired differences). Each
model fitted on all proofs is then simulated 20 times with the observed proof lengths, first areas and folders, and
the same-area curve at lags 1 to 10, the detour share, the immediate-return share and the share of proofs that never
switch are compared with the observed values and with a shuffle of each proof's own areas.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``prediction.csv``, ``simulation.csv``,
``hyperparameters.csv`` and the figure ``home_nulls.{pdf,png}`` (``--paper-figure`` also copies the PDF there).
"""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .home_model import Chain, HomeExcursion, D_MAX, score

KEY = ["proof_id", "step"]
LAGS = tuple(range(1, 11))
INNER_FOLDS = 3

M0, M1, M2 = "M0 first-order chain", "M1 second-order chain", "M2 home and excursion"
DOM_POOLED = "Dominant-area model, pooled prior"
FOLDER, MIX, DOM, CACHE = ("Folder chain", "Mixture of chains", "Dominant-area model", "Cache chain")
SHUFFLE, OBSERVED = "Within-proof shuffle", "Observed"


# ----------------------------------------------------------------------------- data

def load(labels: str | None = None, steps: str | None = None, consensus: str | None = None,
         transitions: str | None = None) -> tuple[pd.DataFrame, list[str]]:
    """One row per proof with 2+ consensus steps: proof_id, file, folder, seq (area indices).

    Either ``labels`` and ``steps`` (the saved judge labels and step table, rebuilt as in ``area_dynamics``) or
    ``consensus`` (proof_id, step, area) and ``transitions`` (pid, file, folder) as ``home_model`` reads them."""
    if consensus:
        c = pd.read_parquet(consensus)
        meta = pd.read_parquet(transitions, columns=["pid", "file", "folder"]).drop_duplicates("pid").set_index("pid")
        files, folders = meta["file"], meta["folder"]
    else:
        from .area_dynamics import consensus_areas

        c = consensus_areas(pd.read_parquet(labels))
        st = pd.read_parquet(steps, columns=["proof_id", "file_path"]).drop_duplicates("proof_id")
        st["proof_id"] = st["proof_id"].astype(str)
        files = st.set_index("proof_id")["file_path"].astype(str)
        folders = files.map(lambda f: f.split("/")[1] if f.count("/") >= 1 else "?")
    s = c.sort_values(KEY).groupby("proof_id", sort=True)["area"].apply(list)
    s = s[s.map(len) >= 2]
    areas = sorted({a for x in s for a in x})
    ix = {a: i for i, a in enumerate(areas)}
    df = pd.DataFrame({"proof_id": s.index, "seq": [np.array([ix[a] for a in x]) for x in s]})
    df["file"] = df["proof_id"].map(files).fillna("?")
    df["folder"] = df["proof_id"].map(folders).fillna("?")
    return df.reset_index(drop=True), areas


def _moves(seqs):
    pid = np.concatenate([np.full(len(s) - 1, i) for i, s in enumerate(seqs)])
    a = np.concatenate([s[:-1] for s in seqs])
    b = np.concatenate([s[1:] for s in seqs])
    return pid, a, b


def _draw(P, rng):
    """One categorical draw per row of P (rows need not be normalised)."""
    c = np.cumsum(P, 1)
    return np.minimum((c < rng.random(len(P))[:, None] * c[:, -1:]).sum(1), P.shape[1] - 1)


def _prefix_counts(s: np.ndarray, k: int) -> np.ndarray:
    """Row t: counts of each area among s[0..t], for t = 0..len(s)-2."""
    oh = np.zeros((len(s) - 1, k))
    oh[np.arange(len(s) - 1), s[:-1]] = 1
    return np.cumsum(oh, 0)


def _area_prior(seqs, folders, k, strength=50.0):
    """Per-folder area mix shrunk to the pooled mix (pseudo-count ``strength``), and the pooled mix."""
    glob = np.bincount(np.concatenate(seqs), minlength=k) + 1.0
    glob /= glob.sum()
    out = {}
    fol = np.asarray(folders, dtype=object)
    for f in sorted(set(folders)):
        c = np.bincount(np.concatenate([seqs[i] for i in np.nonzero(fol == f)[0]]), minlength=k)
        out[f] = (c + strength * glob) / (c.sum() + strength)
    return out, glob


def _pooled_chain(seqs, k, alpha=0.5):
    c = np.full((k, k), alpha)
    _, a, b = _moves(seqs)
    np.add.at(c, (a, b), 1)
    return c / c.sum(1, keepdims=True)


# ----------------------------------------------------------------------------- tuned base

class _Tuned:
    """Hyperparameters chosen by an inner grouped split of the training proofs (by Mathlib file when given)."""

    grid: list[dict] = [{}]

    def __init__(self, k: int, seed: int = 0, **fixed):
        self.k, self.seed, self.fixed = k, seed, fixed
        self.params: dict = {}
        self.inner: list = []

    def fit(self, seqs, folders, groups=None):
        seqs, folders = list(seqs), list(folders)
        grid = [self.fixed] if self.fixed else self.grid
        if len(grid) > 1 and len(seqs) >= 2 * INNER_FOLDS:
            from sklearn.model_selection import GroupKFold

            g = np.asarray(groups if groups is not None else np.arange(len(seqs)), dtype=object)
            n_groups = len(set(g.tolist()))
            nf = min(INNER_FOLDS, n_groups)
            losses = np.zeros(len(grid))
            if nf >= 2:
                for tr, te in GroupKFold(nf).split(seqs, groups=g):
                    s_tr, f_tr = [seqs[i] for i in tr], [folders[i] for i in tr]
                    s_te, f_te = [seqs[i] for i in te], [folders[i] for i in te]
                    for j, p in enumerate(grid):
                        self._fit(s_tr, f_tr, **p)
                        losses[j] += self._nll(s_te, f_te)
                self.inner = [{**p, "inner_log_loss": float(x / sum(len(s) - 1 for s in seqs))}
                              for p, x in zip(grid, losses)]
                best = grid[int(np.argmin(losses))]
            else:
                best = grid[0]
        else:
            best = grid[0]
        self.params = dict(best)
        self._fit(seqs, folders, **best)
        return self

    def _nll(self, seqs, folders) -> float:
        P = self.predict(seqs, folders)
        return float(-sum(np.log(np.clip(p[np.arange(len(s) - 1), s[1:]], 1e-12, None)).sum()
                          for p, s in zip(P, seqs)))


class FolderChain(_Tuned):
    grid = [{"lam": v} for v in (1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0)]

    def _fit(self, seqs, folders, lam=10.0):
        k = self.k
        self.P0 = _pooled_chain(seqs, k)
        self.P = {}
        fol = np.asarray(folders, dtype=object)
        for f in sorted(set(folders)):
            c = np.zeros((k, k))
            ss = [seqs[i] for i in np.nonzero(fol == f)[0]]
            _, a, b = _moves(ss)
            np.add.at(c, (a, b), 1)
            self.P[f] = (c + lam * self.P0) / (c.sum(1, keepdims=True) + lam)

    def predict(self, seqs, folders):
        return [self.P.get(f, self.P0)[s[:-1]] for s, f in zip(seqs, folders)]

    def simulate(self, first, lengths, folders, rng):
        n, T = len(first), int(max(lengths))
        names = sorted(self.P)
        stack = np.stack([self.P[f] for f in names] + [self.P0])
        fi = np.array([names.index(f) if f in self.P else len(names) for f in folders])
        X = np.zeros((n, T), dtype=int)
        X[:, 0] = first
        for t in range(1, T):
            X[:, t] = _draw(stack[fi, X[:, t - 1]], rng)
        return [X[i, :lengths[i]] for i in range(n)]


class MixtureChains(_Tuned):
    """K first-order chains mixed per proof; rows smoothed towards the pooled chain with ``beta`` pseudo-moves."""

    grid = [{"K": v, "beta": b} for v in (1, 2, 4, 8, 16, 32, 64) for b in (1.0, 3.0)]

    def _fit(self, seqs, folders, K=4, beta=1.0, restarts=3, max_iter=300, tol=1e-7):
        k = self.k
        self.P0 = _pooled_chain(seqs, k)
        pid, a, b = _moves(seqs)
        first = np.array([s[0] for s in seqs])
        n = len(seqs)
        glob = np.bincount(np.concatenate(seqs), minlength=k) + 1.0
        glob /= glob.sum()
        ab = a * k + b
        best = None
        rng = np.random.default_rng(self.seed)
        for r in range(restarts if K > 1 else 1):
            R = rng.dirichlet(np.ones(K), n)
            prev = -np.inf
            for it in range(max_iter):
                # M-step
                pi = R.mean(0) + 1e-12
                mu = np.stack([np.bincount(first, weights=R[:, z], minlength=k) for z in range(K)]) + glob[None]
                mu /= mu.sum(1, keepdims=True)
                T = np.stack([np.bincount(ab, weights=R[pid, z], minlength=k * k).reshape(k, k) for z in range(K)])
                T = (T + beta * self.P0[None]) / (T.sum(2, keepdims=True) + beta)
                # E-step
                lT = np.log(T)
                L = np.log(pi)[None] + np.log(mu[:, first]).T
                L += np.stack([np.bincount(pid, weights=lT[z].ravel()[ab], minlength=n) for z in range(K)], 1)
                m = L.max(1, keepdims=True)
                ll = float((m[:, 0] + np.log(np.exp(L - m).sum(1))).sum())
                R = np.exp(L - m)
                R /= R.sum(1, keepdims=True)
                if ll - prev < tol * abs(ll):
                    break
                prev = ll
            if best is None or ll > best[0]:
                best = (ll, pi, mu, T, it + 1)
        self.loglik_train, self.pi, self.mu, self.T, self.iterations = best
        self.K = K

    def predict(self, seqs, folders=None):
        lT, lpi, lmu = np.log(self.T), np.log(self.pi), np.log(self.mu)
        out = []
        for s in seqs:
            steps = lT[:, s[:-1], s[1:]].T                              # (n-1, K)
            L = lpi[None] + lmu[:, s[0]][None] + np.vstack([np.zeros((1, self.K)), np.cumsum(steps, 0)[:-1]])
            W = np.exp(L - L.max(1, keepdims=True))
            W /= W.sum(1, keepdims=True)
            out.append(np.einsum("tz,ztj->tj", W, self.T[:, s[:-1]]))
        return out

    def simulate(self, first, lengths, folders, rng):
        n, T = len(first), int(max(lengths))
        post = self.pi[None] * self.mu[:, first].T
        z = _draw(post, rng)
        X = np.zeros((n, T), dtype=int)
        X[:, 0] = first
        for t in range(1, T):
            X[:, t] = _draw(self.T[z, X[:, t - 1]], rng)
        return [X[i, :lengths[i]] for i in range(n)]


class DominantArea(_Tuned):
    """Exchangeable: each step is drawn from the proof's own area distribution, learned online (Polya urn)."""

    grid = [{"beta": v} for v in (0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0)]

    def _fit(self, seqs, folders, beta=1.0, pooled=False):
        self.prior, self.glob = _area_prior(seqs, folders, self.k)
        if pooled:
            self.prior = {}
        self.beta = beta

    def _g(self, f):
        return self.prior.get(f, self.glob)

    def _cache(self, s, f):
        C = _prefix_counts(s, self.k) + self.beta * self._g(f)[None]
        return C / C.sum(1, keepdims=True)

    def predict(self, seqs, folders):
        return [self._cache(s, f) for s, f in zip(seqs, folders)]

    def simulate(self, first, lengths, folders, rng):
        n, T, k = len(first), int(max(lengths)), self.k
        C = np.stack([self.beta * self._g(f) for f in folders])
        C[np.arange(n), first] += 1
        X = np.zeros((n, T), dtype=int)
        X[:, 0] = first
        for t in range(1, T):
            X[:, t] = _draw(C, rng)
            C[np.arange(n), X[:, t]] += 1
        return [X[i, :lengths[i]] for i in range(n)]


class CacheChain(DominantArea):
    """(1 - w) times the pooled first-order chain plus w times the proof's own past-area frequencies."""

    grid = [{"w": w, "beta": b} for w in (0.1, 0.3, 0.5, 0.7, 0.8, 0.9, 0.95) for b in (0.03, 0.1, 0.3, 1.0, 3.0)]

    def _fit(self, seqs, folders, w=0.2, beta=1.0):
        super()._fit(seqs, folders, beta=beta)
        self.w = w
        self.P0 = _pooled_chain(seqs, self.k)

    def predict(self, seqs, folders):
        return [(1 - self.w) * self.P0[s[:-1]] + self.w * self._cache(s, f) for s, f in zip(seqs, folders)]

    def simulate(self, first, lengths, folders, rng):
        n, T, k = len(first), int(max(lengths)), self.k
        C = np.zeros((n, k))
        C[np.arange(n), first] = 1
        G = np.stack([self.beta * self._g(f) for f in folders])
        X = np.zeros((n, T), dtype=int)
        X[:, 0] = first
        for t in range(1, T):
            cache = (C + G) / (C.sum(1, keepdims=True) + self.beta)
            X[:, t] = _draw((1 - self.w) * self.P0[X[:, t - 1]] + self.w * cache, rng)
            C[np.arange(n), X[:, t]] += 1
        return [X[i, :lengths[i]] for i in range(n)]


class DominantAreaPooled(DominantArea):
    """The dominant-area model with the pooled area mix as its prior (no folder)."""

    grid = [{"beta": v, "pooled": True} for v in (0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0)]


class Shuffle:
    """Not a predictive model: each proof's own areas in random order (simulation only)."""

    def __init__(self, seqs):
        self.seqs = seqs

    def simulate(self, first, lengths, folders, rng):
        return [rng.permutation(s) for s in self.seqs]


def make_models(k: int, seed: int = 0) -> dict:
    return {M0: lambda: Chain(k, 1), M1: lambda: Chain(k, 2), M2: lambda: HomeExcursion(k, D_MAX),
            FOLDER: lambda: FolderChain(k, seed), MIX: lambda: MixtureChains(k, seed),
            DOM: lambda: DominantArea(k, seed), CACHE: lambda: CacheChain(k, seed),
            DOM_POOLED: lambda: DominantAreaPooled(k, seed)}


def _fit(m, seqs, folders, groups):
    return m.fit(seqs, folders, groups=groups) if isinstance(m, _Tuned) else m.fit(seqs, folders)


# ----------------------------------------------------------------------------- held-out prediction

def crossval(df: pd.DataFrame, k: int, folds: int = 5, models: dict | None = None, seed: int = 0,
             verbose: bool = False, cache: str | None = None) -> tuple[dict, list[dict]]:
    """Held-out predictive distributions for every move, per model; the hyperparameters chosen per fold.

    With ``cache`` (a folder), each fold's predictions are saved there and reused on a rerun."""
    import pickle

    from sklearn.model_selection import GroupKFold

    models = models or make_models(k, seed)
    seqs, fol, files = list(df["seq"]), list(df["folder"]), list(df["file"])
    out = {m: [None] * len(df) for m in models}
    chosen = []
    for f, (tr, te) in enumerate(GroupKFold(folds).split(df, groups=df["file"])):
        for name, mk in models.items():
            t0 = time.time()
            ck = Path(cache) / f"fold{f}_{name.replace(' ', '_').replace(',', '')}.pkl" if cache else None
            if ck is not None and ck.exists():
                P, params = pickle.loads(ck.read_bytes())
            else:
                m = _fit(mk(), [seqs[i] for i in tr], [fol[i] for i in tr], [files[i] for i in tr])
                P = m.predict([seqs[i] for i in te], [fol[i] for i in te])
                params = m.params if isinstance(m, _Tuned) else None
                if ck is not None:
                    ck.parent.mkdir(parents=True, exist_ok=True)
                    ck.write_bytes(pickle.dumps((P, params)))
            for i, p in zip(te, P):
                out[name][i] = p
            if params is not None:
                chosen.append({"fold": f, "model": name, **params})
            if verbose:
                print(f"fold {f} {name}: {time.time() - t0:.0f}s {params or ''}", flush=True)
    return out, chosen


# ----------------------------------------------------------------------------- simulated against observed

STATS = [f"same_area_lag_{k}" for k in LAGS] + ["detour_share", "immediate_return_share",
                                                 "detour_share_leaving_first_area",
                                                 "detour_share_leaving_other_area", "switch_rate",
                                                 "share_of_proofs_that_never_switch"]


def proof_counts(seqs: list[np.ndarray], k: int) -> np.ndarray:
    """Per-proof counts behind every statistic (rows: proofs), so corpus values are ratios of sums.

    Columns: same/pairs for each lag; moves, switches, detours, immediate returns, switches leaving the first
    area, detours among them, never switches (0/1)."""
    L = np.array([len(s) for s in seqs])
    n, T = len(seqs), int(L.max())
    X = np.full((n, T), -1)
    for i, s in enumerate(seqs):
        X[i, :len(s)] = s
    valid = X >= 0
    cols = []
    for lag in LAGS:
        if lag < T:
            v = valid[:, lag:]
            cols += [((X[:, :-lag] == X[:, lag:]) & v).sum(1), v.sum(1)]
        else:
            cols += [np.zeros(n), np.zeros(n)]
    sw = (X[:, :-1] != X[:, 1:]) & valid[:, 1:]
    # last position of each area in each proof
    last = np.full((n, k), -1)
    for a in range(k):
        m = X == a
        has = m.any(1)
        last[has, a] = T - 1 - np.argmax(m[has, ::-1], 1)
    cur = np.where(valid[:, :-1], X[:, :-1], 0)
    det = sw & (np.take_along_axis(last, cur, 1) > np.arange(T - 1)[None])
    imm = np.zeros_like(sw)
    if T > 2:
        imm[:, :-1] = sw[:, :-1] & (X[:, 2:] == X[:, :-2]) & valid[:, 2:]
    from_first = X[:, :-1] == X[:, [0]]
    cols += [L - 1, sw.sum(1), det.sum(1), imm.sum(1), (sw & from_first).sum(1), (det & from_first).sum(1),
             (sw.sum(1) == 0)]
    return np.stack(cols, 1).astype(float)


def stats(tot: np.ndarray, n_proofs: float) -> np.ndarray:
    nl = len(LAGS)
    lag = tot[0:2 * nl:2] / np.maximum(tot[1:2 * nl:2], 1)
    moves, sw, det, imm, swf, detf, never = tot[2 * nl:]
    return np.concatenate([lag, [det / max(sw, 1), imm / max(sw, 1), detf / max(swf, 1),
                                 (det - detf) / max(sw - swf, 1), sw / max(moves, 1), never / n_proofs]])


def observed(seqs, k, n_boot=1000, seed=0) -> dict:
    rng = np.random.default_rng(seed)
    M = proof_counts(seqs, k)
    n = len(M)
    bs = np.stack([stats(M[rng.integers(0, n, n)].sum(0), n) for _ in range(n_boot)])
    return {"value": stats(M.sum(0), n), "lo": np.percentile(bs, 2.5, 0), "hi": np.percentile(bs, 97.5, 0)}


def simulated(model, df: pd.DataFrame, k: int, reps: int = 20, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    first = np.array([s[0] for s in df["seq"]])
    lengths = np.array([len(s) for s in df["seq"]])
    fol = list(df["folder"])
    runs = np.stack([stats(proof_counts(model.simulate(first, lengths, fol, rng), k).sum(0), len(df))
                     for _ in range(reps)])
    return {"value": runs.mean(0), "lo": np.percentile(runs, 2.5, 0), "hi": np.percentile(runs, 97.5, 0)}


def sim_table(curves: dict) -> pd.DataFrame:
    rows = []
    for name, c in curves.items():
        for j, st in enumerate(STATS):
            rows.append({"series": name, "statistic": st, "value": float(c["value"][j]), "lo": float(c["lo"][j]),
                         "hi": float(c["hi"][j])})
    return pd.DataFrame(rows)


def curves_from_table(sim: pd.DataFrame) -> dict:
    out = {}
    for name in dict.fromkeys(sim["series"]):
        g = sim[sim["series"] == name].set_index("statistic").loc[STATS]
        out[name] = {c: g[c].to_numpy() for c in ("value", "lo", "hi")}
    return out


def gaps(curves: dict) -> dict:
    o = curves[OBSERVED]["value"]
    idx = [STATS.index(f"same_area_lag_{k}") for k in LAGS[1:]]
    out = {}
    for name, c in curves.items():
        if name == OBSERVED:
            continue
        v = c["value"]
        out[name] = {"same_area_gap_lags_2_to_10": float(np.abs(v[idx] - o[idx]).mean()),
                     "same_area_gap_lags_6_to_10": float(np.abs(v[idx[4:]] - o[idx[4:]]).mean()),
                     **{f"{st}_minus_observed": float(v[STATS.index(st)] - o[STATS.index(st)])
                        for st in ("same_area_lag_1", "same_area_lag_6", "same_area_lag_10", "detour_share",
                                   "immediate_return_share", "share_of_proofs_that_never_switch")}}
    return out


# ----------------------------------------------------------------------------- figure

SERIES_STYLE = {  # colour, marker, line style
    OBSERVED: ("black", "o", "none"), SHUFFLE: ("#8A8B8C", "x", "--"),
    M0: ("#1F5A96", "s", "-"), M2: ("#A31F34", "o", "-"),
    FOLDER: ("#4B4B4B", "D", "-."), MIX: ("#8FB3D9", "^", "-"),
    DOM: ("#D88A96", "v", ":"), CACHE: ("#750014", "P", "--"), M1: ("#C2C0BF", "<", "-"),
    DOM_POOLED: ("#C2C0BF", ">", ":"),
}
SHORT = {OBSERVED: "observed", SHUFFLE: "within-proof shuffle", M0: "M0 first-order chain",
         M1: "M1 second-order chain", M2: "M2 home and excursion", FOLDER: "folder chain",
         MIX: "mixture of chains", DOM: "dominant-area model", CACHE: "cache chain",
         DOM_POOLED: "dominant-area model, pooled prior"}


def figure(pred: pd.DataFrame, curves: dict, out: Path) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.9), layout="constrained",
                                 gridspec_kw={"width_ratios": [0.9, 1.1, 1.1]})
        # A: held-out log loss
        ax = axes[0]
        p = pred[pred["model"].isin(SHORT) & ~pred["model"].isin([M1, DOM_POOLED])].sort_values("ll", ascending=False)
        p = p.reset_index(drop=True)
        for i, r in p.iterrows():
            c, mk, _ = SERIES_STYLE[r["model"]]
            ax.errorbar(r["ll"], i, xerr=[[max(r["ll"] - r["ll_lo"], 0)], [max(r["ll_hi"] - r["ll"], 0)]], color=c, marker=mk,
                        ms=4.5, capsize=2, lw=1, mec="black" if c in ("#C2C0BF", "#8FB3D9", "#D88A96") else c,
                        mew=0.5)
        ax.set_yticks(range(len(p)), [SHORT[m].replace(" home and excursion", "\nhome and excursion")
                                      .replace(" first-order chain", "\nfirst-order chain") for m in p["model"]],
                      fontsize=8)
        ax.set_ylim(-0.6, len(p) - 0.4)
        ax.set_xlabel("held-out log loss\n(nats per move)")
        ax.grid(axis="x", color=style.COLORS["gray_bg"], lw=0.6)
        # B: same area at lag k
        ax = axes[1]
        x = np.array(LAGS)
        lag_ix = [STATS.index(f"same_area_lag_{k}") for k in LAGS]
        for name, c in curves.items():
            if name in (OBSERVED, M1, DOM_POOLED):
                continue
            col, mk, ls = SERIES_STYLE[name]
            ax.plot(x, c["value"][lag_ix], color=col, marker=mk, ls=ls, ms=3.5, lw=1.2, label=SHORT[name])
        o = curves[OBSERVED]
        v = o["value"][lag_ix]
        ax.errorbar(x, v, yerr=[np.maximum(v - o["lo"][lag_ix], 0), np.maximum(o["hi"][lag_ix] - v, 0)], color="black", marker="o", ms=4, lw=0,
                    elinewidth=1, capsize=2, zorder=5, label="observed")
        ax.set_xlabel("lag k (labelled steps)")
        ax.set_ylabel("same area k steps later")
        ax.set_xticks(x[::1], [str(t) if t % 2 == 1 or t == 10 else "" for t in x])
        # C: detours, immediate returns, proofs that never switch
        ax = axes[2]
        keys = [("detour_share", "detours"), ("immediate_return_share", "immediate\nreturns"),
                ("share_of_proofs_that_never_switch", "never\nswitch")]
        names = [n for n in curves if n not in (M1, DOM_POOLED)]
        off = np.linspace(-0.36, 0.36, len(names))
        for j, (key, _) in enumerate(keys):
            jj = STATS.index(key)
            for i, name in enumerate(names):
                c = curves[name]
                col, mk, _ = SERIES_STYLE[name]
                val = c["value"][jj]
                ax.errorbar(j + off[i], val, yerr=[[max(val - c["lo"][jj], 0)], [max(c["hi"][jj] - val, 0)]], color=col, marker=mk,
                            ms=4, capsize=1.5, lw=0.9, zorder=5 if name == OBSERVED else 3)
        ax.set_xticks(range(len(keys)), [k[1] for k in keys], fontsize=8)
        ax.set_xlim(-0.5, len(keys) - 0.5)
        ax.set_ylim(0, 1)
        ax.set_ylabel("share")
        h, lab = axes[1].get_legend_handles_labels()
        order = [lab.index("observed")] + [i for i, t in enumerate(lab) if t != "observed"]
        fig.legend([h[i] for i in order], [lab[i] for i in order], loc="outside lower center", ncol=4,
                   frameon=False, fontsize=8)
        style.panel_labels(axes, xs=[-0.95, -0.28, -0.28])
        files = style.save(fig, out / "home_nulls")
        style.check(fig, out / "home_nulls")
        plt.close(fig)
    return files


# ----------------------------------------------------------------------------- report

def _ci(v, lo, hi, f="{:.3f}"):
    return f"{f.format(v)} [{f.format(lo)}, {f.format(hi)}]"


def reading(pred: pd.DataFrame, curves: dict, g: dict) -> list[str]:
    P = pred.set_index("model")
    het = [FOLDER, MIX, DOM, CACHE]
    best = min(het, key=lambda m: P.loc[m, "ll"])
    o = curves[OBSERVED]["value"]
    j6, jd, jn = STATS.index("same_area_lag_6"), STATS.index("detour_share"), \
        STATS.index("share_of_proofs_that_never_switch")
    d = -P.loc[best, "M2_minus_ll"]
    lo, hi = -P.loc[best, "M2_minus_ll_hi"], -P.loc[best, "M2_minus_ll_lo"]
    out = [f"Held out by Mathlib file, the best heterogeneity-aware model is the {best.lower()} (log loss "
           f"{_ci(P.loc[best, 'll'], P.loc[best, 'll_lo'], P.loc[best, 'll_hi'])}); M2 scores "
           f"{_ci(P.loc[M2, 'll'], P.loc[M2, 'll_lo'], P.loc[M2, 'll_hi'])}. Paired over proofs, the "
           f"{best.lower()} minus M2 is {d:+.4f} [{lo:+.4f}, {hi:+.4f}] nats per move "
           + ("(M2 is better)." if lo > 0 else "(the heterogeneity model is better)." if hi < 0 else
              "(the interval includes zero).")]
    for m in het:
        dd = -P.loc[m, "M2_minus_ll"]
        out.append(f"{m}: log loss {_ci(P.loc[m, 'll'], P.loc[m, 'll_lo'], P.loc[m, 'll_hi'])}, minus M2 "
                   f"{dd:+.4f} [{-P.loc[m, 'M2_minus_ll_hi']:+.4f}, {-P.loc[m, 'M2_minus_ll_lo']:+.4f}]; switch "
                   f"AUROC {P.loc[m, 'auc']:.3f} (M2 {P.loc[M2, 'auc']:.3f}); destination top-1 "
                   f"{P.loc[m, 'dtop1']:.3f} (M2 {P.loc[M2, 'dtop1']:.3f}).")
    sim = ", ".join(f"{SHORT[m]} {curves[m]['value'][j6]:.3f}" for m in curves if m != OBSERVED)
    out.append(f"Same area 6 labelled steps later: observed {o[j6]:.3f}; {sim}.")
    det = ", ".join(f"{SHORT[m]} {curves[m]['value'][jd]:.3f}" for m in curves if m != OBSERVED)
    out.append(f"Detour share: observed {o[jd]:.3f}; {det}.")
    nev = ", ".join(f"{SHORT[m]} {curves[m]['value'][jn]:.3f}" for m in curves if m != OBSERVED)
    out.append(f"Share of proofs that never switch: observed {o[jn]:.3f}; {nev}.")
    return out


def _edge_notes(hyp: pd.DataFrame) -> list[str]:
    """A line for every hyperparameter that was chosen at the edge of its grid."""
    grids = {FOLDER: FolderChain.grid, MIX: MixtureChains.grid, DOM: DominantArea.grid, CACHE: CacheChain.grid,
             DOM_POOLED: DominantAreaPooled.grid}
    out = []
    for name, grid in grids.items():
        h = hyp[hyp["model"] == name]
        for key in grid[0]:
            vals = sorted({float(g[key]) for g in grid if not isinstance(g[key], bool)})
            if key not in h or not vals:
                continue
            chosen = pd.to_numeric(h[key], errors="coerce").dropna()
            for edge, word in ((vals[0], "smallest"), (vals[-1], "largest")):
                if len(vals) > 1 and len(chosen) and (chosen == edge).all():
                    out.append(f"Note: for the {name.lower()}, `{key}` = {edge:g} was chosen in every fold, the "
                               f"{word} value tried; its held-out score may improve further beyond the grid.")
    return out + ([""] if out else [])


def render(summary: dict, pred: pd.DataFrame, sim: pd.DataFrame, hyp: pd.DataFrame) -> str:
    d = summary["data"]
    L = [
        "# Home area or heterogeneity? The home-and-excursion model against heterogeneity-aware chains", "",
        f"Inputs: {summary['inputs']}. {d['proofs']} Mathlib proofs with two or more consensus-labelled steps "
        f"(steps where both Claude judges give the same two-digit Mathematics Subject Classification (MSC) code), "
        f"{d['moves']} moves between consecutive labelled steps, {d['switches']} of them switches, {d['areas']} "
        f"areas; {d['share_never_switch']:.1%} of proofs never switch. No API call. Command: `{summary['command']}` "
        f"({summary['seconds']:.0f} s).", "",
        "## Question", "",
        "Mathlib proofs stay in an area far longer than a first-order area chain predicts. The home-and-excursion "
        "model (M2, `home_model.py`) explains this with a hidden home area that each proof returns to. A simpler "
        "explanation is heterogeneity alone: each proof has a dominant area, and pooling proofs with different "
        "dominant areas makes the same-area curve decay slowly with no memory of where the proof has been. The "
        "models below know about heterogeneity but have no home state.", "",
        "## Models", "",
        "* **M0, M1, M2**: the first-order chain, the second-order chain and the home-and-excursion model, "
        "unchanged from `home_model.py`.",
        "* **Folder chain**: a first-order chain per Mathlib folder, each row backed off to the pooled chain with "
        "`lam` pseudo-moves.",
        "* **Mixture of chains**: K first-order chains, each with its own first-area distribution and transition "
        "matrix, mixed per proof; fitted by expectation-maximisation (EM, three restarts). The prediction weights the "
        "chains by their posterior given the proof so far.",
        "* **Dominant-area model**: each proof draws every labelled step from its own fixed area distribution, with "
        "no ordering (an exchangeable Polya urn). The next area is predicted from the proof's past area counts plus "
        "`beta` pseudo-steps from the folder's area mix (shrunk to the pooled mix).",
        "* **Cache chain**: `(1 - w)` times the pooled first-order chain plus `w` times the proof's own past-area "
        "frequencies (smoothed as in the dominant-area model).",
        "* **Within-proof shuffle** (simulation only): each proof's own areas in random order.", "",
        "Hyperparameters (`lam`, K, `beta`, `w`) are chosen on each training fold by an inner three-fold split grouped "
        "by Mathlib file, never on the held-out fold. Chosen values:", "",
        _plain_md(hyp), "",
        *_edge_notes(hyp), 
        "## 1. Held-out prediction of the next area (5 folds grouped by Mathlib file)", "",
        "Per move, averaged over held-out moves; 95% intervals from "
        f"{summary['n_boot']} bootstrap resamples of proofs. Log loss is minus the mean log probability of the area "
        "that came next, in nats (lower is better). Destination accuracy is for switches only, ranking the true "
        "destination among the other areas. The switch AUROC (area under the receiver operating characteristic "
        "curve) is the chance that a random switching move gets a higher switch probability than a random staying "
        "move (0.5 is chance).", "",
        "| model | log loss | next area top-1 | next area top-3 | destination top-1 | destination top-3 | switch AUROC |",
        "|---|---|---|---|---|---|---|",
    ]
    for _, r in pred.iterrows():
        L.append(f"| {r['model']} | {_ci(r['ll'], r['ll_lo'], r['ll_hi'])} | "
                 f"{_ci(r['top1'], r['top1_lo'], r['top1_hi'])} | {_ci(r['top3'], r['top3_lo'], r['top3_hi'])} | "
                 f"{_ci(r['dtop1'], r['dtop1_lo'], r['dtop1_hi'])} | {_ci(r['dtop3'], r['dtop3_lo'], r['dtop3_hi'])} | "
                 f"{_ci(r['auc'], r['auc_lo'], r['auc_hi'])} |")
    L += ["", "Paired differences of each model from M2 on the same bootstrap resamples (positive log loss difference "
          "and negative AUROC or accuracy difference mean the model is worse than M2):", "",
          "| model minus M2 | log loss | switch AUROC | destination top-1 |", "|---|---|---|---|"]
    for _, r in pred.iterrows():
        if r["model"] == M2:
            continue
        L.append(f"| {r['model']} | {-r['M2_minus_ll']:+.4f} [{-r['M2_minus_ll_hi']:+.4f}, {-r['M2_minus_ll_lo']:+.4f}]"
                 f" | {-r['M2_minus_auc']:+.3f} [{-r['M2_minus_auc_hi']:+.3f}, {-r['M2_minus_auc_lo']:+.3f}] | "
                 f"{-r['M2_minus_dtop1']:+.3f} [{-r['M2_minus_dtop1_hi']:+.3f}, {-r['M2_minus_dtop1_lo']:+.3f}] |")
    series = list(summary["series"])
    L += ["", "## 2. Simulated against observed", "",
          f"Each model is fitted on all proofs and run forward {summary['reps']} times with the observed proof lengths, "
          "first areas and folders; the shuffle permutes each proof's own areas the same number of times. Observed "
          "values carry 95% bootstrap intervals over proofs; simulated values are the mean of the runs with the 2.5 "
          "to 97.5 percentile range of the runs in brackets. A detour is a switch away from an area to which the proof "
          "later returns; an immediate return is a detour that comes back at the next labelled step. Figure: "
          "`home_nulls.png` (A: held-out log loss; B: same area k steps later; C: detour share, immediate-return share "
          "and share of proofs that never switch).", "",
          "| statistic | " + " | ".join(series) + " |", "|---" * (len(series) + 1) + "|"]
    S = sim.set_index(["series", "statistic"])
    for st in STATS:
        cells = [_ci(S.loc[(s, st), "value"], S.loc[(s, st), "lo"], S.loc[(s, st), "hi"]) for s in series]
        L.append(f"| {st.replace('_', ' ')} | " + " | ".join(cells) + " |")
    L += ["", "Gaps between simulated and observed (mean absolute gap of the same-area curve; signed differences "
          "otherwise):", "",
          "| series | same area, lags 2-10 | same area, lags 6-10 | lag 1 | lag 6 | lag 10 | detour share | "
          "immediate return | never switch |", "|---|---|---|---|---|---|---|---|---|"]
    for name, gg in summary["gaps"].items():
        L.append(f"| {name} | {gg['same_area_gap_lags_2_to_10']:.3f} | {gg['same_area_gap_lags_6_to_10']:.3f} | "
                 f"{gg['same_area_lag_1_minus_observed']:+.3f} | {gg['same_area_lag_6_minus_observed']:+.3f} | "
                 f"{gg['same_area_lag_10_minus_observed']:+.3f} | {gg['detour_share_minus_observed']:+.3f} | "
                 f"{gg['immediate_return_share_minus_observed']:+.3f} | "
                 f"{gg['share_of_proofs_that_never_switch_minus_observed']:+.3f} |")
    L += ["", "## 3. Numbers in words", ""] + [f"* {x}" for x in summary["reading"]] + [""]
    return "\n".join(L)


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    return x


# ----------------------------------------------------------------------------- run

def run(out: str, labels: str | None = None, steps: str | None = None, consensus: str | None = None,
        transitions: str | None = None, folds: int = 5, reps: int = 20, n_boot: int = 1000, seed: int = 0,
        verbose: bool = True, command: str = "", paper_figure: str | None = None,
        models: dict | None = None, cache: str | None = None) -> dict:
    t0 = time.time()
    df, areas = load(labels, steps, consensus, transitions)
    k = len(areas)
    seqs, fol, files = list(df["seq"]), list(df["folder"]), list(df["file"])
    moves = sum(len(s) - 1 for s in seqs)
    switches = sum(int((s[1:] != s[:-1]).sum()) for s in seqs)
    never = float(np.mean([(s[1:] == s[:-1]).all() for s in seqs]))
    inputs = {"consensus": consensus, "transitions": transitions} if consensus else {"labels": labels, "steps": steps}
    summary: dict = {"inputs": inputs, "command": command, "n_boot": n_boot, "reps": reps, "folds": folds,
                     "data": {"proofs": len(df), "moves": moves, "switches": switches, "areas": k,
                              "share_never_switch": never}}
    models = models or make_models(k, seed)
    preds, chosen = crossval(df, k, folds, models, seed=seed, verbose=verbose, cache=cache)
    pred = score(df, preds, n_boot=n_boot, seed=seed)
    summary["prediction"] = pred.to_dict("records")
    hyp = pd.DataFrame(chosen)
    # full-data fits for simulation
    sim_names = [M0, M2, FOLDER, MIX, DOM, CACHE, M1, DOM_POOLED]
    fitted = {}
    for name in sim_names:
        if name in models:
            fitted[name] = _fit(models[name](), seqs, fol, files)
            if isinstance(fitted[name], _Tuned):
                hyp = pd.concat([hyp, pd.DataFrame([{"fold": "all", "model": name, **fitted[name].params}])])
            if verbose:
                print(f"full fit {name}: {time.time() - t0:.0f}s", flush=True)
    curves = {OBSERVED: observed(seqs, k, n_boot=n_boot, seed=seed),
              SHUFFLE: simulated(Shuffle(seqs), df, k, reps=reps, seed=seed + 1)}
    for name, m in fitted.items():
        curves[name] = simulated(m, df, k, reps=reps, seed=seed + 1)
    sim = sim_table(curves)
    summary["series"] = list(curves)
    summary["gaps"] = gaps(curves)
    summary["hyperparameters"] = hyp.to_dict("records")
    summary["mixture_full_fit"] = ({"K": fitted[MIX].K, "weights": fitted[MIX].pi.tolist(),
                                    "em_iterations": fitted[MIX].iterations} if MIX in fitted else None)
    summary["reading"] = reading(pred, curves, summary["gaps"]) if all(
        m in fitted for m in (M2, FOLDER, MIX, DOM, CACHE)) else []
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    pred.to_csv(o / "prediction.csv", index=False)
    sim.to_csv(o / "simulation.csv", index=False)
    hyp.to_csv(o / "hyperparameters.csv", index=False)
    (o / "summary.json").write_text(json.dumps(_jsonable(summary), indent=1))
    files_out = figure(pred, curves, o)
    if paper_figure:
        Path(paper_figure).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(files_out[0], paper_figure)
    from . import style
    summary["figure_font"] = style.font_in_use()
    summary["seconds"] = round(time.time() - t0, 1)
    (o / "summary.json").write_text(json.dumps(_jsonable(summary), indent=1))
    (o / "REPORT.md").write_text(render(summary, pred, sim, hyp.astype(object).where(hyp.notna(), "").astype(str)))
    return summary



def _plain_md(df: pd.DataFrame) -> str:
    """Markdown table without the optional tabulate dependency."""
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--consensus", default="", help="consensus table as home_model reads it (instead of --labels)")
    ap.add_argument("--transitions", default="", help="move table with pid, file, folder (with --consensus)")
    ap.add_argument("--out", default="results/robustness/home_nulls")
    ap.add_argument("--paper-figure", default="", help="also copy the PDF figure here")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cache", default="", help="folder for per-fold predictions, reused on a rerun")
    ap.add_argument("--figure-only", action="store_true", help="redraw the figure from the CSV files in --out")
    a = ap.parse_args(argv)
    if a.figure_only:
        o = Path(a.out)
        files = figure(pd.read_csv(o / "prediction.csv"), curves_from_table(pd.read_csv(o / "simulation.csv")), o)
        if a.paper_figure:
            shutil.copyfile(files[0], a.paper_figure)
        print(files)
        return 0
    if a.consensus:
        cmd = f"python -m markov_lean.home_nulls --consensus {a.consensus} --transitions {a.transitions} --out {a.out}"
    else:
        cmd = f"python -m markov_lean.home_nulls --labels {a.labels} --steps {a.steps} --out {a.out}"
    if a.paper_figure:
        cmd += f" --paper-figure {a.paper_figure}"
    s = run(a.out, a.labels, a.steps, a.consensus or None, a.transitions or None, a.folds, a.reps, a.boot, a.seed,
            command=cmd, paper_figure=a.paper_figure or None, cache=a.cache or None)
    print(json.dumps({"out": a.out, "seconds": s["seconds"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
