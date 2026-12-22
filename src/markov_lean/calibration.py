"""Calibrating the judges: expert step labels and the one-goal judge.

    python -m markov_lean.calibration expert     # after data/expert/labels.csv is in
    python -m markov_lean.calibration one-goal   # after results/one_goal/<model>/labels.parquet is in

**expert** (``results/calibration/expert/``).  The expert labelled the steps of 152 pairs drawn by the rule in
``data/expert/design.json`` (``expert_labels.py``).  Every number the paper takes from the consensus judge is a
population total of a pair-level variable, so each is re-estimated with the expert's labels by the difference
(prediction-powered) estimator

    T_hat = sum over all pairs of w * f  +  sum_h (1/n_h) sum_{i in S_h} w_i (g_i - f_i) / p_i

where ``f`` is the judge's value (consensus switch), ``g`` the expert's, ``w`` the pair's weight in that total
(1 for the switch count; ``m`` and ``v`` of ``rho_wp``'s strata for its numerator and denominator) and ``p_i``
the probability of one draw in stratum ``h`` (Angelopoulos et al. 2023; Egami et al. 2023).  The first term is
known exactly; the second corrects it.  Pairs the expert skipped or left half-labelled are dropped within their
stratum (assumed missing at random within it).  Intervals: 95% percentile bootstrap that resamples proofs for
the first term (as the headline interval does) and the draws within each stratum for the second.  Reported:

* ``rho_wp`` (both cell definitions) by the judges, by the difference estimator, by the expert alone, and the
  calibrated / judge ratio;
* the adjacent switch rate, and the judges' switch precision and recall against the expert;
* step accuracy and Cohen's kappa of the consensus, Haiku, Sonnet and the one-goal judge against the expert;
* area prevalence over move endpoints, by the judges and calibrated;
* the same without the steps the expert marked unsure.

**one-goal** (``results/calibration/one_goal/<model>/``).  ``rho_wp`` of the free NVIDIA judge reading whole
proofs (batched) and one goal per call, on the same steps, pairs and cells, with a paired proof bootstrap; the
batched / one-goal ratio (below 1: coherence that only reading neighbours produces) and the Claude consensus /
one-goal ratio on the same steps (the analogue of the 0.94 calibrated headline); kappas between them.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from . import expert_labels as E

OUT = Path("results") / "calibration"
B_DEFAULT = 2000
TOTALS = ("sw", "num_all3", "den_all3", "num_head", "den_head")
JUDGES = ("consensus", "haiku", "sonnet")


def interval(x, level: float = 0.95) -> list[float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if not len(x):
        return [float("nan")] * 2
    a = (1 - level) / 2 * 100
    return [float(np.percentile(x, a)), float(np.percentile(x, 100 - a))]


def kappa(x: pd.Series, y: pd.Series) -> dict:
    from sklearn.metrics import cohen_kappa_score

    ok = x.notna() & y.notna() & (x.astype(str) != "") & (y.astype(str) != "")
    x, y = x[ok].astype(str), y[ok].astype(str)
    if not len(x):
        return {"n": 0, "kappa": float("nan"), "agreement": float("nan")}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        k = float(cohen_kappa_score(x, y))
    return {"n": int(len(x)), "kappa": k, "agreement": float((x == y).mean())}


# =========================================================================== expert


def load_design(d: str | Path = E.DEFAULT_DIR) -> dict:
    d = Path(d)
    units = pd.read_csv(d / "design.csv", dtype={"consensus_i": str, "consensus_j": str, "haiku_i": str,
                                                 "haiku_j": str, "sonnet_i": str, "sonnet_j": str})
    for c in units.columns:
        if c.split("_")[0] in JUDGES:
            units[c] = units[c].map(lambda v: E.norm_code(v))
    return {"units": units, "design": json.loads((d / "design.json").read_text()),
            "pop": json.loads((d / "population.json").read_text()),
            "by_proof": pd.read_parquet(d / "population_by_proof.parquet"),
            "areas": pd.read_parquet(d / "population_areas.parquet")}


def read_expert(path: str | Path) -> pd.DataFrame:
    lab = pd.read_csv(path, dtype={"msc": str, "item": str, "proof_id": str})
    lab["msc"] = lab["msc"].map(E.norm_code)
    lab["unsure"] = lab["unsure"].fillna(0).astype(int)
    lab["skip"] = lab["skip"].fillna(0).astype(int)
    return lab.drop_duplicates("item", keep="last")


def attach(units: pd.DataFrame, expert: pd.DataFrame, drop_unsure: bool = False,
           extra: dict[str, pd.DataFrame] | None = None) -> pd.DataFrame:
    """Expert areas (and other labellers keyed by proof and step) at both ends of each pair; ``g`` the
    expert's switch, ``usable`` when both ends have an area."""
    ex = expert.set_index("item")
    code = ex["msc"].where((ex["skip"] == 0) & ex["msc"].notna())
    if drop_unsure:
        code = code.where(ex["unsure"] == 0)
    u = units.copy()
    for s in ("i", "j"):
        u[f"expert_{s}"] = u[f"item_{s}"].map(code)
        u[f"unsure_{s}"] = u[f"item_{s}"].map(ex["unsure"]).fillna(0).astype(int)
    for name, df in (extra or {}).items():
        m = df.assign(proof_id=df["proof_id"].astype(str), step=df["step"].astype(int)).drop_duplicates(
            ["proof_id", "step"]).set_index(["proof_id", "step"])["area"]
        for s in ("i", "j"):
            u[f"{name}_{s}"] = [m.get((p, int(t))) for p, t in zip(u["proof_id"], u[f"step_{s}"])]
    u["usable"] = u["expert_i"].notna() & u["expert_j"].notna()
    u["g"] = (u["expert_i"] != u["expert_j"]).astype(float).where(u["usable"])
    return u


