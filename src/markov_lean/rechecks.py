"""Four checks on existing labels: the goal-tree split with StepFun labels, a chance baseline for the judge-free
confirmations, what step order the data allow, and judge accuracy at switch and stay steps.

    python -m markov_lean.rechecks --out results/robustness/rechecks --figures paper/figures

No API call; every input is in the repository.

**1. Goal-tree split with StepFun labels.**  ``goal_tree`` rebuilds each proof's goal tree from the LeanDojo states
and finds that, on the Claude consensus, the within-proof matched ratio ``rho_wp`` of trace moves (consecutive
labelled steps) is below 1 on moves that are tree edges (a step and the step working on a goal it produced) and
about 1 on the other moves (jumps between branches); ``goal_focus`` gives the same picture with a rule on the
printed states (same-goal moves against focus changes).  Here both splits are recomputed, with the same pairs,
cells and statistic (``confound.matched_ratio``: adjacent pairs of a kind against pairs 3 to 10 labelled positions
apart, or 3 to 10 tree edges apart for the tree ratio, of the same proof in the same "all three" goal-similarity
cell), for three labellings of the 982 proofs that the StepFun judge (stepfun-ai/step-5-preview) labelled whole:
StepFun reading the whole proof (``#batched``), StepFun labelling one goal per call with the theorem name and
statement hidden (``#one_goal_bare``), and the Claude consensus restricted to these proofs.  Each labelling is
taken on its own labelled steps and, separately, on the 11,701 steps that all three label.  The goal-only
classifier of ``goal_tree`` is trained on consensus labels only, so the ratios here are not classifier-adjusted.
Intervals: 95% percentile bootstrap over the 982 proofs (2,000 resamples, the same resamples for every labelling,
so contrasts between labellings are paired).

**2. Chance baseline for the judge-free confirmations.**  ``judge_free_agree`` counts a consensus switch as
*confirmed* when the goal-constants labeller (no language model) labels both steps of the move and its two labels
differ; 7.0% of the 7,781 pilot proofs have a confirmed switch (10.4% when the constants labeller reads the target
only).  Chance: keep each proof's consensus switches and its number of constants-labeller switches on its
checkable moves (moves where the constants labeller labels both steps), and place the constants switches on the
checkable moves uniformly at random.  The probability that a proof then has no confirmed switch is hypergeometric,
``C(n - s, k) / C(n, k)`` (``n`` checkable moves, ``s`` checkable judge switches, ``k`` constants switches), so the
chance prevalence has a closed-form expectation; ``--perms`` seeded permutations give its Monte Carlo spread.  The
excess (observed minus chance, per proof, averaged) gets a proof-bootstrap interval on the headline's resamples.
The same expectation holds with the roles swapped (judge switches placed at random, constants switches kept),
because the hypergeometric probability is symmetric in ``s`` and ``k``.

**3. Step order.**  Whether source positions of tactics can be recovered from the data in this repository.

**4. Accuracy at switch and stay steps.**  The expert's sure steps (``results/gold_by_area/predictions_step.csv``),
split by stratum (switch endpoints A1, F1 against stays A0, F0), with Wilson and exact Clopper-Pearson intervals and
a proof-cluster bootstrap of the difference (two steps of a sampled pair share a proof).

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``goal_tree_split.csv``, ``chance.csv``, ``accuracy.csv``,
``rechecks.{pdf,png}`` (and ``--figures/fig_rechecks.pdf``).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import gammaln
from scipy.stats import beta

from . import confound as cf
from .context_free import interval, proof_bootstrap

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_EXTRA = "data/repro/error_persistence"
DEFAULT_CONSTANTS = "results/goal-constants/pilot_labels.parquet"
DEFAULT_PREDICTIONS = "results/gold_by_area/predictions_step.csv"
DEFAULT_GOAL_TREE = "results/robustness/goal_tree/summary.json"
DEFAULT_OUT = "results/robustness/rechecks"
DEFAULT_FIGURES = "paper/figures"
LABELLINGS = ("consensus", "batched", "one_goal_bare")
NAMES = {"consensus": "Claude consensus", "batched": "StepFun, whole proof",
         "one_goal_bare": "StepFun, one goal, names hidden"}
RELATIONS = ("moves", "moves_edge", "moves_not_edge", "moves_same", "moves_focus", "tree_edges", "siblings")
REL_NAMES = {"moves": "trace moves (all)", "moves_edge": "trace moves that are tree edges",
             "moves_not_edge": "trace moves that are not tree edges", "moves_same": "same-goal moves",
             "moves_focus": "focus changes", "tree_edges": "tree edges (tree distance)",
             "siblings": "siblings (tree distance)"}


# --------------------------------------------------------------------------- 1. goal-tree split


def _slice_matrices(M: dict, rows: np.ndarray) -> dict:
    return {"Xf": M["Xf"][rows], "Xt": M["Xt"][rows], "B": M["B"][rows], "bsize": M["bsize"][rows],
            "thash": M["thash"][rows]}


def tree_split(st: pd.DataFrame, T: pd.DataFrame, trans: np.ndarray, label: np.ndarray, M: dict,
               universe: np.ndarray, W: np.ndarray) -> dict:
    """Pairs, cells and per-proof matched-ratio parts of every relation for one labelling.  ``st``, ``T``,
    ``trans`` and the rows of ``M`` are aligned; ``W`` is ``(B, len(universe))``.  Per-proof parts are returned
    on the universe's proof index so that labellings can be contrasted on the same resamples."""
    from . import goal_tree as gt
    from .goal_focus import move_kinds

    LT = gt.LabelledTree(T, label)
    P = LT.P
    pu = np.searchsorted(universe, LT.proof_ids)
    assert np.all(universe[pu] == LT.proof_ids)
    Wp = W[:, pu]
    real_edge = (LT.cpar >= 0) & LT.real
    i, j, d, sib, lag, tr = gt.union_pairs(LT)
    content = gt.Content(M)
    content.fit(LT.rows[i[tr]], LT.rows[j[tr]])
    cell = content.cells(LT.rows[i], LT.rows[j], own_edges=False)
    proof = LT.pidx[i]
    sw = (LT.y[i] != LT.y[j]).astype(np.int8)
    edge = (d == 1) & real_edge[j] & (LT.cpar[j] == i)
    move = tr & (lag == 1)
    kind = np.full(len(i), "", dtype=object)
    kind[move] = move_kinds(trans, LT.rows[i[move]], LT.rows[j[move]])
    trace_far = tr & (lag >= gt.FAR_MIN)
    tree_far = (d >= gt.FAR_MIN) & (d <= gt.MAX_TREE)
    rel = {"moves": (move, trace_far), "moves_edge": (move & edge, trace_far),
           "moves_not_edge": (move & ~edge, trace_far), "moves_same": (move & (kind == "same"), trace_far),
           "moves_focus": (move & (kind != "same") & (kind != ""), trace_far), "tree_edges": (edge, tree_far),
           "siblings": ((d == 2) & sib, tree_far)}
    out = {"labelled_steps": int(len(LT.rows)), "proofs": int(P), "moves": int(move.sum()),
           "share_moves_tree_edges": float((move & edge).sum() / max(move.sum(), 1)),
           "share_switches_on_tree_edges": float(sw[move & edge].sum() / max(sw[move].sum(), 1)),
           "share_moves_same_goal": float((move & (kind == "same")).sum() / max(move.sum(), 1)),
           "relations": {}, "_parts": {}}
    for name, (a, f) in rel.items():
        res = cf.matched_ratio(sw, np.where(a, 1, gt.FAR_MIN), cell, proof, P, adj=a, far=f, W=Wp)
        A, N, F = res["_per_proof"][:3]
        n = np.bincount(proof[a], minlength=P).astype(float)
        s = np.bincount(proof[a], weights=sw[a].astype(float), minlength=P)
        out["relations"][name] = {"pairs": int(a.sum()), "switch_rate": float(s.sum() / max(n.sum(), 1)),
                                  "switch_rate_ci": interval((Wp @ s) / (Wp @ n)),
                                  "matched_pairs": res["n_adjacent_matched"], "coverage": res["coverage"],
                                  "rho": res["ratio_wp"], "rho_ci": res.get("ratio_wp_ci")}
        Au, Fu = np.zeros(len(universe)), np.zeros(len(universe))
        Au[pu], Fu[pu] = A, F
        out["_parts"][name] = (Au, Fu)
    return out


