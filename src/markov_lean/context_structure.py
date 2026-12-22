"""Does the area transition structure of Section 4 survive a change of reading context, a stronger order control, a
size-matched transfer comparison and fewer switches?

    PYTHONPATH=src python -m markov_lean.context_structure \\
        --cases-root <case-labels checkout>/results --out results/rebuild/context_structure \\
        --figure paper/figures/context_structure

Free: no API call, CPU only, existing labels only (3 to 7 minutes on a 4-vCPU machine). Mathlib steps and Claude
labels come from ``data/repro`` (``pilot_steps.parquet`` and ``pilot_judge_labels.parquet``, the same tables as
``results/pilot3/judge`` on the ``mac-results`` branch); the reading-context labels of Claude Haiku 5.5 from
``data/repro/claude_one_goal``, ``claude_contexts`` and ``claude_proof_view``; the research projects (analysis 3
only) from the ``case-labels`` branch in the folder layout of ``transition_structure``.

Terms (``transition_structure`` defines them at length).

* An *area* is the two-digit code of the Mathematics Subject Classification (MSC 2020) a judge gives a step's
  goal. A *labelling* is one judge in one reading context. A *move* is a pair of consecutive labelled steps of a
  proof, a *switch* a move between two different areas. The *switch matrix* Q holds, for each area, where switches
  out of it go (diagonal excluded, rows normalised).
* *Reading contexts* of Haiku on the same 2,114 Mathlib proofs: whole proof, all labels in one answer (``haiku``,
  context A, the pilot labels); goal + statement, one goal per request (``hB``); goal only, name and statement
  hidden (``hC``); goal + neighbours, the previous and next goal shown, names hidden (``hD``, 2,000 proofs); goal +
  lemmas, the names of the lemmas the tactic cites, names hidden (``hE``, 2,000 proofs); whole proof without the
  bookkeeping instruction (``hAnobk``, 2,000 proofs); proof view, the whole proof shown but one step's label per
  request (``hPV``, the 1,826 proofs the trimmed run labelled in full); repeats of B and C (``hB2``, ``hC2``, the
  same requests sent again). The *consensus* is the step label where Haiku and Sonnet agree in context A (the
  paper's labels).
* *Core areas*: 0.5% or more of a labelling's labelled steps; potentials, endpoint shares and the mixing curve use
  each proof's sequence cut to the core areas, as ``transition_structure.structure`` does.
* *Potential* (Hodge potential): least-squares ordering of the areas from the log-odds log N(a->b)/N(b->a), over
  area pairs with 20 or more switches; high = proofs move into the area. *Share of asymmetry explained*: weighted
  R^2 of that fit.
* *Effective number of destinations*: 2 to the entropy of where a switch goes given where it starts.
* *Order information*: mutual information between the areas of consecutive steps minus its value under the
  *within-proof shuffle* (each proof's own areas in random order; 5 shuffles, the same permutations of positions
  for both labellings of a pair). *Irreversibility*: net flow
  sum_{a<b} |N(a->b) - N(b->a)| over all switches; its excess is minus the shuffle value.
* *Endpoint share* of an area: its share of all switch endpoints (departures and arrivals, over two).
* *Mixing excess* at lag k: total-variation distance between the area k labelled steps on (given the current one)
  and the overall mix of areas, observed minus shuffled; positive = order still informative at that lag.
* *Jensen-Shannon divergence* (JSD, base 2) between Q rows, weighted by the rows' switches, over source areas with
  20 or more switches under both labellings. *Split-half reference*: the same between two random halves of the
  proofs under the reference labelling alone. *Matched halves*: on one random split, JSD(context on half 1,
  reference on half 2) minus JSD(reference on half 1, reference on half 2), averaged over both directions; equal
  sample sizes on both sides, so a positive excess is what the context changes beyond sampling.
* *Goal-only classifier*: the paper's linear support vector machine on term frequency-inverse document frequency
  (TF-IDF) features of the goal's Lean tokens, trained on consensus labels and cross-fitted by Mathlib file
  (``context_pull.add_classifier``); it labels each goal alone, so any order in its labels comes from consecutive
  goals looking alike.

Analyses (95% intervals from a paired bootstrap over proofs, 1,000 resamples: the same resampled proofs for both
labellings of a pair; bias-corrected percentile intervals, ``transition_structure._basic``).

1. *Structure under each reading context* on the same proofs and steps (steps both labellings labelled, proofs of
   8 or more tactics with 2 or more such steps), against Haiku's whole-proof labels and against the consensus:
   potential correlations over the shared core (``judge_transition_stability.pair_stats``: shared core = core
   under both; pairs with 20 or more switches under both), share of asymmetry explained, effective destinations,
   JSD of Q rows with the split-half and matched-halves references, rank correlation of arrival shares, endpoint
   shares of 26, 28, 54 and 11, mixing excess at lags 1, 3, 5 and 10, order information and irreversibility. Then
   every context on one common step set (whole proof, goal + statement, goal only, proof view).
2. *Order against the goal-only classifier*: order information and irreversibility excess of a judge's labels
   minus those of the classifier's labels of the same steps (consensus on all 7,578 proofs; Haiku's contexts on
   the 2,114).
3. *Transfer at matched size*: ``transfer``'s switch-destination log loss of Mathlib's Q minus leave-one-project-out
   (LOPO), with Mathlib subsampled by proof (50 draws) to the number of switches of each LOPO training set.
4. *Label-error sensitivity*: switches of the consensus removed at random at rates 0.5, 0.7 and 0.86 (200 draws
   each; a removed switch becomes a stay), potentials, effective destinations and endpoint shares recomputed and
   compared with the full data. Random removal assumes that errors are unrelated to area.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``pairs.csv``, ``common.csv``, ``mixing_common.csv``,
``classifier.csv``, ``transfer.csv``, ``thinning.csv``, ``potentials.csv``; the figure ``<--figure>.pdf``.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import judge_transition_stability as js
from . import transition_structure as ts

KEY = ["proof_id", "step"]
REPRO = Path("data/repro")
DEFAULT_OUT = Path("results/rebuild/context_structure")
MIN_TACTICS = 8
MIN_ROW = 20
LAGS = (1, 3, 5, 10)
ALL_LAGS = tuple(range(1, 11))
N_SHUFFLE = 5
HUBS = ("26", "28", "54", "11")
RATES = (0.5, 0.7, 0.86)
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
# column -> (file under data/repro, judge id) for the reading-context labels
CONTEXT_FILES = {
    "hB": ("claude_one_goal/labels.parquet", f"{HAIKU}#one_goal"),
    "hC": ("claude_one_goal/labels.parquet", f"{HAIKU}#one_goal_bare"),
    "hB2": ("claude_one_goal/labels.parquet", f"{HAIKU}#one_goal_r2"),
    "hC2": ("claude_one_goal/labels.parquet", f"{HAIKU}#one_goal_bare_r2"),
    "hAnobk": ("claude_one_goal/labels.parquet", f"{HAIKU}#no_bookkeeping"),
    "hD": ("claude_contexts/labels.parquet", f"{HAIKU}#neighbours_bare"),
    "hE": ("claude_contexts/labels.parquet", f"{HAIKU}#premises_bare"),
    "hPV": ("claude_proof_view/labels.parquet", f"{HAIKU}#proof_view"),
}
NAMES = {"consensus": "consensus (whole proof)", "haiku": "Haiku, whole proof", "sonnet": "Sonnet, whole proof",
         "hB": "Haiku, goal + statement", "hC": "Haiku, goal only", "hB2": "Haiku, goal + statement (repeat)",
         "hC2": "Haiku, goal only (repeat)", "hAnobk": "Haiku, whole proof, no bookkeeping line",
         "hD": "Haiku, goal + neighbours", "hE": "Haiku, goal + lemmas",
         "hPV": "Haiku, proof view (one label per request)", "classifier": "goal-only classifier"}
# (reference, other, role) on the 2,114 proofs of the Haiku context runs
PAIRS = [("haiku", c, "context vs Haiku whole proof") for c in ("hB", "hC", "hPV", "hD", "hE", "hAnobk")] + \
        [("consensus", c, "context vs consensus") for c in ("hB", "hC", "hPV", "hD", "hE", "hAnobk")] + \
        [("hB", "hB2", "repeat (same context twice)"), ("hC", "hC2", "repeat (same context twice)"),
         ("haiku", "sonnet", "other judge, same context"), ("hAnobk", "hPV", "all labels vs one label per request")]
CLASSIFIER_PAIRS = [("consensus", "classifier", "all"), ("haiku", "classifier", "cog"), ("hB", "classifier", "cog"),
                    ("hC", "classifier", "cog"), ("hPV", "classifier", "cog")]
COMMON = ("haiku", "hB", "hC", "hPV")


# ----------------------------------------------------------------------------- data

def _labels(path: Path, judge: str) -> pd.Series:
    from .expert_labels import norm_code

    d = pd.read_parquet(path, columns=["proof_id", "step", "judge", "msc"])
    d = d[d["judge"].astype(str) == judge].copy()
    d["proof_id"] = d["proof_id"].astype(str)
    d["step"] = pd.to_numeric(d["step"]).astype("int64")
    d = d[d["step"] >= 0]
    d["area"] = d["msc"].map(norm_code)
    d = d.dropna(subset=["area"]).drop_duplicates(KEY)
    return d.set_index(KEY)["area"]


def proof_view_dropped(repro: Path) -> set[str]:
    from .haiku_proof_view_compare import dropped_proofs

    return dropped_proofs(repro / "claude_proof_view")


def load_table(repro: Path = REPRO, log=print) -> pd.DataFrame:
    """Mathlib's kept tactic steps (``projects_compare`` rules: nested parents dropped) in proof and step order,
    with ``haiku``, ``sonnet``, ``consensus`` (context A, pilot labels), one column per reading-context labelling
    (``""`` when not labelled), ``n_tactics``, ``file_path``, ``state_before`` and ``cog`` (the proof is in the
    2,114-proof sample of the Haiku context runs)."""
    from . import projects_compare as pc

    d = pc.load_project("mathlib", Path("."), {"steps": str(repro / "pilot_steps.parquet"),
                                               "labels": str(repro / "pilot_judge_labels.parquet")})
    st = pc.prepare(d["steps"], d["labels"])
    idx = st.set_index(KEY).index
    for col, (rel, judge) in CONTEXT_FILES.items():
        f = repro / rel
        if not f.exists():
            st[col] = ""
            log(f"  {col}: {f} missing")
            continue
        lab = _labels(f, judge)
        if col == "hPV":
            drop = proof_view_dropped(repro)
            lab = lab[~lab.index.get_level_values(0).isin(drop)]
        v = idx.map(lab)
        st[col] = pd.Series(v, index=st.index).where(pd.notna(v), "").astype(str)
    cog = set(st.loc[st["hC"] != "", "proof_id"])
    st["cog"] = st["proof_id"].isin(cog)
    log(f"  {st['proof_id'].nunique():,} proofs, {len(st):,} kept steps; context sample {len(cog):,} proofs; "
        + ", ".join(f"{c} {int((st[c] != '').sum()):,}" for c in ["consensus", "haiku"] + list(CONTEXT_FILES)))
    return st


def add_classifier(st: pd.DataFrame, seed: int = 0, log=print) -> pd.DataFrame:
    """The paper's goal-only classifier (``context_pull.add_classifier``) for every kept step: TF-IDF of the
    goal's Lean tokens, linear SVM, trained on consensus rows, cross-fitted by Mathlib file (5 folds)."""
    from .context_free import count_matrix, crossfit, file_folds, full_tokens

    X = count_matrix(st["state_before"].fillna("").astype(str).tolist(), full_tokens)
    cons = st["consensus"].where(st["consensus"] != "", None)
    codes, names = pd.factorize(cons)
    y = np.where(cons.notna().to_numpy(), codes, -1)
    fold = file_folds(st["file_path"].fillna("").astype(str).to_numpy(), 5, seed)
    pred = crossfit(X, y, fold, seed=seed)
    ok = y >= 0
    acc = float((pred[ok] == y[ok]).mean())
    log(f"  goal-only classifier: accuracy on consensus steps {acc:.3f}")
    lab = np.full(len(y), "", dtype=object)
    lab[pred >= 0] = np.asarray(names, dtype=object)[pred[pred >= 0]]
    st = st.assign(classifier=lab.astype(str))
    st.attrs["classifier_accuracy"] = acc
    return st


