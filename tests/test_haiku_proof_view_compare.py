import json
from pathlib import Path

import pandas as pd
import pytest

from markov_lean import annotation_matrix as AM
from markov_lean import haiku_proof_view_compare as H


def _labels(rows):
    return pd.DataFrame(rows, columns=["proof_id", "step", "judge", "msc", "confidence", "asked_step", "echoed_step",
                                       "shown_offset"])


def test_echo_summary_counts_mismatches_and_keeps_asked_step():
    d = _labels([("p", 0, H.JUDGE, "05", 0.5, 0, 0, 0), ("p", 1, H.JUDGE, "05", 0.5, 1, 2, 1),
                 ("p", 2, H.JUDGE, "11", 0.5, 2, None, None), ("q", 0, "other", "11", 0.5, 0, 5, 5)])
    e = H.echo_summary(d)
    assert e["answers"] == 3 and e["echo_differs"] == 1 and e["echo_missing"] == 1
    assert e["echo_differs_share"] == pytest.approx(1 / 3)
    assert e["label_step_is_asked_step"] and e["offsets"] == {"1": 1}


def test_covered_proofs_leave_out_trimmed_proofs(tmp_path):
    d = _labels([("a", 0, H.JUDGE, "05", 0.5, 0, 0, 0), ("b", 0, H.JUDGE, "05", 0.5, 0, 0, 0)])
    (tmp_path / "state.json").write_text(json.dumps({"trimmed": {"dropped_proofs": ["b", "z"]}}))
    dropped = H.dropped_proofs(tmp_path)
    assert dropped == {"b", "z"}
    assert H.covered_proofs(d, dropped) == {"a"}
    assert H.dropped_proofs(tmp_path / "missing") == set()


def test_run_on_repository_labels_with_proof_view_copied_from_goal_only(tmp_path):
    """A fake proof-view run that copies Haiku's goal-only labels must agree with them on every step and give the
    same switch share and rho_wp; the four views share one step set."""
    cog = AM.REPRO / "claude_one_goal" / "labels.parquet"
    if not cog.exists() or not Path(AM.default_paths()["pilot_steps"]).exists():
        pytest.skip("repository label tables not in this checkout")
    c = pd.read_parquet(cog)
    c = c[c["judge"] == "claude-haiku-5-5#one_goal_bare"]
    keep = sorted(c["proof_id"].astype(str).unique())[:80]
    c = c[c["proof_id"].astype(str).isin(keep)]
    fake = c.assign(judge=H.JUDGE, asked_step=c["step"], echoed_step=c["step"], shown_offset=0)
    run = tmp_path / "run"
    run.mkdir()
    fake.to_parquet(run / "labels.parquet")
    (run / "summary.json").write_text(json.dumps({"spent": {"claude-haiku-5-5": {"requests": len(fake), "usd": 1.0}},
                                                  "spent_usd": 1.0}))
    (run / "state.json").write_text(json.dumps({"trimmed": {"dropped_proofs": keep[-5:]}}))
    res = H.run(tmp_path / "out", n_boot=40, run_dir=run, log=lambda *_: None)
    assert res["run"]["covered_proofs"] == 75 and res["echo"]["echo_differs"] == 0
    views = {r["key"]: r for r in res["views"]}
    assert set(views) == set(H.VIEWS)
    assert len({r["labelled_steps"] for r in res["views"]}) == 1
    assert views["proof_view"]["seq"]["prevalence"] == views["goal"]["seq"]["prevalence"]
    assert views["proof_view"]["rho_wp"]["all3"]["ratio"] == pytest.approx(views["goal"]["rho_wp"]["all3"]["ratio"])
    pairs = {(p["a"], p["b"]): p for p in res["pairs"]}
    assert pairs[("proof_view", "goal")]["agreement"] == 1.0
    assert pairs[("proof_view", "goal")]["rho_ratio"] == pytest.approx(1.0)
    af = {(r["reference"], r["other"]): r for r in res["adjacent_far"]}
    assert af[("whole", "proof_view")]["adjacent_one"] == pytest.approx(af[("whole", "goal")]["adjacent_one"])
    assert af[("whole", "proof_view")]["rho_one"] == pytest.approx(views["proof_view"]["rho_wp"]["all3"]["ratio"])
    assert af[("whole_nobk", "proof_view")]["rho_whole"] == pytest.approx(
        views["whole_nobk"]["rho_wp"]["all3"]["ratio"])
    for f in ("summary.json", "REPORT.md", "views.csv", "pairs.csv", "adjacent_far.csv"):
        assert (tmp_path / "out" / f).exists()
