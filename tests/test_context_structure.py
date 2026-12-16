import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("scipy")

from markov_lean import context_structure as cs


def _table(n_proofs=160, seed=0):
    """Proofs that walk inside one of two blocks of areas and sometimes jump; ``hC`` relabels 15% of steps."""
    rng = np.random.default_rng(seed)
    blocks = [["11", "12", "13", "15"], ["26", "28", "30", "54"]]
    rows = []
    for p in range(n_proofs):
        b = int(rng.integers(2))
        a = blocks[b][0]
        for s in range(14):
            if rng.random() < 0.35:
                if rng.random() < 0.2:
                    b = 1 - b
                a = blocks[b][int(rng.integers(4))]
            rows.append({"proof_id": f"x:{p}", "step": s, "n_tactics": 14, "haiku": a})
    t = pd.DataFrame(rows)
    t["consensus"] = t["haiku"]
    t["hC"] = np.where(rng.random(len(t)) < 0.15, "11", t["haiku"])
    t["cog"] = True
    return t


def test_identical_labellings_give_zero_differences():
    t = _table()
    ps = cs.paired_set(t, "haiku", "consensus")
    assert ps.n == 160 and ps.seq_a == ps.seq_b
    r = cs.pair_run(ps, "test", "cog", n_boot=20, n_split=6, seed=0)
    assert r["phi_spearman"] == pytest.approx(1.0)
    assert r["jsd"] == pytest.approx(0.0)
    assert r["jsd_halves_excess"] == pytest.approx(0.0, abs=1e-12)
    for k in ("order_information", "eff_destinations", "endpoint_26", "mix_excess_1", "irreversibility_excess"):
        assert r[k + "_diff"] == pytest.approx(0.0, abs=1e-12)
        assert r[k + "_diff_ci"] == pytest.approx([0.0, 0.0], abs=1e-12)


def test_relabelled_steps_move_the_structure_and_keep_counts():
    t = _table()
    ps = cs.paired_set(t, "haiku", "hC")
    r = cs.pair_run(ps, "test", "cog", n_boot=20, n_split=6, seed=0)
    assert r["steps"] == 160 * 14
    assert r["jsd"] > 0 and r["jsd_halves_excess"] > 0
    assert r["endpoint_11_diff"] > 0        # relabelling to 11 makes 11 a hub
    assert r["order_information_a"] > r["order_information_b"]


def test_order_information_is_near_zero_for_shuffled_sequences():
    rng = np.random.default_rng(1)
    seqs = [list(rng.choice(["11", "26", "28"], size=12)) for _ in range(400)]
    s = cs.Labelling(seqs, seed=0).stats()
    assert abs(s["order_information"]) < 0.01
    assert abs(s["mix_excess_1"]) < 0.02


def test_thin_keeps_moves_and_removes_the_expected_share_of_switches():
    rng = np.random.default_rng(0)
    N = rng.integers(0, 200, size=(6, 6)).astype(float)
    T = cs.thin(N, 0.7, rng)
    assert T.sum() == pytest.approx(N.sum())
    assert np.allclose(T.sum(1), N.sum(1))         # a removed switch stays in its source row
    off = lambda M: (M - np.diag(np.diag(M))).sum()
    assert off(T) / off(N) == pytest.approx(0.3, abs=0.05)


def test_thinning_at_zero_rate_reproduces_full_data():
    t = _table()
    seqs = cs.paired_set(t, "haiku", "haiku").seq_a
    th = cs.thinning(seqs, rates=(0.0,), n_draw=3)
    r = th["rates"]["0.0"]
    assert r["phi_pearson"] == pytest.approx(1.0)
    assert r["eff_destinations"] == pytest.approx(th["full"]["eff_destinations"])


def test_prefix_reaches_the_target_switch_count():
    sw = np.array([3.0, 0.0, 5.0, 2.0, 4.0])
    pre = cs._prefix_by_switches(np.array([4, 0, 2, 1, 3]), sw, 9.0)
    assert list(pre) == [4, 0, 2]
    assert cs._prefix_by_switches(np.array([0, 1]), sw, 100.0).tolist() == [0, 1]


def test_transfer_matched_runs_and_subsample_has_matched_switches():
    rng = np.random.default_rng(0)
    areas = ["11", "26", "28", "54"]

    def walk(n, p):
        return [list(rng.choice(areas, size=10, p=p)) for _ in range(n)]

    mseqs = walk(300, [0.4, 0.3, 0.2, 0.1])
    proj = {"pnt": walk(60, [0.3, 0.3, 0.2, 0.2]), "carleson": walk(60, [0.1, 0.4, 0.4, 0.1]),
            "euler": walk(40, [0.25, 0.25, 0.25, 0.25])}
    groups = {"human": ["pnt", "carleson"], "AI": ["euler"]}
    r = cs.transfer_matched(mseqs, proj, groups, n_draw=3, n_boot=5, seed=0, log=lambda *a: None)
    for p, target in r["lopo_training_switches"].items():
        assert r["mathlib_subsample_switches"][p] >= target
    g = r["groups"]["human"]
    assert np.isfinite(g["sub_minus_lopo"]) and g["full_minus_lopo"] == pytest.approx(g["full"] - g["lopo"])
