"""Where switches arrive, against how common each area is, on every Mathlib proof.

    PYTHONPATH=src python -m markov_lean.arrival_baseline --out results/rebuild/arrival_baseline

Free: no API call, CPU only. The paper's most stable result is the ranking of areas by their share of switch
arrivals, which keeps its rank across judges and reading contexts (``context_structure.pair_run``'s
``dest_spearman``). An area common among labelled steps also receives many switches, so part of that stability could
be base rates. For each pair of labellings on the steps both labelled (proofs of 8 or more kept tactics, as
``one_goal_wide_compare``), over the reference labelling's core areas (each at least 0.5% of its labelled steps):

* ``arrival_rank``: Spearman correlation of the two labellings' arrival shares (as the paper reports);
* ``lift_rank``: Spearman correlation of the two labellings' *lifts*, an area's arrival share divided by its share
  of labelled steps, so that base rates cancel;
* ``base_rank_a``: within the reference labelling, Spearman correlation of arrival share and step share (how much
  of the arrival ranking base rates alone give);
* ``merged_arrival_rank``: ``arrival_rank`` after merging the MSC codes Mathlib's conventions split, {26, 28, 54}
  (real functions, measure and integration, general topology) and {12, 13, 16} (fields, commutative rings,
  associative rings), in both labellings, so that moves between those codes are no longer switches.

95% percentile intervals from a paired bootstrap over proofs (``--boot`` resamples). Writes ``summary.json`` and
``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from . import context_structure as cs
from . import one_goal_wide_compare as ow

MERGE = {"26": "AN", "28": "AN", "54": "AN", "12": "AL", "13": "AL", "16": "AL"}
JOBS = [("haiku", "hC"), ("haiku", "sonnet"), ("consensus", "hC")]
CORE_SHARE = 0.005


def counts(seqs: list, areas: list, merge: dict | None = None):
    """Per proof: labelled steps and switch arrivals in each of ``areas`` (proofs x areas arrays)."""
    ix = {a: i for i, a in enumerate(areas)}
    S = np.zeros((len(seqs), len(areas)))
    A = np.zeros((len(seqs), len(areas)))
    for p, s in enumerate(seqs):
        s = [merge.get(x, x) for x in s] if merge else s
        for x in s:
            if x in ix:
                S[p, ix[x]] += 1
        for x, y in zip(s, s[1:]):
            if x != y and y in ix:
                A[p, ix[y]] += 1
    return S, A


def core(seqs: list, merge: dict | None = None) -> list:
    flat = pd.Series([merge.get(x, x) if merge else x for s in seqs for x in s])
    sh = flat.value_counts(normalize=True)
    return sorted(sh[sh >= CORE_SHARE].index)


def _rho(x, y) -> float:
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3 or np.ptp(x[ok]) == 0 or np.ptp(y[ok]) == 0:
        return float("nan")
    return float(spearmanr(x[ok], y[ok]).statistic)


def pair_stats(seq_a: list, seq_b: list, n_boot: int, seed: int) -> dict:
    areas = core(seq_a)
    Sa, Aa = counts(seq_a, areas)
    Sb, Ab = counts(seq_b, areas)
    areas_m = core(seq_a, MERGE)
    _, Am = counts(seq_a, areas_m, MERGE)
    _, Bm = counts(seq_b, areas_m, MERGE)

    def stats(w):
        sa, aa, sb, ab = (w @ M for M in (Sa, Aa, Sb, Ab))
        am, bm = w @ Am, w @ Bm
        ash, bsh = aa / aa.sum(), ab / ab.sum()
        lift_a, lift_b = ash / (sa / sa.sum()), bsh / (sb / sb.sum())
        return {"arrival_rank": _rho(ash, bsh), "lift_rank": _rho(lift_a, lift_b),
                "base_rank_a": _rho(ash, sa / sa.sum()), "base_rank_b": _rho(bsh, sb / sb.sum()),
                "merged_arrival_rank": _rho(am / am.sum(), bm / bm.sum())}

    P = len(seq_a)
    point = stats(np.ones(P))
    rng = np.random.default_rng(seed)
    boots = {k: [] for k in point}
    for _ in range(n_boot):
        w = np.bincount(rng.integers(0, P, P), minlength=P).astype(float)
        for k, v in stats(w).items():
            boots[k].append(v)
    out = {"proofs": P, "areas": len(areas), "merged_areas": len(areas_m)}
    for k, v in point.items():
        b = np.array(boots[k], float)
        b = b[np.isfinite(b)]
        out[k] = v
        out[k + "_ci"] = [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))] if len(b) else None
    ash = Aa.sum(0) / Aa.sum()
    lift = ash / (Sa.sum(0) / Sa.sum())
    out["top_lift_a"] = [[a, float(l), float(s)] for a, l, s in sorted(zip(areas, lift, ash), key=lambda t: -t[1])[:5]]
    out["top_arrival_a"] = [[a, float(s), float(l)] for a, s, l in sorted(zip(areas, ash, lift), key=lambda t: -t[1])[:5]]
    return out


def run(out: Path, n_boot: int = 1000, seed: int = 0) -> list[dict]:
    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        st = cs.load_table(ow.combined_repro(ow.REPRO, Path(tmp)))
    rows = []
    for a, b in JOBS:
        ps = cs.paired_set(st, a, b, "all")
        r = {"reference": a, "other": b, **pair_stats(ps.seq_a, ps.seq_b, n_boot, seed)}
        rows.append(r)
        print(f"  {a} vs {b}: arrival {r['arrival_rank']:.2f}, lift {r['lift_rank']:.2f} {r['lift_rank_ci']}, "
              f"base {r['base_rank_a']:.2f}, merged {r['merged_arrival_rank']:.2f}, proofs {r['proofs']}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(rows, indent=1))

    def c(r, k):
        ci = r.get(k + "_ci")
        return f"{r[k]:.2f}" + (f" [{ci[0]:.2f}, {ci[1]:.2f}]" if ci else "")

    lines = ["# Where switches arrive, against base rates", "",
             f"Free, no API call. Command: `python -m markov_lean.arrival_baseline --out {out}`. Run time "
             f"{time.time() - t0:.0f} s; {n_boot} paired bootstrap resamples of proofs. Lift: arrival share over step "
             "share. Merged: MSC codes {26, 28, 54} and {12, 13, 16} merged in both labellings.", "",
             "| reference | other | proofs | core areas | arrival rank | lift rank | arrival vs step share (ref) "
             "| arrival vs step share (other) | arrival rank, codes merged |", "|" + "---|" * 9]
    for r in rows:
        lines.append(f"| {cs.NAMES.get(r['reference'], r['reference'])} | {cs.NAMES.get(r['other'], r['other'])} "
                     f"| {r['proofs']:,} | {r['areas']} | {c(r, 'arrival_rank')} | {c(r, 'lift_rank')} "
                     f"| {c(r, 'base_rank_a')} | {c(r, 'base_rank_b')} | {c(r, 'merged_arrival_rank')} |")
    lines += ["", "Top five areas by lift and by arrival share (reference labelling, first row): "
              + json.dumps({"lift": rows[0]["top_lift_a"], "arrival": rows[0]["top_arrival_a"]})]
    (out / "REPORT.md").write_text("\n".join(lines) + "\n")
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="results/rebuild/arrival_baseline")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(Path(a.out), a.boot, a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
