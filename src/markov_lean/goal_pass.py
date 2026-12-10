"""Score the goal-only second pass of expert labels (``expert_labels sample-goal``).

    python -m markov_lean.goal_pass --goal-labels data/expert/goal_only/labels.csv \\
        --labels results/calibration/expert/labels.csv

The first pass showed the theorem name and statement with every step, and its labels nearly always give
both steps of a pair one area.  The second pass shows the same steps of the pairs where the judges switch
area (strata ``A1`` and ``F1``) with only the tactic and the goal.  This reports:

* effort (median seconds per step) and how many steps were skipped or marked unsure;
* step agreement of the goal-only labels with the first pass and with the judges' consensus, overall and
  on steps the expert was sure of in both passes;
* per stratum, the share of the judges' switches the expert confirms, in each pass;
* a sensitivity estimate of the switch rate and of ``rho_wp``: the difference estimator of
  ``calibration.py`` with the ``A1``/``F1`` corrections taken from the goal-only labels and the ``A0``/``F0``
  corrections from the first pass.  The strata are disjoint draws, so this mixes the passes without
  reweighting; it answers "what if the goal-only labels are the truth on the switch pairs".

Writes ``results/calibration/goal_only/`` (``REPORT.md``, ``summary.json``, ``items.csv``, ``pairs.csv``).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import calibration as C
from . import expert_labels as E

OUT = Path("results") / "calibration" / "goal_only"


def read_goal(labels: str | Path, items: str | Path = E.GOAL_DIR / "items.json") -> pd.DataFrame:
    """Goal-only labels keyed by the first-pass item they repeat (``item`` = ``source_item``)."""
    src = {it["item"]: it["source_item"] for it in json.loads(Path(items).read_text())["items"]}
    g = C.read_expert(labels)
    g = g[g["item"].isin(src)].copy()
    g["goal_item"] = g["item"]
    g["item"] = g["item"].map(src)
    return g


def mixed_units(units: pd.DataFrame, first: pd.DataFrame, goal: pd.DataFrame,
                strata: tuple[str, ...] = E.GOAL_STRATA, drop_unsure: bool = False) -> pd.DataFrame:
    """Pairs with the goal-only labels on ``strata`` and the first-pass labels elsewhere (index kept)."""
    m = units["stratum"].isin(strata)
    a = C.attach(units[m], goal, drop_unsure=drop_unsure)
    b = C.attach(units[~m], first, drop_unsure=drop_unsure)
    return pd.concat([a, b]).sort_index()


def step_compare(first: pd.DataFrame, goal: pd.DataFrame, units: pd.DataFrame,
                 one_goal: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per goal-only step: both passes' areas, the judges' consensus and, when given, the one-goal
    judge's area (``calibration.one_goal_for_items``)."""
    cons = {}
    for s in ("i", "j"):
        cons.update(dict(zip(units[f"item_{s}"], units[f"consensus_{s}"].map(E.norm_code))))
    f = first.set_index("item")
    og = {} if one_goal is None else {(str(p), int(t)): a for p, t, a in
                                      zip(one_goal["proof_id"], one_goal["step"], one_goal["area"])}
    rows = []
    for _, r in goal.iterrows():
        it = r["item"]
        fr = f.loc[it] if it in f.index else None
        rows.append({"goal_item": r["goal_item"], "item": it, "proof_id": r["proof_id"], "step": int(r["step"]),
                     "goal_only": None if r["skip"] else r["msc"], "goal_unsure": int(r["unsure"]),
                     "goal_seconds": float(r.get("seconds") or 0),
                     "first_pass": None if fr is None or fr["skip"] else fr["msc"],
                     "first_unsure": 0 if fr is None else int(fr["unsure"]),
                     "first_seconds": float(fr["seconds"] or 0) if fr is not None else float("nan"),
                     "consensus": cons.get(it),
                     "one_goal": og.get((str(r["proof_id"]), int(r["step"]))) if og else None})
    return pd.DataFrame(rows)


def _span_minutes(lab: pd.DataFrame) -> float:
    """Minutes from the first saved answer to the last (``labelled_at``), the wall-clock time of the pass."""
    t = pd.to_datetime(lab.get("labelled_at"), errors="coerce").dropna()
    return round(float((t.max() - t.min()).total_seconds()) / 60, 1) if len(t) > 1 else float("nan")


def _agree(df: pd.DataFrame, a: str, b: str) -> dict:
    d = df[df[a].notna() & df[b].notna()]
    k = C.kappa(d[a].astype(str), d[b].astype(str))
    return {"n": int(k["n"]), "agreement": k["agreement"], "kappa": k["kappa"]}


