"""Small checks for the end-to-end move bonus (markov_lean.move_bonus)."""
import numpy as np
import pandas as pd

from markov_lean import move_bonus as mb


def test_top3_mix_drops_the_origin_and_renormalises():
    q = np.array([0.5, 0.2, 0.15, 0.1, 0.05])
    top, w = mb.top3_mix(q, 0)
    assert list(top) == [1, 2, 3]
    assert np.isclose(w.sum(), 1.0)
    assert np.allclose(w, np.array([0.2, 0.15, 0.1]) / 0.45)


def test_top3_mix_with_no_mass_left_is_uniform():
    top, w = mb.top3_mix(np.array([1.0, 0.0, 0.0, 0.0]), 0)
    assert len(top) == 3 and 0 not in top
    assert np.allclose(w, 1 / 3)


def test_minmax_rows_keeps_minus_infinity():
    x = np.array([[1.0, 3.0, -np.inf], [2.0, 2.0, 2.0]])
    m = mb.minmax_rows(x)
    assert np.allclose(m[0, :2], [0.0, 1.0]) and m[0, 2] == -np.inf
    assert np.allclose(m[1], 0.0)


def test_area_permutation_moves_every_area():
    p = mb.area_permutation(63, 7)
    assert sorted(p) == list(range(63))
    assert not (p == np.arange(63)).any()


def test_boot_means_estimate_and_paired_groups():
    R = np.array([[1.0, 0.0], [0.0, np.nan], [1.0, 1.0], [0.0, 1.0]])
    groups = np.array([0, 0, 1, 2])
    out = mb.boot_means(R, {"all": np.ones(4, bool), "first two": np.array([1, 1, 0, 0], bool)}, groups, 50, 0)
    assert np.allclose(out["all"][0], [0.5, 2 / 3])
    assert np.allclose(out["first two"][0], [0.5, 0.0])
    assert out["all"].shape == (51, 2)
    assert np.all((out["all"][1:] >= 0) & (out["all"][1:] <= 1) | np.isnan(out["all"][1:]))


def test_bridge_backs_off_and_ignores_the_own_fold():
    # two folds; fold 1 cites doc 2 after a 0 -> 1 switch, fold 0 cites doc 1
    pop = np.zeros((2, 4))
    ev = pd.DataFrame({"fold": [0, 1], "goal": [1, 1]})
    info = pd.DataFrame({"prev": [0, 0], "post_switch": [True, True]})
    tg = pd.DataFrame({"row": [0, 1], "doc": [1, 2]})
    br = mb.Bridge(tg, ev, info, pop, K=3, folds=2)
    p0 = br.p(0, 0, 1)   # fitted on fold 1 only
    assert np.isclose(p0.sum(), 1.0, atol=1e-5)
    assert p0.argmax() == 2
    p1 = br.p(1, 0, 1)
    assert p1.argmax() == 1
    m = br.mix(0, 0, [1], [1.0])
    assert np.isclose(np.exp(m).sum(), 1.0, atol=1e-5)
