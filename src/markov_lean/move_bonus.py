"""The move bonus end to end: is the retrieval gain at area switches still there when a prover predicts the switch?

    python -m markov_lean.move_bonus --labels data/pilot3/judge_labels.parquet \\
        --steps data/pilot3/sample_steps.parquet --rc-cache /tmp/work/rc_cache \\
        --out results/robustness/move_bonus

No API call.  ``--rc-cache`` is the cache that ``markov_lean.retrieval_check`` writes (corpus, evaluation
steps, cited premises, popularity); about 15 minutes on a 4-vCPU machine with the cache built.

**Question.**  Appendix "next-area tool" (``suggest_eval``, task 3) reports the one positive retrieval
result: at the first step after a switch from area A to area B, a bonus for the lemmas cited right after
past A-to-B moves (the *move bonus*) raises plain BM25's recall@100 by 5.4 points.  That number takes three
things from the judges that a prover would not know: *when* a switch happens (it is scored on true
post-switch steps only), its *origin* A and its *destination* B; and it sits on plain BM25, not on the
stronger BM25-with-popularity retriever of ``retrieval_check``.  Here the bonus runs on BM25 with
popularity, on every evaluation step, with timing, origin and destination predicted.

**Retriever.**  BM25 (Okapi best matching 25, a bag-of-words ranking of the 61,540-theorem corpus by the
step's goal) divided by the query's top score, plus gamma times the popularity prior (log citation count
from the other folds, scaled to [0, 1]) -- exactly ``retrieval_check``'s ``bm25_pop`` retriever.

**Move bonus.**  For a step t with a predicted switch weight w_t in [0, 1], origin A and a distribution q
over destinations, the score of lemma r is

    base(r) + beta * w_t * minmax_t( log sum_B q(B) p(r | A -> B) ),

where p(r | A -> B) is the citation distribution of the lemmas cited right after A-to-B switches in the
training folds (backing off to any switch into B, then to area B, then to popularity; ``suggest_eval``'s
``bridge``), q is the top three destinations renormalised, and minmax_t scales the row to [0, 1].  The
tables are fitted on the four folds a step is not in, from the judges' consensus labels (a one-off
labelling of training data); only the test-time quantities change between variants:

* ``judged``: w = 1 on true post-switch steps (0 elsewhere), A and B judged.  The current number, rebased.
* ``judged timing, predicted B``: w and A judged, q from the deployable next-area tool.
* ``tool``: everything predicted by the deployable next-area tool (``suggest_eval``'s "tool, deployable
  (tagged areas)"): A is the tagger's area of the previous labelled step, w the tool's probability that the
  area changes, q its destination distribution.  It reads steps 1..t-1 only.
* ``tagger, own goal``: A as for ``tool``; the tagger reads step t's own goal (which the prover has when it
  retrieves lemmas for step t), w = 1 - P(A | goal_t), q the tagger's distribution without A.
* ``... , permuted tables``: the same predictions and the same beta, but the bonus reads the table of a
  randomly relabelled pair (sigma(A), sigma(B)) with sigma a fixed random permutation of the areas that moves every area: a
  control with the same shape of bonus and no area information.

beta is tuned on fold 0 (Mathlib files hashed into five folds) for mean recall@10 over all its steps (the
deployable choice) and, as an upper bound, over its true post-switch steps; every number reported is from
folds 1 to 4.

**Steps.**  ``retrieval_check``'s evaluation steps: steps with a consensus area and at least one cited
premise in the corpus.  *True post-switch*: the previous labelled step's consensus area differs.
*Flagged*: the variant's predicted switch weight is at least 0.5.  Recall@k is the share of the step's
cited premises among the top k (ties in random order, in expectation).  Intervals are 95% percentile
intervals from bootstrap resamples of proofs; differences are paired on the same resamples.
"""
from __future__ import annotations

import argparse
import json
import pickle
import time
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

KS = (1, 10, 50, 100)
BETAS = (0.0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0)
GAMMAS = (0.0, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0)
FLAG = 0.5
VARIANTS = ("judged", "judged timing, predicted B", "tool", "tagger, own goal",
            "tool, permuted tables", "tagger, own goal, permuted tables")
CONTROL_OF = {"tool, permuted tables": "tool", "tagger, own goal, permuted tables": "tagger, own goal"}
SUBSETS = ("all", "true post-switch", "stay", "flagged by tool", "flagged by tagger")


# ----------------------------------------------------------------------------- small helpers (tested)