def one_goal_switch_shares(units: pd.DataFrame, og: pd.DataFrame, strata: tuple[str, ...]) -> dict:
    """Per stratum, the share of the sampled pairs where the one-goal judge gives the two steps different areas."""
    m = {(str(p), int(t)): a for p, t, a in zip(og["proof_id"], og["step"], og["area"])}
    out = {}
    for h in strata:
        x = units[units["stratum"] == h]
        a = [m.get((str(p), int(t))) for p, t in zip(x["proof_id"], x["step_i"])]
        b = [m.get((str(p), int(t))) for p, t in zip(x["proof_id"], x["step_j"])]
        ok = [i is not None and j is not None for i, j in zip(a, b)]
        sw = [i != j for i, j, k in zip(a, b, ok) if k]
        out[h] = {"pairs": int(sum(ok)), "switch_share": float(np.mean(sw)) if sw else float("nan")}
    return out


def switch_shares(u_first: pd.DataFrame, u_goal: pd.DataFrame, strata: tuple[str, ...]) -> dict:
    out = {}
    for h in strata:
        res = {}
        for name, u in (("first_pass", u_first), ("goal_only", u_goal)):
            x = u[(u["stratum"] == h) & u["usable"]]
            sure = x[(x["unsure_i"] == 0) & (x["unsure_j"] == 0)]
            res[name] = {"pairs": int(len(x)), "switch_share": float(x["g"].mean()) if len(x) else float("nan"),
                         "sure_pairs": int(len(sure)),
                         "sure_switches": int(sure["g"].sum()) if len(sure) else 0}
        out[h] = res
    return out


def run(goal_labels: str | Path, labels: str | Path, design_dir: str | Path = E.DEFAULT_DIR,
        goal_items: str | Path = E.GOAL_DIR / "items.json", out: str | Path = OUT, B: int = C.B_DEFAULT,
        echo=print, one_goal_labels: str | Path | None = None) -> dict:
    D = C.load_design(design_dir)
    units = D["units"]
    first = C.read_expert(labels)
    goal = read_goal(goal_labels, goal_items)
    strata = tuple(json.loads(Path(goal_items).read_text()).get("strata", E.GOAL_STRATA))
    n_items = len(json.loads(Path(goal_items).read_text())["items"])
    og = C.one_goal_for_items(one_goal_labels)
    steps = step_compare(first, goal, units, og)
    sure = steps[(steps["goal_unsure"] == 0) & (steps["first_unsure"] == 0)]
    res: dict = {
        "goal_labels": str(goal_labels), "first_pass_labels": str(labels), "strata": list(strata),
        "items_in_pass": n_items, "items_labelled": int((goal["skip"] == 0).sum()),
        "items_skipped": int(goal["skip"].sum()), "items_unsure": int(goal["unsure"].sum()),
        "median_seconds_goal": float(np.median(steps["goal_seconds"])) if len(steps) else float("nan"),
        "median_seconds_first_same_steps": float(np.nanmedian(steps["first_seconds"])) if len(steps) else float("nan"),
        "minutes_first_to_last": _span_minutes(goal),
        "agreement": {"goal_vs_first": _agree(steps, "goal_only", "first_pass"),
                      "goal_vs_consensus": _agree(steps, "goal_only", "consensus"),
                      "first_vs_consensus": _agree(steps, "first_pass", "consensus"),
                      "sure_goal_vs_first": _agree(sure, "goal_only", "first_pass"),
                      "sure_goal_vs_consensus": _agree(sure, "goal_only", "consensus")},
    }
    if og is not None:
        res["one_goal_labels"] = str(one_goal_labels)
        res["agreement"].update({"goal_vs_one_goal": _agree(steps, "goal_only", "one_goal"),
                                 "first_vs_one_goal": _agree(steps, "first_pass", "one_goal"),
                                 "one_goal_vs_consensus": _agree(steps, "one_goal", "consensus"),
                                 "sure_goal_vs_one_goal": _agree(sure, "goal_only", "one_goal")})
        res["one_goal_switch_shares"] = one_goal_switch_shares(units, og, strata)
    u_first = C.attach(units, first)
    u_mixed = mixed_units(units, first, goal, strata)
    res["switch_shares"] = switch_shares(u_first, u_mixed, strata)
    res["estimates_first_pass"] = C.expert_estimates(D, u_first, B)
    res["estimates_goal_on_switch_pairs"] = C.expert_estimates(D, u_mixed, B)
    u_mixed_sure = mixed_units(units, C.read_expert(labels), goal, strata, drop_unsure=True)
    res["estimates_goal_on_switch_pairs_without_unsure"] = C.expert_estimates(D, u_mixed_sure, B, seed=5)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    steps.to_csv(out / "items.csv", index=False)
    u_mixed[u_mixed["stratum"].isin(strata)].drop(
        columns=[c for c in u_mixed.columns if c.startswith(("haiku", "sonnet"))]).to_csv(out / "pairs.csv", index=False)
    (out / "summary.json").write_text(json.dumps(res, indent=1, default=float))
    text = report(res)
    (out / "REPORT.md").write_text(text)
    echo(text)
    return res


def _pct(x: float) -> str:
    return f"{100 * x:.0f}%" if np.isfinite(x) else "n/a"


def _rho(r: dict) -> str:
    """A calibrated ratio, or "not estimable" when the expert sees too few far switches for one
    (``calibration.expert_estimates``' flag); the raw value stays in summary.json."""
    if not r.get("estimable", True):
        return "not estimable"
    return f"{r['calibrated']:.3f} {C._ci(r['calibrated_ci'])}"


