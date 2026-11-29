import numpy as np
import pandas as pd
import pytest

from markov_lean import step_embed as se


def _toy(n_files=6, proofs_per_file=3, steps=8, seed=0):
    """Two areas with disjoint vocabularies; files 0-2 are area 28, files 3-5 area 11."""
    rng = np.random.default_rng(seed)
    vocab = {"28": ["MeasureTheory.integral", "μ", "ae", "Measurable", "volume", "∫"],
             "11": ["Nat.Prime", "ZMod", "Int.emod", "padicValNat", "Nat.gcd", "∣"]}
    rows = []
    for f in range(n_files):
        area = "28" if f < n_files // 2 else "11"
        for p in range(proofs_per_file):
            for s in range(steps):
                words = rng.choice(vocab[area], size=4)
                rows.append({"proof_id": f"f{f}p{p}", "step": s, "file_path": f"Mathlib/X{f}/A{f}.lean",
                             "area": area, "tactic": f"simp [{words[0]}]",
                             "state_before": "h : " + " ".join(words) + " ⊢ " + " ".join(words[::-1]),
                             "premise": area if s % 2 else None, "sub": f"X{f}/A{f}"})
    return pd.DataFrame(rows)


def test_tokens_and_target():
    assert se.lean_tokens("rw [Nat.add_comm] at h ⊢") == ["rw", "Nat.add_comm", "Nat", "add_comm", "at", "h", "⊢"]
    assert se.goal_target("x : ℕ\nh : 0 < x\n⊢ x ≠ 0\n\ny : ℕ\n⊢ y = y") == "x ≠ 0"
    assert se.goal_target("no goals") == "no goals"
    tok = se.syntax_tokens({"rw", "at"})
    assert tok("rw [Nat.add_comm] at h") == ["rw", "ID", "at", "ID"]


def test_other_file_neighbours_skip_self_and_same_file():
    idx = np.array([[0, 1, 2, 3], [1, 0, 3, 2], [2, 3, 0, 1], [3, 2, 1, 0]])
    files = np.array(["a", "a", "b", "b"])
    nbr = se.other_file_neighbours(idx, files, k=3)
    assert nbr[0].tolist() == [2, 3, -1]
    assert nbr[3].tolist() == [1, 0, -1]


def test_purity_beats_shuffle_on_separable_toy():
    df = _toy()
    Z = se.lsa_embed(df.state_before.tolist(), dim=8)
    idx, _ = se.neighbours(Z, pool=40)
    nbr = se.other_file_neighbours(idx, df.file_path.to_numpy())
    r = se.purity_test(nbr, df.area.to_numpy(dtype=object), np.random.default_rng(0), n_shuffle=5)
    assert r["purity"] > 0.9 and r["shuffle"] < 0.65 and r["lift"] > 1.4
    # premise labels with gaps: unlabelled rows and neighbours are skipped, not counted as misses
    p = se.purity_test(nbr, df.premise.to_numpy(dtype=object), np.random.default_rng(0), n_shuffle=3)
    assert p["purity"] > 0.9
    sub = se.subfield_purity(nbr, df.area.to_numpy(dtype=object), df["sub"].to_numpy(dtype=object), ["28"])
    assert sub["28"]["n_steps"] == 72 and 0 <= sub["28"]["purity"] <= 1 and sub["28"]["chance"] == pytest.approx(1 / 3)


def test_step_moves_and_pick():
    df = _toy()
    Z = se.lsa_embed(df.state_before.tolist(), dim=8)
    m = se.step_moves(Z, df, np.random.default_rng(0))
    assert set(m) >= {"consecutive", "random_pair"} and np.isnan(m["switch"])  # labels never switch in the toy
    df.loc[df.proof_id == "f1p0", "premise"] = ["05", "11", "28", "11", "13", "26", "15", "54"]
    assert se.pick_cross_area_proof(df) == "f1p0"


def test_proof_edge_knn_adds_predecessor_and_successor():
    df = pd.DataFrame({"proof_id": ["a"] * 3 + ["b"] * 3, "step": [0, 1, 2] * 2})
    idx = np.array([[0, 3, 4, 5], [1, 3, 4, 5], [2, 3, 4, 5], [3, 0, 1, 2], [4, 0, 1, 2], [5, 0, 1, 2]])
    dist = np.tile([0.0, 0.5, 0.6, 0.7], (6, 1))
    ki, kd = se.proof_edge_knn(idx, dist, df, k=4)
    assert {0, 2} <= set(ki[1].tolist())
    assert 1 in ki[0].tolist() and 4 in ki[5].tolist()
    assert (np.diff(kd, axis=1) >= 0).all()


def test_figures_draw_from_given_layouts():
    pytest.importorskip("matplotlib")
    pytest.importorskip("seaborn")
    df = _toy()
    rng = np.random.default_rng(0)
    maps = {k: rng.normal(size=(len(df), 2)) for k in ("plain", "proof_edges", "supervised")}
    df.loc[df.proof_id == "f0p0", "premise"] = "28"
    fig = se.draw_maps(maps, df, "f0p0")
    assert len(fig.axes) == 4  # three layouts and the zoom on the proof
    assert len(se.draw_maps(maps, df, None).axes) == 3
    fig2 = se.draw_subfields(maps["plain"], df, ["28", "11"])
    assert len(fig2.axes) == 2


def test_layouts_need_umap():
    pytest.importorskip("umap")
    df = _toy()
    Z = se.lsa_embed(df.state_before.tolist(), dim=8)
    L = se.layouts(Z, df, k=10)
    assert set(L) == {"plain", "proof_edges", "supervised"} and all(v.shape == (len(df), 2) for v in L.values())
