import json

import numpy as np
import pandas as pd
import pytest

from markov_lean import walkthroughs as wt
from markov_lean import walkthroughs_tex as wtex


def test_seq_stats_counts_switches_returns_and_shuffle():
    s = wt.seq_stats(["11", "28", "11", "11", "26"])
    assert s["n_moves"] == 4 and s["n_switches"] == 3 and s["n_returns"] == 1
    assert s["switch_rate"] == pytest.approx(0.75)
    # 1 - (3*2 + 1*0 + 1*0) / (5*4)
    assert s["shuffle_rate"] == pytest.approx(0.7)
    assert wt.seq_stats(["11"])["n_moves"] == 0


def _labels(case="foo", n=80, seed=0, judges=("stepfun-ai/step-5-preview", "nvidia/nemotron-x")):
    """Synthetic labels: sticky areas, so switch rates sit below their shuffled rates."""
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n):
        L = int(rng.integers(4, 30))
        a = "11"
        for s in range(L):
            if rng.random() < 0.2:
                a = rng.choice(["11", "26", "28"])
            for j in judges:
                rows.append({"proof_id": f"{case}:T.t{p}", "step": s, "judge": j, "msc": a, "confidence": 0.9})
        rows.append({"proof_id": f"{case}:T.t{p}", "step": -1, "judge": judges[0], "msc": "11", "confidence": 1})
    return pd.DataFrame(rows)


def test_read_labels_drops_proof_rows_and_maps_judges(tmp_path):
    f = tmp_path / "ai" / "labels.parquet"
    f.parent.mkdir()
    _labels().to_parquet(f)
    (tmp_path / "work").mkdir()
    _labels().to_parquet(tmp_path / "work" / "labels.parquet")   # derived table: must be ignored
    assert wt.discover_labels(tmp_path) == [f]
    lab = wt.read_labels(f)
    assert (lab["step"] >= 0).all() and set(lab["judge"]) == {"Step", "Nemotron"}
    assert set(lab["case"]) == {"foo"}


def test_select_is_deterministic_and_uses_each_proof_once():
    raw = _labels()
    raw = raw[raw["step"] >= 0].assign(area=raw["msc"], judge="Step", case="foo")
    pt = wt.proof_table(wt.sequences(raw))
    pool = set(pt["proof_id"])
    a = wt.select(pt, pool, wt.Rule())
    b = wt.select(pt.sample(frac=1, random_state=3), pool, wt.Rule())
    assert a == b
    assert len({p for _, p in a}) == len(a)
    roles = dict(a)
    assert "long_coherent" in roles and "frequent_switcher" in roles
    sw = pt.set_index("proof_id")["switch_rate"]
    eligible = pt[pt["n_labelled"].between(10, 40)]
    assert sw[roles["frequent_switcher"]] == eligible["switch_rate"].max()


def test_ratio_ci_brackets_ratio():
    rng = np.random.default_rng(1)
    sw, sh = rng.uniform(0, 0.3, 200), rng.uniform(0.2, 0.5, 200)
    lo, hi = wt.ratio_ci(sw, sh, n_boot=500)
    assert lo < sw.mean() / sh.mean() < hi


@pytest.fixture
def bundle(tmp_path):
    b = tmp_path / "bundle"
    f = b / "results" / "ai_vs_human_nim" / "step" / "human" / "labels.parquet"
    f.parent.mkdir(parents=True)
    raw = _labels("pnt")
    raw.to_parquet(f)
    steps = raw[(raw["step"] >= 0) & (raw["judge"] == raw["judge"].iloc[0])][["proof_id", "step"]].copy()
    steps["theorem"] = steps["proof_id"].str.split(":").str[1]
    steps["file_path"] = "T/Basic.lean"
    steps["tactic"] = "nlinarith [sq_nonneg (x - 1)]"
    steps["state_before"] = "x : ℝ\nh : 0 ≤ x\n⊢ x ^ 2 ≥ 0"
    (b / "results" / "cases" / "pnt").mkdir(parents=True)
    steps.to_parquet(b / "results" / "cases" / "pnt" / "steps.parquet")
    return b


def test_export_writes_json_tex_and_csvs(bundle, tmp_path):
    lab = wt.all_labels(wt.discover_labels(bundle), wt.DEFAULT_JUDGES)
    pid = sorted(set(lab["proof_id"]))[0]
    notes = {"pnt": {"_case": "A test case with `linarith`.", pid: {"summary": "Sum & 50% of `x_1`."}}}
    site, tex = tmp_path / "site", tmp_path / "tex"
    built = wt.export(lab, ["pnt"], wt.DEFAULT_JUDGES, bundle, site, tex, notes, n_boot=200)
    d = json.loads((site / "pnt.json").read_text())
    assert d["schema"] == wt.SCHEMA and d["primary_judge"] == "Step"
    assert len(d["walkthroughs"]) == 5 and d["stats"]["Step"]["ratio"] < 1
    w = d["walkthroughs"][0]
    first = next(s for s in w["steps"] if s["labels"])
    assert set(first["labels"]) == {"Step", "Nemotron"} and first["goal"] == "x ^ 2 ≥ 0"
    idx = json.loads((site / "index.json").read_text())
    assert idx["cases"][0]["file"] == "pnt.json"
    app = (tex / "appendix_case_studies.tex").read_text()
    assert r"\subsection{PNT+}" in app and r"\label{app:wt:pnt}" in app
    assert "?" not in app.replace("?_", "")   # every symbol escaped
    assert r"\texttt{linarith}" in app
    # by default one proof per case is walked through and all five are listed in a table
    assert app.count(r"\begin{longtable}") == 1 and app.count(r"\endhead") == 1   # long proofs break across pages
    assert r"\label{tab:wt-chosen:pnt}" in app
    assert all(wtex.ROLE_NAME[w["role"]] in app for w in d["walkthroughs"])
    full = wtex.appendix_tex(built, full=True)
    assert full.count(r"\begin{longtable}") == 5 and "tab:wt-chosen" not in full
    assert "switch-to-shuffle" not in app
    main = (tex / "main_case_studies.tex").read_text()
    assert r"\ref{app:walkthroughs}" in main and r"raw ratio $\rho$" in main
    rows = pd.read_csv(tex / "walkthrough_steps.csv")
    assert set(rows["role"]) == {w["role"] for w in built["pnt"]["walkthroughs"]}
    assert (tex / "case_stats.csv").exists()


def test_esc_covers_lean_symbols_and_merges_adjacent_math():
    out = wtex.esc("inst✝⁴ : ‖x‖⁻¹ ≤ 𝓝 ε")
    assert "?" not in out and "$$" not in out
    assert wtex.prose("use `field_simp` then 50%") == r"use \texttt{field\_simp} then 50\%"
    assert wtex.path_tex("NavierStokes/A.lean") == r"Navier\allowbreak{}Stokes/\allowbreak{}A.\allowbreak{}lean"


def test_comments_are_not_printed():
    assert "TODO" not in wtex.strip_comments("exact h.comp <|\n  -- TODO: tidy\n  foo /- note -/ bar")


def test_long_proof_table_keeps_switch_windows():
    steps = [{"step": i, "switch": i == 15} for i in range(40)]
    rows = wtex._rows_to_show(steps)
    shown = [r["step"] for r in rows if r is not None]
    assert shown == [0, 1, 2, 3, 14, 15, 16, 38, 39] and rows.count(None) == 2
