"""Does the area transition structure survive a change of judge? Paired comparison on common proofs and steps.

    python -m markov_lean.judge_transition_stability \\
        --mathlib-labels data/repro/pilot_judge_labels.parquet --mathlib-steps data/repro/pilot_steps.parquet \\
        --mathlib-nim data/repro/pilot_judge_nim --cases-root data/repro/case_labels/results --nim-root data/repro/case_labels \\
        --out results/rebuild/judge_stability --figure paper/figures/judge_stability

No API call, CPU only, existing labels only (about 5 minutes on an idle 4-vCPU machine).

Data (committed copies in ``data/repro``, see its README): the pilot labels and steps, ``pilot_judge_nim/<judge>/
labels.parquet`` (the NVIDIA-hosted judges' whole-proof pilot of Mathlib, from branch ``mac-results``
``results/pilot3/judge/nim``); ``case_labels`` = ``results/cases``, ``results/pfr``, ``results/ai_vs_human_nim`` and
``data/cases/nim`` of branch ``case-labels`` (the layout ``transition_structure`` reads).

Why. ``transition_structure`` compares judges on the proofs each judge happened to label; the NVIDIA-hosted
judges labelled only samples of the research projects, so a difference between two judges there mixes the
judge with the sample. Here every comparison is paired: for two judges A and B in one corpus, both are cut to
the *same proofs* and the *same steps* (proofs of 8 or more tactics; steps that both judges labelled; proofs
with 2 or more such steps), and every interval comes from one bootstrap over proofs that resamples the same
proofs for both judges.

Terms (``transition_structure`` defines them at length).

* *Area*: the two-digit code of the Mathematics Subject Classification (MSC 2020) a judge gives a step's goal.
  A *move* is a pair of consecutive labelled steps of a proof, a *switch* a move between two different areas.
* *Switch matrix* Q: switch counts out of each area, each row normalised (where a proof goes when it leaves).
* *Core areas*: areas with 0.5% or more of a judge's labelled steps on the common set; *shared core*: core
  under both judges. As in ``transition_structure.structure``, potentials and clusters use each proof's
  sequence cut to the shared core (a step outside it is dropped and its neighbours become adjacent).
* *Potential* phi (Hodge potential): least-squares ordering of the areas from the log-odds of switching a -> b
  rather than b -> a; high = downstream. Fitted on the area pairs with 20 or more switches under *both*
  judges, the same pairs in every resample.
* *Two-cluster partition*: spectral partition of the symmetric switch counts among the shared core into two
  clusters (``transition_structure.spectral_partition``); compared with the *adjusted Rand index* (ARI; 1 =
  same partition, 0 = agreement expected by chance).
* *Jensen-Shannon divergence* (JSD, base 2, 0 = same distribution, 1 = disjoint): between the two judges' Q
  rows, averaged over the *shared source rows* (areas with 20 or more switches out under both judges)
  weighted by the row's switches under the two judges together. Its *split-half reference* is the same
  quantity between two random halves of the common proofs under one judge (200 random splits): the
  divergence that sampling alone gives with half the proofs on each side, so it is larger than the
  sampling divergence of the full set (about twice, as JSD scales with one over the sample size).
* *Prevalence*: share of proofs with at least one switch.

Metrics per pair (95% intervals from a paired bootstrap of proofs, 1,000 resamples, 200 for the partitions;
percentile intervals for the Jaccard overlap, the top-destination agreement and the ARI, bias-corrected percentile
intervals, ``transition_structure._basic``, clipped to the metric's range, for the rest): (1) Pearson and Spearman correlation of phi over the shared core; (2) Spearman correlation of
the areas' shares of switch arrivals (destination frequencies) over the shared core; (3) Jaccard overlap of
the 10 most frequent switch pairs a -> b, and the share of shared source rows whose most frequent
destination is the same; (4) ARI of the two-cluster partitions; (5) JSD of Q rows with its split-half
reference under each judge; (6) each judge's coverage (common steps over the steps it labelled in the corpus's
proofs of 8+ tactics) and its prevalence and switch share of moves on the common set.

Consensus pairs. The consensus keeps the steps where Haiku and Sonnet give the same code, so on the steps both
labelled the consensus *is* Haiku (and Sonnet): the step-matched comparison is the identity by construction.
For Haiku or Sonnet against the consensus the pair is therefore *proof-matched*: the same proofs, each judge on
its own labelled steps; it measures what dropping the disagreeing steps does to the structure.

Pairs with fewer than 100 common proofs are listed as too few and not computed.

Outputs: ``REPORT.md``, ``summary.json``, ``pairs.csv`` in ``--out``; the figure ``<--figure>.pdf`` (and a PNG
and colour-vision previews in ``--out/preview``).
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

from . import transition_structure as ts

KEY = ["proof_id", "step"]
JUDGES = ["Claude consensus", "Haiku", "Sonnet", "Nemotron", "StepFun", "GLM"]
COL = {"Claude consensus": "consensus", "Haiku": "haiku", "Sonnet": "sonnet", "Nemotron": "nemotron",
       "StepFun": "stepfun", "GLM": "glm"}
NIM_FOLDER = {"nemotron": ts.NIM["Nemotron"], "stepfun": ts.NIM["Step"], "glm": ts.NIM["GLM"]}
CORPORA = ["mathlib", "human projects", "AI projects", "rh"]
CORPUS_NAME = {"mathlib": "Mathlib", "human projects": "Human-written projects", "AI projects": "AI-written projects",
               "rh": "Riemann hypothesis (mixed)"}
PROJECTS = {"human projects": ts.HUMAN, "AI projects": ts.AI, "rh": ["rh"]}
SIDE = {"pnt": "human", "carleson": "human", "sphere_packing": "human", "pfr": "human", "navier_stokes": "ai",
        "euler": "ai", "rh": "mixed"}
MIN_TACTICS = 8
MIN_COMMON = 100
MIN_ROW = 20          # switches out of a source area under each judge for the row-wise metrics
TOP = 10
CORE_SHARE = ts.CORE_SHARE
MAIN_PAIRS = [("mathlib", "Haiku", "Sonnet"), ("human projects", "Claude consensus", "Nemotron"),
              ("AI projects", "Claude consensus", "Nemotron")]


# ----------------------------------------------------------------------------- data

def _nim_labels(path: Path) -> pd.Series:
    """Whole-proof NVIDIA-hosted labels of one judge: area by (proof_id, step); proof-level rows (step < 0) and
    codes that are not two digits are dropped."""
    lab = pd.read_parquet(path, columns=["proof_id", "step", "msc"])
    lab["proof_id"] = lab["proof_id"].astype(str)
    lab["step"] = pd.to_numeric(lab["step"]).astype("int64")
    lab = lab[(lab["step"] >= 0) & lab["msc"].notna()].copy()
    lab["msc"] = lab["msc"].astype(str).str.strip().str.zfill(2)
    lab = lab[lab["msc"].str.fullmatch(r"\d\d")].drop_duplicates(KEY)
    return lab.set_index(KEY)["msc"]


def _attach(st: pd.DataFrame, col: str, lab: pd.Series | None) -> None:
    if lab is None:
        st[col] = ""
        return
    v = st.set_index(KEY).index.map(lab)
    st[col] = pd.Series(v, index=st.index).where(pd.notna(v), "").astype(str)


def wide_table(name: str, cases_root, nim_root, mathlib: dict, log=print) -> pd.DataFrame | None:
    """One project's kept tactic steps (``projects_compare`` rules: nested parents dropped) with one area
    column per judge (``""`` when that judge did not label the step) and ``n_tactics``."""
    from . import projects_compare as pc

    d = pc.load_project(name, Path(cases_root), mathlib)
    if d is None:
        return None
    st = pc.prepare(d["steps"], d["labels"])[KEY + ["n_tactics", "haiku", "sonnet", "consensus"]].copy()
    for col, folder in NIM_FOLDER.items():
        lab = None
        if name == "mathlib":
            p = Path(mathlib.get("nim") or "/nonexistent") / folder / "labels.parquet"
        else:
            p = Path(nim_root or "/nonexistent") / "results" / "ai_vs_human_nim" / folder / SIDE[name] / "labels.parquet"
        if p.exists():
            lab = _nim_labels(p)
            lab = lab[lab.index.get_level_values(0).str.startswith(f"{name}:")] if name != "mathlib" else lab
            if not len(lab):
                lab = None
        _attach(st, col, lab)
    st["project"] = name
    n = {c: int((st[c] != "").sum()) for c in COL.values()}
    log(f"  {name}: {st['proof_id'].nunique()} proofs, labelled steps {n}")
    return st


def build_tables(mathlib: dict, cases_root, nim_root, log=print) -> dict:
    """{corpus: wide table} for Mathlib and the pooled human-written and AI-written projects."""
    out = {}
    m = wide_table("mathlib", cases_root, nim_root, mathlib, log)
    if m is not None:
        out["mathlib"] = m
    for group in ("human projects", "AI projects"):
        parts = [t for t in (wide_table(p, cases_root, nim_root, mathlib, log) for p in PROJECTS[group]) if t is not None]
        if parts:
            out[group] = pd.concat(parts, ignore_index=True)
    return out


def rh_inventory(cases_root, nim_root) -> dict:
    """Which judges labelled the Riemann hypothesis project (proofs with 2+ labelled steps)."""
    have = {}
    folder = Path(cases_root) / "cases" / "rh" / "api" / "labels.parquet"
    have["Claude (Haiku, Sonnet)"] = int(pd.read_parquet(folder)["proof_id"].nunique()) if folder.exists() else 0
    for j, col in (("Nemotron", "nemotron"), ("StepFun", "stepfun"), ("GLM", "glm")):
        p = Path(nim_root or "/nonexistent") / "results" / "ai_vs_human_nim" / NIM_FOLDER[col] / "mixed" / "labels.parquet"
        if p.exists():
            lab = _nim_labels(p).reset_index()
            c = lab.groupby("proof_id").size()
            have[j] = int((c >= 2).sum())
        else:
            have[j] = 0
    return have


# ----------------------------------------------------------------------------- the common set of one pair

@dataclass
class Pair:
    corpus: str
    a: str
    b: str
    mode: str             # "steps" (same proofs and steps) or "proofs" (same proofs, each judge's own steps)
    ids: list
    seq_a: list
    seq_b: list
    ntac: np.ndarray
    labelled_a: int       # steps judge a labelled in the corpus's proofs of 8+ tactics
    labelled_b: int
    proofs_a: int         # proofs of 8+ tactics with 2+ labelled steps under judge a
    proofs_b: int

    @property
    def n(self) -> int:
        return len(self.ids)


def _seqs(d: pd.DataFrame, col: str) -> pd.Series:
    s = d[d[col] != ""]
    return s.groupby("proof_id", sort=True)[col].apply(list)


def common_set(tab: pd.DataFrame, corpus: str, a: str, b: str) -> Pair:
    d = tab[tab["n_tactics"] >= MIN_TACTICS]
    ca, cb = COL[a], COL[b]
    proof_mode = "consensus" in (ca, cb) and {ca, cb} & {"haiku", "sonnet"}
    la, lb = int((d[ca] != "").sum()), int((d[cb] != "").sum())
    pa = int((_seqs(d, ca).map(len) >= 2).sum())
    pb = int((_seqs(d, cb).map(len) >= 2).sum())
    if proof_mode:
        sa, sb = _seqs(d, ca), _seqs(d, cb)
    else:
        both = d[(d[ca] != "") & (d[cb] != "")]
        sa, sb = _seqs(both, ca), _seqs(both, cb)
    ids = sorted(set(sa.index[sa.map(len) >= 2]) & set(sb.index[sb.map(len) >= 2]))
    nt = d.groupby("proof_id")["n_tactics"].first()
    return Pair(corpus, a, b, "proofs" if proof_mode else "steps", ids, [list(sa[i]) for i in ids],
                [list(sb[i]) for i in ids], nt.loc[ids].to_numpy(int) if ids else np.zeros(0, int), la, lb, pa, pb)


# ----------------------------------------------------------------------------- statistics

def jsd_rows(Na: np.ndarray, Nb: np.ndarray, rows: np.ndarray) -> float:
    """Mean Jensen-Shannon divergence (bits) between the switch-matrix rows ``rows`` of two count matrices,
    weighted by the rows' switches under both; rows with no switch under either are skipped."""
    oa, ob = Na.copy(), Nb.copy()
    np.fill_diagonal(oa, 0)
    np.fill_diagonal(ob, 0)
    tot, wsum = 0.0, 0.0
    for r in rows:
        sa, sb = oa[r].sum(), ob[r].sum()
        if sa <= 0 or sb <= 0:
            continue
        p, q = oa[r] / sa, ob[r] / sb
        m = 0.5 * (p + q)
        with np.errstate(divide="ignore", invalid="ignore"):
            kl_p = np.where(p > 0, p * np.log2(p / m), 0).sum()
            kl_q = np.where(q > 0, q * np.log2(q / m), 0).sum()
        tot += (sa + sb) * 0.5 * (kl_p + kl_q)
        wsum += sa + sb
    return tot / wsum if wsum > 0 else np.nan


