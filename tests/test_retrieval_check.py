import numpy as np
import pandas as pd
import pytest

from markov_lean.retrieval_check import (
    BM25, Scorer, area_mask, expected_hits, file_fold, is_infrastructure, popularity_prior, row_normalise,
    step_recall, tokenize)


def test_tokenize_splits_names_and_keeps_symbols():
    toks = tokenize("inst✝¹ : Finset.sum_comm\n⊢ ∑ i ∈ s, f i ≤ x")
    assert "finset.sum_comm" in toks and "finset" in toks and "sum" in toks and "comm" in toks
    assert "∑" in toks and "≤" in toks and "⊢" in toks
    assert "inst" in toks and not any("✝" in t for t in toks)
    assert tokenize(None) == []


def test_expected_hits_counts_only_allowed_and_breaks_ties_evenly():
    rows = np.array([[5.0, 4.0, 3.0, 3.0, 3.0, 1.0]])
    # target is column 2, tied with columns 3 and 4; two candidates score higher
    p = expected_hits(rows, np.array([2]), None, [1, 2, 3, 4, 5, 6])
    assert np.allclose(p[0], [0, 0, 1 / 3, 2 / 3, 1, 1])
    # a filter that removes the two higher candidates and one tie
    allowed = np.array([[False, False, True, True, False, True]])
    p = expected_hits(rows, np.array([2]), allowed, [1, 2])
    assert np.allclose(p[0], [0.5, 1.0])
    # a disallowed target is never found
    allowed = np.array([[True, True, False, True, True, True]])
    assert np.allclose(expected_hits(rows, np.array([2]), allowed, [1, 6])[0], [0, 0])


def test_expected_hits_ignores_excluded_candidates():
    rows = np.array([[np.inf * -1, 2.0, 1.0]])
    assert np.allclose(expected_hits(rows, np.array([2]), None, [1, 2]), [[0, 1]])


def test_step_recall_averages_targets_within_steps():
    hits = np.array([[1.0, 1.0], [0.0, 1.0], [1.0, 0.0]])
    r = step_recall(hits, np.array([0, 0, 2]), 3)
    assert np.allclose(r[0], [0.5, 1.0]) and np.isnan(r[1]).all() and np.allclose(r[2], [1.0, 0.0])
    assert step_recall(np.array([1.0, 0.0]), np.array([0, 1]), 2).shape == (2, 1)


def test_area_mask_and_whitelist_logic():
    doc_area = np.array([3, 5, -1, 5])
    m = area_mask(doc_area, np.array([[5], [-1]]))
    assert m.tolist() == [[False, True, False, True], [False, False, False, False]]
    m3 = area_mask(doc_area, np.array([[3, 5, -1]]))
    assert m3.tolist() == [[True, True, False, True]]
    # infrastructure: no area, glue folder, cast names, basic identities; not an ordinary lemma
    assert is_infrastructure("Foo.bar", None, None)
    assert is_infrastructure("mul_pos", None, "06")
    assert is_infrastructure("Nat.cast_add", "11", "11")
    assert is_infrastructure("Real.coe_toNNReal", "26", "26")
    assert is_infrastructure("Finset.mul_comm", "05", "05")
    assert not is_infrastructure("Finset.sum_comm", "05", "05")
    assert not is_infrastructure("MeasureTheory.integral_add", "28", "28")


def test_bm25_ranks_the_matching_document_first():
    docs = ["Finset.sum_comm\n⊢ ∑ x ∈ s, ∑ y ∈ t, f x y = ∑ y ∈ t, ∑ x ∈ s, f x y",
            "Real.exp_pos\n⊢ 0 < Real.exp x",
            "MeasureTheory.integral_add\n⊢ ∫ a, f a + g a ∂μ = ∫ a, f a ∂μ + ∫ a, g a ∂μ"]
    bm = BM25().fit(docs)
    S = bm.scores(bm.query_matrix(["⊢ 0 < Real.exp (x + 1)", "⊢ ∫ a, f a + g a ∂μ = 0"]))
    assert S.shape == (2, 3)
    assert S[0].argmax() == 1 and S[1].argmax() == 2


