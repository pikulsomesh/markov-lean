"""fig_reliability_context: readers take every number from results files, and the figure draws (no model fit)."""

import json
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("seaborn")

from markov_lean import fig_reliability_context as F  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


def test_prevalence_on_weights_only_kept_proofs():
    hs = np.array([1.0, 0.0, 1.0, 1.0])
    keep = np.array([True, True, False, True])
    W = np.ones((5, 4))
    r = F.prevalence_on(hs, keep, W)
    assert r["n_proofs"] == 3 and r["value"] == pytest.approx(2 / 3)
    assert r["ci"] == pytest.approx([2 / 3, 2 / 3])


def test_readers_and_draw(tmp_path, monkeypatch):
    monkeypatch.chdir(REPO)
    if not F.PANEL_A.exists():
        pytest.skip("panel A results file not built")
    A, B, C = F.panel_a(), F.panel_b(), F.panel_c()
    # one proof set for every rule in panel A, and the all-proofs values reproduce two_judge's summary
    assert {r["n"] for r in A["rows"]} == {A["n"]}
    T = json.loads(F.TWO_JUDGE.read_text())["prevalence"]
    for r in A["rows"]:
        assert r["all_proofs"]["value"] == pytest.approx(T[r["rule"]]["value"])
    ds = [r for r in A["rows"] if r["rule"] == "ds"][0]
    assert ds["range"][0] <= ds["value"] <= ds["range"][1]
    # Figure 2B's Haiku value is the nested-once value of the reconciliation
    rec = A["reconciliation"]["haiku_nested_once_on_fig2b_proofs"]
    mj = {r["labels"]: r for r in F._rows(F.MATHLIB_JUDGES)}["haiku"]
    assert rec["proofs"] == int(mj["proofs"]) and rec["prevalence"] == pytest.approx(float(mj["prevalence"]))
    assert [r["quantity"] for r in B][-1] != "rho_wp"
    for r in B + C["rates"][1:] + C["agreement"]:
        assert r["ci"][0] <= r["value"] <= r["ci"][1]
    v = F.build(tmp_path / "fig.pdf", tmp_path / "out")
    assert (tmp_path / "fig.pdf").stat().st_size > 0 and Path(v["png"]).exists()
    assert json.loads((tmp_path / "out" / "fig_reliability_context.json").read_text())["A"]["n"] == A["n"]