def _weights(u: pd.DataFrame) -> dict[str, np.ndarray]:
    adj = (u["kind"] == "adjacent").to_numpy(float)
    return {"sw": adj, "num_all3": u["m_all3"].to_numpy(float) * adj, "num_head": u["m_head"].to_numpy(float) * adj,
            "den_all3": u["v_all3"].to_numpy(float) * (1 - adj), "den_head": u["v_head"].to_numpy(float) * (1 - adj)}


def corrections(u: pd.DataFrame, idx: dict[str, np.ndarray] | None = None) -> tuple[dict, dict]:
    """(difference-estimator corrections, expert-only Hansen-Hurwitz totals) from the usable draws; ``idx``
    (per stratum, positions into that stratum's usable draws) resamples them."""
    w = _weights(u)
    R = {t: 0.0 for t in TOTALS}
    H = {t: 0.0 for t in TOTALS}
    for h, g in u[u["usable"]].groupby("stratum"):
        pos = g.index.to_numpy()
        if idx is not None:
            pos = pos[idx[h]]
        n = len(pos)
        if not n:
            continue
        p = u.loc[pos, "p"].to_numpy(float)
        gg = u.loc[pos, "g"].to_numpy(float)
        ff = u.loc[pos, "f_switch"].to_numpy(float)
        for t in TOTALS:
            wt = w[t][pos]
            R[t] += float(np.sum(wt * (gg - ff) / p) / n)
            H[t] += float(np.sum(wt * gg / p) / n)
    return R, H


def _rhos(T: dict) -> dict:
    with np.errstate(divide="ignore", invalid="ignore"):
        return {"all3": np.divide(T["num_all3"], T["den_all3"]), "head": np.divide(T["num_head"], T["den_head"])}