def top3_mix(q: np.ndarray, exclude: int) -> tuple[np.ndarray, np.ndarray]:
    """The three most likely areas other than ``exclude`` and their renormalised weights."""
    q = np.clip(np.asarray(q, float), 0, None)
    order = q.copy()
    if 0 <= exclude < len(q):
        order[exclude] = -1.0
    top = np.argsort(-order, kind="stable")[:3]
    w = q[top]
    s = w.sum()
    w = w / s if s > 0 else np.full(len(top), 1.0 / len(top))
    return top, w


def minmax_rows(x: np.ndarray) -> np.ndarray:
    """Each row scaled to [0, 1] over its finite entries (non-finite entries kept)."""
    fin = np.where(np.isfinite(x), x, np.nan)
    with np.errstate(all="ignore"):
        mn, mx = np.nanmin(fin, 1, keepdims=True), np.nanmax(fin, 1, keepdims=True)
    mn = np.where(np.isfinite(mn), mn, 0.0)
    mx = np.where(np.isfinite(mx), mx, 1.0)
    return (x - mn) / np.clip(mx - mn, 1e-9, None)


def area_permutation(k: int, seed: int) -> np.ndarray:
    """A random permutation of ``k`` area codes with no fixed point (so every pair is relabelled)."""
    rng = np.random.default_rng(seed)
    while True:
        p = rng.permutation(k)
        if k < 2 or not (p == np.arange(k)).any():
            return p


def boot_means(R: np.ndarray, masks: dict[str, np.ndarray], groups: np.ndarray, n_boot: int, seed: int) -> dict:
    """Weighted means of per-step values (steps x columns) per subset, for the data and for bootstrap resamples.

    Returns {subset: array (n_boot + 1) x columns}; row 0 is the estimate.  NaN rows (steps without a
    value) are skipped per column.
    """
    rng = np.random.default_rng(seed)
    G = int(groups.max()) + 1
    fin = np.isfinite(R)
    Rz = np.where(fin, R, 0.0)
    W = [np.ones(G)] + [np.bincount(rng.integers(0, G, G), minlength=G).astype(float) for _ in range(n_boot)]
    W = np.stack(W)  # B x G
    out = {}
    for name, m in masks.items():
        idx = np.flatnonzero(m)
        if len(idx) == 0:
            out[name] = np.full((len(W), R.shape[1]), np.nan)
            continue
        g = groups[idx]
        # per-group sums, then weight by the bootstrap counts
        Sg = np.zeros((G, R.shape[1]))
        Ng = np.zeros((G, R.shape[1]))
        np.add.at(Sg, g, Rz[idx])
        np.add.at(Ng, g, fin[idx].astype(float))
        num = W @ Sg
        den = W @ Ng
        with np.errstate(invalid="ignore", divide="ignore"):
            out[name] = num / den
    return out


def ci(a: np.ndarray) -> dict:
    b = a[1:][np.isfinite(a[1:])]
    lo, hi = np.percentile(b, [2.5, 97.5]) if len(b) else (np.nan, np.nan)
    return {"est": float(a[0]), "lo": float(lo), "hi": float(hi)}


# ----------------------------------------------------------------------------- inputs


def predictions(labels: str, steps: str, work: Path, say=print) -> dict:
    """Held-out next-area predictions per move (``suggest_eval``'s folds), cached in ``work``."""
    from .suggest_eval import add_tools, mathlib_folds
    from .suggest_tool import load_steps, sequences

    f = work / "move_bonus_predictions.pkl"
    if f.exists():
        say("move-bonus: using cached next-area predictions")
        return pickle.loads(f.read_bytes())
    a = load_steps(labels, steps)
    areas = sorted(a["area"].unique())
    seqs = sequences(a, areas)
    say(f"move-bonus: {len(seqs)} proofs, {len(areas)} areas; fitting the five folds")
    res = add_tools(mathlib_folds(a, seqs, areas, say=say))
    keep = {"areas": areas,
            "seqs": seqs[["proof_id", "fold", "seq", "steps"]],
            "moves": res["moves"],
            "P_tool_dep": res["P"]["tool, deployable (tagged areas)"].astype(np.float32),
            "cur_tag": res["extra"]["cur_tag"],
            "tag_next_goal": res["extra"]["tag_next_goal"].astype(np.float32),
            "weights": res["weights"]}
    work.mkdir(parents=True, exist_ok=True)
    f.write_bytes(pickle.dumps(keep))
    return keep


