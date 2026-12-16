"""Haiku's whole-proof labels without the proof-level label, against its other labellings of the same steps.

    PYTHONPATH=src python -m markov_lean.haiku_no_proof_label_compare --out results/reframe/haiku_no_proof_label \\
        [--n-boot 2000] [--seed 0] [--run data/repro/claude_no_proof_label]

Free: no API call, CPU only.  The run (``claude_one_goal --design no_proof_label``) shows Claude Haiku 5.5 the whole
proof and asks for every step's label in one answer, with the system prompt of the no-bookkeeping run minus the line
that asks for one area for the whole proof, twice per proof.  Labellings compared, all by Haiku:

* ``no_pl`` and ``no_pl_r2``: the two calls of this run (judges ``claude-haiku-5-5#no_proof_label`` and
  ``claude-haiku-5-5#no_proof_label_r2``);
* ``whole_nobk``: the same request with the proof-level line kept (``haiku/A-nobk``); the two prompts differ only in
  that line, so ``whole_nobk`` against ``no_pl`` isolates the proof-level request;
* ``whole``: the production whole-proof prompt (``haiku/A``);
* ``proof_view``: the whole proof in view, one step labelled per request (``claude_proof_view``);
* ``goal``: one goal per request, name and statement hidden (``haiku/C``).

Every labelling is restricted to the proofs the proof-view run labelled in full (as in
``haiku_proof_view_compare``) and that this run labelled, put in one universe and compared on the steps all of them
labelled (``proof_bare_compare.common_steps``): per labelling the share of proofs with a switch and ``rho_wp``, per
pair agreement, kappa and the ``rho_wp`` ratio, and the matched adjacent and far switch rates of the pairs in
``CONTRASTS``.  ``no_pl`` against ``no_pl_r2`` gives the call-to-call noise of one labelling.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``views.csv``, ``pairs.csv`` and ``adjacent_far.csv``.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from pathlib import Path

import pandas as pd

from . import annotation_matrix as AM
from . import haiku_proof_view_compare as HPV
from . import proof_bare_compare as PB

RUN = AM.REPRO / "claude_no_proof_label"
MODEL = "claude-haiku-5-5"
JUDGES = {"no_pl": f"{MODEL}#no_proof_label", "no_pl_r2": f"{MODEL}#no_proof_label_r2"}
DEFAULT_OUT = Path("results/reframe/haiku_no_proof_label")
UNIVERSE = "haiku_np"
VIEWS = ("no_pl", "no_pl_r2", "whole_nobk", "whole", "proof_view", "goal")
REGISTRY_KEYS = {"whole_nobk": "haiku/A-nobk", "whole": "haiku/A", "goal": "haiku/C"}
NAMES = {"no_pl": "whole proof, all labels in one answer, no proof-level label (call 1)",
         "no_pl_r2": "the same request, call 2",
         "whole_nobk": "whole proof, all labels in one answer, proof-level label asked (no bookkeeping line)",
         "whole": "whole proof, production prompt", "proof_view": HPV.NAMES["proof_view"],
         "goal": HPV.NAMES["goal"]}
CONTRASTS = (("whole_nobk", "no_pl"), ("no_pl", "no_pl_r2"), ("whole", "no_pl"), ("no_pl", "proof_view"),
             ("no_pl", "goal"))


def label_sets(keep: set[str], np_labels: Path, pv_labels: Path) -> list[AM.LabelSet]:
    AM.default_registry()
    sets = [AM.LabelSet(k, "Haiku", k.upper(), UNIVERSE,
                        HPV._restrict(lambda P, j=j: AM.judge_rows(np_labels, j), keep), str(np_labels),
                        note=NAMES[k]) for k, j in JUDGES.items()]
    for view, key in REGISTRY_KEYS.items():
        ls = AM.REGISTRY[key]
        sets.append(dataclasses.replace(ls, key=view, universe=UNIVERSE, load=HPV._restrict(ls.load, keep),
                                        note=f"{NAMES[view]} ({key})", parents=()))
    sets.insert(4, AM.LabelSet("proof_view", "Haiku", "PV", UNIVERSE,
                               HPV._restrict(lambda P: AM.judge_rows(pv_labels, HPV.JUDGE), keep), str(pv_labels),
                               note=NAMES["proof_view"]))
    return sets


def adjacent_far_rates(data: AM.Data, keys: list[str], B: int, seed: int, log=print) -> list[dict]:
    saved = HPV.CONTRASTS
    HPV.CONTRASTS = CONTRASTS
    try:
        return HPV.adjacent_far_rates(data, keys, B, seed, log)
    finally:
        HPV.CONTRASTS = saved


def report(res: dict) -> str:
    c = res["run"]
    L = ["# Haiku without the proof-level label, against its other labellings", "",
         f"Command: `{res['command']}`. No API call. 95% percentile bootstrap intervals over proofs "
         f"({res['n_boot']} resamples, seed {res['seed']}); cells: all three goal-similarity measures.", "",
         f"- Run: {c['requests']:,} requests, ${c['usd']:.2f} (`{c['source']}`); {c['labelled_proofs']:,} proofs "
         f"labelled by both calls; {c['covered_proofs']:,} of them also labelled in full by the proof-view run "
         f"and used here.", ""]
    for k, v in res["label_sets"].items():
        L.append(f"- `{k}`: {v['note']}; {v['labelled_steps']:,} steps on these proofs ({v['source']})")
    body = HPV.report({**res, "echo": {"echo_differs": 0, "answers": 0, "echo_differs_share": 0.0,
                                       "echo_missing": 0, "handling": ""},
                       "run": {**c, "dropped_with_labels": 0}})
    tables = body[body.index("\n## Each labelling"):]
    return "\n".join(L) + "\n" + tables


def run(out: str | Path = DEFAULT_OUT, n_boot: int = 2000, seed: int = 0, run_dir: Path = RUN,
        pv_dir: Path = HPV.RUN, paths: dict | None = None, log=print) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    np_labels, pv_labels = Path(run_dir) / "labels.parquet", Path(pv_dir) / "labels.parquet"
    lab = pd.read_parquet(np_labels)
    lab = lab.assign(proof_id=lab["proof_id"].astype(str))
    both = set.intersection(*(set(lab.loc[lab["judge"] == j, "proof_id"]) for j in JUDGES.values()))
    pv = pd.read_parquet(pv_labels)
    pv = pv.assign(proof_id=pv["proof_id"].astype(str))
    keep = both & HPV.covered_proofs(pv, HPV.dropped_proofs(Path(pv_dir)))
    spent = json.loads((Path(run_dir) / "summary.json").read_text())
    res: dict = {
        "command": f"PYTHONPATH=src python -m markov_lean.haiku_no_proof_label_compare --out {out} "
                   f"--n-boot {n_boot} --seed {seed}",
        "n_boot": n_boot, "seed": seed, "cells": "all3",
        "run": {"source": (Path(run_dir) / "summary.json").as_posix(),
                "requests": int(spent.get("spent", {}).get(MODEL, {}).get("requests", 0)),
                "usd": float(spent.get("spent_usd", float("nan"))), "labelled_proofs": len(both),
                "covered_proofs": len(keep)}}
    t0 = time.time()
    data = AM.load_data(paths or AM.default_paths(), label_sets(keep, np_labels, pv_labels), log=log)
    keys = [k for k in VIEWS if k in {ls.key for ls in data.sets}]
    if keys != list(VIEWS):
        raise RuntimeError(f"label sets missing: {sorted(set(VIEWS) - set(keys))} ({data.skipped})")
    res["label_sets"] = {ls.key: {"source": ls.source, "note": ls.note,
                                  "labelled_steps": int(data.st[ls.key].notna().sum())} for ls in data.sets}
    res["views"], res["common_steps"] = PB.views_on_common_steps(data, keys, n_boot, seed, log)
    log(f"  views ({time.time() - t0:.0f}s)")
    res["pairs"] = HPV.pairs_on_common_steps(data, keys, n_boot, seed, log)
    log(f"  pairs ({time.time() - t0:.0f}s)")
    res["adjacent_far"] = adjacent_far_rates(data, keys, n_boot, seed, log)
    log(f"  adjacent and far rates ({time.time() - t0:.0f}s)")
    (out / "summary.json").write_text(json.dumps(AM._jsonable(res), indent=1))
    PB.views_table(res).to_csv(out / "views.csv", index=False)
    PB.pairs_table(res).to_csv(out / "pairs.csv", index=False)
    HPV.adjacent_table(res).to_csv(out / "adjacent_far.csv", index=False)
    (out / "REPORT.md").write_text(report(res))
    log(f"  wrote {out / 'REPORT.md'}")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.haiku_no_proof_label_compare",
                                 description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--run", default=str(RUN), help="folder with this run's labels.parquet and summary.json")
    ap.add_argument("--proof-view-run", default=str(HPV.RUN))
    a = ap.parse_args(argv)
    run(a.out, a.n_boot, a.seed, Path(a.run), Path(a.proof_view_run))
    return 0


if __name__ == "__main__":
    sys.exit(main())
