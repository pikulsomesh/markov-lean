"""Synthetic checks for the context pull at shared goal targets (markov_lean.context_pull)."""
import numpy as np
import pandas as pd

from markov_lean import context_pull as cp


def test_focused_target_strips_hypotheses_and_space():
    s = "x : ℕ\nh : 0 < x\n⊢ x +   0\n    = x\n\ncase b\n⊢ True"
    assert cp.focused_target(s) == "x + 0 = x"
    assert cp.focused_target("no goals") == ""
    assert cp.full_state_key(s) == "x : ℕ h : 0 < x ⊢ x + 0 = x"


def _table(n_targets=30, seed=0):
    """Each target sits in four proofs, two with context A and two with context B."""
    rng = np.random.default_rng(seed)
    rows, ctx = [], {}
    for t in range(n_targets):
        for k, c in enumerate("AABB"):
            pid = f"p{t}_{k}"
            ctx[(t, pid)] = c
            for s in range(2):
                rows.append({"tid": t, "proof_id": pid, "step": s,
                             "copy": c,                                       # copies its context
                             "fixed": "A" if t % 2 else "B",                  # target alone decides
                             "noise": rng.choice(["A", "B"])})                # unrelated to context
    return pd.DataFrame(rows), pd.Series(ctx, dtype=object)


def test_pull_is_one_for_copying_and_zero_for_target_only():
    sh, ctx = _table()
    assert np.isclose(cp.target_stats(sh, "copy", ctx).pull.mean(), 1.0)
    fixed = cp.target_stats(sh, "fixed", ctx)
    assert np.allclose(fixed.pull, 0.0) and np.allclose(fixed.agree_diff, 1.0)
    assert abs(cp.target_stats(sh, "noise", ctx).pull.mean()) < 0.15


def test_targets_with_one_context_are_skipped_and_bootstrap_brackets_mean():
    sh, ctx = _table(10)
    ctx[(0, "p0_2")] = ctx[(0, "p0_3")] = "A"
    ts = cp.target_stats(sh, "copy", ctx)
    assert 0 not in set(ts.tid) and len(ts) == 9
    R = cp.Resampler(np.arange(10), None, 200, 0)
    m, ci = R.mean_ci(ts.tid, ts.pull)
    assert ci[0] <= m <= ci[1]
