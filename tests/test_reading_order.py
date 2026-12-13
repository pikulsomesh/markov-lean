"""Synthetic checks for the reading-order test (markov_lean.reading_order)."""
import numpy as np
import pandas as pd
import pytest

from markov_lean import context_control as cc
from markov_lean import judge as J
from markov_lean import reading_order as ro


def _proof(pid, n):
    steps = [J.Step(step=10 + 3 * k, tactic=f"tac{k}", state_before=f"⊢ goal {k}", state_after="") for k in range(n)]
    return J.Proof(proof_id=pid, theorem=pid, statement="", steps=steps)


def test_replay_order_matches_shuffled_view():
    for n in (2, 5, 17, 48):
        p = _proof(f"p{n}", n)
        _, back, order = cc.shuffled_view(p, seed=0)
        assert ro.replay_order(p.proof_id, list(back.values()), seed=0) == order


def test_reading_orders_rejects_judges_shown_different_orders():
    e = {"proof_id": "p", "condition": "shuffled", "back": {"101": 1, "102": 2, "103": 3}}
    man = {"a": dict(e, shown_order=[2, 3, 1]), "b": dict(e, shown_order=[2, 3, 1])}
    assert ro.reading_orders(man) == {"p": [2, 3, 1]}
    man["b"] = dict(e, shown_order=[3, 2, 1])
    with pytest.raises(ValueError):
        ro.reading_orders(man)


def test_bands():
    assert list(ro.band(np.array([1, 2, 3, 4, 5, 8, 9, 16, 17, 40]))) == [0, 1, 2, 2, 3, 3, 4, 4, 5, 5]


NAMES = ["Nat.succ", "Real.sqrt", "Finset.card", "Polynomial.eval", "MeasureTheory.volume", "Complex.abs"]


def _world(n_proofs=150, n=14, seed=0):
    rng = np.random.default_rng(seed)
    rows, orders = [], {}
    for p in range(n_proofs):
        pid = f"p{p}"
        order = list(rng.permutation(n))
        orders[pid] = order
        for s in range(n):
            rows.append({"proof_id": pid, "step": s, "tactic": "simp", "file_path": "Mathlib/Algebra/X.lean",
                         "state_before": f"x y : ℕ\n⊢ {NAMES[rng.integers(0, 6)]} x = {NAMES[rng.integers(0, 6)]} y"})
    pr = ro.ShownPairs(pd.DataFrame(rows), orders, log=lambda *a: None)
    return pr, orders, rng


def test_rho_read_is_one_without_carry_over_and_drops_with_it():
    pr, orders, rng = _world()
    y = np.array([str(v) for v in rng.integers(0, 4, len(pr.rows))], dtype=object)    # no order of any kind
    W = ro.proof_bootstrap(pr.P, 200, 0)
    base = ro._ratio(pr, y, "read", W)["ratio"]
    assert abs(base - 1) < 0.08
    copied = ro.carry_over(pr, orders, y, 0.4, np.random.default_rng(1))
    assert ro._ratio(pr, copied, "read", W)["ratio"] < base - 0.15
    # copying along the reading order leaves proof order (at fixed reading distance) untouched
    assert abs(ro._ratio(pr, copied, "proof", W)["ratio"] - 1) < 0.1
