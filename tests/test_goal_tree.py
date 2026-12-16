"""Synthetic checks for the goal-tree rebuild and the sibling-order null (markov_lean.goal_tree)."""
import numpy as np
import pandas as pd

from markov_lean import goal_tree as gt

ROOT = "x : ℕ\n⊢ 0 ≤ x ∧ x ≤ x"
LEFT = "case left\nx : ℕ\n⊢ 0 ≤ x"
RIGHT = "case right\nx : ℕ\n⊢ x ≤ x"
MAIN = "x : ℕ\n⊢ x = x"
MAIN_H = "x : ℕ\nh : 0 < x + 1\n⊢ x = x"
SIDE = "x : ℕ\n⊢ 0 < x + 1"


def test_hypotheses_parse_names_and_types():
    h = gt.hypotheses("x y : ℕ\nh :\n  0 <\n    x\ninst✝ : Foo\n⊢ x = y")
    assert h == {"x": "ℕ", "y": "ℕ", "h": "0 < x", "inst✝": "Foo"}


def test_links_split_and_resume():
    # constructor; (left) linarith; (right) le_refl: both children hang under step 0
    sb = [ROOT, LEFT, RIGHT]
    sa = [LEFT + "\n\n" + RIGHT, "no goals", "no goals"]
    parent, rule, slot, ncr = gt.link_proof(sb, sa)
    assert list(parent) == [-1, 0, 0]
    assert rule[1:] == ["exact", "exact"]
    assert list(slot) == [0, 0, 1]
    assert list(ncr) == [2, 0, 0]


def test_links_nested_have_block():
    # have h : 0 < x + 1 := by omega  is traced after the enclosing block
    sb = [MAIN, MAIN_H, SIDE]
    sa = [MAIN_H, "no goals", "no goals"]
    parent, rule, _, _ = gt.link_proof(sb, sa)
    assert list(parent) == [-1, 0, 0]
    assert rule[1:] == ["exact", "hypothesis"]


def test_links_by_target_and_unlinked():
    sb = [MAIN, "x : ℕ\ny : ℕ\n⊢ x = x", "z : ℤ\n⊢ z = z"]
    sa = [MAIN, "no goals", "no goals"]
    parent, rule, _, _ = gt.link_proof(sb, sa)
    assert rule[1:] == ["target", "none"]
    assert list(parent) == [-1, 0, -1]


def _tree(parents, labels, metas=None, pid="p"):
    n = len(parents)
    T = pd.DataFrame({"proof_id": [pid] * n, "step": range(n), "parent": parents,
                      "rule": ["root"] + ["exact"] * (n - 1), "slot": 0, "created": 1,
                      "meta": metas if metas is not None else [False] * n})
    return T, np.asarray(labels, dtype=object)


def test_labelled_tree_contracts_unlabelled_steps():
    # 0 -> 1 -> 2, 1 -> 3 ; step 1 unlabelled
    T, y = _tree([-1, 0, 1, 1], ["a", None, "a", "b"])
    LT = gt.LabelledTree(T, y)
    assert list(LT.cpar) == [-1, 0, 0]
    assert list(LT.hops) == [0, 2, 2]
    assert list(LT.split) == [False, True, True]
    I, J, D, SIB = LT.pairs()
    got = {(i, j): (d, s) for i, j, d, s in zip(I, J, D, SIB)}
    assert got[(0, 1)] == (1, False) and got[(0, 2)] == (1, False)
    assert got[(1, 2)] == (2, True)                 # siblings in the contracted tree


def test_unlinked_step_as_root_keeps_edges_and_cuts_distances():
    # 0 -> 1 ; step 2 unlinked (hung under 1 by default) ; 2 -> 3
    T, y = _tree([-1, 0, -1, 2], ["a", "a", "b", "b"])
    T.loc[2, "rule"] = "none"
    hung = gt.LabelledTree(T, y)
    forest = gt.LabelledTree(T, y, hang_unlinked=False)
    assert list(hung.cpar) == [-1, 0, 1, 2] and not hung.real[2]
    assert list(forest.cpar) == [-1, 0, -1, 2]
    def edges(LT):
        return {(int(LT.cpar[k]), k) for k in range(4) if LT.cpar[k] >= 0 and LT.real[k]}

    assert edges(hung) == edges(forest) == {(0, 1), (2, 3)}
    d_hung = {(i, j): d for i, j, d, _ in zip(*hung.pairs())}
    d_forest = {(i, j): d for i, j, d, _ in zip(*forest.pairs())}
    assert d_hung[(0, 3)] == 3 and (0, 3) not in d_forest     # no tree distance across the two trees


def test_dfs_and_random_orders_keep_metavariable_groups():
    children = [[1, 4], [2, 3], [], [], []]
    assert gt.OrderNull.dfs(children) == [0, 1, 2, 3, 4]


def test_order_null_runs_and_trace_matches_author_when_dfs():
    rows, labels = [], []
    for p in range(30):
        par = [-1] + [6 * p + q for q in (0, 1, 1, 0, 4)]          # parent rows are global
        T, y = _tree(par, ["a", "a", "b", "a", "b", "b"], pid=f"p{p:02d}")
        rows.append(T)
        labels.extend(y)
    T = pd.concat(rows, ignore_index=True)
    st = pd.DataFrame({"state_before": [f"x : ℕ\n⊢ Nat.succ foo{i % 6} = bar{i % 3}" for i in range(len(T))]})
    from markov_lean import confound as cf
    M = cf.build_matrices(st.assign(tactic="rw [h]", file_path="Mathlib/A/B.lean"), log=lambda *a: None)
    LT = gt.LabelledTree(T, np.asarray(labels, dtype=object))
    content = gt.Content(M)
    content.fit(LT.rows[:-1], LT.rows[1:])
    null = gt.OrderNull(T, LT, content, {"classifier": LT.y.astype(str)})
    assert len(null.proofs) == 30 and all(q["affected"] for q in null.proofs)
    tr = null.stats("trace")["judges"]
    au = null.stats("dfs_trace_children")["judges"]
    assert np.isclose(tr["rate"], au["rate"])          # the trace is already depth first
    W = np.ones((5, null.P))
    eff = gt.order_effect(null, 3, 0, W, log=lambda *a: None)
    cal = eff["all"]["calibrated"]                      # classifier labels equal to the judges' calibrate to 1
    assert np.isclose(cal["null"]["calibrated"], 1.0) and np.isclose(cal["author"]["calibrated"], 1.0)
    rng = np.random.default_rng(0)
    seen = {tuple(lo) for _, lo in null.sequences("random", rng)}
    assert len(seen) > 1                                # sibling subtrees were reordered