def expert_estimates(D: dict, u: pd.DataFrame, B: int = B_DEFAULT, seed: int = 0) -> dict:
    tot = D["pop"]["totals"]
    by = D["by_proof"]
    n_moves = float(tot["n_moves"])
    Tf = {t: float(tot[t]) for t in TOTALS}
    R, H = corrections(u)
    cal = {t: Tf[t] + R[t] for t in TOTALS}
    hh = {t: H[t] for t in TOTALS}
    rng = np.random.default_rng(seed)
    P = len(by)
    W = rng.multinomial(P, np.full(P, 1.0 / P), size=B).astype(float)
    TfB = {t: W @ by[t].to_numpy(float) for t in TOTALS}
    MB = W @ by["n_moves"].to_numpy(float)
    sizes = u[u["usable"]].groupby("stratum").size().to_dict()
    RB = {t: np.empty(B) for t in TOTALS}
    HB = {t: np.empty(B) for t in TOTALS}
    for b in range(B):
        idx = {h: rng.integers(0, n, n) for h, n in sizes.items()}
        r, hh_b = corrections(u, idx)
        for t in TOTALS:
            RB[t][b], HB[t][b] = r[t], hh_b[t]
    calB = {t: TfB[t] + RB[t] for t in TOTALS}
    hhB = {t: HB[t] + (TfB[t] - Tf[t]) for t in TOTALS}  # design spread plus the proofs' spread
    judge_r, cal_r, hh_r = _rhos(Tf), _rhos(cal), _rhos(hh)
    judge_rB, cal_rB, hh_rB = _rhos(TfB), _rhos(calB), _rhos(hhB)
    out: dict = {"rho_wp": {}}
    for k in ("all3", "head"):
        out["rho_wp"][k] = {
            "judge": float(judge_r[k]), "judge_ci": interval(judge_rB[k]),
            "calibrated": float(cal_r[k]), "calibrated_ci": interval(cal_rB[k]),
            "expert_only": float(hh_r[k]), "expert_only_ci": interval(hh_rB[k]),
            "calibrated_over_judge": float(cal_r[k] / judge_r[k]),
            "calibrated_over_judge_ci": interval(cal_rB[k] / judge_rB[k]),
            "p_calibrated_ge_1": float((np.sum(cal_rB[k] >= 1) + 1) / (B + 1)),
            # the ratio is only as good as its denominator: far switches the expert sees
            "calibrated_far_switches": float(cal[f"den_{k}"]), "calibrated_far_switches_ci": interval(calB[f"den_{k}"]),
            "judge_far_switches": float(Tf[f"den_{k}"]),
        }
        lo = out["rho_wp"][k]["calibrated_far_switches_ci"][0]
        out["rho_wp"][k]["estimable"] = bool(np.isfinite(lo) and lo > 0.25 * Tf[f"den_{k}"])
    out["switch_rate"] = {"judge": Tf["sw"] / n_moves, "judge_ci": interval(TfB["sw"] / MB),
                          "calibrated": cal["sw"] / n_moves, "calibrated_ci": interval(calB["sw"] / MB)}
    # precision / recall of the judges' adjacent switches (A strata are uniform draws)
    st = D["design"]["strata"]
    a1 = u[(u["stratum"] == "A1") & u["usable"]]["g"]
    a0 = u[(u["stratum"] == "A0") & u["usable"]]["g"]
    if len(a1) and len(a0):
        prec = float(a1.mean())
        q = float(a0.mean())
        tp, fn = st["A1"]["N"] * prec, st["A0"]["N"] * q
        pb = np.array([a1.sample(len(a1), replace=True, random_state=s).mean() for s in range(B)])
        qb = np.array([a0.sample(len(a0), replace=True, random_state=10 ** 6 + s).mean() for s in range(B)])
        rec_b = st["A1"]["N"] * pb / (st["A1"]["N"] * pb + st["A0"]["N"] * qb)
        out["switch_precision"] = {"estimate": prec, "ci": interval(pb), "n": int(len(a1))}
        out["switch_recall"] = {"estimate": float(tp / (tp + fn)) if tp + fn > 0 else float("nan"),
                                "ci": interval(rec_b), "expert_switch_share_in_judge_stays": q, "n_stays": int(len(a0))}
    sure = (u["unsure_i"] == 0) & (u["unsure_j"] == 0)
    out["expert_switch_share"] = {
        h: {"pairs": int(((u["stratum"] == h) & u["usable"]).sum()),
            "share": float(u.loc[(u["stratum"] == h) & u["usable"], "g"].mean()),
            "pairs_both_sure": int(((u["stratum"] == h) & u["usable"] & sure).sum()),
            "share_both_sure": float(u.loc[(u["stratum"] == h) & u["usable"] & sure, "g"].mean())}
        for h in st}
    out["usable_pairs"] = {h: {"usable": int(((u["stratum"] == h) & u["usable"]).sum()),
                               "drawn": int((u["stratum"] == h).sum())} for h in st}
    return out


