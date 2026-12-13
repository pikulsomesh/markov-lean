"""One model of both judges: keeping the steps where the two Claude judges disagree.

    python -m markov_lean.two_judge --out results/robustness/two_judge

The paper's area labels are *consensus* labels: a step's area is the two-digit MSC code that both Claude judges
(Haiku 5.5 and Sonnet 5.5) give it, and the 27% of steps where they disagree are dropped.  Dropping them changes which
steps count as adjacent and may hide or create switches.  Here both judges are treated as noisy observers of one
unobserved true area per step, in the spirit of Dawid and Skene (1979), and every step that at least one judge labelled
is kept.

Model (``TwoJudgeModel``).  Each labelled step has a true area ``z`` drawn from a prior ``pi``.  Judge ``j`` reports
the true area with probability ``a[j, z, b]`` (its *competence* for area ``z``, optionally in confidence band ``b``);
otherwise it reports a code drawn from its own fallback distribution ``e[j]``, which may by chance be ``z`` again:

    P(judge j says l | z) = a[j, z, b] * 1[l = z] + (1 - a[j, z, b]) * e[j, l].

This is the Dawid-Skene model with each judge's confusion matrix restricted to "right, or a draw from one fallback
distribution", the form used by MACE (Hovy et al. 2013) but with a competence for each area.  With only two judges an
unrestricted confusion matrix per judge cannot be identified from the joint table of their labels; the restriction
can.  Parameters are fitted by expectation-maximisation (EM) on the table of label pairs; each step gets a posterior
over its true area.  Errors are assumed independent across steps given the true areas, which the judges violate
(``order_sim``), so the posterior resolves each step on its own and is not a correction for errors that persist
along a proof.  The prior is either one global ``pi`` or, as a check, a prior for each proof that is shrunk toward
``pi`` (``prior_strength``); a prior shared by all steps of a proof favours no order of those steps.

Estimates, all on the 8,423 pilot proofs whose steps at least one judge labelled:

* prevalence: share of proofs (each weighted equally) whose modal-posterior labels change area at least once;
* ``rho_wp``: the paper's within-proof matched switch ratio (all three similarity measures), with positions now
  counting every labelled step;
* the same with *soft* labels: switch indicators replaced by their posterior expectation with steps independent,
  and the prevalence by its expectation under independent posterior draws;
* sensitivity: a proof-level prior, competence by confidence band, simple rules (consensus, each judge alone, the
  more confident judge), several EM starting points;
* a check against third judges from other model families (Nemotron 3.5 Super, Step 5 preview, GLM 5.3 Flash) on the
  steps where the Claude judges disagree: which Claude code does the third judge give?

95% intervals are percentile bootstraps over proofs, refitting the model in every resample.
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
KEY = ["proof_id", "step"]
DEFAULT_LABELS = "data/pilot3/judge_labels.parquet"
DEFAULT_STEPS = "data/pilot3/sample_steps.parquet"
DEFAULT_THIRD = "results/pilot3/judge/nim"
DEFAULT_OUT = "results/robustness/two_judge"
DEFAULT_FIGURES = "paper/figures"
BAND_EDGES = (0.7, 0.85)          # confidence bands: below 0.7, 0.7 to 0.85, 0.85 and above
THIRD_NAMES = {"nvidia_nemotron-3.5-super-vl-120b-a12b": "Nemotron 3.5 Super",
               "stepfun-ai_step-5-preview": "Step 5 (preview)", "z-ai_glm-5.3-flash": "GLM 5.3 Flash"}


# --------------------------------------------------------------------------- the model


@dataclass
class TwoJudgeModel:
    """Two judges as noisy observers of one true area per unit.

    A *unit* is a group of steps with the same observed labels (and bands, and prior row); ``labels`` is
    ``(U, 2)`` codes in ``0..K-1`` or -1 when that judge gave none, ``bands`` ``(U, 2)`` band indices, ``prior_row``
    ``(U,)`` the row of the prior matrix each unit uses (0 for a global prior), ``counts`` ``(U,)`` the number (or
    bootstrap weight) of steps in the unit.  ``prior_strength`` > 0 fits one prior row per proof, shrunk toward the
    global ``pi`` with that many pseudo-steps; ``prior_rows_total`` holds the steps of each row then.
    """

    K: int
    n_bands: int = 1
    prior_strength: float = 0.0
    pi_pseudo: float = 0.5          # Dirichlet pseudo-count on pi (keeps rare codes off zero)
    a_pseudo: tuple = (2.0, 1.0)    # Beta pseudo-counts (right, wrong) on each competence
    e_pseudo: float = 0.5           # pseudo-count on each fallback code
    pi: np.ndarray | None = None
    a: np.ndarray | None = None     # (2, K, n_bands)
    e: np.ndarray | None = None     # (2, K)
    theta: np.ndarray | None = None  # (R, K) prior rows (global: one row equal to pi)
    loglik: list = field(default_factory=list)
    n_iter: int = 0

    # ----- likelihood pieces
    def _judge_factor(self, j: int, labels: np.ndarray, bands: np.ndarray) -> np.ndarray:
        """``(U, K)`` P(judge j's observed label | z); 1 where the judge gave no label."""
        U = len(labels)
        l, b = labels[:, j], bands[:, j]
        obs = l >= 0
        f = np.ones((U, self.K))
        if obs.any():
            lo, bo = l[obs], b[obs]
            A = self.a[j][:, bo].T                                  # (n_obs, K): a[j, z, b_u]
            fo = (1.0 - A) * self.e[j][lo][:, None]
            fo[np.arange(len(lo)), lo] += A[np.arange(len(lo)), lo]
            f[obs] = fo
        return f

    def posterior(self, labels, bands, prior_row) -> tuple[np.ndarray, np.ndarray]:
        """Posterior ``(U, K)`` over the true area and the per-unit marginal likelihood."""
        L = self.theta[prior_row] * self._judge_factor(0, labels, bands) * self._judge_factor(1, labels, bands)
        m = L.sum(1)
        return L / np.maximum(m, 1e-300)[:, None], m

    # ----- EM
    def init(self, labels: np.ndarray, counts: np.ndarray, n_rows: int = 1, a0: float = 0.8,
             rng: np.random.Generator | None = None) -> "TwoJudgeModel":
        K = self.K
        both = (labels[:, 0] >= 0) & (labels[:, 1] >= 0) & (labels[:, 0] == labels[:, 1])
        pi = np.bincount(labels[both, 0], weights=counts[both], minlength=K) + 1.0
        self.pi = pi / pi.sum()
        self.e = np.zeros((2, K))
        for j in (0, 1):
            o = labels[:, j] >= 0
            ej = np.bincount(labels[o, j], weights=counts[o], minlength=K) + 1.0
            self.e[j] = ej / ej.sum()
        self.a = np.full((2, K, self.n_bands), a0)
        if rng is not None:                                         # perturbed start (stability check)
            self.pi = rng.dirichlet(self.pi * 200 + 0.5)
            self.e = np.stack([rng.dirichlet(self.e[j] * 200 + 0.5) for j in (0, 1)])
            self.a = np.clip(a0 + rng.normal(0, 0.1, self.a.shape), 0.3, 0.97)
        self.theta = np.repeat(self.pi[None], n_rows, 0)
        return self

    def m_step(self, R, labels, bands, prior_row, counts, row_total=None):
        K, B = self.K, self.n_bands
        W = R * counts[:, None]                                     # expected steps (unit, z)
        pi = W.sum(0) + self.pi_pseudo
        self.pi = pi / pi.sum()
        if self.prior_strength > 0:
            n_rows = self.theta.shape[0]
            S = np.stack([np.bincount(prior_row, weights=W[:, k], minlength=n_rows) for k in range(K)], 1)
            self.theta = (self.prior_strength * self.pi[None] + S) / (self.prior_strength + row_total[:, None])
        else:
            self.theta = self.pi[None].copy()
        for j in (0, 1):
            l, b = labels[:, j], bands[:, j]
            o = l >= 0
            lo, bo, Wo = l[o], b[o], W[o]
            idx = np.arange(len(lo))
            a_l = self.a[j][lo, bo]
            knew = a_l / np.maximum(a_l + (1 - a_l) * self.e[j][lo], 1e-300)   # P(knew | z = l, said l)
            wk = Wo[idx, lo] * knew
            total = np.stack([Wo[bo == bb].sum(0) for bb in range(B)], 1)           # (K, B)
            right = np.zeros((K, B))
            np.add.at(right, (lo, bo), wk)
            p1, p0 = self.a_pseudo
            self.a[j] = (right + p1) / (total + p1 + p0)
            guess = Wo.sum(1) - wk                                  # expected mass on the fallback draw
            ej = np.bincount(lo, weights=guess, minlength=K) + self.e_pseudo
            self.e[j] = ej / ej.sum()

    def fit(self, labels, bands, prior_row, counts, *, row_total=None, max_iter: int = 2000, tol: float = 1e-8,
            min_iter: int = 5) -> "TwoJudgeModel":
        prev = -np.inf
        self.loglik = []
        for it in range(max_iter):
            R, m = self.posterior(labels, bands, prior_row)
            ll = float((counts * np.log(np.maximum(m, 1e-300))).sum())
            self.loglik.append(ll)
            self.m_step(R, labels, bands, prior_row, counts, row_total)
            self.n_iter = it + 1
            if it >= min_iter and abs(ll - prev) <= tol * max(abs(ll), 1.0):
                break
            prev = ll
        return self

    def accuracy(self, j: int) -> float:
        """Implied share of steps on which judge ``j`` gives the true area (band-averaged with equal weights)."""
        a = self.a[j].mean(1)
        return float((self.pi * (a + (1 - a) * self.e[j])).sum())

    def copy(self) -> "TwoJudgeModel":
        m = TwoJudgeModel(self.K, self.n_bands, self.prior_strength, self.pi_pseudo, self.a_pseudo, self.e_pseudo)
        m.pi, m.a, m.e, m.theta = self.pi.copy(), self.a.copy(), self.e.copy(), self.theta.copy()
        return m


# --------------------------------------------------------------------------- units


@dataclass
class Units:
    """Steps grouped into units for the EM (see ``TwoJudgeModel``).  ``of_step`` maps each step to its unit."""
    labels: np.ndarray
    bands: np.ndarray
    prior_row: np.ndarray
    of_step: np.ndarray
    n_rows: int

    def counts(self, step_weight: np.ndarray) -> np.ndarray:
        return np.bincount(self.of_step, weights=step_weight, minlength=len(self.labels))

    def row_total(self, step_weight: np.ndarray, step_row: np.ndarray) -> np.ndarray:
        return np.bincount(step_row, weights=step_weight, minlength=self.n_rows)


def make_units(h: np.ndarray, s: np.ndarray, bh: np.ndarray, bs: np.ndarray, row: np.ndarray) -> Units:
    key = np.stack([h, s, bh, bs, row], 1)
    uniq, inv = np.unique(key, axis=0, return_inverse=True)
    return Units(labels=uniq[:, :2].copy(), bands=uniq[:, 2:4].copy(), prior_row=uniq[:, 4].copy(),
                 of_step=inv.ravel(), n_rows=int(row.max()) + 1 if len(row) else 1)


def band_of(conf: np.ndarray, n_bands: int) -> np.ndarray:
    if n_bands <= 1:
        return np.zeros(len(conf), np.int64)
    c = np.nan_to_num(np.asarray(conf, float), nan=0.0)
    return np.searchsorted(np.asarray(BAND_EDGES), c, side="right").astype(np.int64)


@dataclass
class Fit:
    """A fitted variant: the model, the units, and per-step posteriors."""
    name: str
    model: TwoJudgeModel
    units: Units
    step_row: np.ndarray

    def refit(self, step_weight: np.ndarray, max_iter: int = 300) -> TwoJudgeModel:
        m = self.model.copy()
        cnt = self.units.counts(step_weight)
        rt = self.units.row_total(step_weight, self.step_row) if m.prior_strength > 0 else None
        return m.fit(self.units.labels, self.units.bands, self.units.prior_row, cnt, row_total=rt, max_iter=max_iter,
                     tol=1e-7)

    def step_posterior(self, model: TwoJudgeModel | None = None) -> np.ndarray:
        m = model or self.model
        R, _ = m.posterior(self.units.labels, self.units.bands, self.units.prior_row)
        return R[self.units.of_step]

    def step_map(self, model: TwoJudgeModel | None = None) -> np.ndarray:
        m = model or self.model
        R, _ = m.posterior(self.units.labels, self.units.bands, self.units.prior_row)
        return R.argmax(1)[self.units.of_step]


def fit_variant(name: str, h, s, ch, cs, proof_idx, *, K: int, n_bands: int = 1, prior_strength: float = 0.0,
                a0: float = 0.8, seed: int | None = None, max_iter: int = 2000) -> Fit:
    bh, bs = band_of(ch, n_bands), band_of(cs, n_bands)
    bh = np.where(h >= 0, bh, 0)
    bs = np.where(s >= 0, bs, 0)
    row = proof_idx.astype(np.int64) if prior_strength > 0 else np.zeros(len(h), np.int64)
    U = make_units(h, s, bh, bs, row)
    w = np.ones(len(h))
    cnt = U.counts(w)
    m = TwoJudgeModel(K, n_bands=n_bands, prior_strength=prior_strength)
    m.init(U.labels, cnt, n_rows=U.n_rows, a0=a0, rng=None if seed is None else np.random.default_rng(seed))
    rt = U.row_total(w, row) if prior_strength > 0 else None
    m.fit(U.labels, U.bands, U.prior_row, cnt, row_total=rt, max_iter=max_iter)
    return Fit(name, m, U, row)


# --------------------------------------------------------------------------- switch statistics


def has_switch(y: np.ndarray, pidx: np.ndarray, P: int) -> np.ndarray:
    """Per proof: 1 if consecutive labelled steps (rows in proof order) ever differ."""
    d = (pidx[1:] == pidx[:-1]) & (y[1:] != y[:-1])
    return (np.bincount(pidx[1:][d], minlength=P) > 0).astype(float)


def soft_has_switch(R: np.ndarray, pidx: np.ndarray, P: int, n_draws: int, seed: int) -> np.ndarray:
    """Per proof: probability of at least one switch when each step's area is drawn from its posterior,
    steps independent (Monte Carlo)."""
    rng = np.random.default_rng(seed)
    C = np.cumsum(R, 1)
    C[:, -1] = 1.0
    acc = np.zeros(P)
    for _ in range(n_draws):
        u = rng.random(len(R))
        y = (C < u[:, None]).sum(1)
        acc += has_switch(y, pidx, P)
    return acc / n_draws


def soft_switch(R: np.ndarray, i: np.ndarray, j: np.ndarray) -> np.ndarray:
    """Posterior probability that steps i and j differ, steps independent."""
    return 1.0 - np.einsum("nk,nk->n", R[i], R[j])


def wmean(x: np.ndarray, W: np.ndarray) -> np.ndarray:
    return (W @ x) / W.sum(1)


def interval(x, level: float = 0.95) -> list[float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return [float("nan"), float("nan")]
    return [float(v) for v in np.quantile(x, [(1 - level) / 2, (1 + level) / 2])]


# --------------------------------------------------------------------------- data


def load(labels_path: str, steps_path: str):
    """Steps of the pilot with both judges' labels and confidences, and the TF-IDF / Jaccard matrices of
    ``confound`` (for the matched ratio).  Only steps that at least one judge labelled are kept, from proofs
    with two or more such steps."""
    from .bridges import read_table

    lab = read_table(labels_path)
    lab = lab[pd.to_numeric(lab.step) >= 0].copy()
    lab["proof_id"] = lab.proof_id.astype(str)
    lab["step"] = pd.to_numeric(lab.step).astype("int64")
    lab["msc"] = lab.msc.astype(str).str.zfill(2)
    lab = lab.drop_duplicates(KEY + ["judge"])
    conf = "confidence" if "confidence" in lab.columns else None
    wide = {}
    for name, j in (("h", HAIKU), ("s", SONNET)):
        d = lab[lab.judge.astype(str) == j][KEY + ["msc"] + ([conf] if conf else [])]
        d = d.rename(columns={"msc": name, **({conf: f"c{name}"} if conf else {})})
        wide[name] = d
    st = read_table(steps_path)
    st = st[[c for c in ("proof_id", "step", "file_path", "tactic", "state_before") if c in st.columns]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY)
    for d in wide.values():
        st = st.merge(d, on=KEY, how="left")
    for c in ("ch", "cs"):
        if c not in st.columns:
            st[c] = np.nan
    st = st[st.h.notna() | st.s.notna()]
    n = st.groupby("proof_id").step.transform("size")
    st = st[n >= 2].sort_values(KEY).reset_index(drop=True)
    return st


# --------------------------------------------------------------------------- third judges


def load_third(path: str | Path) -> pd.DataFrame:
    from .bridges import read_table

    p = Path(path)
    files = sorted(p.rglob("labels.parquet")) if p.is_dir() else [p]
    frames = []
    for f in files:
        d = read_table(f)
        if "step" not in d.columns or "msc" not in d.columns:
            continue
        d = d[pd.to_numeric(d.step) >= 0].copy()
        d["proof_id"] = d.proof_id.astype(str)
        d["step"] = pd.to_numeric(d.step).astype("int64")
        d["msc"] = d.msc.astype(str).str.zfill(2)
        d["third"] = THIRD_NAMES.get(f.parent.name, f.parent.name)
        frames.append(d[KEY + ["msc", "third"]].drop_duplicates(KEY))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=KEY + ["msc", "third"])


def third_check(st: pd.DataFrame, map_code: np.ndarray, third: pd.DataFrame, n_boot: int, seed: int) -> dict:
    """On steps where both Claude judges labelled and disagree, how often a third judge gives the model's pick,
    the other Claude code, Haiku's, Sonnet's, or neither.  Bootstrap over proofs."""
    d = st[KEY + ["h", "s", "ch", "cs"]].assign(pick=map_code)
    d = d.merge(third, on=KEY, how="inner")
    out = {"n_steps_with_third": int(len(d)), "n_proofs_with_third": int(d.proof_id.nunique()), "rows": []}
    dis = d[d.h.notna() & d.s.notna() & (d.h != d.s)].copy()
    agree = d[d.h.notna() & d.s.notna() & (d.h == d.s)]
    out["agreement_steps"] = {"n": int(len(agree)), "third_gives_consensus": float((agree.msc == agree.h).mean())
                              if len(agree) else float("nan")}
    if dis.empty:
        return out
    conf_pick = np.where(dis.cs.fillna(0).to_numpy() >= dis.ch.fillna(0).to_numpy(), dis.s, dis.h)
    other = np.where(dis.pick == dis.h, dis.s, np.where(dis.pick == dis.s, dis.h, None))
    cols = {"model pick": (dis.msc.to_numpy() == dis.pick.to_numpy()),
            "the other Claude code": (dis.msc.to_numpy() == other),
            "Haiku's code": (dis.msc == dis.h).to_numpy(), "Sonnet's code": (dis.msc == dis.s).to_numpy(),
            "more confident judge's code": (dis.msc.to_numpy() == conf_pick),
            "neither Claude code": ((dis.msc != dis.h) & (dis.msc != dis.s)).to_numpy()}
    pid, P = pd.factorize(dis.proof_id)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(P), np.full(len(P), 1 / len(P)), size=n_boot).astype(float)
    n_p = np.bincount(pid, minlength=len(P)).astype(float)
    for name, v in cols.items():
        x = np.bincount(pid, weights=v.astype(float), minlength=len(P))
        out["rows"].append({"third gives": name, "share": float(v.mean()),
                            "ci": interval((W @ x) / (W @ n_p)), "n": int(len(v))})
    out["n_disagreement_steps"] = int(len(dis))
    out["n_disagreement_proofs"] = int(len(P))
    out["pick_is_haiku"] = float((dis.pick == dis.h).mean())
    out["pick_is_sonnet"] = float((dis.pick == dis.s).mean())
    out["by_judge"] = {k: int(v) for k, v in dis.third.value_counts().items()}
    return out


