"""goal_only_rows reads the goal-only Haiku labels of both one-goal runs as one table."""
import pandas as pd

from markov_lean import one_goal_wide_rho as w


def test_goal_only_rows_joins_both_runs(tmp_path):
    j = f"{w.HAIKU}#one_goal_bare"
    for f, pid in zip(w.FILES, ("p1", "p2")):
        (tmp_path / f).parent.mkdir(parents=True)
        pd.DataFrame({"proof_id": [pid, pid, pid], "step": [0, 1, 1], "judge": [j, j, "other"],
                      "msc": ["26", "28", "11"]}).to_parquet(tmp_path / f, index=False)
    d = w.goal_only_rows({"repro": str(tmp_path)})
    assert sorted(zip(d["proof_id"], d["step"], d["area"])) == [("p1", 0, "26"), ("p1", 1, "28"),
                                                                  ("p2", 0, "26"), ("p2", 1, "28")]
