import math

from markov_lean.gold_by_area import cluster_boot, wilson
import numpy as np


def test_wilson_known_values():
    lo, hi = wilson(8, 10)
    assert abs(lo - 0.490) < 0.002 and abs(hi - 0.943) < 0.002
    assert wilson(0, 5)[0] == 0.0 and wilson(5, 5)[1] == 1.0
    assert all(math.isnan(x) for x in wilson(0, 0))


def test_cluster_boot_covers_point():
    ok = np.array([1, 1, 0, 1, 0, 1, 1, 1], float)
    lo, hi = cluster_boot(ok, np.ones(8), np.array([0, 0, 1, 1, 2, 2, 3, 3]), B=500)
    assert lo <= ok.mean() <= hi
