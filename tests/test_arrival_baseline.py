"""arrival_baseline: per-proof step and arrival counts, core areas, and rank correlations on toy labellings."""
import numpy as np

from markov_lean import arrival_baseline as ab


def test_counts_steps_and_arrivals():
    S, A = ab.counts([["26", "26", "28", "26"], ["11", "28"]], ["26", "28", "11"])
    assert S.tolist() == [[3, 1, 0], [0, 1, 1]]
    assert A.tolist() == [[1, 1, 0], [0, 1, 0]]  # arrivals: 28, 26 in proof 1; 28 in proof 2


def test_merge_removes_switches_inside_a_group():
    _, A = ab.counts([["26", "28", "54", "11"]], ["AN", "11"], ab.MERGE)
    assert A.tolist() == [[0, 1]]  # 26 -> 28 -> 54 is one merged area; only the move into 11 is a switch


def test_core_keeps_areas_at_or_above_share():
    seqs = [["26"] * 300 + ["11"]]  # 11 holds 1/301 < 0.5% of steps
    assert ab.core(seqs) == ["26"]


def test_identical_labellings_rank_perfectly():
    rng = np.random.default_rng(1)
    areas = ["03", "11", "26", "28", "54"]
    seqs = [list(rng.choice(areas, 12, p=[0.1, 0.15, 0.3, 0.25, 0.2])) for _ in range(200)]
    r = ab.pair_stats(seqs, seqs, n_boot=20, seed=0)
    assert r["proofs"] == 200
    for k in ("arrival_rank", "lift_rank", "merged_arrival_rank"):
        assert abs(r[k] - 1.0) < 1e-9
    assert abs(r["arrival_rank_ci"][0] - 1.0) < 1e-9