def step_table(u: pd.DataFrame, labellers: list[str]) -> pd.DataFrame:
    """One row per labelled item with every labeller's area and the design weight of its adjacent pairs."""
    rows = []
    for _, r in u.iterrows():
        for s in ("i", "j"):
            row = {"item": r[f"item_{s}"], "proof_id": r["proof_id"], "step": int(r[f"step_{s}"]),
                   "stratum": r["stratum"], "expert": r[f"expert_{s}"], "unsure": int(r[f"unsure_{s}"]),
                   # a uniform adjacent draw stands for N_h / n_h moves; each move gives half to each end
                   "w_move_end": (0.5 / r["p"]) if r["kind"] == "adjacent" else 0.0}
            for lab in labellers:
                row[lab] = r.get(f"{lab}_{s}")
            rows.append(row)
    df = pd.DataFrame(rows)
    n = u.groupby("stratum")["usable"].size()
    df["w_move_end"] = df["w_move_end"] / df["stratum"].map(n).astype(float)
    return df


def accuracy(steps: pd.DataFrame, labellers: list[str]) -> dict:
    out = {}
    lab = steps[steps["expert"].notna()]
    one = lab.drop_duplicates("item")
    adj = lab[lab["w_move_end"] > 0]
    for name in labellers:
        if name not in lab or lab[name].isna().all():
            continue
        k = kappa(one["expert"], one[name])
        a = adj[adj[name].notna()]
        w = a["w_move_end"].to_numpy(float)
        hit = (a[name].astype(str) == a["expert"].astype(str)).to_numpy(float)
        rng = np.random.default_rng(1)
        bs = [np.average(hit[i], weights=w[i]) for i in (rng.integers(0, len(a), len(a)) for _ in range(1000))] \
            if len(a) else []
        out[name] = {"items": k["n"], "agreement_all_items": k["agreement"], "kappa_all_items": k["kappa"],
                     "accuracy_over_moves": float(np.average(hit, weights=w)) if len(a) and w.sum() > 0 else float("nan"),
                     "accuracy_over_moves_ci": interval(bs)}
        # unsure answers as their own stratum
        for tag, part in (("sure", one[one["unsure"] == 0]), ("unsure", one[one["unsure"] == 1])):
            kk = kappa(part["expert"], part[name])
            out[name][f"{tag}_items"], out[name][f"{tag}_agreement"], out[name][f"{tag}_kappa"] = \
                kk["n"], kk["agreement"], kk["kappa"]
    return out