def test_row_normalise_and_popularity_prior():
    S = np.array([[-np.inf, 2.0, 1.0], [0.0, 0.0, 0.0]])
    n = row_normalise(S)
    assert np.allclose(n[0, 1:], [1.0, 0.5]) and np.isneginf(n[0, 0]) and np.allclose(n[1], 0)
    pop = np.array([[0, 10, 0], [5, 0, 1]], float)
    pr = popularity_prior(pop)
    # fold 0 sees only fold 1's citations and vice versa
    assert pr[0].argmax() == 0 and pr[1].argmax() == 1 and pr.max() == pytest.approx(1.0)


def test_scorer_conditions():
    corpus = pd.DataFrame({"area": [3, 5, -1, 5], "infra": [False, False, True, False]})
    ev = pd.DataFrame({"goal": [5], "file_area": [3], "fold": [0], "pred_cur": [np.array([3, -1, -1])],
                       "pred_next": [np.array([3, 5, -1])]})
    S = np.array([[4.0, 3.0, 2.0, 1.0]], np.float32)
    sc = Scorer(S, ev, corpus, np.zeros((5, 4), np.float32))
    assert sc.condition("bm25", "none")[1] is None
    assert sc.condition("bm25", "area")[1].tolist() == [[False, True, False, True]]
    assert sc.condition("bm25", "area_wl")[1].tolist() == [[False, True, True, True]]
    assert sc.condition("bm25", "file")[1].tolist() == [[True, False, False, False]]
    assert sc.condition("bm25", "pred3_wl")[1].tolist() == [[True, False, True, False]]
    b, a = sc.condition("bm25", "boost_area", beta=1.0)
    assert a is None and np.allclose(b, [[1.0, 1.75, 0.5, 1.25]])
    # the boost lifts the in-area document above the top one
    assert expected_hits(b, np.array([1]), None, [1])[0, 0] == 1.0


def test_file_fold_is_stable_and_in_range():
    assert file_fold("Mathlib/Topology/Bases.lean") == file_fold("Mathlib/Topology/Bases.lean")
    assert {file_fold(f"f{i}") for i in range(200)} == set(range(5))


def test_load_corpus_places_premises_and_whitelist(tmp_path):
    pytest.importorskip("deeptime")  # premise_areas imports the MSM stack
    from markov_lean.premise_areas import AreaMap
    from markov_lean.retrieval_check import load_corpus

    rows = []
    for thm, f in (("Finset.sum_comm", "Mathlib/Algebra/BigOperators/Basic.lean"),
                   ("Nat.cast_add", "Mathlib/Data/Nat/Cast/Basic.lean"),
                   ("Set.mem_union", "Mathlib/Data/Set/Basic.lean"),
                   ("Option.some_ne_none", "Mathlib/Data/Option/Basic.lean"),
                   ("Twice", "Mathlib/A.lean"), ("Twice", "Mathlib/B.lean")):
        for step in (0, 1):
            rows.append(dict(proof_id=f"leandojo:{thm}:{f}", step=step, theorem=thm, file_path=f,
                             state_before=f"goal {step} of {thm}"))
    p = tmp_path / "t.parquet"
    pd.DataFrame(rows).to_parquet(p)
    c = load_corpus([p], AreaMap.load()).set_index("name")
    assert "Twice" not in c.index  # defined in two files: left out, as in the name index
    assert c.loc["Finset.sum_comm", "text"].startswith("Finset.sum_comm\ngoal 0")
    assert not c.loc["Finset.sum_comm", "infra"]
    assert c.loc["Nat.cast_add", "infra"]  # cast name
    assert c.loc["Set.mem_union", "infra"] and c.loc["Set.mem_union", "area"] >= 0  # glue folder keeps its code
    assert c.loc["Option.some_ne_none", "infra"] and c.loc["Option.some_ne_none", "area"] == -1  # null folder
