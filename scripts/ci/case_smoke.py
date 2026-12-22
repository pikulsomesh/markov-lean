"""Helpers for docs/archive/workflows/case-extract-smoke.yml (GitHub-hosted runners only).

The workflow runs the same stage commands as scripts/case_extract.sh, on a few files per case,
without the Mac's memory guard. This script does the bookkeeping around them:

    python scripts/ci/case_smoke.py matrix --cases rh,navier_stokes,euler --shards 1
    python scripts/ci/case_smoke.py pick --config configs/cases/euler.yaml --checkout ~/cases/euler \\
        --limit 3 [--shards N --shard K] [--skip build_failed.txt]
    python scripts/ci/case_smoke.py check --config ... --out OUT --tried tried.txt --logs LOGS \\
        --lean "Lean (version 4.34.0-rc2 ...)" --shard K --shards N
    python scripts/ci/case_smoke.py report ROW.json ...

`pick` takes shard K of N (every N-th included file, in the sorted order `case_study files`
prints), then, with --limit L > 0, the L files of that shard with the fewest project modules in
their import closure (then the fewest lines), so a smoke run builds as little of the project as
possible. `check` runs after `python -m markov_lean.case_study convert`: it asserts the steps
table is non-empty with the expected columns and writes one summary row (JSON and Markdown).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "configs" / "cases"


def cmd_matrix(args) -> int:
    cases = [c.strip() for c in re.split(r"[,\s]+", args.cases) if c.strip()]
    missing = [c for c in cases if not (CASES / f"{c}.yaml").exists()]
    if not cases or missing:
        print(f"unknown case(s): {missing or '(none given)'}; configs are in configs/cases/", file=sys.stderr)
        return 1
    if args.shards < 1 or args.shards > 64:
        print("shards must be between 1 and 64", file=sys.stderr)
        return 1
    inc = [{"case": c, "shard": k, "shards": args.shards} for c in cases for k in range(args.shards)]
    print(json.dumps({"include": inc}))
    return 0


def import_closure(files: list[str], checkout: Path, src_dir: str | None) -> dict[str, int]:
    """Per file: how many project modules (itself included) its import closure holds."""
    from markov_lean.case_study import _IMPORT, module_name

    root = checkout / src_dir.strip("/") if src_dir else checkout
    direct: dict[str, list[str]] = {}

    def imports(mod: str) -> list[str]:
        if mod not in direct:
            p = root / (mod.replace(".", "/") + ".lean")
            direct[mod] = [m for m in _IMPORT.findall(p.read_text(errors="replace"))
                           if (root / (m.replace(".", "/") + ".lean")).exists()] if p.exists() else []
        return direct[mod]

    out = {}
    for f in files:
        seen, todo = set(), [module_name(f, src_dir)]
        while todo:
            m = todo.pop()
            if m in seen:
                continue
            seen.add(m)
            todo.extend(imports(m))
        out[f] = len(seen)
    return out


def select(files: list[str], closure: dict[str, int], lines: dict[str, int],
           shards: int, shard: int, limit: int) -> list[str]:
    part = files[shard::shards]
    if limit > 0:
        part = sorted(part, key=lambda f: (closure.get(f, 0), lines.get(f, 0), f))[:limit]
    return part


def cmd_pick(args) -> int:
    from markov_lean.case_study import case_files, without
    from markov_lean.source_cases import load_case

    if not 0 <= args.shard < args.shards:
        print(f"shard {args.shard} is not in 0..{args.shards - 1}", file=sys.stderr)
        return 1
    cfg = load_case(args.config)
    checkout = Path(args.checkout).expanduser()
    files = case_files(cfg, checkout)
    if args.skip and Path(args.skip).exists():
        skip = {m.strip() for m in Path(args.skip).read_text().splitlines() if m.strip()}
        if skip:
            files = without(files, checkout, skip, cfg.get("src_dir"))
    if not files:
        print(f"no included files found in {checkout} for {args.config}", file=sys.stderr)
        return 1
    closure = import_closure(files, checkout, cfg.get("src_dir")) if args.limit > 0 else {}
    lines = {f: sum(1 for _ in open(checkout / f, errors="replace")) for f in files} if args.limit > 0 else {}
    picked = select(files, closure, lines, args.shards, args.shard, args.limit)
    for f in picked:
        extra = f"\t{closure[f]} project modules, {lines[f]} lines" if args.verbose and closure else ""
        print(f + extra)
    print(f"picked {len(picked)} of {len(files)} included files (shard {args.shard}/{args.shards}, "
          f"limit {args.limit or 'none'})", file=sys.stderr)
    return 0


_COUNTS = re.compile(r"^(\S+): (\d+) steps, (\d+) errors\s*$", re.M)


def first_error(text: str) -> str:
    """The first line that reads as an error, else the last non-empty line."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for ln in lines:
        if re.search(r"\berror\b|uncaught exception|PANIC|Killed|unknown (constant|identifier)", ln, re.I):
            return ln[:200]
    return lines[-1][:200] if lines else "(no output)"


