"""Fast checks of markov_lean.retrieval_recall on a tiny hand-made corpus (no cache, no API call)."""
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("scipy")

from markov_lean import retrieval_check as rc  # noqa: E402
from markov_lean import retrieval_recall as R  # noqa: E402


def test_log_tables_are_log_distributions_and_random_keeps_row_values():
    N = np.array([[8, 1, 1], [0, 5, 5], [2, 2, 6]], float)
    t = R.log_tables(N, seeds=(0, 1))
    for k in ("transition", "destination", "random0", "random1"):
        assert np.allclose(np.exp(t[k]).sum(1), 1)
    for a in range(3):
        assert np.allclose(np.sort(t["random0"][a]), np.sort(t["transition"][a]))
    assert np.allclose(t["destination"][0], t["destination"][2])


def _toy():
    corpus = pd.DataFrame({"name": ["Nat.add_comm", "Real.sin_le", "Finset.sum_comm", "Nat.mul_comm", "foo_bar"],
                           "file": ["a", "b", "c", "a", "d"],
                           "text": ["Nat.add_comm a + b = b + a", "Real.sin_le sin x ≤ 1", "Finset.sum_comm ∑ ∑",
                                    "Nat.mul_comm a * b = b * a", "foo_bar baz"],
                           "infra": [False] * 5, "area": [0, 1, 2, 0, -1], "fold": [0] * 5})
    ev = pd.DataFrame({"proof_id": ["p1", "p1", "p2"], "step": [0, 1, 0], "fold": [1, 1, 2], "goal": [0, 1, 0],
                       "move": [1, 2, 0], "self_ix": [-1, -1, -1],
                       "text": ["a + b = b + a", "sin x ≤ 1", "a * b = b * a"]})
    tg = pd.DataFrame({"row": [0, 1, 2], "doc": [0, 1, 3]})
    return corpus, ev, tg


def test_batch_scores_filter_and_no_area_prior():
    corpus, ev, tg = _toy()
    bm = rc.BM25().fit(corpus["text"].tolist())
    K = 3
    N = np.array([[9, 1, 0], [1, 9, 0], [0, 0, 1]], float)
    tables = {f: R.log_tables(N, seeds=(0,)) for f in range(rc.FOLDS)}
    prior = np.zeros((rc.FOLDS, len(corpus)), np.float32)
    b = R.Batch(rc.score_batch(bm, ev, 0, 3), ev, corpus, prior, 0.0, tables)
    ps = b.prior_scores("transition")
    assert ps.shape == (3, 5)
    assert np.allclose(ps[:, 4], np.log(1 / K))           # candidate without an area
    assert ps[0, 0] > ps[0, 1]                              # stay more likely than a switch from area 0
    _, allowed = b.scores("bm25", "area_filter")
    assert allowed[0].tolist() == [True, False, False, True, False]
    s0, _ = b.scores("bm25", "transition", 0.0)
    assert np.allclose(s0, b.Sn)


def test_run_split_and_boot_table():
    corpus, ev, tg = _toy()
    bm = rc.BM25().fit(corpus["text"].tolist())
    N = np.array([[9, 1, 0], [1, 9, 0], [0, 0, 1]], float)
    tables = {f: R.log_tables(N, seeds=(0,)) for f in range(rc.FOLDS)}
    prior = np.zeros((rc.FOLDS, len(corpus)), np.float32)
    combos = [("bm25", "base", 0.0), ("bm25", "area_filter", 0.0), ("bm25", "transition", 0.1)]
    M = R.run_split(bm, ev, tg, corpus, prior, 0.0, tables, combos, batch=2, say=lambda m: None)
    assert M.shape == (3, 12)
    assert (M[:, [0, 1, 2]] <= 1 + 1e-6).all() and (M[:, 3] > 0).all()
    # with only five candidates every cited premise is in the top 10
    assert np.allclose(M[:, 0], 1)
    rec, dif = R.boot_table(ev, M, combos, n_boot=20, seed=0)
    assert set(rec["condition"]) == {"base", "area_filter", "transition"}
    assert set(dif["condition"]) == {"area_filter", "transition"}
    assert set(rec["steps"]) == {"all", "stay", "switch"}


def test_per_step_takes_mean_recall_and_best_reciprocal_rank():
    T = np.array([[1, 1, 1, 0.5], [0, 0, 1, 0.1], [1, 1, 1, 1.0]], np.float32)
    out = R.per_step(T, np.array([0, 0, 1]), 2)
    assert out[0, 0] == pytest.approx(0.5) and out[0, 3] == pytest.approx(0.5)
    assert out[1, 3] == pytest.approx(1.0)