@dataclass
class PairSet:
    """Two labellings of the same proofs and steps."""
    a: str
    b: str
    ids: list
    seq_a: list
    seq_b: list

    @property
    def n(self) -> int:
        return len(self.ids)


def paired_set(st: pd.DataFrame, a: str, b: str, universe: str = "cog") -> PairSet:
    """Steps that both labellings labelled, in proofs of ``MIN_TACTICS``+ kept tactics (and in the context
    sample when ``universe == 'cog'``), proofs with 2 or more such steps."""
    d = st[st["n_tactics"] >= MIN_TACTICS]
    if universe == "cog":
        d = d[d["cog"]]
    d = d[(d[a] != "") & (d[b] != "")]
    sa = d.groupby("proof_id", sort=True)[a].apply(list)
    sb = d.groupby("proof_id", sort=True)[b].apply(list)
    ids = [i for i in sa.index if len(sa[i]) >= 2]
    return PairSet(a, b, ids, [list(sa[i]) for i in ids], [list(sb[i]) for i in ids])


def common_set(st: pd.DataFrame, cols=COMMON) -> tuple[list, dict]:
    """Steps every labelling in ``cols`` labelled (context sample, 8+ tactics), proofs with 2+ such steps."""
    d = st[(st["n_tactics"] >= MIN_TACTICS) & st["cog"]]
    for c in cols:
        d = d[d[c] != ""]
    g = {c: d.groupby("proof_id", sort=True)[c].apply(list) for c in cols}
    ids = [i for i in g[cols[0]].index if len(g[cols[0]][i]) >= 2]
    return ids, {c: [list(g[c][i]) for i in ids] for c in cols}


# ----------------------------------------------------------------------------- statistics of one labelling

def light_stats(N: np.ndarray) -> dict:
    """Mutual information (bits per move), effective destinations, irreversibility and switch share of one count
    matrix (the formulas of ``transition_structure.chain_stats``, without the spectral part)."""
    N = np.asarray(N, float)
    tot = N.sum()
    if tot <= 0:
        return {"MI": np.nan, "eff_destinations": np.nan, "irreversibility": np.nan, "switch_share": np.nan}
    F = N / tot
    P = ts.row_norm(N)
    with np.errstate(divide="ignore", invalid="ignore"):
        hc = -np.nansum(np.where(F > 0, F * np.log2(np.where(P > 0, P, 1)), 0.0))
    Hm = ts._H(F.sum(0))
    off = N - np.diag(np.diag(N))
    sw = off.sum()
    out = {"MI": Hm - hc, "switch_share": sw / tot, "eff_destinations": np.nan, "irreversibility": np.nan}
    if sw > 0:
        Q = ts.row_norm(off)
        fo = off / sw
        with np.errstate(divide="ignore", invalid="ignore"):
            hd = -np.nansum(np.where(fo > 0, fo * np.log2(np.where(Q > 0, Q, 1)), 0.0))
        out["eff_destinations"] = float(2 ** hd)
        iu = np.triu_indices(len(N), 1)
        out["irreversibility"] = float(np.abs(off[iu] - off.T[iu]).sum() / sw)
    return out


