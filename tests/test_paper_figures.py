"""Tests for the redesigned paper figures. Synthetic data only, Agg backend, no files outside tmp_path."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("matplotlib")
import matplotlib

matplotlib.use("Agg")

from markov_lean import paper_figures as pf
from markov_lean import style

CONFOUND = Path(__file__).resolve().parents[1] / "results" / "review3" / "confound" / "summary.json"


def _synthetic(n_proofs: int = 60, seed: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    areas = ["11", "12", "26", "28", "46", "54", "03", "05", "18", "13"]
    lab, steps = [], []
    for i in range(n_proofs):
        pid = f"leandojo:T{i}"
        L = int(rng.integers(3, 14))
        a = rng.choice(areas)
        for s in range(-1, L):
            if s >= 0 and rng.random() < 0.15:
                a = rng.choice(areas)
            other = a if rng.random() < 0.9 else rng.choice(areas)
            lab.append((pid, s, "claude-haiku-5-5", a))
            lab.append((pid, s, "claude-sonnet-5-5", other))
            if s >= 0:
                steps.append((pid, s, f"T{i}", f"Mathlib/Algebra/F{i % 4}.lean", rng.choice(["rw", "simp", "exact"])))
    labels = pd.DataFrame(lab, columns=["proof_id", "step", "judge", "msc"])
    st = pd.DataFrame(steps, columns=["proof_id", "step", "theorem", "file_path", "tactic"])
    return labels, st


def test_consensus_keeps_agreeing_steps_only():
    labels = pd.DataFrame([("p", -1, "claude-haiku-5-5", "11"), ("p", -1, "claude-sonnet-5-5", "11"),
                           ("p", 0, "claude-haiku-5-5", "11"), ("p", 0, "claude-sonnet-5-5", "11"),
                           ("p", 1, "claude-haiku-5-5", "12"), ("p", 1, "claude-sonnet-5-5", "26")],
                          columns=["proof_id", "step", "judge", "msc"])
    cons = pf.consensus_steps(labels)
    assert cons["step"].tolist() == [0]


def test_switch_stats_shuffle_expectation():
    st = pf.switch_stats({"p": np.array(["a", "a", "b", "b"]), "q": np.array(["a"])})
    assert st["proof_id"].tolist() == ["p"]
    row = st.iloc[0]
    assert row["switch_rate"] == pytest.approx(1 / 3)
    assert row["shuffle"] == pytest.approx(1 - (2 + 2) / 12)


def test_area_figures_render(tmp_path):
    labels, steps = _synthetic()
    with style.context():
        for name, fig in (("fig_area_moves", pf.fig_area_moves(labels, steps)),
                          ("fig_area_matrix", pf.fig_area_matrix(labels, min_steps=5))):
            paths = pf._save(fig, tmp_path, name, None)
            assert (tmp_path / f"{name}.pdf").exists() and (tmp_path / f"{name}.json").exists(), paths


def test_home_panel_draws_within_proof_shuffle(tmp_path):
    labels, steps = _synthetic()
    lags = range(1, 9)
    sim = pd.DataFrame({"statistic": [f"same area at lag {k}" for k in lags]})
    for col, v in (("observed", 0.8), ("M0 first-order chain", 0.6), ("M2 home and excursion", 0.79)):
        sim[col], sim[f"{col} lo"], sim[f"{col} hi"] = v, v - 0.01, v + 0.01
    nulls = pd.DataFrame({"series": ["Within-proof shuffle"] * 10 + ["Observed"],
                          "statistic": [f"same_area_lag_{k}" for k in range(1, 11)] + ["same_area_lag_1"],
                          "value": [0.83 - 0.001 * k for k in range(1, 11)] + [0.9]})
    with style.context():
        fig = pf.fig_area_moves(labels, steps, home_sim=sim, home_nulls=nulls)
        pf._save(fig, tmp_path, "fig_area_moves", None)
    home = json.loads((tmp_path / "fig_area_moves.json").read_text())["home"]
    assert home["within-proof shuffle"] == pytest.approx([0.829, 0.828, 0.827, 0.826, 0.825, 0.824, 0.823, 0.822])


def test_home_panel_uses_per_proof_cache_chain(tmp_path):
    """When the home_nulls run holds the per-proof cache chain, panel D draws it in place of the pooled chain."""
    labels, steps = _synthetic()
    lags = range(1, 9)
    sim = pd.DataFrame({"statistic": [f"same area at lag {k}" for k in lags]})
    for col, v in (("observed", 0.8), ("M0 first-order chain", 0.6), ("M2 home and excursion", 0.79)):
        sim[col], sim[f"{col} lo"], sim[f"{col} hi"] = v, v - 0.01, v + 0.01
    nulls = pd.DataFrame({"series": ["Within-proof shuffle"] * 8 + ["Cache chain"] * 8,
                          "statistic": [f"same_area_lag_{k}" for k in lags] * 2,
                          "value": [0.83] * 8 + [0.85 - 0.005 * k for k in lags]})
    with style.context():
        fig = pf.fig_area_moves(labels, steps, home_sim=sim, home_nulls=nulls)
        pf._save(fig, tmp_path, "fig_area_moves", None)
    home = json.loads((tmp_path / "fig_area_moves.json").read_text())["home"]
    assert "M0 first-order chain" not in home
    assert home["per-proof cache chain"] == pytest.approx([0.85 - 0.005 * k for k in lags])


def test_coherence_chain_names_own_tactic():
    labels = {key: name for _, name, key, _ in pf.COHERENCE_CHAIN}
    assert labels["matched:control:tactic@all3"] == "Own tactic"


@pytest.mark.skipif(not CONFOUND.exists(), reason="confound summary not in this checkout")
def test_coherence_figures_render(tmp_path):
    S = json.loads(CONFOUND.read_text())
    with style.context():
        pf._save(pf.fig_coherence(S, (0.71, 0.70, 0.72)), tmp_path, "fig_coherence", None)
        pf._save(pf.fig_coherence_folders(S), tmp_path, "fig_coherence_folders", None)
    meta = json.loads((tmp_path / "fig_coherence.json").read_text())
    assert meta["panel_B"][0][2][0] == pytest.approx(0.71)


def test_projects_from_report_and_render(tmp_path):
    report = tmp_path / "REPORT.md"
    report.write_text(
        "| Case | Group | Labels | Ref | Proofs | Steps | Switch | Ratio | Ratio [95% CI] | p | rho [95% CI] |\n"
        "| Carleson | human | exact | judge | 10 | 100 | 0.1 | x | 0.666 [0.624, 0.708] | 0.001 | 0.882 [0.799, 0.965] |\n"
        "| Euler | ai | exact | judge | 10 | 100 | 0.1 | x | 0.769 [0.726, 0.809] | 0.001 | 0.773 [0.660, 0.901] |\n"
        "- exact:judge (bootstrap): length-adjusted AI - human ratio difference +0.016 [-0.032, +0.068]\n")
    rows, diffs = pf.projects_from_report("Step", report)
    assert set(rows["case"]) == {"carleson", "euler"}
    assert diffs.iloc[0][["diff", "lo", "hi"]].tolist() == pytest.approx([0.016, -0.032, 0.068])
    rng = np.random.default_rng(0)
    n = 400
    proofs = pd.DataFrame({"judge": "Step", "case": np.where(np.arange(n) % 2, "euler", "carleson"),
                           "group": np.where(np.arange(n) % 2, "ai", "human"), "proof_id": np.arange(n),
                           "length": rng.integers(2, 30, n), "switch_rate": rng.uniform(0, 0.3, n),
                           "shuffle_switch_rate": rng.uniform(0.2, 0.4, n)})
    with style.context():
        pf._save(pf.fig_projects(rows, proofs), tmp_path, "fig_projects", None)
        pf._save(pf.fig_project_gaps(diffs), tmp_path, "fig_project_gaps", None)
    assert (tmp_path / "fig_projects.pdf").exists() and (tmp_path / "fig_project_gaps.pdf").exists()
    bl = pf._project_by_length(proofs, n_boot=50)
    assert set(bl["group"]) == {"human", "ai"} and (bl["lo"] <= bl["ratio"]).all() and (bl["ratio"] <= bl["hi"]).all()


def test_project_proofs_loaders(tmp_path):
    run = tmp_path / "step"
    (run / "work_mixed" / "euler").mkdir(parents=True)
    pd.DataFrame({"proof_id": [1], "length": [5], "switch_rate": [0.1], "shuffle_switch_rate": [0.2]}).to_csv(
        run / "work_mixed" / "euler" / "proofs_judge.csv", index=False)
    d = pf.project_proofs_run("Step", run / "analysis")
    assert d.iloc[0][["case", "group", "judge"]].tolist() == ["euler", "ai", "Step"]
    sw = tmp_path / "cases" / "pnt" / "switches"
    sw.mkdir(parents=True)
    pd.DataFrame({"source": ["judge", "premise"], "proof_id": [1, 1], "length": [4, 4], "switch_rate": [0.1, 0.5],
                  "shuffle_switch_rate": [0.2, 0.6]}).to_csv(sw / "proofs.csv", index=False)
    c = pf.project_proofs_claude(tmp_path / "cases")
    assert len(c) == 1 and c.iloc[0]["switch_rate"] == pytest.approx(0.1)


def test_projects_from_claude(tmp_path):
    d = tmp_path / "cases" / "carleson" / "switches"
    d.mkdir(parents=True)
    d.joinpath("switches.json").write_text(json.dumps({"sources": {"judge": {"strata": [{"kind": "all", "statistics": {
        "switch_rate": {"observed": 0.1, "ci95": [0.09, 0.11], "nulls": {"shuffle": {"null_mean": 0.15}}}}}]}}}))
    ah = tmp_path / "ai_human.json"
    ah.write_text(json.dumps({"primary_source": "judge", "sources": {"judge": {"comparison": {"length_adjusted": {
        "ratio_difference": 0.031, "ratio_difference_ci95": [-0.001, 0.065]}}}}}))
    rows, diffs = pf.projects_from_claude(tmp_path / "cases", ah)
    assert rows.iloc[0]["ratio"] == pytest.approx(2 / 3)
    assert rows.iloc[0]["ratio_hi"] == pytest.approx(0.11 / 0.15)
    assert diffs.iloc[0]["diff"] == pytest.approx(0.031)
