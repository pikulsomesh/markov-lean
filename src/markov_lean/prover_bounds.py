"""Exact upper bounds on how many search problems an area prior changes.

    python -m markov_lean.prover_bounds --minif2f-runs results/mac_overnight_b64/minif2f \\
        --haiku-report results/ingest/haiku-search/reports/pooled/report.json \\
        --out results/robustness/prover_bounds

A prior in best-first search can change the solve rate by at most the share of problems on which it and the
language model alone disagree (one solves, the other does not).  With one or two such problems a bootstrap interval
is unreliable, so this module gives the upper end of the exact (Clopper-Pearson) two-sided 95% interval on that
share, ``scipy.stats.beta.ppf(0.975, k + 1, n - k)``, for each prior and each denominator.

Denominators.  On miniF2F, problems whose statement fails to elaborate count as unsolved in every condition, so no
prior can change them; the bound is given over all problems and over those that elaborate.  On the research lemmas
(Claude Haiku proposing tactics), a prior only changes which state is expanded next, so it cannot change a search
that expands every state it reaches or one that closes the goal at the first expansion; the bound is given over all
paired lemmas and over the lemmas where the order of expansion could matter (``order_matters`` in the report).

Priors.  ``area_l0.3`` is the prior from the label-free Markov state model (MSM), ``classifier_l0.3`` the prior from
a classifier trained on the judges' consensus area labels, ``random_l0.3`` random scores at the same weight.

Outputs in ``--out``: ``summary.json`` and ``REPORT.md``.  No API call.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scipy.stats import beta

PRIORS = {
    "area_l0.3": "Markov state model (MSM) prior",
    "classifier_l0.3": "judge-area classifier prior",
    "random_l0.3": "random scores",
}
LEVEL = 0.95  # two-sided interval level; the upper end is the 0.975 quantile


def cp_upper(k: int, n: int, level: float = LEVEL) -> float:
    """Upper end of the two-sided exact (Clopper-Pearson) interval at ``level`` for k successes in n."""
    if n <= 0:
        raise ValueError("n must be positive")
    if k >= n:
        return 1.0
    return float(beta.ppf(1 - (1 - level) / 2, k + 1, n - k))


def _read_summary(path: Path) -> dict[str, dict]:
    rows = {}
    with path.open() as fh:
        for line in fh:
            if line.strip():
                r = json.loads(line)
                rows[r["proof_id"]] = r
    return rows


def _elaborates(r: dict) -> bool:
    return not str(r.get("stop_reason", "")).startswith("statement error")


def minif2f_bounds(runs: Path, seed: str = "seed0") -> dict:
    lm = _read_summary(runs / "lm" / seed / "summary.jsonl")
    out = {"problems": len(lm), "lm_solved": sum(bool(r["solved"]) for r in lm.values())}
    arms = {}
    for arm, name in PRIORS.items():
        f = runs / arm / seed / "summary.jsonl"
        if not f.exists():
            continue
        other = _read_summary(f)
        shared = sorted(set(lm) & set(other))
        elab = [k for k in shared if _elaborates(lm[k]) and _elaborates(other[k])]
        only_arm = sum(bool(other[k]["solved"]) and not lm[k]["solved"] for k in shared)
        only_lm = sum(bool(lm[k]["solved"]) and not other[k]["solved"] for k in shared)
        disc = only_arm + only_lm
        arms[arm] = {
            "prior": name,
            "shared": len(shared),
            "elaborating": len(elab),
            "solved": sum(bool(other[k]["solved"]) for k in shared),
            "only_this_arm": only_arm,
            "only_lm": only_lm,
            "discordant": disc,
            "upper95_all": cp_upper(disc, len(shared)),
            "upper95_elaborating": cp_upper(disc, len(elab)),
        }
    out["statement_errors"] = sum(not _elaborates(r) for r in lm.values())
    out["arms"] = arms
    return out


def haiku_bounds(report: Path) -> dict:
    d = json.loads(report.read_text())
    arm = d["arms"]["classifier_l0.3"]
    disc = int(arm["only_this_arm"]) + int(arm["only_lm"])
    n_all = int(d["paired_goals"])
    n_room = int(d["order_matters"]["goals"])
    return {
        "prior": PRIORS["classifier_l0.3"],
        "paired_lemmas": n_all,
        "order_matters": n_room,
        "only_this_arm": int(arm["only_this_arm"]),
        "only_lm": int(arm["only_lm"]),
        "discordant": disc,
        "upper95_all": cp_upper(disc, n_all),
        "upper95_order_matters": cp_upper(disc, n_room),
    }


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def report_md(s: dict) -> str:
    lines = ["# Exact upper bounds on the share of search problems an area prior changes", "",
             "Upper end of the two-sided Clopper-Pearson 95% interval on the share of problems where the prior and "
             "the language model alone disagree (scipy.stats.beta.ppf(0.975, k + 1, n - k)).", ""]
    m = s.get("minif2f")
    if m:
        lines += ["## miniF2F (4-bit DeepSeek-Prover-V1.5-RL, 64 expansions, one seed)", "",
                  f"{m['problems']} problems, {m['statement_errors']} fail to elaborate.", "",
                  "| prior | discordant | bound over all | bound over elaborating |", "|---|---|---|---|"]
        for a in m["arms"].values():
            lines.append(f"| {a['prior']} | {a['discordant']} ({a['only_this_arm']} only prior, {a['only_lm']} only LM) "
                         f"| {_pct(a['upper95_all'])} of {a['shared']} | {_pct(a['upper95_elaborating'])} of "
                         f"{a['elaborating']} |")
        lines.append("")
    h = s.get("research_lemmas")
    if h:
        lines += ["## Research lemmas (Claude Haiku 5.5 proposing tactics)", "",
                  "| prior | discordant | bound over all | bound where order can matter |", "|---|---|---|---|",
                  f"| {h['prior']} | {h['discordant']} | {_pct(h['upper95_all'])} of {h['paired_lemmas']} | "
                  f"{_pct(h['upper95_order_matters'])} of {h['order_matters']} |", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--minif2f-runs", type=Path, help="directory with <arm>/seed0/summary.jsonl")
    ap.add_argument("--haiku-report", type=Path, default=Path("results/ingest/haiku-search/reports/pooled/report.json"))
    ap.add_argument("--out", type=Path, default=Path("results/robustness/prover_bounds"))
    a = ap.parse_args(argv)
    s = {"level": LEVEL, "method": "upper end of the two-sided Clopper-Pearson 95% interval, scipy.stats.beta.ppf(0.975, k + 1, n - k)"}
    if a.minif2f_runs:
        s["minif2f"] = minif2f_bounds(a.minif2f_runs)
        s["minif2f_source"] = "results/mac_overnight_b64/minif2f (64-expansion run)"
    if a.haiku_report and a.haiku_report.exists():
        s["research_lemmas"] = haiku_bounds(a.haiku_report)
        s["research_lemmas_source"] = str(a.haiku_report)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "summary.json").write_text(json.dumps(s, indent=1) + "\n")
    (a.out / "REPORT.md").write_text(report_md(s))
    print(report_md(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
