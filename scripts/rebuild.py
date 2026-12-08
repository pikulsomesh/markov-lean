#!/usr/bin/env python3
"""Rebuild the paper's analysis numbers and figures from the saved labels. No API calls, no keys.

    python scripts/rebuild.py --list               # every stage, its inputs, outputs and run time
    python scripts/rebuild.py --fast               # the CI subset: point estimates exact, fewer resamples (~6 min)
    python scripts/rebuild.py                      # every stage at the paper's settings (~25 min + 3.3 h calibration)
    python scripts/rebuild.py --stage confound     # one stage (repeatable)
    python scripts/rebuild.py --leandojo data/processed  # also the stages that need LeanDojo itself

``make rebuild`` and ``make rebuild-fast`` run the same.  Every stage reads only files under
``--data`` (default ``data/repro``, the saved inputs committed with the repo; see
``data/repro/README.md``) and, for the LeanDojo stages, ``--leandojo``.  Outputs go under
``--out`` (default ``rebuild/``, git-ignored) in the same layout as ``results/``, and figures go to
``<out>/figures`` so the committed ``paper/figures`` is never touched.  When the stages finish,
``scripts/check_numbers.py`` compares the rebuilt numbers with ``repro/expected.json`` and writes
``<out>/CHECK.md``; the exit status is non-zero if a checked number moved.

Nothing here reads ``ANTHROPIC_API_KEY`` or ``NVIDIA_API_KEY``: the modules run below are the
analysis half of the pipeline, which never imports a client.  The judge labels they read were bought
once (see ``docs/provenance.md`` for what each label set cost and how it was made).
Standard library only; it calls the package with the interpreter running this script.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Stage:
    name: str
    what: str
    module: str                      # python -m <module>
    args: list[str]                  # paper settings; {data} {out} {figs} {leandojo} {jobs} are filled in
    fast: list[str] | None = None    # extra args for --fast; None = skipped in --fast
    outputs: str = ""                # folder under --out
    inputs: list[str] = field(default_factory=list)   # files under --data (or {leandojo})
    minutes: str = ""                # measured on a 4-vCPU cloud machine
    needs_leandojo: bool = False
    after: list[str] = field(default_factory=list)    # stages whose outputs this one reads


PILOT = ["--labels", "{data}/pilot_judge_labels.parquet", "--steps", "{data}/pilot_steps.parquet"]

STAGES: list[Stage] = [
    Stage("confound", "within-proof matched ratio (headline 0.90), permutation null, real moves, judges, folders, "
          "controls, regression", "markov_lean.confound",
          PILOT + ["--premise", "{data}/premise_labels.parquet", "--leandojo", "{leandojo}",
                   "--out", "{out}/review3/confound", "--figures", "{figs}",
                   "--n-boot", "2000", "--n-perm", "2000", "--n-boot-reg", "200"],
          fast=["--n-boot", "200", "--n-perm", "200", "--skip-classifier", "--skip-regression"],
          outputs="review3/confound", inputs=["pilot_judge_labels.parquet", "pilot_steps.parquet",
                                              "premise_labels.parquet"],
          minutes="1 fast, about 19 full"),
    Stage("coherence_checks", "proof-shuffle ratios by judge, folder and lag; reproduction of the pilot switch run",
          "markov_lean.coherence_checks",
          PILOT + ["--out", "{out}/review2/coherence_checks", "--figure-dir", "{figs}",
                   "--reference", "{data}/switches_a.json", "--significance", "{data}/significance.json"],
          fast=["--n-perm", "200", "--n-boot", "200"],
          outputs="review2/coherence_checks", inputs=["pilot_judge_labels.parquet", "pilot_steps.parquet",
                                                      "switches_a.json", "significance.json"],
          minutes="about 2"),
    Stage("bridge_lemmas", "which cited lemmas sit at area switches", "markov_lean.bridge_lemmas",
          ["--premise", "{data}/premise_labels.parquet"] + PILOT
          + ["--out", "{out}/review2/bridge_lemmas", "--figures-dir", "{figs}"],
          fast=["--n-boot", "200", "--n-null", "50"],
          outputs="review2/bridge_lemmas", inputs=["premise_labels.parquet", "pilot_judge_labels.parquet",
                                                   "pilot_steps.parquet"],
          minutes="about 1"),
    Stage("context_free", "context-free classifier, order-vs-content curves, cosine-cell matched ratios",
          "markov_lean.context_free",
          PILOT + ["--premise", "{data}/premise_labels.parquet", "--out", "{out}/review2/context_free",
                   "--figures", "{figs}"],
          fast=["--n-boot", "200"],
          outputs="review2/context_free", inputs=["pilot_judge_labels.parquet", "pilot_steps.parquet",
                                                  "premise_labels.parquet"],
          minutes="about 17"),
    Stage("ai_vs_human", "AI-written Navier-Stokes and Euler against the human projects (free premise labels), "
          "with within-proof matched ratios", "markov_lean.ai_cases",
          ["run", "--case", "results/cases/navier_stokes/csv", "--case", "results/cases/euler/csv",
           "--human", "{data}/cases_source", "--proxy-proofs", "{data}/ai_human_proofs.csv.gz",
           "--work", "{out}/work/ai_cases", "--out", "{out}/review3/ai_vs_human", "--denest", "--rho",
           "--rho-ref", "{out}/review3/confound/summary.json", "--figure", "{figs}/ai_vs_human"],
          fast=["--n-perm", "200", "--n-boot", "200", "--rho-boot", "200"],
          outputs="review3/ai_vs_human", inputs=["cases_source/", "ai_human_proofs.csv.gz",
                                                 "results/cases/{navier_stokes,euler}/csv (in git)"],
          minutes="about 3", after=["confound"]),
    Stage("ai_human", "AI-written vs human-written projects, source-proxy premise labels, length-adjusted "
          "difference and equivalence margin", "markov_lean.ai_human",
          ["--cases", "results/cases", "--source", "{data}/ai_human_source", "--out", "{out}/ai_human_source",
           "--paper", "{figs}"],
          fast=["--n-boot", "200", "--n-perm", "200"],
          outputs="ai_human_source", inputs=["ai_human_source/", "results/cases/*/csv (in git)"],
          minutes="about 2"),
    Stage("headline_checks", "robustness of the matched ratio: specification curve (5,760 specs), Mantel-Haenszel "
          "odds ratio, lag profile, per-area and influence checks", "markov_lean.headline_checks",
          PILOT + ["--out", "{out}/robustness/headline", "--figures", "{figs}"],
          fast=["--n-boot", "200", "--n-boot-specs", "50", "--n-shuffle", "50"],
          outputs="robustness/headline", inputs=["pilot_judge_labels.parquet", "pilot_steps.parquet"],
          minutes="about 12 (fast about 8)"),
    Stage("calibration", "planted-effect calibration of the matched ratio (100 reps per cell)",
          "markov_lean.confound_sim",
          PILOT + ["--out", "{out}/review3/calibration", "--figures", "{figs}", "--reps", "100",
                   "--jobs", "{jobs}"],
          fast=None, outputs="review3/calibration", inputs=["pilot_judge_labels.parquet", "pilot_steps.parquet"],
          minutes="about 200 on 4 cores"),
    Stage("msm_full_jump", "label-free Markov state model on all LeanDojo train proofs (the step-embedding fit)",
          "markov_lean.cli",
          ["full", "--config", "configs/full_jump.yaml", "--out", "{out}/giant-state/full_jump", "--no-project"],
          fast=None, outputs="giant-state/full_jump", inputs=["{leandojo}/leandojo_train.parquet"],
          minutes="a few", needs_leandojo=True),
    Stage("step_embed", "step embeddings: kNN purity, k-means NMI, UMAP maps", "markov_lean.step_embed",
          ["--steps", "{leandojo}/leandojo_train.parquet", "--labels", "{data}/premise_labels.parquet",
           "--assignments", "{out}/giant-state/full_jump/msm/assignments.parquet", "--out", "{out}/step-embed",
           "--figures", "{figs}"],
          fast=None, outputs="step-embed", inputs=["{leandojo}/leandojo_train.parquet", "premise_labels.parquet"],
          minutes="about 15", needs_leandojo=True, after=["msm_full_jump"]),
]
BY_NAME = {s.name: s for s in STAGES}


def fill(args: list[str], **kw) -> list[str]:
    return [a.format(**kw) for a in args]


def rel(p: Path) -> str:
    """Paths inside the repo are passed repo-relative (children run with cwd=ROOT), so the summaries the
    analyses write record ``data/repro/...`` rather than the machine's absolute paths."""
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=str(ROOT / "data" / "repro"), help="saved inputs (default data/repro)")
    ap.add_argument("--out", default=str(ROOT / "rebuild"), help="output folder (default rebuild/)")
    ap.add_argument("--leandojo", default=None,
                    help="data/processed (leandojo_train.parquet from scripts/fetch_data.sh) for the LeanDojo stages; "
                         "the full_jump fit reads the paths in configs/full_jump.yaml, which are under data/processed")
    ap.add_argument("--fast", action="store_true", help="CI subset with fewer resamples; point estimates unchanged")
    ap.add_argument("--stage", action="append", choices=list(BY_NAME), help="run only these stages (repeatable)")
    ap.add_argument("--skip", action="append", default=[], choices=list(BY_NAME))
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2)))
    ap.add_argument("--list", action="store_true", help="print the stages and exit")
    ap.add_argument("--dry-run", action="store_true", help="print the commands and exit")
    ap.add_argument("--no-check", action="store_true", help="skip scripts/check_numbers.py")
    ap.add_argument("--keep-going", action="store_true", help="run later stages after a failure")
    a = ap.parse_args(argv)

    data, out = Path(a.data).resolve(), Path(a.out).resolve()
    figs = out / "figures"
    leandojo = Path(a.leandojo).resolve() if a.leandojo else None

    if a.list:
        print(f"{'stage':17} {'fast':5} {'minutes':22} outputs (under --out)")
        for s in STAGES:
            print(f"{s.name:17} {'yes' if s.fast is not None else 'no':5} {s.minutes:22} {s.outputs}"
                  + ("   [needs --leandojo]" if s.needs_leandojo else ""))
            print(f"{'':17} {s.what}")
        return 0

    if a.stage:
        chosen = [BY_NAME[n] for n in a.stage]
    else:
        chosen = [s for s in STAGES if (s.fast is not None or not a.fast)]
    chosen = [s for s in chosen if s.name not in a.skip]
    skipped = []
    if leandojo is None or not (leandojo / "leandojo_train.parquet").exists():
        skipped = [s.name for s in chosen if s.needs_leandojo]
        chosen = [s for s in chosen if not s.needs_leandojo]

    if not data.exists() and not a.dry_run:
        print(f"no saved inputs at {data}; see data/repro/README.md", file=sys.stderr)
        return 2
    env = dict(os.environ)
    for k in list(env):     # the analysis never needs a key; make sure no child process can see one
        if k.endswith("_API_KEY") or k in ("ANTHROPIC_AUTH_TOKEN",):
            env.pop(k)
    env.setdefault("PYTHONHASHSEED", "0")
    env.setdefault("MPLBACKEND", "Agg")

    log = {"fast": a.fast, "data": str(data.relative_to(ROOT)) if data.is_relative_to(ROOT) else str(data),
           "python": sys.version.split()[0], "stages": {}, "skipped_no_leandojo": skipped}
    out.mkdir(parents=True, exist_ok=True)
    figs.mkdir(parents=True, exist_ok=True)
    failed = []
    for s in chosen:
        args = fill(s.args, data=rel(data), out=rel(out), figs=rel(figs), jobs=a.jobs,
                    leandojo=rel(leandojo) if leandojo else "/nonexistent-leandojo")
        if a.fast and s.fast:
            args += s.fast
        cmd = [sys.executable, "-m", s.module] + args
        print(f"\n=== {s.name}: {s.what}\n$ {shlex.join(cmd)}", flush=True)
        if a.dry_run:
            continue
        t0 = time.time()
        (out / "logs").mkdir(exist_ok=True)
        with open(out / "logs" / f"{s.name}.log", "w") as fh:
            r = subprocess.run(cmd, cwd=ROOT, env=env, stdout=fh, stderr=subprocess.STDOUT)
        dt = time.time() - t0
        log["stages"][s.name] = {"seconds": round(dt, 1), "returncode": r.returncode,
                                 "command": shlex.join(["python", "-m", s.module] + [
                                     x.replace(str(out), "<out>").replace(rel(out), "<out>").replace(str(data), "<data>")
                                     .replace(rel(data), "<data>")
                                     .replace(str(ROOT) + "/", "") for x in args])}
        print(f"    {'ok' if r.returncode == 0 else 'FAILED'} in {dt:.0f} s (log: {out / 'logs' / (s.name + '.log')})",
              flush=True)
        if r.returncode != 0:
            failed.append(s.name)
            print((out / "logs" / f"{s.name}.log").read_text()[-3000:], file=sys.stderr)
            if not a.keep_going:
                break
    if a.dry_run:
        return 0
    if skipped:
        print(f"\nskipped (need --leandojo): {', '.join(skipped)}")
    logf = out / "rebuild_log.json"
    if logf.exists() and a.stage:   # a partial rerun keeps the other stages' entries
        try:
            prev = json.loads(logf.read_text())
            log["stages"] = {**prev.get("stages", {}), **log["stages"]}
        except (ValueError, OSError):
            pass
    logf.write_text(json.dumps(log, indent=1))
    if failed:
        print(f"\nfailed stages: {', '.join(failed)}", file=sys.stderr)
        return 1
    if a.no_check:
        return 0
    check = [sys.executable, str(ROOT / "scripts" / "check_numbers.py"), "--rebuilt", str(out),
             "--out", str(out / "CHECK.md")] + (["--fast"] if a.fast else [])
    print(f"\n$ {shlex.join(check)}", flush=True)
    return subprocess.run(check, cwd=ROOT, env=env).returncode


if __name__ == "__main__":
    sys.exit(main())
