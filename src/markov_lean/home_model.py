"""State models of a proof's area sequence: does a proof remember a home area?

    python -m markov_lean.home_model --consensus /tmp/work/consensus.parquet \\
        --transitions /tmp/work/transitions.parquet --out results/robustness/home_model

From a clean checkout, ``--from-repro DIR`` first writes those two tables in DIR from the committed
``data/repro`` labels and steps (``build_inputs``); ``--figure-only`` redraws the figure from the committed
``simulation.csv``.

No API call and no deep learning: counting and expectation-maximisation (EM) in numpy, about 20 minutes on
one core (half of it the each-judge-alone check). The input is the sequence of consensus areas of each proof (the two-digit Mathematics Subject
Classification (MSC) code on which both Claude judges agree, in step order), the same sequences as
``area_dynamics.py``; a proof's Mathlib file and folder come from the move table.

Models of the next area given the areas so far:

* **M0, first-order chain.** The next area depends only on the current one (one pooled transition matrix).
* **M1, second-order chain.** The next area depends on the current and the previous area; a pair seen
  rarely backs off to M0 (counts plus five pseudo-moves drawn from the M0 row).
* **M2, home and excursion (semi-Markov).** Each proof has a *home* area, which is hidden. A proof is at
  home when its current area is the home and on an *excursion* otherwise. At home, the chance of leaving
  at the next step depends on how many steps the proof has been at home in this run (a discrete hazard per
  run length, 1 to 10, the last bin meaning 10 or more). On leaving, the excursion area is drawn from a
  distribution that depends on the home. On an excursion, each step either returns home, stays in the
  same area, or hops to another non-home area, with chances that depend on how long the proof has been
  away (again a hazard per length). When the proof switches to a new non-home area, the switch can be a
  *lasting move* instead, which makes the destination the new home (chance phi at home, phi' on an
  excursion). The first home is drawn from a prior: the areas of the proof's Mathlib folder, times the
  chance that the first labelled step is at home (pi) or on an excursion from that home. Everything is
  fitted by EM, summing over all possible home histories with a forward-backward pass.
* **M3, home and excursion with constant hazards.** M2 with one leave chance, one return chance and one
  hop chance whatever the time spent (a plain hidden Markov model), to show whether explicit durations
  matter.
* **M2 with a fixed home** (ablation). M2 with the home fixed to the first area and no lasting moves.

Evaluation. Five folds grouped by Mathlib file (no file in both training and test). Per held-out move:
log loss of the next area (lower is better; 0 is perfect), top-1 and top-3 accuracy of the next area,
the same for the destination of a switch among the other areas, and the area under the receiver
operating characteristic curve (AUROC) for "the next step switches": the chance that a random switching
step gets a higher switch score than a random staying step (0.5 is chance, 1 is perfect). 95% intervals
come from 1000 bootstrap resamples of proofs. Then each model fitted on all proofs is simulated with the
same proof lengths, first areas and folders (20 copies of the corpus) and compared with the observed
Chapman-Kolmogorov same-area curve, detour and immediate-return shares, dwell hazard and return-home
hazard.

A last check refits the models on the areas from each Claude judge alone (``--labels``; '' skips it).

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``prediction.csv``, ``simulation.csv``,
``excursions.csv`` and the figure ``home_model.{pdf,png}``.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["proof_id", "step"]
D_MAX = 10          # duration bins: 1..10, the last meaning 10 or more
CK_LAGS = tuple(range(1, 9))
RET_MAX = 5         # return-home hazard bins: 1..5, the last meaning 5 or more
DWELL_MAX = 10


# ----------------------------------------------------------------------------- data

def load(consensus: str, transitions: str) -> tuple[pd.DataFrame, list[str]]:
    """One row per proof with 2+ consensus steps: proof_id, file, folder, seq (area indices)."""
    c = pd.read_parquet(consensus).sort_values(KEY)
    s = c.groupby("proof_id", sort=True)["area"].apply(list)
    s = s[s.map(len) >= 2]
    meta = pd.read_parquet(transitions, columns=["pid", "file", "folder"]).drop_duplicates("pid").set_index("pid")
    areas = sorted({a for x in s for a in x})
    ix = {a: i for i, a in enumerate(areas)}
    df = pd.DataFrame({"proof_id": s.index, "seq": [np.array([ix[a] for a in x]) for x in s]})
    df["file"] = df["proof_id"].map(meta["file"]).fillna("?")
    df["folder"] = df["proof_id"].map(meta["folder"]).fillna("?")
    return df.reset_index(drop=True), areas


def _pad(seqs: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    L = np.array([len(s) for s in seqs])
    X = np.zeros((len(seqs), L.max()), dtype=int)
    for i, s in enumerate(seqs):
        X[i, :len(s)] = s
        X[i, len(s):] = s[-1]
    return X, L


def _batches(L: np.ndarray, cells: int = 20_000_000, width: int = 1):
    """Index batches of proofs of similar length, so padded arrays stay small."""
    order = np.argsort(L, kind="stable")
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and (j - i + 1) * L[order[j]] * width <= cells:
            j += 1
        yield order[i:j]
        i = j


# ----------------------------------------------------------------------------- chains

class Chain:
    """M0 (order=1) or M1 (order=2, backing off to M0 with ``lam`` pseudo-moves)."""

    def __init__(self, k: int, order: int = 1, alpha: float = 0.5, lam: float = 5.0):
        self.k, self.order, self.alpha, self.lam = k, order, alpha, lam

    def fit(self, seqs, folders=None):
        k = self.k
        c1 = np.full((k, k), self.alpha)
        c2 = np.zeros((k + 1, k, k))          # previous (k = start), current, next
        for s in seqs:
            np.add.at(c1, (s[:-1], s[1:]), 1)
            prev = np.concatenate([[k], s[:-2]])
            np.add.at(c2, (prev, s[:-1], s[1:]), 1)
        self.P1 = c1 / c1.sum(1, keepdims=True)
        self.P2 = (c2 + self.lam * self.P1[None]) / (c2.sum(2, keepdims=True) + self.lam)
        return self

    def predict(self, seqs, folders=None) -> list[np.ndarray]:
        k = self.k
        if self.order == 1:
            return [self.P1[s[:-1]] for s in seqs]
        return [self.P2[np.concatenate([[k], s[:-2]]), s[:-1]] for s in seqs]

    def simulate(self, first, lengths, folders, rng) -> list[np.ndarray]:
        n, T = len(first), int(max(lengths))
        X = np.zeros((n, T), dtype=int)
        X[:, 0] = first
        prev = np.full(n, self.k)
        c1, c2 = np.cumsum(self.P1, 1), np.cumsum(self.P2, 2)
        for t in range(1, T):
            cum = c1[X[:, t - 1]] if self.order == 1 else c2[prev, X[:, t - 1]]
            X[:, t] = np.minimum((cum < rng.random(n)[:, None] * cum[:, -1:]).sum(1), self.k - 1)
            prev = X[:, t - 1]
        return [X[i, :lengths[i]] for i in range(n)]


# ----------------------------------------------------------------------------- home and excursion

class HomeExcursion:
    """M2 (``durations=D_MAX``), M3 (``durations=1``) or the fixed-home ablation (``fixed_home=True``).

    Hidden state after step t: the home h and a duration index d (run length at home, or time away on an
    excursion, capped). Whether the proof is at home is read off the observed area (area == h), so the
    forward array is (proofs, areas, durations), and every transition is one of a few structured moves.
    """

    def __init__(self, k: int, durations: int = D_MAX, fixed_home: bool = False, prior_strength: float = 2.0,
                 dest_strength: float = 2.0, folder_strength: float = 50.0, max_iter: int = 40, tol: float = 1e-5,
                 verbose: bool = False):
        self.k, self.D, self.fixed = k, durations, fixed_home
        self.ps, self.ds, self.fs = prior_strength, dest_strength, folder_strength
        self.max_iter, self.tol, self.verbose = max_iter, tol, verbose

    # --- parameters
    def _init(self, seqs, folders):
        k, D = self.k, self.D
        sw = np.zeros((k, k))
        for s in seqs:
            m = s[:-1] != s[1:]
            np.add.at(sw, (s[:-1][m], s[1:][m]), 1)
        self.dest = sw.sum(0) + 1.0
        self.dest /= self.dest.sum()
        self.Q = self._rows(sw)
        self.H = self._rows(sw)
        self.lam = np.full(D, 0.1)
        self.ret, self.hop = np.full(D, 0.3), np.full(D, 0.05)
        self.phiH, self.phiE, self.pi = (0.0, 0.0, 1.0) if self.fixed else (0.3, 0.3, 0.9)
        # folder prior on the home: the folder's step areas, shrunk to the corpus marginal
        glob = np.bincount(np.concatenate(seqs), minlength=k) + 1.0
        glob /= glob.sum()
        self.folders = {}
        for f in sorted(set(folders)):
            c = np.bincount(np.concatenate([s for s, g in zip(seqs, folders) if g == f]), minlength=k)
            self.folders[f] = (c + self.fs * glob) / (c.sum() + self.fs)
        self.glob = glob

    def _rows(self, counts):
        m = counts + self.ds * self.dest[None]
        np.fill_diagonal(m, 0)
        return m / m.sum(1, keepdims=True)

    def _prior(self, first, folders):
        W = np.stack([self.folders.get(f, self.glob) for f in folders])        # (n, k)
        n = len(first)
        like = (1 - self.pi) * self.Q[:, first].T                              # start on an excursion from h
        like[np.arange(n), first] = self.pi                                     # start at home
        if self.fixed:
            like = np.zeros_like(like)
            like[np.arange(n), first] = 1.0
        return W * like

    # --- forward-backward on one padded batch
    def _step(self, alpha, a, b, noreset=False):
        """Unnormalised alpha_{t+1} for all proofs, given areas a = x_t and b = x_{t+1}."""
        n, k, D = alpha.shape
        ar = np.arange(n)
        stay_exc = 1 - self.ret - self.hop
        # stay in the same area
        w = np.broadcast_to(stay_exc, (n, k, D)).copy()
        w[ar, a] = 1 - self.lam
        aw = alpha * w
        ns = np.zeros_like(alpha)
        ns[:, :, 1:] = aw[:, :, :-1]
        ns[:, :, D - 1] += aw[:, :, D - 1]
        # switch a -> b
        rH = 0.0 if noreset else self.phiH
        rE = 0.0 if noreset else self.phiE
        L = (alpha[ar, a] * self.lam).sum(1) * self.Q[a, b]
        R = (alpha[ar, b] * self.ret).sum(1)
        u = self._hop_dest(a, b)
        hm = alpha * self.hop * u[:, :, None]
        nw = np.zeros_like(alpha)
        nw[:, :, 1:] = (1 - self.phiE) * hm[:, :, :-1]
        nw[:, :, D - 1] += (1 - self.phiE) * hm[:, :, D - 1]
        nw[ar, b, 0] += rH * L + R + rE * hm.sum((1, 2))
        nw[ar, a, 0] += (1 - self.phiH) * L
        return np.where((a == b)[:, None, None], ns, nw)

    def _hop_dest(self, a, b):
        n = len(a)
        ar = np.arange(n)
        u = self.H[a, b][:, None] / np.clip(1 - self.H[a], 1e-12, None)
        u[ar, a] = 0
        u[ar, b] = 0
        return u

    def _pred(self, alpha, a):
        """Predictive distribution of x_{t+1} over all areas (n, k)."""
        n, k, D = alpha.shape
        ar = np.arange(n)
        stay_exc = 1 - self.ret - self.hop
        home = alpha[ar, a]
        p = (home * self.lam).sum(1)[:, None] * self.Q[a]
        Rv = (alpha * self.ret).sum(-1)
        Rv[ar, a] = 0
        G = (alpha * self.hop).sum(-1)
        G[ar, a] = 0
        Ha = self.H[a]
        den = np.clip(1 - Ha, 1e-12, None)
        S = (G / den).sum(1)
        p += Rv + Ha * (S[:, None] - G / den)
        p[ar, a] = (home * (1 - self.lam)).sum(1) + (alpha * stay_exc).sum((1, 2)) - (home * stay_exc).sum(1)
        return p

    def _forward(self, X, L, F, noreset=False, preds=False):
        n, T = X.shape
        k, D = self.k, self.D
        a0 = np.zeros((n, k, D))
        a0[:, :, 0] = self._prior(X[:, 0], F)
        c0 = a0.sum((1, 2))
        alpha = a0 / c0[:, None, None]
        A = np.zeros((T, n, k, D))
        C = np.ones((T, n))
        A[0], C[0] = alpha, c0
        P = np.zeros((T - 1, n, k)) if preds else None
        for t in range(T - 1):
            act = L > t + 1
            if preds:
                P[t] = self._pred(alpha, X[:, t])
            new = self._step(alpha, X[:, t], X[:, t + 1], noreset)
            c = new.sum((1, 2))
            c = np.where(act, c, 1.0)
            new = np.where(act[:, None, None], new / np.clip(c, 1e-300, None)[:, None, None], alpha)
            alpha = new
            A[t + 1], C[t + 1] = alpha, c
        return A, C, P

    def _estep(self, X, L, F, S):
        n, T = X.shape
        k, D = self.k, self.D
        ar = np.arange(n)
        A, C, _ = self._forward(X, L, F)
        S["ll"] += np.log(C[1:]).sum()
        S["ll0"] += np.log(C[0]).sum()
        beta = np.ones((n, k, D))
        stay_exc = 1 - self.ret - self.hop
        idx = np.minimum(np.arange(D) + 1, D - 1)
        for t in range(T - 2, -1, -1):
            act = L > t + 1
            a, b = X[:, t], X[:, t + 1]
            c = C[t + 1][:, None, None]
            al = A[t]
            bsh = beta[:, :, idx]
            # backward values
            w = np.broadcast_to(stay_exc, (n, k, D)).copy()
            w[ar, a] = 1 - self.lam
            bs = w * bsh / c
            u = self._hop_dest(a, b)
            bbn = beta[ar, b, 0]
            bw = self.hop * u[:, :, None] * ((1 - self.phiE) * bsh + self.phiE * bbn[:, None, None]) / c
            bw[ar, a] = self.lam[None] * (self.Q[a, b] * ((1 - self.phiH) * beta[ar, a, 0] + self.phiH * bbn)
                                          / c[:, 0, 0])[:, None]
            bw[ar, b] = self.ret[None] * (bbn / c[:, 0, 0])[:, None]
            same = (a == b)
            newb = np.where(same[:, None, None], bs, bw)
            g = al * newb                                      # posterior of the state at t
            home = g[ar, a]                                    # (n, D)
            exc = g.sum(1) - home                              # (n, D): mass on excursion rows
            m_st, m_sw = act & same, act & ~same
            S["lam_risk"] += home[act].sum(0)
            S["lam_ev"] += home[m_sw].sum(0)
            S["exc_stay"] += exc[m_st].sum(0)
            if m_sw.any():
                gb = g[ar, b]                                  # returns (row b is the home)
                S["exc_ret"] += gb[m_sw].sum(0)
                hopm = exc - gb
                S["exc_hop"] += hopm[m_sw].sum(0)
                np.add.at(S["Q"], (a[m_sw], b[m_sw]), home[m_sw].sum(1))
                np.add.at(S["H"], (a[m_sw], b[m_sw]), hopm[m_sw].sum(1))
                cc = C[t + 1]
                Lf = (al[ar, a] * self.lam).sum(1) * self.Q[a, b]
                hm = al * self.hop * u[:, :, None]
                xH1 = self.phiH * Lf * bbn / cc
                xH0 = (1 - self.phiH) * Lf * beta[ar, a, 0] / cc
                xE1 = self.phiE * hm.sum((1, 2)) * bbn / cc
                xE0 = (1 - self.phiE) * (hm * bsh).sum((1, 2)) / cc
                S["xH1"] += xH1[m_sw].sum()
                S["xH0"] += xH0[m_sw].sum()
                S["xE1"] += xE1[m_sw].sum()
                S["xE0"] += xE0[m_sw].sum()
            beta = np.where(act[:, None, None], newb, 1.0)
        g0 = A[0] * beta
        g0 = g0 / g0.sum((1, 2), keepdims=True)
        x0 = X[:, 0]
        at_home = g0[ar, x0, 0]
        S["pi1"] += at_home.sum()
        S["pi0"] += (1 - at_home).sum()
        off = g0[:, :, 0].copy()
        off[ar, x0] = 0
        np.add.at(S["Q"], (np.repeat(np.arange(k)[None], n, 0).ravel(), np.repeat(x0, k)), off.ravel())
        S["home0"] += g0[:, :, 0].sum(0)
        return S

    def _stats(self):
        k, D = self.k, self.D
        z = {n: np.zeros(D) for n in ("lam_risk", "lam_ev", "exc_stay", "exc_ret", "exc_hop")}
        z.update(Q=np.zeros((k, k)), H=np.zeros((k, k)), home0=np.zeros(k))
        z.update({n: 0.0 for n in ("ll", "ll0", "xH1", "xH0", "xE1", "xE0", "pi1", "pi0")})
        return z

    def _mstep(self, S):
        ps = self.ps
        lp = S["lam_ev"].sum() / max(S["lam_risk"].sum(), 1e-9)
        self.lam = np.clip((S["lam_ev"] + ps * lp) / (S["lam_risk"] + ps), 1e-6, 1 - 1e-6)
        E = np.stack([S["exc_ret"], S["exc_hop"], S["exc_stay"]], 1)   # (D, 3)
        pool = (E.sum(0) + 1) / (E.sum() + 3)
        P = (E + ps * pool) / (E.sum(1, keepdims=True) + ps)
        self.ret, self.hop = np.clip(P[:, 0], 1e-6, 1), np.clip(P[:, 1], 1e-6, 1)
        self.Q, self.H = self._rows(S["Q"]), self._rows(S["H"])
        if not self.fixed:
            self.phiH = (S["xH1"] + 1) / (S["xH1"] + S["xH0"] + 2)
            self.phiE = (S["xE1"] + 1) / (S["xE1"] + S["xE0"] + 2)
            self.pi = (S["pi1"] + 1) / (S["pi1"] + S["pi0"] + 2)

    def _run(self, seqs, folders, fn, **kw):
        X, L = _pad(seqs)
        F = np.asarray(folders, dtype=object)
        out = []
        for idx in _batches(L, width=self.k * self.D):
            T = int(L[idx].max())
            out.append((idx, fn(X[idx, :T], L[idx], F[idx], **kw)))
        return out

    def fit(self, seqs, folders):
        self._init(seqs, folders)
        self.history = []
        prev = -np.inf
        for it in range(self.max_iter):
            S = self._stats()
            for _, _ in self._run(seqs, folders, self._estep, S=S):
                pass
            self._mstep(S)
            self.history.append(S["ll"])
            self.last_stats = S
            if self.verbose:
                print(f"  EM {it}: conditional log-likelihood {S['ll']:.1f}", flush=True)
            if abs(S["ll"] - prev) < self.tol * abs(S["ll"]):
                break
            prev = S["ll"]
        # one more E-step at the final parameters, for expected counts used in the report
        S = self._stats()
        for _ in self._run(seqs, folders, self._estep, S=S):
            pass
        self.last_stats = S
        return self

    def predict(self, seqs, folders) -> list[np.ndarray]:
        out: list = [None] * len(seqs)
        for idx, (_, _, P) in self._run(seqs, folders, self._forward, preds=True):
            for j, i in enumerate(idx):
                out[i] = P[: len(seqs[i]) - 1, j]
        return out

    def loglik(self, seqs, folders, noreset=False) -> np.ndarray:
        """Per proof: log p(x_1.. | x_0, folder), and with ``noreset`` the same jointly with no home change."""
        out = np.zeros(len(seqs))
        for idx, (_, C, _) in self._run(seqs, folders, self._forward, noreset=noreset):
            out[idx] = np.log(C[1:]).sum(0)
        return out

    def p_home_changes(self, seqs, folders) -> np.ndarray:
        return 1 - np.exp(self.loglik(seqs, folders, noreset=True) - self.loglik(seqs, folders))

    def simulate(self, first, lengths, folders, rng) -> list[np.ndarray]:
        n, T, k, D = len(first), int(max(lengths)), self.k, self.D
        ar = np.arange(n)
        pr = self._prior(np.asarray(first), folders)
        cum = np.cumsum(pr, 1)
        h = np.minimum((cum < rng.random(n)[:, None] * cum[:, -1:]).sum(1), k - 1)
        X = np.zeros((n, T), dtype=int)
        X[:, 0] = first
        d = np.zeros(n, dtype=int)                       # duration index (0 = first step)
        cQ = np.cumsum(self.Q, 1)
        for t in range(1, T):
            x = X[:, t - 1]
            at_home = x == h
            u = rng.random(n)
            nx, nh, nd = x.copy(), h.copy(), np.minimum(d + 1, D - 1)
            # at home
            leave = at_home & (u < self.lam[d])
            dst = np.minimum((cQ[x] < rng.random(n)[:, None]).sum(1), k - 1)
            nx[leave] = dst[leave]
            mv = leave & (rng.random(n) < self.phiH)
            nh[mv] = dst[mv]
            nd[leave] = 0
            # on an excursion
            ex = ~at_home
            back = ex & (u < self.ret[d])
            nx[back], nd[back] = h[back], 0
            hp = ex & (u >= self.ret[d]) & (u < self.ret[d] + self.hop[d])
            if hp.any():
                Pm = self.H[x].copy()
                Pm[ar, h] = 0
                Pm[ar, x] = 0
                c = np.cumsum(Pm, 1)
                hd = np.minimum((c < rng.random(n)[:, None] * c[:, -1:]).sum(1), k - 1)
                nx[hp] = hd[hp]
                mv2 = hp & (rng.random(n) < self.phiE)
                nh[mv2], nd[mv2] = hd[mv2], 0
            X[:, t], h, d = nx, nh, nd
        return [X[i, :lengths[i]] for i in range(n)]

    def params(self) -> dict:
        return {"leave_home_hazard": self.lam.tolist(), "return_hazard": self.ret.tolist(),
                "hop_hazard": self.hop.tolist(), "lasting_move_from_home": float(self.phiH),
                "lasting_move_on_excursion": float(self.phiE), "first_step_at_home": float(self.pi)}


def make_models(k: int, verbose: bool = False) -> dict:
    return {"M0 first-order chain": lambda: Chain(k, 1),
            "M1 second-order chain": lambda: Chain(k, 2),
            "M2 home and excursion": lambda: HomeExcursion(k, D_MAX, verbose=verbose),
            "M3 home and excursion, constant hazards": lambda: HomeExcursion(k, 1, verbose=verbose),
            "M2 with fixed first-area home": lambda: HomeExcursion(k, D_MAX, fixed_home=True, verbose=verbose)}


# ----------------------------------------------------------------------------- held-out prediction

def crossval(df: pd.DataFrame, k: int, folds: int = 5, models: dict | None = None, verbose: bool = False) -> dict:
    """Held-out predictive distributions for every move, per model (rows ordered as the proofs in df)."""
    from sklearn.model_selection import GroupKFold

    models = models or make_models(k, verbose)
    seqs, fol = list(df["seq"]), list(df["folder"])
    out = {m: [None] * len(df) for m in models}
    for f, (tr, te) in enumerate(GroupKFold(folds).split(df, groups=df["file"])):
        for name, mk in models.items():
            t0 = time.time()
            m = mk().fit([seqs[i] for i in tr], [fol[i] for i in tr])
            P = m.predict([seqs[i] for i in te], [fol[i] for i in te])
            for i, p in zip(te, P):
                out[name][i] = p
            if verbose:
                print(f"fold {f} {name}: {time.time() - t0:.0f}s", flush=True)
    return out


def _auc_setup(score: np.ndarray, y: np.ndarray):
    order = np.argsort(score, kind="mergesort")
    s = score[order]
    grp = np.concatenate([[0], np.cumsum(s[1:] != s[:-1])])
    gid = np.empty_like(grp)
    gid[order] = grp
    return gid, grp[-1] + 1


def _wauc(gid, ng, y, w) -> float:
    wp = np.bincount(gid, weights=w * y, minlength=ng)
    wn = np.bincount(gid, weights=w * (1 - y), minlength=ng)
    below = np.cumsum(wn) - wn
    return float((wp * (below + 0.5 * wn)).sum() / (wp.sum() * wn.sum()))


def score(df: pd.DataFrame, preds: dict, n_boot: int = 1000, seed: int = 0) -> pd.DataFrame:
    """Per-move metrics with 95% bootstrap intervals over proofs, and paired differences from M0."""
    rng = np.random.default_rng(seed)
    pid = np.concatenate([np.full(len(s) - 1, i) for i, s in enumerate(df["seq"])])
    cur = np.concatenate([s[:-1] for s in df["seq"]])
    nxt = np.concatenate([s[1:] for s in df["seq"]])
    sw = (cur != nxt).astype(float)
    n_p, n = len(df), len(cur)
    ar = np.arange(n)
    per: dict = {}
    for name, P in preds.items():
        p = np.concatenate(P)
        p = p / p.sum(1, keepdims=True)
        ll = -np.log(np.clip(p[ar, nxt], 1e-12, None))
        rank = (p > p[ar, nxt][:, None]).sum(1)
        d = p.copy()
        d[ar, cur] = -np.inf
        drank = (d > d[ar, nxt][:, None]).sum(1)
        per[name] = {"ll": ll, "top1": (rank < 1).astype(float), "top3": (rank < 3).astype(float),
                     "dtop1": (drank < 1) * sw, "dtop3": (drank < 3) * sw, "auc_score": 1 - p[ar, cur]}
    # per-proof sums
    def psum(v):
        return np.bincount(pid, weights=v, minlength=n_p)

    cnt, cnt_sw = psum(np.ones(n)), psum(sw)
    boots = rng.integers(0, n_p, (n_boot, n_p))
    W = np.stack([np.bincount(b, minlength=n_p) for b in boots]).astype(float)     # (n_boot, n_p)
    rows, store = [], {}
    for name, m in per.items():
        r = {"model": name, "moves": n}
        bo = {}
        for key, base in (("ll", cnt), ("top1", cnt), ("top3", cnt), ("dtop1", cnt_sw), ("dtop3", cnt_sw)):
            ps = psum(m[key])
            r[key] = float(ps.sum() / base.sum())
            bo[key] = (W @ ps) / (W @ base)
        gid, ng = _auc_setup(m["auc_score"], sw)
        r["auc"] = _wauc(gid, ng, sw, np.ones(n))
        bo["auc"] = np.array([_wauc(gid, ng, sw, w[pid]) for w in W])
        store[name] = bo
        for key in bo:
            lo, hi = np.percentile(bo[key], [2.5, 97.5])
            r[f"{key}_lo"], r[f"{key}_hi"] = float(lo), float(hi)
        rows.append(r)
    base_name = next(iter(per))
    for r in rows:
        for key in ("ll", "auc", "dtop1"):
            diff = store[r["model"]][key] - store[base_name][key]
            r[f"{key}_minus_M0"] = r[key] - next(x[key] for x in rows if x["model"] == base_name)
            r[f"{key}_minus_M0_lo"], r[f"{key}_minus_M0_hi"] = map(float, np.percentile(diff, [2.5, 97.5]))
    names = list(per)
    if len(names) > 2:
        ref = names[2]
        for r in rows:
            for key in ("ll", "auc", "dtop1"):
                diff = store[ref][key] - store[r["model"]][key]
                r[f"M2_minus_{key}"] = next(x[key] for x in rows if x["model"] == ref) - r[key]
                r[f"M2_minus_{key}_lo"], r[f"M2_minus_{key}_hi"] = map(float, np.percentile(diff, [2.5, 97.5]))
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- simulated vs observed

def proof_counts(s: np.ndarray) -> np.ndarray:
    """Per-proof counts behind every curve, so corpus statistics are sums and bootstraps are cheap.

    Layout: CK same/pairs for lags 1..8; switches, detours, immediate returns; dwell at-risk/events for
    d=1..10; return-home at-risk/events for d=1..5+."""
    n = len(s)
    v = []
    for lag in CK_LAGS:
        m = max(n - lag, 0)
        v += [float((s[:m] == s[lag:]).sum()) if m else 0.0, float(m)]
    sw = det = imm = sw_first = det_first = 0
    for i in range(n - 1):
        if s[i] != s[i + 1]:
            sw += 1
            sw_first += s[i] == s[0]
            rest = s[i + 1:]
            hit = np.nonzero(rest == s[i])[0]
            if len(hit):
                det += 1
                det_first += s[i] == s[0]
                imm += hit[0] == 1
    v += [sw, det, imm]
    at, ev = np.zeros(DWELL_MAX + 1), np.zeros(DWELL_MAX + 1)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and s[j + 1] == s[i]:
            j += 1
        length = j - i + 1
        for d in range(1, min(length, DWELL_MAX) + 1):
            if i + d < n:
                at[d] += 1
        if j < n - 1 and length <= DWELL_MAX:
            ev[length] += 1
        i = j + 1
    v += list(at[1:]) + list(ev[1:])
    rat, rev = np.zeros(RET_MAX + 1), np.zeros(RET_MAX + 1)
    home, d = s[0], 0
    for i in range(1, n):
        if s[i - 1] != home:
            d += 1
            kk = min(d, RET_MAX)
            rat[kk] += 1
            rev[kk] += s[i] == home
        else:
            d = 0
    v += list(rat[1:]) + list(rev[1:])
    v += [sw_first, det_first]
    return np.array(v, dtype=float)


def curves(tot: np.ndarray) -> dict:
    nl = len(CK_LAGS)
    ck = tot[0:2 * nl:2] / np.maximum(tot[1:2 * nl:2], 1)
    o = 2 * nl
    sw, det, imm = tot[o:o + 3]
    o += 3
    dat, dev = tot[o:o + DWELL_MAX], tot[o + DWELL_MAX:o + 2 * DWELL_MAX]
    o += 2 * DWELL_MAX
    rat, rev = tot[o:o + RET_MAX], tot[o + RET_MAX:o + 2 * RET_MAX]
    sw_first, det_first = tot[o + 2 * RET_MAX:o + 2 * RET_MAX + 2]
    return {"detour_share_leaving_first_area": np.array([det_first / max(sw_first, 1)]),
            "detour_share_leaving_other_area": np.array([(det - det_first) / max(sw - sw_first, 1)]),
            "share_of_switches_leaving_first_area": np.array([sw_first / max(sw, 1)]),"ck_same_area": ck, "detour_share": np.array([det / max(sw, 1)]),
            "immediate_return_share": np.array([imm / max(sw, 1)]),
            "switch_rate": np.array([sw / max(tot[1], 1)]),
            "dwell_hazard": dev / np.maximum(dat, 1), "return_home_hazard": rev / np.maximum(rat, 1)}


def observed_curves(seqs, n_boot: int = 1000, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    M = np.stack([proof_counts(s) for s in seqs])
    obs = curves(M.sum(0))
    bs = [curves(M[rng.integers(0, len(M), len(M))].sum(0)) for _ in range(n_boot)]
    return {k: {"value": v, "lo": np.percentile([b[k] for b in bs], 2.5, axis=0),
                "hi": np.percentile([b[k] for b in bs], 97.5, axis=0)} for k, v in obs.items()}


def simulated_curves(model, df: pd.DataFrame, reps: int = 20, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    first = np.array([s[0] for s in df["seq"]])
    lengths = np.array([len(s) for s in df["seq"]])
    fol = list(df["folder"])
    cs = []
    for _ in range(reps):
        sim = model.simulate(first, lengths, fol, rng)
        cs.append(curves(np.stack([proof_counts(s) for s in sim]).sum(0)))
    return {k: {"value": np.mean([c[k] for c in cs], 0), "lo": np.percentile([c[k] for c in cs], 2.5, axis=0),
                "hi": np.percentile([c[k] for c in cs], 97.5, axis=0)} for k in cs[0]}


# ----------------------------------------------------------------------------- robustness: each judge alone

def judge_robustness(labels_path: str, steps_path: str, reps: int = 5, n_boot: int = 200, seed: int = 0,
                     verbose: bool = False) -> dict:
    """Fit every model on all proofs labelled by one judge alone and compare simulated with observed curves."""
    from .bridges import judge_areas

    labels = pd.read_parquet(labels_path)
    steps = pd.read_parquet(steps_path, columns=["proof_id", "step", "file_path"]).drop_duplicates("proof_id")
    folder = steps.set_index("proof_id")["file_path"].astype(str).map(
        lambda f: f.split("/")[1] if f.count("/") >= 1 else "?")
    out = {}
    for name, judge in (("Haiku alone", "claude-haiku-5-5"), ("Sonnet alone", "claude-sonnet-5-5")):
        t0 = time.time()
        a, _ = judge_areas(labels, judge=judge)
        sq = a.sort_values(KEY).groupby("proof_id", sort=True)["area"].apply(list)
        sq = sq[sq.map(len) >= 2]
        areas = sorted({x for v in sq for x in v})
        ix = {x: i for i, x in enumerate(areas)}
        df = pd.DataFrame({"proof_id": sq.index, "seq": [np.array([ix[x] for x in v]) for v in sq]})
        df["folder"] = df["proof_id"].map(folder).fillna("?")
        seqs, fol = list(df["seq"]), list(df["folder"])
        obs = observed_curves(seqs, n_boot=n_boot, seed=seed)
        mods = {n: mk().fit(seqs, fol) for n, mk in list(make_models(len(areas)).items())[:4]}
        sims = {n: simulated_curves(m, df, reps=reps, seed=seed + 1) for n, m in mods.items()}
        out[name] = {"proofs": len(df), "switches": int(sum((x[1:] != x[:-1]).sum() for x in seqs)),
                     "observed": {k: obs[k]["value"].tolist() for k in ("detour_share", "ck_same_area",
                                                                         "return_home_hazard")},
                     "simulated": {n: {k: v[k]["value"].tolist() for k in ("detour_share", "ck_same_area",
                                                                           "return_home_hazard")}
                                   for n, v in sims.items()},
                     "gaps": _gaps(obs, sims), "m2_params": mods["M2 home and excursion"].params()}
        if verbose:
            print(f"robustness {name}: {time.time() - t0:.0f}s", flush=True)
    return out


# ----------------------------------------------------------------------------- what M2 says

def describe_m2(m: HomeExcursion, df: pd.DataFrame, areas: list[str]) -> dict:
    from .msc import short_title

    seqs, fol = list(df["seq"]), list(df["folder"])
    S = m.last_stats
    D = m.D
    # model-implied excursion length, ignoring the proof's end: an excursion ends by returning home or by a
    # hop that is a lasting move
    end_ret, end_mv = m.ret, m.hop * m.phiE
    surv, p_ret, p_mv, length = 1.0, 0.0, 0.0, []
    for d in range(200):
        j = min(d, D - 1)
        p_ret += surv * end_ret[j]
        p_mv += surv * end_mv[j]
        length.append(surv * (end_ret[j] + end_mv[j]))
        surv *= 1 - end_ret[j] - end_mv[j]
    length = np.array(length)
    cdf = np.cumsum(length)
    mean_len = float((np.arange(1, len(length) + 1) * length).sum() / max(cdf[-1], 1e-12))
    # posterior counts at the fitted parameters
    exc_started = S["xH0"] + S["pi0"]
    returns = S["exc_ret"].sum()
    resets_exc = S["xE1"]
    p_change = m.p_home_changes(seqs, fol)
    home_mass = S["home0"]
    top_homes = np.argsort(-home_mass)[:5]
    rows = []
    for h in top_homes:
        q = m.Q[h]
        top = np.argsort(-q)[:3]
        rows.append({"home": short_title(areas[h]), "proofs_with_this_first_home": float(home_mass[h]),
                     "excursion_areas": "; ".join(f"{short_title(areas[e])} ({100 * q[e]:.0f}%)" for e in top)})
    return {"params": m.params(),
            "excursion_length_median": int(np.searchsorted(cdf, 0.5) + 1),
            "excursion_length_mean": mean_len,
            "excursion_length_p90": int(np.searchsorted(cdf, 0.9) + 1),
            "excursion_returns_without_proof_end": float(p_ret / (p_ret + p_mv)),
            "posterior": {"excursions": float(exc_started), "returns": float(returns),
                          "lasting_moves_from_home": float(S["xH1"]), "lasting_moves_on_excursion": float(resets_exc),
                          "share_of_excursions_that_return": float(returns / max(exc_started, 1e-9)),
                          "first_step_not_at_home": float(S["pi0"] / (S["pi0"] + S["pi1"]))},
            "share_proofs_home_changes": float(p_change.mean()),
            "share_switching_proofs_home_changes": float(
                p_change[[len(set(s.tolist())) > 1 for s in seqs]].mean()),
            "p_home_changes": p_change,
            "top_homes": rows}


# ----------------------------------------------------------------------------- figure

STYLE = {"observed": ("black", "o", "-"),
         "M0 first-order chain": (None, "s", "--"),
         "M1 second-order chain": (None, "D", ":"),
         "M2 home and excursion": (None, "o", "-"),
         "M3 home and excursion, constant hazards": (None, "^", "-.")}


def figure(obs: dict, sims: dict, out: Path) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    col = {"M0 first-order chain": style.ROLE["baseline"][0], "M1 second-order chain": style.ROLE["control"][0],
           "M2 home and excursion": style.ROLE["result"][0],
           "M3 home and excursion, constant hazards": style.ROLE["secondary"][0]}
    short = {"M0 first-order chain": "M0 first-order chain", "M1 second-order chain": "M1 second-order chain",
             "M2 home and excursion": "M2 home and excursion", "M3 home and excursion, constant hazards":
             "M3 constant hazards"}
    with style.context():
        fig, axes = plt.subplots(2, 2, figsize=(style.TEXT_WIDTH, 3.55), layout="constrained")
        panels = [("ck_same_area", np.array(CK_LAGS), "lag k (labelled steps)", "same area k steps later"),
                  ("dwell_hazard", np.arange(1, DWELL_MAX + 1), "steps in the current area, d",
                   "P(leave at next step)"),
                  ("return_home_hazard", np.arange(1, RET_MAX + 1), "steps away from the first area, d",
                   "P(return at next step)")]
        for ax, (key, x, xl, yl) in zip(axes.ravel()[:3], panels):
            for name, s in sims.items():
                if name not in col:
                    continue
                c, mk, ls = col[name], STYLE[name][1], STYLE[name][2]
                ax.plot(x, s[key]["value"], color=c, marker=mk, ls=ls, ms=4, lw=1.3, label=short[name])
            o = obs[key]
            ax.errorbar(x, o["value"], yerr=[o["value"] - o["lo"], o["hi"] - o["value"]], color="black",
                        marker="o", ms=4.5, lw=0, elinewidth=1, capsize=2, zorder=5, label="observed")
            ax.set_xlabel(xl)
            ax.set_ylabel(yl)
            if key == "return_home_hazard":
                ax.set_xticks(x, [str(v) for v in x[:-1]] + [f"{x[-1]}+"])
        ax = axes[1, 1]
        keys = [("detour_share", "all\ndetours"), ("detour_share_leaving_first_area", "leaving\nfirst area"),
                ("detour_share_leaving_other_area", "leaving\nother area"),
                ("immediate_return_share", "immediate\nreturn")]
        names = [n for n in sims if n in col]
        off = np.linspace(-0.32, 0.32, len(names) + 1)
        for j, (key, lab) in enumerate(keys):
            o = obs[key]
            ax.errorbar(j + off[0], o["value"][0], yerr=[[o["value"][0] - o["lo"][0]], [o["hi"][0] - o["value"][0]]],
                        color="black", marker="o", ms=4.5, capsize=2, lw=1, zorder=5)
            for i, name in enumerate(names):
                v = sims[name][key]
                ax.errorbar(j + off[i + 1], v["value"][0], yerr=[[v["value"][0] - v["lo"][0]],
                            [v["hi"][0] - v["value"][0]]], color=col[name], marker=STYLE[name][1], ms=4.5,
                            capsize=2, lw=1)
        ax.set_xticks(range(len(keys)), [k[1] for k in keys])
        ax.set_xlim(-0.5, len(keys) - 0.5)
        ax.set_ylim(0, None)
        ax.set_ylabel("share of switches")
        ax.tick_params(axis="x", labelsize=8)
        h, lab = axes[0, 0].get_legend_handles_labels()
        # in the empty upper right of B (a legend row under the panels made the figure wider than the text,
        # so LaTeX shrank every font below 8 pt)
        lo, hi = axes[0, 1].get_ylim()
        axes[0, 1].set_ylim(lo, hi + 0.85 * (hi - lo))  # headroom above the hazards holds the legend
        axes[0, 1].legend(h, lab, loc="upper right", ncol=1, frameon=False, borderaxespad=0.1, labelspacing=0.25,
                          handlelength=2.2)
        style.panel_labels(axes, xs=[-0.27, -0.27, -0.27, -0.27])
        files = style.save(fig, out / "home_model")
        style.check(fig, out / "home_model")
        plt.close(fig)
    return files


# ----------------------------------------------------------------------------- report

def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def render(summary: dict, pred: pd.DataFrame, sim: pd.DataFrame) -> str:
    d = summary["data"]
    m2 = summary["m2"]
    p = m2["params"]
    L = ["# Does a proof remember a home area? State models of the area sequence", "",
         f"Inputs: {summary['inputs']}. {d['proofs']} Mathlib proofs with two or more consensus-labelled steps "
         f"(steps where both Claude judges give the same two-digit Mathematics Subject Classification (MSC) "
         f"code), {d['moves']} moves between consecutive labelled steps, {d['switches']} of them switches, "
         f"{d['areas']} areas. No API call. Command: `{summary['command']}` ({summary['seconds']:.0f} s).", "",
         "## The models", "",
         "* **M0, first-order chain**: the next area depends only on the current area (one pooled table).",
         "* **M1, second-order chain**: the next area depends on the current and the previous area; rare pairs "
         "fall back on M0.",
         "* **M2, home and excursion**: each proof has a hidden *home* area. When the current area is the home "
         "the proof is *at home*, otherwise it is on an *excursion*. The chance of leaving home depends on how "
         "long the proof has been at home in this run, and the chance of returning, staying or hopping to "
         "another area on an excursion depends on how long it has been away (a separate chance for each "
         "length from 1 to 10 steps, the last meaning 10 or more: a semi-Markov model with discrete hazards). "
         "The excursion area depends on the home. A switch to a non-home area can instead be a *lasting move* "
         "that makes the destination the new home. The first home has a prior from the proof's Mathlib folder "
         "and its first labelled step. Fitted by expectation-maximisation (EM), summing over every possible "
         "history of homes.",
         "* **M3**: M2 with constant chances (no dependence on time spent): a plain hidden Markov model.",
         "* **M2 with a fixed first-area home** (ablation): the home is the first area and never changes.", "",
         "## 1. Held-out prediction of the next area (5 folds grouped by Mathlib file)", "",
         "Per move, averaged over held-out moves; 95% intervals from 1000 bootstrap resamples of proofs. Log "
         "loss is the average of minus the log probability given to the area that came next (lower is better). "
         "Destination accuracy is for switches only: the rank of the true destination among the areas other "
         "than the current one. AUROC (area under the receiver operating characteristic curve) for a switch is "
         "the chance that a random switching move gets a higher switch probability than a random staying move "
         "(0.5 is chance).", "",
         "| model | log loss | next area top-1 | next area top-3 | destination top-1 | destination top-3 | "
         "switch AUROC |", "|---|---|---|---|---|---|---|"]

    def ci(r, k, f="{:.3f}"):
        return f"{f.format(r[k])} [{f.format(r[k + '_lo'])}, {f.format(r[k + '_hi'])}]"

    for r in pred.to_dict("records"):
        L.append(f"| {r['model']} | {ci(r, 'll')} | {ci(r, 'top1')} | {ci(r, 'top3')} | {ci(r, 'dtop1')} | "
                 f"{ci(r, 'dtop3')} | {ci(r, 'auc')} |")
    L += ["", "Paired differences from M0 on the same bootstrap resamples (negative log loss difference means "
          "better than M0):", "", "| model | log loss minus M0 | AUROC minus M0 | destination top-1 minus M0 |",
          "|---|---|---|---|"]
    for r in pred.to_dict("records")[1:]:
        L.append(f"| {r['model']} | {r['ll_minus_M0']:+.4f} [{r['ll_minus_M0_lo']:+.4f}, {r['ll_minus_M0_hi']:+.4f}]"
                 f" | {r['auc_minus_M0']:+.3f} [{r['auc_minus_M0_lo']:+.3f}, {r['auc_minus_M0_hi']:+.3f}] | "
                 f"{r['dtop1_minus_M0']:+.3f} [{r['dtop1_minus_M0_lo']:+.3f}, {r['dtop1_minus_M0_hi']:+.3f}] |")
    L += ["", "Paired differences of M2 from each other model (negative log loss difference and positive AUROC or "
          "accuracy difference mean M2 is better):", "",
          "| M2 minus | log loss | AUROC | destination top-1 |", "|---|---|---|---|"]
    for r in pred.to_dict("records"):
        if r["model"] == "M2 home and excursion" or "M2_minus_ll" not in r:
            continue
        L.append(f"| {r['model']} | {r['M2_minus_ll']:+.4f} [{r['M2_minus_ll_lo']:+.4f}, {r['M2_minus_ll_hi']:+.4f}] | "
                 f"{r['M2_minus_auc']:+.3f} [{r['M2_minus_auc_lo']:+.3f}, {r['M2_minus_auc_hi']:+.3f}] | "
                 f"{r['M2_minus_dtop1']:+.3f} [{r['M2_minus_dtop1_lo']:+.3f}, {r['M2_minus_dtop1_hi']:+.3f}] |")
    L += ["", "Next-area top-1 accuracy is the same for every model because every model's most likely next area "
          "is the current one (89% of moves stay); the informative columns are log loss, the destination of a "
          "switch, and the switch AUROC.", "", "## 2. Simulated against observed", "",
          "Each model is fitted on all proofs and run forward 20 times with the observed proof lengths, first "
          "areas and folders. Observed values carry 95% bootstrap intervals over proofs; simulated values are "
          "the mean of the 20 runs with the 2.5 to 97.5 percentile range of the runs in brackets. Figure: "
          "`home_model.png` (A: same area k steps later, the Chapman-Kolmogorov curve; B: chance of leaving the "
          "current area after d steps in it; C: chance of returning to the first area after d steps away; "
          "D: share of switches that are detours (all, leaving the first area, leaving another area) and "
          "immediate returns).", "",
          "| statistic | observed | " + " | ".join(summary["sim_models"]) + " |",
          "|---|---|" + "---|" * len(summary["sim_models"])]
    for r in sim.to_dict("records"):
        cells = [f"{r[m]:.3f} [{r[m + ' lo']:.3f}, {r[m + ' hi']:.3f}]" for m in summary["sim_models"]]
        L.append(f"| {r['statistic']} | {r['observed']:.3f} [{r['observed lo']:.3f}, {r['observed hi']:.3f}] | "
                 + " | ".join(cells) + " |")
    L += ["", "Mean absolute gap between simulated and observed curves (lags 2 to 8; dwell d = 1 to 10; return "
          "d = 1 to 5+):", "", "| model | same-area curve | dwell hazard | return-home hazard | detour share | "
          "immediate-return share |", "|---|---|---|---|---|---|"]
    for name, g in summary["gaps"].items():
        L.append(f"| {name} | {g['ck']:.3f} | {g['dwell']:.3f} | {g['return']:.3f} | {g['detour']:+.3f} | "
                 f"{g['immediate']:+.3f} |")
    L += ["", "## 3. What the fitted home-and-excursion model (M2) says", "",
          f"* Leaving home: chance {p['leave_home_hazard'][0]:.3f} after one step at home, "
          f"{p['leave_home_hazard'][2]:.3f} after three, {p['leave_home_hazard'][-1]:.3f} after ten or more.",
          f"* On an excursion: chance of returning home at the next step {p['return_hazard'][0]:.3f} after one "
          f"step away, {p['return_hazard'][2]:.3f} after three, {p['return_hazard'][4]:.3f} after five and "
          f"{p['return_hazard'][-1]:.3f} after ten or more; chance of hopping to a third area "
          f"{p['hop_hazard'][0]:.3f} after one step away.",
          f"* A switch away from home is a lasting move (new home) with chance {p['lasting_move_from_home']:.2f}; "
          f"a hop during an excursion with chance {p['lasting_move_on_excursion']:.2f}. The first labelled step "
          f"is at home with chance {p['first_step_at_home']:.2f}.",
          f"* Excursion length, if the proof did not end: median {m2['excursion_length_median']} steps, mean "
          f"{m2['excursion_length_mean']:.1f}, 90th percentile {m2['excursion_length_p90']}; "
          f"{_pct(m2['excursion_returns_without_proof_end'])} would end by returning home rather than by a lasting "
          "move.",
          f"* Counted with the fitted model on the observed proofs: {m2['posterior']['excursions']:.0f} excursions "
          f"(expected count), of which {_pct(m2['posterior']['share_of_excursions_that_return'])} return home "
          f"before the proof ends; {m2['posterior']['lasting_moves_from_home']:.0f} lasting moves straight from "
          f"home and {m2['posterior']['lasting_moves_on_excursion']:.0f} during excursions; the first labelled "
          f"step is off home in {_pct(m2['posterior']['first_step_not_at_home'])} of proofs.",
          f"* The home changes at least once in {_pct(m2['share_proofs_home_changes'])} of all proofs "
          f"[{_pct(m2['share_proofs_home_changes_lo'])}, {_pct(m2['share_proofs_home_changes_hi'])}] and in "
          f"{_pct(m2['share_switching_proofs_home_changes'])} of proofs that switch at all (posterior "
          "probability, averaged over proofs).", "",
          "Most common excursion areas for the five most common first homes (share of excursions from that home):",
          "", "| home | proofs (expected) | excursion areas |", "|---|---|---|"]
    for r in m2["top_homes"]:
        L.append(f"| {r['home']} | {r['proofs_with_this_first_home']:.0f} | {r['excursion_areas']} |")
    if summary.get("robustness"):
        L += ["", "## 4. Each judge alone (simulation fit on all proofs, 5 runs each)", "",
              "The same models fitted on the areas from one Claude judge alone (every step labelled, so many more "
              "switches, some of them disagreements between neighbouring labels rather than real moves). Gaps are "
              "mean absolute differences between simulated and observed curves, as in section 2.", "",
              "| labels | proofs | switches | model | same-area gap | dwell gap | return-home gap | detour share, "
              "simulated (observed) |", "|---|---|---|---|---|---|---|---|"]
        for lab, r in summary["robustness"].items():
            for name, g in r["gaps"].items():
                L.append(f"| {lab} | {r['proofs']} | {r['switches']} | {name} | {g['ck']:.3f} | {g['dwell']:.3f} | "
                         f"{g['return']:.3f} | {r['simulated'][name]['detour_share'][0]:.3f} "
                         f"({r['observed']['detour_share'][0]:.3f}) |")
    L += ["", "## 5. Reading", ""] + summary["reading"] + [""]
    return "\n".join(L) + "\n"


def _reading(pred: pd.DataFrame, summary: dict) -> list[str]:
    r = {x["model"]: x for x in pred.to_dict("records")}
    g = summary["gaps"]
    names = list(r)
    m0, m1, m2, m3, mf = (r[k] for k in names[:5])
    m2d = summary["m2"]
    p = m2d["params"]
    sim = {x["statistic"]: x for x in summary["sim_rows"]}
    dfirst, dother = sim["detour share, switches leaving the first area"], sim["detour share, switches leaving another area"]
    M2 = "M2 home and excursion"
    return [
        f"* Held out by Mathlib file, the home-and-excursion model (M2) gives the next area a log loss of "
        f"{m2['ll']:.3f} per move, against {m0['ll']:.3f} for the first-order chain and {m1['ll']:.3f} for the "
        f"second-order chain (M2 minus M1: {m1['M2_minus_ll']:+.4f} [{m1['M2_minus_ll_lo']:+.4f}, "
        f"{m1['M2_minus_ll_hi']:+.4f}]). It ranks the true destination of a switch first {100 * m2['dtop1']:.0f}% of "
        f"the time (M0 {100 * m0['dtop1']:.0f}%, M1 {100 * m1['dtop1']:.0f}%) and separates switching from staying "
        f"moves with AUROC {m2['auc']:.3f} (M0 {m0['auc']:.3f}, M1 {m1['auc']:.3f}).",
        f"* Explicit durations matter mainly for *when* a proof switches: the constant-hazard version (M3) has "
        f"almost the same destination accuracy but a switch AUROC of {m3['auc']:.3f} (M2 minus M3: "
        f"{m3['M2_minus_auc']:+.3f} [{m3['M2_minus_auc_lo']:+.3f}, {m3['M2_minus_auc_hi']:+.3f}]) and a slightly "
        f"worse log loss (M2 minus M3: {m3['M2_minus_ll']:+.4f} [{m3['M2_minus_ll_lo']:+.4f}, "
        f"{m3['M2_minus_ll_hi']:+.4f}]). "
        f"Letting the home change matters mainly for *where* it goes: with the home fixed to the first area, "
        f"destination top-1 drops by {mf['M2_minus_dtop1']:.3f} [{mf['M2_minus_dtop1_lo']:.3f}, "
        f"{mf['M2_minus_dtop1_hi']:.3f}].",
        f"* Simulated forward, M2 reproduces the memory that the first-order chain misses: same area 6 steps later "
        f"{sim['same area at lag 6'][M2]:.3f} (observed {sim['same area at lag 6']['observed']:.3f}, M0 "
        f"{sim['same area at lag 6'][names[0]]:.3f}, M1 {sim['same area at lag 6'][names[1]]:.3f}); mean gap over "
        f"lags 2 to 8 is {g[names[0]]['ck']:.3f} for M0, {g[names[1]]['ck']:.3f} for M1, {g[M2]['ck']:.3f} for M2 "
        f"and {g[names[3]]['ck']:.3f} for M3. It also reproduces the falling dwell hazard (mean gap "
        f"{g[M2]['dwell']:.3f}, against {g[names[3]]['dwell']:.3f} with constant hazards) and the return-home "
        f"hazard for one to four steps away; it underpredicts returns after five or more steps away "
        f"({sim['return home after 5+ steps away'][M2]:.3f} against {sim['return home after 5+ steps away']['observed']:.3f}).",
        f"* What M2 still misses is the detour share ({sim['detour share'][M2]:.3f} simulated against "
        f"{sim['detour share']['observed']:.3f} observed). The gap is in switches that leave an area other than the "
        f"first one: their detour share is {dother['observed']:.3f} observed but {dother[M2]:.3f} simulated, while "
        f"for switches leaving the first area it is {dfirst['observed']:.3f} against {dfirst[M2]:.3f}. Real proofs "
        "come back not only to their home but also to the *same* side area again and again; M2 draws each "
        "excursion area afresh from the home's list, so it has one area of memory where proofs seem to have two.",
        f"* For a mathematician: a proof mostly works in one home area. It leaves home with chance about "
        f"{p['leave_home_hazard'][0]:.2f} at the next step just after arriving, falling to {p['leave_home_hazard'][-1]:.2f} "
        f"after ten steps there; once away it comes back with chance about {p['return_hazard'][0]:.2f} per step at "
        f"first and about {p['return_hazard'][4]:.2f} later, so a typical side trip lasts {m2d['excursion_length_median']} "
        f"steps (mean {m2d['excursion_length_mean']:.1f}). The falling chance of ever coming back to the first area, "
        f"seen in the raw data, is therefore largely a mixture: about {100 * p['lasting_move_from_home']:.0f}% of "
        f"departures from home are lasting moves to a new home, and those proofs never come back; the home changes "
        f"in {100 * m2d['share_switching_proofs_home_changes']:.0f}% of proofs that switch at all. Side trips go to a "
        "few areas that depend on the home: " + "; ".join(
            f"from {t['home'].split(' ', 1)[1]} mostly to " + " and ".join(
                x.split(" (")[0].split(" ", 1)[1] for x in t["excursion_areas"].split("; ")[:2])
            for t in m2d["top_homes"][:3]) + ".",
    ]


def _sim_keys():
    return (("ck_same_area", [f"same area at lag {k}" for k in CK_LAGS]),
                        ("detour_share", ["detour share"]), ("immediate_return_share", ["immediate-return share"]),
                        ("share_of_switches_leaving_first_area", ["share of switches that leave the first area"]),
                        ("detour_share_leaving_first_area", ["detour share, switches leaving the first area"]),
                        ("detour_share_leaving_other_area", ["detour share, switches leaving another area"]),
                        ("switch_rate", ["switch rate per move"]),
                        ("dwell_hazard", [f"leave after {d} steps in area" for d in range(1, DWELL_MAX + 1)]),
                        ("return_home_hazard", [f"return home after {d}{'+' if d == RET_MAX else ''} steps away"
                                                for d in range(1, RET_MAX + 1)]))


def _sim_table(obs: dict, sims: dict) -> pd.DataFrame:
    rows = []
    for key, labels in _sim_keys():
        for j, lab in enumerate(labels):
            row = {"statistic": lab, "observed": obs[key]["value"][j], "observed lo": obs[key]["lo"][j],
                   "observed hi": obs[key]["hi"][j]}
            for name, s in sims.items():
                row[name], row[name + " lo"], row[name + " hi"] = s[key]["value"][j], s[key]["lo"][j], s[key]["hi"][j]
            rows.append(row)
    return pd.DataFrame(rows)


def curves_from_table(sim: pd.DataFrame, models: list[str]) -> tuple[dict, dict]:
    """Rebuild the observed and simulated curves from ``simulation.csv`` (to redraw the figure alone)."""
    t = sim.set_index("statistic")
    obs, sims = {}, {m: {} for m in models}
    for key, labels in _sim_keys():
        r = t.loc[labels]
        obs[key] = {"value": r["observed"].to_numpy(), "lo": r["observed lo"].to_numpy(),
                    "hi": r["observed hi"].to_numpy()}
        for m in models:
            sims[m][key] = {"value": r[m].to_numpy(), "lo": r[m + " lo"].to_numpy(), "hi": r[m + " hi"].to_numpy()}
    return obs, sims


def _gaps(obs: dict, sims: dict) -> dict:
    return {name: {"ck": float(np.abs(s["ck_same_area"]["value"][1:] - obs["ck_same_area"]["value"][1:]).mean()),
                   "dwell": float(np.abs(s["dwell_hazard"]["value"] - obs["dwell_hazard"]["value"]).mean()),
                   "return": float(np.abs(s["return_home_hazard"]["value"] - obs["return_home_hazard"]["value"]).mean()),
                   "detour": float(s["detour_share"]["value"][0] - obs["detour_share"]["value"][0]),
                   "immediate": float(s["immediate_return_share"]["value"][0]
                                      - obs["immediate_return_share"]["value"][0])}
            for name, s in sims.items()}


def _jsonable(x):
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    return x


def run(consensus: str, transitions: str, out: str, folds: int = 5, reps: int = 20, n_boot: int = 1000,
        seed: int = 0, verbose: bool = True, command: str = "", labels: str | None = None,
        steps: str | None = None) -> dict:
    t0 = time.time()
    df, areas = load(consensus, transitions)
    k = len(areas)
    seqs, fol = list(df["seq"]), list(df["folder"])
    moves = sum(len(s) - 1 for s in seqs)
    switches = sum(int((s[1:] != s[:-1]).sum()) for s in seqs)
    summary: dict = {"inputs": {"consensus": consensus, "transitions": transitions}, "command": command,
                     "data": {"proofs": len(df), "moves": moves, "switches": switches, "areas": k}}
    models = make_models(k, verbose=False)
    preds = crossval(df, k, folds, models, verbose=verbose)
    pred = score(df, preds, n_boot=n_boot, seed=seed)
    summary["prediction"] = pred.to_dict("records")
    # full-data fits for simulation and description
    fitted = {}
    for name, mk in models.items():
        fitted[name] = mk().fit(seqs, fol)
        if verbose:
            print(f"full fit {name}: {time.time() - t0:.0f}s", flush=True)
    obs = observed_curves(seqs, n_boot=n_boot, seed=seed)
    sim_names = list(models)[:4]
    sims = {name: simulated_curves(fitted[name], df, reps=reps, seed=seed + 1) for name in sim_names}
    sim = _sim_table(obs, sims)
    summary["sim_models"] = sim_names
    summary["sim_rows"] = sim.to_dict("records")
    summary["gaps"] = _gaps(obs, sims)
    m2 = describe_m2(fitted["M2 home and excursion"], df, areas)
    pc = m2.pop("p_home_changes")
    rng = np.random.default_rng(seed)
    bs = [pc[rng.integers(0, len(pc), len(pc))].mean() for _ in range(n_boot)]
    m2["share_proofs_home_changes_lo"], m2["share_proofs_home_changes_hi"] = map(float, np.percentile(bs, [2.5, 97.5]))
    m2["m3_params"] = fitted["M3 home and excursion, constant hazards"].params()
    m2["em_iterations"] = len(fitted["M2 home and excursion"].history)
    summary["m2"] = m2
    if labels and steps:
        summary["robustness"] = judge_robustness(labels, steps, seed=seed, verbose=verbose)
    summary["reading"] = _reading(pred, summary)
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    pred.to_csv(o / "prediction.csv", index=False)
    sim.to_csv(o / "simulation.csv", index=False)
    pd.DataFrame(m2["top_homes"]).to_csv(o / "excursions.csv", index=False)
    figure(obs, sims, o)
    summary["seconds"] = round(time.time() - t0, 1)
    (o / "summary.json").write_text(json.dumps(_jsonable(summary), indent=1))
    (o / "REPORT.md").write_text(render(summary, pred, sim))
    return summary


def build_inputs(labels: str, steps: str, out_dir: str | Path) -> tuple[str, str]:
    """Write the two input tables from committed files: the consensus areas of each step (``area_dynamics``,
    steps where both Claude judges agree) and each proof's Mathlib file and folder (from its file path)."""
    from . import area_dynamics as AD
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    lab, st = pd.read_parquet(labels), pd.read_parquet(steps)
    areas = AD.consensus_areas(lab)
    areas[KEY + ["area"]].to_parquet(out_dir / "consensus.parquet", index=False)
    t = AD.transitions(areas, st)
    t.rename(columns={"proof_id": "pid"})[["pid", "file", "folder"]].drop_duplicates("pid").to_parquet(
        out_dir / "transitions.parquet", index=False)
    return str(out_dir / "consensus.parquet"), str(out_dir / "transitions.parquet")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--consensus", default="/tmp/work/consensus.parquet")
    ap.add_argument("--transitions", default="/tmp/work/transitions.parquet")
    ap.add_argument("--out", default="results/robustness/home_model")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--labels", default="data/repro/pilot_judge_labels.parquet",
                    help="judge labels for the each-judge-alone check ('' to skip)")
    ap.add_argument("--steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--figure-only", action="store_true", help="redraw the figure from simulation.csv in --out")
    ap.add_argument("--from-repro", metavar="DIR", default=None,
                    help="first build --consensus and --transitions in DIR from data/repro/pilot_judge_labels.parquet "
                         "and data/repro/pilot_steps.parquet (and use those two files for --labels and --steps)")
    a = ap.parse_args(argv)
    if a.from_repro:
        a.labels, a.steps = "data/repro/pilot_judge_labels.parquet", "data/repro/pilot_steps.parquet"
        a.consensus, a.transitions = build_inputs(a.labels, a.steps, a.from_repro)
    if a.figure_only:
        names = list(make_models(1))[:4]
        obs, sims = curves_from_table(pd.read_csv(Path(a.out) / "simulation.csv"), names)
        print(figure(obs, sims, Path(a.out)))
        return 0
    cmd = ("python -m markov_lean.home_model --consensus " + a.consensus + " --transitions " + a.transitions
           + " --out " + a.out)
    s = run(a.consensus, a.transitions, a.out, a.folds, a.reps, a.boot, a.seed, command=cmd,
            labels=a.labels or None, steps=a.steps)
    print(json.dumps({"out": a.out, "seconds": s["seconds"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
