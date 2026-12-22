"""The headline numbers on the switches a judge-free labeller also sees.

    python -m markov_lean.judge_free_agree --out results/robustness/judge_free_agree --figures paper/figures

The paper's labels come from two language-model judges (Claude Haiku 5.5 and Claude Sonnet 5.5); a step
keeps an area where both give it the same two-digit MSC 2020 code (the *consensus*).  The goal-constants
labeller (``goal_constants``, column ``const_main`` of ``results/goal-constants/pilot_labels.parquet``)
names a step's area from the Mathlib home of the definitions its goal mentions, with no language model.
This module asks how much of the headline survives when a switch counts only where that labeller also
sees it.  Existing labels only: no API call, nothing refit.

Terms.  A *move* joins two consecutive consensus steps of one proof (lag 1 among consensus steps); a
*switch* is a move between two different consensus areas, a *stay* a move within one area.  A consensus
pair is *checkable* when the constants labeller labels both of its steps.  A switch is *confirmed* when
it is checkable and the constants labels differ too, *confirmed with the same codes* when the constants
labels equal the consensus at both steps, *unconfirmed* when it is checkable and the constants labels are
equal, and *uncheckable* otherwise.

1. **Confirmation at moves.**  Among checkable switches, the share the constants labeller confirms, any
   codes and the same codes; the same share among stays (the constants labeller's own switch rate where the
   judges stay); and a chance rate: each proof's judge switches placed on its checkable moves at random, so
   the constants labeller keeps its own order and each proof its own constants switch rate.
   By area pair for the most frequent pairs (Wilson intervals).
2. **Decomposing the matched ratio.**  ``rho_wp = sum A / sum F`` (``headline_checks.wp``: adjacent
   switches over the far switch share of the same proof x goal-similarity cell) is linear in the switch
   indicator, so the adjacent count ``A`` and the matched expectation ``F`` split exactly over the four
   kinds of switch.  Each kind gets its own ratio and its share of the order deficit ``F - A``.
3. **Headline numbers on agreed switches.**  Prevalence (share of proofs with at least one switch), switches
   per move (proofs weighted equally), the switch rate over its within-proof shuffle expectation, and
   ``rho_wp``, for: the consensus (the paper); confirmed switches on the consensus moves; confirmed with the
   same codes; the *triangulated* label (a step keeps an area only where the consensus and the constants
   label agree, so every move joins two agreed steps); a reference that keeps the same number of consensus
   steps per proof at random (the triangulated filter thins the sequence, which alone changes these
   numbers); and the constants labels alone on the consensus steps.
4. **Sensitivity.**  Sections 1-2 with the constants label kept only where its vote is clear (top-area share
   of the goal's definitions at least 0.75).

95% intervals are percentile bootstrap intervals over proofs (2,000 resamples, seed 0, the same proof
resamples as the headline), unless marked Wilson.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from .bridges import read_table
from .confound import build_matrices
from .headline_checks import KEY, PairSet, boot_weights, label_column, paired_labels, wp

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_CONSTANTS = "results/goal-constants/pilot_labels.parquet"
DEFAULT_OUT = "results/robustness/judge_free_agree"
CLEAR_SHARE = 0.75
KINDS = ("confirmed_same", "confirmed_other", "unconfirmed", "uncheckable")
KIND_NAMES = {"all": "all consensus switches (paper)", "confirmed": "confirmed, any codes",
              "confirmed_same": "confirmed, same codes", "confirmed_other": "confirmed, other codes",
              "unconfirmed": "unconfirmed (constants stay)", "uncheckable": "uncheckable (a constants label missing)"}


# --------------------------------------------------------------------------- helpers


def interval(b: np.ndarray) -> list[float]:
    b = np.asarray(b, float)
    b = b[np.isfinite(b)]
    return [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))] if len(b) else [float("nan")] * 2


def wilson(k: float, n: float, z: float = 1.959964) -> list[float]:
    if n <= 0:
        return [float("nan")] * 2
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [float(c - h), float(c + h)]


def ratio_ci(num: np.ndarray, den: np.ndarray, W: np.ndarray) -> dict:
    """Point and bootstrap interval of ``sum num / sum den`` from per-proof parts."""
    with np.errstate(invalid="ignore", divide="ignore"):
        b = (W @ num) / (W @ den)
    return {"value": float(num.sum() / den.sum()) if den.sum() > 0 else float("nan"), "ci": interval(b),
            "num": float(num.sum()), "den": float(den.sum())}


def per_proof(x: np.ndarray, proof: np.ndarray, P: int) -> np.ndarray:
    return np.bincount(proof, weights=np.asarray(x, float), minlength=P)


def constant_labels(st: pd.DataFrame, path, clear: bool = False, column: str = "const_main") -> pd.Series:
    c = read_table(path)[["proof_id", "step", column, "top_share"]].copy().rename(columns={column: "const_main"})
    c["proof_id"] = c.proof_id.astype(str)
    c["step"] = pd.to_numeric(c.step).astype("int64")
    m = st[KEY].merge(c.drop_duplicates(KEY), on=KEY, how="left")
    k = np.array([str(v).zfill(2) if pd.notna(v) and str(v) not in ("", "nan", "None") else None
                  for v in m.const_main.to_numpy(object)], dtype=object)
    if clear:
        k[~(m.top_share.fillna(0).to_numpy() >= CLEAR_SHARE)] = None
    return pd.Series(k, index=st.index, dtype=object)


def nones(x) -> pd.Series:
    """An object Series whose missing values are ``None`` (``Series.where(..., None)`` can leave NaN)."""
    a = np.array([v if pd.notna(v) else None for v in np.asarray(x, dtype=object)], dtype=object)
    return pd.Series(a, dtype=object)


# --------------------------------------------------------------------------- per-sequence summaries


def sequence_stats(st: pd.DataFrame, label: pd.Series, universe: np.ndarray, W: np.ndarray) -> dict:
    """Prevalence, switches per move and the switch rate over its within-proof shuffle expectation for one
    label column (proofs with 2+ labelled steps), with bootstrap intervals on the universe's resamples."""
    a = pd.DataFrame({"proof_id": st.proof_id.to_numpy(), "step": st.step.to_numpy(), "y": label.to_numpy(object)})
    a = a[a.y.notna()].sort_values(KEY)
    n = a.groupby("proof_id").y.transform("size")
    a = a[n >= 2]
    pid = a.proof_id.to_numpy()
    y = a.y.astype(str).to_numpy()
    same = pid[1:] == pid[:-1]
    sw = (y[1:] != y[:-1]) & same
    g = pd.Series(pid[1:][same]).value_counts()
    moves = g.reindex(np.unique(pid)).to_numpy(float)
    swp = pd.Series(sw[same], index=pid[1:][same]).groupby(level=0).sum().reindex(np.unique(pid)).to_numpy(float)
    cnt = a.groupby(["proof_id", "y"]).size()
    L = a.groupby("proof_id").size().reindex(np.unique(pid)).to_numpy(float)
    sq = (cnt * (cnt - 1)).groupby(level=0).sum().reindex(np.unique(pid)).to_numpy(float)
    exp = 1 - sq / (L * (L - 1))
    rate = swp / moves
    has = (swp > 0).astype(float)
    ids = np.unique(pid)
    idx = np.searchsorted(universe, ids)
    if not np.all(universe[np.minimum(idx, len(universe) - 1)] == ids):
        raise ValueError("proofs outside the universe")
    Wu = W[:, idx]
    tot = Wu.sum(1)
    out = {"n_proofs": int(len(ids)), "n_steps": int(len(a)), "moves": float(moves.sum()),
           "prevalence": float(has.mean()), "prevalence_ci": interval(Wu @ has / tot),
           "prevalence_universe": float(has.sum() / len(universe)),
           "prevalence_universe_ci": interval(Wu @ has / W.sum(1)),
           "switch_rate": float(rate.mean()), "switch_rate_ci": interval(Wu @ rate / tot),
           "shuffle_rate": float(exp.mean()), "shuffle_ratio": float(rate.mean() / exp.mean()),
           "shuffle_ratio_ci": interval((Wu @ rate) / (Wu @ exp))}
    return out