def contrast(W: np.ndarray, p1: tuple, p0: tuple) -> dict:
    """``rho(p1) - rho(p0)`` from per-proof parts on the same resamples."""
    (A1, F1), (A0, F0) = p1, p0
    with np.errstate(invalid="ignore", divide="ignore"):
        b = (W @ A1) / (W @ F1) - (W @ A0) / (W @ F0)
    return {"value": float(A1.sum() / F1.sum() - A0.sum() / F0.sum()), "ci": interval(b)}


def load_tree_data(labels: str, steps: str, extra: str, log=print) -> dict:
    """The pilot steps (with states and consensus), the StepFun labels on the 982 proofs it labelled whole, the
    goal trees and transitions of those proofs, and the goal-similarity matrices sliced to their rows."""
    from . import goal_tree as gt
    from .goal_focus import load, transitions
    from .noise_lag import STEP, _step_labels

    full = load(labels, steps)
    f = Path(extra) / "step_one_goal_bare_labels.parquet"
    bat = _step_labels(f, "#batched", "batched")
    bare = _step_labels(f, "#one_goal_bare", "one_goal_bare")
    proofs = np.sort(bat.proof_id.unique())
    log(f"  {len(proofs)} proofs with whole-proof StepFun labels ({STEP})")
    M = cf.build_matrices(full, log)
    keep = np.flatnonzero(full.proof_id.isin(set(proofs)).to_numpy())
    st = full.iloc[keep].reset_index(drop=True)
    st = st.merge(bat, on=["proof_id", "step"], how="left").merge(bare, on=["proof_id", "step"], how="left")
    assert len(st) == len(keep)
    Ms = _slice_matrices(M, keep)
    T = gt.build_tree(st, log)
    trans = transitions(st)
    return {"st": st, "T": T, "trans": trans, "M": Ms, "proofs": proofs}


