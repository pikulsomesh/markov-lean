import numpy as np
import pandas as pd

from markov_lean.msm_figures import OTHER, composition


def test_composition_columns_sum_to_one_and_pool_rare_areas():
    macro = pd.Series([0, 0, 0, 1, 1, 2, 2, 2, 2])
    area = pd.Series(["26", "26", "28", "28", "03", "26", "26", "11", "05"])
    comp, share = composition(macro, area, top=2)
    assert list(comp.index) == ["26", "28", OTHER]
    assert np.allclose(comp.sum(axis=0), 1.0)
    assert np.isclose(share.sum(), 1.0) and np.isclose(share[2], 4 / 9)
    assert np.isclose(comp.loc[OTHER, 2], 0.5)
