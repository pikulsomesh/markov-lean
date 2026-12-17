"""Transition structure under whole-proof labels and one-goal-at-a-time labels on every Mathlib proof.

    PYTHONPATH=src python -m markov_lean.one_goal_wide_compare --out results/rebuild/one_goal_wide

Free: no API call, CPU only (about 2 minutes). The goal-only labels of Claude Haiku 5.5 (theorem name and statement
hidden, one goal per request, judge ``claude-haiku-5-5#one_goal_bare``) come from two disjoint runs:
``data/repro/claude_one_goal`` (2,114 proofs) and ``data/repro/claude_one_goal_wide`` (the other 6,309 proofs the
API judges labelled, run approved by the author on Dec 17 2026, $13.28 billed). Together they cover all 8,423.

Each row compares two labellings of the same proofs and steps with ``context_structure.pair_run`` (same terms,
same filters: proofs of 8 or more kept tactics with 2 or more steps both labellings labelled; 95% intervals from a
paired bootstrap over proofs, 1,000 resamples). Rows: Haiku whole proof vs Haiku goal only, the consensus vs Haiku
goal only, Haiku whole proof vs Sonnet whole proof (a second judge in the same context, as a yardstick), all on
the proofs with goal-only labels; then Haiku whole vs goal only on the first run's proofs alone (which reproduces
``results/rebuild/context_structure``) and on the new proofs alone.
"""
from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path

import pandas as pd

from . import context_structure as cs

REPRO = Path("data") / "repro"
FIRST = Path("claude_one_goal") / "labels.parquet"
WIDE = Path("claude_one_goal_wide") / "labels.parquet"
JOBS = [("haiku", "hC", "all"), ("consensus", "hC", "all"), ("haiku", "sonnet", "all"),
        ("haiku", "hC", "first run"), ("haiku", "hC", "new proofs")]
COLS = ["phi_pearson", "phi_spearman", "dest_spearman", "jsd"]
SCAL = ["eff_destinations", "asymmetry_explained", "order_information", "irreversibility_excess", "mix_excess_1"]


def combined_repro(repro: Path, tmp: Path) -> Path:
    """A copy of ``repro`` (links) whose claude_one_goal labels hold both runs."""
    for f in repro.iterdir():
        if f.name != "claude_one_goal":
            (tmp / f.name).symlink_to(f.resolve())
    (tmp / "claude_one_goal").mkdir()
    both = pd.concat([pd.read_parquet(repro / FIRST), pd.read_parquet(repro / WIDE)], ignore_index=True)
    both.to_parquet(tmp / FIRST, index=False)
    return tmp


def _ci(v, ci, d=2):
    lo, hi = (ci or [None, None])[:2]
    f = f"{{:.{d}f}}"
    return f.format(v) + (f" [{f.format(lo)}, {f.format(hi)}]" if lo is not None and hi is not None else "")


def run(out: Path, repro: Path = REPRO, n_boot: int = 1000, n_split: int = 200, seed: int = 0) -> pd.DataFrame:
    t0 = time.time()
    first = set(pd.read_parquet(repro / FIRST, columns=["proof_id"])["proof_id"].astype(str))
    with tempfile.TemporaryDirectory() as tmp:
        st = cs.load_table(combined_repro(repro, Path(tmp)))
    st["first"] = st["proof_id"].astype(str).isin(first)
    rows = []
    for a, b, u in JOBS:
        d = st.copy()
        d["cog"] = (d["hC"] != "") & ({"all": True, "first run": d["first"], "new proofs": ~d["first"]}[u])
        r = cs.pair_run(cs.paired_set(d, a, b, "cog"), f"{a} vs {b}", u, n_boot, n_split, seed)
        r.pop("detail", None)
        rows.append(r)
    df = pd.DataFrame(rows)
    out.mkdir(parents=True, exist_ok=True)
    df.to_json(out / "pairs.json", orient="records", indent=1)
    lines = ["# Whole-proof vs one-goal labels on every Mathlib proof", "",
             f"Free, no API call. Command: `python -m markov_lean.one_goal_wide_compare --out {out}`. "
             f"Run time {time.time() - t0:.0f} s; {n_boot} paired bootstrap resamples of proofs. Terms as in "
             "`src/markov_lean/context_structure.py`.", "",
             "| reference | other | proof set | proofs | steps | switches (ref / other) | potential Pearson | potential Spearman "
             "| areas / pairs | arrival rank | effective destinations (ref / other, diff) | share of asymmetry explained "
             "(ref / other) | lag-1 mixing excess (ref / other) |", "|" + "---|" * 13]
    for r in rows:
        lines.append(
            f"| {cs.NAMES.get(r['reference'], r['reference'])} | {cs.NAMES.get(r['other'], r['other'])} | {r['universe']} "
            f"| {r['proofs']:,} | {r['steps']:,} | {r['switches_a']:,} / {r['switches_b']:,} "
            f"| {_ci(r['phi_pearson'], r['phi_pearson_ci'])} | {_ci(r['phi_spearman'], r['phi_spearman_ci'])} "
            f"| {r['shared_core']} / {r['potential_pairs']} | {_ci(r['dest_spearman'], r['dest_spearman_ci'])} "
            f"| {r['eff_destinations_a']:.2f} / {r['eff_destinations_b']:.2f}, "
            f"{_ci(r['eff_destinations_diff'], r['eff_destinations_diff_ci'])} "
            f"| {r['asymmetry_explained_a']:.2f} / {r['asymmetry_explained_b']:.2f} "
            f"| {r['mix_excess_1_a']:.3f} / {r['mix_excess_1_b']:.3f}, diff "
            f"{_ci(r['mix_excess_1_diff'], r['mix_excess_1_diff_ci'], 3)} |")
    (out / "REPORT.md").write_text("\n".join(lines) + "\n")
    return df


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(Path("results") / "rebuild" / "one_goal_wide"))
    ap.add_argument("--repro", default=str(REPRO))
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-split", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(Path(a.out), Path(a.repro), a.n_boot, a.n_split, a.seed)
    print((Path(a.out) / "REPORT.md").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