def step_inputs(pred: dict, ev: pd.DataFrame) -> pd.DataFrame:
    """Per evaluation step: judged previous area, true post-switch flag and the variants' w, A, q (code space)."""
    from .msc import CODES

    code_of = {c: i for i, c in enumerate(CODES)}
    areas, seqs, mv = pred["areas"], pred["seqs"], pred["moves"]
    a2c = np.array([code_of[x] for x in areas])
    move_of = {}
    for j, (p, i) in enumerate(zip(mv["p"].to_numpy(), mv["i"].to_numpy())):
        r = seqs.iloc[p]
        move_of[(r.proof_id, int(r.steps[i + 1]))] = j
    j = np.array([move_of.get((p, int(s)), -1) for p, s in zip(ev["proof_id"], ev["step"])])
    has = j >= 0
    jj = np.where(has, j, 0)
    prev = np.where(has, a2c[mv["cur"].to_numpy()[jj]], -1)
    out = pd.DataFrame({"move": j, "prev": prev})
    out["post_switch"] = has & (prev != ev["goal"].to_numpy()) & (ev["goal"].to_numpy() >= 0)
    # deployable next-area tool: tagged origin, switch probability and destination from steps 1..t-1
    cur_tag = pred["cur_tag"][jj]
    P = pred["P_tool_dep"][jj].astype(float)
    P = P / P.sum(1, keepdims=True)
    ar = np.arange(len(jj))
    s_tool = np.clip(1 - P[ar, cur_tag], 0, 1)
    T = pred["tag_next_goal"][jj].astype(float)
    T = T / T.sum(1, keepdims=True)
    s_tag = np.clip(1 - T[ar, cur_tag], 0, 1)
    out["A_tag"] = np.where(has, a2c[cur_tag], -1)
    out["w_tool"] = np.where(has, s_tool, 0.0)
    out["w_tagger"] = np.where(has, s_tag, 0.0)
    tt, tw, gt, gw, dt, dw = [], [], [], [], [], []
    mcur = mv["cur"].to_numpy()
    for r in range(len(jj)):
        t1, w1 = top3_mix(P[r], cur_tag[r])
        t2, w2 = top3_mix(T[r], cur_tag[r])
        # judged origin, destination from the same tool row with the judged origin removed
        jo = int(mcur[jj[r]])
        t3, w3 = top3_mix(P[r], jo)
        tt.append(a2c[t1]); tw.append(w1); gt.append(a2c[t2]); gw.append(w2); dt.append(a2c[t3]); dw.append(w3)
    out["tool_top"], out["tool_w"] = tt, tw
    out["tagger_top"], out["tagger_w"] = gt, gw
    out["dest_top_judgedA"], out["dest_w_judgedA"] = dt, dw
    # quality of the predictions on these steps (for the report)
    out["tag_origin_ok"] = has & (out["A_tag"].to_numpy() == prev)
    g = ev["goal"].to_numpy()
    out["tool_dest_top3"] = [bool(h and gg in set(t.tolist())) for h, gg, t in zip(has, g, tt)]
    out["tagger_dest_top3"] = [bool(h and gg in set(t.tolist())) for h, gg, t in zip(has, g, gt)]
    out["dest_top3_judgedA"] = [bool(h and gg in set(t.tolist())) for h, gg, t in zip(has, g, dt)]
    return out


class Bridge:
    """p(lemma | A -> B) from the training folds, with backoff (``suggest_eval.lemma_task``'s ``bridge``)."""

    def __init__(self, tg: pd.DataFrame, ev: pd.DataFrame, info: pd.DataFrame, pop: np.ndarray, K: int,
                 folds: int = 5, cache: int = 6000):
        self.N, self.K, self.folds, self.pop = pop.shape[1], K, folds, pop
        self.tot = pop.sum(0)
        tgr = tg.merge(pd.DataFrame({"fold": ev["fold"].to_numpy(), "goal": ev["goal"].to_numpy(),
                                     "prev": info["prev"].to_numpy(), "dest": info["post_switch"].to_numpy()}),
                       left_on="row", right_index=True)
        self.cnt = {lvl: [defaultdict(Counter) for _ in range(folds)] for lvl in ("area", "dest", "pair")}
        for r in tgr.itertuples():
            if r.goal < 0:
                continue
            self.cnt["area"][r.fold][r.goal][r.doc] += 1
            if r.dest:
                self.cnt["dest"][r.fold][r.goal][r.doc] += 1
                self.cnt["pair"][r.fold][r.prev * K + r.goal][r.doc] += 1
        self.p = lru_cache(maxsize=cache)(self._p)

    def _dist(self, level, fold, key):
        v = np.zeros(self.N)
        for f in range(self.folds):
            if f != fold:
                for doc, c in self.cnt[level][f].get(key, {}).items():
                    v[doc] += c
        return v, v.sum()

    def _p(self, fold: int, A: int, B: int) -> np.ndarray:
        g = self.tot - self.pop[fold]
        p = (g + 0.1) / (g.sum() + 0.1 * self.N)
        for lv in ("area", "dest", "pair"):
            v, n = self._dist(lv, fold, A * self.K + B if lv == "pair" else B)
            p = (v + 20 * p) / (n + 20)
        return p.astype(np.float32)

    def mix(self, fold: int, A: int, Bs, ws, perm: np.ndarray | None = None) -> np.ndarray:
        if perm is not None:
            A = int(perm[A])
            Bs = [int(perm[b]) for b in Bs]
        m = np.zeros(self.N, np.float64)
        for b, w in zip(Bs, ws):
            m += w * self.p(int(fold), int(A), int(b))
        return np.log(m + 1e-300)