def rho(st, label, M, universe, W) -> tuple[dict, PairSet]:
    ps = PairSet(st, label, M, 10)
    pr = ps.pr
    m = ps.subset(10)
    cell = ps.cells("all3", m)
    idx = np.searchsorted(universe, pr.proof_ids)
    if not np.all(universe[np.minimum(idx, len(universe) - 1)] == pr.proof_ids):
        Wp = boot_weights(pr.P, W.shape[0], 0)
    else:
        Wp = W[:, idx]
    r = wp(pr.switch[m], pr.lag[m] == 1, pr.lag[m] >= 3, cell, pr.proof[m], pr.P, Wp)
    return {k: v for k, v in r.items() if not k.startswith("_")}, ps


# --------------------------------------------------------------------------- the analysis on one pair set


def pair_kinds(ps: PairSet, cons: pd.Series, k: pd.Series) -> dict:
    pr = ps.pr
    rows = pr.rows
    c = cons.to_numpy(object)[rows]
    kk = k.to_numpy(object)[rows]
    ki, kj, ci, cj = kk[pr.I], kk[pr.J], c[pr.I], c[pr.J]
    known = pd.notna(ki) & pd.notna(kj)
    ksw = known & (ki != kj)
    same = known & (ki == ci) & (kj == cj)
    csw = pr.switch.astype(bool)
    return {"known": known, "ksw": ksw, "same_codes": same, "csw": csw,
            "confirmed_same": csw & same, "confirmed_other": csw & ksw & ~same,
            "unconfirmed": csw & known & ~ksw, "uncheckable": csw & ~known,
            "ci": ci, "cj": cj}