def prevalence(D: dict, u: pd.DataFrame, B: int = 1000, seed: int = 2) -> pd.DataFrame:
    """Share of move endpoints in each area: judges, and judges corrected by the expert's labels."""
    pop_areas = D["pop"]["totals"]["areas"]
    n_moves = float(D["pop"]["totals"]["n_moves"])
    a = u[(u["kind"] == "adjacent") & u["usable"]].reset_index(drop=True)
    areas = sorted(set(pop_areas) | set(a["expert_i"]) | set(a["expert_j"]))
    # per drawn pair and area: (g - f) / (p * n_h), so the correction is a sum over the drawn pairs
    n_h = a["stratum"].map(a.groupby("stratum").size()).to_numpy(float)
    scale = 1.0 / (a["p"].to_numpy(float) * n_h)
    Z = np.zeros((len(a), len(areas)))
    for k, ar in enumerate(areas):
        g = 0.5 * ((a["expert_i"] == ar).to_numpy(float) + (a["expert_j"] == ar).to_numpy(float))
        f = 0.5 * ((a["consensus_i"] == ar).to_numpy(float) + (a["consensus_j"] == ar).to_numpy(float))
        Z[:, k] = (g - f) * scale
    by = D["areas"].pivot_table(index="proof_id", columns="area", values="count", aggfunc="sum").fillna(0.0)
    by = by.reindex(columns=areas, fill_value=0.0)
    moves = D["by_proof"].set_index("proof_id")["n_moves"].reindex(by.index).fillna(0).to_numpy(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(by), np.full(len(by), 1.0 / len(by)), size=B).astype(float)
    groups = [np.flatnonzero(a["stratum"].to_numpy() == h) for h in a["stratum"].unique()]
    RB = np.zeros((B, len(areas)))
    for b in range(B):
        pick = np.concatenate([g[rng.integers(0, len(g), len(g))] for g in groups]) if groups else np.array([], int)
        RB[b] = Z[pick].sum(0)
    shareB = (W @ by.to_numpy(float) + RB) / (W @ moves)[:, None]
    tf = np.array([float(pop_areas.get(ar, 0.0)) for ar in areas])
    cal = (tf + Z.sum(0)) / n_moves
    rows = []
    for k, ar in enumerate(areas):
        lo, hi = interval(shareB[:, k])
        rows.append({"area": ar, "judge_share": tf[k] / n_moves, "calibrated_share": cal[k],
                     "calibrated_lo": max(0.0, lo), "calibrated_hi": hi,
                     "expert_endpoints_in_sample": int((a["expert_i"] == ar).sum() + (a["expert_j"] == ar).sum())})
    return pd.DataFrame(rows).sort_values("judge_share", ascending=False).reset_index(drop=True)


def one_goal_for_items(path: str | Path | None) -> pd.DataFrame | None:
    if not path or not Path(path).exists():
        return None
    lab = pd.read_parquet(path)
    lab = lab[lab["judge"].astype(str).str.endswith("#one_goal") & (lab["step"] >= 0)]
    return lab.assign(area=lab["msc"].map(E.norm_code))[["proof_id", "step", "area"]]


def run_expert(design_dir: str | Path = E.DEFAULT_DIR, labels: str | Path | None = None,
               one_goal_labels: str | Path | None = None, out: str | Path = OUT / "expert", B: int = B_DEFAULT,
               echo=print) -> dict:
    D = load_design(design_dir)
    labels = labels or Path(design_dir) / "labels.csv"
    expert = read_expert(labels)
    og = one_goal_for_items(one_goal_labels)
    extra = {"one_goal": og} if og is not None else {}
    # Haiku and Sonnet agree on every sampled step (the population is where they agree), so the consensus speaks for both
    labellers = ["consensus"] + list(extra)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    res: dict = {"labels": str(labels), "items_labelled": int((expert["skip"] == 0).sum()),
                 "items_skipped": int(expert["skip"].sum()), "items_unsure": int(expert["unsure"].sum()),
                 "items_in_sample": int(len(json.loads((Path(design_dir) / "items.json").read_text())["items"])),
                 "minutes_spent": round(float(expert["seconds"].fillna(0).sum()) / 60, 1),
                 "median_seconds_per_item": round(float(expert["seconds"].median()), 1),
                 "one_goal_labels": str(one_goal_labels) if og is not None else None}
    u = attach(D["units"], expert, extra=extra)
    res["all"] = expert_estimates(D, u, B)
    steps = step_table(u, labellers)
    res["all"]["step_accuracy"] = accuracy(steps, labellers)
    uu = attach(D["units"], expert, drop_unsure=True, extra=extra)
    res["without_unsure"] = expert_estimates(D, uu, B, seed=5)
    res["without_unsure"]["step_accuracy"] = accuracy(step_table(uu, labellers), labellers)
    prev = prevalence(D, u, B=min(B, 1000))
    prev.to_csv(out / "area_prevalence.csv", index=False)
    steps.drop_duplicates("item").drop(columns="w_move_end").to_csv(out / "items.csv", index=False)
    u.drop(columns=[c for c in u.columns if c.startswith(("haiku", "sonnet"))]).to_csv(out / "pairs.csv", index=False)
    (out / "summary.json").write_text(json.dumps(res, indent=1, default=float))
    text = expert_report(res, prev)
    (out / "REPORT.md").write_text(text)
    echo(text)
    return res