# ----------------------------------------------------------------------------- scoring


def score_all(cache: Path, pred: dict, batch: int = 128, seed: int = 0, say=print) -> dict:
    from .msc import CODES
    from .retrieval_check import (
        BM25,
        expected_hits,
        popularity_prior,
        row_normalise,
        step_recall,
    )

    corpus = pd.read_parquet(cache / "corpus.parquet")
    ev = pd.read_parquet(cache / "steps.parquet")
    tg = pd.read_parquet(cache / "targets.parquet")
    pop = np.load(cache / "popularity.npy").astype(float)
    prior = popularity_prior(pop)
    K = len(CODES)
    info = step_inputs(pred, ev)
    br = Bridge(tg, ev, info, pop, K)
    perm = area_permutation(K, seed + 7)
    say(f"move-bonus: {len(ev)} steps ({int(info['post_switch'].sum())} true post-switch), {len(tg)} targets")
    bm = BM25().fit(corpus["text"].tolist())
    folds = ev["fold"].to_numpy()
    selfix = ev["self_ix"].to_numpy()

    def weights_of(v: str, rows: np.ndarray) -> np.ndarray:
        ps = info["post_switch"].to_numpy()[rows].astype(float)
        if v in ("judged", "judged timing, predicted B"):
            return ps
        if v.startswith("tool"):
            return info["w_tool"].to_numpy()[rows]
        return info["w_tagger"].to_numpy()[rows]

    def bonus_rows(v: str, rows: np.ndarray, w: np.ndarray) -> np.ndarray:
        M = np.zeros((len(rows), br.N), np.float64)
        pm = perm if v.endswith("permuted tables") else None
        for i, r in enumerate(rows):
            if w[i] <= 0:
                continue
            f = int(folds[r])
            if v == "judged":
                M[i] = br.mix(f, int(info["prev"].iat[r]), [int(ev["goal"].iat[r])], [1.0])
            elif v == "judged timing, predicted B":
                M[i] = br.mix(f, int(info["prev"].iat[r]), info["dest_top_judgedA"].iat[r], info["dest_w_judgedA"].iat[r])
            elif v.startswith("tool"):
                M[i] = br.mix(f, int(info["A_tag"].iat[r]), info["tool_top"].iat[r], info["tool_w"].iat[r], pm)
            else:
                M[i] = br.mix(f, int(info["A_tag"].iat[r]), info["tagger_top"].iat[r], info["tagger_w"].iat[r], pm)
        if selfix[rows].max() >= 0:
            ok = selfix[rows] >= 0
            M[np.flatnonzero(ok), selfix[rows][ok]] = -np.inf
        M = minmax_rows(M)
        M[~np.isfinite(M)] = 0.0
        return M

    # pass 1: gamma for BM25 + popularity on fold 0 (as in retrieval_check)
    t0 = time.time()
    tune_rows = np.flatnonzero(folds == 0)
    say(f"move-bonus: pass 1 (gamma) on {len(tune_rows)} fold-0 steps")
    hit1 = defaultdict(list)
    T1 = []
    for lo in range(0, len(tune_rows), batch):
        rows = tune_rows[lo:lo + batch]
        S = bm.scores(bm.query_matrix(ev["text"].iloc[rows].tolist()))
        ok = selfix[rows] >= 0
        S[np.flatnonzero(ok), selfix[rows][ok]] = -np.inf
        Sn = row_normalise(S)
        t = tg[tg["row"].isin(rows)]
        rr = pd.Series(np.arange(len(rows)), index=rows)[t["row"]].to_numpy()
        docs = t["doc"].to_numpy()
        for g in GAMMAS:
            hit1[g].append(expected_hits((Sn + g * prior[folds[rows]])[rr], docs, None, (10,))[:, 0])
        T1.append(rows[rr])
    st1 = np.concatenate(T1)
    loc = pd.Series(np.arange(len(tune_rows)), index=tune_rows)[st1].to_numpy()
    gam = max(GAMMAS, key=lambda g: np.nanmean(step_recall(np.concatenate(hit1[g]), loc, len(tune_rows))[:, 0]))
    say(f"move-bonus: gamma = {gam} ({time.time() - t0:.0f}s)")

    # pass 2: every step, base and every variant at every beta; plain BM25 judged bonus for the reproduction
    methods = ["base", "plain bm25"] + [(v, b) for v in VARIANTS for b in BETAS] + \
              [("plain judged", gm) for gm in (0.05, 0.1, 0.2, 0.3, 0.5, 1.0)]
    H = {m: [] for m in methods}
    T = []
    nb = (len(ev) + batch - 1) // batch
    for bi, lo in enumerate(range(0, len(ev), batch)):
        rows = np.arange(lo, min(lo + batch, len(ev)))
        S = bm.scores(bm.query_matrix(ev["text"].iloc[rows].tolist()))
        ok = selfix[rows] >= 0
        S[np.flatnonzero(ok), selfix[rows][ok]] = -np.inf
        Sn = row_normalise(S)
        base = Sn + gam * prior[folds[rows]]
        t = tg[(tg["row"] >= rows[0]) & (tg["row"] <= rows[-1])]
        rr = t["row"].to_numpy() - rows[0]
        docs = t["doc"].to_numpy()
        H["base"].append(expected_hits(base[rr], docs, None, KS))
        H["plain bm25"].append(expected_hits(S[rr], docs, None, KS))
        for v in VARIANTS:
            w = weights_of(v, rows)
            Mv = bonus_rows(v, rows, w) * w[:, None]
            for b in BETAS:
                H[(v, b)].append(expected_hits((base + b * Mv)[rr], docs, None, KS))
            if v == "judged":
                for gm in (0.05, 0.1, 0.2, 0.3, 0.5, 1.0):
                    H[("plain judged", gm)].append(expected_hits((Sn + gm * Mv)[rr], docs, None, KS))
        T.append(rows[rr])
        if bi % 10 == 0:
            say(f"move-bonus: batch {bi + 1}/{nb} ({time.time() - t0:.0f}s, bridge cache {br.p.cache_info().currsize})")
    st = np.concatenate(T)
    R = {m: step_recall(np.concatenate(H[m]), st, len(ev)) for m in methods}
    return {"ev": ev, "info": info, "R": R, "gamma": gam, "perm": perm.tolist()}


