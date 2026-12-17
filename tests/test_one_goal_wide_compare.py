import pandas as pd

from markov_lean import one_goal_wide_compare as W


def test_combined_repro_joins_both_runs(tmp_path):
    repro, tmp = tmp_path / "repro", tmp_path / "tmp"
    (repro / "claude_one_goal").mkdir(parents=True)
    (repro / "claude_one_goal_wide").mkdir()
    (repro / "pilot_steps.parquet").write_text("x")
    row = {"step": 0, "judge": "claude-haiku-5-5#one_goal_bare", "msc": "11", "confidence": 0.9}
    pd.DataFrame([dict(row, proof_id="a")]).to_parquet(repro / W.FIRST)
    pd.DataFrame([dict(row, proof_id="b")]).to_parquet(repro / W.WIDE)
    tmp.mkdir()
    out = W.combined_repro(repro, tmp)
    assert sorted(pd.read_parquet(out / W.FIRST)["proof_id"]) == ["a", "b"]
    assert (out / "pilot_steps.parquet").is_symlink()
