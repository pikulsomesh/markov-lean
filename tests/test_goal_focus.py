"""Synthetic checks for the same-goal / focus-change split of area switches (markov_lean.goal_focus)."""
import numpy as np
import pandas as pd

from markov_lean import goal_focus as gf

G1 = "x : ℕ\n⊢ x = x"
G1b = "x : ℕ\nh : 0 < x\n⊢ x = x"          # same target, a hypothesis added
G2 = "x : ℕ\n⊢ x + 0 = x"
LEFT = "case left\nx : ℕ\n⊢ 0 ≤ x"
RIGHT = "case right\nx : ℕ\n⊢ x ≤ x"


def test_goal_blocks_count_goals():
    assert gf.goal_blocks("no goals") == []
    assert len(gf.goal_blocks(G1)) == 1
    assert len(gf.goal_blocks(LEFT + "\n\n" + RIGHT)) == 2
    assert gf.target(G1b) == "⊢ x = x"


def test_transition_rule():
    assert gf.classify_transition(G2, G1, G1) == "same"                       # rw: one goal in, one out, continued
    assert gf.classify_transition(G2, G1, G1b) == "same"                      # same target, untraced hypothesis
    assert gf.classify_transition(G1, LEFT + "\n\n" + RIGHT, LEFT) == "split"  # constructor
    assert gf.classify_transition(G1, "no goals", RIGHT) == "close"           # bullet finished
    assert gf.classify_transition(LEFT + "\n\n" + RIGHT, RIGHT, RIGHT) == "close"
    assert gf.classify_transition(G2, G1, LEFT) == "jump"                     # nested block starts elsewhere


def test_move_kinds_combine_transitions():
    trans = np.array(["same", "split", "same", "close", "same", ""], dtype=object)
    ri = np.array([0, 0, 1, 2, 4])
    rj = np.array([1, 2, 3, 5, 5])
    assert list(gf.move_kinds(trans, ri, rj)) == ["same", "split", "split", "close", "same"]


def test_detour_flags():
    y = np.array([0, 1, 0, 2, 2, 1, 0])          # proof A: 0 1 0 2 ; proof B: 2 1 0
    pidx = np.array([0, 0, 0, 0, 1, 1, 1])
    I = np.array([0, 1, 2, 4, 5])
    J = I + 1
    # 0->1 returns to 0 later; 1->0 never returns to 1; 0->2 never returns; 2->1 (B) never; 1->0 (B) never
    assert list(gf.detour_flags(y, pidx, I, J)) == [True, False, False, False, False]


def _proofs(n=60, seed=0):
    """Proofs whose area changes only when a goal is closed: every switch is a focus change."""
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n):
        area = int(rng.integers(3))
        for t in range(8):
            close = t in (3, 6)
            g = f"x : ℕ\n⊢ f{p} {t} = {area}"
            nxt = f"x : ℕ\n⊢ f{p} {t + 1} = {area}"
            rows.append({"proof_id": f"p{p}", "step": t, "file_path": f"Mathlib/A/{p % 5}.lean",
                         "tactic": "exact h" if close else "rw [h]", "state_before": g,
                         "state_after": "no goals" if close else nxt, "consensus": str(area)})
            if close:
                area = (area + 1) % 3
    return pd.DataFrame(rows)


def test_all_switches_are_focus_changes_when_areas_change_only_at_closes():
    st = _proofs()
    trans = gf.transitions(st)
    ri = np.arange(len(st) - 1)
    keep = st.proof_id.to_numpy()[:-1] == st.proof_id.to_numpy()[1:]
    ri = ri[keep]
    kinds = gf.move_kinds(trans, ri, ri + 1)
    sw = st.consensus.to_numpy()[ri] != st.consensus.to_numpy()[ri + 1]
    assert sw.any() and (kinds[sw] == "close").all()
    assert (kinds[~sw] == "same").all()
    g = gf.goal_counts(st, np.ones(len(st), bool))
    assert g["share_before_several_goals"] == 0 and np.isclose(g["share_after_no_goals"], 2 / 8)