# ----------------------------------------------------------------------------- summary


def summarise(sc: dict, n_boot: int, seed: int) -> dict:
    ev, info, R = sc["ev"], sc["info"], sc["R"]
    folds = ev["fold"].to_numpy()
    tune, evm = folds == 0, folds != 0
    ps = info["post_switch"].to_numpy()
    has = info["move"].to_numpy() >= 0
    k10 = KS.index(10)

    def tuned(v, mask):
        return max(BETAS, key=lambda b: np.nanmean(R[(v, b)][mask, k10]))

    beta = {}
    for v in VARIANTS:
        if v in CONTROL_OF:
            continue
        beta[v] = {"all": tuned(v, tune), "post_switch": tuned(v, tune & ps)}
    for v, src in CONTROL_OF.items():
        beta[v] = dict(beta[src])
    plain_gm = max((0.05, 0.1, 0.2, 0.3, 0.5, 1.0), key=lambda gm: np.nanmean(R[("plain judged", gm)][tune & ps, k10]))
    cols = {"base": R["base"], "plain bm25": R["plain bm25"], "plain bm25 + judged bonus": R[("plain judged", plain_gm)]}
    for v in VARIANTS:
        for which in ("all", "post_switch"):
            cols[f"{v} | beta for {which.replace('_', '-')}"] = R[(v, beta[v][which])]
    names = list(cols)
    nk = len(KS)
    big = np.concatenate([cols[n] for n in names], 1)  # steps x (methods * ks)
    masks = {"all": evm, "true post-switch": evm & ps, "stay": evm & has & ~ps,
             "flagged by tool": evm & (info["w_tool"].to_numpy() >= FLAG),
             "flagged by tagger": evm & (info["w_tagger"].to_numpy() >= FLAG)}
    groups = pd.factorize(ev["proof_id"])[0]
    bm = boot_means(big, masks, groups, n_boot, seed)
    out = {"recall": {}, "change": {}, "control": {}}
    for sub, arr in bm.items():
        A = arr.reshape(arr.shape[0], len(names), nk)
        out["recall"][sub] = {n: {f"recall@{k}": ci(A[:, i, j]) for j, k in enumerate(KS)} for i, n in enumerate(names)}
        base_i = names.index("base")
        out["change"][sub] = {}
        for i, n in enumerate(names):
            if n in ("base",):
                continue
            ref = names.index("plain bm25") if n == "plain bm25 + judged bonus" else base_i
            out["change"][sub][n] = {f"recall@{k}": ci(100 * (A[:, i, j] - A[:, ref, j])) for j, k in enumerate(KS)}
        out["control"][sub] = {}
        for c, src in CONTROL_OF.items():
            for which in ("all", "post-switch"):
                i = names.index(f"{src} | beta for {which}")
                r = names.index(f"{c} | beta for {which}")
                out["control"][sub][f"{src} minus permuted | beta for {which}"] = {
                    f"recall@{k}": ci(100 * (A[:, i, j] - A[:, r, j])) for j, k in enumerate(KS)}
    # how good the predictions are on these steps (evaluation folds, steps with a previous labelled step)
    q = {}
    m = evm & has
    q["steps_with_previous_labelled_step"] = int(m.sum())
    q["true_post_switch_steps"] = int((evm & ps).sum())
    q["origin_tagged_correct"] = float(info["tag_origin_ok"].to_numpy()[m].mean())
    for nm, col in (("tool", "w_tool"), ("tagger, own goal", "w_tagger")):
        w = info[col].to_numpy()
        fl = w >= FLAG
        q[nm] = {"flagged_share": float(fl[m].mean()),
                 "flagged_precision": float(ps[m & fl].mean()) if (m & fl).any() else float("nan"),
                 "flagged_recall": float(fl[evm & ps].mean()),
                 "switch_auroc": _auroc(w[m], ps[m]),
                 "mean_weight_post_switch": float(w[evm & ps].mean()),
                 "mean_weight_stay": float(w[m & ~ps].mean())}
    q["tool"]["dest_top3_on_true_switches"] = float(info["tool_dest_top3"].to_numpy()[evm & ps].mean())
    q["tagger, own goal"]["dest_top3_on_true_switches"] = float(info["tagger_dest_top3"].to_numpy()[evm & ps].mean())
    q["judged origin, tool destination top3"] = float(info["dest_top3_judgedA"].to_numpy()[evm & ps].mean())
    n_steps = {k: int(v.sum()) for k, v in masks.items()}
    n_proofs = len(np.unique(groups[evm]))
    return {"gamma": sc["gamma"], "beta": beta, "plain_bm25_gamma": plain_gm, "n_steps": n_steps,
            "n_proofs_eval": n_proofs, "prediction_quality": q, "methods": names, "n_boot": n_boot, "seed": seed,
            "permutation": sc["perm"], **out}