def _ci(x: list[float], d: int = 3) -> str:
    return f"[{x[0]:.{d}f}, {x[1]:.{d}f}]" if x and np.isfinite(x[0]) else "[n/a]"


def expert_report(res: dict, prev: pd.DataFrame) -> str:
    a = res["all"]
    L = ["# Expert step labels: calibrating the judges", "",
         f"{res['items_labelled']} of {res['items_in_sample']} sampled steps labelled ({res['items_skipped']} "
         f"skipped, {res['items_unsure']} marked unsure; {res['minutes_spent']} min, median {res.get('median_seconds_per_item', float('nan'))} s per step).  Population: the "
         "consensus-labelled steps of the pilot (7,781 proofs).  95% intervals: proofs and draws resampled.", "",
         "## Within-proof matched ratio (rho_wp)", "",
         "| cells | judges | calibrated (difference estimator) | expert only | calibrated / judges |",
         "|---|---|---|---|---|"]
    for k, name in (("all3", "all three (headline 0.90)"), ("head", "cosine")):
        r = a["rho_wp"][k]
        if not r.get("estimable", True):
            name += " (not estimable)"
        L.append(f"| {name} | {r['judge']:.3f} {_ci(r['judge_ci'])} | {r['calibrated']:.3f} {_ci(r['calibrated_ci'])} "
                 f"| {r['expert_only']:.3f} {_ci(r['expert_only_ci'])} | {r['calibrated_over_judge']:.3f} "
                 f"{_ci(r['calibrated_over_judge_ci'])} |")
    notes = [k for k in ("all3", "head") if not a["rho_wp"][k].get("estimable", True)]
    if notes:
        r = a["rho_wp"]["all3"]
        L += ["", f"Not estimable: the expert sees too few far switches for a ratio (calibrated far switches "
              f"{r['calibrated_far_switches']:.0f} {_ci(r['calibrated_far_switches_ci'], 0)} against the judges' "
              f"{r['judge_far_switches']:.0f}, all-three cells), so the interval runs through zero or past 2."]
    s = a["switch_rate"]
    L += ["", "## Switches", "",
          f"- Adjacent switch rate: judges {s['judge']:.3f}, calibrated {s['calibrated']:.3f} {_ci(s['calibrated_ci'])}."]
    if "switch_precision" in a:
        p, r = a["switch_precision"], a["switch_recall"]
        L += [f"- Precision of a judge switch: {p['estimate']:.2f} {_ci(p['ci'], 2)} (n = {p['n']}).",
              f"- Recall of expert switches: {r['estimate']:.2f} {_ci(r['ci'], 2)}; the expert sees a switch in "
              f"{r['expert_switch_share_in_judge_stays']:.2f} of the judges' stays (n = {r['n_stays']})."]
    L += ["", "Share of drawn pairs the expert labels as a switch, all pairs and pairs with both answers sure:", "",
          "| stratum | pairs | expert switch | both sure | expert switch |", "|---|---|---|---|---|"]
    for h, v in a["expert_switch_share"].items():
        L.append(f"| {h} | {v['pairs']} | {v['share']:.2f} | {v['pairs_both_sure']} | {v['share_both_sure']:.2f} |")
    L += ["", "## Step labels against the expert", "",
          "| labeller | items | agreement | kappa | sure: n, agreement, kappa | unsure: n, agreement, kappa | accuracy over moves |",
          "|---|---|---|---|---|---|---|"]
    for n, v in a["step_accuracy"].items():
        L.append(f"| {n} | {v['items']} | {v['agreement_all_items']:.3f} | {v['kappa_all_items']:.3f} | "
                 f"{v['sure_items']}, {v['sure_agreement']:.3f}, {v['sure_kappa']:.3f} | "
                 f"{v['unsure_items']}, {v['unsure_agreement']:.3f}, {v['unsure_kappa']:.3f} | "
                 f"{v['accuracy_over_moves']:.3f} {_ci(v['accuracy_over_moves_ci'])} |")
    w = res["without_unsure"]["rho_wp"]
    ws = res["without_unsure"]["switch_rate"]
    L += ["", "## Without the steps marked unsure", "",
          f"Adjacent switch rate calibrated {ws['calibrated']:.3f} {_ci(ws['calibrated_ci'])}.  rho_wp calibrated: all "
          f"three {w['all3']['calibrated']:.3f} {_ci(w['all3']['calibrated_ci'])}"
          + ("" if w["all3"].get("estimable", True) else " (not estimable)")
          + f", cosine {w['head']['calibrated']:.3f} {_ci(w['head']['calibrated_ci'])}"
          + ("" if w["head"].get("estimable", True) else " (not estimable)") + ".", "",
          "## Area prevalence over move endpoints (top 10)", "", "| area | judges | calibrated |", "|---|---|---|"]
    for _, r in prev.head(10).iterrows():
        L.append(f"| {r['area']} | {r['judge_share']:.3f} | {r['calibrated_share']:.3f} "
                 f"[{r['calibrated_lo']:.3f}, {r['calibrated_hi']:.3f}] |")
    L += ["", "Files: summary.json, pairs.csv (every drawn pair with both labellings), items.csv, area_prevalence.csv."]
    return "\n".join(L) + "\n"