def goal_tree_part(D: dict, n_boot: int, seed: int, log=print) -> dict:
    st, universe = D["st"], D["proofs"]
    W = proof_bootstrap(len(universe), n_boot, seed)
    common = st[list(LABELLINGS)].notna().all(axis=1).to_numpy()
    res: dict = {"n_proofs": int(len(universe)), "n_common_steps": int(common.sum()),
                 "labelled_steps": {k: int(st[k].notna().sum()) for k in LABELLINGS}}
    parts = {}
    rows = []
    for pop in ("own", "common"):
        for k in LABELLINGS:
            lab = st[k].to_numpy(object)
            if pop == "common":
                lab = np.where(common, lab, None)
            log(f"  {pop} steps: {k}")
            r = tree_split(st, D["T"], D["trans"], lab, D["M"], universe, W)
            parts[(pop, k)] = r.pop("_parts")
            gap = contrast(W, parts[(pop, k)]["moves_not_edge"], parts[(pop, k)]["moves_edge"])
            gap_focus = contrast(W, parts[(pop, k)]["moves_focus"], parts[(pop, k)]["moves_same"])
            r["gap_not_edge_minus_edge"] = gap
            r["gap_focus_minus_same"] = gap_focus
            res[f"{pop}:{k}"] = r
            for name in RELATIONS:
                x = r["relations"][name]
                rows.append({"steps": pop, "labelling": k, "relation": name, "pairs": x["pairs"],
                             "switch_rate": x["switch_rate"], "rho": x["rho"],
                             "rho_lo": (x["rho_ci"] or [np.nan, np.nan])[0],
                             "rho_hi": (x["rho_ci"] or [np.nan, np.nan])[1], "coverage": x["coverage"]})
            log(f"    edge {r['relations']['moves_edge']['rho']:.3f} not {r['relations']['moves_not_edge']['rho']:.3f}"
                f" same {r['relations']['moves_same']['rho']:.3f} focus {r['relations']['moves_focus']['rho']:.3f}")
    # paired contrasts between labellings: the not-edge minus edge gap of one-goal against whole-proof, etc.
    cmp = {}
    for pop in ("own", "common"):
        for a, b in (("one_goal_bare", "batched"), ("batched", "consensus"), ("one_goal_bare", "consensus")):
            pa, pb = parts[(pop, a)], parts[(pop, b)]
            with np.errstate(invalid="ignore", divide="ignore"):
                def g(p, hi, lo):
                    return (W @ p[hi][0]) / (W @ p[hi][1]) - (W @ p[lo][0]) / (W @ p[lo][1])
                ba = g(pa, "moves_not_edge", "moves_edge") - g(pb, "moves_not_edge", "moves_edge")
                bf = g(pa, "moves_focus", "moves_same") - g(pb, "moves_focus", "moves_same")
            va = res[f"{pop}:{a}"]["gap_not_edge_minus_edge"]["value"] - res[f"{pop}:{b}"]["gap_not_edge_minus_edge"]["value"]
            vf = res[f"{pop}:{a}"]["gap_focus_minus_same"]["value"] - res[f"{pop}:{b}"]["gap_focus_minus_same"]["value"]
            cmp[f"{pop}:{a}-{b}"] = {
                "edge_ratio": contrast(W, pa["moves_edge"], pb["moves_edge"]),
                "not_edge_ratio": contrast(W, pa["moves_not_edge"], pb["moves_not_edge"]),
                "gap_difference": {"value": float(va), "ci": interval(ba)},
                "focus_gap_difference": {"value": float(vf), "ci": interval(bf)}}
    res["contrasts"] = cmp
    res["_rows"] = rows
    return res


# --------------------------------------------------------------------------- 2. chance baseline


