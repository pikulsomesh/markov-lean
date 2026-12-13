import math

import numpy as np
import pandas as pd

from markov_lean.gold_by_source import Boot, ci, wilson


def test_wilson_known_values():
    lo, hi = wilson(8, 10)
    assert abs(lo - 0.490) < 0.002 and abs(hi - 0.943) < 0.002
    assert all(math.isnan(x) for x in wilson(0, 0))


def test_boot_handles_missing_labels_and_covers_point():
    d = pd.DataFrame({"judge": ["a"] * 6 + ["b"] * 5, "item": list("uvwxyz") + list("uvwxy"),
                      "ok": [1, 1, 0, 1, 1, 0, 1, 0, 0, 1, 1]})
    b = Boot(d, {"g": list("uvwxyz")}, ["a", "b"], B=400)
    point, draws = b.acc("g")
    assert np.allclose(point, [4 / 6, 3 / 5])
    for j in range(2):
        lo, hi = ci(draws[:, j])
        assert lo <= point[j] <= hi


def test_committed_predictions_are_consistent():
    d = pd.read_csv("results/gold_by_source/predictions.csv", dtype=str, keep_default_na=False)
    s = d[d.status == "strict"]
    assert (s.ok.astype(int) == (s.pred == s.gold).astype(int)).all()
    assert s.drop_duplicates("item").stratum.value_counts().to_dict() == {"book": 269, "name": 136, "tags": 128}
    f = d[d.status == "family"]
    assert all((p in fam.split(";")) == (ok == "1") for p, fam, ok in zip(f.pred, f.msc_family, f.ok))


def test_herstein_ch4_is_scored_as_ring_theory_family():
    d = pd.read_csv("results/gold_by_source/predictions.csv", dtype=str, keep_default_na=False)
    h = d[d.item.str.startswith("proofnet:Herstein|exercise_4_")]
    assert len(h) and (h.status == "family").all() and (h.msc_family == "13;16").all()
    assert set(h.judge) <= {"claude-haiku-5-5", "claude-sonnet-5-5"}
