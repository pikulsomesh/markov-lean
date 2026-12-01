import numpy as np
import pandas as pd

from markov_lean import confound_sim as cs

AREAS = ["03", "05", "11", "26"]
WORDS = {a: [f"{a}_lemma{k}" for k in range(6)] for a in AREAS}


def _steps(n_proofs: int = 60, seed: int = 0) -> pd.DataFrame:
    """Synthetic pilot-like steps: each proof wanders between areas; a goal's identifiers name its area, and
    consecutive goals share most of their text (as real goals do)."""
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n_proofs):
        L = int(rng.integers(8, 16))
        area = rng.choice(AREAS)
        hyp = " ".join(rng.choice(WORDS[area], 3))
        for t in range(L):
            if rng.random() < 0.25:
                area = rng.choice(AREAS)
            hyp = hyp if rng.random() < 0.6 else " ".join(rng.choice(WORDS[area], 3))
            target = " ".join(rng.choice(WORDS[area], 4))
            rows.append({"proof_id": f"p{p:03d}", "step": t, "file_path": f"Mathlib/F{p % 10}.lean",
                         "tactic": rng.choice(["simp", "rw [x]", "exact h", "apply y"]),
                         "state_before": f"h : {hyp}\n⊢ {target}", "consensus": area if rng.random() < 0.9 else None})
    return pd.DataFrame(rows)


def test_simulation_recovers_known_order_effect_on_a_tiny_grid():
    E = cs.prepare(_steps(), log=lambda *_: None)
    assert 0 < E.T < 100 and (E.mix > 0).sum() == len(AREAS)
    # the exact adjacent switch probability matches simulation
    Y = np.stack([cs.simulate(E, "sampled", 0.05, (0.0, 0.4), s) for s in range(200)])   # (200, 2, N)
    m = E.sets["all"]
    emp = (Y[:, :, E.pr.I[m]] != Y[:, :, E.pr.J[m]]).mean((0, 2))
    for k, g in enumerate((0.0, 0.4)):
        exact = np.nanmean(cs.adjacent_switch_prob(E, "sampled", 0.05, g)[E.pr.I[m]])
        assert abs(emp[k] - exact) < 0.01
    tr = cs.true_ratios(E, "sampled", 0.05, 0.4)
    assert tr["tau_all"] < 0.8
    grid = cs.run_grid(E, reps=3, gammas=(0.0, 0.4), noises=(0.05,), contents=("sampled", "argmax"), n_perm=20,
                       log=lambda *_: None)
    assert len(grid) == 2 * 2 * 3
    S, C = cs.summarize(E, grid, target_tau=0.9)
    lo = C[(C.content == "sampled") & (C.gamma == 0.4)].iloc[0]
    hi = C[(C.content == "sampled") & (C.gamma == 0.0)].iloc[0]
    assert lo.rho_wp_all3_mean < hi.rho_wp_all3_mean
    assert hi.tau_all3 == 1.0
    assert set(S["null"]) == {"sampled/noise=0.05", "argmax/noise=0.05"}
    assert "rho_wp_all3" in S["inversion"]["sampled/noise=0.05"]
    S["headline"], S["notes"] = cs.headline(S, C)
    assert "## Bias where the true effect" in cs.markdown(S, C)
