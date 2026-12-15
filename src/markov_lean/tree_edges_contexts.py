"""Goal-tree edge analysis (``markov_lean.tree_edges``) on one judge's labels in three reading contexts.

    PYTHONPATH=src python -m markov_lean.tree_edges_contexts [--out results/reframe/tree_edges_contexts]

The tree analysis reads consensus labels (the area both Claude judges give).  Here each run instead uses one
labelling of Claude Haiku 5.5 on the 2,114 proofs of the Claude one-goal run (``data/repro/claude_one_goal``):

* ``haiku_A``: whole proof (Haiku's pilot labels, ``data/repro/pilot_judge_labels.parquet``), on the same proofs;
* ``haiku_B``: one goal per request, statement shown (``claude-haiku-5-5#one_goal``);
* ``haiku_C``: one goal per request, name and statement hidden (``claude-haiku-5-5#one_goal_bare``);
* ``haiku_D``: the previous, current and next goal, names hidden (``data/repro/claude_contexts``,
  ``claude-haiku-5-5#neighbours_bare``);
* ``haiku_E``: one goal with the names of the lemmas its tactic cites, names hidden (``#premises_bare``).

With ``--set de`` all five contexts run on the 2,000 proofs that have D and E labels (default output
``results/reframe/tree_edges_contexts_de``), so the five ratios are on identical steps.

Each labelling is written under both judge names, so the consensus rule of ``tree_edges`` keeps every Haiku label
unchanged.  The three runs share steps, goal trees, reference pairs and the goal-only classifier; only the labels
differ.  No API call.  Writes one subdirectory per context and ``summary.csv`` with the tree-edge ratio, its
classifier-calibrated value and the relabel null for each.
"""
from __future__ import annotations

import argparse
import csv
import json
import tempfile
from pathlib import Path

import pandas as pd

from . import tree_edges

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
COG = Path("data/repro/claude_one_goal/labels.parquet")
CTX = Path("data/repro/claude_contexts/labels.parquet")
PILOT = Path("data/repro/pilot_judge_labels.parquet")
DEFAULT_OUT = Path("results/reframe/tree_edges_contexts")
DE_OUT = Path("results/reframe/tree_edges_contexts_de")
CONTEXTS = {"haiku_A": None, "haiku_B": f"{HAIKU}#one_goal", "haiku_C": f"{HAIKU}#one_goal_bare"}
DE_CONTEXTS = {**CONTEXTS, "haiku_D": f"{HAIKU}#neighbours_bare", "haiku_E": f"{HAIKU}#premises_bare"}


def labels_for(context: str, cog: Path = COG, pilot: Path = PILOT, ctx: Path = CTX,
               proofs: set | None = None) -> pd.DataFrame:
    c = pd.read_parquet(cog)
    if proofs is None:
        proofs = set(c.loc[c["judge"] == f"{HAIKU}#one_goal", "proof_id"])
    tag = DE_CONTEXTS[context]
    if tag is None:
        p = pd.read_parquet(pilot)
        d = p[p["judge"] == HAIKU]
    elif tag.endswith(("#neighbours_bare", "#premises_bare")):
        x = pd.read_parquet(ctx)
        d = x[x["judge"] == tag]
    else:
        d = c[c["judge"] == tag]
    d = d[d["proof_id"].isin(proofs)]
    d = d[["proof_id", "step", "msc", "confidence"]]
    both = pd.concat([d.assign(judge=HAIKU), d.assign(judge=SONNET)], ignore_index=True)
    return both[["proof_id", "step", "judge", "msc", "confidence"]]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--set", choices=("abc", "de"), default="abc",
                    help="abc: contexts A to C on 2,114 proofs; de: A to E on the 2,000 proofs with D and E labels")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--n-boot", type=int, default=500)
    ap.add_argument("--n-perm", type=int, default=50)
    ap.add_argument("--n-topo", type=int, default=10)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    out = a.out or (DE_OUT if a.set == "de" else DEFAULT_OUT)
    a.out = out
    contexts, proofs = CONTEXTS, None
    if a.set == "de":
        x = pd.read_parquet(CTX)
        contexts = DE_CONTEXTS
        proofs = set(x.loc[x["judge"] == f"{HAIKU}#neighbours_bare", "proof_id"]) & set(
            x.loc[x["judge"] == f"{HAIKU}#premises_bare", "proof_id"])
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for ctx in contexts:
            f = Path(tmp) / f"{ctx}.parquet"
            labels_for(ctx, proofs=proofs).to_parquet(f)
            tree_edges.run(f, out=a.out / ctx, n_boot=a.n_boot, n_perm=a.n_perm, n_topo=a.n_topo, seed=a.seed)
            rows.append(summary_row(ctx, a.out / ctx))
    write_summary(rows, a.out / "summary.csv")
    return 0


def summary_row(ctx: str, d: Path) -> dict:
    et = {r["type"]: r for r in csv.DictReader((d / "edge_types.csv").open())}
    s = json.loads((d / "summary.json").read_text())
    ab = et["A+B"]
    row = {"context": ctx, "tree_edge_pairs": ab["pairs"], "rho": ab["rho"],
           "rho_ci": f"[{ab['rho_ci_lo']}, {ab['rho_ci_hi']}]", "calibrated": ab["calibrated"],
           "calibrated_ci": f"[{ab['calibrated_ci_lo']}, {ab['calibrated_ci_hi']}]"}
    for t in ("A", "B", "C", "F"):
        row[f"rho_{t}"] = et[t]["rho"]
    null = s["relabel_null"]["depth_similarity"]["tree_edges"]
    row["null_mean"] = null["null_mean"]
    row["observed_over_null"] = null["observed_minus_null"]["ratio"]
    row["observed_over_null_ci"] = str(null["observed_minus_null"]["ratio_ci"])
    return row


def write_summary(rows: list[dict], path: Path) -> None:
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    raise SystemExit(main())
