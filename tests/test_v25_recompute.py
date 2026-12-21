import numpy as np
import pandas as pd

from markov_lean import blind_weighted as BW
from markov_lean import proof_view_wide_rho as PV


def test_weighted_agreement_uses_stratum_shares():
    steps = pd.DataFrame({"unit": ["u1", "u1", "u2", "u2"], "stratum": ["A1", "A1", "A0", "A0"]})
    agree = np.array([0.0, 0.0, 1.0, 1.0])
    r = BW.weighted(agree, np.ones(4, bool), steps, {"A1": 0.1, "A0": 0.9}, B=50, rng=np.random.default_rng(0))
    assert abs(r["weighted"] - 0.9) < 1e-12
    assert r["by_stratum"]["A1"]["p"] == 0.0 and r["by_stratum"]["A0"]["p"] == 1.0
    assert abs(r["weighted_ci"][0] - 0.9) < 1e-12 and abs(r["weighted_ci"][1] - 0.9) < 1e-12


def test_gap_share_is_position_between_whole_and_goal():
    assert PV.gap_share(0.915, 0.828, 0.960) == (0.915 - 0.828) / (0.960 - 0.828)