def confirmation(ps: PairSet, K: dict, W: np.ndarray) -> dict:
    pr, P = ps.pr, ps.P
    adj = pr.lag == 1
    proof = pr.proof
    known = K["known"]
    sw_k, st_k = adj & known & K["csw"], adj & known & ~K["csw"]
    out = {"moves": int(adj.sum()), "switches": int((adj & K["csw"]).sum()),
           "checkable_switches": int(sw_k.sum()), "checkable_stays": int(st_k.sum()),
           "checkable_share_of_switches": float(sw_k.sum() / max((adj & K["csw"]).sum(), 1))}
    pp = lambda x: per_proof(x, proof, P)  # noqa: E731
    out["confirm_any"] = ratio_ci(pp(sw_k & K["ksw"]), pp(sw_k), W)
    out["confirm_same"] = ratio_ci(pp(sw_k & K["same_codes"]), pp(sw_k), W)
    out["stay_switch"] = ratio_ci(pp(st_k & K["ksw"]), pp(st_k), W)
    out["stay_same"] = ratio_ci(pp(st_k & K["same_codes"]), pp(st_k), W)
    # lift of the constants switch rate at judge switches over judge stays, same resamples
    with np.errstate(invalid="ignore", divide="ignore"):
        b = ((W @ pp(sw_k & K["ksw"])) / (W @ pp(sw_k))) / ((W @ pp(st_k & K["ksw"])) / (W @ pp(st_k)))
    out["lift"] = {"value": out["confirm_any"]["value"] / out["stay_switch"]["value"], "ci": interval(b)}
    with np.errstate(invalid="ignore", divide="ignore"):
        bd = ((W @ pp(sw_k & K["ksw"])) / (W @ pp(sw_k))) - ((W @ pp(st_k & K["ksw"])) / (W @ pp(st_k)))
    out["difference"] = {"value": out["confirm_any"]["value"] - out["stay_switch"]["value"], "ci": interval(bd)}
    # chance: the judge switches of a proof placed on its checkable moves at random, so the constants labeller
    # keeps its own order and each proof keeps its own constants switch rate
    mv = adj & known
    r_p = np.divide(pp(mv & K["ksw"]), pp(mv), out=np.zeros(P), where=pp(mv) > 0)
    s_p = pp(sw_k)
    out["chance_confirm_any"] = ratio_ci(s_p * r_p, s_p, W)
    q_p = np.divide(pp(mv & K["same_codes"] & K["ksw"]), pp(mv), out=np.zeros(P), where=pp(mv) > 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        bl = ((W @ pp(sw_k & K["ksw"])) / (W @ pp(sw_k))) / ((W @ (s_p * r_p)) / (W @ s_p))
    out["lift_chance"] = {"value": out["confirm_any"]["value"] / out["chance_confirm_any"]["value"], "ci": interval(bl)}
    return out


def by_area_pair(ps: PairSet, K: dict, top: int = 15) -> pd.DataFrame:
    adj = ps.pr.lag == 1
    m = adj & K["csw"] & K["known"]
    d = pd.DataFrame({"a": K["ci"][m], "b": K["cj"][m], "ksw": K["ksw"][m], "same": K["same_codes"][m]})
    d["pair"] = [f"{min(a, b)}-{max(a, b)}" for a, b in zip(d.a, d.b)]
    g = d.groupby("pair").agg(n=("ksw", "size"), confirm_any=("ksw", "sum"), confirm_same=("same", "sum"))
    g = g.sort_values("n", ascending=False).head(top).reset_index()
    rows = []
    for _, r in g.iterrows():
        lo, hi = wilson(r.confirm_any, r.n)
        lo2, hi2 = wilson(r.confirm_same, r.n)
        rows.append({"pair": r.pair, "checkable_switches": int(r.n), "confirm_any": r.confirm_any / r.n,
                     "confirm_any_lo": lo, "confirm_any_hi": hi, "confirm_same": r.confirm_same / r.n,
                     "confirm_same_lo": lo2, "confirm_same_hi": hi2})
    return pd.DataFrame(rows)


def decomposition(ps: PairSet, K: dict, W: np.ndarray) -> dict:
    pr, P = ps.pr, ps.P
    m = ps.subset(10)
    cell = ps.cells("all3", m)
    adj, far, proof = pr.lag[m] == 1, pr.lag[m] >= 3, pr.proof[m]
    parts, out = {}, {}
    kinds = {"all": K["csw"], "confirmed": K["confirmed_same"] | K["confirmed_other"],
             **{k: K[k] for k in KINDS}}
    for name, ind in kinds.items():
        r = wp(ind[m].astype(np.int8), adj, far, cell, proof, P, W)
        A, N, F = r["_parts"]
        parts[name] = (A, F)
        out[name] = {"ratio": r["ratio"], "ci": [r.get("lo"), r.get("hi")], "adjacent": float(A.sum()),
                     "matched_far": float(F.sum()), "adjacent_rate": r["adjacent_rate"], "far_rate": r["far_rate"],
                     "n_adjacent_matched": r["n_adjacent_matched"]}
    A0, F0 = parts["all"]
    with np.errstate(invalid="ignore", divide="ignore"):
        for name, (A, F) in parts.items():
            share_sw = (W @ A) / (W @ A0)
            share_def = (W @ (F - A)) / (W @ (F0 - A0))
            out[name]["share_of_adjacent_switches"] = {"value": float(A.sum() / A0.sum()), "ci": interval(share_sw)}
            out[name]["share_of_deficit"] = {"value": float((F - A).sum() / (F0 - A0).sum()), "ci": interval(share_def)}
            out[name]["deficit"] = {"value": float(1 - A.sum() / F.sum()) if F.sum() else float("nan"),
                                    "ci": interval(1 - (W @ A) / (W @ F))}
    # the same statistic restricted to checkable pairs: consensus switches there, and only the confirmed ones
    km = K["known"][m]
    for name, ind in (("checkable_all", K["csw"]), ("checkable_confirmed", K["confirmed_same"] | K["confirmed_other"]),
                      ("checkable_same", K["confirmed_same"])):
        r = wp(ind[m].astype(np.int8), adj & km, far & km, cell, proof, P, W)
        A, N, F = r["_parts"]
        parts[name] = (A, F)
        out[name] = {"ratio": r["ratio"], "ci": [r.get("lo"), r.get("hi")], "adjacent": float(A.sum()),
                     "matched_far": float(F.sum()), "coverage": r["coverage"], "n_proofs": r["n_proofs"]}
    Ac, Fc = parts["checkable_confirmed"]
    Aa, Fa = parts["checkable_all"]
    with np.errstate(invalid="ignore", divide="ignore"):
        b = ((W @ Ac) / (W @ Fc)) / ((W @ Aa) / (W @ Fa))
    out["checkable_confirmed_over_all"] = {"value": float((Ac.sum() / Fc.sum()) / (Aa.sum() / Fa.sum())),
                                           "ci": interval(b)}
    return out


def agreed_switch_stats(ps: PairSet, K: dict, W: np.ndarray, which: str) -> dict:
    """Prevalence and switches per move on the consensus moves, counting a switch only when confirmed."""
    pr, P = ps.pr, ps.P
    adj = pr.lag == 1
    ind = (K["confirmed_same"] | K["confirmed_other"]) if which == "confirmed" else K["confirmed_same"]
    moves = per_proof(adj, pr.proof, P)
    s = per_proof(adj & ind, pr.proof, P)
    has = (s > 0).astype(float)
    rate = np.divide(s, moves, out=np.zeros(P), where=moves > 0)
    tot = W.sum(1)
    return {"n_proofs": int(P), "prevalence": float(has.mean()), "prevalence_ci": interval(W @ has / tot),
            "switch_rate": float(rate.mean()), "switch_rate_ci": interval(W @ rate / tot)}


# --------------------------------------------------------------------------- report


def f3(x, d=3):
    return "–" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def ci(c, d=3):
    return "–" if c is None or c[0] is None or not np.isfinite(c[0]) else f"[{c[0]:.{d}f}, {c[1]:.{d}f}]"


def pct(x, c=None, d=1):
    s = f"{100 * x:.{d}f}%"
    if c is not None and c[0] is not None and np.isfinite(c[0]):
        s += f" [{100 * c[0]:.{d}f}, {100 * c[1]:.{d}f}]"
    return s


def markdown(S: dict) -> str:
    L = ["# The headline on the switches a judge-free labeller also sees", "", S["inputs"], ""]
    L += ["Terms. A *move* joins two consecutive consensus steps of one proof; a *switch* is a move between two "
          "consensus areas. A switch is *checkable* when the goal-constants labeller (no language model) labels "
          "both steps, *confirmed* when it is checkable and the constants labels differ too, *confirmed with the "
          "same codes* when the constants labels equal the consensus at both steps, *unconfirmed* when it is "
          "checkable and the constants labels are equal, and *uncheckable* otherwise. The *triangulated* label "
          "keeps a step's area only where the consensus and the constants label agree.", ""]
    H = S["headline"]
    L += ["## 1. Headline numbers", "",
          "| labels or switches counted | proofs | prevalence: proofs with a switch [95% CI] | switches per move "
          "[95% CI] | switch rate / within-proof shuffle [95% CI] | within-proof matched ratio [95% CI] |",
          "|---|---|---|---|---|---|"]
    for row in H:
        L.append(f"| {row['name']} | {row['n_proofs']} | {pct(row['prevalence'], row.get('prevalence_ci'))} | "
                 f"{f3(row['switch_rate'])} {ci(row.get('switch_rate_ci'))} | "
                 f"{f3(row.get('shuffle_ratio'))} {ci(row.get('shuffle_ratio_ci'))} | "
                 f"{f3(row.get('rho'))} {ci(row.get('rho_ci'))} |")
    t = S["triangulated_detail"]
    L += ["", f"Triangulated label: {t['kept_share_of_consensus']:.1%} of consensus steps keep an area; "
          f"{t['n_proofs']} of {t['universe']} proofs keep 2+ steps. Counting proofs with fewer as no switch, the "
          f"triangulated prevalence is {pct(t['prevalence_universe'], t['prevalence_universe_ci'])} of the "
          f"{t['universe']} proofs. Random-drop reference: {S['random_drop']['n_rep']} replicates; its row shows "
          "the mean and the 2.5-97.5% range across replicates in place of an interval.", ""]
    for sk, title in (("main", "constants labels as they are"),
                      ("target", "constants read from the target only (`const_target`)"),
                      ("clear", f"constants labels with a clear vote (top share >= {CLEAR_SHARE})")):
        C, D = S[sk]["confirmation"], S[sk]["decomposition"]
        L += [f"## 2. Confirmation at moves: {title}", "",
              f"{C['moves']} moves, {C['switches']} switches; {C['checkable_switches']} switches "
              f"({C['checkable_share_of_switches']:.1%}) and {C['checkable_stays']} stays are checkable.", "",
              "| quantity | value [95% CI] |", "|---|---|",
              f"| constants labeller switches at a judge switch (confirmed, any codes) | {pct(C['confirm_any']['value'], C['confirm_any']['ci'])} |",
              f"| ... with the same pair of codes | {pct(C['confirm_same']['value'], C['confirm_same']['ci'])} |",
              f"| constants labeller switches at a judge stay | {pct(C['stay_switch']['value'], C['stay_switch']['ci'])} |",
              f"| constants labels equal the consensus at both steps of a stay | {pct(C['stay_same']['value'], C['stay_same']['ci'])} |",
              f"| lift: switch rate at judge switches / at judge stays | {f3(C['lift']['value'], 2)} {ci(C['lift']['ci'], 2)} |",
              f"| difference: switch rate at judge switches minus at judge stays | {100 * C['difference']['value']:+.1f} points [{100 * C['difference']['ci'][0]:+.1f}, {100 * C['difference']['ci'][1]:+.1f}] |",
              f"| chance: constants switch rate on the proof's checkable moves, weighted by its judge switches | "
              f"{pct(C['chance_confirm_any']['value'], C['chance_confirm_any']['ci'])} |",
              f"| lift: confirmed (any codes) / chance | {f3(C['lift_chance']['value'], 2)} {ci(C['lift_chance']['ci'], 2)} |", "",
              f"## 3. The matched ratio split by kind of switch: {title}", "",
              "Adjacent switches `A` and their matched far expectation `F` add up over the kinds, so the paper's "
              "ratio is the `F`-weighted mean of the kinds' ratios and the order deficit `F - A` splits over them.",
              "", "| kind of switch | ratio A/F [95% CI] | 1 - ratio [95% CI] | share of adjacent switches [95% CI] "
              "| share of the deficit F - A [95% CI] |", "|---|---|---|---|---|"]
        for name in ("all", "confirmed", "confirmed_same", "confirmed_other", "unconfirmed", "uncheckable"):
            d = D[name]
            L.append(f"| {KIND_NAMES[name]} | {f3(d['ratio'])} {ci(d['ci'])} | {f3(d['deficit']['value'])} "
                     f"{ci(d['deficit']['ci'])} | {pct(d['share_of_adjacent_switches']['value'], d['share_of_adjacent_switches']['ci'])} | "
                     f"{pct(d['share_of_deficit']['value'], d['share_of_deficit']['ci'])} |")
        L += ["", "On checkable pairs only (adjacent and far pairs both labelled by the constants labeller):", "",
              "| switches counted | ratio [95% CI] | adjacent coverage |", "|---|---|---|"]
        for name, nm in (("checkable_all", "all consensus switches"), ("checkable_confirmed", "confirmed, any codes"),
                         ("checkable_same", "confirmed, same codes")):
            d = D[name]
            L.append(f"| {nm} | {f3(d['ratio'])} {ci(d['ci'])} | {d['coverage']:.1%} |")
        r = D["checkable_confirmed_over_all"]
        L += ["", f"Confirmed over all, same resamples: {f3(r['value'])} {ci(r['ci'])}.", ""]
    L += ["## 4. Confirmation by area pair (15 most frequent checkable switch pairs, Wilson intervals)", "",
          "| pair (MSC 2020) | checkable switches | confirmed, any codes | confirmed, same codes |", "|---|---|---|---|"]
    for r in S["area_pairs"]:
        L.append(f"| {r['pair']} | {r['checkable_switches']} | {pct(r['confirm_any'], [r['confirm_any_lo'], r['confirm_any_hi']])} | "
                 f"{pct(r['confirm_same'], [r['confirm_same_lo'], r['confirm_same_hi']])} |")
    L += ["", f"Run time {S['seconds']:.0f} s."]
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- figure


def draw(S: dict, out: Path, figures: Path | None):
    import matplotlib.pyplot as plt

    from . import style

    C, D = S["main"]["confirmation"], S["main"]["decomposition"]
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.5), layout="constrained",
                                 gridspec_kw={"width_ratios": [1, 1.5]})
        ax = axes[0]
        T = S["target"]["confirmation"]
        cats = ["Judge\nswitches", "Chance", "Judge\nstays"]
        groups = [("Whole goal", C, 0.0, ("result", "control", "control"), ""),
                  ("Target only", T, 0.36, ("secondary", "context", "context"), "//")]
        top = 0
        for gname, G, dx, roles, hatch in groups:
            vals = [G["confirm_any"], G["chance_confirm_any"], G["stay_switch"]]
            for i, (v, role) in enumerate(zip(vals, roles)):
                col = style.ROLE[role][0] if i == 0 else (style.COLORS["gray_light"] if i == 1 else style.ROLE[role][0])
                ax.bar(i - 0.18 + dx, 100 * v["value"], width=0.34, color=col, hatch=hatch,
                       edgecolor=style.COLORS["gray_dark"], lw=0.6, label=gname if i == 0 else None)
                lo, hi = v["ci"]
                ax.errorbar(i - 0.18 + dx, 100 * v["value"], yerr=[[100 * (v["value"] - lo)], [100 * (hi - v["value"])]],
                            color="black", lw=0.9, capsize=1.5)
                top = max(top, 100 * hi)
        ax.set_xticks(range(3), cats)
        ax.set_ylabel("Constants labeller\nswitches (%)")
        ax.set_ylim(0, top * 1.25)
        ax.legend(frameon=False, loc="upper right", title="Constants read from")
        ax = axes[1]
        rows = [("All switches (paper)", D["all"]["ratio"], D["all"]["ci"], "result"),
                ("Confirmed, any codes", D["confirmed"]["ratio"], D["confirmed"]["ci"], "secondary"),
                ("Confirmed, same codes", D["confirmed_same"]["ratio"], D["confirmed_same"]["ci"], "secondary"),
                ("Confirmed, target only", S["target"]["decomposition"]["confirmed"]["ratio"],
                 S["target"]["decomposition"]["confirmed"]["ci"], "secondary"),
                ("Unconfirmed", D["unconfirmed"]["ratio"], D["unconfirmed"]["ci"], "baseline"),
                ("Uncheckable", D["uncheckable"]["ratio"], D["uncheckable"]["ci"], "context")]
        H = {h["key"]: h for h in S["headline"]}
        for key, nm in (("triangulated", "Triangulated label"), ("random_drop", "Random-drop reference"),
                        ("constants", "Constants labels alone")):
            h = H[key]
            rows.append((nm, h["rho"], h["rho_ci"], "control" if key != "triangulated" else "secondary"))
        y = np.arange(len(rows))[::-1]
        for yi, (nm, v, c, role) in zip(y, rows):
            col, mk = style.ROLE[role]
            ax.errorbar(v, yi, xerr=[[v - c[0]], [c[1] - v]], fmt=mk, color=col, ms=5, lw=1.2, capsize=2)
        ax.axvline(1, **style.REFERENCE_LINE)
        ax.set_yticks(y, [r[0] for r in rows])
        ax.set_xlabel("Within-proof matched ratio")
        style.panel_labels(axes, xs=[-0.36, -0.66])
    stems = [out / "judge_free_agree"]
    if figures:
        stems.append(Path(figures) / "judge_free_agree")
    for s in stems:
        style.save(fig, s)
    style.check(fig, out / "judge_free_agree")
    plt.close(fig)


