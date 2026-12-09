import numpy as np

from markov_lean import move_triggers as mt


def test_tactic_families():
    assert mt.tactic_family("intro x") == "structural"
    assert mt.tactic_family("have h : a = b := by simp") == "claim"
    assert mt.tactic_family("rw [foo]") == "rewrite"
    assert mt.tactic_family("exact bar") == "exact/apply"
    assert mt.tactic_family("linarith") == "arith. automation"


def test_judge_columns_do_not_shadow_keys():
    assert not set(mt.NIM_JUDGES) & {"proof_id", "step", "goal", "tactic"}


def test_boot_ratio_recovers_pooled_ratio():
    boot = mt.Boot(np.array(["a", "b", "c"]), n_boot=50, seed=0)
    idx = np.array([0, 0, 1, 2])
    r = boot.ratio(idx, np.array([1.0, 0.0, 1.0, 1.0]), np.array([1.0, 1.0, 1.0, 1.0]))
    assert abs(r["est"] - 0.75) < 1e-9
    assert r["lo"] <= r["est"] <= r["hi"]


def test_noise_subtraction_moves_ratio_away_from_one():
    from markov_lean.unchanged_goals import _subtract

    W = np.ones((5, 2))
    r = _subtract(np.array([4.0, 4.0]), np.array([50.0, 50.0]), np.array([5.0, 5.0]), 0.04, W)
    assert abs(r["ratio"] - (8 - 4) / (10 - 4)) < 1e-9   # 0.67, below the raw 0.8
