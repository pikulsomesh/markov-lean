"""Synthetic checks for the goal-tree edge types, the relabel null and the linearisations (markov_lean.tree_edges)."""
import json

import numpy as np
import pandas as pd

from markov_lean import confound as cf
from markov_lean import goal_tree as gt
from markov_lean import tree_edges as te

# 0 -> 1 -> {2, 3}; 2 -> 4; 3 -> 5 (trace order 0..5)
PARENTS = [-1, 0, 1, 1, 2, 3]


def _tree(parents, labels, pid="p", offset=0):
    n = len(parents)
    par = [p + offset if p >= 0 else -1 for p in parents]
    T = pd.DataFrame({"proof_id": [pid] * n, "step": range(n), "parent": par,
                      "rule": ["root"] + ["exact"] * (n - 1), "slot": 0, "created": 1, "meta": [False] * n})
    return T, np.asarray(labels, dtype=object)


def _pairs(parents, labels):
    T, y = _tree(parents, labels)
    LT = gt.LabelledTree(T, y)
    depth, size = te.depth_and_size(LT)
    i, j, d, sib, lag, tr = gt.union_pairs(LT)
    m = te.pair_types(LT, i, j, d, sib, lag, tr, depth)
    return LT, depth, size, i, j, m


def _set(i, j, mask):
    return {(int(a), int(b)) for a, b in zip(i[mask], j[mask])}


def test_depth_and_subtree_size():
    _, depth, size, *_ = _pairs(PARENTS, list("aaabbb"))
    assert list(depth) == [0, 1, 2, 2, 3, 3]
    assert list(size) == [6, 5, 2, 2, 1, 1]


def test_edge_types_partition_the_tree_pairs():
    _, _, _, i, j, m = _pairs(PARENTS, list("aaabbb"))
    assert _set(i, j, m["A"]) == {(0, 1), (2, 4), (3, 5)}
    assert _set(i, j, m["B"]) == {(1, 2), (1, 3)}
    assert _set(i, j, m["C"]) == {(2, 3)}
    assert _set(i, j, m["D"]) == {(0, 2), (0, 3), (0, 4), (0, 5), (1, 4), (1, 5)}
    assert _set(i, j, m["E"]) == {(2, 5), (3, 4), (4, 5)}
    assert _set(i, j, m["F"]) == {(2, 3), (3, 4), (4, 5)}         # trace-adjacent pairs that are not edges
    assert _set(i, j, m["edge"]) == _set(i, j, m["A"] | m["B"])
    assert _set(i, j, m["far"]) == {(0, 4), (0, 5), (2, 5), (3, 4), (4, 5)}
    for a in "ABCDE":
        for b in "ABCDE":
            if a < b:
                assert not (m[a] & m[b]).any()


def test_unlabelled_step_is_contracted():
    # step 1 unlabelled: 2 and 3 hang under 0 through it; the edges skip one step
    LT, depth, _, i, j, m = _pairs(PARENTS, ["a", None, "a", "b", "b", "b"])
    assert list(depth) == [0, 1, 1, 2, 2]
    assert _set(i, j, m["B"]) == {(0, 1), (0, 2)}             # labelled positions 1, 2 are steps 2, 3
    assert _set(i, j, m["C"]) == {(1, 2)}


def test_permute_within_keeps_groups_and_counts():
    rng = np.random.default_rng(0)
    y = np.array([0, 1, 2, 3, 0, 1, 2, 3, 5])
    g = np.array([0, 0, 0, 0, 1, 1, 1, 1, 2])
    seen = set()
    for _ in range(50):
        yp = te.permute_within(y, g, rng)
        for k in range(3):
            assert sorted(yp[g == k]) == sorted(y[g == k])
        seen.add(tuple(yp))
    assert len(seen) > 10
    assert (te.permute_within(y, np.arange(len(y)), rng) == y).all()   # singleton groups never move


