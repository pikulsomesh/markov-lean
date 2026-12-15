import json

import numpy as np
import pandas as pd

from markov_lean import trace_pinned as tp


def test_wquantile_matches_unweighted():
    x = np.arange(101, dtype=float)
    q = tp.wquantile(x, np.ones_like(x), [0.0, 0.5, 1.0])
    assert abs(q[1] - 50) < 1e-9 and q[0] <= 0.5 and q[2] >= 99.5


def test_weights_rules():
    obs = {"value": 0.98, "ci": [0.96, 1.0]}
    f = np.array([0.90, 0.95, 0.97, 0.99, 1.03])
    assert tp.weights(f, obs, "band").tolist() == [0, 0, 1, 1, 0]
    assert tp.weights(f, obs, "wide").tolist() == [0, 1, 1, 1, 0]
    w = tp.weights(f, obs, "weighted")
    assert w.argmax() in (2, 3) and w[0] < 1e-3


def _fake_tree(tmp_path, n=600, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for c in ("sampled", "argmax", "target"):
        for r in range(n):
            k = rng.uniform(0, 1)                     # one latent "error load" moves every ratio together
            rows.append({"setting": "drawn", "content": c, "rep": r, "eps": 0.06 + 0.12 * k, "pi": 0.14 * k,
                         "early": 0.2 * k * (r % 2), "late": 0.1 * k * (1 - r % 2), "s": 0.1,
                         "edge": 1 - 0.2 * k, "sib": 1 - 0.05 * k, "trace_nonedge": 1 - 0.2 * k,
                         "trace": 1 - 0.25 * k + rng.normal(0, 0.003)})
    rows.append({"setting": "strongest", "content": "argmax", "rep": 0, "eps": 0.18, "pi": 0.14, "early": 0.2,
                 "late": 0.0, "s": 0.1, "edge": 0.8, "sib": 0.95, "trace_nonedge": 0.8, "trace": 0.75})
    d = tmp_path / "tree"
    d.mkdir()
    pd.DataFrame(rows).to_csv(d / "reps.csv.gz", index=False)
    obs = {"edge": {"value": 0.68, "ci": [0.65, 0.71]}, "sib": {"value": 0.91, "ci": [0.87, 0.95]},
           "trace_nonedge": {"value": 0.984, "ci": [0.963, 1.006]}, "trace": {"value": 0.897, "ci": [0.874, 0.919]}}
    (d / "summary.json").write_text(json.dumps({"seed": 0, "observed": obs}))
    return d


def test_pinning_narrows_toward_one(tmp_path):
    d = _fake_tree(tmp_path)
    S = tp.run(d, tmp_path / "out", log=lambda *_: None)
    band = S["pinned"]["band"]["all"]
    # F in [0.963, 1.006] means k <= 0.185, so the trace stays above about 0.95
    assert band["trace"]["q"][0] > 0.94
    assert S["unpinned"]["trace"][0] < 0.80
    assert band["trace"]["share_at_or_below_obs"] == 0.0
    assert band["kept"] > 0 and S["corr_f_trace"] > 0.95
    assert (tmp_path / "out" / "REPORT.md").read_text().startswith("# Trace no-order range")


def test_extra_reps_need_a_new_seed(tmp_path):
    d = _fake_tree(tmp_path)
    try:
        tp.run(d, tmp_path / "out", extra_reps=1, seed=0, log=lambda *_: None)
    except SystemExit as e:
        assert "seed" in str(e)
    else:
        raise AssertionError("expected SystemExit")
