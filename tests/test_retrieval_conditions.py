"""The conditions and retrievers of the extended retrieval run (``retrieval_check --reframe``)."""
import numpy as np
import pandas as pd
import pytest

from markov_lean.retrieval_check import (
    LSA, REFRAME_CONDITIONS, REFRAME_RETRIEVERS, ReframeScorer, expected_hits, fill_scores, proof_areas,
    random_areas, rank_stats, rrf, step_max, summarise_reframe)


def _scorer(S, D=None, goal=5, rand_proof=(3, 3), rand_global=(7, 5)):
    corpus = pd.DataFrame({"area": [3, 5, -1, 5, 7], "infra": [False, False, True, False, True]})
    ev = pd.DataFrame({"goal": [goal], "file_area": [3], "fold": [0], "pred_cur": [np.array([3, -1, -1])],
                       "pred_next": [np.array([3, 5, -1])], "rand_proof": [np.array(rand_proof)],
                       "rand_global": [np.array(rand_global)]})
    S = np.asarray(S, np.float32)[None, :]
    D = None if D is None else np.asarray(D, np.float32)[None, :]
    return ReframeScorer(S, ev, corpus, np.zeros((5, 5), np.float32), D)


def test_rank_stats_matches_expected_hits_and_gives_reciprocal_ranks():
    rows = np.array([[5.0, 4.0, 3.0, 3.0, 3.0, 1.0], [5.0, 4.0, 3.0, 3.0, 3.0, 1.0]])
    target = np.array([1, 2])
    p, rr = rank_stats(rows, target, None, [1, 2, 3, 6])
    assert np.allclose(p, expected_hits(rows, target, None, [1, 2, 3, 6]))
    # second place, no tie: 1/2; tied with two others behind two higher ones: mean of 1/3, 1/4, 1/5
    assert rr[0] == pytest.approx(0.5)
    assert rr[1] == pytest.approx((1 / 3 + 1 / 4 + 1 / 5) / 3)
    # a removed target has reciprocal rank 0; removing the higher candidates lifts the other
    allowed = np.array([[True, False, True, True, True, True], [False, False, True, False, False, True]])
    p, rr = rank_stats(rows, target, allowed, [1])
    assert rr[0] == 0 and p[0, 0] == 0
    assert rr[1] == pytest.approx(1.0) and p[1, 0] == pytest.approx(1.0)
    # an excluded candidate (the theorem itself) never counts
    p, rr = rank_stats(np.array([[-np.inf, 2.0, 1.0]]), np.array([2]), None, [1])
    assert rr[0] == pytest.approx(0.5)


def test_step_max_takes_the_best_target_of_each_step():
    m = step_max(np.array([0.2, 0.5, 0.1]), np.array([0, 0, 2]), 3)
    assert m[0, 0] == pytest.approx(0.5) and np.isnan(m[1, 0]) and m[2, 0] == pytest.approx(0.1)


def test_fill_scores_puts_the_area_first_and_keeps_every_premise_reachable():
    b = np.array([[4.0, 3.0, 2.0, 1.0, -np.inf]])
    first = np.array([[False, True, False, True, False]])
    f = fill_scores(b, first)
    order = np.argsort(-f[0])
    assert order[:4].tolist() == [1, 3, 0, 2]  # the area in its own order, then the rest in theirs
    assert np.isneginf(f[0, 4])
    # unlike the hard filter, a premise from another area is still found further down
    assert expected_hits(f, np.array([0]), None, [2, 3]).tolist() == [[0.0, 1.0]]
    assert expected_hits(b, np.array([0]), first, [4]).tolist() == [[0.0]]


