"""Scan the traced tactic text of the research projects for placeholder and trust-escape words.

    PYTHONPATH=src python -m markov_lean.sorry_scan [--out results/reframe/sorry_scan]

Reads only ``results/cases/<project>/csv/steps_compact.csv`` (the traced tactic steps of each case study). The
projects' Lean sources are not in this repository, so this checks the traced steps only: it cannot see a
``sorry`` inside a term-mode proof, a declaration that the tracer skipped, or an added axiom.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

CASES = Path("results/cases")
PROJECTS = ("rh", "navier_stokes", "euler")
WORDS = ("sorry", "admit", "native_decide", "axiom")
DEFAULT_OUT = Path("results/reframe/sorry_scan")


def scan(project: str, cases: Path = CASES) -> dict:
    d = pd.read_csv(cases / project / "csv" / "steps_compact.csv", usecols=["proof_id", "tactic", "file_path"])
    t = d.tactic.fillna("").astype(str)
    out = {"steps": int(len(d)), "proofs": int(d.proof_id.nunique()), "files": int(d.file_path.nunique())}
    for w in WORDS:
        m = t.str.contains(r"\b" + re.escape(w) + r"\b", regex=True)
        out[w] = {"steps": int(m.sum()), "proofs": int(d.proof_id[m].nunique())}
    return out


def markdown(S: dict) -> str:
    L = ["# Placeholder words in the traced tactics of the research projects", "",
         f"Command: `{S['command']}`. Input: `results/cases/<project>/csv/steps_compact.csv`. A whole-word match "
         "anywhere in a step's tactic text. The projects' Lean sources are not in the repository, so term-mode "
         "proofs, untraced declarations and axioms are not checked.", "",
         "| project | steps | proofs | files | " + " | ".join(f"`{w}` steps" for w in WORDS) + " |",
         "|---" * (4 + len(WORDS)) + "|"]
    for p, r in S["projects"].items():
        L.append(f"| {p} | {r['steps']} | {r['proofs']} | {r['files']} | "
                 + " | ".join(str(r[w]["steps"]) for w in WORDS) + " |")
    return "\n".join(L) + "\n"


def run(out: Path = DEFAULT_OUT) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    S = {"command": f"PYTHONPATH=src python -m markov_lean.sorry_scan --out {out}",
         "projects": {p: scan(p) for p in PROJECTS}}
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args(argv)
    print(markdown(run(a.out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
