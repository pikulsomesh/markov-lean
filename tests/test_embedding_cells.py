"""embedding_cells: dense cosine distances, each text encoded once, and the patched matrices."""
import numpy as np
import pandas as pd

from markov_lean import embedding_cells as ec


def test_dense_cosine_matches_definition():
    X = np.array([[1.0, 0.0], [0.0, 1.0], [0.6, 0.8]], dtype=np.float32)
    d = ec.row_cosine_distance(X, np.array([0, 0, 2]), np.array([0, 1, 1]))
    assert np.allclose(d, [0.0, 1.0, 0.2], atol=1e-6)


def test_embedder_encodes_each_text_once_and_normalises():
    calls = []

    def enc(xs):
        calls.append(list(xs))
        return [[len(x), 1.0] for x in xs]

    e = ec.Embedder(enc)
    R = e.rows(["ab", "c", "ab"])
    assert calls == [["ab", "c"]]
    assert np.allclose(np.linalg.norm(R, axis=1), 1.0)
    assert np.allclose(R[0], R[2])
    e.rows(["c"])
    assert len(calls) == 1


def test_build_replaces_tfidf_with_embeddings(monkeypatch):
    def fake_build(steps, log=print):
        return {"Xf": "tfidf", "Xt": "tfidf", "B": None}

    monkeypatch.setattr(ec, "_ORIG_BUILD", fake_build)
    e = ec.Embedder(lambda xs: [[float(len(x)), 1.0] for x in xs])
    steps = pd.DataFrame({"state_before": ["x : R\n⊢ x = x", "⊢ 0 < 2"]})
    M = ec.embedding_build(e)(steps)
    assert M["Xf"].shape == (2, 2) and M["Xt"].shape == (2, 2)
    assert set(e.cache) == {"x : R\n⊢ x = x", "⊢ 0 < 2", " x = x", " 0 < 2"}
