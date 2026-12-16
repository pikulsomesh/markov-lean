"""Premise retrieval recall with transition-aware reranking: do Mathlib's area transitions help rank cited lemmas?

    python -m markov_lean.retrieval_recall --cache /tmp/work/retrieval_cache \\
        --mathlib-labels results/pilot3/judge/labels.parquet --mathlib-steps results/pilot3/judge/sample_steps.parquet \\
        --out results/rebuild/retrieval

No API call, no paid model, CPU only, about ten minutes on four cores.

**Inputs.**  The candidate pool, the evaluation steps and their targets are the inputs of
:mod:`markov_lean.retrieval_check`, read from its cache (``--cache``; ``retrieval_check`` builds it from the LeanDojo
Benchmark 4 tables, the pilot judge labels and ``premise_labels``): 61,540 Mathlib theorems with a tactic proof
(text: full name and statement; area: the MSC 2020 code of the theorem's Mathlib folder, glue folders keeping
their code, ``configs/premise_msc.yaml``), and every judged step whose two Claude judges agree on its area
(consensus) and whose tactic cites at least one of those theorems (cited names resolved exactly or inside the
theorem's own namespaces; the theorem being proved is never a target or a candidate).  The run first checks that
the cache reproduces the committed BM25 recall of ``results/robustness/retrieval_check``.

**Split.**  Mathlib files are hashed into five folds (``retrieval_check.file_fold``), so whole files, and so whole
proofs, sit in one fold.  Fold 0 tunes the one weight of each reranker; folds 1 to 4 are scored.  For a step in
fold f, every transition statistic comes from the consensus-labelled Mathlib proofs of the other four folds (the
labelled sequences of :mod:`markov_lean.transition_structure`), so no statistic sees an evaluation proof.

**Base retrievers.**  BM25 (Okapi best matching 25; the goal text before the tactic as the query, as in
``retrieval_check``) and BM25 + popularity (BM25 divided by the query's top score plus gamma times the premise's
scaled log citation count in the other folds, gamma tuned on fold 0).

**Conditions** (b = the base score divided by the query's top score; a = the step's consensus area; c(d) = the
candidate's folder area; P_f = the move matrix of the training folds, add-one smoothed over the 63 MSC codes):

* ``base``: the base ranking.
* ``area_filter``: only candidates whose area equals a (current-area-only filtering).
* ``transition``: b + lambda * ln P_f[a, c(d)], the log probability that a step in area a is followed by a step in
  the candidate's area (stays included).
* ``destination``: b + lambda * ln f_f[c(d)], with f_f each area's share of next-step areas over all training moves
  (the same for every current area).
* ``random`` (seeds 0 to 4): b + lambda * ln P_f[a, pi_a(c(d))], P_f with each row's areas permuted at random, so
  the score has the same spread as ``transition`` and no information about the area.

A candidate with no folder area gets ln(1/63) in every reranker.  lambda is tuned on fold 0 for ``transition`` and
``destination`` (each base) by mean Recall@10 over all steps (grid 0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5);
``random`` takes the tuned lambda of ``transition``, so it perturbs the base ranking with the same weight and
scrambled areas.  Every reranker is also scored on the evaluation folds at every lambda of the grid (sensitivity).

**Metrics.**  Recall@k: the share of a step's cited premises among the k candidates ranked highest, averaged over
steps (ties in random order, in expectation); k = 10, 50, 100.  Mean reciprocal rank (MRR): the expected 1 /
position of the step's best-ranked cited premise, averaged over steps.  95% percentile intervals from 2,000
bootstrap resamples of proofs; differences against the base are paired.  Splits: all steps, stay steps (the next
step has the same consensus area) and switch steps (a different one).

Research projects are not used: their cited lemmas are project lemmas or Mathlib lemmas of other Mathlib versions,
and the candidate pool here is the LeanDojo Mathlib snapshot; see REPORT.md.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``recall.csv``, ``differences.csv``, ``tuning.csv``,
``lambda_sweep.csv``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import retrieval_check as rc
from . import transition_structure as ts

LAMBDAS = (0.0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5)
KS = (10, 50, 100)
SEEDS = (0, 1, 2, 3, 4)
BASES = ("bm25", "bm25_pop")
BASE_NAMES = {"bm25": "BM25", "bm25_pop": "BM25 + popularity"}
TUNED = ("transition", "destination")
RERANKERS = TUNED + tuple(f"random{s}" for s in SEEDS)
COND_NAMES = {"base": "base retrieval", "area_filter": "current-area filter", "transition": "transition-aware rerank",
              "destination": "destination-frequency rerank", "random": "random rerank (5 seeds)"}
METRICS = tuple(f"R@{k}" for k in KS) + ("MRR",)


# ----------------------------------------------------------------------------- transition statistics by fold

def mathlib_sequences(labels: str, steps: str) -> tuple[list, np.ndarray]:
    """Consensus-labelled sequences of the Mathlib pilot (``transition_structure`` rules) and each proof's fold."""
    from . import projects_compare as pc

    d = pc.load_project("mathlib", Path("."), {"labels": labels, "steps": steps})
    st = pc.prepare(d["steps"], d["labels"])
    s = st[st["consensus"] != ""]
    g = s.groupby("proof_id", sort=True)["consensus"].apply(list)
    g = g[g.map(len) >= 2]
    fp = pd.read_parquet(steps, columns=["proof_id", "file_path"]).astype({"proof_id": str})
    fp = fp.drop_duplicates("proof_id").set_index("proof_id")["file_path"]
    folds = np.array([rc.file_fold(fp.get(p, "")) for p in g.index])
    return [list(x) for x in g], folds


