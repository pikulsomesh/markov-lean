"""The blinded expert pass (data/expert/blind/): how the judges' step labels compare with labels made from
the goal text alone, and the adjacent switch rate corrected with those labels.

    python -m markov_lean.blind_check                  # reads data/expert/blind/, writes results/reframe/blind_check/

Design (``expert_labels.sample_blind``): adjacent pairs of consensus-labelled steps of the pilot proofs,
50 drawn uniformly from the pairs where the consensus switches area (``A1``, population N_A1) and 50 from the
pairs where it stays (``A0``, N_A0).  The expert sees only the goal before each step.

Quantities, each with a 95% interval:

* Step agreement: the share of labelled steps whose expert area equals the consensus (and Haiku's, Sonnet's)
  label, separately for steps drawn as ends of a judge switch and steps drawn from a judge stay (Wilson).
* Pair confirmation: the share of ``A1`` pairs the expert also labels as a switch, and the share of ``A0``
  pairs the expert labels as a switch.
* Corrected adjacent switch rate: (N_A1 * mean_A1 + N_A0 * mean_A0) / (N_A1 + N_A0), the stratified estimate of
  the share of moves the expert would label a switch (equal to the difference estimator with the judges'
  switch indicator).  Interval: 10,000 bootstrap draws of pairs within each stratum.

Pairs with a "can't tell" on either step are left out (treated as missing at random within the stratum);
a second version also leaves out pairs with an "unsure" on either step.  The expert's labelling time is not
reported.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

DIR = Path("data") / "expert" / "blind"
OUT = Path("results") / "reframe" / "blind_check"
Z = 1.959964


def wilson(k: float, n: float) -> list[float]:
    if n <= 0:
        return [float("nan"), float("nan")]
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * np.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return [float(c - h), float(c + h)]


def _code(v) -> str | None:
    if v is None or (isinstance(v, float) and v != v):
        return None
    t = str(v).strip()
    if not t or t.lower() == "nan":
        return None
    return t.zfill(2) if t.isdigit() else t


def load(d: Path = DIR) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    units = pd.read_csv(d / "design.csv", dtype={"item_i": str, "item_j": str, "proof_id": str,
                                                   "consensus_i": str, "consensus_j": str, "haiku_i": str,
                                                   "haiku_j": str, "sonnet_i": str, "sonnet_j": str})
    lab = pd.read_csv(d / "labels.csv", dtype={"item": str, "msc": str}) if (d / "labels.csv").exists() \
        else pd.DataFrame(columns=["item", "msc", "unsure", "skip"])
    design = json.loads((d / "design.json").read_text())
    return units, lab, design


def steps_table(units: pd.DataFrame, lab: pd.DataFrame) -> pd.DataFrame:
    """One row per (unit, end): the step's judge labels, its stratum and the expert's label."""
    L = {r.item: r for r in lab.itertuples()}
    rows = []
    for u in units.itertuples():
        for side in ("i", "j"):
            item = getattr(u, f"item_{side}")
            r = L.get(item)
            skip = r is None or int(getattr(r, "skip", 0) or 0) == 1
            rows.append({"unit": u.unit, "stratum": u.stratum, "item": item,
                         "consensus": _code(getattr(u, f"consensus_{side}")),
                         "haiku": _code(getattr(u, f"haiku_{side}")), "sonnet": _code(getattr(u, f"sonnet_{side}")),
                         "expert": None if skip else _code(r.msc),
                         "labelled": r is not None, "skip": bool(r is not None and skip),
                         "unsure": bool(r is not None and int(getattr(r, "unsure", 0) or 0) == 1)})
    s = pd.DataFrame(rows)
    return s.drop_duplicates("item")


def pairs_table(units: pd.DataFrame, lab: pd.DataFrame) -> pd.DataFrame:
    L = {r.item: r for r in lab.itertuples()}

    def get(item):
        r = L.get(item)
        if r is None or int(getattr(r, "skip", 0) or 0) == 1:
            return None, False
        return _code(r.msc), int(getattr(r, "unsure", 0) or 0) == 1

    rows = []
    for u in units.itertuples():
        a, ua = get(u.item_i)
        b, ub = get(u.item_j)
        ok = a is not None and b is not None
        rows.append({"unit": u.unit, "stratum": u.stratum, "f_switch": int(u.f_switch), "ok": ok,
                     "sure": ok and not (ua or ub), "e_switch": float(a != b) if ok else np.nan})
    return pd.DataFrame(rows)


def corrected_rate(pairs: pd.DataFrame, N: dict[str, int], sure_only: bool = False, B: int = 10000,
                   seed: int = 0) -> dict:
    use = pairs[pairs.sure] if sure_only else pairs[pairs.ok]
    x = {h: use.loc[use.stratum == h, "e_switch"].to_numpy(float) for h in ("A1", "A0")}
    if any(len(v) == 0 for v in x.values()):
        return {"n": {h: int(len(v)) for h, v in x.items()}, "rate": None, "ci": None}
    w = {h: N[h] / (N["A1"] + N["A0"]) for h in ("A1", "A0")}
    est = sum(w[h] * x[h].mean() for h in x)
    rng = np.random.default_rng(seed)
    boot = np.zeros(B)
    for h in x:
        idx = rng.integers(0, len(x[h]), size=(B, len(x[h])))
        boot += w[h] * x[h][idx].mean(axis=1)
    from .ppi_exact import intervals

    iv = intervals([w["A1"], w["A0"]], [int(x["A1"].sum()), int(x["A0"].sum())], [len(x["A1"]), len(x["A0"])],
                   seed=seed)
    return {"n": {h: int(len(v)) for h, v in x.items()}, "x": {h: int(v.sum()) for h, v in x.items()},
            "exact_ci": [float(v) for v in iv["exact"]], "jeffreys_ci": [float(v) for v in iv["jeffreys"]],
            "confirm_A1": [float(x["A1"].mean()), wilson(x["A1"].sum(), len(x["A1"]))],
            "switch_in_A0": [float(x["A0"].mean()), wilson(x["A0"].sum(), len(x["A0"]))],
            "rate": float(est), "ci": [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))]}


def analyse(d: Path = DIR, B: int = 10000) -> dict:
    units, lab, design = load(d)
    N = {h: int(design["strata"][h]["N"]) for h in ("A1", "A0")}
    judge_rate = N["A1"] / (N["A1"] + N["A0"])
    st = steps_table(units, lab)
    out: dict = {"n_items": int(len(st)), "labelled": int(st.labelled.sum()), "cant_tell": int(st.skip.sum()),
                 "unsure": int(st.unsure.sum()), "population": N, "judge_switch_rate": judge_rate}
    agree = {}
    lab_st = st[st.expert.notna()]
    for name, sel in (("switch_ends", lab_st.stratum == "A1"), ("stays", lab_st.stratum == "A0"),
                      ("all", np.ones(len(lab_st), bool))):
        s = lab_st[sel]
        agree[name] = {"n": int(len(s))}
        for j in ("consensus", "haiku", "sonnet"):
            k = float((s.expert == s[j]).sum())
            agree[name][j] = [k / len(s) if len(s) else float("nan"), wilson(k, len(s))]
    out["agreement"] = agree
    pairs = pairs_table(units, lab)
    out["corrected"] = corrected_rate(pairs, N, False, B)
    out["corrected_sure_only"] = corrected_rate(pairs, N, True, B)
    return out


def _fmt(v) -> str:
    return "n/a" if v is None or v != v else f"{v:.3f}"


def _ci(c) -> str:
    return "n/a" if c is None else f"[{c[0]:.3f}, {c[1]:.3f}]"


def report(res: dict) -> str:
    a = res["agreement"]
    c, cs = res["corrected"], res["corrected_sure_only"]
    lines = ["# Blinded expert labels (goal text only)", "",
             f"- Items: {res['labelled']} of {res['n_items']} labelled; {res['cant_tell']} can't tell, "
             f"{res['unsure']} unsure.",
             f"- Judges' adjacent switch rate (consensus): {_fmt(res['judge_switch_rate'])} "
             f"(A1 {res['population']['A1']:,} of {res['population']['A1'] + res['population']['A0']:,} moves).", "",
             "## Step agreement with the judges", "",
             "| steps | n | consensus | Haiku | Sonnet |", "|---|---|---|---|---|"]
    for k, name in (("switch_ends", "ends of a judge switch"), ("stays", "judge stays"), ("all", "all")):
        r = a[k]
        cells = [f"{_fmt(r[j][0])} {_ci(r[j][1])}" for j in ("consensus", "haiku", "sonnet")]
        lines.append(f"| {name} | {r['n']} | " + " | ".join(cells) + " |")
    lines += ["", "## Adjacent switch rate with the expert's labels", ""]
    for title, r in (("All labelled pairs", c), ("Pairs with no unsure label", cs)):
        if r["rate"] is None:
            lines.append(f"- {title}: not enough labelled pairs yet ({r['n']}).")
            continue
        lines.append(f"- {title} (A1 {r['n']['A1']}, A0 {r['n']['A0']} pairs): judge switches the expert also "
                     f"labels a switch {_fmt(r['confirm_A1'][0])} {_ci(r['confirm_A1'][1])}; judge stays the "
                     f"expert labels a switch {_fmt(r['switch_in_A0'][0])} {_ci(r['switch_in_A0'][1])}; "
                     f"corrected switch rate {_fmt(r['rate'])}, exact interval {_ci(r['exact_ci'])} (Jeffreys "
                     f"{_ci(r['jeffreys_ci'])}; bootstrap {_ci(r['ci'])}, which under-covers when a stratum has few "
                     f"switches) against the judges' {_fmt(res['judge_switch_rate'])}.")
    lines += ["", "Labels from one expert with the goal alone carry their own error, so the corrected rate is the "
              "rate this labeller would give, not a true rate. Pairs with a can't-tell are left out.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.blind_check", description=__doc__.split("\n\n")[0])
    ap.add_argument("--dir", default=str(DIR))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args(argv)
    res = analyse(Path(a.dir), a.boot)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(res, indent=1))
    (out / "REPORT.md").write_text(report(res))
    print(report(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