# --------------------------------------------------------------------------- run


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, third=DEFAULT_THIRD, out=DEFAULT_OUT, figures=DEFAULT_FIGURES,
        *, n_boot: int = 1000, n_boot_prior: int = 100, n_draws: int = 100, seed: int = 0, prior_strength: float = 5.0,
        skip_ratio: bool = False, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    S: dict = {"seed": seed, "n_boot": n_boot, "n_boot_prior": n_boot_prior, "n_draws": n_draws,
               "prior_strength": prior_strength, "band_edges": list(BAND_EDGES)}

    def save():
        S["seconds"] = round(time.time() - t0, 1)
        (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
        (out / "REPORT.md").write_text(markdown(S))

    st = load(labels, steps)
    codes = np.array(sorted(set(st.h.dropna()) | set(st.s.dropna())))
    K = len(codes)
    cidx = {c: i for i, c in enumerate(codes)}
    h = st.h.map(cidx).fillna(-1).astype(np.int64).to_numpy()
    s = st.s.map(cidx).fillna(-1).astype(np.int64).to_numpy()
    ch, cs = st.ch.to_numpy(float), st.cs.to_numpy(float)
    proof_ids, pidx = np.unique(st.proof_id.to_numpy(), return_inverse=True)
    P = len(proof_ids)
    both = (h >= 0) & (s >= 0)
    dis = both & (h != s)
    S["data"] = {"steps": int(len(st)), "proofs": int(P), "codes": int(K), "both_labelled": int(both.sum()),
                 "one_judge_only": int((~both).sum()), "disagree": int(dis.sum()),
                 "disagree_share_of_both": float(dis.sum() / max(both.sum(), 1)),
                 "haiku_only": int(((h >= 0) & (s < 0)).sum()), "sonnet_only": int(((s >= 0) & (h < 0)).sum())}
    log(f"{len(st)} steps, {P} proofs, {K} codes, {dis.sum()} disagreements")

    # ----- fits
    fits = {"ds": fit_variant("ds", h, s, ch, cs, pidx, K=K)}
    log(f"ds: {fits['ds'].model.n_iter} iterations, loglik {fits['ds'].model.loglik[-1]:.1f}")
    fits["ds_conf"] = fit_variant("ds_conf", h, s, ch, cs, pidx, K=K, n_bands=len(BAND_EDGES) + 1)
    fits["ds_proof"] = fit_variant("ds_proof", h, s, ch, cs, pidx, K=K, prior_strength=prior_strength)
    log(f"ds_conf {fits['ds_conf'].model.n_iter} it, ds_proof {fits['ds_proof'].model.n_iter} it")

    # ----- labellings (codes indices per step), the consensus drops disagreements and one-judge steps
    lab: dict[str, np.ndarray] = {}
    lab["consensus"] = np.where(both & (h == s), h, -1)
    lab["haiku"] = h
    lab["sonnet"] = s
    lab["confident"] = np.where(both, np.where(np.nan_to_num(cs) >= np.nan_to_num(ch), s, h), np.maximum(h, s))
    for k, f in fits.items():
        lab[k] = f.step_map()
    R = {k: f.step_posterior() for k, f in fits.items()}

    # ----- model description
    m = fits["ds"].model
    pick = lab["ds"]
    S["model"] = {
        "iterations": m.n_iter, "loglik": m.loglik[-1],
        "params": int(K - 1 + 2 * K + 2 * (K - 1)),
        "implied_accuracy": {"haiku": m.accuracy(0), "sonnet": m.accuracy(1)},
        "mean_competence": {"haiku": float((m.pi * m.a[0, :, 0]).sum()), "sonnet": float((m.pi * m.a[1, :, 0]).sum())},
        "disagreements_to_haiku": float((pick[dis] == h[dis]).mean()),
        "disagreements_to_sonnet": float((pick[dis] == s[dis]).mean()),
        "disagreements_to_other": float(((pick[dis] != h[dis]) & (pick[dis] != s[dis])).mean()),
        "agreements_kept": float((pick[both & (h == s)] == h[both & (h == s)]).mean()),
        "one_judge_kept": float((pick[~both] == np.maximum(h, s)[~both]).mean()) if (~both).any() else float("nan"),
        "posterior_max_disagree_median": float(np.median(R["ds"][dis].max(1))),
        "posterior_max_disagree_q": [float(np.quantile(R["ds"][dis].max(1), q)) for q in (0.1, 0.25, 0.75, 0.9)],
        "posterior_max_agree_median": float(np.median(R["ds"][both & (h == s)].max(1))),
        "fallback_top": {nm: [(str(codes[i]), float(m.e[j][i])) for i in np.argsort(-m.e[j])[:5]]
                         for j, nm in ((0, "haiku"), (1, "sonnet"))},
    }
    for k in ("ds_conf", "ds_proof"):
        S["model"][f"{k}_agrees_with_ds_on_disagreements"] = float((lab[k][dis] == pick[dis]).mean())
    # per-area competence table (areas with 500+ expected steps)
    exp_steps = m.pi * len(st)
    rows = []
    for i in np.argsort(-exp_steps):
        if exp_steps[i] < 500:
            break
        di = dis & ((h == i) | (s == i))
        rows.append({"code": str(codes[i]), "expected_steps": float(exp_steps[i]), "a_haiku": float(m.a[0, i, 0]),
                     "a_sonnet": float(m.a[1, i, 0]), "e_haiku": float(m.e[0, i]), "e_sonnet": float(m.e[1, i]),
                     "disagreements": int(di.sum()),
                     "resolved_to_code": float((pick[di] == i).mean()) if di.any() else float("nan")})
    pd.DataFrame(rows).to_csv(out / "areas.csv", index=False)
    S["areas_csv_rows"] = len(rows)
    save()

    # ----- stability: other EM starts
    stab = []
    for k, (a0, sd) in enumerate([(0.6, None), (0.95, None), (0.8, 1), (0.8, 2), (0.8, 3)]):
        f = fit_variant(f"start{k}", h, s, ch, cs, pidx, K=K, a0=a0, seed=sd)
        y = f.step_map()
        stab.append({"start": f"a0={a0}" + ("" if sd is None else f", perturbed seed {sd}"),
                     "loglik": f.model.loglik[-1], "same_pick_on_disagreements": float((y[dis] == pick[dis]).mean()),
                     "prevalence": float(has_switch(y, pidx, P).mean())})
    S["stability"] = stab
    log(f"stability: {[(r['loglik'] - m.loglik[-1], r['same_pick_on_disagreements']) for r in stab]}")
    save()

    # ----- prevalence (point estimates for every labelling, then bootstrap)
    rng_seed = seed
    W = np.random.default_rng([seed, 1]).multinomial(P, np.full(P, 1.0 / P), size=n_boot).astype(float)
    prev = {}
    per_proof = {}
    for k, y in lab.items():
        keep = y >= 0
        pi_k = pidx[keep]
        n_lab = np.bincount(pi_k, minlength=P)
        hs = has_switch(y[keep], pi_k, P)
        ok = n_lab >= 2
        per_proof[k] = (hs, ok)
        Wk = W * ok[None]
        prev[k] = {"value": float(hs[ok].mean()), "n_proofs": int(ok.sum()), "ci": interval((Wk @ hs) / Wk.sum(1))}
    # refit bootstrap for the model rows
    for k in ("ds", "ds_conf"):
        f = fits[k]
        bs = np.empty(n_boot)
        for b in range(n_boot):
            mb = f.refit(W[b][pidx])
            bs[b] = (W[b] @ has_switch(f.step_map(mb), pidx, P)) / W[b].sum()
        prev[k]["ci_fixed_model"] = prev[k]["ci"]
        prev[k]["ci"] = interval(bs)
        log(f"prevalence {k}: {prev[k]['value']:.4f} {prev[k]['ci']}")
    f = fits["ds_proof"]
    bs = np.empty(n_boot_prior)
    for b in range(n_boot_prior):
        mb = f.refit(W[b][pidx], max_iter=150)
        bs[b] = (W[b] @ has_switch(f.step_map(mb), pidx, P)) / W[b].sum()
    prev["ds_proof"]["ci_fixed_model"] = prev["ds_proof"]["ci"]
    prev["ds_proof"]["ci"] = interval(bs)
    for k in ("ds", "ds_proof"):
        sp = soft_has_switch(R[k], pidx, P, n_draws, seed)
        prev[f"{k}_soft"] = {"value": float(sp.mean()), "n_proofs": int(P), "ci": interval(wmean(sp, W))}
    S["prevalence"] = prev
    # where the gap comes from: proofs that the consensus could not count, and proofs it counts differently
    hs_c, ok_c = per_proof["consensus"]
    hs_d, _ = per_proof["ds"]
    S["prevalence_decomposition"] = {
        "proofs_consensus_cannot_count": int((~ok_c).sum()),
        "their_ds_prevalence": float(hs_d[~ok_c].mean()) if (~ok_c).any() else float("nan"),
        "ds_on_consensus_proofs": float(hs_d[ok_c].mean()),
        "consensus_no_switch_ds_switch": int((ok_c & (hs_c == 0) & (hs_d == 1)).sum()),
        "consensus_switch_ds_no_switch": int((ok_c & (hs_c == 1) & (hs_d == 0)).sum()),
    }
    save()

    # ----- third judges
    th = load_third(third) if third and Path(third).exists() else pd.DataFrame()
    if len(th):
        S["third"] = third_check(st, np.where(pick >= 0, codes[np.maximum(pick, 0)], None), th, n_boot, seed)
        log(f"third: {[(r['third gives'], round(r['share'], 3)) for r in S['third']['rows']]}")
    save()

    # ----- within-proof matched ratio
    if not skip_ratio:
        S["ratio"] = ratio_block(st, lab, R, fits, pidx, P, W, n_boot, n_boot_prior, seed, log)
        save()
    if figures is not None:
        try:
            draw(S, out, figures)
        except Exception as ex:   # figure trouble must not lose the numbers
            S.setdefault("notes", []).append(f"figure failed: {ex!r}")
    save()
    return S


def ratio_block(st, lab, R, fits, pidx, P, W, n_boot, n_boot_prior, seed, log) -> dict:
    """rho_wp (all three similarity measures) for each labelling.  The consensus row reproduces the paper's
    pairs (positions count consensus steps only); every other row counts all labelled steps."""
    from .confound import Pairs, build_matrices, matched_ratio, strip

    M = build_matrices(st, log)
    res = {}
    any_label = np.where((st.h.notna() | st.s.notna()).to_numpy(), "x", None).astype(object)
    pr_all = Pairs(st, any_label, M)
    cell_all = pr_all.cells("all3")
    # map Pairs' proof index (sorted ids of proofs with 2+ rows) to ours
    ids = np.unique(st.proof_id.to_numpy())
    to_ours = np.searchsorted(ids, pr_all.proof_ids)
    Wp = W[:, to_ours]
    ri, rj = pr_all.rows[pr_all.I], pr_all.rows[pr_all.J]

    def one(sw, Wb=Wp):
        r = matched_ratio(sw, pr_all.lag, cell_all, pr_all.proof, pr_all.P, W=Wb)
        return r

    for k in ("haiku", "sonnet", "confident", "ds", "ds_conf", "ds_proof"):
        y = lab[k]
        if k in ("haiku", "sonnet"):
            pk = Pairs(st, np.where(y >= 0, y.astype(str), None).astype(object), M)
            Wk = W[:, np.searchsorted(ids, pk.proof_ids)]
            r = matched_ratio(pk.switch, pk.lag, pk.cells("all3"), pk.proof, pk.P, W=Wk)
        else:
            r = one((y[ri] != y[rj]).astype(np.int8))
        res[k] = strip(r)
        log(f"rho_wp {k}: {r['ratio_wp']:.4f} {r.get('ratio_wp_ci')}")
    # consensus with the paper's pairs
    cons = np.where(lab["consensus"] >= 0, lab["consensus"].astype(str), None).astype(object)
    pc = Pairs(st, cons, M)
    Wc = W[:, np.searchsorted(ids, pc.proof_ids)]
    res["consensus"] = strip(matched_ratio(pc.switch, pc.lag, pc.cells("all3"), pc.proof, pc.P, W=Wc))
    log(f"rho_wp consensus: {res['consensus']['ratio_wp']:.4f} {res['consensus'].get('ratio_wp_ci')}")
    # consensus labels but positions over all labelled steps: pairs whose two steps are both consensus steps
    yc = lab["consensus"]
    keep = (yc[ri] >= 0) & (yc[rj] >= 0)
    r = matched_ratio((yc[ri] != yc[rj]).astype(np.int8), pr_all.lag, cell_all, pr_all.proof, pr_all.P,
                      keep=keep, W=Wp)
    res["consensus_all_positions"] = strip(r)
    # refit bootstrap for the model rows (switch indicators change with the refit; pairs and cells do not)
    for k, nb in (("ds", n_boot), ("ds_conf", n_boot), ("ds_proof", n_boot_prior)):
        f = fits[k]
        bs = np.empty(nb)
        for b in range(nb):
            mb = f.refit(W[b][pidx], max_iter=300 if k != "ds_proof" else 150)
            y = f.step_map(mb)
            rb = matched_ratio((y[ri] != y[rj]).astype(np.int8), pr_all.lag, cell_all, pr_all.proof, pr_all.P)
            A, _, F, _ = rb["_per_proof"]
            bs[b] = (Wp[b] @ A) / (Wp[b] @ F)
        res[k]["ratio_wp_ci_fixed_model"] = res[k].get("ratio_wp_ci")
        res[k]["ratio_wp_ci"] = interval(bs)
        log(f"rho_wp {k} refit CI {res[k]['ratio_wp_ci']}")
    # soft labels (expected switch indicators, steps independent)
    for k in ("ds", "ds_proof"):
        sw = soft_switch(R[k], ri, rj)
        res[f"{k}_soft"] = strip(one(sw))
        log(f"rho_wp {k}_soft: {res[k + '_soft']['ratio_wp']:.4f}")
    # the ratio only on pairs whose two steps both had judge agreement vs pairs touching a disagreement step
    y = lab["ds"]
    dis = (st.h.notna() & st.s.notna() & (st.h != st.s)).to_numpy()
    touch = dis[ri] | dis[rj]
    for nm, kp in (("ds_pairs_without_disagreement", ~touch), ("ds_pairs_touching_disagreement", touch)):
        res[nm] = strip(matched_ratio((y[ri] != y[rj]).astype(np.int8), pr_all.lag, cell_all, pr_all.proof,
                                      pr_all.P, keep=kp, W=Wp))
    return res


# --------------------------------------------------------------------------- report


ROWS = [  # (key, what it is)
    ("consensus", "Consensus (the paper's rule): steps where the judges disagree are dropped"),
    ("haiku", "Haiku alone, every step it labelled"),
    ("sonnet", "Sonnet alone, every step it labelled"),
    ("confident", "More confident judge's code where they disagree (ties to Sonnet)"),
    ("ds", "**Two-judge model, most probable area (primary)**"),
    ("ds_conf", "Two-judge model, competence by confidence band"),
    ("ds_proof", "Two-judge model, prior per proof"),
    ("ds_soft", "Two-judge model, soft labels (steps independent)"),
    ("ds_proof_soft", "Two-judge model with prior per proof, soft labels"),
]


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _ci(v, d=3):
    return "" if not v else f"[{_f(v[0], d)}, {_f(v[1], d)}]"


def _pct(x):
    return "n/a" if x is None or not np.isfinite(x) else f"{100 * x:.1f}"


def markdown(S: dict) -> str:
    D = S.get("data", {})
    L = ["# Keeping the steps the judges disagree on: one model of both judges", ""]
    if D:
        L += [f"Data: {D['steps']:,} steps of {D['proofs']:,} pilot Mathlib proofs (8+ tactics) that at least one "
              f"Claude judge labelled; {D['both_labelled']:,} labelled by both, {D['disagree']:,} of them "
              f"({_pct(D['disagree_share_of_both'])}%) disagreements, and {D['one_judge_only']:,} labelled by one "
              f"judge only. {D['codes']} two-digit MSC codes. No API call. Intervals are 95% percentile bootstraps "
              f"over proofs ({S['n_boot']} resamples; {S['n_boot_prior']} for the per-proof prior), refitting the "
              f"model in every resample.", ""]
    L += ["Terms. The *consensus* label of a step is the code both judges give it. The *two-judge model* treats "
          "both judges as noisy observers of one unobserved true area per step (Dawid and Skene 1979): a judge "
          "gives the true area with a probability that depends on the judge and the area (its *competence*), and "
          "otherwise a code drawn from its own fallback distribution. Each step gets a posterior distribution over "
          "its true area; its *most probable area* is that distribution's mode. *Prevalence* is the share of "
          "proofs, each counted once, whose labels change area at least once. *rho_wp* is the within-proof "
          "matched switch ratio: the adjacent-step switch rate over the switch rate of steps 3 to 10 positions "
          "apart in the same proof with equally similar goals (all three similarity measures); positions count "
          "labelled steps.", ""]
    if "prevalence" in S:
        L += ["## Estimates", "", "| labels | prevalence, % | proofs | rho_wp | adjacent pairs |", "|---|---|---|---|---|"]
        for k, what in ROWS:
            p = S["prevalence"].get(k)
            r = S.get("ratio", {}).get(k)
            if p is None and r is None:
                continue
            ps = f"{_pct(p['value'])} [{_pct(p['ci'][0])}, {_pct(p['ci'][1])}]" if p else ""
            rs = f"{_f(r['ratio_wp'])} {_ci(r.get('ratio_wp_ci'))}" if r else ""
            L.append(f"| {what} | {ps} | {p['n_proofs'] if p else ''} | {rs} | {r['n_adjacent'] if r else ''} |")
        L.append("")
    if "model" in S:
        m = S["model"]
        L += ["## The fitted model", "",
              f"- EM converged in {m['iterations']} iterations. Implied accuracy (share of steps with the true area): "
              f"Haiku {_f(m['implied_accuracy']['haiku'])}, Sonnet {_f(m['implied_accuracy']['sonnet'])}.",
              f"- Disagreement steps resolved to Haiku's code {_pct(m['disagreements_to_haiku'])}%, Sonnet's "
              f"{_pct(m['disagreements_to_sonnet'])}%, a third code {_pct(m['disagreements_to_other'])}%. Agreement "
              f"steps keep the agreed code in {_pct(m['agreements_kept'])}%; one-judge steps keep that judge's code in "
              f"{_pct(m['one_judge_kept'])}%.",
              f"- Posterior probability of the most probable area: median {_f(m['posterior_max_disagree_median'])} on "
              f"disagreement steps (10th to 90th percentile {_f(m['posterior_max_disagree_q'][0])} to "
              f"{_f(m['posterior_max_disagree_q'][3])}), {_f(m['posterior_max_agree_median'])} on agreement steps.",
              f"- The variants pick the same code on disagreement steps as the primary model in "
              f"{_pct(m['ds_conf_agrees_with_ds_on_disagreements'])}% (confidence bands) and "
              f"{_pct(m['ds_proof_agrees_with_ds_on_disagreements'])}% (prior per proof) of them.",
              f"- Fallback codes (most common): Haiku {', '.join(c for c, _ in m['fallback_top']['haiku'])}; Sonnet "
              f"{', '.join(c for c, _ in m['fallback_top']['sonnet'])}.", ""]
    if "stability" in S:
        L += ["Other EM starting points:", "", "| start | log-likelihood minus primary | same pick on disagreements | "
              "prevalence, % |", "|---|---|---|---|"]
        base = S["model"]["loglik"]
        for r in S["stability"]:
            L.append(f"| {r['start']} | {r['loglik'] - base:+.1f} | {_pct(r['same_pick_on_disagreements'])}% | "
                     f"{_pct(r['prevalence'])} |")
        L.append("")
    if "prevalence_decomposition" in S:
        d = S["prevalence_decomposition"]
        L += ["## Where the prevalence difference comes from", "",
              f"- {d['proofs_consensus_cannot_count']} proofs have fewer than two consensus steps and drop out of the "
              f"consensus prevalence; the model counts them, and {_pct(d['their_ds_prevalence'])}% of them switch.",
              f"- On the proofs both rules count, the model's prevalence is {_pct(d['ds_on_consensus_proofs'])}%: "
              f"{d['consensus_no_switch_ds_switch']} proofs gain a switch and {d['consensus_switch_ds_no_switch']} "
              f"lose one.", ""]
    if "ratio" in S:
        R = S["ratio"]
        L += ["## rho_wp: positions and pairs", ""]
        for k, what in (("consensus_all_positions", "consensus labels, positions over all labelled steps (pairs of "
                                                    "two consensus steps only)"),
                        ("ds_pairs_without_disagreement", "model labels, pairs of two agreement or one-judge steps"),
                        ("ds_pairs_touching_disagreement", "model labels, pairs with a disagreement step")):
            if k in R:
                L.append(f"- {what}: {_f(R[k]['ratio_wp'])} {_ci(R[k].get('ratio_wp_ci'))} "
                         f"({R[k]['n_adjacent_matched']:,} matched adjacent pairs)")
        L.append("")
    if "third" in S and S["third"].get("rows"):
        t = S["third"]
        L += ["## Check against judges from other model families", "",
              f"{t['n_disagreement_steps']} steps where the Claude judges disagree were also labelled by a third judge "
              f"({t['n_disagreement_proofs']} proofs; {', '.join(f'{k} {v}' for k, v in t['by_judge'].items())}). "
              f"On them the model picks Haiku's code {_pct(t['pick_is_haiku'])}% and Sonnet's "
              f"{_pct(t['pick_is_sonnet'])}% of the time. The third judge gives:", "",
              "| third judge gives | share, % | 95% CI |", "|---|---|---|"]
        for r in t["rows"]:
            L.append(f"| {r['third gives']} | {_pct(r['share'])} | [{_pct(r['ci'][0])}, {_pct(r['ci'][1])}] |")
        L += ["", f"On {t['agreement_steps']['n']} agreement steps it gives the consensus code "
                  f"{_pct(t['agreement_steps']['third_gives_consensus'])}% of the time.", ""]
    L += ["## Limits", "",
          "- The model assumes judge errors are independent across steps given the true areas. The judges' errors "
          "persist along proofs (Appendix on persistent errors), so the posterior resolves each step on its own; it "
          "does not remove errors shared by neighbouring steps.",
          "- With two judges, the model is identified only through its restriction (right, or a draw from one "
          "fallback distribution); the EM starting points above show how much the fit depends on where it starts.",
          "- Soft labels draw each step independently from its posterior, which adds switches at adjacent and far "
          "pairs alike and so pulls rho_wp toward 1 and the prevalence up; they bracket the most-probable-area rows "
          "rather than replace them.", "",
          "## Command", "", "```", "python -m markov_lean.two_judge --labels data/pilot3/judge_labels.parquet \\",
          "    --steps data/pilot3/sample_steps.parquet --third results/pilot3/judge/nim \\",
          "    --out results/robustness/two_judge", "```", "",
          "Inputs `results/pilot3/judge/labels.parquet` (copied to `data/pilot3/judge_labels.parquet`), "
          "`results/pilot3/judge/sample_steps.parquet` and `results/pilot3/judge/nim/*/labels.parquet` come from the "
          "`mac-results` branch. " + (f"Run time {S['seconds']:.0f} s." if "seconds" in S else "")]
    return "\n".join(L) + "\n"


def draw(S: dict, out: Path, figures) -> list[Path]:
    """Prevalence and rho_wp under each labelling, with 95% intervals (style.py)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from . import style

    keys = [("consensus", "Consensus (drops disagreements)", "baseline"), ("haiku", "Haiku alone", "control"),
            ("sonnet", "Sonnet alone", "control"), ("confident", "More confident judge", "control"),
            ("ds", "Two-judge model", "result"), ("ds_conf", "Model, confidence bands", "result"),
            ("ds_proof", "Model, prior per proof", "result"), ("ds_soft", "Model, soft labels", "result")]
    keys = [k for k in keys if k[0] in S.get("prevalence", {})]
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.6), sharey=True)
        yy = np.arange(len(keys))[::-1]
        for ax, (block, scale, xl) in zip(axes, (("prevalence", 100, "Proofs with a switch (%)"),
                                                 ("ratio", 1, r"$\rho_{\mathrm{wp}}$"))):
            for y, (k, _, role) in zip(yy, keys):
                r = S.get(block, {}).get(k)
                if not r:
                    continue
                v = r["value"] if block == "prevalence" else r["ratio_wp"]
                ci = r.get("ci") if block == "prevalence" else r.get("ratio_wp_ci")
                c, mk = style.ROLE[role]
                if ci and np.all(np.isfinite(ci)):
                    ax.plot([ci[0] * scale, ci[1] * scale], [y, y], color=c, lw=1.2)
                ax.plot(v * scale, y, marker=mk, color=c, ms=4, ls="none")
            ax.set_xlabel(xl)
            if block == "ratio":
                ax.axvline(1.0, **style.REFERENCE_LINE)
        axes[0].set_yticks(yy)
        axes[0].set_yticklabels([lbl for _, lbl, _ in keys])
        style.panel_labels(axes, "AB", x=-0.05)
        fig.tight_layout()
        paths = style.save(fig, out / "two_judge")
        if figures:
            Path(figures).mkdir(parents=True, exist_ok=True)
            paths += style.save(fig, Path(figures) / "fig_two_judge")
        plt.close(fig)
    return paths


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    return o


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--third", default=DEFAULT_THIRD)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES, help="also save the figure here ('' to skip)")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-boot-prior", type=int, default=100)
    ap.add_argument("--n-draws", type=int, default=100)
    ap.add_argument("--prior-strength", type=float, default=5.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip-ratio", action="store_true")
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.third, a.out, a.figures or None, n_boot=a.n_boot, n_boot_prior=a.n_boot_prior,
        n_draws=a.n_draws, seed=a.seed, prior_strength=a.prior_strength, skip_ratio=a.skip_ratio)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
