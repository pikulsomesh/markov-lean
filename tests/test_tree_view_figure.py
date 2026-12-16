"""Figure 2 (goal tree view): the panels read their values from result files and the tree rule is fixed."""
from __future__ import annotations

import pytest

pytest.importorskip("matplotlib")
import matplotlib

matplotlib.use("Agg")

from markov_lean import tree_view_figure as tv


def test_layout_puts_a_step_above_its_first_child():
    x, y = tv._tree_layout([-1, 0, 1, 1, 3])
    assert list(y) == [0, 1, 2, 2, 3]
    assert x[1] == x[2] and x[3] == x[4] and x[3] > x[2]


@pytest.mark.skipif(not (tv.AM / "projects.csv").exists(), reason="annotation matrix not present")
def test_shares_and_shifts_come_from_the_tables():
    P = tv.project_shares()
    assert P[0]["name"] == "Mathlib" and all(r["ci"][0] <= r["value"] <= r["ci"][1] for r in P)
    C = tv.context_shifts()
    assert [r["context"] for r in C if r["judge"] == "Haiku"] == list("BCDE")
    for r in C:
        assert r["ci"][0] <= r["value"] <= r["ci"][1]
        assert r["value"] == pytest.approx(r["other"] - r["whole"])


def test_draw_without_case_data(tmp_path):
    if not (tv.AM / "projects.csv").exists():
        pytest.skip("annotation matrix not present")
    fig = tv.draw(None, tv.project_shares(), tv.context_shifts())
    assert fig.get_size_inches()[0] == pytest.approx(tv.style.TEXT_WIDTH)