def _auroc(score: np.ndarray, y: np.ndarray) -> float:
    from scipy.stats import rankdata

    y = np.asarray(y, bool)
    n1, n0 = y.sum(), (~y).sum()
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(score)
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


# ----------------------------------------------------------------------------- report and figure


def _f(d: dict, nd: int = 1, pct: bool = False) -> str:
    m = 100 if pct else 1
    sign = "" if pct else "+"
    if not pct:
        return f"{d['est']:{sign}.{nd}f} [{d['lo']:{sign}.{nd}f}, {d['hi']:{sign}.{nd}f}]"
    return f"{m * d['est']:.{nd}f}% [{m * d['lo']:.{nd}f}, {m * d['hi']:.{nd}f}]"


ROWS = [("judged", "judged timing, origin and destination"),
        ("judged timing, predicted B", "judged timing and origin, tool destination"),
        ("tool", "all predicted: next-area tool"),
        ("tagger, own goal", "all predicted: tagger on the step's goal"),
        ("tool, permuted tables", "control: tool, permuted tables"),
        ("tagger, own goal, permuted tables", "control: tagger, permuted tables")]


def render(s: dict) -> str:
    L = ["# The move bonus end to end, with predicted switches", "",
         "Inputs: data/pilot3 judge labels and steps, the retrieval_check cache (61,540-theorem corpus). No API call.",
         "Command: `python -m markov_lean.move_bonus --labels data/pilot3/judge_labels.parquet "
         "--steps data/pilot3/sample_steps.parquet --rc-cache <retrieval_check cache> --out results/robustness/move_bonus`.",
         "", "See the module docstring for definitions. Retriever: BM25 + popularity (gamma = "
         f"{s['gamma']}), as in retrieval_check. Brackets: 95% intervals from {s['n_boot']} bootstrap resamples of "
         f"proofs; changes are paired, in percentage points. Folds 1 to 4: {s['n_steps']['all']:,} steps in "
         f"{s['n_proofs_eval']:,} proofs, {s['n_steps']['true post-switch']:,} true post-switch steps.", "",
         "## Plain-language summary", ""]
    L += [f"* {x}" for x in reading(s)]
    L += ["", "## Tuned bonus weights (fold 0)", "", "| variant | beta, all steps | beta, post-switch steps |",
          "|---|---|---|"]
    for v, lab in ROWS:
        L.append(f"| {lab} | {s['beta'][v]['all']} | {s['beta'][v]['post_switch']} |")
    q = s["prediction_quality"]
    L += ["", "## How good the predictions are on these steps", "",
          f"Steps with a previous labelled step: {q['steps_with_previous_labelled_step']:,}. The tagger's origin area "
          f"equals the judged one on {100 * q['origin_tagged_correct']:.1f}% of them.", "",
          "| predictor | flagged share | flagged precision | flagged recall | switch AUROC | mean weight, post-switch | mean weight, stay | destination top-3 on true switches |",
          "|---|---|---|---|---|---|---|---|"]
    for nm in ("tool", "tagger, own goal"):
        d = q[nm]
        L.append(f"| {nm} | {100 * d['flagged_share']:.1f}% | {100 * d['flagged_precision']:.1f}% | "
                 f"{100 * d['flagged_recall']:.1f}% | {d['switch_auroc']:.3f} | {d['mean_weight_post_switch']:.3f} | "
                 f"{d['mean_weight_stay']:.3f} | {100 * d['dest_top3_on_true_switches']:.1f}% |")
    L += ["", f"With the judged origin, the tool's destination top-3 is {100 * q['judged origin, tool destination top3']:.1f}%.", ""]
    for which in ("all", "post-switch"):
        L += [f"## Change in recall against BM25 + popularity (beta tuned for {which} steps)", "",
              "| variant | steps | recall@1 | recall@10 | recall@50 | recall@100 |", "|---|---|---|---|---|---|"]
        for v, lab in ROWS:
            for sub in ("all", "true post-switch", "stay", "flagged by tool", "flagged by tagger"):
                d = s["change"][sub][f"{v} | beta for {which}"]
                L.append(f"| {lab} | {sub} | " + " | ".join(_f(d[f'recall@{k}']) for k in KS) + " |")
        L.append("")
    L += ["## Real tables against permuted tables (paired, same predictions and beta)", "",
          "| comparison | beta tuned for | steps | recall@10 | recall@100 |", "|---|---|---|---|---|"]
    for key in s["control"]["all"]:
        comp, tuned = key.split(" | beta for ")
        for sub in ("all", "true post-switch", "flagged by tool", "flagged by tagger"):
            d = s["control"][sub][key]
            L.append(f"| {comp} | {tuned} steps | {sub} | {_f(d['recall@10'])} | {_f(d['recall@100'])} |")
    L += ["", "## Recall levels", "", "| method | steps | recall@10 | recall@100 |", "|---|---|---|---|"]
    for n in s["methods"]:
        if "post-switch" in n and "| beta" in n:
            continue
        for sub in ("all", "true post-switch"):
            d = s["recall"][sub][n]
            nm = n.replace(" | beta for ", ", beta tuned for ")
            nm = {"base": "BM25 + popularity, no bonus"}.get(nm, nm)
            L.append(f"| {nm} | {sub} | {_f(d['recall@10'], pct=True)} | {_f(d['recall@100'], pct=True)} |")
    L += ["", "## Reproduction on plain BM25", "",
          f"The judged bonus on plain BM25 (weight {s['plain_bm25_gamma']} tuned on fold 0 post-switch steps), on true "
          "post-switch steps: recall@10 change "
          f"{_f(s['change']['true post-switch']['plain bm25 + judged bonus']['recall@10'])}, recall@100 change "
          f"{_f(s['change']['true post-switch']['plain bm25 + judged bonus']['recall@100'])} points "
          "(suggest_eval reports +1.2 [0.4, 2.1] and +5.4 [4.2, 6.5] on its 1,801 steps).", ""]
    return "\n".join(L)