# =========================================================================== one goal


def run_one_goal(labels_path: str | Path, steps_path: str | None = None, claude_labels: str | None = None,
                 out: str | Path | None = None, B: int = B_DEFAULT, seed: int = 0, echo=print) -> dict:
    from . import confound as C
    from . import one_goal as G
    from .context_free import proof_bootstrap

    labels_path = Path(labels_path)
    run_dir = labels_path.parent
    sample = json.loads(G.run_file(labels_path, G.SAMPLE).read_text())
    s_path, l_path = G.data_paths("results/pilot3", steps_path, claude_labels)
    lab = pd.read_parquet(labels_path)
    lab = lab[lab["step"] >= 0].assign(proof_id=lambda d: d["proof_id"].astype(str), step=lambda d: d["step"].astype(int))
    proofs = set(sample["proof_ids"])
    D = C.load_pilot(l_path, s_path, None)
    st = D["steps"][D["steps"]["proof_id"].isin(proofs)].reset_index(drop=True)
    conds = {c: f"#{c}" for c in ("batched", "one_goal", "one_goal_bare")}
    for c, suf in conds.items():
        m = lab[lab["judge"].astype(str).str.endswith(suf)].drop_duplicates(["proof_id", "step"])
        m = m.assign(**{c: m["msc"].map(E.norm_code)})[["proof_id", "step", c]]
        st = st.merge(m, on=["proof_id", "step"], how="left")
    have = [c for c in conds if st[c].notna().any()]
    if "batched" not in have or len(have) < 2:
        raise SystemExit(f"{labels_path} needs batched and one-goal labels; has {have}")
    ones = [c for c in have if c != "batched"]
    out = Path(out or OUT / "one_goal" / run_dir.name)
    out.mkdir(parents=True, exist_ok=True)
    res: dict = {"labels": str(labels_path), "model": sample.get("model"), "proofs_in_sample": len(proofs)}
    M = C.build_matrices(st, log=lambda *_: None)
    for ref_set in ("all_common", "claude_consensus_common"):
        cols = have + (["consensus"] if ref_set.startswith("claude") else [])
        common = st[cols].notna().all(axis=1).to_numpy()
        prs = {c: C.Pairs(st, np.where(common, st[c].to_numpy(object), None), M) for c in cols}
        ref = next(iter(prs.values()))
        W = proof_bootstrap(ref.P, B, seed)
        r = {"steps": int(common.sum()), "proofs": int(ref.P), "rho_wp": {}, "paired": {}, "kappa": {}}
        for kind, cname in (("all3", "all3"), ("head", "headline")):
            rr = {c: C.matched_ratio(p.switch, p.lag, p.cells(cname), p.proof, p.P, W=W) for c, p in prs.items()}
            r["rho_wp"][kind] = {c: {"ratio": v["ratio_wp"], "ci": v.get("ratio_wp_ci"),
                                     "adjacent_rate": v["adjacent_rate"], "coverage": v["coverage"]}
                                 for c, v in rr.items()}
            pairs = [("batched", o) for o in ones] + ([("consensus", o) for o in ones] if "consensus" in rr else [])
            r["paired"][kind] = {f"{a}/{b}": C.paired_ratio(rr[a], rr[b], W) for a, b in pairs}
        sub = st[common]
        for i, a in enumerate(cols):
            for b in cols[i + 1:]:
                r["kappa"][f"{a} vs {b}"] = kappa(sub[a], sub[b])
        res[ref_set] = r
    st[["proof_id", "step"] + have + ["consensus"]].to_csv(out / "steps.csv", index=False)
    (out / "summary.json").write_text(json.dumps(res, indent=1, default=float))
    text = one_goal_report(res)
    (out / "REPORT.md").write_text(text)
    echo(text)
    return res


