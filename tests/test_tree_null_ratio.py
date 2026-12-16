import numpy as np
import pandas as pd

from markov_lean import tree_edges as te
from markov_lean import tree_null_ratio as tn


def test_prompt_positions_follow_the_even_sample():
    st = pd.DataFrame({"proof_id": ["a"] * 5 + ["b"] * 60, "step": list(range(5)) + list(range(60))})
    pos = tn.prompt_positions(st)
    assert pos[:5].tolist() == [0, 1, 2, 3, 4]
    b = pos[5:]
    shown = np.flatnonzero(b >= 0)
    assert len(shown) == 48 and shown[0] == 0 and shown[-1] == 59
    assert b[shown].tolist() == list(range(48))


def _synthetic(rng, P=30):
    ai, aj, fi, fj, ac, fc, ap, fp = ([] for _ in range(8))
    n_steps = 0
    starts = []
    for p in range(P):
        n = int(rng.integers(6, 12))
        starts.append(n_steps)
        for _ in range(n):
            a, b = sorted(rng.choice(n, 2, replace=False))
            ai.append(n_steps + a)
            aj.append(n_steps + b)
            ac.append(int(rng.integers(3)))
            ap.append(p)
        for _ in range(2 * n):
            a, b = sorted(rng.choice(n, 2, replace=False))
            fi.append(n_steps + a)
            fj.append(n_steps + b)
            fc.append(int(rng.integers(3)))
            fp.append(p)
        n_steps += n
    arr = [np.asarray(x, np.int64) for x in (ai, aj, fi, fj, ac, fc, ap, fp)]
    return arr, n_steps, np.asarray(starts + [n_steps])


def test_per_proof_parts_are_additive_under_resampling():
    """The paired baseline interval rests on this: a resample's matched parts are the weighted per-proof parts."""
    rng = np.random.default_rng(0)
    (ai, aj, fi, fj, ac, fc, ap, fp), n, bounds = _synthetic(rng)
    P = int(ap.max()) + 1
    y = rng.integers(4, size=n)
    A, F = te.Matched(ai, aj, fi, fj, ac, fc, ap, fp, P).parts(y)
    w = rng.multinomial(P, np.full(P, 1 / P))
    # rebuild the resample explicitly: each drawn proof copied with fresh step and proof indices
    yy, cols, off, q = [], [[] for _ in range(8)], 0, 0
    for p in range(P):
        lo, hi = bounds[p], bounds[p + 1]
        for _ in range(w[p]):
            yy.append(y[lo:hi])
            for k, (x, src) in enumerate(((ai, ap), (aj, ap), (fi, fp), (fj, fp))):
                cols[k].append(x[src == p] - lo + off)
            cols[4].append(ac[ap == p])
            cols[5].append(fc[fp == p])
            cols[6].append(np.full((ap == p).sum(), q))
            cols[7].append(np.full((fp == p).sum(), q))
            off += hi - lo
            q += 1
    c = [np.concatenate(x) for x in cols]
    A2, F2 = te.Matched(*c, q).parts(np.concatenate(yy))
    assert np.isclose(A2.sum(), w @ A) and np.isclose(F2.sum(), w @ F)


def test_ratio_of_ratios_is_one_against_itself():
    rng = np.random.default_rng(1)
    P = 20
    A, F = rng.random(P), rng.random(P) + 0.5
    parts = {"obs": {"x": (A, F)}, "null": {"x": (A * 1.1, F)}}
    W = rng.multinomial(P, np.full(P, 1 / P), size=50).astype(float)
    r = tn.ratio_of_ratios(parts, parts, "x", "x", W)
    for k in ("raw", "over_baseline"):
        assert np.isclose(r[k]["ratio"], 1.0) and np.allclose(r[k]["ratio_ci"], 1.0)
        assert np.isclose(r[k]["difference"], 0.0)
