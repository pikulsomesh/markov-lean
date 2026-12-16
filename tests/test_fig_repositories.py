"""Checks of the repositories figure: every point comes from its results file, and the figure builds."""
import json

import pytest

from markov_lean import fig_repositories as fr

INPUTS = (fr.PROJECTS_CSV, fr.ORDER_CSV, fr.POOLS_CSV, fr.TRANSFER_CSV, fr.POOLED_CSV)
need_inputs = pytest.mark.skipif(not all(p.exists() for p in INPUTS), reason="result files not present")


@need_inputs
def test_rows_and_intervals():
    A, B, C = fr.prevalence(), fr.matched(), fr.transfer()
    assert set(A) == {"mathlib", *fr.REPOS}
    assert set(B) == {*fr.REPOS, "pool_human", "pool_ai", "pool_all"}
    for run in (fr.RUN_ALL, fr.RUN_MATHLIB_AREAS):
        assert set(C[run]) == {*fr.REPOS, "pool_human", "pool_ai"}
    for d in [A, B, C[fr.RUN_ALL], C[fr.RUN_MATHLIB_AREAS]]:
        for r in d.values():
            assert r["lo"] <= r["value"] <= r["hi"]
            assert r["source"] and r["field"]


@need_inputs
def test_values_match_the_main_text():
    """Panel A: 36.3% for Mathlib, 67% to 80% for the human-written and 48%, 55% for the AI-written repositories;
    panel B: the pooled ratio 1.01 [0.97, 1.05] of the main text."""
    A, B = fr.prevalence(), fr.matched()
    assert round(100 * A["mathlib"]["value"], 1) == 36.3
    human = [round(100 * A[k]["value"]) for k in ("pnt", "carleson", "sphere_packing", "pfr")]
    assert min(human) == 67 and max(human) == 80
    assert [round(100 * A[k]["value"]) for k in ("navier_stokes", "euler")] == [48, 55]
    p = B["pool_all"]
    assert (round(p["value"], 2), round(p["lo"], 2), round(p["hi"], 2)) == (1.01, 0.97, 1.05)
    assert all(B[k]["lo"] < 1 < B[k]["hi"] for k in fr.REPOS)


@need_inputs
def test_build_writes_pdf_png_and_sources(tmp_path):
    vals = fr.build(tmp_path / "fig_repositories", tmp_path / "png")
    assert (tmp_path / "fig_repositories.pdf").exists()
    assert (tmp_path / "png" / "fig_repositories.png").exists()
    written = json.loads((tmp_path / "png" / "fig_repositories.json").read_text())
    # Panel A: Mathlib, six repositories and three pooled prevalences; B: 9 ratios; C: 8 per run.
    assert len(written["points"]) == len(vals["points"]) == 7 + 3 + 9 + 2 * 8


@need_inputs
def test_pooled_prevalence_reproduces_the_pooled_table():
    """The pooled rows of panel A are computed from the per-repository counts; the all-six pool must match
    projects_pooled.csv (the function raises otherwise)."""
    A = fr.prevalence()
    pooled = fr.pooled_prevalence(A)
    assert set(pooled) == set(fr.POOL_MEMBERS)
    for r in pooled.values():
        assert r["lo"] <= r["value"] <= r["hi"]
    assert round(100 * pooled["pool_all"]["value"], 1) == 65.9
