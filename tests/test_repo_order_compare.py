"""Synthetic checks of markov_lean.repo_order_compare (no data files, no API)."""

import numpy as np
import pandas as pd

from markov_lean import repo_order_compare as roc


def test_author_rank_puts_have_body_right_after_have():
    # trace order: 0 root, 1 `have` (creates a hypothesis), 2 continues the main goal, 3 the `have` body
    # (linked through the hypothesis to step 1), 4 continues the body; author order: 0, 1, 3, 4, 2
    T = pd.DataFrame({"proof_id": ["a"] * 5 + ["b"] * 2,
                      "step": [0, 1, 2, 3, 4, 0, 1],
                      "parent": [-1, 0, 1, 1, 3, -1, 5],          # global row of the parent
                      "rule": ["none", "exact", "exact", "hypothesis", "exact", "none", "exact"]})
    r = roc.author_rank(T)
    assert list(r[:5]) == [0, 1, 4, 2, 3]
    assert list(r[5:]) == [0, 1]


def test_author_rank_hangs_unlinked_steps_under_trace_predecessor():
    T = pd.DataFrame({"proof_id": ["a"] * 3, "step": [0, 1, 2], "parent": [-1, -1, 0],
                      "rule": ["none", "none", "exact"]})
    # step 1 is unlinked and hangs under step 0; step 2 is a child of 0 placed after step 1 (trace order)
    assert list(roc.author_rank(T)) == [0, 1, 2]


def test_ratio_and_contrast_bootstrap():
    A = np.array([1.0, 2.0, 0.0, 1.0])
    F = np.array([2.0, 2.0, 1.0, 1.0])
    W = roc.boot(4, 300, 0)
    s = roc.summarise(A, F, W)
    assert np.isclose(s["rho"], 4 / 6)
    assert s["ci"][0] <= s["rho"] <= s["ci"][1]
    c = roc.contrast(s["_boot"], s["rho"], s["_boot"], s["rho"])
    assert np.isclose(c["ratio"], 1) and c["ratio_ci"] == [1.0, 1.0]
    assert c["difference_ci"] == [0.0, 0.0]


def test_idiom_merge_before_and_after_consensus():
    lab = pd.DataFrame({"proof_id": ["a"] * 4, "step": [0, 0, 1, 1],
                        "judge": ["claude-haiku-5-5", "claude-sonnet-5-5"] * 2,
                        "msc": ["26", "54", "13", "11"]})
    m = roc.merge_codes(lab)
    assert m["msc"].iloc[0] == m["msc"].iloc[1]          # 26 and 54 fall in one group
    assert m["msc"].iloc[3] == "11"                      # other codes unchanged
    st = pd.DataFrame({"consensus": ["28", "", "16", "05"]})
    out = roc.merge_consensus(st)["consensus"].tolist()
    assert out[1] == "" and out[3] == "05" and out[0] != "28" and out[2] != "16"