def reading(s: dict) -> list[str]:
    c = s["change"]
    g = lambda sub, v, w="all", k=10: c[sub][f"{v} | beta for {w}"][f"recall@{k}"]
    out = [
        f"Judged timing, origin and destination on BM25 + popularity: recall@10 on true post-switch steps "
        f"{_f(g('true post-switch', 'judged'))} points, recall@100 {_f(g('true post-switch', 'judged', k=100))}; "
        f"on all steps {_f(g('all', 'judged'))} at 10.",
        f"Judged timing and origin, tool destination: on true post-switch steps {_f(g('true post-switch', 'judged timing, predicted B'))} "
        f"at 10, {_f(g('true post-switch', 'judged timing, predicted B', k=100))} at 100.",
        f"All predicted by the next-area tool (beta {s['beta']['tool']['all']} tuned for all steps): all steps "
        f"{_f(g('all', 'tool'))} at 10, {_f(g('all', 'tool', k=100))} at 100; true post-switch "
        f"{_f(g('true post-switch', 'tool'))} at 10.",
        f"All predicted by the tagger reading the step's goal (beta {s['beta']['tagger, own goal']['all']}): all steps "
        f"{_f(g('all', 'tagger, own goal'))} at 10, {_f(g('all', 'tagger, own goal', k=100))} at 100; true post-switch "
        f"{_f(g('true post-switch', 'tagger, own goal'))} at 10.",
        f"With beta tuned on post-switch steps (an upper bound), all predicted by the tool: all steps "
        f"{_f(g('all', 'tool', 'post-switch'))} at 10 and {_f(g('all', 'tool', 'post-switch', 100))} at 100; true post-switch "
        f"{_f(g('true post-switch', 'tool', 'post-switch'))} at 10 and {_f(g('true post-switch', 'tool', 'post-switch', 100))} "
        f"at 100, against {_f(g('true post-switch', 'tool, permuted tables', 'post-switch', 100))} at 100 with permuted tables.",
        "Permuted tables (the control) give about the same gain as real tables whenever beta is tuned for all steps, "
        "so the small gain left with predicted switches is mostly not specific to the predicted move.",
    ]
    return out