def _synthetic(n_proofs=40, seed=1):
    rng = np.random.default_rng(seed)
    rows, labs = [], []
    off = 0
    for p in range(n_proofs):
        par = PARENTS + [4, 6]
        T, _ = _tree(par, [None] * len(par), pid=f"p{p:03d}", offset=off)
        rows.append(T)
        base = rng.choice(["11", "26", "54"])
        y = [base if rng.random() < 0.8 else rng.choice(["11", "26", "54"]) for _ in par]
        labs.extend(y)
        off += len(par)
    T = pd.concat(rows, ignore_index=True)
    n = len(T)
    st = pd.DataFrame({"proof_id": T.proof_id, "step": T.step, "consensus": labs,
                       "state_before": [f"x : ℕ\n⊢ f{i % 7} x = g{(i * 3) % 5} {'y' * (i % 4)}" for i in range(n)],
                       "tactic": ["rw [h]", "simp", "exact h"] * (n // 3) + ["simp"] * (n % 3),
                       "file_path": [f"Mathlib/{'Algebra' if k % 2 else 'Topology'}/A.lean" for k in range(n)]})
    return st, T


def test_matched_parts_equal_goal_tree_ratio():
    st, T = _synthetic()
    LT = gt.LabelledTree(T, st.consensus.to_numpy(object))
    depth, _ = te.depth_and_size(LT)
    i, j, d, sib, lag, tr = gt.union_pairs(LT)
    M = cf.build_matrices(st, log=lambda *a: None)
    content = gt.Content(M).fit(LT.rows[i[tr]], LT.rows[j[tr]])
    cell = content.cells(LT.rows[i], LT.rows[j], own_edges=False)
    proof = LT.pidx[i]
    sw = (LT.y[i] != LT.y[j]).astype(np.int8)
    m = te.pair_types(LT, i, j, d, sib, lag, tr, depth)
    W = np.ones((3, LT.P))
    r = te.stacked_ratio("edges", m["edge"], m["far"], sw, None, cell, proof, LT.P, W)
    ea, fa = np.flatnonzero(m["edge"]), np.flatnonzero(m["far"])
    mt = te.Matched(i[ea], j[ea], i[fa], j[fa], cell[ea], cell[fa], proof[ea], proof[fa], LT.P)
    A, F = mt.parts(LT.y)
    assert np.isclose(A.sum() / F.sum(), r["rho"])
    assert mt.n_matched == r["matched_pairs"]
    # tree edges are disjoint from the reference pairs, so stacking changes nothing
    keep = m["edge"] | m["far"]
    ref = gt.ratio_row("edges", sw[keep], None, m["edge"][keep], m["far"][keep], cell[keep], proof[keep], LT.P, W)
    assert np.isclose(ref["rho"], r["rho"])


def _valid_topological(children, order):
    pos = {x: k for k, x in enumerate(order)}
    return sorted(order) == list(range(len(children))) and all(pos[u] < pos[c] for u, cs in enumerate(children)
                                                                for c in cs)


def test_linearisation_orders():
    children = [[1], [2, 3], [4], [5, 6], [], [], []]
    assert te.Linearisations.bfs(children) == [0, 1, 2, 3, 4, 5, 6]
    assert gt.OrderNull.dfs(children) == [0, 1, 2, 4, 3, 5, 6]
    rng = np.random.default_rng(0)
    seen = set()
    for _ in range(40):
        o = te.Linearisations.topo_random(children, rng)
        assert _valid_topological(children, o)
        seen.add(tuple(o))
    assert len(seen) > 3


def test_linearisations_on_synthetic_trees():
    st, T = _synthetic()
    LT = gt.LabelledTree(T, st.consensus.to_numpy(object))
    M = cf.build_matrices(st, log=lambda *a: None)
    i, j, d, sib, lag, tr = gt.union_pairs(LT)
    content = gt.Content(M).fit(LT.rows[i[tr]], LT.rows[j[tr]])
    L = te.Linearisations(T, LT, content)
    q = L.proofs[0]
    assert q["largest"][1] in ([2, 3], [3, 2])
    assert q["largest"][2] == [4] and q["edge"].sum() == 2 * 7                # 7 edges, symmetric
    s = L.order_stats("trace")
    assert np.isclose(s["E1"].sum() / s["judges"]["N1"].sum(), 3 / 7)       # 3 of 7 trace moves are edges
    b = L.order_stats("bfs")
    assert b["judges"]["N1"].sum() == s["judges"]["N1"].sum()
    W = np.ones((4, L.P))
    eff = te.linearisation_effects(L, 3, 0, W, log=lambda *a: None)
    assert set(eff["orders"]) == {h for h, _ in te.LINEARISATIONS}
    assert np.isclose(eff["orders"]["trace"]["minus_trace"]["value"], 0)


def test_coverage_counts_strata_with_far_pairs():
    # proof 0: adjacent pairs in cells 0 and 1, far pair only in cell 0; proof 1: adjacent only
    adj = np.array([1, 1, 0, 1], bool)
    far = np.array([0, 0, 1, 0], bool)
    cell = np.array([0, 1, 0, 0])
    proof = np.array([0, 0, 0, 1])
    sw = np.array([1, 0, 0, 1], np.int8)
    W = np.ones((2, 2))
    c = te.coverage(adj, far, sw, cell, proof, np.array([5, 2]), np.array(["A", "B", "A", "C"], dtype=object),
                    np.array([0, 4, 0, 1]), np.array([1, 0, 0, 0], bool), 2, W)
    assert c["adjacent_pairs"] == 3 and c["included"] == 1 and c["excluded"] == 2
    assert c["switch_rate_included"] == 1.0 and c["switch_rate_excluded"] == 0.5
    assert c["proofs_without_matched"] == 1
    assert {r["folder"] for r in c["by_folder"]} == {"A", "B", "C"}


def test_analyse_and_write(tmp_path):
    st, T = _synthetic(60)
    S = te.analyse(st, T, st.consensus.to_numpy(object), n_boot=20, n_perm=5, n_topo=2, seed=0,
                   log=lambda *a: None)
    S.update({"command": "python -m markov_lean.tree_edges", "inputs": "synthetic", "seconds": 1.0})
    te.write(S, tmp_path, log=lambda *a: None)
    for f in ("REPORT.md", "summary.json", "edge_types.csv", "strata.csv", "relabel_null.csv", "linearisations.csv",
              "random_topological.csv", "coverage_folders.csv", "coverage_similarity.csv", "tree_edges.pdf",
              "tree_edges.png"):
        assert (tmp_path / f).exists(), f
    J = json.loads((tmp_path / "summary.json").read_text())
    E = {r["type"]: r for r in J["edge_types"]}
    assert np.isclose(E["A+B"]["calibrated"], 1.0)        # classifier labels equal to the judges' calibrate to 1
    nl = J["relabel_null"]["proof"]["tree_edges"]
    assert len(nl["draws"]) == 5
    lin = J["linearisations"]["orders"]
    assert np.isclose(lin["trace"]["calibrated"], 1.0)
    text = (tmp_path / "REPORT.md").read_text().lower()
    for w in ("re" + "view", "re" + "buttal", "significan", "hypothes", "p-value", chr(0x2014)):
        assert w not in text