def p_none(n: np.ndarray, s: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Probability that ``k`` positions drawn without replacement from ``n`` miss ``s`` fixed positions."""
    n, s, k = (np.asarray(x, float) for x in (n, s, k))
    ok = (n - s) >= k
    with np.errstate(invalid="ignore"):
        lg = gammaln(n - s + 1) - gammaln(n - s - k + 1) - gammaln(n + 1) + gammaln(n - k + 1)
    return np.where(ok, np.exp(np.where(ok, lg, 0.0)), 0.0)


def move_table(labels: str, steps: str, constants: str) -> tuple[pd.DataFrame, dict]:
    """Consecutive consensus moves of proofs with two or more consensus steps (as ``judge_free_agree``), with the
    judge switch, whether the move is checkable, and the constants switch for each constants variant."""
    from .bridges import read_table
    from .headline_checks import KEY, label_column, paired_labels
    from .judge_free_agree import constant_labels, nones

    st = read_table(steps)[["proof_id", "step"]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    p = st[KEY].merge(paired_labels(labels), on=KEY, how="left")
    cons = nones(label_column(p, "consensus", None)).to_numpy(object)
    ks = {"main": constant_labels(st, constants).to_numpy(object),
          "target": constant_labels(st, constants, column="const_target").to_numpy(object)}
    rows = np.flatnonzero(pd.notna(cons))
    pid = st.proof_id.to_numpy()[rows]
    cnt = pd.Series(pid).map(pd.Series(pid).value_counts()).to_numpy()
    rows, pid = rows[cnt >= 2], pid[cnt >= 2]
    same = pid[1:] == pid[:-1]
    i, j = rows[:-1][same], rows[1:][same]
    mv = pd.DataFrame({"proof_id": pid[1:][same], "csw": cons[i] != cons[j]})
    for name, k in ks.items():
        known = pd.notna(k[i]) & pd.notna(k[j])
        mv[f"known_{name}"] = known
        mv[f"ksw_{name}"] = known & (k[i] != k[j])
    return mv, {"proofs": np.unique(pid)}


def chance_part(mv: pd.DataFrame, universe: np.ndarray, n_boot: int, n_perm: int, seed: int, log=print) -> dict:
    from .headline_checks import boot_weights

    P = len(universe)
    pidx = np.searchsorted(universe, mv.proof_id.to_numpy())
    W = boot_weights(P, n_boot, seed)                 # the headline's resamples (judge_free_agree uses these)
    Ws = W.sum(1)
    out = {"n_proofs": int(P), "n_moves": int(len(mv)), "n_boot": n_boot, "n_perm": n_perm}
    rows = []
    rng = np.random.default_rng([seed, 14])
    for var in ("main", "target"):
        known = mv[f"known_{var}"].to_numpy()
        ksw = mv[f"ksw_{var}"].to_numpy()
        csw = mv.csw.to_numpy()
        pp = lambda x: np.bincount(pidx, weights=np.asarray(x, float), minlength=P)  # noqa: E731
        n = pp(known)
        s = pp(known & csw)
        k = pp(ksw)
        conf = pp(known & csw & ksw)
        has = (conf > 0).astype(float)
        pc = 1 - p_none(n, s, k)                       # chance probability of at least one confirmed switch
        obs = float(has.mean())
        exp = float(pc.mean())
        exc = has - pc
        # Monte Carlo: place each proof's constants switches on its checkable moves at random
        order = np.lexsort((np.arange(len(mv)), pidx))
        kn = order[known[order]]                        # checkable moves, grouped by proof
        g = pidx[kn]
        start = np.r_[0, np.flatnonzero(g[1:] != g[:-1]) + 1]
        size = np.diff(np.r_[start, len(g)])
        gp = g[start]
        kk = k[gp].astype(np.int64)
        csw_kn = csw[kn]
        draws = np.empty(n_perm)
        conf_rate = np.empty(n_perm)
        for r in range(n_perm):
            u = rng.random(len(kn))
            # rank of each move within its proof by a random key: the k smallest get a constants switch
            o = np.lexsort((u, g))
            rank = np.empty(len(kn), np.int64)
            rank[o] = np.arange(len(kn)) - np.repeat(start, size)
            pick = rank < np.repeat(kk, size)
            hit = np.bincount(g, weights=(pick & csw_kn).astype(float), minlength=P)
            draws[r] = float((hit > 0).mean())
            conf_rate[r] = float(hit.sum() / max(s.sum(), 1))
        ns = s.sum()
        with np.errstate(invalid="ignore", divide="ignore"):
            move_obs = (W @ conf) / (W @ s)
            move_exp = (W @ (s * np.divide(k, n, out=np.zeros(P), where=n > 0))) / (W @ s)
        r = {"variant": var, "observed": obs, "observed_ci": interval((W @ has) / Ws),
             "chance": exp, "chance_ci_bootstrap": interval((W @ pc) / Ws),
             "chance_mc_mean": float(draws.mean()), "chance_mc_range": interval(draws),
             "excess": float(exc.mean()), "excess_ci": interval((W @ exc) / Ws),
             "ratio": obs / exp, "ratio_ci": interval((W @ has) / (W @ pc)),
             "share_mc_at_least_observed": float((draws >= obs).mean()),
             "proofs_with_checkable_switch": float((s > 0).mean()),
             "proofs_with_checkable_switch_and_constants_switch": float(((s > 0) & (k > 0)).mean()),
             "move_confirm": float(conf.sum() / ns), "move_confirm_ci": interval(move_obs),
             "move_chance": float((s * np.divide(k, n, out=np.zeros(P), where=n > 0)).sum() / ns),
             "move_chance_ci": interval(move_exp), "move_chance_mc_mean": float(conf_rate.mean())}
        out[var] = r
        rows.append({k2: v for k2, v in r.items() if not isinstance(v, list)})
        log(f"  {var}: observed {obs:.4f} chance {exp:.4f} (MC {draws.mean():.4f}) excess {r['excess']:.4f} "
            f"{r['excess_ci']}")
        out[f"_draws_{var}"] = draws
    out["_rows"] = rows
    return out


# --------------------------------------------------------------------------- 3. step order


def order_status(steps: str, goal_tree_summary: str) -> dict:
    cols = list(pd.read_parquet(steps).columns)
    S = json.loads(Path(goal_tree_summary).read_text()) if Path(goal_tree_summary).exists() else {}
    o = S.get("order", {}).get("all", {}).get("judges", {})
    pick = {h: {"rho": o.get(h, {}).get("rho"), "rho_ci": o.get(h, {}).get("rho_ci")} for h in
            ("trace", "author", "dfs_trace_children")}
    pick["random_sibling_mean"] = {"rho": o.get("null_rho"), "rho_ci": o.get("null_rho_ci")}
    pick["trace_minus_author"] = o.get("trace_minus_author_rho")
    return {"step_columns": cols, "has_positions": any(c in cols for c in ("pos", "start", "end", "line")),
            "orders_from_goal_tree": pick}


# --------------------------------------------------------------------------- 4. accuracy at switches and stays


def wilson(k: float, n: float, z: float = 1.959964) -> list[float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [float(c - h), float(c + h)]


def clopper_pearson(k: int, n: int, a: float = 0.05) -> list[float]:
    lo = beta.ppf(a / 2, k, n - k + 1) if k > 0 else 0.0
    hi = beta.ppf(1 - a / 2, k + 1, n - k) if k < n else 1.0
    return [float(lo), float(hi)]


def accuracy_part(predictions: str, n_boot: int, seed: int) -> dict:
    p = pd.read_csv(predictions, dtype={"expert": str, "pred": str, "unsure": str, "stratum": str})
    p = p[(p.unsure.astype(str) == "0") & p.expert.notna() & p.pred.notna()].copy()
    p["kind"] = np.where(p.stratum.isin(["A1", "F1"]), "switch", "stay")
    out, rows = {}, []
    for j in ("claude", "step_one_goal"):
        g = p[p.judge == j]
        ok = (g.expert == g.pred).to_numpy()
        u, inv = np.unique(g.proof_id.to_numpy(), return_inverse=True)
        W = proof_bootstrap(len(u), n_boot, seed)
        res = {}
        parts = {}
        for kd in ("stay", "switch"):
            m = (g.kind == kd).to_numpy()
            kk, nn = int(ok[m].sum()), int(m.sum())
            c = np.bincount(inv[m], weights=ok[m].astype(float), minlength=len(u))
            t = np.bincount(inv[m], minlength=len(u)).astype(float)
            parts[kd] = (c, t)
            with np.errstate(invalid="ignore", divide="ignore"):
                b = (W @ c) / (W @ t)
            res[kd] = {"n": nn, "correct": kk, "accuracy": kk / nn, "wilson": wilson(kk, nn),
                       "clopper_pearson": clopper_pearson(kk, nn), "bootstrap": interval(b),
                       "proofs": int((t > 0).sum())}
            rows.append({"judge": j, "kind": kd, "n": nn, "correct": kk, "accuracy": kk / nn,
                         "wilson_lo": res[kd]["wilson"][0], "wilson_hi": res[kd]["wilson"][1],
                         "cp_lo": res[kd]["clopper_pearson"][0], "cp_hi": res[kd]["clopper_pearson"][1],
                         "boot_lo": res[kd]["bootstrap"][0], "boot_hi": res[kd]["bootstrap"][1]})
        (cs, ts), (cw, tw) = parts["stay"], parts["switch"]
        with np.errstate(invalid="ignore", divide="ignore"):
            bd = (W @ cs) / (W @ ts) - (W @ cw) / (W @ tw)
        res["stay_minus_switch"] = {"value": res["stay"]["accuracy"] - res["switch"]["accuracy"], "ci": interval(bd)}
        res["proofs"] = int(len(u))
        out[j] = res
    out["_rows"] = rows
    return out


# --------------------------------------------------------------------------- report


def _c(c, d=3, pct=False):
    if c is None or c[0] is None or not np.isfinite(c[0]):
        return "–"
    f = 100 if pct else 1
    return f"[{f * c[0]:.{d}f}, {f * c[1]:.{d}f}]"


def markdown(S: dict) -> str:
    G, C, O, A = S["goal_tree"], S["chance"], S["order"], S["accuracy"]
    L = ["# Four checks: goal-tree split with StepFun labels, chance baseline of the judge-free confirmations, "
         "step order, accuracy at switches", "", S["inputs"], ""]
    L += ["## Headline", ""] + [f"- {h}" for h in S["headline"]] + [""]
    L += ["## 1. Goal-tree split with StepFun labels", "",
          f"{G['n_proofs']} proofs (those StepFun labelled whole). Labelled steps: "
          + ", ".join(f"{NAMES[k]} {v}" for k, v in G["labelled_steps"].items())
          + f"; all three label {G['n_common_steps']} steps. rho_wp = adjacent pairs of the kind against pairs 3 to 10 "
          "labelled positions apart (tree relations: 3 to 10 tree edges apart) of the same proof in the same 'all three' "
          "goal-similarity cell; not classifier-adjusted. 95% proof-bootstrap intervals (same resamples for every labelling).", ""]
    for pop, title in (("own", "each labelling on its own labelled steps"), ("common", "the steps all three label")):
        L += [f"### {title}", "",
              "| labelling | relation | pairs | switch rate | rho_wp [95% CI] | coverage |", "|---|---|---|---|---|---|"]
        for k in LABELLINGS:
            r = G[f"{pop}:{k}"]
            for name in RELATIONS:
                x = r["relations"][name]
                L.append(f"| {NAMES[k]} | {REL_NAMES[name]} | {x['pairs']} | {x['switch_rate']:.3f} | "
                         f"{x['rho']:.3f} {_c(x['rho_ci'])} | {x['coverage']:.1%} |")
        L += ["", "| labelling | moves | share of moves that are tree edges | share of switches on tree edges | "
              "share of same-goal moves | not-edge minus edge rho [95% CI] | focus minus same-goal rho [95% CI] |",
              "|---|---|---|---|---|---|---|"]
        for k in LABELLINGS:
            r = G[f"{pop}:{k}"]
            L.append(f"| {NAMES[k]} | {r['moves']} | {r['share_moves_tree_edges']:.1%} | "
                     f"{r['share_switches_on_tree_edges']:.1%} | {r['share_moves_same_goal']:.1%} | "
                     f"{r['gap_not_edge_minus_edge']['value']:+.3f} {_c(r['gap_not_edge_minus_edge']['ci'])} | "
                     f"{r['gap_focus_minus_same']['value']:+.3f} {_c(r['gap_focus_minus_same']['ci'])} |")
        L += ["", "Paired contrasts between labellings (first minus second, same resamples):", "",
              "| contrast | edge rho | not-edge rho | gap (not edge minus edge) | gap (focus minus same goal) |",
              "|---|---|---|---|---|"]
        for key, v in G["contrasts"].items():
            if not key.startswith(pop + ":"):
                continue
            a, b = key.split(":")[1].split("-")
            L.append(f"| {NAMES[a]} minus {NAMES[b]} | {v['edge_ratio']['value']:+.3f} {_c(v['edge_ratio']['ci'])} | "
                     f"{v['not_edge_ratio']['value']:+.3f} {_c(v['not_edge_ratio']['ci'])} | "
                     f"{v['gap_difference']['value']:+.3f} {_c(v['gap_difference']['ci'])} | "
                     f"{v['focus_gap_difference']['value']:+.3f} {_c(v['focus_gap_difference']['ci'])} |")
        L.append("")
    ref = G.get("classifier_reference", {})
    if ref:
        L += ["Reference (results/robustness/goal_tree, all 7,781 pilot proofs): the goal-only classifier, which labels each "
              "goal on its own, and the Claude consensus on the same pairs:", "",
              "| relation | goal-only classifier rho [95% CI] | Claude consensus rho [95% CI] |", "|---|---|---|"]
        for name in ("trace moves that are tree edges", "trace moves that are not tree edges", "tree edges",
                     "siblings (first steps of two child subtrees)"):
            if name in ref:
                x = ref[name]
                L.append(f"| {name} | {x['rho']:.3f} {_c(x['rho_ci'])} | {x['judges_rho']:.3f} {_c(x['judges_rho_ci'])} |")
        L.append("")
    L += ["## 2. Chance baseline for the judge-free confirmations", "",
          f"{C['n_proofs']} proofs with two or more consensus steps, {C['n_moves']} moves. Chance: each proof keeps its "
          "consensus switches and its number of constants-labeller switches on checkable moves; the constants switches "
          "are placed on the checkable moves at random (closed-form hypergeometric expectation; "
          f"{C['n_perm']} seeded permutations for the Monte Carlo spread). Intervals: 95% proof bootstrap, "
          f"{C['n_boot']} resamples, seed {S['seed']} (the headline's).", "",
          "| constants labeller reads | observed prevalence [95% CI] | chance prevalence [95% CI] | chance, Monte Carlo mean "
          "[2.5-97.5% of permutations] | excess, points [95% CI] | observed / chance [95% CI] | permutations at or above observed |",
          "|---|---|---|---|---|---|---|"]
    for var, nm in (("main", "whole goal (`const_main`)"), ("target", "target only (`const_target`)")):
        r = C[var]
        L.append(f"| {nm} | {100 * r['observed']:.1f}% {_c(r['observed_ci'], 1, True)} | {100 * r['chance']:.1f}% "
                 f"{_c(r['chance_ci_bootstrap'], 1, True)} | {100 * r['chance_mc_mean']:.2f}% {_c(r['chance_mc_range'], 2, True)} | "
                 f"{100 * r['excess']:+.1f} {_c(r['excess_ci'], 1, True)} | {r['ratio']:.2f} {_c(r['ratio_ci'], 2)} | "
                 f"{r['share_mc_at_least_observed']:.3f} |")
    L += ["", "Move level (as in `judge_free_agree`): share of checkable judge switches the constants labeller also "
          "switches at, against its own switch rate on the proof's checkable moves weighted by the proof's judge switches:", "",
          "| constants labeller reads | confirmed share of checkable switches [95% CI] | chance [95% CI] | chance, Monte Carlo |",
          "|---|---|---|---|"]
    for var, nm in (("main", "whole goal"), ("target", "target only")):
        r = C[var]
        L.append(f"| {nm} | {100 * r['move_confirm']:.1f}% {_c(r['move_confirm_ci'], 1, True)} | {100 * r['move_chance']:.1f}% "
                 f"{_c(r['move_chance_ci'], 1, True)} | {100 * r['move_chance_mc_mean']:.1f}% |")
    L += ["", f"Proofs with a checkable judge switch: {100 * C['main']['proofs_with_checkable_switch']:.1f}% (whole goal), "
          f"{100 * C['target']['proofs_with_checkable_switch']:.1f}% (target only); of all proofs, those with both a checkable "
          f"judge switch and a constants switch: {100 * C['main']['proofs_with_checkable_switch_and_constants_switch']:.1f}% and "
          f"{100 * C['target']['proofs_with_checkable_switch_and_constants_switch']:.1f}%. The chance prevalence is "
          "the same with the roles swapped (judge switches placed at random), since the hypergeometric probability "
          "is symmetric in the two counts.", ""]
    L += ["## 3. Step order", "",
          f"Columns of `pilot_steps.parquet`: {', '.join(O['step_columns'])}. Source positions present: "
          f"{'yes' if O['has_positions'] else 'no'}.", ""]
    L += O["text"] + [""]
    L += ["## 4. Accuracy at switch endpoints and at stays (expert's sure steps)", "",
          "Source: `results/gold_by_area/predictions_step.csv` (strata A1, F1 are switch endpoints; A0, F0 stays). "
          f"Bootstrap: 95% percentile over the {A['claude']['proofs']} proofs of these steps (a sampled pair's two steps share a proof).", "",
          "| judge | kind | correct / n | accuracy | Wilson | exact (Clopper-Pearson) | proof bootstrap |",
          "|---|---|---|---|---|---|---|"]
    for j, nm in (("claude", "Claude consensus"), ("step_one_goal", "StepFun, one goal")):
        for kd in ("stay", "switch"):
            r = A[j][kd]
            L.append(f"| {nm} | {kd} | {r['correct']} / {r['n']} | {r['accuracy']:.3f} | {_c(r['wilson'])} | "
                     f"{_c(r['clopper_pearson'])} | {_c(r['bootstrap'])} |")
        d = A[j]["stay_minus_switch"]
        L.append(f"| {nm} | stay minus switch | | {d['value']:+.3f} | | | {_c(d['ci'])} |")
    L += ["", f"Run time {S['seconds']:.0f} s."]
    return "\n".join(L) + "\n"


def headline(S: dict) -> list[str]:
    G, C, A = S["goal_tree"], S["chance"], S["accuracy"]
    H = []
    for pop, nm in (("own", "own steps"), ("common", "common steps")):
        for k in LABELLINGS:
            r = G[f"{pop}:{k}"]["relations"]
            g = G[f"{pop}:{k}"]["gap_not_edge_minus_edge"]
            H.append(f"{NAMES[k]} ({nm}): rho_wp {r['moves_edge']['rho']:.3f} {_c(r['moves_edge']['rho_ci'])} on trace "
                     f"moves that are tree edges, {r['moves_not_edge']['rho']:.3f} {_c(r['moves_not_edge']['rho_ci'])} on "
                     f"the others (gap {g['value']:+.3f} {_c(g['ci'])}); same goal {r['moves_same']['rho']:.3f} "
                     f"{_c(r['moves_same']['rho_ci'])}, focus change {r['moves_focus']['rho']:.3f} "
                     f"{_c(r['moves_focus']['rho_ci'])}.")
    for var, nm in (("main", "whole goal"), ("target", "target only")):
        r = C[var]
        H.append(f"Judge-free confirmations ({nm}): {100 * r['observed']:.1f}% {_c(r['observed_ci'], 1, True)} of proofs "
                 f"against {100 * r['chance']:.1f}% by chance placement; excess {100 * r['excess']:+.1f} points "
                 f"{_c(r['excess_ci'], 1, True)}, ratio {r['ratio']:.2f} {_c(r['ratio_ci'], 2)}.")
    a = A["claude"]
    H.append(f"Claude consensus accuracy on the expert's sure steps: stays {a['stay']['accuracy']:.3f} "
             f"(exact {_c(a['stay']['clopper_pearson'])}), switch endpoints {a['switch']['accuracy']:.3f} "
             f"(exact {_c(a['switch']['clopper_pearson'])}); difference {a['stay_minus_switch']['value']:+.3f} "
             f"{_c(a['stay_minus_switch']['ci'])} (proof bootstrap).")
    return H


# --------------------------------------------------------------------------- figure


def draw(S: dict, out: Path, figures) -> None:
    import matplotlib.pyplot as plt

    from . import style

    G, C, A = S["goal_tree"], S["chance"], S["accuracy"]
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.7), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.5, 1, 1]})
        ax = axes[0]
        rels = [("moves_edge", "Tree edge"), ("moves_not_edge", "Not tree edge"), ("moves_same", "Same goal"),
                ("moves_focus", "Focus change")]
        roles = {"consensus": "result", "batched": "baseline", "one_goal_bare": "control"}
        for li, k in enumerate(LABELLINGS):
            col, mk = style.ROLE[roles[k]]
            for ri, (rel, _) in enumerate(rels):
                x = G[f"common:{k}"]["relations"][rel]
                y = ri + (li - 1) * 0.22
                c = x["rho_ci"]
                ax.errorbar(x["rho"], -y, xerr=[[x["rho"] - c[0]], [c[1] - x["rho"]]], fmt=mk, color=col, ms=4,
                            lw=1.0, capsize=1.5, label=NAMES[k] if ri == 0 else None)
        ax.axvline(1, **style.REFERENCE_LINE)
        ax.set_yticks([-r for r in range(len(rels))], [r[1] for r in rels])
        ax.set_xlabel(r"$\rho_{\mathrm{wp}}$ (common steps)")
        ax.set_ylim(-len(rels) + 0.4, 0.6)
        ax = axes[1]
        for xi, (var, nm) in enumerate((("main", "Whole goal"), ("target", "Target only"))):
            r = C[var]
            d = C[f"_draws_{var}"]
            ax.scatter(np.full(len(d), xi - 0.12) + np.random.default_rng(xi).uniform(-0.05, 0.05, len(d)), 100 * d,
                       s=2, color=style.COLORS["gray_light"], zorder=1, label="Chance placement" if xi == 0 else None)
            col, mk = style.ROLE["result"]
            ax.errorbar(xi + 0.12, 100 * r["observed"], yerr=[[100 * (r["observed"] - r["observed_ci"][0])],
                                                             [100 * (r["observed_ci"][1] - r["observed"])]],
                        fmt=mk, color=col, ms=4, capsize=2, label="Observed" if xi == 0 else None)
        ax.set_xticks([0, 1], ["Whole\ngoal", "Target\nonly"])
        ax.set_xlim(-0.5, 1.5)
        ax.set_ylabel("Proofs with a confirmed\nswitch (%)")
        ax.set_ylim(top=13)
        ax.legend(frameon=False, loc="upper left", fontsize=6)
        ax = axes[2]
        for xi, (j, nm) in enumerate((("claude", "Claude"), ("step_one_goal", "StepFun,\none goal"))):
            for dk, (kd, role) in enumerate((("stay", "baseline"), ("switch", "result"))):
                r = A[j][kd]
                col, mk = style.ROLE[role]
                lo, hi = r["clopper_pearson"]
                ax.errorbar(xi + (dk - 0.5) * 0.25, r["accuracy"], yerr=[[r["accuracy"] - lo], [hi - r["accuracy"]]],
                            fmt=mk, color=col, ms=4, capsize=2,
                            label=("Stay steps" if kd == "stay" else "Switch endpoints") if xi == 0 else None)
        ax.set_xticks([0, 1], ["Claude", "StepFun\none goal"], fontsize=7)
        ax.set_xlim(-0.6, 1.6)
        ax.set_ylim(0.3, 1.0)
        ax.set_ylabel("Accuracy against\nthe expert")
        ax.legend(frameon=False, loc="lower left", fontsize=6)
        h, lb = axes[0].get_legend_handles_labels()
        fig.legend(h, lb, loc="outside upper center", ncol=3, frameon=False, fontsize=7)
        style.panel_labels(axes, xs=[-0.45, -0.42, -0.42])
    stems = [out / "rechecks"]
    if figures:
        stems.append(Path(figures) / "fig_rechecks")
    for s in stems:
        style.save(fig, s, png=s.parent == out)
    plt.close(fig)


# --------------------------------------------------------------------------- run


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return o


ORDER_TEXT = [
    "The pilot step table keeps, per tactic, the proof, the step index in LeanDojo's trace, the theorem, the file, "
    "the tactic text and the printed states before and after; it has no source position. LeanDojo Benchmark 4's "
    "JSON (the input of `markov-lean build-data`, `data.py`) gives each theorem a start and end position in its file "
    "but each traced tactic only `tactic`, `annotated_tactic`, `state_before` and `state_after`; the per-tactic "
    "positions exist only in a traced Mathlib repository (LeanDojo's `TracedTactic` start and end), which is not in "
    "this repository, and no Mathlib source checkout is here either (`mathlib_files.csv.gz` has per-file metadata, "
    "not text). So a source-order rho_wp needs a new extraction (re-tracing Mathlib at the benchmark commit, or "
    "matching each tactic's text inside its theorem's source span) and is not computed here.",
    "What exists: the three orders of `goal_tree` (results/robustness/goal_tree/summary.json), all on the Claude "
    "consensus of the 7,781 pilot proofs:",
]


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, extra=DEFAULT_EXTRA, constants=DEFAULT_CONSTANTS,
        predictions=DEFAULT_PREDICTIONS, goal_tree_summary=DEFAULT_GOAL_TREE, out=DEFAULT_OUT,
        figures=DEFAULT_FIGURES, *, n_boot: int = 2000, n_perm: int = 1000, seed: int = 0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    S: dict = {"seed": seed, "n_boot": n_boot, "n_perm": n_perm}
    log("1. goal-tree split with StepFun labels")
    D = load_tree_data(labels, steps, extra, log)
    G = goal_tree_part(D, n_boot, seed, log)
    del D
    if Path(goal_tree_summary).exists():
        gs = json.loads(Path(goal_tree_summary).read_text())
        G["classifier_reference"] = {r["relation"]: {"rho": r.get("classifier_rho"), "rho_ci": r.get("classifier_rho_ci"),
                                                     "judges_rho": r["rho"], "judges_rho_ci": r.get("rho_ci")}
                                     for r in gs.get("relations", [])}
    log("2. chance baseline")
    mv, info = move_table(labels, steps, constants)
    C = chance_part(mv, info["proofs"], n_boot, n_perm, seed, log)
    log("3. step order")
    O = order_status(steps, goal_tree_summary)
    oo = O["orders_from_goal_tree"]
    O["text"] = ORDER_TEXT + [
        f"- trace order (LeanDojo, the headline): {oo['trace']['rho']:.3f} {_c(oo['trace']['rho_ci'])}",
        f"- author order (depth first, each `have` body right after its `have`, inferred from the goal tree): "
        f"{oo['author']['rho']:.3f} {_c(oo['author']['rho_ci'])}",
        f"- depth first with children in trace order: {oo['dfs_trace_children']['rho']:.3f} "
        f"{_c(oo['dfs_trace_children']['rho_ci'])}",
        f"- mean of 200 random sibling orders: {oo['random_sibling_mean']['rho']:.3f} "
        f"{_c(oo['random_sibling_mean']['rho_ci'])}",
        f"- trace minus author: {oo['trace_minus_author']['value']:+.3f} {_c(oo['trace_minus_author']['ci'])}"]
    log("4. accuracy at switches and stays")
    A = accuracy_part(predictions, n_boot, seed)
    S.update({"goal_tree": G, "chance": C, "order": O, "accuracy": A})
    S["inputs"] = (f"Inputs: `{labels}`, `{steps}`, `{extra}/step_one_goal_bare_labels.parquet` (StepFun, "
                   f"stepfun-ai/step-5-preview), `{constants}`, `{predictions}`, `{goal_tree_summary}`. "
                   f"{n_boot} proof-bootstrap resamples, {n_perm} permutations, seed {seed}. No API call.")
    S["headline"] = headline(S)
    S["seconds"] = time.time() - t0
    pd.DataFrame(G["_rows"]).to_csv(out / "goal_tree_split.csv", index=False)
    pd.DataFrame(C["_rows"]).to_csv(out / "chance.csv", index=False)
    pd.DataFrame(A["_rows"]).to_csv(out / "accuracy.csv", index=False)
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    try:
        draw(S, out, figures)
    except Exception as e:  # figures never block the numbers
        log(f"figure failed: {e!r}")
    log(f"done in {S['seconds']:.0f}s")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--extra", default=DEFAULT_EXTRA)
    ap.add_argument("--constants", default=DEFAULT_CONSTANTS)
    ap.add_argument("--predictions", default=DEFAULT_PREDICTIONS)
    ap.add_argument("--goal-tree-summary", default=DEFAULT_GOAL_TREE)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--perms", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.extra, a.constants, a.predictions, a.goal_tree_summary, a.out, a.figures,
        n_boot=a.n_boot, n_perm=a.perms, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
