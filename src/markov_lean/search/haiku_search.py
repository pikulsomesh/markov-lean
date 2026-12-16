"""Best-first search with Claude Haiku proposing tactics, on lemmas of a research formalization project.

``python -m markov_lean.search.haiku_search <command>``:

* ``goals``: pick the lemmas (see :mod:`markov_lean.search.project_goals`) and write ``goals.jsonl``;
* ``modules``: print the modules the goals' files import, for ``lake build``;
* ``run``: search every goal once per arm (``lm``: the proposer's own ranking; ``classifier_l0.3``: the
  same candidates reweighted by the judge-area classifier prior; ``area_l0.3``: by the state-cluster
  prior). The arms share one proposal cache, so a state that both arms reach costs one API call and both
  get the same candidates. Spending stops for good at ``--max-usd`` (counted in ``cost.json`` across
  restarts); ``--resume`` skips goal and arm pairs already in ``summary.jsonl``;
* ``report``: goals solved per arm on the goals every arm finished, with the paired difference;
* ``pool``: one report over several case folders (their ``summary.jsonl`` together, their costs summed).
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import time
from pathlib import Path

from markov_lean.search.best_first import BestFirstSearch, SearchConfig, Theorem
from markov_lean.search.haiku_prover import BudgetExceeded, HaikuProposer
from markov_lean.search.lean_env import default_repl_command
from markov_lean.search.project_goals import ProjectLeanEnv, import_modules, pick_goals, read_goals

log = logging.getLogger(__name__)

ARMS = {
    "lm": {"factory": "lm"},
    "classifier_l0.3": {"factory": "markov_lean.prior_loader:build_classifier_prior",
                        "kwargs": {"model_dir": "results/pilot3/classifier_prior", "lam": 0.3}},
    "area_l0.3": {"factory": "markov_lean.prior_loader:build_area_prior",
                  "kwargs": {"msm_dir": "results/pilot3/msm", "lam": 0.3}},
    # stronger prior weight: the same priors with lam 1.0 (the 0.3 arms changed at most 1 of 402 lemmas)
    "classifier_l1.0": {"factory": "markov_lean.prior_loader:build_classifier_prior",
                        "kwargs": {"model_dir": "results/pilot3/classifier_prior", "lam": 1.0}},
    "area_l1.0": {"factory": "markov_lean.prior_loader:build_area_prior",
                  "kwargs": {"msm_dir": "results/pilot3/msm", "lam": 1.0}},
}


def load_arm_prior(arm: str):
    from markov_lean.search.runner import load_prior

    if arm not in ARMS:
        raise SystemExit(f"unknown arm {arm!r}; choose from {sorted(ARMS)}")
    return load_prior(json.loads(json.dumps(ARMS[arm])))


def _done(path: Path) -> set[tuple[str, str]]:
    if not path.exists():
        return set()
    out = set()
    for l in path.read_text().splitlines():
        try:
            r = json.loads(l)
        except json.JSONDecodeError:
            continue
        out.add((r["proof_id"], r["arm"]))
    return out


def run(goals_path: str | Path, out_dir: str | Path, checkout: str | Path, repl_dir: str | Path,
        arms: list[str], max_usd: float, cfg: SearchConfig, n: int = 8, resume: bool = True,
        deadline: float | None = None, limit: int | None = None, env: ProjectLeanEnv | None = None,
        prover: HaikuProposer | None = None, lean_timeout: float = 60.0) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    goals = read_goals(goals_path)[:limit] if limit else read_goals(goals_path)
    goals.sort(key=lambda g: (g.file_path, g.decl_line))   # one REPL start per file
    summary = out / "summary.jsonl"
    done = _done(summary) if resume else set()
    if not resume:
        for f in ("summary.jsonl", "trace.jsonl"):
            (out / f).unlink(missing_ok=True)
    priors = {a: load_arm_prior(a) for a in arms}
    own_prover = prover is None
    prover = prover or HaikuProposer(n=n, max_usd=max_usd, out_dir=out)
    if env is None:
        env = ProjectLeanEnv(default_repl_command(repl_dir), cwd=str(checkout), header="", timeout=lean_timeout,
                             startup_timeout=1800.0)
    stats = {"searched": 0, "solved": 0, "stopped": ""}
    try:
        for g in goals:
            todo = [a for a in arms if (g.proof_id, a) not in done]
            if not todo:
                continue
            env.set_file("\n".join(g.imports), g.preamble)
            prover.context = g.context
            thm = Theorem(name=g.theorem, statement=g.statement, source=g.case, split="research",
                          file_path=g.file_path)
            for arm in todo:
                if deadline is not None and time.time() > deadline:
                    stats["stopped"] = "deadline"
                    return stats
                search = BestFirstSearch(env, prover, priors[arm], cfg)
                calls0, hits0 = prover.meter.requests, prover.cache_hits
                try:
                    res = search.search(thm)
                except BudgetExceeded as e:
                    log.warning("spending cap reached: %s", e)
                    stats["stopped"] = "budget"
                    return stats
                row = {**res.summary(), "arm": arm, "file_path": g.file_path, "ref_length": g.ref_length,
                       "api_calls": prover.meter.requests - calls0, "cache_hits": prover.cache_hits - hits0,
                       "usd_total": round(prover.meter.usd, 4)}
                with open(out / "trace.jsonl", "a") as f:
                    for t in res.trace:
                        f.write(json.dumps({**t, "arm": arm}, ensure_ascii=False) + "\n")
                with open(summary, "a") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                stats["searched"] += 1
                stats["solved"] += int(res.solved)
                log.info("%s [%s]: %s (%s, %d expansions, %.0fs) $%.3f", g.proof_id, arm,
                         "solved" if res.solved else "failed", res.stop_reason, res.expansions, res.elapsed,
                         prover.meter.usd)
    finally:
        env.close()
        if own_prover:
            prover.close()
    stats["stopped"] = stats["stopped"] or "finished"
    return stats


def report(out_dir: str | Path, arms: list[str] | None = None) -> dict:
    """Solved counts per arm on the goals every arm finished (a statement Lean rejects counts for no arm),
    the paired difference against ``lm`` with a 95% interval (normal approximation on the per-goal
    differences), and the money spent."""
    out = Path(out_dir)
    rows = [json.loads(l) for l in (out / "summary.jsonl").read_text().splitlines() if l.strip()] \
        if (out / "summary.jsonl").exists() else []
    by: dict[str, dict[str, dict]] = {}
    for r in rows:
        by.setdefault(r["proof_id"], {})[r["arm"]] = r
    arms = arms or sorted({r["arm"] for r in rows}, key=lambda a: (a != "lm", a))
    bad = {p for p, d in by.items() if any(str(r["stop_reason"]).startswith("statement error") for r in d.values())}
    paired = [p for p, d in by.items() if p not in bad and all(a in d for a in arms)]
    res: dict = {"goals_seen": len(by), "statement_errors": len(bad), "paired_goals": len(paired), "arms": {}}
    for a in arms:
        s = [int(by[p][a]["solved"]) for p in paired]
        res["arms"][a] = {"solved": sum(s), "rate": round(sum(s) / len(s), 4) if s else None}
    if "lm" in arms and paired:
        for a in arms:
            if a == "lm":
                continue
            d = [int(by[p][a]["solved"]) - int(by[p]["lm"]["solved"]) for p in paired]
            m = sum(d) / len(d)
            sd = math.sqrt(sum((x - m) ** 2 for x in d) / (len(d) - 1)) if len(d) > 1 else 0.0
            half = 1.96 * sd / math.sqrt(len(d)) if len(d) > 1 else float("nan")
            res["arms"][a]["minus_lm"] = round(m, 4)
            res["arms"][a]["ci95"] = [round(m - half, 4), round(m + half, 4)]
            res["arms"][a]["only_this_arm"] = sum(1 for x in d if x > 0)
            res["arms"][a]["only_lm"] = sum(1 for x in d if x < 0)
            res["arms"][a]["mcnemar_p"] = _mcnemar(res["arms"][a]["only_this_arm"], res["arms"][a]["only_lm"])
    # A prior only reorders which state is expanded next, so it cannot change the outcome of a goal whose search
    # emptied its queue (every state it reached was expanded) or that closed at the first expansion (the root is
    # always expanded first). ``order_matters`` counts the goals where at least one arm did neither.
    def fixed(r: dict) -> bool:
        return r["stop_reason"] == "exhausted" or (bool(r["solved"]) and int(r.get("expansions", 0)) <= 1)

    room = [p for p in paired if not all(fixed(by[p][a]) for a in arms)]
    res["exhausted"] = {a: sum(1 for p in paired if by[p][a]["stop_reason"] == "exhausted") for a in arms}
    res["solved_first_expansion"] = {a: sum(1 for p in paired if by[p][a]["solved"]
                                            and int(by[p][a].get("expansions", 0)) <= 1) for a in arms}
    res["order_matters"] = {"goals": len(room), **{a: sum(int(by[p][a]["solved"]) for p in room) for a in arms}}
    if (out / "cost.json").exists():
        res["cost"] = json.loads((out / "cost.json").read_text())
    by_case: dict[str, dict[str, int]] = {}
    for p in paired:
        c = p.split(":", 1)[0]
        for a in arms:
            by_case.setdefault(c, {}).setdefault(a, 0)
            by_case[c][a] += int(by[p][a]["solved"])
        by_case[c]["goals"] = by_case[c].get("goals", 0) + 1
    res["by_case"] = by_case
    (out / "report.json").write_text(json.dumps(res, indent=2) + "\n")
    return res


def _mcnemar(only_a: int, only_b: int) -> float:
    """Exact two-sided McNemar p from the discordant counts (binomial, p = 1/2)."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    k = min(only_a, only_b)
    return round(min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n), 4)