def report(res: dict) -> str:
    a = res["agreement"]
    L = ["# Goal-only second pass of expert labels", "",
         f"Steps: {res['items_labelled']} labelled of {res['items_in_pass']} ({res['items_skipped']} can't tell, "
         f"{res['items_unsure']} unsure), the steps of the sampled pairs in strata {', '.join(res['strata'])} "
         "(where the judges' consensus switches area), shown with only the tactic and the goal.",
         f"Median time per step: {res['median_seconds_goal']:.0f} s here, against "
         f"{res['median_seconds_first_same_steps']:.0f} s for the same steps in the first pass; "
         f"{res['minutes_first_to_last']:.0f} minutes from the first answer to the last.", "",
         "## Step agreement", "",
         "| comparison | steps | agreement | kappa |", "|---|---:|---:|---:|"]
    names = {"goal_vs_first": "goal-only vs first pass", "goal_vs_consensus": "goal-only vs judges",
             "first_vs_consensus": "first pass vs judges", "sure_goal_vs_first": "same, sure in both passes",
             "sure_goal_vs_consensus": "goal-only vs judges, sure in both passes",
             "goal_vs_one_goal": "goal-only vs one-goal judge", "first_vs_one_goal": "first pass vs one-goal judge",
             "one_goal_vs_consensus": "one-goal judge vs judges",
             "sure_goal_vs_one_goal": "goal-only vs one-goal judge, sure in both passes"}
    for k, v in a.items():
        L.append(f"| {names[k]} | {v['n']} | {_pct(v['agreement'])} | {v['kappa']:.2f} |")
    L += ["", "## The judges' switches the expert confirms", "",
          "| stratum | pass | usable pairs | expert switch share | sure pairs | sure switches |",
          "|---|---|---:|---:|---:|---:|"]
    for h, d in res["switch_shares"].items():
        for name, v in d.items():
            L.append(f"| {h} | {name.replace('_', ' ')} | {v['pairs']} | {_pct(v['switch_share'])} | "
                     f"{v['sure_pairs']} | {v['sure_switches']} |")
        if "one_goal_switch_shares" in res:
            v = res["one_goal_switch_shares"][h]
            L.append(f"| {h} | one-goal judge | {v['pairs']} | {_pct(v['switch_share'])} | | |")
    L += ["", "## Calibrated estimates", "",
          "First pass everywhere, against goal-only labels on the switch pairs (first pass on the rest). "
          "95% intervals resample proofs and the sampled pairs.", "",
          "| quantity | judges | first pass | goal-only on switch pairs | same, without unsure |",
          "|---|---|---|---|---|"]
    e1, e2, e3 = (res["estimates_first_pass"], res["estimates_goal_on_switch_pairs"],
                  res["estimates_goal_on_switch_pairs_without_unsure"])
    sw = e1["switch_rate"]
    L.append(f"| switch rate per move | {sw['judge']:.3f} {C._ci(sw['judge_ci'])} | "
             f"{sw['calibrated']:.3f} {C._ci(sw['calibrated_ci'])} | "
             f"{e2['switch_rate']['calibrated']:.3f} {C._ci(e2['switch_rate']['calibrated_ci'])} | "
             f"{e3['switch_rate']['calibrated']:.3f} {C._ci(e3['switch_rate']['calibrated_ci'])} |")
    for k, lab in (("all3", "rho_wp, all three measures"), ("head", "rho_wp, cosine cells")):
        r1, r2, r3 = e1["rho_wp"][k], e2["rho_wp"][k], e3["rho_wp"][k]
        L.append(f"| {lab} | {r1['judge']:.3f} {C._ci(r1['judge_ci'])} | {_rho(r1)} | {_rho(r2)} | {_rho(r3)} |")
    if "switch_precision" in e2:
        p1, p2 = e1["switch_precision"], e2["switch_precision"]
        L += ["", f"Share of the judges' adjacent switches the expert confirms: first pass "
                  f"{p1['estimate']:.2f} {C._ci(p1['ci'], 2)}, goal-only {p2['estimate']:.2f} {C._ci(p2['ci'], 2)}."]
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.goal_pass", description=__doc__.split("\n\n")[0])
    ap.add_argument("--goal-labels", default=str(E.GOAL_DIR / "labels.csv"))
    ap.add_argument("--labels", default="results/calibration/expert/labels.csv", help="first-pass labels")
    ap.add_argument("--design", default=str(E.DEFAULT_DIR))
    ap.add_argument("--goal-items", default=str(E.GOAL_DIR / "items.json"))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--boot", type=int, default=C.B_DEFAULT)
    ap.add_argument("--one-goal", default=None, help="the one-goal judge's labels.parquet, to compare with it too")
    a = ap.parse_args(argv)
    run(a.goal_labels, a.labels, a.design, a.goal_items, a.out, a.boot, one_goal_labels=a.one_goal)
    return 0


if __name__ == "__main__":
    sys.exit(main())
