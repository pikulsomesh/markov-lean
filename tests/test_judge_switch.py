"""Tests for judge_switch on small synthetic labels (no data files, no API)."""
import numpy as np
import pandas as pd

from markov_lean import judge_switch as J

H, S = J.HAIKU, J.SONNET


def _labels(seqs: dict[str, tuple[list[str], list[str]]], judges=(H, S)) -> pd.DataFrame:
    rows = []
    for pid, (a, b) in seqs.items():
        for j, codes in zip(judges, (a, b)):
            for i, c in enumerate(codes):
                rows.append(dict(proof_id=pid, step=i, judge=j, msc=c, confidence=0.6))
    return pd.DataFrame(rows)


def test_moves_kinds_and_gaps():
    lab = _labels({"p": (["26", "26", "28", "28", "26", "54"], ["26", "28", "28", "28", "26", "54"])})
    w = J.wide_labels(lab)
    assert list(w["agree"]) == [True, False, True, True, True, True]
    m = J.moves(w)
    # consensus sequence 26 (0), 28 (2), 28 (3), 26 (4), 54 (5)
    assert list(m["kind"]) == ["detour", "stay", "lasting", "lasting"]
    assert list(m["gap"]) == [1, 0, 0, 0]
    assert bool(m["immediate_return"].iloc[0]) is False


def test_pair_confusability_symmetric():
    lab = _labels({"p": (["26", "28", "26", "28"], ["28", "26", "26", "28"]),
                   "q": (["11", "11", "12", "12"], ["11", "11", "12", "12"])})
    w = J.wide_labels(lab)
    m = J.moves(w)
    t = J.pair_table(w, m, ["11", "12", "26", "28"])
    r = t[(t.a == "26") & (t.b == "28")].iloc[0]
    # 2 disagreements (26/28 and 28/26); union of steps labelled 26 or 28 by either judge = 4
    assert r.disagreements == 2 and r.union_steps == 4 and np.isclose(r.confusability, 0.5)
    r2 = t[(t.a == "11") & (t.b == "12")].iloc[0]
    assert r2.switches == 1 and r2.lasting == 1 and r2.disagreements == 0


def test_third_judge_replication_and_run():
    rng = np.random.default_rng(0)
    seqs = {}
    for k in range(40):
        a = ["26"] * 5 + ["28"] * 5 if k % 2 else ["11"] * 10
        b = list(a)
        if k % 3 == 0:
            b[2] = "12" if b[2] == "11" else "54"
        seqs[f"p{k}"] = (a, b)
    lab = _labels(seqs)
    third = []
    for pid, (a, _) in seqs.items():
        for i, c in enumerate(a):
            third.append(dict(proof_id=pid, step=i, judge="nim/z-ai/glm-5.3-flash", msc=c, confidence=0.9))
    third = pd.DataFrame(third)
    res = J.run(lab, third, n_boot=50, min_pair_steps=10, min_area_steps=10)
    T = res["summary"]["third"]
    sw = res["third"][(res["third"].judge == "all third judges") & (res["third"].kind == "switch")].iloc[0]
    assert sw.t_both == 1.0 and np.isclose(T["replication_bound"]["point"], 1.0)
    assert T["proof_level"][0]["claude_given_third"] == 1.0
    assert res["summary"]["positions"]["gap"]["switch"]["share_with_disagreement_gap"] == 0.0
    md = J.render({**res["summary"], "command": "x", "seconds": 0.0}, res["pairs"], res["dmat"], res["gacc"],
                  res["gcells"], res["third"], res["pos"], res["areas"])
    assert "Bottom line" in md
    del rng
