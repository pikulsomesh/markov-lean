"""Topic-matched AI against human pairs on one judge's per-proof statistics.

The pairs come from ``pairs`` in a groups config (``configs/ai_human_extra.yaml``: Math Inc's strong PNT
against PNT+, Math Inc's sphere packing against the human sphere-packing project). For each pair and label
source (``judge``, and the judge-free ``premise`` labels) it gives the switch ratio of each side, the
difference AI minus human, plain and length-adjusted, with a 95% bootstrap interval over proofs (one project
per side, so no project level), and the paired difference on theorems that share a name.

Reads ``<work>/<case>[~exact_denested]/proofs_<labels>.csv`` (``ai_cases run --work``); writes
``pairs.json`` and ``PAIRS.md`` to ``--out``. No API call.

    python scripts/topic_pairs.py --work results/ai_vs_human_nim/<slug>/work_extra \
        --groups configs/ai_human_extra.yaml --out results/ai_vs_human_nim/<slug>/analysis_extra
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
import yaml

from markov_lean.ai_human import _finish, group_comparison, pair_comparison


def _load(work: Path, case: str, labels: str, denest: bool) -> pd.DataFrame | None:
    f = work / (f"{case}~exact_denested" if denest else case) / f"proofs_{labels}.csv"
    if not f.exists():
        return None
    p = pd.read_csv(f).rename(columns={"shuffle_switch_rate": "shuffle"})
    return _finish(p[["proof_id", "length", "switch_rate", "shuffle", "has_switch"]], case, "pair")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", required=True, type=Path)
    ap.add_argument("--groups", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--judge-name", default="judge")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--n-perm", type=int, default=1000)
    ap.add_argument("--min-proofs", type=int, default=30)
    a = ap.parse_args()
    cfg = yaml.safe_load(a.groups.read_text()) or {}
    names = cfg.get("names", {})
    margin = float(cfg.get("equivalence_margin", 0.05))
    res: dict = {"judge": a.judge_name, "pairs": []}
    # judge rows: the sample already skipped nested parents; premise rows: without nested parents, as in
    # the main table's like-for-like line
    for human, ai in cfg.get("pairs", []):
        for labels, denest in (("judge", False), ("premise", True)):
            h, x = _load(a.work, human, labels, denest), _load(a.work, ai, labels, denest)
            row = {"human": human, "ai": ai, "labels": labels, "no_nesting": denest}
            if h is None or x is None or min(len(h), len(x)) < a.min_proofs:
                row["status"] = "too few proofs" if h is not None and x is not None else "missing"
                row["proofs"] = {human: 0 if h is None else len(h), ai: 0 if x is None else len(x)}
                res["pairs"].append(row)
                continue
            d = pd.concat([h, x], ignore_index=True)
            g = group_comparison(d, {ai: "ai", human: "human"}, a.n_boot, a.n_perm, margin, 0)
            pc = pair_comparison(d, human, ai, a.n_boot, a.n_perm, 0)
            row["proofs"] = {human: len(h), ai: len(x)}
            row["median_length"] = {human: float(h["length"].median()), ai: float(x["length"].median())}
            for adj in ("plain", "length_adjusted"):
                e = g.get(adj) or {}
                row[adj] = {"ai_ratio": (e.get("ai") or {}).get("ratio"),
                            "human_ratio": (e.get("human") or {}).get("ratio"),
                            "difference": e.get("ratio_difference"), "ci95": e.get("ratio_difference_ci95"),
                            "equivalent_within_margin": e.get("equivalent_within_margin")}
            row["same_theorem"] = pc.get("same_theorem")
            res["pairs"].append(row)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "pairs.json").write_text(json.dumps(res, indent=1))

    def f(v, s=False):
        return "–" if v is None else (f"{v:+.3f}" if s else f"{v:.3f}")

    lines = [f"# Topic-matched AI against human pairs ({a.judge_name})", "",
             "`python scripts/topic_pairs.py`. Each pair is one AI-written and one human-written project on the "
             "same mathematics. Ratio = mean switch rate / mean within-proof shuffle rate (below 1 = proofs stay "
             "in an area more than a random order would). Difference = AI minus human, 95% bootstrap interval "
             "over proofs; length-adjusted reweights both sides to one distribution over length bins. Judge rows "
             "use the judge's sample (nested parents skipped); premise rows are the judge-free labels without "
             f"nested parents. Equivalent = the 90% interval lies within ±{margin}.", "",
             "| pair | labels | proofs (AI / human) | AI ratio | human ratio | difference [95% CI] | "
             "length-adjusted [95% CI] | same-name theorems |", "|---|---|---|---|---|---|---|---|"]
    for r in res["pairs"]:
        nm = f"{names.get(r['ai'], r['ai'])} vs {names.get(r['human'], r['human'])}"
        if "plain" not in r:
            lines.append(f"| {nm} | {r['labels']} | {r['proofs'][r['ai']]} / {r['proofs'][r['human']]} | "
                         f"– | – | {r['status']} | – | – |")
            continue
        p, l = r["plain"], r["length_adjusted"]
        lines.append(f"| {nm} | {r['labels']} | {r['proofs'][r['ai']]:,} / {r['proofs'][r['human']]:,} | "
                     f"{f(p['ai_ratio'])} | {f(p['human_ratio'])} | {f(p['difference'], 1)} "
                     f"[{f(p['ci95'][0], 1)}, {f(p['ci95'][1], 1)}]{' (equivalent)' if p['equivalent_within_margin'] else ''} | "
                     f"{f(l['difference'], 1)} [{f(l['ci95'][0], 1)}, {f(l['ci95'][1], 1)}]"
                     f"{' (equivalent)' if l['equivalent_within_margin'] else ''} | {(r.get('same_theorem') or {}).get('n', 0)} |")
    lines += ["", "Bounds: one project per side, so the interval covers proofs, not projects; one authoring "
              "system on the AI side (Math Inc's Gauss).", ""]
    (a.out / "PAIRS.md").write_text("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