def cmd_check(args) -> int:
    import pandas as pd
    from markov_lean.case_study import module_name
    from markov_lean.data import STEP_COLUMNS
    from markov_lean.source_cases import load_case

    cfg = load_case(args.config)
    out, logs = Path(args.out), Path(args.logs)
    tried = [ln.strip() for ln in Path(args.tried).read_text().splitlines() if ln.strip()] \
        if Path(args.tried).exists() else []
    build_failed = set()
    bf = out / "state" / "build_failed.txt"
    if bf.exists():
        build_failed = {m.strip() for m in bf.read_text().splitlines() if m.strip()}
    build_log = logs / "build.log"
    build_err = first_error(build_log.read_text(errors="replace")) if build_log.exists() else "(no build.log)"
    pre = logs / "preflight_failed.log"
    failures, ok, elab_errors = [], 0, 0
    for f in tried:
        mod = module_name(f, cfg.get("src_dir"))
        log = logs / f"extract_{mod}.log"
        text = log.read_text(errors="replace") if log.exists() else ""
        if (out / "raw" / f"{mod}.jsonl").exists():
            ok += 1
            m = _COUNTS.search(text)
            if m and int(m.group(3)):
                elab_errors += int(m.group(3))
                failures.append(f"{mod}: extracted with {m.group(3)} elaboration error(s), {m.group(2)} steps")
        elif mod in build_failed:
            failures.append(f"{mod}: build failed: {build_err}")
        elif log.exists():
            failures.append(f"{mod}: {first_error(text)}")
        elif pre.exists():
            failures.append(f"{mod}: not extracted (ExtractSteps.lean did not compile)")
        elif build_failed:
            failures.append(f"{mod}: not extracted (a module it imports failed to build: {build_err})")
        else:
            failures.append(f"{mod}: not extracted (no extraction log; see the job log)")
    if pre.exists():
        failures.insert(0, f"ExtractSteps.lean does not compile: {first_error(pre.read_text(errors='replace'))}")
    if not tried:  # stopped before any file was picked: name the last stage that wrote a log
        stage = next((logs / f"{s}.log" for s in ("pick", "cache", "toolchain", "clone")
                      if (logs / f"{s}.log").exists()), None)
        failures.insert(0, f"no files picked; last stage log {stage.name}: "
                           f"{first_error(stage.read_text(errors='replace'))}" if stage
                        else "no files picked and no stage log (see the job log)")

    steps_n, problems = 0, []
    sp = out / "steps.parquet"
    if sp.exists():
        df = pd.read_parquet(sp)
        steps_n = len(df)
        # `case_study convert` adds the nested-parent flag after the standard columns
        from markov_lean.case_study import NESTED
        want = list(STEP_COLUMNS) + [NESTED]
        if list(df.columns) not in (list(STEP_COLUMNS), want):
            problems.append(f"steps.parquet columns {list(df.columns)} != {want}")
        if steps_n == 0:
            problems.append("steps.parquet has no rows")
        elif df["tactic"].isna().any() or df["state_before"].isna().any():
            problems.append("steps.parquet has empty tactic or state_before cells")
    else:
        problems.append("no steps.parquet (convert did not run or found no step records)")

    row = {"case": cfg["name"], "shard": args.shard, "shards": args.shards, "lean": args.lean.strip(),
           "expected_toolchain": cfg.get("toolchain"), "tried": len(tried), "ok": ok, "steps": steps_n,
           "elab_errors": elab_errors, "failures": failures, "problems": problems,
           "passed": not problems and ok > 0}
    out.mkdir(parents=True, exist_ok=True)
    (out / "ci_row.json").write_text(json.dumps(row, indent=2))
    (out / "ci_row.md").write_text(markdown([row]))
    print(markdown([row]))
    for p in problems:
        print(f"::error title={cfg['name']} smoke::{p}")
    for fl in failures:
        print(f"::warning title={cfg['name']} file::{fl}")
    return 0 if row["passed"] else 1