def one_goal_report(res: dict) -> str:
    L = [f"# One goal per call: {res['model']}", "",
         f"Context-control sample ({res['proofs_in_sample']} proofs).  rho_wp on the same steps, pairs and cells for "
         "each labelling; 95% paired proof bootstrap.  Below 1 for batched / one-goal: coherence that only reading "
         "neighbouring goals produces.", ""]
    for key, title in (("all_common", "Steps labelled in every condition"),
                       ("claude_consensus_common", "Same, and labelled by the Claude consensus")):
        r = res[key]
        L += [f"## {title} ({r['steps']:,} steps, {r['proofs']} proofs)", "", "| labelling | rho_wp all three | rho_wp cosine |",
              "|---|---|---|"]
        for c in r["rho_wp"]["all3"]:
            a, h = r["rho_wp"]["all3"][c], r["rho_wp"]["head"][c]
            L.append(f"| {c} | {a['ratio']:.3f} {_ci(a['ci'])} | {h['ratio']:.3f} {_ci(h['ci'])} |")
        L += ["", "| ratio | all three | cosine |", "|---|---|---|"]
        for k in r["paired"]["all3"]:
            a, h = r["paired"]["all3"][k], r["paired"]["head"][k]
            L.append(f"| {k} | {a['ratio']:.3f} {_ci(a['ci'])} | {h['ratio']:.3f} {_ci(h['ci'])} |")
        L += ["", "| step agreement | n | agreement | kappa |", "|---|---|---|---|"]
        for k, v in r["kappa"].items():
            L.append(f"| {k} | {v['n']} | {v['agreement']:.3f} | {v['kappa']:.3f} |")
        L.append("")
    return "\n".join(L)


# =========================================================================== CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.calibration")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("expert", help="calibrate the judges with the expert's step labels")
    e.add_argument("--design", default=str(E.DEFAULT_DIR))
    e.add_argument("--labels", help="default <design>/labels.csv")
    e.add_argument("--one-goal", help="one-goal labels.parquet to score against the expert too")
    e.add_argument("--out", default=str(OUT / "expert"))
    e.add_argument("--boot", type=int, default=B_DEFAULT)
    o = sub.add_parser("one-goal", help="batched vs one goal per call")
    o.add_argument("--labels", required=True, help="results/one_goal/<model>/labels.parquet")
    o.add_argument("--steps")
    o.add_argument("--claude-labels")
    o.add_argument("--out")
    o.add_argument("--boot", type=int, default=B_DEFAULT)
    a = ap.parse_args(argv)
    if a.cmd == "expert":
        if not a.one_goal:
            found = sorted(Path("results/one_goal").glob("*/labels.parquet"))
            a.one_goal = str(found[0]) if found else None
        run_expert(a.design, a.labels, a.one_goal, a.out, a.boot)
    else:
        run_one_goal(a.labels, a.steps, a.claude_labels, a.out, a.boot)
    return 0


if __name__ == "__main__":
    sys.exit(main())
