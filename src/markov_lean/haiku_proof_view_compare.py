"""Haiku's proof view against its whole-proof, statement-and-goal and goal-only labels of the same steps.

    PYTHONPATH=src python -m markov_lean.haiku_proof_view_compare --out results/reframe/haiku_proof_view \\
        [--n-boot 2000] [--seed 0] [--tree]

Free: no API call, CPU only.  Four labellings by Claude Haiku 5.5 of the same steps:

* ``proof_view``: the whole proof in view, one target step per request (``claude_one_goal --design proof_view``,
  ``proof_view.target_view``; judge ``claude-haiku-5-5#proof_view``), labels in ``data/repro/claude_proof_view``;
* ``whole``: the whole proof in one request, all labels in one answer (Haiku's pilot labels, ``haiku/A``);
* ``statement``: one goal per request, theorem name and statement shown (``haiku/B``);
* ``goal``: one goal per request, name and statement hidden (``haiku/C``);
* ``whole_nobk``: the whole proof in one request without the production prompt's bookkeeping line
  (``haiku/A-nobk``), the whole-proof request whose system prompt differs from the proof view's only in asking for
  every step's label (the proof view's prompt drops the same line, ``prompts.SYSTEM_PROMPT_PROOF_VIEW``).

The proof-view run was trimmed to fit its budget (``claude_one_goal trim``): the proofs listed under
``trimmed.dropped_proofs`` in its ``state.json`` keep only the steps the pilot slice labelled, so they are left out
and the comparison runs on the proofs the trimmed run labelled in full.  Every labelling is restricted to those proofs
and put in one universe (one set of goal-text matrices), and every number is computed on the steps all of them
labelled (``proof_bare_compare.common_steps``):

* per labelling, ``annotation_matrix.single``: share of proofs with a switch and ``rho_wp`` (all-three-measures
  cells, as Table contexts) with 95% percentile bootstrap intervals over proofs;
* per pair, ``annotation_matrix.pair``: agreement, Cohen's kappa, both ``rho_wp``, their ratio and the
  switch-share difference, with intervals;
* the matched adjacent and far switch rates behind ``rho_wp`` (``adjacent_far.pair_parts`` and ``contrast``) of
  each labelling against the whole-proof labels, and of the proof view against ``whole_nobk``;
* the share of answers whose written-back step differs from the asked step (``proof_view.parse_answer`` keeps the
  label at the asked step and stores the echo beside it);
* with ``--tree``, the goal-tree edge ratio (``tree_edges.run``, as ``tree_edges_contexts --set de``) of each
  labelling on the same proofs.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``views.csv``, ``pairs.csv``, ``adjacent_far.csv`` and,
with ``--tree``, ``tree_edges.csv``.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import adjacent_far as AF
from . import annotation_matrix as AM
from . import proof_bare_compare as PB

RUN = AM.REPRO / "claude_proof_view"
JUDGE = "claude-haiku-5-5#proof_view"
DEFAULT_OUT = Path("results/reframe/haiku_proof_view")
UNIVERSE = "haiku_pv"
VIEWS = ("proof_view", "whole", "statement", "goal", "whole_nobk")
# label sets of the annotation matrix behind each view other than the proof view
REGISTRY_KEYS = {"whole": "haiku/A", "statement": "haiku/B", "goal": "haiku/C", "whole_nobk": "haiku/A-nobk"}
NAMES = {"proof_view": "whole proof, one step per request", "whole": "whole proof, all labels in one answer",
         "statement": "one goal, statement shown", "goal": "one goal, name and statement hidden",
         "whole_nobk": "whole proof, all labels in one answer, no bookkeeping line"}
# (reference, other) pairs whose matched adjacent and far rates are compared
CONTRASTS = (("whole", "proof_view"), ("whole", "statement"), ("whole", "goal"), ("whole", "whole_nobk"),
             ("whole_nobk", "proof_view"))
TREE_CONTEXT = {"whole": "haiku_A", "statement": "haiku_B", "goal": "haiku_C"}
COG = AM.REPRO / "claude_one_goal" / "labels.parquet"


def dropped_proofs(run: Path = RUN) -> set[str]:
    """The proofs the trim removed after the pilot (``state.json``); empty when the run was not trimmed."""
    f = run / "state.json"
    if not f.exists():
        return set()
    return {str(p) for p in (json.loads(f.read_text()).get("trimmed") or {}).get("dropped_proofs", [])}


def covered_proofs(labels: pd.DataFrame, dropped: set[str]) -> set[str]:
    """Proofs of the proof-view run labelled in full: every labelled proof not dropped by the trim."""
    return set(labels.loc[labels["judge"] == JUDGE, "proof_id"].astype(str)) - dropped


def echo_summary(labels: pd.DataFrame) -> dict:
    """How often the written-back step differs from the asked one, and what the code does with such answers."""
    d = labels[labels["judge"] == JUDGE]
    asked = pd.to_numeric(d["asked_step"]).astype("Int64")
    echoed = pd.to_numeric(d["echoed_step"]).astype("Int64")
    missing = echoed.isna()
    differs = (~missing) & (echoed != asked).fillna(False)
    off = pd.to_numeric(d["shown_offset"]).astype("Int64")
    return {"answers": int(len(d)), "echo_missing": int(missing.sum()), "echo_differs": int(differs.sum()),
            "echo_differs_share": float(differs.mean()) if len(d) else float("nan"),
            "label_step_is_asked_step": bool((pd.to_numeric(d["step"]) == asked).all()),
            "offsets": {str(k): int(v) for k, v in off[differs].value_counts().sort_index().items()},
            "handling": "each label is kept at the asked step (proof_view.parse_answer); the written-back step and "
                        "its offset in the shown proof are stored beside it and not used to move the label"}


def _restrict(load, keep: set[str]):
    def f(P):
        d = load(P)
        return None if d is None else d[d["proof_id"].astype(str).isin(keep)].reset_index(drop=True)
    return f


def label_sets(keep: set[str], labels_path: Path) -> list[AM.LabelSet]:
    """The four labellings, each restricted to ``keep`` and placed in one universe."""
    AM.default_registry()
    pv = AM.LabelSet("proof_view", "Haiku", "PV", UNIVERSE,
                     _restrict(lambda P: AM.judge_rows(labels_path, JUDGE), keep), str(labels_path),
                     note=NAMES["proof_view"])
    sets = [pv]
    for view, key in REGISTRY_KEYS.items():
        ls = AM.REGISTRY[key]
        sets.append(dataclasses.replace(ls, key=view, universe=UNIVERSE, load=_restrict(ls.load, keep),
                                        note=f"{NAMES[view]} ({key})", parents=()))
    return sets


def pairs_on_common_steps(data: AM.Data, keys: list[str], B: int, seed: int, log=print) -> list[dict]:
    by = {ls.key: ls for ls in data.sets}
    with PB.common_steps(data, keys):
        return [p for i, a in enumerate(keys) for b in keys[i + 1:]
                if (p := AM.pair(data, by[a], by[b], B, seed, log)) is not None]


def adjacent_far_rates(data: AM.Data, keys: list[str], B: int, seed: int, log=print) -> list[dict]:
    """Matched adjacent and far switch rates of each pair in ``CONTRASTS`` (reference, then other), on the common
    steps (``adjacent_far``: one bootstrap set of proofs for both sides of each contrast)."""
    from .context_free import proof_bootstrap

    by = {ls.key: ls for ls in data.sets}
    out = []
    with PB.common_steps(data, keys):
        for ref, k in CONTRASTS:
            whole, one, pids, raw = AF.pair_parts(data, by[ref], by[k], log)
            c = AF.contrast(whole, one, proof_bootstrap(len(pids), B, seed))
            out.append({"reference": ref, "other": k, "proofs": len(pids),
                        "matched_adjacent_pairs": int(whole[1].sum()), **c,
                        "unmatched_adjacent_whole": raw[0][0], "unmatched_far_whole": raw[0][1],
                        "unmatched_adjacent_other": raw[1][0], "unmatched_far_other": raw[1][1]})
    return out


def tree_edges_rows(keep: set[str], labels_path: Path, n_boot: int, n_perm: int, n_topo: int, seed: int,
                    log=print) -> list[dict]:
    """``tree_edges_contexts``' tree-edge summary row of each labelling on the covered proofs (same steps, trees and
    goal-only classifier in every run; only the labels change)."""
    from . import tree_edges
    from . import tree_edges_contexts as TEC

    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for view in VIEWS:
            if view not in TREE_CONTEXT:
                path, judge = (labels_path, JUDGE) if view == "proof_view" else (COG, f"{TEC.HAIKU}#no_bookkeeping")
                d = pd.read_parquet(path)
                d = d[(d["judge"] == judge) & d["proof_id"].astype(str).isin(keep) & (d["step"] >= 0)]
                d = d[["proof_id", "step", "msc", "confidence"]]
                d = pd.concat([d.assign(judge=TEC.HAIKU), d.assign(judge=TEC.SONNET)], ignore_index=True)
            else:
                d = TEC.labels_for(TREE_CONTEXT[view], proofs=keep)
            f, o = Path(tmp) / f"{view}.parquet", Path(tmp) / view
            d[["proof_id", "step", "judge", "msc", "confidence"]].to_parquet(f)
            t0 = time.time()
            tree_edges.run(f, out=o, n_boot=n_boot, n_perm=n_perm, n_topo=n_topo, seed=seed, log=lambda *_: None)
            rows.append({**TEC.summary_row(view, o), "context": view})
            log(f"  tree edges, {view}: {time.time() - t0:.0f}s")
    return rows


def adjacent_table(res: dict) -> pd.DataFrame:
    return pd.DataFrame(res.get("adjacent_far", []))


def _f(x, d: int = 3) -> str:
    return PB._f(x, d)


def _ci(v, d: int = 3) -> str:
    return PB._ci(v, d)


def _civ(v) -> list[float]:
    """An interval given as a list or as its string form ``"[lo, hi]"`` (tree_edges_contexts.summary_row)."""
    return [float(x) for x in (json.loads(v) if isinstance(v, str) else v)]


def _pct(x, ci) -> str:
    return f"{100 * x:.1f}% [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]"


def report(res: dict) -> str:
    e, c = res["echo"], res["run"]
    L = ["# Haiku with the whole proof in view, one step per request, against its other contexts", "",
         f"Command: `{res['command']}`. No API call. 95% percentile bootstrap intervals over proofs "
         f"({res['n_boot']} resamples, seed {res['seed']}); cells: all three goal-similarity measures.", "",
         f"- Run: {c['requests']:,} requests, ${c['usd']:.2f} (`{c['source']}`); {c['labelled_proofs']:,} proofs "
         f"labelled, of which {c['dropped_with_labels']:,} were dropped by the trim after the pilot and keep only "
         f"pilot steps; they are left out. {c['covered_proofs']:,} proofs labelled in full.",
         f"- Echo: {e['echo_differs']:,} of {e['answers']:,} answers wrote back a step other than the one asked "
         f"({100 * e['echo_differs_share']:.2f}%), {e['echo_missing']:,} wrote back none; {e['handling']}.", ""]
    for k, v in res["label_sets"].items():
        L.append(f"- `{k}`: {v['note']}; {v['labelled_steps']:,} steps on the covered proofs ({v['source']})")
    vt = PB.views_table(res)
    L += ["", f"## Each labelling on the {res['common_steps']:,} steps all of them labelled", "",
          "| labelling | proofs | steps | share of proofs with a switch | rho_wp (all three cells) |", "|---|---|---|---|---|"]
    for r in vt.itertuples():
        L.append(f"| {r.view} | {r.seq_proofs:,} | {r.steps:,} | "
                 f"{_f(r.switch_share)} {_ci([r.switch_share_lo, r.switch_share_hi])} | "
                 f"{_f(r.rho_wp)} {_ci([r.rho_wp_lo, r.rho_wp_hi])} |")
    L += ["", "## Pairs, on the same steps", "",
          "| a | b | agreement | kappa | rho_wp a | rho_wp b | a / b | switch share a - b |",
          "|---|---|---|---|---|---|---|---|"]
    for p in res["pairs"]:
        L.append(f"| {p['a']} | {p['b']} | {_f(p['agreement'])} {_ci(p['agreement_ci'])} | "
                 f"{_f(p['kappa'])} {_ci(p['kappa_ci'])} | {_f(p.get('rho_a'))} {_ci(p.get('rho_a_ci'))} | "
                 f"{_f(p.get('rho_b'))} {_ci(p.get('rho_b_ci'))} | {_f(p.get('rho_ratio'))} "
                 f"{_ci(p.get('rho_ratio_ci'))} | {_f(p.get('prevalence_diff'))} {_ci(p.get('prevalence_diff_ci'))} |")
    L += ["", "## Matched adjacent and far switch rates", "",
          "Same matched adjacent pairs for every labelling (the cells depend on the goals only). Differences are "
          "reference minus other; the two log parts add to log rho_wp(reference) - log rho_wp(other).", "",
          "| reference | other | adjacent, reference | adjacent, other | far, reference | far, other | "
          "adjacent diff (pp) | far diff (pp) | dlog rho from adjacent | dlog rho from far |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["adjacent_far"]:
        L.append(f"| {r['reference']} | {r['other']} | {_pct(r['adjacent_whole'], r['adjacent_whole_ci'])} | "
                 f"{_pct(r['adjacent_one'], r['adjacent_one_ci'])} | {_pct(r['far_whole'], r['far_whole_ci'])} | "
                 f"{_pct(r['far_one'], r['far_one_ci'])} | {_pct(r['adjacent_diff'], r['adjacent_diff_ci'])} | "
                 f"{_pct(r['far_diff'], r['far_diff_ci'])} | {_f(r['dlog_adjacent'])} {_ci(r['dlog_adjacent_ci'])} | "
                 f"{_f(r['dlog_far'])} {_ci(r['dlog_far_ci'])} |")
    if res.get("tree_edges"):
        t = res["tree_edges_settings"]
        L += ["", "## Goal-tree edges on the covered proofs", "",
              f"`tree_edges.run` per labelling ({t['n_boot']} resamples, {t['n_perm']} relabel permutations, "
              f"{t['n_topo']} random topological orders, seed {t['seed']}), as `tree_edges_contexts --set de`.", "",
              "| labelling | tree-edge pairs | matched ratio | calibrated | observed over relabel null |",
              "|---|---|---|---|---|"]
        for r in res["tree_edges"]:
            L.append(f"| {r['context']} | {int(r['tree_edge_pairs']):,} | {_f(float(r['rho']))} "
                     f"{_ci(_civ(r['rho_ci']))} | {_f(float(r['calibrated']))} {_ci(_civ(r['calibrated_ci']))} | "
                     f"{_f(float(r['observed_over_null']))} {_ci(_civ(r['observed_over_null_ci']))} |")
    return "\n".join(L) + "\n"


def run(out: str | Path = DEFAULT_OUT, n_boot: int = 2000, seed: int = 0, run_dir: Path = RUN, tree: bool = False,
        tree_settings: dict | None = None, paths: dict | None = None, log=print) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    labels_path = Path(run_dir) / "labels.parquet"
    labels = pd.read_parquet(labels_path)
    labels = labels.assign(proof_id=labels["proof_id"].astype(str))
    dropped = dropped_proofs(Path(run_dir))
    keep = covered_proofs(labels, dropped)
    spent = json.loads((Path(run_dir) / "summary.json").read_text())
    model = spent.get("spent", {}).get(JUDGE.split("#")[0], {})
    lab_pids = set(labels.loc[labels["judge"] == JUDGE, "proof_id"])
    res: dict = {
        "command": f"PYTHONPATH=src python -m markov_lean.haiku_proof_view_compare --out {out} --n-boot {n_boot} "
                   f"--seed {seed}" + (" --tree" if tree else ""),
        "n_boot": n_boot, "seed": seed, "cells": "all3",
        "run": {"source": (Path(run_dir) / "summary.json").as_posix(), "requests": int(model.get("requests", 0)),
                "usd": float(spent.get("spent_usd", float("nan"))), "labelled_proofs": len(lab_pids),
                "dropped_by_trim": len(dropped), "dropped_with_labels": len(lab_pids & dropped),
                "covered_proofs": len(keep)},
        "echo": echo_summary(labels)}
    t0 = time.time()
    data = AM.load_data(paths or AM.default_paths(), label_sets(keep, labels_path), log=log)
    keys = [k for k in VIEWS if k in {ls.key for ls in data.sets}]
    if keys != list(VIEWS):
        raise RuntimeError(f"label sets missing: {sorted(set(VIEWS) - set(keys))} ({data.skipped})")
    res["label_sets"] = {ls.key: {"source": ls.source, "note": ls.note,
                                  "labelled_steps": int(data.st[ls.key].notna().sum())} for ls in data.sets}
    res["views"], res["common_steps"] = PB.views_on_common_steps(data, keys, n_boot, seed, log)
    log(f"  views ({time.time() - t0:.0f}s)")
    res["pairs"] = pairs_on_common_steps(data, keys, n_boot, seed, log)
    log(f"  pairs ({time.time() - t0:.0f}s)")
    res["adjacent_far"] = adjacent_far_rates(data, keys, n_boot, seed, log)
    log(f"  adjacent and far rates ({time.time() - t0:.0f}s)")
    if tree:
        ts = {"n_boot": 500, "n_perm": 50, "n_topo": 10, "seed": seed, **(tree_settings or {})}
        res["tree_edges_settings"] = ts
        res["tree_edges"] = tree_edges_rows(keep, labels_path, ts["n_boot"], ts["n_perm"], ts["n_topo"],
                                            ts["seed"], log)
        pd.DataFrame(res["tree_edges"]).to_csv(out / "tree_edges.csv", index=False)
    (out / "summary.json").write_text(json.dumps(AM._jsonable(res), indent=1))
    PB.views_table(res).to_csv(out / "views.csv", index=False)
    PB.pairs_table(res).to_csv(out / "pairs.csv", index=False)
    adjacent_table(res).to_csv(out / "adjacent_far.csv", index=False)
    (out / "REPORT.md").write_text(report(res))
    log(f"  wrote {out / 'REPORT.md'}")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.haiku_proof_view_compare",
                                 description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--run", default=str(RUN), help="folder with the proof-view labels.parquet, summary.json and "
                                                    "state.json (default: the copy in data/repro)")
    ap.add_argument("--tree", action="store_true", help="also run the goal-tree edge analysis of each labelling")
    a = ap.parse_args(argv)
    run(a.out, a.n_boot, a.seed, Path(a.run), a.tree)
    return 0


if __name__ == "__main__":
    sys.exit(main())