def top_pairs(N: np.ndarray, k: int = TOP) -> set:
    off = np.asarray(N, float).copy()
    np.fill_diagonal(off, 0)
    flat = off.ravel()
    order = np.argsort(-flat, kind="stable")
    return {int(i) for i in order[:k] if flat[i] > 0}


def jaccard(x: set, y: set) -> float:
    return len(x & y) / len(x | y) if (x | y) else np.nan


def _corr(x, y, method: str) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 4 or np.std(x[ok]) == 0 or np.std(y[ok]) == 0:
        return np.nan
    return float(pd.Series(x[ok]).corr(pd.Series(y[ok]), method=method))


def arrivals(N: np.ndarray) -> np.ndarray:
    off = np.asarray(N, float).copy()
    np.fill_diagonal(off, 0)
    s = off.sum()
    return off.sum(0) / s if s > 0 else np.full(len(N), np.nan)


def switch_share_area(N: np.ndarray) -> np.ndarray:
    off = np.asarray(N, float).copy()
    np.fill_diagonal(off, 0)
    s = off.sum()
    return (off.sum(0) + off.sum(1)) / (2 * s) if s > 0 else np.full(len(N), np.nan)


def _q(x) -> list:
    return ts._q(x)


# set-overlap and partition metrics are discrete and bounded: plain percentile intervals; every other metric gets
# transition_structure's bias-corrected percentile interval (resampling proofs inflates a divergence between two
# matrices and pulls correlations towards 0, so the plain percentile interval can miss the estimate)
PERCENTILE = {"top10_jaccard", "top_dest_agree", "ari_k2"}
BOUNDS = {"phi_pearson": (-1, 1), "phi_spearman": (-1, 1), "dest_spearman": (-1, 1), "jsd": (0, 1),
          "prevalence_a": (0, 1), "prevalence_b": (0, 1), "prevalence_diff": (-1, 1), "switch_share_a": (0, 1),
          "switch_share_b": (0, 1)}


