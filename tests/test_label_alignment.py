"""Off-by-one check on step labels: index mapping, neighbour preference and the lag profile on synthetic proofs."""
import numpy as np
import pandas as pd

from markov_lean import label_alignment as la
from markov_lean.context_free import proof_bootstrap


def _steps(lengths):
    return pd.DataFrame([{"proof_id": f"p{p}", "step": s} for p, n in enumerate(lengths) for s in range(n)])


def test_shown_steps_maps_long_proofs_to_even_sample():
    shown = la.shown_steps(_steps([5, 100]))
    short = shown[shown.proof_id == "p0"]
    assert short.step.tolist() == [0, 1, 2, 3, 4]
    long = shown[shown.proof_id == "p1"]
    assert len(long) == 48
    assert long.step.iloc[0] == 0 and long.step.iloc[-1] == 99
    assert long.pos.tolist() == list(range(48))
    assert (long.n_total == 100).all()


def test_index_check_counts_unshown_duplicates_and_missing():
    shown = la.shown_steps(_steps([3, 60]))
    lab = shown[["proof_id", "step"]].assign(judge="j", area="a")
    unshown = int(sorted(set(range(60)) - set(shown.loc[shown.proof_id == "p1", "step"]))[0])
    lab = pd.concat([lab.iloc[1:],  # drop one shown step
                     pd.DataFrame([{"proof_id": "p1", "step": unshown, "judge": "j", "area": "a"},
                                   {"proof_id": "p0", "step": 2, "judge": "j", "area": "a"},
                                   {"proof_id": "p0", "step": -1, "judge": "j", "area": "a"}])])
    r = la.index_check(lab, shown).iloc[0]
    assert r.not_shown == 1 and r.not_shown_in_long == 1
    assert r.duplicates == 1
    assert r.shown_unlabelled == 1
    assert r.proof_level_labels == 1
    assert r.long_proofs == 1


def _synthetic(seed=0, P=300, n=12, K=4):
    """Proofs whose goals sit in runs of one area; the scorer sees the true area of each goal, with noise."""
    rng = np.random.default_rng(seed)
    true = []
    for _ in range(P):
        a, seq = int(rng.integers(K)), []
        for _ in range(n):
            if rng.random() < 0.3:
                a = int(rng.integers(K))
            seq.append(a)
        true += seq
    true = np.array(true)
    shown = pd.DataFrame({"proof_id": np.repeat([f"p{p}" for p in range(P)], n), "n_total": n})
    fr = la.Frame(shown)
    S = np.eye(K)[true] + 0.3 * rng.random((len(true), K))
    return fr, true, (lambda i, a: S[i, a]), np.ones(len(true), bool)


def test_aligned_labels_prefer_own_goal_and_peak_at_zero():
    fr, true, score, valid = _synthetic()
    boot = proof_bootstrap(fr.P, 200, 0)
    p = la.preference(fr, true, score, valid, boot)
    assert p["prev"]["lo"] > 0.5 and p["next"]["lo"] > 0.5
    lag = la.lag_profile(fr, true, score, valid, boot)
    est = {k: lag["lags"][str(k)]["est"] for k in la.LAGS}
    assert max(est, key=est.get) == 0
    assert lag["lag0_minus_m1"]["lo"] > 0 and lag["lag0_minus_p1"]["lo"] > 0


def test_shifted_labels_move_the_peak_and_the_preference():
    fr, true, score, valid = _synthetic(seed=1)
    boot = proof_bootstrap(fr.P, 200, 0)
    late = la.shifted(fr, true, -1)  # each step carries the previous step's label
    early = la.shifted(fr, true, 1)  # each step carries the next step's label
    assert la.preference(fr, late, score, valid, boot)["prev"]["hi"] < 0.5
    assert la.preference(fr, early, score, valid, boot)["next"]["hi"] < 0.5
    for lab, peak in ((late, -1), (early, 1)):
        lag = la.lag_profile(fr, lab, score, valid, boot)
        est = {k: lag["lags"][str(k)]["est"] for k in la.LAGS}
        assert max(est, key=est.get) == peak
    assert la.lag_profile(fr, early, score, valid, boot)["asym_p1_minus_m1"]["lo"] > 0
    assert la.lag_profile(fr, late, score, valid, boot)["asym_p1_minus_m1"]["hi"] < 0


def test_inject_moves_about_the_asked_share():
    fr, true, _, _ = _synthetic(seed=2)
    rng = np.random.default_rng(0)
    out = la.inject(fr, true, 0.2, 1, rng)
    eligible = (true >= 0) & fr.same(1)
    moved = (out != true).mean()
    changed_possible = (true[:-1] != true[1:])[eligible[:-1]].mean()
    assert abs(moved - 0.2 * changed_possible * eligible.mean()) < 0.02
    assert (la.inject(fr, true, 0.0, 1, rng) == true).all()
