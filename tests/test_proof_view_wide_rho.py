"""proof_view_wide_rho reads the proof-view labels and places them between the other two readings."""
import math

import pandas as pd

from markov_lean import proof_view_wide_rho as pw


def test_gap_share():
    assert pw.gap_share(0.915, 0.828, 0.960) == (0.915 - 0.828) / (0.960 - 0.828)
    assert math.isnan(pw.gap_share(0.9, 0.9, 0.9))


def test_proof_view_rows_keeps_the_judge(tmp_path):
    f = tmp_path / pw.FILE
    f.parent.mkdir(parents=True)
    pd.DataFrame({"proof_id": ["p", "p", "p"], "step": [0, 1, 2], "judge": [pw.JUDGE, pw.JUDGE, "other"],
                  "msc": ["26", "28", "11"]}).to_parquet(f, index=False)
    d = pw.proof_view_rows({"repro": str(tmp_path)})
    assert sorted(zip(d["step"], d["area"])) == [(0, "26"), (1, "28")]