def _cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def markdown(rows: list[dict]) -> str:
    head = ("| case | Lean | files tried | files ok | steps | result | first error of each failure |\n"
            "|---|---|---|---|---|---|---|\n")
    body = []
    for r in rows:
        name = r["case"] if r.get("shards", 1) == 1 else f"{r['case']} ({r['shard']}/{r['shards']})"
        lean = re.sub(r"^Lean \(version ([^,)\s]+).*$", r"\1", r.get("lean") or "?")
        errs = "<br>".join(_cell(x) for x in r.get("problems", []) + r.get("failures", [])) or "none"
        body.append(f"| {name} | {_cell(lean)} | {r['tried']} | {r['ok']} | {r['steps']:,} | "
                    f"{'pass' if r['passed'] else 'FAIL'} | {errs} |")
    return head + "\n".join(body) + "\n"


def cmd_report(args) -> int:
    rows = []
    for p in args.rows:
        try:
            rows.append(json.loads(Path(p).read_text()))
        except (OSError, ValueError) as e:
            print(f"skipping {p}: {e}", file=sys.stderr)
    rows.sort(key=lambda r: (r["case"], r.get("shard", 0)))
    have = {(r["case"], r.get("shard", 0)) for r in rows}
    for j in (json.loads(args.matrix).get("include", []) if args.matrix else []):
        if (j["case"], j["shard"]) not in have:
            rows.append({"case": j["case"], "shard": j["shard"], "shards": j["shards"], "lean": "?",
                         "tried": 0, "ok": 0, "steps": 0, "passed": False, "failures": [],
                         "problems": ["no summary row: the job stopped before its check step (see its log)"]})
    if not rows:
        print("No case produced a summary row (see each job's log).")
        return 0
    print(markdown(rows))
    tot = {k: sum(r[k] for r in rows) for k in ("tried", "ok", "steps")}
    print(f"\nIn all: {tot['ok']} of {tot['tried']} files extracted, {tot['steps']:,} steps.")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python scripts/ci/case_smoke.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("matrix", help="job matrix JSON for the cases and shards")
    m.add_argument("--cases", required=True)
    m.add_argument("--shards", type=int, default=1)
    p = sub.add_parser("pick", help="the files one job extracts, one per line")
    p.add_argument("--config", required=True)
    p.add_argument("--checkout", required=True)
    p.add_argument("--limit", type=int, default=3, help="files per job; 0 = the whole shard")
    p.add_argument("--shards", type=int, default=1)
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--skip", help="file of module names that failed to build")
    p.add_argument("--verbose", action="store_true")
    c = sub.add_parser("check", help="assert the steps table and write the summary row")
    c.add_argument("--config", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--tried", required=True)
    c.add_argument("--logs", required=True)
    c.add_argument("--lean", default="?")
    c.add_argument("--shard", type=int, default=0)
    c.add_argument("--shards", type=int, default=1)
    r = sub.add_parser("report", help="one Markdown table from the jobs' summary rows")
    r.add_argument("--matrix", help="the plan job's matrix JSON, to list jobs that wrote no row")
    r.add_argument("rows", nargs="*")
    args = ap.parse_args(argv)
    return {"matrix": cmd_matrix, "pick": cmd_pick, "check": cmd_check, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