def figure(s: dict, out: Path) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    subs = [("all", "All steps"), ("true post-switch", "True post-switch steps")]
    rows = [r for r in ROWS]
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.5), layout="constrained", sharey=True)
        colours = [style.COLORS["blue"], style.COLORS["blue_light"], style.HERO, style.COLORS["red_light"],
                   style.COLORS["gray"], style.COLORS["gray_light"]]
        markers = ["s", "D", "o", "^", "x", "+"]
        for ax, (sub, title) in zip(axes, subs):
            for i, ((v, lab), col, mk) in enumerate(zip(rows, colours, markers)):
                for j, (k, off) in enumerate(((10, -0.15), (100, 0.15))):
                    d = s["change"][sub][f"{v} | beta for all"][f"recall@{k}"]
                    y = len(rows) - 1 - i + off
                    ax.errorbar(d["est"], y, xerr=[[d["est"] - d["lo"]], [d["hi"] - d["est"]]], fmt=mk, color=col,
                                mfc=col if k == 10 else "white", ms=4.5, capsize=2, lw=1)
            ax.axvline(0, color=style.COLORS["gray_dark"], lw=0.8, ls="--")
            ax.set_title(title)
            ax.set_xlabel("Change in recall (points)")
        axes[0].set_yticks(range(len(rows)))
        axes[0].set_yticklabels([lab for _, lab in rows][::-1])
        from matplotlib.lines import Line2D
        axes[1].legend(handles=[Line2D([], [], marker="o", color="k", ls="", mfc="k", label="recall@10"),
                                Line2D([], [], marker="o", color="k", ls="", mfc="white", label="recall@100")],
                       loc="lower right", frameon=False)
        style.panel_labels(axes)
        paths = style.save(fig, out / "move_bonus")
        style.check(fig, out / "move_bonus")
        plt.close(fig)
    return paths


def _public(x):
    if isinstance(x, dict):
        return {str(k): _public(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_public(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    return x


def run(labels: str, steps: str, rc_cache: str, out: str, work: str, n_boot: int = 2000, seed: int = 0,
        batch: int = 128, say=print) -> dict:
    t0 = time.time()
    o, w = Path(out), Path(work)
    o.mkdir(parents=True, exist_ok=True)
    pred = predictions(labels, steps, w, say=say)
    sc_f = w / "move_bonus_scores.pkl"
    if sc_f.exists():
        sc = pickle.loads(sc_f.read_bytes())
    else:
        sc = score_all(Path(rc_cache), pred, batch=batch, seed=seed, say=say)
        sc_f.write_bytes(pickle.dumps(sc))
    s = summarise(sc, n_boot, seed)
    s["inputs"] = {"labels": labels, "steps": steps, "rc_cache": "<retrieval_check cache>"}
    s["seconds"] = time.time() - t0
    (o / "summary.json").write_text(json.dumps(_public(s), indent=1))
    rows = []
    for sub, d in s["change"].items():
        for m, dd in d.items():
            for k, v in dd.items():
                rows.append({"steps": sub, "method": m, "metric": k, "change_points": v["est"], "lo": v["lo"], "hi": v["hi"]})
    pd.DataFrame(rows).to_csv(o / "change.csv", index=False)
    (o / "REPORT.md").write_text(render(s))
    figure(s, o)
    say(f"move-bonus: done ({time.time() - t0:.0f}s)")
    return s


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--rc-cache", default="/tmp/work/retrieval_cache")
    ap.add_argument("--work", default="/tmp/work/move_bonus")
    ap.add_argument("--out", default="results/robustness/move_bonus")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--batch", type=int, default=128)
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.rc_cache, a.out, a.work, a.n_boot, a.seed, a.batch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