def tv_lag(Nk: np.ndarray) -> float:
    """Average total-variation distance between the area k steps on, given the current area, and the overall mix
    (``transition_structure.mixing_curve``'s observed value)."""
    Nk = np.asarray(Nk, float)
    s = Nk.sum()
    if s <= 0:
        return np.nan
    w = Nk.sum(1) / s
    pi = Nk.sum(0) / s
    return float((w * 0.5 * np.abs(ts.row_norm(Nk) - pi).sum(1)).sum())


def core_areas(seqs: list, share: float = ts.CORE_SHARE) -> list:
    c = Counter(x for s in seqs for x in s)
    tot = sum(c.values())
    return sorted(a for a, v in c.items() if v / tot >= share)


class Labelling:
    """Per-proof count matrices of one labelling (rows = the proofs of its pair or common set, in order)."""

    def __init__(self, seqs: list, seed: int, lags=LAGS, n_shuffle: int = N_SHUFFLE):
        self.n = len(seqs)
        self.areas = sorted({x for s in seqs for x in s})
        self.K = len(self.areas)
        enc = ts.encode(seqs, self.areas)
        rng = np.random.default_rng(seed)
        self.T = ts.counts(enc, self.K).trans
        self.Tsh = [ts.counts(ts.shuffled(enc, rng), self.K).trans for _ in range(n_shuffle)]
        self.core = core_areas(seqs)
        self.Kc = len(self.core)
        cs = set(self.core)
        cseq = [[x for x in s if x in cs] for s in seqs]
        cenc = ts.encode(cseq, self.core)
        self.lags = tuple(lags)
        c = ts.counts(cenc, self.Kc, lags=self.lags)
        self.C, self.lag = c.trans, c.lag
        self.lag_sh = [ts.counts(ts.shuffled(cenc, rng), self.Kc, lags=self.lags).lag for _ in range(n_shuffle)]
        Nc = self.agg(self.C).reshape(self.Kc, self.Kc)
        _, _, self.pairs = ts.hodge_potential(Nc)

    @staticmethod
    def agg(M, w=None) -> np.ndarray:
        return np.asarray(M.sum(0)).ravel() if w is None else np.asarray(M.T @ w).ravel()

    def stats(self, w: np.ndarray | None = None) -> dict:
        K, Kc = self.K, self.Kc
        o = light_stats(self.agg(self.T, w).reshape(K, K))
        sh = [light_stats(self.agg(T, w).reshape(K, K)) for T in self.Tsh]
        out = {"eff_destinations": o["eff_destinations"], "switch_share": o["switch_share"],
               "irreversibility": o["irreversibility"],
               "order_information": o["MI"] - np.mean([s["MI"] for s in sh]),
               "irreversibility_excess": o["irreversibility"] - np.mean([s["irreversibility"] for s in sh])}
        Nc = self.agg(self.C, w).reshape(Kc, Kc)
        phi, r2, _ = ts.hodge_potential(Nc, pairs=self.pairs)
        out["asymmetry_explained"] = r2
        out["_phi"] = dict(zip(self.core, phi))
        ss = js.switch_share_area(Nc)
        for h in HUBS:
            out[f"endpoint_{h}"] = float(ss[self.core.index(h)]) if h in self.core else 0.0
        for k in self.lags:
            obs = tv_lag(self.agg(self.lag[k], w).reshape(Kc, Kc))
            shv = np.mean([tv_lag(self.agg(L[k], w).reshape(Kc, Kc)) for L in self.lag_sh])
            out[f"mix_obs_{k}"] = obs
            out[f"mix_shuffle_{k}"] = shv
            out[f"mix_excess_{k}"] = obs - shv
        return out


def scalar_keys(lags=LAGS) -> list:
    return (["eff_destinations", "switch_share", "irreversibility", "order_information", "irreversibility_excess",
             "asymmetry_explained"] + [f"endpoint_{h}" for h in HUBS]
            + [f"mix_{t}_{k}" for k in lags for t in ("obs", "shuffle", "excess")])


def _civ(point, boots) -> list:
    return [float(x) if np.isfinite(x) else None for x in ts._basic(point, boots)]


# ----------------------------------------------------------------------------- analysis 1 and 2: one pair

