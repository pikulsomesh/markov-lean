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


def test_one_step_matrix_reads_the_first_lag_estimates():
    import pandas as pd
    from markov_lean.msm_figures import one_step_matrix
    ck = pd.DataFrame({"lag": [1, 1, 1, 1, 2, 2, 2, 2], "from_set": [0, 0, 1, 1] * 2, "to_set": [0, 1, 0, 1] * 2,
                       "predicted": [0.5] * 8, "estimated": [0.3, 0.7, 0.1, 0.9, 0.2, 0.8, 0.2, 0.8]})
    T = one_step_matrix(ck)
    assert T.tolist() == [[0.3, 0.7], [0.1, 0.9]]