def pool(out_dir: str | Path, case_dirs: list[str | Path], arms: list[str] | None = None) -> dict:
    """One report over several case folders: their ``summary.jsonl`` rows together and ``cost.json`` summed."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    lines, cost = [], {}
    for d in map(Path, case_dirs):
        if (d / "summary.jsonl").exists():
            lines += [l for l in (d / "summary.jsonl").read_text().splitlines() if l.strip()]
        if (d / "cost.json").exists():
            c = json.loads((d / "cost.json").read_text())
            for k, v in c.items():
                if isinstance(v, (int, float)) and k != "max_usd":
                    cost[k] = cost.get(k, 0) + v
                elif k == "model":
                    cost.setdefault("model", v)
    (out / "summary.jsonl").write_text("".join(l + "\n" for l in lines))
    if cost:
        cost["usd"] = round(cost.get("usd", 0.0), 6)
        (out / "cost.json").write_text(json.dumps(cost, indent=1) + "\n")
    return report(out, arms)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m markov_lean.search.haiku_search")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("goals")
    g.add_argument("--case", required=True)
    g.add_argument("--data", required=True, help="results/cases/<case> from the mac-results branch")
    g.add_argument("--checkout", required=True, help="the project at the config's commit")
    g.add_argument("--n", type=int, default=20)
    g.add_argument("--skip", type=int, default=0)
    g.add_argument("--seed", type=int, default=0)
    g.add_argument("--min-len", type=int, default=2)
    g.add_argument("--max-len", type=int, default=8)
    g.add_argument("--any-proof", action="store_true", help="no judge labels for this case: any proof of that length")
    g.add_argument("--out", required=True)
    m = sub.add_parser("modules")
    m.add_argument("goals")
    m.add_argument("--project-prefix", default="", help="only modules starting with this (e.g. the root)")
    r = sub.add_parser("run")
    r.add_argument("goals")
    r.add_argument("--out", required=True)
    r.add_argument("--checkout", required=True)
    r.add_argument("--repl", required=True, help="the leanprover-community/repl checkout, built")
    r.add_argument("--arms", default="lm,classifier_l0.3")
    r.add_argument("--max-usd", type=float, default=2.0)
    r.add_argument("--minutes", type=float, help="stop starting new searches after this long")
    r.add_argument("--max-expansions", type=int, default=64)
    r.add_argument("--wall-time", type=float, default=600)
    r.add_argument("--max-depth", type=int, default=32)
    r.add_argument("--n", type=int, default=8)
    r.add_argument("--limit", type=int)
    r.add_argument("--fresh", action="store_true", help="start over instead of resuming")
    rp = sub.add_parser("report")
    rp.add_argument("out")
    po = sub.add_parser("pool", help="one report over several case folders")
    po.add_argument("out")
    po.add_argument("cases", nargs="+")
    st = sub.add_parser("status", help="print 'left: N' (goal and arm searches still to run) and the spend")
    st.add_argument("out")
    st.add_argument("--arms", default="lm,classifier_l0.3")
    st.add_argument("--max-usd", type=float, default=2.0)
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    if args.cmd == "goals":
        goals = pick_goals(args.case, args.data, args.checkout, args.n, seed=args.seed, min_len=args.min_len,
                           max_len=args.max_len, skip=args.skip, require_switch=not args.any_proof)
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text("".join(x.to_json() + "\n" for x in goals))
        return 0 if goals else 1
    if args.cmd == "modules":
        mods = sorted({mm for x in read_goals(args.goals) for mm in import_modules(x.imports)
                       if mm.startswith(args.project_prefix)})
        print("\n".join(mods))
        return 0
    if args.cmd == "run":
        cfg = SearchConfig(max_expansions=args.max_expansions, max_depth=args.max_depth,
                           wall_time=args.wall_time, n_candidates=args.n)
        deadline = time.time() + args.minutes * 60 if args.minutes else None
        stats = run(args.goals, args.out, args.checkout, args.repl, args.arms.split(","), args.max_usd, cfg,
                    n=args.n, resume=not args.fresh, deadline=deadline, limit=args.limit)
        print(json.dumps(stats))
        print(json.dumps(report(args.out), indent=2))
        return 0
    if args.cmd == "report":
        print(json.dumps(report(args.out), indent=2))
        return 0
    if args.cmd == "pool":
        print(json.dumps(pool(args.out, args.cases), indent=2))
        return 0
    if args.cmd == "status":
        out = Path(args.out)
        goals = read_goals(out / "goals.jsonl") if (out / "goals.jsonl").exists() else []
        done = _done(out / "summary.jsonl")
        left = sum(1 for g in goals for a in args.arms.split(",") if (g.proof_id, a) not in done)
        usd = json.loads((out / "cost.json").read_text())["usd"] if (out / "cost.json").exists() else 0.0
        print(f"goals: {len(goals)}\nleft: {left if goals else 'unknown'}\nspent: {usd:.4f}\n"
              f"cap_reached: {int(usd >= args.max_usd)}")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