def matched_halves(La: Labelling, Lb: Labelling, W: np.ndarray, n_split: int, seed: int):
    """JSD(context half 1, reference half 2) minus JSD(reference half 1, reference half 2), both directions averaged,
    over ``n_split`` random splits: on the original proofs (estimate) and with bootstrap weights (interval)."""
    # both labellings on one area list; source rows: 20 or more switches out under both (full data)
    allareas = sorted(set(La.areas) | set(Lb.areas))
    ia = np.array([allareas.index(x) for x in La.areas])
    ib = np.array([allareas.index(x) for x in Lb.areas])
    Ka = len(allareas)

    def full(T, idx, w):
        n = len(idx)
        M = np.asarray(T.T @ w).ravel().reshape(n, n)
        out = np.zeros((Ka, Ka))
        out[np.ix_(idx, idx)] = M
        return out

    oa = full(La.T, ia, np.ones(La.n))
    ob = full(Lb.T, ib, np.ones(Lb.n))
    outa = (oa - np.diag(np.diag(oa))).sum(1)
    outb = (ob - np.diag(np.diag(ob))).sum(1)
    rows = np.flatnonzero((outa >= MIN_ROW) & (outb >= MIN_ROW))
    rng = np.random.default_rng(seed + 31)
    est, bvals = [], []
    for s in range(n_split):
        mask = np.zeros(La.n, bool)
        mask[rng.permutation(La.n)[: La.n // 2]] = True
        for wv, sink in ((np.ones(La.n), est), (W[s % len(W)], bvals)):
            w1, w2 = wv * mask, wv * ~mask
            a1, a2 = full(La.T, ia, w1), full(La.T, ia, w2)
            b1, b2 = full(Lb.T, ib, w1), full(Lb.T, ib, w2)
            within = js.jsd_rows(a1, a2, rows)
            cross = 0.5 * (js.jsd_rows(b1, a2, rows) + js.jsd_rows(a1, b2, rows))
            sink.append((within, cross, cross - within))
    est, bvals = np.array(est), np.array(bvals)
    out = {}
    for i, k in enumerate(("jsd_halves_within", "jsd_halves_cross", "jsd_halves_excess")):
        v = float(np.nanmean(est[:, i]))
        out[k] = v
        out[k + "_ci"] = _civ(v, bvals[:, i])
    return out


def pair_run(st_pair: PairSet, role: str, universe: str, n_boot: int, n_split: int, seed: int) -> dict:
    """Every metric of one pair on its common steps, with one paired bootstrap."""
    p = js.Pair("mathlib", st_pair.a, st_pair.b, "steps", st_pair.ids, st_pair.seq_a, st_pair.seq_b,
                np.full(st_pair.n, MIN_TACTICS), 0, 0, 0, 0)
    base = js.pair_stats(p, n_boot=n_boot, n_boot_cluster=0, n_split=n_split, seed=seed)
    La, Lb = Labelling(st_pair.seq_a, seed), Labelling(st_pair.seq_b, seed)     # same shuffles of positions
    W = ts.boot_weights(st_pair.n, n_boot, seed)      # the resamples pair_stats used
    keys = scalar_keys()
    pa, pb = La.stats(), Lb.stats()
    ba = {k: np.full(n_boot, np.nan) for k in keys}
    bb = {k: np.full(n_boot, np.nan) for k in keys}
    for i in range(n_boot):
        sa, sb = La.stats(W[i]), Lb.stats(W[i])
        for k in keys:
            ba[k][i], bb[k][i] = sa[k], sb[k]
    res = {"reference": st_pair.a, "other": st_pair.b, "role": role, "universe": universe, "proofs": st_pair.n,
           "steps": int(sum(len(s) for s in st_pair.seq_a)),
           "switches_a": int(sum(sum(x != y for x, y in zip(s, s[1:])) for s in st_pair.seq_a)),
           "switches_b": int(sum(sum(x != y for x, y in zip(s, s[1:])) for s in st_pair.seq_b)),
           "core_a": len(La.core), "core_b": len(Lb.core), "shared_core": base["shared_core"],
           "potential_pairs": base["potential_pairs"], "phi_areas": base["phi_areas"],
           "potential_pairs_a": len(La.pairs), "potential_pairs_b": len(Lb.pairs),
           "source_rows": base["source_rows"]}
    for k in ("phi_pearson", "phi_spearman", "dest_spearman", "jsd", "top_dest_agree", "top10_jaccard",
              "prevalence_a", "prevalence_b", "prevalence_diff"):
        res[k] = base[k]
        res[k + "_ci"] = base[k + "_ci"]
    res["jsd_split_half_a"] = base["jsd_split_half_a"]
    res["jsd_split_half_a_ci"] = base["jsd_split_half_a_ci"]
    for k in keys:
        res[k + "_a"], res[k + "_a_ci"] = pa[k], _civ(pa[k], ba[k])
        res[k + "_b"], res[k + "_b_ci"] = pb[k], _civ(pb[k], bb[k])
        res[k + "_diff"], res[k + "_diff_ci"] = pb[k] - pa[k], _civ(pb[k] - pa[k], bb[k] - ba[k])
    res.update(matched_halves(La, Lb, W, n_split, seed))
    res["detail"] = {"shared_core": base["detail"]["shared_core"], "phi_a": base["detail"].get("phi_a"),
                     "phi_b": base["detail"].get("phi_b")}
    return res


def _pair_job(args):
    ps, role, universe, n_boot, n_split, seed = args
    return pair_run(ps, role, universe, n_boot, n_split, seed)


def common_run(ids: list, seqs: dict, n_boot: int, seed: int) -> dict:
    """Per labelling on one common step set: every scalar and the mixing curve at lags 1 to 10, with one
    bootstrap shared by all labellings (differences against the whole-proof labels are paired)."""
    W = ts.boot_weights(len(ids), n_boot, seed)
    keys = scalar_keys(ALL_LAGS)
    L = {c: Labelling(s, seed, lags=ALL_LAGS) for c, s in seqs.items()}
    pts = {c: l.stats() for c, l in L.items()}
    bs = {c: {k: np.full(n_boot, np.nan) for k in keys} for c in L}
    for i in range(n_boot):
        for c, l in L.items():
            s = l.stats(W[i])
            for k in keys:
                bs[c][k][i] = s[k]
    ref = list(L)[0]
    out = {"proofs": len(ids), "steps": int(sum(len(s) for s in seqs[ref])), "labellings": {}}
    for c in L:
        r = {"switches": int(sum(sum(x != y for x, y in zip(s, s[1:])) for s in seqs[c])),
             "core": len(L[c].core), "potential_pairs": len(L[c].pairs)}
        for k in keys:
            r[k], r[k + "_ci"] = pts[c][k], _civ(pts[c][k], bs[c][k])
            if c != ref:
                d = pts[c][k] - pts[ref][k]
                r[k + "_minus_ref"], r[k + "_minus_ref_ci"] = d, _civ(d, bs[c][k] - bs[ref][k])
        out["labellings"][c] = r
    return out


# ----------------------------------------------------------------------------- analysis 3: transfer at matched size

def _prefix_by_switches(order: np.ndarray, sw: np.ndarray, target: float) -> np.ndarray:
    """The shortest prefix of ``order`` (proof indices, repeats allowed) whose switches reach ``target``."""
    cum = np.cumsum(sw[order])
    j = int(np.searchsorted(cum, target))
    return order[: min(j + 1, len(order))]


def transfer_matched(mseqs: list, proj: dict, groups: dict, *, n_draw: int = 50, n_boot: int = 1000, seed: int = 0,
                     alpha: float = 1.0, log=print) -> dict:
    """Switch-destination log loss (bits per switch) of Mathlib's Q (all proofs, and subsampled by proof to each
    LOPO training set's switch count) and of LOPO, pooled per group, with a joint bootstrap over proofs: each
    resample redraws Mathlib and every project, re-estimates every model and takes one random subsample of the
    resampled Mathlib proofs (so the interval carries both sampling and subsampling)."""
    from . import transfer as tr

    areas = tr.codes()
    K = len(areas)
    off = (1 - np.eye(K)).ravel()
    TM = ts.counts(ts.encode(mseqs, areas), K).trans.tocsr()       # sparse, proofs x K*K
    TP = {p: tr.cell_counts(s, areas) for p, s in proj.items()}
    swM = np.asarray(TM @ off).ravel()

    def logloss(N: np.ndarray) -> np.ndarray:
        """-log2 Q[a, b] per cell; 0 on the diagonal, which a switch never uses."""
        Q = tr.q_model(N.reshape(K, K), alpha).ravel()
        return np.where(off > 0, -np.log2(np.where(off > 0, Q, 1.0)), 0.0)

    def score(wM, wP, rng, n_sub=1):
        cM = np.asarray(TM.T @ wM).ravel()
        cP = {p: wP[p] @ T for p, T in TP.items()}
        Lfull = logloss(cM)
        order_base = np.repeat(np.arange(TM.shape[0]), wM.astype(int))
        num, targets, got = {}, {}, {}
        for p in TP:
            Ntr = sum(cP[q] for q in TP if q != p)
            target = float(Ntr @ off)
            targets[p] = target
            c = cP[p] * off
            Llopo = logloss(Ntr)
            sub_vals, g = [], []
            for _ in range(n_sub):
                pre = _prefix_by_switches(rng.permutation(order_base), swM, target)
                Ns = np.asarray(TM[pre].sum(0)).ravel()
                g.append(float(Ns @ off))
                sub_vals.append(float(c @ logloss(Ns)))
            got[p] = float(np.mean(g))
            num[p] = {"n": float(c.sum()), "full": float(c @ Lfull), "lopo": float(c @ Llopo),
                      "sub": np.array(sub_vals)}
        out = {}
        for gname, ps in groups.items():
            n = sum(num[p]["n"] for p in ps)
            out[gname] = {"full": sum(num[p]["full"] for p in ps) / n, "lopo": sum(num[p]["lopo"] for p in ps) / n,
                          "sub": sum(num[p]["sub"] for p in ps) / n, "switches": n}
        return out, targets, got

    rng = np.random.default_rng(seed)
    nM = TM.shape[0]
    pt, targets, got = score(np.ones(nM), {p: np.ones(len(T)) for p, T in TP.items()}, rng, n_sub=n_draw)
    log(f"  transfer: estimate with {n_draw} subsamples done")
    keys = ("full", "lopo", "sub", "sub_minus_lopo", "full_minus_lopo", "sub_minus_full")
    B = {g: {k: np.full(n_boot, np.nan) for k in keys} for g in groups}
    for b in range(n_boot):
        wM = rng.multinomial(nM, np.full(nM, 1 / nM)).astype(float)
        wP = {p: rng.multinomial(len(T), np.full(len(T), 1 / len(T))).astype(float) for p, T in TP.items()}
        r, _, _ = score(wM, wP, rng, n_sub=1)
        for g in groups:
            v = r[g]
            s = float(v["sub"][0])
            B[g]["full"][b], B[g]["lopo"][b], B[g]["sub"][b] = v["full"], v["lopo"], s
            B[g]["sub_minus_lopo"][b] = s - v["lopo"]
            B[g]["full_minus_lopo"][b] = v["full"] - v["lopo"]
            B[g]["sub_minus_full"][b] = s - v["full"]
    res = {"mathlib": {"proofs": int(nM), "switches": int(swM.sum())}, "lopo_training_switches": targets,
           "mathlib_subsample_switches": got, "n_draw": n_draw, "n_boot": n_boot, "groups": {}}
    for g in groups:
        v = pt[g]
        sub = float(np.mean(v["sub"]))
        est = {"full": v["full"], "lopo": v["lopo"], "sub": sub, "sub_minus_lopo": sub - v["lopo"],
               "full_minus_lopo": v["full"] - v["lopo"], "sub_minus_full": sub - v["full"]}
        gg = {"projects": groups[g], "switches": int(v["switches"]),
              "sub_minus_lopo_draws_range": [float(np.min(v["sub"] - v["lopo"])),
                                             float(np.max(v["sub"] - v["lopo"]))]}
        for k, e in est.items():
            gg[k], gg[k + "_ci"] = e, _civ(e, B[g][k])
        res["groups"][g] = gg
    return res


# ----------------------------------------------------------------------------- analysis 4: random switch removal

def thin(N: np.ndarray, rate: float, rng: np.random.Generator) -> np.ndarray:
    """Remove each switch with probability ``rate`` (binomial thinning of the off-diagonal counts); a removed switch
    becomes a stay of its source area."""
    N = np.asarray(N, float)
    off = N - np.diag(np.diag(N))
    kept = rng.binomial(off.astype(np.int64), 1 - rate).astype(float)
    out = kept + np.diag(np.diag(N) + (off - kept).sum(1))
    return out


def thinning(seqs: list, rates=RATES, n_draw: int = 200, seed: int = 0) -> dict:
    areas = sorted({x for s in seqs for x in s})
    K = len(areas)
    N = Labelling.agg(ts.counts(ts.encode(seqs, areas), K).trans).reshape(K, K)
    core = core_areas(seqs)
    cs = set(core)
    cseq = [[x for x in s if x in cs] for s in seqs]
    Kc = len(core)
    Nc = Labelling.agg(ts.counts(ts.encode(cseq, core), Kc).trans).reshape(Kc, Kc)
    phi0, r20, pairs = ts.hodge_potential(Nc)
    ok0 = np.isfinite(phi0)
    eff0 = light_stats(N)["eff_destinations"]
    ss0 = js.switch_share_area(Nc)
    full = {"switches": int((N - np.diag(np.diag(N))).sum()), "potential_pairs": len(pairs),
            "potential_areas": int(ok0.sum()), "asymmetry_explained": r20, "eff_destinations": eff0}
    for h in HUBS:
        full[f"endpoint_{h}"] = float(ss0[core.index(h)])
    rng = np.random.default_rng(seed)
    out = {"full": full, "rates": {}}
    for r in rates:
        vals = {k: [] for k in ("phi_pearson", "phi_spearman", "asymmetry_explained", "eff_destinations",
                                "refit_pairs", "refit_spearman", "max_abs_phi_shift") + tuple(f"endpoint_{h}" for h in HUBS)}
        for _ in range(n_draw):
            Nt, Nct = thin(N, r, rng), thin(Nc, r, rng)
            ph, r2, _ = ts.hodge_potential(Nct, pairs=pairs)
            vals["phi_pearson"].append(js._corr(phi0[ok0], ph[ok0], "pearson"))
            vals["phi_spearman"].append(js._corr(phi0[ok0], ph[ok0], "spearman"))
            vals["max_abs_phi_shift"].append(float(np.nanmax(np.abs(ph[ok0] - phi0[ok0]))))
            vals["asymmetry_explained"].append(r2)
            vals["eff_destinations"].append(light_stats(Nt)["eff_destinations"])
            s = js.switch_share_area(Nct)
            for h in HUBS:
                vals[f"endpoint_{h}"].append(float(s[core.index(h)]))
            phr, _, pr = ts.hodge_potential(Nct)
            vals["refit_pairs"].append(len(pr))
            g = np.isfinite(phr) & ok0
            vals["refit_spearman"].append(js._corr(phi0[g], phr[g], "spearman") if g.sum() >= 4 else np.nan)
        rr = {"switches_kept_mean": float(full["switches"] * (1 - r))}
        for k, v in vals.items():
            v = np.asarray(v, float)
            rr[k] = float(np.nanmedian(v))
            rr[k + "_range"] = [float(np.nanquantile(v, 0.025)), float(np.nanquantile(v, 0.975))]
        out["rates"][str(r)] = rr
    return out


# ----------------------------------------------------------------------------- report

def _f(x, d=2) -> str:
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _c(v, ci, d=2) -> str:
    if ci is None or ci[0] is None or ci[1] is None:
        return _f(v, d)
    return f"{_f(v, d)} [{_f(ci[0], d)}, {_f(ci[1], d)}]"


def _pct(v, ci) -> str:
    return _c(100 * v, [100 * ci[0], 100 * ci[1]] if ci and ci[0] is not None else None, 1)


def render(S: dict, pairs: pd.DataFrame) -> str:
    L = ["# Transition structure under each reading context, a stronger order control, matched-size transfer and "
         "fewer switches", "",
         "Existing labels only, no API call. Command: `" + S["command"] + f"`. Run time {S['seconds']} s. "
         f"{S['n_boot']} paired bootstrap resamples of proofs (bias-corrected percentile intervals: the bootstrap's "
         "2.5% and 97.5% quantiles shifted by its mean bias), "
         f"{S['n_split']} random splits for the split-half references, {N_SHUFFLE} within-proof shuffles.", "",
         "Terms are defined in the module docstring (`src/markov_lean/context_structure.py`); in short: an *area* is "
         "a two-digit MSC 2020 (Mathematics Subject Classification) code; a *switch* is a move between two areas at "
         "consecutive labelled steps; the *potential* orders areas by net flow (Hodge decomposition); *order "
         "information* is the mutual information of consecutive areas minus its within-proof shuffle value; the "
         "*mixing excess* is the total-variation distance to the proof's mix of areas at lag k, observed minus "
         "shuffled; JSD is the Jensen-Shannon divergence between switch-matrix rows.", ""]
    rc = S["reproduction"]
    L += ["## 0. Reproduction of Section 4 on the consensus (7,578 proofs)", "",
          f"Proofs {rc['proofs']:,}, moves {rc['moves']:,}, switches {rc['switches']:,}. Effective destinations "
          f"{_c(rc['eff_destinations'], rc['eff_destinations_ci'], 2)} (paper 8.3 [8.0, 8.5]); order information "
          f"{_c(rc['order_information'], rc['order_information_ci'], 3)} bits (paper 0.32 [0.31, 0.34], 10 shuffles); "
          f"irreversibility {_c(rc['irreversibility'], rc['irreversibility_ci'], 3)} (paper 0.127), excess "
          f"{_c(rc['irreversibility_excess'], rc['irreversibility_excess_ci'], 3)} (paper 0.094); share of asymmetry "
          f"explained {_c(rc['asymmetry_explained'], rc['asymmetry_explained_ci'], 2)} on {rc['potential_pairs']} "
          f"pairs; endpoint shares " + ", ".join(f"{h} {100 * rc['endpoint_' + h]:.1f}%" for h in HUBS) +
          f"; mixing at lag 10 observed {rc['mix_obs_10']:.3f}, shuffled {rc['mix_shuffle_10']:.3f}. The paper's "
          "potentials, endpoint shares and mixing curve come from `transition_structure.structure` on all 7,779 "
          "consensus proofs (no 8-tactic filter), so these can differ from it in the third digit.", "",
          "The 2,114-proof context sample is not a random draw of these proofs (it is the 2,000-proof sample of the "
          "context runs plus 114 proofs of the expert sample). On its consensus steps "
          f"({rc['context_sample']['proofs']:,} proofs, {rc['context_sample']['switches']:,} switches) the same "
          f"quantities are: effective destinations {rc['context_sample']['eff_destinations']:.2f}, order information "
          f"{rc['context_sample']['order_information']:.3f} bits, irreversibility excess "
          f"{rc['context_sample']['irreversibility_excess']:.3f}, endpoint shares " + ", ".join(
              f"{h} {100 * rc['context_sample']['endpoint_' + h]:.1f}%" for h in HUBS) + ". Every comparison below is "
          "paired on one set of proofs and steps, so the sample's mix does not enter a difference, but levels "
          "differ from Section 4's.", ""]
    L += ["## 1. Structure under each reading context (same proofs, same steps)", "",
          "Each row: a reference labelling and another labelling of the same steps. Potentials are compared over "
          "the *shared core* (areas with 0.5% or more of the steps under both) using the area pairs with 20 or more "
          "switches under both, the same pairs in every resample; *arrival rank* is the Spearman correlation of "
          "the areas' shares of switch arrivals over the shared core; JSD is over source areas with 20 or more "
          "switches out under both. Split-half: the JSD between two random halves of the proofs under the reference "
          "alone. Matched halves: JSD(other on one half, reference on the other half) minus JSD(reference, "
          "reference) on the same split; 0 = the other labelling's rows differ from the reference's no more than "
          "sampling makes them.", "",
          "| reference | other | proofs | steps | switches (ref / other) | potential Pearson | potential Spearman | "
          "areas / pairs | arrival rank | JSD | split-half | matched-halves excess |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in pairs.iterrows():
        if r["other"] == "classifier":
            continue
        L.append(f"| {NAMES[r['reference']]} | {NAMES[r['other']]} | {r['proofs']:,} | {r['steps']:,} | "
                 f"{r['switches_a']:,} / {r['switches_b']:,} | {_c(r['phi_pearson'], r['phi_pearson_ci'])} | "
                 f"{_c(r['phi_spearman'], r['phi_spearman_ci'])} | {r['phi_areas']} / {r['potential_pairs']} | "
                 f"{_c(r['dest_spearman'], r['dest_spearman_ci'])} | {_c(r['jsd'], r['jsd_ci'], 3)} | "
                 f"{_c(r['jsd_split_half_a'], r['jsd_split_half_a_ci'], 3)} | "
                 f"{_c(r['jsd_halves_excess'], r['jsd_halves_excess_ci'], 3)} |")
    L += ["", "Potentials of the shared core under both labellings (pairs with 20 or more switches under both), for "
              "the whole-proof reference against the three one-goal-at-a-time contexts:", ""]
    sel = pairs[(pairs["reference"] == "haiku") & pairs["other"].isin(["hB", "hC", "hPV"])]
    for _, r in sel.iterrows():
        det = r["detail"]
        if not det.get("phi_a"):
            continue
        items = sorted([(a, x, y) for a, x, y in zip(det["shared_core"], det["phi_a"], det["phi_b"])
                        if x is not None and y is not None], key=lambda t: -t[1])
        L.append(f"- {NAMES[r['other']]}: " + "; ".join(f"{a} {x:+.2f} / {y:+.2f}" for a, x, y in items))
    L += ["", "Per labelling on the same steps (other minus reference, paired):", "",
          "| reference | other | effective destinations (ref; other - ref) | asymmetry explained (ref; other - ref) | "
          "order information, bits (ref; other - ref) | irreversibility excess (ref; other - ref) |",
          "|---|---|---|---|---|---|"]
    for _, r in pairs.iterrows():
        if r["other"] == "classifier":
            continue
        L.append(f"| {NAMES[r['reference']]} | {NAMES[r['other']]} | "
                 + " | ".join(f"{_c(r[k + '_a'], r[k + '_a_ci'], d)}; {_c(r[k + '_diff'], r[k + '_diff_ci'], d)}"
                              for k, d in (("eff_destinations", 2), ("asymmetry_explained", 2),
                                           ("order_information", 3), ("irreversibility_excess", 3))) + " |")
    L += ["", "Endpoint shares (% of switch endpoints; reference -> other, paired difference in points):", "",
          "| reference | other | " + " | ".join(HUBS) + " |", "|---|---|" + "---|" * len(HUBS)]
    for _, r in pairs.iterrows():
        if r["other"] == "classifier":
            continue
        L.append(f"| {NAMES[r['reference']]} | {NAMES[r['other']]} | " + " | ".join(
            f"{100 * r[f'endpoint_{h}_a']:.1f} -> {100 * r[f'endpoint_{h}_b']:.1f} "
            f"({_pct(r[f'endpoint_{h}_diff'], r[f'endpoint_{h}_diff_ci'])})" for h in HUBS) + " |")
    L += ["", "Mixing excess (observed minus shuffled total-variation distance; reference; other):", "",
          "| reference | other | " + " | ".join(f"lag {k}" for k in LAGS) + " |", "|---|---|" + "---|" * len(LAGS)]
    for _, r in pairs.iterrows():
        if r["other"] == "classifier":
            continue
        L.append(f"| {NAMES[r['reference']]} | {NAMES[r['other']]} | " + " | ".join(
            f"{_c(r[f'mix_excess_{k}_a'], r[f'mix_excess_{k}_a_ci'], 3)}; "
            f"{_c(r[f'mix_excess_{k}_b'], r[f'mix_excess_{k}_b_ci'], 3)}" for k in LAGS) + " |")
    cm = S["common"]
    L += ["", f"### All four labellings on one common step set ({cm['proofs']:,} proofs, {cm['steps']:,} steps)", "",
          "Steps labelled under whole proof, goal + statement, goal only and proof view; differences are against the "
          "whole-proof labels, paired.", "",
          "| labelling | switches | effective destinations | asymmetry explained | order information (bits) | "
          "irreversibility excess | mixing excess lag 1 | lag 3 | lag 10 |", "|---|---|---|---|---|---|---|---|---|"]
    for c, r in cm["labellings"].items():
        L.append(f"| {NAMES[c]} | {r['switches']:,} | " + " | ".join(
            _c(r[k], r[k + "_ci"], d) for k, d in (("eff_destinations", 2), ("asymmetry_explained", 2),
                                                   ("order_information", 3), ("irreversibility_excess", 3),
                                                   ("mix_excess_1", 3), ("mix_excess_3", 3), ("mix_excess_10", 3)))
                 + " |")
    L += ["", "## 2. Order against the goal-only classifier", "",
          f"The classifier's accuracy against the consensus on consensus steps is {S['classifier_accuracy']:.3f}. "
          "Each row: a judge's labels and the classifier's labels of the same steps; the classifier labels each goal "
          "alone, so its order information and irreversibility excess are what consecutive goals that look alike "
          "give. *Judge minus classifier* is the order the judge's labels carry beyond that. The classifier is "
          "deterministic (the same goal text always gets the same label) and was trained on whole-proof consensus "
          "labels, so near-copies of a goal always share a label; a language-model judge reading one goal gives the "
          "same goal different labels now and then, so the classifier's order information can exceed a one-goal "
          "judge's. It is the stricter of the two controls for order that comes from goals looking alike.", "",
          "| judge labels | proofs | steps | order information: judge | classifier | judge minus classifier | "
          "irreversibility excess: judge | classifier | judge minus classifier |", "|---|---|---|---|---|---|---|---|---|"]
    for _, r in pairs.iterrows():
        if r["other"] != "classifier":
            continue
        L.append(f"| {NAMES[r['reference']]} | {r['proofs']:,} | {r['steps']:,} | "
                 f"{_c(r['order_information_a'], r['order_information_a_ci'], 3)} | "
                 f"{_c(r['order_information_b'], r['order_information_b_ci'], 3)} | "
                 f"{_c(-r['order_information_diff'], [-r['order_information_diff_ci'][1], -r['order_information_diff_ci'][0]], 3)} | "
                 f"{_c(r['irreversibility_excess_a'], r['irreversibility_excess_a_ci'], 3)} | "
                 f"{_c(r['irreversibility_excess_b'], r['irreversibility_excess_b_ci'], 3)} | "
                 f"{_c(-r['irreversibility_excess_diff'], [-r['irreversibility_excess_diff_ci'][1], -r['irreversibility_excess_diff_ci'][0]], 3)} |")
    L += ["", "With goal-only labels (Haiku, goal only) as the reference instead, the whole-proof minus goal-only "
              "differences are the rows of section 1 with Haiku whole proof as reference and goal only as other "
              "(sign reversed).", ""]
    T = S["transfer"]
    L += ["## 3. Transfer at matched size", "",
          f"Mathlib: {T['mathlib']['proofs']:,} consensus proofs, {T['mathlib']['switches']:,} switches. LOPO training "
          "switches per scored project: " + ", ".join(f"{p} {int(v):,}" for p, v in T["lopo_training_switches"].items())
          + f". Mathlib subsampled by proof (random order, the shortest prefix that reaches the LOPO count; "
          f"{T['n_draw']} draws for the estimate, one per bootstrap resample for the interval). Log loss in bits per "
          "switch on the switch-destination task (add-one smoothing over the 63 codes); negative = Mathlib better.", "",
          "| projects | switches scored | Mathlib (all) | Mathlib (subsampled) | LOPO | all minus LOPO | subsampled "
          "minus LOPO | range over draws | subsampled minus all |", "|---|---|---|---|---|---|---|---|---|"]
    for g, v in T["groups"].items():
        L.append(f"| {g} | {v['switches']:,} | {_c(v['full'], v['full_ci'])} | {_c(v['sub'], v['sub_ci'])} | "
                 f"{_c(v['lopo'], v['lopo_ci'])} | {_c(v['full_minus_lopo'], v['full_minus_lopo_ci'])} | "
                 f"{_c(v['sub_minus_lopo'], v['sub_minus_lopo_ci'])} | "
                 f"{_f(v['sub_minus_lopo_draws_range'][0])} to {_f(v['sub_minus_lopo_draws_range'][1])} | "
                 f"{_c(v['sub_minus_full'], v['sub_minus_full_ci'])} |")
    Th = S["thinning"]
    fu = Th["full"]
    L += ["", "## 4. Label-error sensitivity: random switch removal (consensus, 7,578 proofs)", "",
          "A sensitivity analysis, not a correction. The blind expert gave different areas at the two ends of 7 of "
          "50 judge switches (results/reframe/blind_check/summary.json, `confirm_A1`), an implied non-switch rate of "
          "0.86. Each switch is removed independently with probability 0.5, 0.7 or 0.86 and counted as a stay of "
          "its source area; 200 draws per rate. **Random removal assumes that label errors are unrelated to area**: "
          "it thins the counts without changing their expected proportions, so it measures how much the "
          "quantities rest on the number of switches, not what area-dependent errors would do. Potentials are "
          f"refitted on the full data's {fu['potential_pairs']} pairs ({fu['potential_areas']} areas); *refit* "
          "re-selects pairs with 20 or more remaining switches. Ranges are the 2.5% and 97.5% quantiles over draws.", "",
          f"Full data: {fu['switches']:,} switches; asymmetry explained {fu['asymmetry_explained']:.2f}; effective "
          f"destinations {fu['eff_destinations']:.2f}; endpoint shares " + ", ".join(
              f"{h} {100 * fu['endpoint_' + h]:.1f}%" for h in HUBS) + ".", "",
          "| removal rate | switches kept | potential Pearson | potential Spearman | refit: pairs, Spearman | largest "
          "potential shift | asymmetry explained | effective destinations | " + " | ".join(
              f"endpoint {h} (%)" for h in HUBS) + " |", "|---|---|---|---|---|---|---|---|" + "---|" * len(HUBS)]
    for r, v in Th["rates"].items():
        def q(k, d=2, s=1.0):
            return f"{s * v[k]:.{d}f} [{s * v[k + '_range'][0]:.{d}f}, {s * v[k + '_range'][1]:.{d}f}]"
        L.append(f"| {r} | {v['switches_kept_mean']:,.0f} | {q('phi_pearson')} | {q('phi_spearman')} | "
                 f"{v['refit_pairs']:.0f}, {q('refit_spearman')} | {q('max_abs_phi_shift')} | "
                 f"{q('asymmetry_explained')} | {q('eff_destinations')} | "
                 + " | ".join(q(f"endpoint_{h}", 1, 100) for h in HUBS) + " |")
    L += ["", "## Not computed", ""] + [f"- {x}" for x in S["not_computed"]] + [""]
    return "\n".join(L)


# ----------------------------------------------------------------------------- figure

def draw(S: dict, pairs: pd.DataFrame, figure: Path, preview: Path) -> list:
    import matplotlib.pyplot as plt

    from . import style

    r = pairs[(pairs["reference"] == "haiku") & (pairs["other"] == "hC")].iloc[0]
    det = r["detail"]
    pa, pb = np.array(det["phi_a"], dtype=float), np.array(det["phi_b"], dtype=float)
    core = det["shared_core"]
    ok = np.isfinite(pa) & np.isfinite(pb)
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.6), layout="constrained")
        ax = axes[0]
        col, mk = style.ROLE["result"]
        ax.scatter(pa[ok], pb[ok], color=col, marker=mk, s=14, lw=0)
        for a, x, y in zip(np.array(core)[ok], pa[ok], pb[ok]):
            ax.annotate(a, (x, y), fontsize=7, xytext=(2, 1), textcoords="offset points")
        lo = float(min(pa[ok].min(), pb[ok].min())) - 0.1
        hi = float(max(pa[ok].max(), pb[ok].max())) + 0.1
        ax.plot([lo, hi], [lo, hi], **style.REFERENCE_LINE)
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_xlabel("Potential, whole proof")
        ax.set_ylabel("Potential, goal only")
        ax = axes[1]
        cm = S["common"]["labellings"]
        keys = {"haiku": "A", "hB": "B", "hC": "C"}
        lags = np.array(ALL_LAGS)
        for c, v in cm.items():
            if c in keys:
                name, m, colr, filled = style.READING_CONTEXTS[keys[c]]
            else:
                name, m, colr, filled = "one step per request", "v", style.COLORS["gray"], True
            y = np.array([v[f"mix_excess_{k}"] for k in lags])
            lo_ = np.array([v[f"mix_excess_{k}_ci"][0] for k in lags])
            hi_ = np.array([v[f"mix_excess_{k}_ci"][1] for k in lags])
            ax.fill_between(lags, lo_, hi_, color=colr, alpha=0.15, lw=0)
            ax.plot(lags, y, marker=m, color=colr, ms=3.5, mfc=colr if filled else "white", label=name)
        ax.axhline(0, **style.REFERENCE_LINE)
        ax.set_xlabel("Lag (labelled steps)")
        ax.set_ylabel("Distance to mix,\nobserved minus shuffled")
        ax.legend(frameon=False, fontsize=7, loc="upper right")
        style.panel_labels(axes)
        out = style.save(fig, figure)
        style.check(fig, preview / figure.name)
        plt.close(fig)
    return out


# ----------------------------------------------------------------------------- the run

def _flat(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if k == "detail":
            continue
        if isinstance(v, (list, tuple)) and len(v) == 2 and k.endswith("_ci"):
            out[k + "_lo"], out[k + "_hi"] = v
        else:
            out[k] = v
    return out


def run(out: Path = DEFAULT_OUT, figure: Path | None = None, cases_root: str | None = None, repro: Path = REPRO,
        n_boot: int = 1000, n_split: int = 200, n_draw: int = 50, n_thin: int = 200, seed: int = 0, workers: int = 4,
        command: str = "", log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    log("loading labels")
    st = load_table(repro, log)
    log("goal-only classifier")
    st = add_classifier(st, seed, log)
    not_computed = []

    # reproduction of Section 4 on the consensus (proofs of 8+ tactics)
    full = paired_set(st, "consensus", "consensus", universe="all")
    Lc = Labelling(full.seq_a, seed)
    pt = Lc.stats()
    W = ts.boot_weights(full.n, n_boot, seed)
    keys = scalar_keys()
    bs = {k: np.full(n_boot, np.nan) for k in keys}
    for i in range(n_boot):
        s = Lc.stats(W[i])
        for k in keys:
            bs[k][i] = s[k]
    rep = {"proofs": full.n, "moves": int(sum(len(s) - 1 for s in full.seq_a)),
           "switches": int(sum(sum(x != y for x, y in zip(s, s[1:])) for s in full.seq_a)),
           "potential_pairs": len(Lc.pairs)}
    for k in keys:
        rep[k], rep[k + "_ci"] = pt[k], _civ(pt[k], bs[k])
    cog = paired_set(st, "consensus", "consensus", universe="cog")
    pc_ = Labelling(cog.seq_a, seed).stats()
    rep["context_sample"] = {"proofs": cog.n, "steps": int(sum(len(s) for s in cog.seq_a)),
                             "switches": int(sum(sum(x != y for x, y in zip(s, s[1:])) for s in cog.seq_a)),
                             **{k: pc_[k] for k in keys}}
    log(f"  reproduction: {rep['proofs']} proofs, eff dest {rep['eff_destinations']:.2f}, order information "
        f"{rep['order_information']:.3f}, irreversibility {rep['irreversibility']:.3f}")

    log("pairs (analyses 1 and 2)")
    jobs = []
    for a, b, role in PAIRS:
        ps = paired_set(st, a, b, "cog")
        if ps.n < js.MIN_COMMON:
            not_computed.append(f"{NAMES[a]} vs {NAMES[b]}: {ps.n} common proofs")
            continue
        jobs.append((ps, role, "cog", n_boot, n_split, seed))
    for a, b, uni in CLASSIFIER_PAIRS:
        jobs.append((paired_set(st, a, b, uni), "judge vs goal-only classifier", uni, n_boot, n_split, seed))
    if workers > 1:
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(workers) as ex:
            res = list(ex.map(_pair_job, jobs))
    else:
        res = [_pair_job(j) for j in jobs]
    log(f"  {len(res)} pairs, {time.time() - t0:.0f} s")
    pairs = pd.DataFrame(res)

    log("common step set")
    ids, seqs = common_set(st)
    common = common_run(ids, seqs, n_boot, seed)

    log("transfer at matched size (analysis 3)")
    tr_res = None
    if cases_root and Path(cases_root).exists():
        from . import transfer as tr

        corp = tr.corpora(str(repro / "pilot_judge_labels.parquet"), str(repro / "pilot_steps.parquet"), cases_root,
                          None, log=lambda *a: None)
        m = corp[("mathlib", "Claude consensus")]
        proj = {p: corp[(p, "Claude consensus")].filter(corp[(p, "Claude consensus")].ntac >= 8).seqs
                for p in tr.PROJECTS if (p, "Claude consensus") in corp}
        groups = {"human": [p for p in tr.HUMAN if p in proj], "AI": [p for p in tr.AI if p in proj]}
        tr_res = transfer_matched(m.seqs, proj, groups, n_draw=n_draw, n_boot=n_boot, seed=seed, log=log)
    else:
        not_computed.append("transfer at matched size: no --cases-root with the research-project labels")

    log("random switch removal (analysis 4)")
    th = thinning(full.seq_a, n_draw=n_thin, seed=seed)

    not_computed.append("matched-similarity (rho_wp-style) control for order information and irreversibility: "
                        "rho_wp compares switch indicators of adjacent and far pairs within goal-similarity cells "
                        "(confound.matched_ratio); it has no area-to-area count matrix, so it does not give these two "
                        "quantities. The goal-only classifier control (section 2) is used instead.")
    S = {"command": command, "seconds": 0, "n_boot": n_boot, "n_split": n_split, "n_shuffle": N_SHUFFLE,
         "seed": seed, "classifier_accuracy": st.attrs.get("classifier_accuracy"), "reproduction": rep,
         "pairs": res, "common": common, "transfer": tr_res, "thinning": th, "not_computed": not_computed,
         "names": NAMES}
    S["seconds"] = round(time.time() - t0)
    (out / "summary.json").write_text(json.dumps(ts._jsonable(S), indent=1))
    pd.DataFrame([_flat(r) for r in res]).to_csv(out / "pairs.csv", index=False)
    crow = []
    for c, r in common["labellings"].items():
        crow.append(dict(labelling=c, name=NAMES[c], **_flat(r)))
    pd.DataFrame(crow).to_csv(out / "common.csv", index=False)
    mrow = [{"labelling": c, "lag": k, "observed": r[f"mix_obs_{k}"], "shuffle": r[f"mix_shuffle_{k}"],
             "excess": r[f"mix_excess_{k}"], "excess_lo": r[f"mix_excess_{k}_ci"][0],
             "excess_hi": r[f"mix_excess_{k}_ci"][1]} for c, r in common["labellings"].items() for k in ALL_LAGS]
    pd.DataFrame(mrow).to_csv(out / "mixing_common.csv", index=False)
    pd.DataFrame([_flat(r) for r in res if r["other"] == "classifier"]).to_csv(out / "classifier.csv", index=False)
    if tr_res:
        pd.DataFrame([dict(group=g, **_flat({k: v for k, v in d.items() if k != "projects"}))
                      for g, d in tr_res["groups"].items()]).to_csv(out / "transfer.csv", index=False)
    pd.DataFrame([dict(rate=r, **{k: (v if not isinstance(v, list) else None) for k, v in d.items()},
                       **{k + "_lo": v[0] for k, v in d.items() if isinstance(v, list)},
                       **{k + "_hi": v[1] for k, v in d.items() if isinstance(v, list)})
                  for r, d in th["rates"].items()]).to_csv(out / "thinning.csv", index=False)
    prow = []
    for r in res:
        det = r["detail"]
        for i, a in enumerate(det["shared_core"]):
            prow.append({"reference": r["reference"], "other": r["other"], "area": a,
                         "phi_reference": (det["phi_a"] or [None] * 99)[i], "phi_other": (det["phi_b"] or [None] * 99)[i]})
    pd.DataFrame(prow).to_csv(out / "potentials.csv", index=False)
    if figure is not None:
        draw(S, pairs, Path(figure), out / "preview")
    (out / "REPORT.md").write_text(render(S, pairs))
    log(f"done in {time.time() - t0:.0f} s")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--figure", default=None, help="figure path without extension (PDF and PNG are written)")
    ap.add_argument("--cases-root", default="data/repro/case_labels/results", help="the case-labels branch's results folder (analysis 3; the copy in data/repro/case_labels)")
    ap.add_argument("--repro", default=str(REPRO))
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-split", type=int, default=200)
    ap.add_argument("--n-draw", type=int, default=50)
    ap.add_argument("--n-thin", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    if a.cases_root:      # a local scratch path says nothing to a reader
        args = [("<case-labels checkout>/results" if x == a.cases_root else x) for x in args]
    cmd = "python -m markov_lean.context_structure " + " ".join(args)
    run(Path(a.out), Path(a.figure) if a.figure else None, a.cases_root, Path(a.repro), a.n_boot, a.n_split,
        a.n_draw, a.n_thin, a.seed, a.workers, cmd)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