# --------------------------------------------------------------------------- run


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return o


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, constants=DEFAULT_CONSTANTS, out=DEFAULT_OUT, figures=None, *,
        n_boot: int = 2000, n_drop: int = 20, seed: int = 0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = read_table(steps)[["proof_id", "step", "file_path", "tactic", "state_before"]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    p = st[KEY].merge(paired_labels(labels), on=KEY, how="left")
    cons = label_column(p, "consensus", None)
    cons = nones(cons)
    k_main = constant_labels(st, constants)
    k_target = constant_labels(st, constants, column="const_target")
    k_clear = constant_labels(st, constants, clear=True)
    log("building matrices")
    M = build_matrices(st, log)
    ps = PairSet(st, cons, M, 10)
    universe = ps.pr.proof_ids.astype(str)
    W = boot_weights(ps.P, n_boot, seed)
    S: dict = {"seed": seed, "n_boot": n_boot,
               "inputs": (f"Inputs: `{labels}`, `{steps}` ({len(st)} steps, {st.proof_id.nunique()} proofs) and the "
                          f"goal-constants labels `{constants}` (`const_main`). Consensus of claude-haiku-5-5 and "
                          f"claude-sonnet-5-5; {ps.P} proofs with 2+ consensus steps. {n_boot} proof bootstrap "
                          f"resamples, seed {seed} (the headline's). No API call.")}
    Ks: dict = {}
    for name, k in (("main", k_main), ("target", k_target), ("clear", k_clear)):
        log(f"confirmation ({name})")
        K = pair_kinds(ps, cons, k)
        S[name] = {"confirmation": confirmation(ps, K, W),
                   "decomposition": decomposition(ps, K, W)}
        Ks[name] = K
        if name == "main":
            S["area_pairs"] = by_area_pair(ps, K).to_dict("records")
        log(f"  confirm {S[name]['confirmation']['confirm_any']['value']:.3f}; "
            f"rho confirmed {S[name]['decomposition']['confirmed']['ratio']:.3f}")

    log("headline rows")
    H = []
    base = sequence_stats(st, cons, universe, W)
    r0, _ = rho(st, cons, M, universe, W)
    log(f"  consensus rho {r0['ratio']:.4f} [{r0['lo']:.4f}, {r0['hi']:.4f}]")
    H.append({"key": "consensus", "name": "consensus, every switch (paper)", **base, "rho": r0["ratio"],
              "rho_ci": [r0["lo"], r0["hi"]]})
    for var, which, nm in (("main", "confirmed", "confirmed switches on consensus moves (any codes)"),
                           ("main", "same", "confirmed switches on consensus moves (same codes)"),
                           ("target", "confirmed", "confirmed by the target-only constants labeller (any codes)"),
                           ("target", "same", "confirmed by the target-only constants labeller (same codes)")):
        a = agreed_switch_stats(ps, Ks[var], W, which)
        d = S[var]["decomposition"]["confirmed" if which == "confirmed" else "confirmed_same"]
        key = f"agreed_{which}" + ("" if var == "main" else f"_{var}")
        H.append({"key": key, "name": nm, **a, "shuffle_ratio": None, "rho": d["ratio"], "rho_ci": d["ci"]})
    agree = pd.notna(cons.to_numpy(object)) & (k_main.to_numpy(object) == cons.to_numpy(object))
    tri = nones(np.where(agree, cons.to_numpy(object), None))
    ts = sequence_stats(st, tri, universe, W)
    rt, _ = rho(st, tri, M, universe, W)
    H.append({"key": "triangulated", "name": "triangulated label (consensus = constants)", **ts, "rho": rt["ratio"],
              "rho_ci": [rt["lo"], rt["hi"]]})
    S["triangulated_detail"] = {"kept_share_of_consensus": float(tri.notna().sum() / cons.notna().sum()),
                                "n_proofs": ts["n_proofs"], "universe": len(universe),
                                "prevalence_universe": ts["prevalence_universe"],
                                "prevalence_universe_ci": ts["prevalence_universe_ci"]}
    log(f"  triangulated rho {rt['ratio']:.4f}")
    # random-drop reference: keep as many consensus steps per proof as the triangulated label keeps
    log("random-drop reference")
    rng = np.random.default_rng([seed, 23])
    keep_n = pd.Series(tri.notna().to_numpy()).groupby(st.proof_id.to_numpy()).sum()
    cpos = np.flatnonzero(cons.notna().to_numpy())
    cpid = st.proof_id.to_numpy()[cpos]
    reps = []
    for r in range(n_drop):
        key = rng.random(len(cpos))
        order = np.lexsort((key, cpid))
        rank = np.empty(len(cpos), np.int64)
        ranks_sorted = pd.Series(cpid[order]).groupby(cpid[order]).cumcount().to_numpy()
        rank[order] = ranks_sorted
        keep = rank < keep_n.reindex(cpid).fillna(0).to_numpy()
        arr = np.full(len(st), None, dtype=object)
        arr[cpos[keep]] = cons.to_numpy(object)[cpos[keep]]
        lab = pd.Series(arr, dtype=object)
        ss = sequence_stats(st, lab, universe, W[:1])
        rr, _ = rho(st, lab, M, universe, W[:1])
        reps.append({"prevalence": ss["prevalence"], "switch_rate": ss["switch_rate"],
                     "shuffle_ratio": ss["shuffle_ratio"], "rho": rr["ratio"], "n_proofs": ss["n_proofs"]})
        log(f"  rep {r}: rho {rr['ratio']:.3f} prevalence {ss['prevalence']:.3f}")
    R = pd.DataFrame(reps)
    S["random_drop"] = {"n_rep": n_drop, "reps": reps}
    rng95 = lambda c: [float(R[c].quantile(0.025)), float(R[c].quantile(0.975))]  # noqa: E731
    H.append({"key": "random_drop", "name": "random-drop reference (same steps per proof kept at random; mean, 95% range)",
              "n_proofs": int(round(R.n_proofs.mean())), "prevalence": float(R.prevalence.mean()),
              "prevalence_ci": rng95("prevalence"), "switch_rate": float(R.switch_rate.mean()),
              "switch_rate_ci": rng95("switch_rate"), "shuffle_ratio": float(R.shuffle_ratio.mean()),
              "shuffle_ratio_ci": rng95("shuffle_ratio"), "rho": float(R.rho.mean()), "rho_ci": rng95("rho")})
    kc = nones(np.where(pd.notna(cons.to_numpy(object)), k_main.to_numpy(object), None))
    ks = sequence_stats(st, kc, universe, W)
    rk, _ = rho(st, kc, M, universe, W)
    H.append({"key": "constants", "name": "constants labels alone, on consensus steps", **ks, "rho": rk["ratio"],
              "rho_ci": [rk["lo"], rk["hi"]]})
    S["headline"] = H
    S["seconds"] = time.time() - t0
    pd.DataFrame([{k: v for k, v in h.items()} for h in H]).to_csv(out / "headline.csv", index=False)
    pd.DataFrame(S["area_pairs"]).to_csv(out / "area_pairs.csv", index=False)
    R.to_csv(out / "random_drop.csv", index=False)
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    try:
        draw(S, out, Path(figures) if figures else None)
    except Exception as e:  # figures never block the numbers
        log(f"figure failed: {e!r}")
    log(f"done in {S['seconds']:.0f}s")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--constants", default=DEFAULT_CONSTANTS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=None)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--n-drop", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.constants, a.out, a.figures, n_boot=a.n_boot, n_drop=a.n_drop,
        seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