def test_scorer_new_conditions():
    sc = _scorer([4.0, 3.0, 2.0, 1.0, 0.5])
    s, a = sc.condition("bm25", "area_fill")
    assert a is None and np.argsort(-s[0])[:2].tolist() == [1, 3]
    s, a = sc.condition("bm25", "area_wl_fill")
    assert a is None and set(np.argsort(-s[0])[:4].tolist()) == {1, 2, 3, 4}
    # other areas: filed in an area that is not the step's, and not on the whitelist
    assert sc.m_cross.tolist() == [[True, False, False, False, False]]
    s, a = sc.condition("bm25", "boost_cross", beta=1.0)
    assert a is None and np.allclose(s, [[2.0, 0.75, 0.5, 0.25, 0.125]])
    # random areas: hard filter and bonus for the area of the given draw
    assert sc.condition("bm25", "area_rand_proof", draw=0)[1].tolist() == [[True, False, False, False, False]]
    assert sc.condition("bm25", "area_rand_global", draw=0)[1].tolist() == [[False, False, False, False, True]]
    assert sc.condition("bm25", "area_rand_global", draw=1)[1].tolist() == [[False, True, False, True, False]]
    s, _ = sc.condition("bm25", "boost_rand_global", beta=1.0, draw=0)
    assert np.allclose(s, [[1.0, 0.75, 0.5, 0.25, 1.125]])
    # the earlier conditions are unchanged
    assert sc.condition("bm25", "area")[1].tolist() == [[False, True, False, True, False]]
    with pytest.raises(ValueError):
        sc.condition("bm25", "nonsense")


def test_scorer_lsa_and_fused_retrievers():
    sc = _scorer([4.0, 3.0, 2.0, 1.0, -np.inf], D=[0.1, 0.2, 0.4, 0.3, -np.inf])
    assert np.allclose(sc.base("lsa", 0.0)[0, :4], [0.1, 0.2, 0.4, 0.3])
    F = sc.base("bm25_lsa_rrf", 0.0)
    assert np.isneginf(F[0, 4])
    assert np.argmax(F[0]) in (1, 2)  # 2nd + 3rd, or 3rd + 1st: equal fused scores
    # a bonus on LSA works on scores divided by the top one, as for BM25
    s, a = sc.condition("lsa", "boost_area", beta=1.0)
    assert a is None and np.allclose(s[0, :4], [0.25, 1.5, 1.0, 1.75])
    s, a = sc.condition("bm25_lsa_rrf", "area")
    assert a.tolist() == [[False, True, False, True, False]]
    for r in REFRAME_RETRIEVERS:
        for c in REFRAME_CONDITIONS:
            sc.condition(r, c, beta=0.1)


def test_rrf_sums_reciprocal_ranks_and_keeps_exclusions():
    A = np.array([[3.0, 2.0, 1.0, -np.inf]])
    B = np.array([[1.0, 2.0, 3.0, 4.0]])
    F = rrf(A, B, k=0)
    assert np.allclose(F[0, :3], [1 + 1 / 4, 1 / 2 + 1 / 3, 1 / 3 + 1 / 2])
    assert np.isneginf(F[0, 3])
    # ties share their mean rank
    T = rrf(np.array([[1.0, 1.0, 0.0]]), k=0)
    assert np.allclose(T, [[1 / 1.5, 1 / 1.5, 1 / 3]])


def test_lsa_ranks_the_matching_document_first():
    docs = ["Finset.sum_comm\n⊢ ∑ x ∈ s, ∑ y ∈ t, f x y = ∑ y ∈ t, ∑ x ∈ s, f x y",
            "Finset.sum_add\n⊢ ∑ x ∈ s, (f x + g x) = ∑ x ∈ s, f x + ∑ x ∈ s, g x",
            "Real.exp_pos\n⊢ 0 < Real.exp x", "Real.exp_add\n⊢ Real.exp (x + y) = Real.exp x * Real.exp y",
            "MeasureTheory.integral_add\n⊢ ∫ a, f a + g a ∂μ = ∫ a, f a ∂μ + ∫ a, g a ∂μ",
            "MeasureTheory.integral_zero\n⊢ ∫ a, 0 ∂μ = 0"]
    lsa = LSA(dims=4, min_df=1).fit(docs)
    assert lsa.Z.shape == (6, 4) and np.allclose(np.linalg.norm(lsa.Z, axis=1), 1, atol=1e-5)
    S = lsa.scores(["⊢ 0 < Real.exp (x + 1)", "⊢ ∫ a, f a ∂μ = 0", "nothing known here"])
    assert S.shape == (3, 6)
    assert S[0].argmax() in (2, 3) and S[1].argmax() in (4, 5)
    assert np.allclose(S[2], 0)  # a query with no known term matches nothing


