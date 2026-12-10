"""Tests for ``markov_lean.search_paths`` on a hand-built search tree (no classifier, no Lean)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from markov_lean import search_paths as sp


def _rows(cond: str, pid: int, solved: bool, rows: list[tuple]) -> pd.DataFrame:
    """``rows``: (node_id, parent_id, state_before, tactic ok, child_id, state_after, closes)."""
    out = []
    for i, (n, p, sb, ok, c, sa, cl) in enumerate(rows):
        out.append({"proof_id": pid, "step": i, "theorem": f"t{pid}", "tactic": f"tac{i}", "state_before": sb,
                    "state_after": sa, "node_id": n, "parent_id": p, "child_id": c, "ok": ok, "solved": cl,
                    "lm_logprob": -1.0 - i, "n_tokens": 3})
    return pd.DataFrame(out)


def _write(root, cond, frames, summ):
    d = root / "run" / "minif2f" / cond / "seed0"
    d.mkdir(parents=True)
    pd.concat(frames, ignore_index=True).to_parquet(d / "trace.parquet")
    (d / "summary.jsonl").write_text("".join(json.dumps(s) + "\n" for s in summ))


def _tree(pid: int, solve: bool) -> pd.DataFrame:
    # root 0 -> 1 (target kept: only a hypothesis added) -> 2 (target changed); 0 -> 3 rejected tactic
    rows = [(0, None, "x : N\n⊢ x + 0 = x", True, 1.0, "x : N\nh : x = x\n⊢ x + 0 = x", False),
            (0, None, "x : N\n⊢ x + 0 = x", False, None, None, False),
            (1, 0, "x : N\nh : x = x\n⊢ x + 0 = x", True, 2.0, "x : N\nh : x = x\n⊢ x = x", False),
            (2, 1, "x : N\nh : x = x\n⊢ x = x", True, None, None, solve)]
    return _rows("lm", pid, solve, rows)


@pytest.fixture
def run_root(tmp_path):
    for cond in ("lm", "area_l0.3"):
        frames = [_tree(1, True), _tree(2, False)]
        if cond == "area_l0.3":  # theorem 2 expands in another order: node 1 only, then stops
            frames[1] = frames[1][frames[1]["node_id"] < 2]
        summ = [{"proof_id": 1, "solved": True, "stop_reason": "solved"},
                {"proof_id": 2, "solved": False, "stop_reason": "budget"},
                {"proof_id": 3, "solved": False, "stop_reason": "statement error: x"}]
        _write(tmp_path, cond, frames, summ)
    return tmp_path / "run"


def test_load_and_nodes(run_root):
    T, S = sp.load([run_root])
    assert set(S["proof_id"]) == {1, 2}  # statement error dropped
    nodes = sp.node_table(T)
    one = nodes[(nodes["cond"] == "lm") & (nodes["proof_id"] == 1)].set_index("node_id")
    assert one["depth"].to_dict() == {0: 0, 1: 1, 2: 2}
    assert one["rank"].to_dict() == {0: 0, 1: 1, 2: 2}
    assert one.loc[0, "err"] == pytest.approx(0.5) and one.loc[0, "n_rows"] == 2
    assert bool(one.loc[2, "closes"]) and not bool(one.loc[0, "closes"])
    two = nodes[(nodes["cond"] == "area_l0.3") & (nodes["proof_id"] == 2)].set_index("node_id")
    assert not bool(two.loc[2, "expanded"]) and two.loc[2, "rank"] == -1  # child only, never expanded


def test_edges_keep_target(run_root):
    T, _ = sp.load([run_root])
    nodes = sp.node_table(T)
    nodes["target"] = [sp.goal_targets(s) for s in nodes["state"]]
    for c in ("classifier", "classifier_p", "confident", "constants"):
        nodes[c] = None
    E = sp.edge_table(nodes)
    e = E[(E["cond"] == "lm") & (E["proof_id"] == 1)].set_index("node_id")
    assert bool(e.loc[1, "keeps_target"]) and not bool(e.loc[2, "keeps_target"])


def test_window_measures_skip_unlabelled():
    m = sp.window_measures(["A", None, "B", "B"], [None, "A", "A", "B"], "A")
    assert m["off_root"] == pytest.approx(2 / 2)
    assert m["n_areas"] == 2 and m["modal_share"] == pytest.approx(2 / 3)
    assert m["edge_switch"] == pytest.approx(1 / 2)  # A->B switches, B->B does not; the None node is skipped
    assert np.isnan(sp.window_measures([None, None], [None, None], None)["off_root"])


def test_attempt_window_excludes_solved_early(run_root):
    T, S = sp.load([run_root])
    nodes = sp.node_table(T)
    nodes["lab"] = "A"
    att = sp.attempt_table(nodes, S, "lab", ks=(2, 3)).set_index(["cond", "proof_id"])
    # theorem 1 closes at expansion rank 2: open after 2 expansions, not after 3
    assert att.loc[("lm", 1), "n_k2"] == 2 and np.isnan(att.loc[("lm", 1), "n_k3"])
    assert att.loc[("lm", 2), "err_k2"] == pytest.approx(1 / 3)
    assert att.loc[("lm", 2), "rows_k3"] == 4


def test_prior_divergence(run_root):
    T, _ = sp.load([run_root])
    nodes = sp.node_table(T)
    d = sp.prior_divergence(nodes, n_boot=20, seed=0)["run/minif2f/area_l0.3"]
    assert d["theorems"] == 2 and d["identical"]["value"] == pytest.approx(0.5)
    assert d["first_difference_median"] == 2.0


def test_auroc_and_boot():
    assert sp.auroc([1, 1, 0, 0], [0.9, 0.8, 0.1, 0.2]) == 1.0
    assert sp.auroc([1, 0, 1, 0], [1, 1, 1, 1]) == 0.5
    assert np.isnan(sp.auroc([1, 1], [0.1, 0.2]))
    df = pd.DataFrame({"proof_id": [1, 1, 2, 2], "x": [1.0, 1.0, 0.0, 0.0]})
    est, lo, hi = sp.cluster_boot(df, lambda z: z["x"].mean(), n_boot=200, seed=1)
    assert est == 0.5 and lo == 0.0 and hi == 1.0  # whole theorems are resampled together


def test_window_steps_and_judge_join(run_root):
    T, S = sp.load([run_root])
    nodes = sp.node_table(T)
    steps, members = sp.window_steps(T, nodes, S, k=2)
    # theorem 2 is open after 2 expansions under both priors with the same two states: one shared window;
    # theorem 1 is open too (it closes at rank 2) and has the same states under both priors
    assert len(members) == 4 and steps["proof_id"].nunique() == 2  # windows never cross theorems
    w2 = members.loc[members["proof_id"] == 2, "window_id"].unique()
    assert len(w2) == 1
    s2 = steps[steps["proof_id"] == w2[0]].sort_values("step")
    assert list(s2["step"]) == [0, 1] and s2["tactic"].iloc[0] == "tac0"  # accepted tactic preferred
    labels = pd.DataFrame({"proof_id": [w2[0]] * 3, "step": [-1, 0, 1], "msc": ["11", "11", "26"]})
    lab = sp.judge_node_labels(nodes, members, labels, k=2)
    got = dict(zip(zip(nodes["cond"], nodes["proof_id"], nodes["node_id"]), lab))
    assert got[("lm", 2, 0)] == "11" and got[("area_l0.3", 2, 1)] == "26"
    assert got[("lm", 2, 2)] is None and got[("lm", 1, 0)] is None


def test_majority():
    a = pd.Series(["11", "11", None, "26"], dtype=object)
    b = pd.Series(["11", "26", None, "26"], dtype=object)
    c = pd.Series(["26", "34", "11", None], dtype=object)
    assert list(sp.majority([a, b, c])) == ["11", None, None, "26"]


def test_judge_agreement_and_human_reference():
    members = pd.DataFrame({"window_id": ["w0", "w1", "w2"], "proof_id": ["t0", "t1", "t1"]})
    a = pd.DataFrame({"proof_id": ["w0", "w0", "w1", "w1", "w2"], "step": [-1, 0, -1, 0, -1],
                      "msc": ["11", "11", "26", "26", "12"]})
    b = pd.DataFrame({"proof_id": ["w0", "w0", "w1", "w1"], "step": [-1, 0, -1, 0],
                      "msc": ["11", "12", "11", "26"]})
    ag = sp.judge_agreement({"a": a, "b": b}, members, n_boot=50, seed=0)["a vs b"]
    assert ag["windows"] == 2
    assert ag["window_area"]["value"] == 0.5 and ag["step_area"]["value"] == 0.5
    h = pd.DataFrame({"proof_id": ["p:x"] * 5 + ["p:y"] * 4 + ["q:z"] * 2,
                      "step": [-1, 0, 1, 2, 3, 0, 1, 2, 3, 0, 1],
                      "msc": ["11", "11", "11", "26", "26", "11", "11", "11", "11", "11", "11"]})
    r = sp.human_window_reference(h, k=4, n_boot=50, seed=0)
    assert r["proofs"] == 2 and r["projects"] == ["p"]  # q:z has only 2 steps
    assert r["multi_area"]["value"] == 0.5
    assert abs(r["switch_per_edge"]["value"] - (1 / 3) / 2) < 1e-9


def test_read_judge_labels_rerun_fills_only_missing(tmp_path):
    a = pd.DataFrame({"proof_id": ["w0", "w0"], "step": [-1, 0], "judge": "j", "msc": ["11", "11"],
                      "confidence": 0.9})
    b = pd.DataFrame({"proof_id": ["w0", "w0", "w1"], "step": [-1, 0, -1], "judge": "j", "msc": ["12", "12", "26"],
                      "confidence": 0.9})
    a.to_parquet(tmp_path / "a.parquet")
    b.to_parquet(tmp_path / "b.parquet")
    both = f"{tmp_path / 'a.parquet'},{tmp_path / 'b.parquet'}"
    m = sp.read_judge_labels(both)
    assert sorted(m["proof_id"].unique()) == ["w0", "w1"]
    assert set(m[m["proof_id"] == "w0"]["msc"]) == {"11"}  # the first run keeps its answer
    r = sp.judge_retest(both)
    assert r["windows"] == 1 and r["window_area"] == 0.0
    assert sp.judge_retest(str(tmp_path / "a.parquet")) is None
