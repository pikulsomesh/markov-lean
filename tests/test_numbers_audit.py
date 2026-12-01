"""scripts/numbers_audit.py on a made-up paper and results folder."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("numbers_audit", ROOT / "scripts" / "numbers_audit.py")
na = importlib.util.module_from_spec(_spec)
sys.modules["numbers_audit"] = na
_spec.loader.exec_module(na)

SECTION = r"""\section{Results}
\label{sec:r2}
% numbers from results/run1/summary.json
Proofs switch at 0.7826 of the shuffle, or $\rho = 0.78$ [0.75, 0.81], and
43\% never move; the made-up rate is 0.437. We used 8 steps with Lean 4 in
2023, the judges \citep{x2020} and \resMacroNMI{} (Figure~\ref{fig:3}).
\begin{equation}
  e = 1 - 0.25 x
\end{equation}
See \texttt{configs/run_b64.yaml} and \includegraphics[width=0.5\textwidth]{f.pdf}.
The search budget was 300 expansions.
"""


def make(tmp_path: Path) -> tuple[Path, Path, Path]:
    paper = tmp_path / "paper"
    (paper / "sections").mkdir(parents=True)
    (paper / "sections" / "results.tex").write_text(SECTION)
    res = tmp_path / "results"
    (res / "run1").mkdir(parents=True)
    (res / "run1" / "summary.json").write_text(json.dumps(
        {"ratio": 0.78260292, "ci": [0.7513379, 0.8149810], "never_move": 0.4312, "exact": 0.7826}))
    cfg = tmp_path / "configs"
    cfg.mkdir()
    (cfg / "search.yaml").write_text("budget: 300\n")
    return paper, res, cfg


def test_extract_skips_names_macros_and_equations(tmp_path):
    paper, _, _ = make(tmp_path)
    nums = na.extract(sorted((paper / "sections").glob("*.tex")), tmp_path)
    texts = [n.text for n in nums]
    assert texts == ["0.7826", "0.78", "0.75", "0.81", "43", "0.437", "8", "4", "2023", "300"], texts
    kinds = {n.text: n.kind for n in nums}
    assert kinds["43"] == "percent" and kinds["4"] == "version" and kinds["2023"] == "year"
    assert all(n.claims == ["results/run1/summary.json"] for n in nums)


def test_verdicts_and_report(tmp_path):
    paper, res, cfg = make(tmp_path)
    out = tmp_path / "report.md"
    assert na.main(["--paper", str(paper), "--results", str(res), "--configs", str(cfg), "--out", str(out)]) == 0
    text = out.read_text()
    rows = {line.split("|")[2].strip(): line for line in text.splitlines()
            if line.startswith("| ") and line.count("|") == 8 and line.split("|")[1].strip().isdigit()}
    assert "claimed (exact)" in rows["0.7826"]
    assert "claimed (rounded)" in rows["0.78"]
    assert "claimed (rounded)" in rows["43"]            # 0.4312 as a percentage
    assert "NOT FOUND" in rows["0.437"]
    assert "config" in rows["300"]
    assert "not checked" in rows["8"]
    missing = text.split("## No source found")[1].split("##")[0]
    assert "0.437" in missing and "0.78 " not in missing


def test_large_tables_are_skipped(tmp_path):
    paper, res, cfg = make(tmp_path)
    (res / "run1" / "proofs.csv").write_text("id,rate\n" + "".join(f"{i},0.437\n" for i in range(600)))
    out = tmp_path / "r.md"
    na.main(["--paper", str(paper), "--results", str(res), "--configs", str(cfg), "--out", str(out)])
    text = out.read_text()
    assert "proofs.csv" in text.split("## Skipped source files")[1]
    assert "0.437" in text.split("## No source found")[1].split("##")[0]