def _clip(k: str, ci: list) -> list:
    lo, hi = BOUNDS.get(k, (-np.inf, np.inf))
    return [float(np.clip(c, lo, hi)) if np.isfinite(c) else c for c in ci]


def _restrict(seqs: list, keep: set) -> list:
    return [[x for x in s if x in keep] for s in seqs]


def _per_proof(seqs_idx: list, K: int):
    return ts.counts(seqs_idx, K).trans


def _agg(M, w=None) -> np.ndarray:
    return np.asarray(M.sum(0)).ravel() if w is None else np.asarray(M.T @ w).ravel()


def pair_stats(p: Pair, *, n_boot: int = 1000, n_boot_cluster: int = 200, n_split: int = 200, seed: int = 0) -> dict:
    """Every metric of one pair on its common set, with paired-bootstrap intervals."""
    areas = sorted({x for s in p.seq_a + p.seq_b for x in s})
    K = len(areas)
    enc_a, enc_b = ts.encode(p.seq_a, areas), ts.encode(p.seq_b, areas)
    Ta, Tb = _per_proof(enc_a, K), _per_proof(enc_b, K)
    Na, Nb = _agg(Ta).reshape(K, K), _agg(Tb).reshape(K, K)

    def core(seqs):
        c = Counter(x for s in seqs for x in s)
        tot = sum(c.values())
        return {x for x, v in c.items() if v / tot >= CORE_SHARE}

    core_a, core_b = core(p.seq_a), core(p.seq_b)
    shared = sorted(core_a & core_b)
    Kc = len(shared)
    ci_a = ts.encode(_restrict(p.seq_a, set(shared)), shared)
    ci_b = ts.encode(_restrict(p.seq_b, set(shared)), shared)
    Ca, Cb = _per_proof(ci_a, Kc), _per_proof(ci_b, Kc)
    Nca, Ncb = _agg(Ca).reshape(Kc, Kc), _agg(Cb).reshape(Kc, Kc)
    in_full = np.array([areas.index(x) for x in shared], int)
    hod_pairs = [(i, j) for i in range(Kc) for j in range(i + 1, Kc)
                 if Nca[i, j] + Nca[j, i] >= ts.MIN_PAIR and Ncb[i, j] + Ncb[j, i] >= ts.MIN_PAIR]
    offa, offb = Na - np.diag(np.diag(Na)), Nb - np.diag(np.diag(Nb))
    rows = np.flatnonzero((offa.sum(1) >= MIN_ROW) & (offb.sum(1) >= MIN_ROW))
    rows_core = np.array([r for r in rows if r in set(in_full)], int)

    # per-proof switch indicators and move counts for prevalence
    def sw(seqs):
        s = np.array([sum(x != y for x, y in zip(q, q[1:])) for q in seqs], float)
        m = np.array([len(q) - 1 for q in seqs], float)
        return s, m

    swa, mva = sw(p.seq_a)
    swb, mvb = sw(p.seq_b)

    def metrics(Na_, Nb_, Nca_, Ncb_, wv=None, clusters=True) -> dict:
        out = {}
        if hod_pairs:
            pa_, _, _ = ts.hodge_potential(Nca_, pairs=hod_pairs)
            pb_, _, _ = ts.hodge_potential(Ncb_, pairs=hod_pairs)
            out["phi_pearson"] = _corr(pa_, pb_, "pearson")
            out["phi_spearman"] = _corr(pa_, pb_, "spearman")
            out["_phi"] = (pa_, pb_)
        else:
            out["phi_pearson"] = out["phi_spearman"] = np.nan
        out["dest_spearman"] = _corr(arrivals(Na_)[in_full], arrivals(Nb_)[in_full], "spearman")
        out["top10_jaccard"] = jaccard(top_pairs(Na_), top_pairs(Nb_))
        oa_, ob_ = Na_ - np.diag(np.diag(Na_)), Nb_ - np.diag(np.diag(Nb_))
        ok = [r for r in rows_core if oa_[r].sum() > 0 and ob_[r].sum() > 0]
        out["top_dest_agree"] = float(np.mean([oa_[r].argmax() == ob_[r].argmax() for r in ok])) if ok else np.nan
        out["jsd"] = jsd_rows(Na_, Nb_, rows)
        if clusters and Kc >= 4:
            la = ts.spectral_partition(ts.sym_switch(Nca_), 2, seed=seed)
            lb = ts.spectral_partition(ts.sym_switch(Ncb_), 2, seed=seed)
            out["ari_k2"] = ts.ari(la, lb)
            out["_part"] = (la, lb)
        w = np.ones(p.n) if wv is None else wv
        out["prevalence_a"] = float((w * (swa > 0)).sum() / w.sum())
        out["prevalence_b"] = float((w * (swb > 0)).sum() / w.sum())
        out["prevalence_diff"] = out["prevalence_b"] - out["prevalence_a"]
        out["switch_share_a"] = float((w * swa).sum() / (w * mva).sum())
        out["switch_share_b"] = float((w * swb).sum() / (w * mvb).sum())
        return out

    point = metrics(Na, Nb, Nca, Ncb)
    W = ts.boot_weights(p.n, n_boot, seed)
    TbA = np.asarray(Ta.T @ W.T).T.reshape(n_boot, K, K)
    TbB = np.asarray(Tb.T @ W.T).T.reshape(n_boot, K, K)
    CbA = np.asarray(Ca.T @ W.T).T.reshape(n_boot, Kc, Kc)
    CbB = np.asarray(Cb.T @ W.T).T.reshape(n_boot, Kc, Kc)
    keys = ["phi_pearson", "phi_spearman", "dest_spearman", "top10_jaccard", "top_dest_agree", "jsd", "ari_k2",
            "prevalence_a", "prevalence_b", "prevalence_diff", "switch_share_a", "switch_share_b"]
    boot = {k: np.full(n_boot, np.nan) for k in keys}
    for b in range(n_boot):
        m = metrics(TbA[b], TbB[b], CbA[b], CbB[b], wv=W[b], clusters=b < n_boot_cluster)
        for k in keys:
            if k in m:
                boot[k][b] = m[k]
    # split-half reference under each judge
    rng = np.random.default_rng(seed + 7)
    half = {}
    for side, T in (("a", Ta), ("b", Tb)):
        v = np.full(n_split, np.nan)
        for s in range(n_split):
            mask = np.zeros(p.n, bool)
            mask[rng.permutation(p.n)[: p.n // 2]] = True
            N1 = _agg(T[mask]).reshape(K, K)
            N2 = _agg(T[~mask]).reshape(K, K)
            v[s] = jsd_rows(N1, N2, rows)
        half[side] = v
    res = {"corpus": p.corpus, "judge_a": p.a, "judge_b": p.b, "mode": p.mode, "proofs": p.n,
           "steps_a": int(sum(len(s) for s in p.seq_a)), "steps_b": int(sum(len(s) for s in p.seq_b)),
           "labelled_a": p.labelled_a, "labelled_b": p.labelled_b,
           "coverage_a": sum(len(s) for s in p.seq_a) / max(p.labelled_a, 1),
           "coverage_b": sum(len(s) for s in p.seq_b) / max(p.labelled_b, 1),
           "proofs_a": p.proofs_a, "proofs_b": p.proofs_b,
           "areas": K, "shared_core": Kc, "core_a": len(core_a), "core_b": len(core_b),
           "potential_pairs": len(hod_pairs), "phi_areas": int(np.isfinite(point["_phi"][0]).sum()) if "_phi" in point else 0,
           "source_rows": int(len(rows)), "source_rows_core": int(len(rows_core))}
    for k in keys:
        res[k] = point.get(k, np.nan)
        res[k + "_ci"] = _q(boot[k]) if k in PERCENTILE else _clip(k, ts._basic(res[k], boot[k]))
    for side in ("a", "b"):
        res[f"jsd_split_half_{side}"] = float(np.nanmedian(half[side])) if np.isfinite(half[side]).any() else np.nan
        res[f"jsd_split_half_{side}_ci"] = _q(half[side])
    # point-estimate structure for the report
    detail = {"shared_core": shared}
    if "_phi" in point:
        detail["phi_a"], detail["phi_b"] = [None if not np.isfinite(x) else float(x) for x in point["_phi"][0]], \
            [None if not np.isfinite(x) else float(x) for x in point["_phi"][1]]
    if "_part" in point:
        detail["part_a"], detail["part_b"] = point["_part"][0].tolist(), point["_part"][1].tolist()
    sa, sb = switch_share_area(Nca), switch_share_area(Ncb)
    detail["hubs_a"] = [shared[i] for i in np.argsort(-sa)[:3]]
    detail["hubs_b"] = [shared[i] for i in np.argsort(-sb)[:3]]
    detail["top10_a"] = sorted(f"{areas[i // K]}>{areas[i % K]}" for i in top_pairs(Na))
    detail["top10_b"] = sorted(f"{areas[i // K]}>{areas[i % K]}" for i in top_pairs(Nb))
    res["detail"] = detail
    return res


# ----------------------------------------------------------------------------- whole run

def plan(tables: dict) -> tuple[list, list]:
    """(pairs to compute, pairs with too few common proofs) over every corpus and judge pair."""
    todo, few = [], []
    for corpus, tab in tables.items():
        present = [j for j in JUDGES if (tab[COL[j]] != "").any()]
        for i, a in enumerate(present):
            for b in present[i + 1:]:
                p = common_set(tab, corpus, a, b)
                (todo if p.n >= MIN_COMMON else few).append(p)
    return todo, few


def _fmt(x, d=2):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _ci(r, k, d=2):
    lo, hi = r[k + "_ci"]
    return f"{_fmt(r[k], d)} [{_fmt(lo, d)}, {_fmt(hi, d)}]"


def _pair_name(r) -> str:
    return f"{r['judge_a']} vs {r['judge_b']}"


def _names(codes) -> str:
    from . import msc
    return ", ".join(f"{c} {msc.short_title(c, with_code=False)}" for c in codes)


def _side_of(detail, side: str) -> list:
    """Areas of the cluster that holds 28 (measure and integration), or of the second cluster when 28 is not
    in the shared core."""
    part = detail.get(f"part_{side}")
    if part is None:
        return []
    sh = detail["shared_core"]
    ref = part[sh.index("28")] if "28" in sh else 1
    return [a for a, c in zip(sh, part) if c == ref]


def render(S: dict, rows: list, few: list) -> str:
    L = ["# Judge stability of the area transition structure (paired, common proofs and steps)", ""]
    L.append(f"Existing labels only, no API call. Command: `{S['command']}`. Run time {S['seconds']} s. "
             f"{S['n_boot']} paired bootstrap resamples of proofs ({S['n_boot_cluster']} for the two-cluster "
             f"partitions); 95% intervals: percentile for the Jaccard overlap, the top-destination agreement and the "
             f"ARI, bias-corrected percentile (the 2.5% and 97.5% quantiles shifted by the bootstrap's mean bias, "
             f"clipped to the metric's range) for the rest; split-half columns give the median and the 2.5% and "
             f"97.5% quantiles over {S['n_split']} random half splits.")
    L.append("")
    L.append("Every comparison uses one *common set* per judge pair: proofs of 8 or more tactics, the steps both "
             "judges labelled, and the proofs with 2 or more such steps (*steps*). For Haiku or Sonnet against "
             "the Claude consensus the step-matched set makes the two identical by construction (the consensus "
             "is the steps where Haiku and Sonnet agree), so those pairs are *proofs*-matched: same proofs, each "
             "judge on its own labelled steps. Terms: *area* = two-digit Mathematics Subject Classification "
             "(MSC 2020) code; *switch* = consecutive labelled steps in different areas; *potential* (phi) = "
             "Hodge potential, high for areas proofs move into; *shared core* = areas with 0.5% or more of the "
             "labelled steps under both judges; *ARI* = adjusted Rand index (1 = same partition, 0 = chance); "
             "*JSD* = Jensen-Shannon divergence in bits between the two judges' switch-matrix rows (rows with 20+ "
             "switches out under both, weighted by their switches); *split-half* = the same JSD between two random "
             "halves of the common proofs under one judge (half the data per side, so about twice the full-set "
             "sampling divergence); *prevalence* = share of proofs with at least one switch.")
    L.append("")
    L.append("## 0. Summary over the computed pairs")
    L.append("")
    L.append("Claude pairs = Haiku, Sonnet and the consensus among themselves; NVIDIA pairs = every pair with Nemotron, "
             "StepFun or GLM. 'Above 0' counts pairs whose whole interval lies above 0; 'JSD above split-half' counts "
             "pairs whose JSD interval lies above the larger of the two split-half medians.")
    L.append("")
    L.append("| corpus | pairs | median Spearman phi (pairs with phi) | Spearman phi above 0 | median Spearman destinations "
             "| destinations above 0 | median ARI | ARI above 0 | median top-10 Jaccard | JSD above split-half |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for corpus in CORPORA:
        for fam in ("Claude", "NVIDIA"):
            rs = [r for r in rows if r["corpus"] == corpus and (fam == "NVIDIA") == bool(
                {r["judge_a"], r["judge_b"]} & {"Nemotron", "StepFun", "GLM"})]
            if not rs:
                continue

            def med(k):
                v = [r[k] for r in rs if r[k] is not None and np.isfinite(r[k])]
                return (f"{np.median(v):.2f} ({len(v)})" if v else "n/a"), v

            def above(k):
                v = [r for r in rs if r[k] is not None and r[k + "_ci"][0] is not None and np.isfinite(r[k + "_ci"][0])]
                return f"{sum(r[k + '_ci'][0] > 0 for r in v)} of {len(v)}"

            jv = [r for r in rs if r["jsd"] is not None and r["jsd_ci"][0] is not None]
            jab = sum(r["jsd_ci"][0] > max(r["jsd_split_half_a"], r["jsd_split_half_b"]) for r in jv)
            L.append(f"| {CORPUS_NAME[corpus]} | {fam}: {len(rs)} | {med('phi_spearman')[0]} | {above('phi_spearman')} | "
                     f"{med('dest_spearman')[0]} | {above('dest_spearman')} | {med('ari_k2')[0]} | {above('ari_k2')} | "
                     f"{med('top10_jaccard')[0]} | {jab} of {len(jv)} |")
    L.append("")
    L.append("## 1. Headline metrics per pair")
    L.append("")
    L.append("| corpus | pair | set | proofs | shared core | Pearson phi | Spearman phi | Spearman destinations | "
             "top-10 Jaccard | same top destination | ARI, 2 clusters |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        L.append(f"| {CORPUS_NAME[r['corpus']]} | {_pair_name(r)} | {r['mode']} | {r['proofs']:,} | "
                 f"{r['shared_core']} ({r['phi_areas']} with phi) | {_ci(r, 'phi_pearson')} | {_ci(r, 'phi_spearman')} | "
                 f"{_ci(r, 'dest_spearman')} | {_ci(r, 'top10_jaccard')} | {_ci(r, 'top_dest_agree')} | "
                 f"{_ci(r, 'ari_k2')} |")
    L.append("")
    L.append("## 2. Matrix similarity, coverage and prevalence")
    L.append("")
    L.append("| corpus | pair | source rows | JSD between judges | split-half, judge 1 | split-half, judge 2 | coverage 1 | coverage 2 | "
             "prevalence 1 | prevalence 2 | difference (2 - 1) | switch share of moves 1 | 2 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        L.append(f"| {CORPUS_NAME[r['corpus']]} | {_pair_name(r)} | {r['source_rows']} | {_ci(r, 'jsd', 3)} | {_ci(r, 'jsd_split_half_a', 3)} | "
                 f"{_ci(r, 'jsd_split_half_b', 3)} | {r['coverage_a']:.1%} | {r['coverage_b']:.1%} | "
                 f"{_ci(r, 'prevalence_a', 3)} | {_ci(r, 'prevalence_b', 3)} | {_ci(r, 'prevalence_diff', 3)} | "
                 f"{_ci(r, 'switch_share_a', 3)} | {_ci(r, 'switch_share_b', 3)} |")
    L.append("")
    L.append("Source rows = areas with 20 or more switches out under both judges (the rows the JSD averages over). "
             "Coverage = the judge's steps in the common set over all steps it labelled in that corpus's proofs of 8 "
             "or more tactics.")
    L.append("")
    L.append("## 3. Structure under each judge on the common set (point estimates)")
    L.append("")
    for r in rows:
        d = r["detail"]
        L.append(f"**{CORPUS_NAME[r['corpus']]}, {_pair_name(r)}** ({r['proofs']:,} proofs).")
        for side, j in (("a", r["judge_a"]), ("b", r["judge_b"])):
            parts = [f"hubs (largest switch share) {', '.join(d[f'hubs_{side}'])}"]
            if d.get(f"phi_{side}"):
                ph = [(a, v) for a, v in zip(d["shared_core"], d[f"phi_{side}"]) if v is not None]
                ph.sort(key=lambda t: -t[1])
                if len(ph) >= 6:
                    parts.append(f"highest potential {', '.join(a for a, _ in ph[:3])}; "
                                 f"lowest {', '.join(a for a, _ in ph[-3:])}")
                elif ph:
                    parts.append(f"potential on {len(ph)} areas only, high to low {', '.join(a for a, _ in ph)}")
            side_areas = _side_of(d, side)
            if side_areas:
                parts.append(f"cluster with 28: {', '.join(side_areas)}")
            L.append(f"- {j}: " + "; ".join(parts))
        L.append("")
    L.append("## 4. Pairs not computed")
    L.append("")
    L.append(f"Fewer than {MIN_COMMON} common proofs of 8 or more tactics:")
    L.append("")
    for p in few:
        L.append(f"- {CORPUS_NAME[p.corpus]}, {p.a} vs {p.b}: {p.n} common proofs "
                 f"({p.a}: {p.proofs_a}, {p.b}: {p.proofs_b} proofs of 8+ tactics with 2+ labelled steps)")
    L.append("")
    rh = S["rh_inventory"]
    L.append("Riemann hypothesis project: proofs with 2 or more labelled steps per judge: "
             + ", ".join(f"{k} {v:,}" for k, v in rh.items())
             + ". With one judge only, no pair can be formed.")
    L.append("")
    L.append("Missing data: " + S["missing"])
    L.append("")
    return "\n".join(L)


def draw(rows: list, figstem: Path, preview: Path | None = None) -> list:
    import matplotlib.pyplot as plt

    from . import style

    by = {(r["corpus"], r["judge_a"], r["judge_b"]): r for r in rows}
    main = [by[k] for k in MAIN_PAIRS if k in by]
    # B and C: Haiku vs Sonnet and every pair with the consensus, grouped by corpus
    jshort = {"Claude consensus": "consensus", "Haiku": "Haiku", "Sonnet": "Sonnet", "Nemotron": "Nemotron",
              "StepFun": "StepFun", "GLM": "GLM"}
    short = {"mathlib": "Mathlib", "human projects": "Human-written", "AI projects": "AI-written"}
    ylab, ypos, sel = [], [], []
    y = 0
    for corpus in CORPORA:
        rs = [r for r in rows if r["corpus"] == corpus and ("Claude consensus" in (r["judge_a"], r["judge_b"])
                                                           or (r["judge_a"], r["judge_b"]) == ("Haiku", "Sonnet"))]
        rs.sort(key=lambda r: (r["mode"] != "proofs", r["judge_a"] != "Claude consensus", JUDGES.index(r["judge_b"])))
        if not rs:
            continue
        ylab.append(short[corpus]), ypos.append(-y)
        y += 1
        for r in rs:
            sel.append(r)
            ylab.append(f"{jshort[r['judge_a']]} vs {jshort[r['judge_b']]}"), ypos.append(-y)
            y += 1
    yy = np.array([p for p, lab in zip(ypos, ylab) if lab not in short.values()], float)
    with style.context():
        fig = plt.figure(figsize=(style.TEXT_WIDTH, 0.9 + 0.165 * y), layout="constrained")
        gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.2, 0.75])
        axA = fig.add_subplot(gs[0])
        axB = fig.add_subplot(gs[1])
        axC = fig.add_subplot(gs[2], sharey=axB)
        roles = ["result", "baseline", "control"]
        lim = 0.0
        for k, r in enumerate(main):
            d = r["detail"]
            x = np.array([np.nan if v is None else v for v in d.get("phi_a", [])], float)
            yv = np.array([np.nan if v is None else v for v in d.get("phi_b", [])], float)
            ok = np.isfinite(x) & np.isfinite(yv)
            col, mk = style.ROLE[roles[k]]
            axA.scatter(x[ok], yv[ok], s=14, color=col, marker=mk, alpha=0.85, lw=0,
                        label=f"{short[r['corpus']]}: {jshort[r['judge_a']]} (x)\nvs {jshort[r['judge_b']]} (y)")
            if ok.any():
                lim = max(lim, np.abs(x[ok]).max(), np.abs(yv[ok]).max())
        lim = lim * 1.1 if lim > 0 else 1
        axA.plot([-lim, lim], [-lim, lim], **style.REFERENCE_LINE)
        axA.set_xlim(-lim, lim)
        axA.set_ylim(-lim, lim)
        axA.set_aspect("equal")
        axA.set_xlabel("potential, judge 1")
        axA.set_ylabel("potential, judge 2")
        axA.legend(loc="upper left", bbox_to_anchor=(-0.25, -0.3), frameon=False, handletextpad=0.2,
                   borderaxespad=0, labelspacing=0.6)
        for off, key, role, name in ((0.17, "phi_spearman", "result", "Spearman, potentials"),
                                     (-0.17, "ari_k2", "baseline", "ARI, two clusters")):
            col, mk = style.ROLE[role]
            v = np.array([r[key] for r in sel], float)
            lo = np.array([r[key + "_ci"][0] for r in sel], float)
            hi = np.array([r[key + "_ci"][1] for r in sel], float)
            axB.errorbar(v, yy + off, xerr=[np.clip(v - lo, 0, None), np.clip(hi - v, 0, None)], fmt=mk, color=col,
                         ms=3.5, lw=0.8, capsize=0, label=name)
        axB.axvline(0, **style.REFERENCE_LINE)
        axB.set_yticks(ypos)
        axB.set_yticklabels(ylab)
        for t in axB.get_yticklabels():
            if t.get_text() in short.values():
                t.set_fontweight("bold")
        axB.tick_params(axis="y", length=0)
        axB.set_xlim(-1.05, 1.05)
        axB.set_ylim(min(ypos) - 0.6, 0.6)
        axB.set_xlabel("agreement")
        axB.legend(loc="lower left", frameon=False, bbox_to_anchor=(0, 1.0), borderaxespad=0)
        col, mk = style.ROLE["result"]
        v = np.array([r["jsd"] for r in sel], float)
        lo = np.array([r["jsd_ci"][0] for r in sel], float)
        hi = np.array([r["jsd_ci"][1] for r in sel], float)
        axC.errorbar(v, yy + 0.17, xerr=[np.clip(v - lo, 0, None), np.clip(hi - v, 0, None)], fmt=mk, color=col,
                     ms=3.5, lw=0.8, capsize=0, label="two judges")
        c2, m2 = style.ROLE["control"]
        h = np.array([0.5 * (r["jsd_split_half_a"] + r["jsd_split_half_b"]) for r in sel], float)
        axC.plot(h, yy - 0.17, ls="none", marker=m2, mfc="none", mec=c2, ms=3.5, label="split halves")
        axC.set_xlabel("JSD (bits)")
        axC.set_xlim(left=0)
        axC.tick_params(axis="y", length=0, labelleft=False)
        axC.legend(loc="lower left", frameon=False, bbox_to_anchor=(0, 1.0), borderaxespad=0)
        style.panel_labels([axA, axB, axC], xs=[-0.32, -0.12, -0.12], y=1.02)
        out = style.save(fig, figstem)
        if preview is not None:
            style.check(fig, preview / figstem.name)
        plt.close(fig)
    return out


def run(mathlib_labels: str, mathlib_steps: str, mathlib_nim: str | None, cases_root: str, nim_root: str, out: str,
        figure: str | None, n_boot: int = 1000, n_boot_cluster: int = 200, n_split: int = 200, seed: int = 0,
        command: str = "", log=print) -> dict:
    t0 = time.time()
    outp = Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    mathlib = {"labels": mathlib_labels, "steps": mathlib_steps, "nim": mathlib_nim}
    log("loading labels")
    tables = build_tables(mathlib, cases_root, nim_root, log)
    todo, few = plan(tables)
    log(f"{len(todo)} pairs to compute, {len(few)} with too few common proofs")
    rows = []
    for p in todo:
        r = pair_stats(p, n_boot=n_boot, n_boot_cluster=n_boot_cluster, n_split=n_split, seed=seed)
        log(f"  {p.corpus}: {p.a} vs {p.b} ({p.mode}, {p.n} proofs): Spearman phi {_fmt(r['phi_spearman'])}, "
            f"ARI {_fmt(r['ari_k2'])}, JSD {_fmt(r['jsd'], 3)} (split-half {_fmt(r['jsd_split_half_a'], 3)})")
        rows.append(r)
    rh = rh_inventory(cases_root, nim_root)
    if "mathlib" in tables:
        mt = tables["mathlib"]
        pilot = ", ".join(f"{j} {int(mt[COL[j]].ne('').sum()):,} steps" for j in ("Nemotron", "StepFun", "GLM"))
    else:
        pilot = "none"
    missing = ("NVIDIA-hosted labels of Mathlib exist only for the whole-proof pilot "
               f"({pilot}); "
               "labels of Mathlib in other reading contexts are not used. No NVIDIA-hosted judge labelled PFR. "
               "GLM labelled few steps of the human-written projects. The Riemann hypothesis project has no Claude "
               "labels and, among the NVIDIA-hosted judges, labels from StepFun only.")
    S = {"command": command, "seconds": round(time.time() - t0), "n_boot": n_boot, "n_boot_cluster": n_boot_cluster,
         "n_split": n_split, "seed": seed, "min_common_proofs": MIN_COMMON, "min_tactics": MIN_TACTICS,
         "inputs": {"mathlib_labels": mathlib_labels, "mathlib_steps": mathlib_steps, "mathlib_nim": mathlib_nim,
                    "cases_root": cases_root, "nim_root": nim_root},
         "pairs": rows,
         "too_few": [{"corpus": p.corpus, "judge_a": p.a, "judge_b": p.b, "mode": p.mode, "proofs": p.n,
                      "proofs_a": p.proofs_a, "proofs_b": p.proofs_b} for p in few],
         "rh_inventory": rh, "missing": missing}
    flat = []
    for r in rows:
        f = {k: v for k, v in r.items() if k != "detail" and not k.endswith("_ci")}
        for k, v in r.items():
            if k.endswith("_ci"):
                f[k[:-3] + "_lo"], f[k[:-3] + "_hi"] = v
        flat.append(f)
    for p in few:
        flat.append({"corpus": p.corpus, "judge_a": p.a, "judge_b": p.b, "mode": p.mode, "proofs": p.n,
                     "proofs_a": p.proofs_a, "proofs_b": p.proofs_b, "note": "too few common proofs"})
    pd.DataFrame(flat).to_csv(outp / "pairs.csv", index=False)
    if figure and rows:
        draw(rows, Path(figure), outp / "preview")
    S["seconds"] = round(time.time() - t0)
    (outp / "summary.json").write_text(json.dumps(ts._jsonable(S), indent=1))
    (outp / "REPORT.md").write_text(render(ts._jsonable(S), ts._jsonable(rows), few))
    log(f"done in {S['seconds']} s")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mathlib-labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--mathlib-steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--mathlib-nim", default="data/repro/pilot_judge_nim", help="folder with <judge>/labels.parquet (whole-proof NVIDIA labels)")
    ap.add_argument("--cases-root", default="data/repro/case_labels/results")
    ap.add_argument("--nim-root", default="data/repro/case_labels")
    ap.add_argument("--out", default="results/rebuild/judge_stability")
    ap.add_argument("--figure", default="paper/figures/judge_stability")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--boot-cluster", type=int, default=200)
    ap.add_argument("--splits", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    cmd = "python -m markov_lean.judge_transition_stability " + " ".join(argv if argv is not None else __import__("sys").argv[1:])
    run(a.mathlib_labels, a.mathlib_steps, a.mathlib_nim, a.cases_root, a.nim_root, a.out, a.figure, a.boot,
        a.boot_cluster, a.splits, a.seed, command=cmd)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