def test_random_areas_follow_the_proof_and_the_pool():
    judged = pd.DataFrame({"proof_id": ["a"] * 4 + ["b"] * 2 + ["c"],
                           "goal": [1, 1, 2, -1, 7, 7, 9]})
    ev = pd.DataFrame({"proof_id": ["a", "b", "c", "a"], "goal": [1, 7, 9, 2]})
    rp, rg = random_areas(ev, judged, draws=200, seed=3)
    assert set(rp[0]) | set(rp[3]) <= {1, 2} and set(rp[1]) == {7} and set(rp[2]) == {9}
    assert 0.5 < (rp[[0, 3]] == 1).mean() < 0.85  # area 1 has two of the proof's three labels
    assert set(rg.ravel()) == {1, 2, 7, 9}  # the unlabelled step is not in the pool
    rp2, rg2 = random_areas(ev, judged, draws=200, seed=3)
    assert (rp == rp2).all() and (rg == rg2).all()


def test_proof_areas_marks_stay_and_switch(tmp_path):
    lab = pd.DataFrame({"proof_id": ["p"] * 4 + ["q"] * 2, "step": [0, 1, 2, 3, 0, 1], "judge": "consensus",
                        "msc": ["11", "11", "26", "26", "05", "05"], "confidence": 0.9})
    steps = pd.DataFrame({"proof_id": ["p"] * 5 + ["q"] * 2, "step": [0, 1, 2, 3, 4, 0, 1]})
    lab.to_parquet(tmp_path / "l.parquet")
    steps.to_parquet(tmp_path / "s.parquet")
    j = proof_areas(tmp_path / "l.parquet", tmp_path / "s.parquet").set_index(["proof_id", "step"])
    assert j.loc[("p", 0), "move"] == 1 and j.loc[("p", 1), "move"] == 2 and j.loc[("p", 3), "move"] == 0
    assert j.loc[("p", 4), "goal"] == -1 and j.loc[("q", 0), "move"] == 1


def test_summarise_reframe_splits_by_step_and_by_proof():
    pytest.importorskip("deeptime")  # bridge_lemmas imports the MSM stack
    rng = np.random.default_rng(0)
    n = 40
    e = pd.DataFrame({"proof_id": [f"p{i // 4}" for i in range(n)], "move": [1, 2, 1, 0] * 10})
    judged = pd.DataFrame({"proof_id": [f"p{i}" for i in range(10)], "move": [2] * 3 + [1] * 7})
    combos = [(r, c) for r in REFRAME_RETRIEVERS for c in REFRAME_CONDITIONS]
    R = rng.uniform(size=(n, len(combos), 6))
    MRR = rng.uniform(size=(n, len(combos)))
    from markov_lean.retrieval_check import SWEEP_BETAS, SWEEP_CONDITIONS
    sweep = [(c, b) for c in SWEEP_CONDITIONS for b in SWEEP_BETAS]
    out = {"e": e, "combos": combos, "R": R, "MRR": MRR, "sweep": sweep, "RS": rng.uniform(size=(n, len(sweep)))}
    res, table = summarise_reframe(out, judged, n_boot=50, seed=0)
    assert res["subsets"]["proof_transition"] == {"steps": 12, "proofs": 3}
    assert res["subsets"]["switch"]["steps"] == 10
    ci = combos.index(("bm25", "area"))
    assert res["levels"]["bm25"]["area"]["all"]["mrr"]["est"] == pytest.approx(MRR[:, ci].mean())
    d = res["minus_none"]["bm25"]["area"]["stay"]["10"]["est"]
    stay = (e["move"] == 1).to_numpy()
    assert d == pytest.approx((R[stay, ci, 1] - R[stay, combos.index(("bm25", "none")), 1]).mean())
    assert {"level", "minus_none", "minus_boost_rand_proof"} <= set(table["comparison"])
    assert len(res["sweep"]) == len(sweep) * 3