def fold_counts(seqs: list, folds: np.ndarray, areas: list[str]) -> np.ndarray:
    """Move counts per fold: FOLDS x K x K."""
    K = len(areas)
    T = ts.counts(ts.encode(seqs, areas), K).trans
    out = np.zeros((rc.FOLDS, K, K))
    for f in range(rc.FOLDS):
        out[f] = np.asarray(T[folds == f].sum(0)).reshape(K, K)
    return out


def log_tables(N_train: np.ndarray, seeds=SEEDS, alpha: float = 1.0) -> dict:
    """ln P (K x K), ln f (K) broadcast to K x K, and the row-permuted ln P for each seed."""
    K = len(N_train)
    P = (N_train + alpha) / (N_train + alpha).sum(1, keepdims=True)
    f = N_train.sum(0) + alpha
    f = f / f.sum()
    out = {"transition": np.log(P), "destination": np.tile(np.log(f), (K, 1))}
    for s in seeds:
        rng = np.random.default_rng(1000 + s)
        Pr = np.stack([P[a, rng.permutation(K)] for a in range(K)])
        out[f"random{s}"] = np.log(Pr)
    return out


# ----------------------------------------------------------------------------- scoring one batch

class Batch:
    def __init__(self, S: np.ndarray, ev: pd.DataFrame, corpus: pd.DataFrame, prior: np.ndarray, gamma: float,
                 tables: dict):
        """``tables``: fold -> log tables (training folds exclude that fold)."""
        self.Sn = rc.row_normalise(S)
        self.base = {"bm25": S, "bm25_pop": self.Sn + gamma * prior[ev["fold"].to_numpy()]}
        self.norm = {"bm25": self.Sn, "bm25_pop": self.base["bm25_pop"]}
        self.doc_area = corpus["area"].to_numpy()
        self.goal = ev["goal"].to_numpy()
        self.fold = ev["fold"].to_numpy()
        self.tables = tables
        self.K = len(next(iter(tables.values()))["transition"])
        self._prior_cache: dict = {}

    def prior_scores(self, name: str) -> np.ndarray:
        """rows x docs: the reranker's log value for each candidate (ln(1/K) for candidates with no area)."""
        if name not in self._prior_cache:
            out = np.full((len(self.goal), len(self.doc_area)), np.log(1.0 / self.K), np.float32)
            has = self.doc_area >= 0
            for f in np.unique(self.fold):
                r = np.flatnonzero(self.fold == f)
                L = self.tables[int(f)][name]
                out[np.ix_(r, np.flatnonzero(has))] = L[self.goal[r]][:, self.doc_area[has]]
            self._prior_cache[name] = out
        return self._prior_cache[name]

    def scores(self, base: str, cond: str, lam: float = 0.0) -> tuple[np.ndarray, np.ndarray | None]:
        if cond == "base":
            return self.base[base], None
        if cond == "area_filter":
            return self.base[base], rc.area_mask(self.doc_area, self.goal[:, None])
        return self.norm[base] + np.float32(lam) * self.prior_scores(cond), None


