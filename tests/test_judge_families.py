import numpy as np
import pandas as pd

from markov_lean import judge_families as jf


def _toy():
    golds = np.array(["11", "11", "20", "20", "54", "40", "40", "15"], dtype=object)
    preds = pd.DataFrame({
        "claude-haiku-5-5": ["11", "11", "20", "11", "54", "54", "40", "15"],
        "claude-sonnet-5-5": ["11", "11", "20", "11", "54", "54", "40", "12"],
        "nim/z-ai/glm-5.3-flash": ["11", "05", "20", "11", "54", "54", "26", "15"],
        "nim/minimaxai/minimax-m3.1-flash": ["11", "11", "20", "20", "54", "54", "40", "15"],
    }, index=[f"p{i}" for i in range(8)])
    return golds, preds


def test_per_area_rates():
    golds, preds = _toy()
    W = jf.boot_weights(len(golds), 50, 0)
    pa = jf.per_area(golds, preds, W).set_index(["judge", "area"])
    r = pa.loc[("claude-haiku-5-5", "40")]
    assert r.n_gold == 2 and r.tpr == 0.5
    # one of the six problems outside 54 is given 54 by Haiku
    assert abs(pa.loc[("claude-haiku-5-5", "54")].fpr - 1 / 7) < 1e-12
    assert abs(pa.loc[("claude-haiku-5-5", "11")].over - 1 / 8) < 1e-12


def test_error_overlap_and_kinds():
    golds, preds = _toy()
    W = jf.boot_weights(len(golds), 50, 0)
    ov = jf.error_overlap(golds, preds, W)
    assert ov["n_items"] == 8 and ov["errors_total"] == 2 + 3 + 4 + 1
    assert abs(sum(ov["n_wrong_observed"]) - 1) < 1e-12 and abs(sum(ov["n_wrong_independent"]) - 1) < 1e-12
    kinds, contested = jf.error_kinds(golds, preds)
    # problem p5 (gold 40): all four judges say 54
    assert {"id": "p5", "gold": "40", "majority": "54", "votes": 4} in contested
    k = kinds.set_index("short")
    assert k.loc["GLM", "private"] >= 2     # p1 and p6 are GLM's alone


def test_corruption_matrix_rows_sum_to_one():
    cm = pd.DataFrame([[8, 2], [1, 9]], index=["11", "20"], columns=["11", "20"])
    T, eps, have = jf.corruption_matrix(cm, ["11", "20", "54"])
    assert np.allclose(T.sum(1), 1)
    assert have.tolist() == [True, True, False]
    assert abs(eps - 0.15) < 1e-12 and abs(T[2, 2] - 0.85) < 1e-12


def test_judge_meta_for_new_models():
    assert jf.family("nim/moonshotai/kimi-k3.1-pro") == "Kimi"
    assert jf.family("nim/meta/llama-3.3-70b-instruct") == "Llama"
    assert jf.family("nim/deepseek-ai/deepseek-v4") == "DeepSeek"
    assert jf.family("claude-sonnet-5-5") == "Claude"


def test_fleiss_binary_perfect_agreement():
    E = np.array([[1, 1, 1], [0, 0, 0], [1, 1, 1], [0, 0, 0]], float)
    assert abs(jf.fleiss_binary(E) - 1) < 1e-12
