"""Checks for the progression figure and the tree-edge context summary."""
from pathlib import Path

import pytest

from markov_lean import progression_figure as pf
from markov_lean import tree_edges_contexts as tec

CTX = Path("results/reframe/tree_edges_contexts_de")


@pytest.mark.skipif(not pf.TREE_CTX.exists(), reason="tree context summary not present")
def test_tree_rows_include_contexts():
    rows = pf.tree_relations()
    haiku = [r for r in rows if "context" in r]
    assert [r["context"] for r in haiku] == list("ABCDE")


@pytest.mark.skipif(not (CTX / "haiku_A").exists(), reason="tree context outputs not present")
def test_summary_row_matches_written_summary():
    import csv
    written = {r["context"]: r for r in csv.DictReader((CTX / "summary.csv").open())}
    for ctx in ("haiku_A", "haiku_B", "haiku_C", "haiku_D", "haiku_E"):
        row = tec.summary_row(ctx, CTX / ctx)
        assert str(row["calibrated"]) == written[ctx]["calibrated"]
        assert 0 < float(row["rho"]) < 1.2


def test_build_writes_outputs(tmp_path):
    if not (pf.AM.exists() and pf.TREE.exists()):
        pytest.skip("inputs not present")
    vals = pf.build(tmp_path / "fig")
    assert (tmp_path / "fig.pdf").exists()
    assert vals["consensus"] and vals["context"] and vals["tree"]


def test_no_order_bars_match_results_and_caption():
    """Panel A's two no-order bars come from the result files, and the caption prints the same values."""
    import re

    if not (pf.ERROR_PERSISTENCE.exists() and pf.SHIFT_JOINT.exists()):
        pytest.skip("inputs not present")
    rng = pf.no_order_ranges()
    lo, hi = rng["joint"]
    assert 0 < lo < hi < 1.2 and rng["envelope"][0] < lo
    # DRAFT rebuild v1: the progression figure and its caption moved to the appendix (app:main-figures).
    cap = Path("paper/sections/main_full_appendix.tex")
    if not cap.exists():
        pytest.skip("caption file not present")
    text = cap.read_text()
    for shade, (a, b) in (("dark", rng["joint"]), ("light", rng["envelope"])):
        assert re.search(rf"\({shade}, {a:.3f} to {b:.3f}\)", text), shade
