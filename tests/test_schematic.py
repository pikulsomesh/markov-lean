"""Figure 1 (the analysis schematic): renders at text width, reads its one number from a file, never types it."""
from __future__ import annotations

import json

import pytest

pytest.importorskip("matplotlib")
import matplotlib

matplotlib.use("Agg")

from markov_lean import schematic, style


def test_consensus_drops_disagreements():
    assert schematic.consensus(["26", "03", "54"], ["26", "11", "54"]) == ["26", None, "54"]


def test_example_tree_has_a_split_and_a_switch():
    P, A = schematic.PARENT, schematic.AREAS
    assert len(P) == len(A) and P[0] == -1 and all(0 <= p < t for t, p in enumerate(P) if t)
    assert any(P.count(u) >= 2 for u in range(len(P)))                 # a step that produces two goals
    assert any(A[t] != A[P[t]] for t in range(1, len(P)))              # an area change on a tree edge
    assert [c for c, _ in schematic.CONTEXTS] == list("ABCDE")


def test_overview_renders_at_text_width(tmp_path):
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps({"matched": {"consensus@all3": {"ratio_wp": 0.5, "ratio_wp_ci": [0.4, 0.6]}}}))
    with style.context():
        fig = schematic.fig_overview(summary)
        paths = schematic.save(fig, tmp_path)
    assert fig.get_size_inches()[0] == pytest.approx(style.TEXT_WIDTH)
    assert (tmp_path / "fig_overview.pdf").exists() and (tmp_path / "fig_overview.png").exists(), paths
    meta = json.loads((tmp_path / "fig_overview.json").read_text())
    assert meta["headline_matched_ratio"] == [0.5, 0.4, 0.6]
    texts = " ".join(t.get_text() for t in fig.axes[0].texts)
    assert "0.50 [0.40, 0.60]" in texts


def test_overview_without_a_run_draws_no_number(tmp_path):
    with style.context():
        fig = schematic.fig_overview(tmp_path / "missing.json")
    assert fig.meta["headline_matched_ratio"] is None
    assert not any("[" in t.get_text() and "]" in t.get_text() for t in fig.axes[0].texts)