def stats(batch: Batch, rows: np.ndarray, docs: np.ndarray, base: str, cond: str, lam: float) -> np.ndarray:
    """Per target: expected hits at KS and expected reciprocal rank (targets x 4)."""
    sc, allowed = batch.scores(base, cond, lam)
    p, rr = rc.rank_stats(sc[rows], docs, None if allowed is None else allowed[rows], KS)
    return np.column_stack([p, rr]).astype(np.float32)


def per_step(T: np.ndarray, row: np.ndarray, n: int) -> np.ndarray:
    """Targets x (4 per condition) -> steps x (4 per condition): the recall columns averaged over the step's
    targets, the reciprocal rank column the maximum (the best-ranked cited premise)."""
    R = rc.step_recall(T, row, n)
    rr = np.arange(T.shape[1]) % 4 == 3
    R[:, rr] = rc.step_max(T[:, rr], row, n)
    return R


def run_split(bm: rc.BM25, ev: pd.DataFrame, tg: pd.DataFrame, corpus: pd.DataFrame, prior: np.ndarray, gamma: float,
              tables: dict, combos: list[tuple[str, str, float]], batch: int, say=print) -> np.ndarray:
    """Steps x (len(combos) * 4) per-step metrics."""
    out = np.zeros((len(tg), len(combos) * 4), np.float32)
    t0 = time.time()
    for bi, (lo, hi, rows, docs, tix) in enumerate(rc.batches(ev, tg, batch)):
        b = Batch(rc.score_batch(bm, ev, lo, hi), ev.iloc[lo:hi], corpus, prior, gamma, tables)
        for ci, (base, cond, lam) in enumerate(combos):
            out[tix, ci * 4:(ci + 1) * 4] = stats(b, rows, docs, base, cond, lam)
        if bi % 10 == 0:
            say(f"  {hi}/{len(ev)} steps, {time.time() - t0:.0f} s")
    return per_step(out, tg["row"].to_numpy(), len(ev))


