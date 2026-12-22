"""The leakage test of the proof view: does the judge still see area switches when it reads only the goals?

    PYTHONPATH=src python -m markov_lean.proof_bare_compare --out results/proof_bare_compare \\
        [--model stepfun-ai/step-5-preview] [--n-boot 2000] [--seed 0] [--final]

Free: no API call, CPU only.  Four labellings of the same 1,000-proof sample (``nim_context_control.sample_proofs``,
seed 0) by the same free NVIDIA judge, compared on the same steps:

* ``proof_bare`` (``one_goal --view proof_bare``): the whole proof in view, one target step per request, every
  tactic hidden and every name that could cite Mathlib replaced (``proof_view.bare_target_view``);
* ``proof_view`` (``one_goal --view proof``): the same request with the tactics and names shown;
* ``batched``: the whole proof in one request, the production setting (``one_goal --view goal``'s batched labels);
* ``one_goal``: one goal per request, theorem name, statement and neighbours hidden (``#one_goal_bare``).

Repeat 0 (temperature 0) of the proof views is compared; repeat 1, where it exists, gives each proof view's
repeat agreement, the agreement expected from sampling alone.  Per labelling, on the steps all four labelled: the
within-proof matched ratio ``rho_wp`` (``confound.matched_ratio``, all-three-measures and cosine cells) and the share
of proofs with at least one switch (``annotation_matrix.seq_summary``'s prevalence).  Per pair, on the steps both
labelled (``annotation_matrix.pair``): step agreement, Cohen's kappa, macro-F1, both ``rho_wp`` with their difference
and ratio, and the switch-prevalence difference.  All intervals are 95% percentile bootstraps over proofs.

Label tables: the proof views' ``results/one_goal/<model>_proof[_bare]/labels.parquet``, read from the results
refs (tag ``archive/proof-view-labels``, branch ``origin/proof-bare-labels``) with ``git show`` when not on disk; the batched
and one-goal labels from ``data/repro/error_persistence/step_one_goal_bare_labels.parquet``.  Steps and goal texts:
``data/repro/pilot_steps.parquet`` and ``pilot_judge_labels.parquet``.  Without ``--final``, and while the bare run
is incomplete, every output is marked PARTIAL.  Outputs in ``--out``: ``summary.json``, ``REPORT.md``,
``views.csv``, ``pairs.csv`` and ``PARTIAL.txt`` while the run is incomplete.
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import annotation_matrix as AM

DEFAULT_MODEL = "stepfun-ai/step-5-preview"
DEFAULT_OUT = "results/proof_bare_compare"
NH_LABELS = AM.REPRO / "error_persistence" / "step_one_goal_bare_labels.parquet"
BRANCHES = {"proof_view": "archive/proof-view-labels", "proof_bare": "origin/proof-bare-labels"}
RUN_FILES = ("labels.parquet", "sample.json", "summary.json", "progress.jsonl")
VIEWS = ("proof_bare", "proof_view", "batched", "one_goal")
NAMES = {"proof_bare": "whole proof, tactics and names hidden", "proof_view": "whole proof, one step per call",
         "batched": "whole proof in one request", "one_goal": "one goal per call, names hidden"}


def run_dir(model: str, view: str) -> Path:
    from . import one_goal as G

    return G.default_out(model, view)


def fetch_run(local: Path, ref: str | None, dest: Path, git: str = ".", log=print) -> Path | None:
    """The run folder ``local`` when it holds labels, else its files read from ``ref`` with ``git show`` into
    ``dest`` (None when neither has labels)."""
    if (local / "labels.parquet").exists():
        return local
    if not ref:
        return None
    dest.mkdir(parents=True, exist_ok=True)
    for f in RUN_FILES:
        r = subprocess.run(["git", "-C", git, "show", f"{ref}:{(local / f).as_posix()}"], capture_output=True)
        if r.returncode == 0:
            (dest / f).write_bytes(r.stdout)
    if not (dest / "labels.parquet").exists():
        log(f"  no labels at {local} or {ref}:{local}")
        return None
    log(f"  read {local} from {ref}")
    return dest


def run_state(folder: Path | None) -> dict:
    """Requests answered and planned in a one_goal run folder (from its progress log and sample)."""
    from . import one_goal as G

    if folder is None or not (folder / G.SAMPLE).exists():
        return {"complete": False, "status": "no labels yet"}
    msg, complete = G.status(folder)
    return {"complete": bool(complete), "status": msg.split(": ", 1)[-1]}


def sample_proofs(folders: dict[str, Path | None], nh_labels: Path, model: str) -> set[str]:
    """The proof sample of the runs (``sample.json``; else the proofs of the batched labels): the expert-sample
    steps the proof views also label lie outside it and are left out."""
    for f in folders.values():
        if f is not None and (f / "sample.json").exists():
            return {str(p) for p in json.loads((f / "sample.json").read_text())["proof_ids"]}
    d = AM.judge_rows(nh_labels, f"nim/{model}#batched")
    return set() if d is None else set(d["proof_id"])


def _rows(path: Path, judge: str, keep: set[str]) -> pd.DataFrame | None:
    d = AM.judge_rows(path, judge)
    return None if d is None else d[d["proof_id"].isin(keep)].reset_index(drop=True)


def label_sets(model: str, folders: dict[str, Path | None], nh_labels: Path) -> list[AM.LabelSet]:
    """The labellings compared (all on one universe, the run's proof sample); repeat 1 of the proof views too."""
    from . import nim_judge as nj
    from . import prompts as P

    pv = nj.judge_name(model, P.PROOF_VIEW_VERSION)
    base = f"nim/{model}"
    keep = sample_proofs(folders, nh_labels, model)
    sets = []
    for view, cond in (("proof_bare", "proof_bare"), ("proof_view", "proof_view")):
        f = folders.get(view)
        if f is None:
            continue
        for r in (0, 1):
            key = view if r == 0 else f"{view}_r1"
            path, judge = f / "labels.parquet", f"{pv}#{cond}_r{r}"
            sets.append(AM.LabelSet(key, "Step", key, "sample", lambda P_, p=path, j=judge: _rows(p, j, keep),
                                    str(path), note=NAMES[view] + (", repeat 1" if r else "")))
    for view, tag in (("batched", "batched"), ("one_goal", "one_goal_bare")):
        sets.append(AM.LabelSet(view, "Step", view, "sample", lambda P_, j=f"{base}#{tag}": _rows(nh_labels, j, keep),
                                str(nh_labels), note=NAMES[view]))
    return sets


@contextlib.contextmanager
def common_steps(data: AM.Data, keys: list[str]):
    """Within the block, each labelling in ``keys`` keeps only the steps every one of them labelled; yields the
    number of such steps and restores the columns afterwards."""
    st = data.st
    common = st[keys].notna().all(axis=1)
    saved = {k: st[k].copy() for k in keys}
    try:
        for k in keys:
            st[k] = st[k].where(common, None)
        yield int(common.sum())
    finally:
        for k, v in saved.items():
            st[k] = v


def views_on_common_steps(data: AM.Data, keys: list[str], B: int, seed: int, log=print) -> tuple[list[dict], int]:
    """``annotation_matrix.single`` (switch prevalence and ``rho_wp`` with proof-bootstrap intervals) of each
    labelling on the steps every labelling in ``keys`` labelled."""
    with common_steps(data, keys) as n:
        rows = [AM.single(data, next(ls for ls in data.sets if ls.key == k), B, seed, log) for k in keys]
    return rows, n


def compare(data: AM.Data, B: int, seed: int, log=print) -> dict:
    have = [ls.key for ls in data.sets]
    main = [k for k in VIEWS if k in have]
    res: dict = {"label_sets": {ls.key: {"source": ls.source, "note": ls.note,
                                         "labelled_steps": int(data.st[ls.key].notna().sum())} for ls in data.sets},
                 "skipped": data.skipped}
    if len(main) >= 2:
        t0 = time.time()
        rows, n = views_on_common_steps(data, main, B, seed, log)
        res["common_steps"] = n
        res["views"] = rows
        log(f"  {len(main)} labellings on {n:,} common steps ({time.time() - t0:.0f}s)")
    pairs = []
    by = {ls.key: ls for ls in data.sets}
    order = [(a, b) for i, a in enumerate(main) for b in main[i + 1:]]
    order += [(v, f"{v}_r1") for v in ("proof_bare", "proof_view") if v in by and f"{v}_r1" in by]
    for a, b in order:
        p = AM.pair(data, by[a], by[b], B, seed, log)
        if p is not None:
            pairs.append(p)
    res["pairs"] = pairs
    return res


def views_table(res: dict) -> pd.DataFrame:
    out = []
    for r in res.get("views", []):
        s, rho = r.get("seq", {}), r.get("rho_wp") or {}
        out.append({"view": r["key"], "steps": r["labelled_steps"], "proofs": r["proofs"],
                    "seq_proofs": s.get("proofs"), "switch_share": s.get("prevalence"),
                    "switch_share_lo": (s.get("prevalence_ci") or [np.nan] * 2)[0],
                    "switch_share_hi": (s.get("prevalence_ci") or [np.nan] * 2)[1],
                    "rho_wp": (rho.get("all3") or {}).get("ratio"),
                    "rho_wp_lo": ((rho.get("all3") or {}).get("ci") or [np.nan] * 2)[0],
                    "rho_wp_hi": ((rho.get("all3") or {}).get("ci") or [np.nan] * 2)[1],
                    "rho_wp_cosine": (rho.get("headline") or {}).get("ratio"),
                    "rho_proofs": rho.get("proofs")})
    return pd.DataFrame(out)


def pairs_table(res: dict) -> pd.DataFrame:
    cols = ["a", "b", "steps", "proofs", "agreement", "agreement_ci", "kappa", "kappa_ci", "macro_f1", "macro_f1_ci",
            "rho_proofs", "rho_a", "rho_a_ci", "rho_b", "rho_b_ci", "rho_diff", "rho_diff_ci", "rho_ratio",
            "rho_ratio_ci", "seq_proofs", "prevalence_a", "prevalence_b", "prevalence_diff", "prevalence_diff_ci"]
    return pd.DataFrame([{c: p.get(c) for c in cols} for p in res.get("pairs", [])], columns=cols)


def _f(x, d: int = 3) -> str:
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _ci(v, d: int = 3) -> str:
    if not v or any(x is None or not np.isfinite(x) for x in v):
        return "[n/a]"
    return f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def report(res: dict, partial: str | None) -> str:
    L = ["# Leakage test of the proof view: tactics and Mathlib names hidden (Step 5 preview)", ""]
    if partial:
        L += [f"**PARTIAL: {partial}  Not a final result; rerun with --final once the run is complete.**", ""]
    for k, v in res["label_sets"].items():
        L.append(f"- `{k}`: {v['note']}; {v['labelled_steps']:,} steps ({v['source']})")
    for k, why in res.get("skipped", {}).items():
        L.append(f"- `{k}`: not available ({why})")
    vt = views_table(res)
    if len(vt):
        L += ["", f"## Each labelling on the {res['common_steps']:,} steps all of them labelled", "",
              "95% bootstrap intervals over proofs.", "",
              "| labelling | proofs | share of proofs with a switch | rho_wp (all three cells) | rho_wp (cosine) |",
              "|---|---|---|---|---|"]
        for r in vt.itertuples():
            L.append(f"| {r.view} | {r.seq_proofs} | {_f(r.switch_share)} {_ci([r.switch_share_lo, r.switch_share_hi])}"
                     f" | {_f(r.rho_wp)} {_ci([r.rho_wp_lo, r.rho_wp_hi])} | {_f(r.rho_wp_cosine)} |")
    if res.get("pairs"):
        L += ["", "## Pairs, on the steps both labelled", "",
              "| a | b | steps | agreement | kappa | rho_wp a | rho_wp b | a / b | switch share a - b |",
              "|---|---|---|---|---|---|---|---|---|"]
        for p in res["pairs"]:
            L.append(f"| {p['a']} | {p['b']} | {p['steps']:,} | {_f(p['agreement'])} {_ci(p['agreement_ci'])} | "
                     f"{_f(p['kappa'])} {_ci(p['kappa_ci'])} | {_f(p.get('rho_a'))} {_ci(p.get('rho_a_ci'))} | "
                     f"{_f(p.get('rho_b'))} {_ci(p.get('rho_b_ci'))} | {_f(p.get('rho_ratio'))} "
                     f"{_ci(p.get('rho_ratio_ci'))} | {_f(p.get('prevalence_diff'))} "
                     f"{_ci(p.get('prevalence_diff_ci'))} |")
    L += ["", "A view's `_r1` pair is its two repeats: the agreement expected from sampling alone."]
    return "\n".join(L) + "\n"


def run(out: str | Path = DEFAULT_OUT, model: str = DEFAULT_MODEL, n_boot: int = 2000, seed: int = 0,
        final: bool = False, paths: dict | None = None, folders: dict[str, Path | None] | None = None,
        nh_labels: str | Path = NH_LABELS, git: str = ".", log=print) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    paths = paths or AM.default_paths()
    with tempfile.TemporaryDirectory() as tmp:
        given = folders or {}
        folders = {v: given[v] if given.get(v) is not None else
                   fetch_run(run_dir(model, "proof" if v == "proof_view" else v), BRANCHES[v], Path(tmp) / v, git, log)
                   for v in ("proof_bare", "proof_view")}
        state = {v: run_state(f) for v, f in folders.items()}
        sets = label_sets(model, folders, Path(nh_labels))
        for i, ls in enumerate(sets):  # name the results branch, not the temporary copy, as the source
            for v, f in folders.items():
                if f is not None and Path(tmp) in Path(ls.source).parents and ls.key.startswith(v):
                    local = run_dir(model, "proof" if v == "proof_view" else v).as_posix()
                    sets[i] = dataclasses.replace(ls, source=f"{BRANCHES[v]}:{local}")
        data = AM.load_data(paths, sets, log=log)
        res = compare(data, n_boot, seed, log)
    res.update({"model": model, "n_boot": n_boot, "seed": seed, "runs": state})
    incomplete = [v for v, s in state.items() if not s["complete"]]
    partial = None
    if not final or incomplete:
        partial = ("runs not complete: " + "; ".join(f"{v}: {state[v]['status']}" for v in incomplete)
                   if incomplete else "--final not given.")
    res["partial"] = partial
    (out / "summary.json").write_text(json.dumps(AM._jsonable(res), indent=1))
    views_table(res).to_csv(out / "views.csv", index=False)
    pairs_table(res).to_csv(out / "pairs.csv", index=False)
    (out / "REPORT.md").write_text(report(res, partial))
    marker = out / "PARTIAL.txt"
    if partial:
        marker.write_text(partial + "\n")
    elif marker.exists():
        marker.unlink()
    log(f"  wrote {out / 'REPORT.md'}" + (" (PARTIAL)" if partial else ""))
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.proof_bare_compare", description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--final", action="store_true", help="drop the PARTIAL marks (only when both runs are complete)")
    ap.add_argument("--bare", help="run folder of --view proof_bare (default: results/one_goal/<model>_proof_bare, "
                                   "else the proof-bare-labels branch)")
    ap.add_argument("--proof-view", help="run folder of --view proof (default: results/one_goal/<model>_proof, else "
                                         "the committed copy data/repro/step_proof_view, else the tag "
                                         "archive/proof-view-labels)")
    ap.add_argument("--nh-labels", default=str(NH_LABELS), help="batched and one-goal labels of the same proofs")
    a = ap.parse_args(argv)
    repro_pv = AM.REPRO / "step_proof_view"
    if (not a.proof_view and not (run_dir(a.model, "proof") / "labels.parquet").exists()
            and (repro_pv / "labels.parquet").exists()):
        a.proof_view = str(repro_pv)
    folders = {"proof_bare": Path(a.bare) if a.bare else None,
               "proof_view": Path(a.proof_view) if a.proof_view else None}
    run(a.out, a.model, a.n_boot, a.seed, a.final, folders=folders, nh_labels=a.nh_labels)
    return 0


if __name__ == "__main__":
    sys.exit(main())