def _sub(ev: pd.DataFrame, tg: pd.DataFrame, keep: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    idx = np.flatnonzero(keep)
    e = ev.iloc[idx].reset_index(drop=True)
    remap = pd.Series(np.arange(len(idx)), index=idx)
    t = tg[tg["row"].isin(idx)].assign(row=lambda d: remap[d["row"]].to_numpy()).reset_index(drop=True)
    return e, t


# ----------------------------------------------------------------------------- bootstrap

def boot_table(e: pd.DataFrame, R: np.ndarray, combos: list, n_boot: int, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    proofs = {p: i for i, p in enumerate(dict.fromkeys(e["proof_id"]))}
    pidx = e["proof_id"].map(proofs).to_numpy()
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(proofs), np.full(len(proofs), 1 / len(proofs)), size=n_boot).astype(np.float32)
    subsets = {"all": np.ones(len(e), bool), "stay": (e["move"] == 1).to_numpy(), "switch": (e["move"] == 2).to_numpy()}

    def mean_boot(v: np.ndarray, m: np.ndarray):
        num = np.bincount(pidx[m], weights=v[m], minlength=len(proofs)).astype(np.float32)
        den = np.bincount(pidx[m], minlength=len(proofs)).astype(np.float32)
        return float(num.sum() / den.sum()), (W @ num) / np.maximum(W @ den, 1e-9)

    rows, drows = [], []
    base_ix = {c[0]: i for i, c in enumerate(combos) if c[1] == "base"}
    cache = {}
    for ci, (b, c, lam) in enumerate(combos):
        for s, m in subsets.items():
            for j, met in enumerate(METRICS):
                est, bs = mean_boot(R[:, ci * 4 + j], m)
                cache[(ci, s, j)] = (est, bs)
                lo, hi = rc_q(bs)
                rows.append({"base": b, "condition": c, "lambda": lam, "steps": s, "n_steps": int(m.sum()),
                             "n_proofs": int(len(np.unique(pidx[m]))), "metric": met, "est": est, "lo": lo, "hi": hi})
    for ci, (b, c, lam) in enumerate(combos):
        if c == "base" or b not in base_ix:
            continue
        for s in subsets:
            for j, met in enumerate(METRICS):
                e1, b1 = cache[(ci, s, j)]
                e0, b0 = cache[(base_ix[b], s, j)]
                lo, hi = rc_q(b1 - b0)
                drows.append({"base": b, "condition": c, "lambda": lam, "steps": s, "metric": met, "est": e1 - e0,
                              "lo": lo, "hi": hi})
    return pd.DataFrame(rows), pd.DataFrame(drows)


def rc_q(x) -> tuple[float, float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return (float(np.quantile(x, 0.025)), float(np.quantile(x, 0.975))) if len(x) else (np.nan, np.nan)


# ----------------------------------------------------------------------------- the run

def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def run(cache: str, labels: str, steps: str, out: str, *, n_boot: int = 2000, seed: int = 0, batch: int = 128,
        committed: str = "results/robustness/retrieval_check/recall.csv", limit_proofs: int = 0, command: str = "",
        say=print) -> dict:
    t0 = time.time()
    cp, outp = Path(cache), Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    corpus = pd.read_parquet(cp / "corpus.parquet")
    ev = pd.read_parquet(cp / "steps.parquet")
    tg = pd.read_parquet(cp / "targets.parquet")
    prior = rc.popularity_prior(np.load(cp / "popularity.npy"))
    if limit_proofs:
        keep_p = set(ev.groupby("fold")["proof_id"].apply(lambda x: list(dict.fromkeys(x))[:limit_proofs]).sum())
        ev, tg = _sub(ev, tg, ev["proof_id"].isin(keep_p).to_numpy())
    from .msc import CODES

    areas = list(CODES)
    seqs, folds = mathlib_sequences(labels, steps)
    NF = fold_counts(seqs, folds, areas)
    tables = {f: log_tables(NF.sum(0) - NF[f]) for f in range(rc.FOLDS)}
    say(f"retrieval-recall: {len(corpus)} candidates, {len(ev)} steps, {len(tg)} targets; "
        f"{len(seqs)} labelled Mathlib proofs for transitions")
    say("retrieval-recall: BM25 index")
    bm = rc.BM25().fit(corpus["text"].tolist())

    # tuning on fold 0: gamma for the popularity base, then lambda for every reranker, base and seed
    et, tt = _sub(ev, tg, (ev["fold"] == rc.TUNE_FOLD).to_numpy())
    say(f"retrieval-recall: tuning gamma on fold 0 ({len(et)} steps)")
    gcombos = [("bm25_pop", "base", 0.0)]
    best_g, gtab = None, []
    for gm in rc.GAMMAS:
        Rg = run_split(bm, et, tt, corpus, prior, gm, tables, gcombos, batch, say=lambda m: None)
        r10 = float(np.nanmean(Rg[:, 0]))
        gtab.append({"base": "bm25_pop", "condition": "base", "gamma": gm, "lambda": np.nan, "R@10_fold0": r10})
        if best_g is None or r10 > best_g[1]:
            best_g = (gm, r10)
    gamma = best_g[0]
    say(f"retrieval-recall: gamma = {gamma}; tuning lambda")
    lcombos = [(b, c, lam) for b in BASES for c in TUNED for lam in LAMBDAS]
    Rt = run_split(bm, et, tt, corpus, prior, gamma, tables, lcombos, batch, say=say)
    ltab, best = [], {}
    for ci, (b, c, lam) in enumerate(lcombos):
        r10 = float(np.nanmean(Rt[:, ci * 4]))
        ltab.append({"base": b, "condition": c, "gamma": gamma if b == "bm25_pop" else np.nan, "lambda": lam,
                     "R@10_fold0": r10})
        if (b, c) not in best or r10 > best[(b, c)][1]:
            best[(b, c)] = (lam, r10)
    for b in BASES:  # the random control takes the transition reranker's weight: same strength, scrambled areas
        for s in SEEDS:
            best[(b, f"random{s}")] = best[(b, "transition")]
    tuning = pd.DataFrame(gtab + ltab)
    tuning.to_csv(outp / "tuning.csv", index=False)

    # evaluation folds 1-4: every reranker at every lambda (the tuned ones are read off this grid)
    ee, te = _sub(ev, tg, (ev["fold"] != rc.TUNE_FOLD).to_numpy())
    grid = []
    for b in BASES:
        grid += [(b, "base", 0.0), (b, "area_filter", 0.0)]
        grid += [(b, c, lam) for c in RERANKERS for lam in LAMBDAS[1:]]
    say(f"retrieval-recall: evaluating {len(ee)} steps on folds 1-4 ({len(grid)} conditions)")
    RG = run_split(bm, ee, te, corpus, prior, gamma, tables, grid, batch, say=say)

    def col(b: str, c: str, lam: float) -> np.ndarray:
        if c not in ("base", "area_filter") and lam == 0.0:
            c, lam = "base", 0.0
        if c == "random":
            return np.mean([col(b, f"random{s}", lam) for s in SEEDS], 0)
        i = grid.index((b, c, lam))
        return RG[:, i * 4:(i + 1) * 4]

    main_c = []
    for b in BASES:
        main_c += [(b, "base", 0.0), (b, "area_filter", 0.0)]
        main_c += [(b, c, best[(b, c)][0]) for c in TUNED]
        main_c += [(b, "random", best[(b, "transition")][0])]
        main_c += [(b, f"random{s}", best[(b, f"random{s}")][0]) for s in SEEDS]
    rec, dif = boot_table(ee, np.column_stack([col(*c) for c in main_c]), main_c, n_boot, seed)
    sweep_c = []
    for b in BASES:
        sweep_c += [(b, "base", 0.0)] + [(b, c, lam) for c in ("transition", "destination", "random")
                                        for lam in LAMBDAS[1:]]
    sw_rec, _ = boot_table(ee, np.column_stack([col(*c) for c in sweep_c]), sweep_c, max(200, n_boot // 10), seed)
    sw_rec = sw_rec[sw_rec["condition"] != "base"]
    # transition minus destination and transition minus random, paired
    extra = []
    for b in BASES:
        lt = best[(b, "transition")][0]
        for other, lo_ in (("destination", best[(b, "destination")][0]), ("random", lt)):
            _, d2 = boot_table(ee, np.column_stack([col(b, other, lo_), col(b, "transition", lt)]),
                               [(b, "base", 0.0), (b, f"transition minus {other}", 0.0)], n_boot, seed)
            extra.append(d2)
    dif = pd.concat([dif] + extra, ignore_index=True)
    rec.to_csv(outp / "recall.csv", index=False)
    dif.to_csv(outp / "differences.csv", index=False)
    sw_rec.to_csv(outp / "lambda_sweep.csv", index=False)

    # check against the committed retrieval_check numbers
    check = {}
    cp_csv = Path(committed)
    if cp_csv.exists():
        c = pd.read_csv(cp_csv)
        for cond_old, cond_new in (("none", "base"), ("area", "area_filter")):
            for k in KS[:1] + (100,):
                old = c[(c["retriever"] == "bm25") & (c["condition"] == cond_old) & (c["steps"] == "all")
                        & (c["k"].astype(str) == str(k))]
                new = rec[(rec["base"] == "bm25") & (rec["condition"] == cond_new) & (rec["steps"] == "all")
                          & (rec["metric"] == f"R@{k}")]
                if len(old) and len(new):
                    check[f"bm25 {cond_new} R@{k}"] = {"committed": float(old["est"].iloc[0]),
                                                      "recomputed": float(new["est"].iloc[0])}
    summary = {"command": command, "seconds": round(time.time() - t0), "n_boot": n_boot, "seed": seed,
               "cache": str(cp), "cache_sha256_16": {f: _sha(cp / f) for f in ("corpus.parquet", "steps.parquet",
                                                                               "targets.parquet", "popularity.npy")},
               "candidates": int(len(corpus)), "candidates_with_area": int((corpus["area"] >= 0).sum()),
               "eval_steps": int(len(ee)), "eval_proofs": int(ee["proof_id"].nunique()), "eval_targets": int(len(te)),
               "eval_stay_steps": int((ee["move"] == 1).sum()), "eval_switch_steps": int((ee["move"] == 2).sum()),
               "tune_steps": int(len(et)), "mathlib_proofs_for_transitions": len(seqs),
               "mathlib_proofs_by_fold": np.bincount(folds, minlength=rc.FOLDS).tolist(),
               "gamma": gamma, "lambda": {f"{b}:{c}": best[(b, c)][0] for b, c in best},
               "reproduces_retrieval_check": check,
               "n_boot_sweep": max(200, n_boot // 10),
               "recall": _nest(rec), "differences": _nest(dif)}
    (outp / "summary.json").write_text(json.dumps(ts._jsonable(summary), indent=1))
    (outp / "REPORT.md").write_text(render(summary, rec, dif, tuning, sw_rec))
    say(f"retrieval-recall: wrote {outp}, {time.time() - t0:.0f} s")
    return summary


def _nest(df: pd.DataFrame) -> dict:
    out: dict = {}
    for r in df.itertuples(index=False):
        out.setdefault(r.base, {}).setdefault(r.condition, {}).setdefault(r.steps, {})[r.metric] = \
            {"est": r.est, "lo": r.lo, "hi": r.hi, "lambda": r[df.columns.get_loc("lambda")]}
    return out


# ----------------------------------------------------------------------------- report

def _p(x: dict | None, signed: bool = False, mrr: bool = False) -> str:
    if not x or not np.isfinite(x.get("est", np.nan)):
        return "n/a"
    if mrr:
        s = "+" if signed else ""
        return f"{x['est']:{s}.3f} [{x['lo']:{s}.3f}, {x['hi']:{s}.3f}]"
    s = "+" if signed else ""
    return f"{100 * x['est']:{s}.1f} [{100 * x['lo']:{s}.1f}, {100 * x['hi']:{s}.1f}]"


def _g(df: pd.DataFrame, **kw) -> dict | None:
    m = np.ones(len(df), bool)
    for k, v in kw.items():
        m &= (df[k] == v).to_numpy()
    if not m.any():
        return None
    r = df[m].iloc[0]
    return {"est": r["est"], "lo": r["lo"], "hi": r["hi"]}


def render(S: dict, rec: pd.DataFrame, dif: pd.DataFrame, tuning: pd.DataFrame, sweep: pd.DataFrame) -> str:
    conds = ("base", "area_filter", "transition", "destination", "random")
    L = ["# Premise retrieval recall with transition-aware reranking", "",
         f"Existing data only, no API call. Command: `{S['command']}`. {S['n_boot']} bootstrap resamples of proofs, "
         f"95% percentile intervals; differences paired. Run time {S['seconds']} s.", "",
         "Terms. BM25 (Okapi best matching 25) ranks candidate lemmas by the goal's words; BM25 + popularity adds gamma "
         "times the lemma's log citation count in the training folds. Recall@k is the share of a step's cited lemmas "
         "among the k ranked highest, averaged over steps; MRR (mean reciprocal rank) is the mean over steps of one "
         "over the rank of the best-ranked cited lemma. An area is a two-digit MSC 2020 (Mathematics Subject "
         "Classification) code: the step's is the Claude judges' consensus, a lemma's that of its Mathlib folder. "
         "Each reranker adds lambda ln w(a, c) to the base score, with the BM25 part divided by the query's top BM25 score: transition-aware "
         "w = P[a, c] (Mathlib moves, stays included, add-one smoothing, other folds only); destination frequency "
         "w = share of arrivals in c; random w = a row-permuted P with the transition-aware lambda; candidates with "
         "no area get w = 1/63. The current-area filter keeps only candidates in the step's area.", "",
         "## Plain-language summary", ""]
    for b in BASES:
        g = lambda c, met, st="all": _g(rec, base=b, condition=c, steps=st, metric=met)  # noqa: E731
        d = lambda c, met, st="all": _g(dif, base=b, condition=c, steps=st, metric=met)  # noqa: E731
        lt, ld = S["lambda"][f"{b}:transition"], S["lambda"][f"{b}:destination"]
        L.append(f"* **{BASE_NAMES[b]}.** Recall@10 {_p(g('base', 'R@10'))}%. Current-area filter: change "
                 f"{_p(d('area_filter', 'R@10'), True)} points. Transition-aware rerank (lambda = {lt:g}): "
                 f"{_p(d('transition', 'R@10'), True)} points at 10, {_p(d('transition', 'R@100'), True)} at 100, MRR "
                 f"{_p(d('transition', 'MRR'), True, True)}. Destination-frequency rerank (lambda = {ld:g}): "
                 f"{_p(d('destination', 'R@10'), True)} points at 10. Random rerank (mean of 5 seeds): "
                 f"{_p(d('random', 'R@10'), True)} points at 10. Transition minus destination: "
                 f"{_p(d('transition minus destination', 'R@10'), True)}; transition minus random: "
                 f"{_p(d('transition minus random', 'R@10'), True)}.")
        L.append(f"  On switch steps (the next step changes area), transition-aware minus base: "
                 f"{_p(d('transition', 'R@10', 'switch'), True)} points at 10; current-area filter "
                 f"{_p(d('area_filter', 'R@10', 'switch'), True)}.")
    chk = S["reproduces_retrieval_check"]
    L += ["", "## Data", "",
          f"* Candidate pool: {S['candidates']:,} Mathlib theorems with a tactic proof in LeanDojo Benchmark 4 "
          f"({S['candidates_with_area']:,} with a folder area). Text: full name and statement.",
          f"* Evaluation: {S['eval_steps']:,} steps of {S['eval_proofs']:,} proofs in folds 1 to 4, "
          f"{S['eval_targets']:,} cited premises ({S['eval_stay_steps']:,} stay steps, {S['eval_switch_steps']:,} "
          f"switch steps; the rest have no consensus area on the next step and count only in 'all'). Tuning: "
          f"{S['tune_steps']:,} steps of fold 0. The stay and switch split uses the next step's label, which a prover "
          "does not have, so it describes where reranking helps; it is not a condition a prover could select on. As "
          "in `retrieval_check`, the step's area is the consensus of judges that read the tactic text, which can name "
          "the cited lemmas.",
          f"* Transition statistics: {S['mathlib_proofs_for_transitions']:,} consensus-labelled Mathlib proofs "
          f"(per fold {', '.join(f'{x:,}' for x in S['mathlib_proofs_by_fold'])}); a step in fold f uses the four "
          "other folds only.",
          f"* Inputs are the `retrieval_check` cache `{S['cache']}` (SHA-256 prefixes in summary.json). Check against "
          "the committed `results/robustness/retrieval_check/recall.csv`: "
          + "; ".join(f"{k} committed {100 * v['committed']:.2f}%, here {100 * v['recomputed']:.2f}%" for k, v in chk.items())
          + ".",
          f"* Tuned on fold 0: gamma = {S['gamma']:g}; lambda "
          + ", ".join(f"{k} = {v:g}" for k, v in S["lambda"].items()) + ".", "",
          "## Recall and MRR", "",
          "Recall in %, MRR as a fraction; all evaluation steps.", "",
          "| base | condition | Recall@10 | Recall@50 | Recall@100 | MRR |", "|---|---|---|---|---|---|"]
    for b in BASES:
        for c in conds:
            g = lambda met: _g(rec, base=b, condition=c, steps="all", metric=met)  # noqa: E731
            L.append(f"| {BASE_NAMES[b]} | {COND_NAMES[c]} | {_p(g('R@10'))} | {_p(g('R@50'))} | {_p(g('R@100'))} | "
                     f"{_p(g('MRR'), mrr=True)} |")
    L += ["", "## Change against the base retriever (paired)", "",
          "Percentage points for recall, fraction for MRR.", "",
          "| base | condition | steps | Recall@10 | Recall@50 | Recall@100 | MRR |", "|---|---|---|---|---|---|---|"]
    for b in BASES:
        for c in conds[1:] + ("transition minus destination", "transition minus random"):
            for st in ("all", "stay", "switch"):
                g = lambda met: _g(dif, base=b, condition=c, steps=st, metric=met)  # noqa: E731
                L.append(f"| {BASE_NAMES[b]} | {COND_NAMES.get(c, c)} | {st} | {_p(g('R@10'), True)} | "
                         f"{_p(g('R@50'), True)} | {_p(g('R@100'), True)} | {_p(g('MRR'), True, True)} |")
    L += ["", "## Random seeds", "", "| base | seed | lambda | Recall@10 | change against base |", "|---|---|---|---|---|"]
    for b in BASES:
        for s in SEEDS:
            c = f"random{s}"
            L.append(f"| {BASE_NAMES[b]} | {s} | {S['lambda'][f'{b}:{c}']:g} | "
                     f"{_p(_g(rec, base=b, condition=c, steps='all', metric='R@10'))} | "
                     f"{_p(_g(dif, base=b, condition=c, steps='all', metric='R@10'), True)} |")
    L += ["", "## Sensitivity to lambda (evaluation folds, Recall@10 in %, all steps)", "",
          "| base | condition | " + " | ".join(f"lambda {x:g}" for x in LAMBDAS[1:]) + " |",
          "|---|---|" + "---|" * (len(LAMBDAS) - 1)]
    for b in BASES:
        for c in ("transition", "destination", "random"):
            cells = []
            for lam in LAMBDAS[1:]:
                x = _g(sweep, base=b, condition=c, steps="all", metric="R@10", **{"lambda": lam})
                cells.append(_p(x))
            L.append(f"| {BASE_NAMES[b]} | {COND_NAMES[c]} | " + " | ".join(cells) + " |")
    L += ["", f"Sweep intervals use {S['n_boot_sweep']} resamples; random is the mean over the five seeds. The "
          "tuned lambda is the fold-0 choice; the sweep shows how much the choice matters on the scored folds.", "",
          "## What is not here", "",
          "* Research projects. Their cited lemmas are project lemmas or Mathlib lemmas of the Mathlib version each "
          "project pins, while the candidate pool is LeanDojo Benchmark 4's Mathlib snapshot; scoring them would need, "
          "per project, a candidate pool of its own lemmas with statements and a resolver of its cited names at its "
          "pinned Mathlib version. The traces carry cited names (`csv/premises.csv` for Navier-Stokes, Euler and RH) "
          "but no such pool is built in the repository.",
          "* Dense retrievers. As in `retrieval_check`, only bag-of-words retrievers run here (no model download).", ""]
    return "\n".join(L)


def render_from(out: str) -> str:
    """Rebuild REPORT.md from the files a run wrote (no recomputation)."""
    o = Path(out)
    S = json.loads((o / "summary.json").read_text())
    text = render(S, pd.read_csv(o / "recall.csv"), pd.read_csv(o / "differences.csv"), pd.read_csv(o / "tuning.csv"),
                  pd.read_csv(o / "lambda_sweep.csv"))
    (o / "REPORT.md").write_text(text)
    return text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", default="/tmp/work/retrieval_cache",
                    help="cache written by markov_lean.retrieval_check (corpus, steps, targets, popularity)")
    ap.add_argument("--mathlib-labels", default="results/pilot3/judge/labels.parquet")
    ap.add_argument("--mathlib-steps", default="results/pilot3/judge/sample_steps.parquet")
    ap.add_argument("--committed", default="results/robustness/retrieval_check/recall.csv")
    ap.add_argument("--out", default="results/rebuild/retrieval")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit-proofs", type=int, default=0, help="smoke runs: the first N proofs of each fold")
    ap.add_argument("--batch", type=int, default=128)
    ap.add_argument("--render-only", action="store_true", help="rebuild REPORT.md from the files in --out")
    a = ap.parse_args(argv)
    if a.render_only:
        render_from(a.out)
        return 0
    cmd = "python -m markov_lean.retrieval_recall " + " ".join(argv if argv is not None else __import__("sys").argv[1:])
    run(a.cache, a.mathlib_labels, a.mathlib_steps, a.out, n_boot=a.n_boot, seed=a.seed, batch=a.batch,
        committed=a.committed, limit_proofs=a.limit_proofs, command=cmd, say=lambda m: print(m, flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
