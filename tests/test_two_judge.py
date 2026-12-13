"""Two-judge (Dawid-Skene style) model: recovery on synthetic labels and the run on a small table."""
import json

import numpy as np
import pandas as pd

from markov_lean import two_judge as tj


def _synthetic(K=6, N=20000, seed=0):
    rng = np.random.default_rng(seed)
    pi = rng.dirichlet(np.ones(K) * 3)
    z = rng.choice(K, N, p=pi)
    a = [rng.uniform(0.65, 0.95, K), rng.uniform(0.65, 0.95, K)]
    e = [rng.dirichlet(np.ones(K)), rng.dirichlet(np.ones(K))]

    def say(j):
        return np.where(rng.random(N) < a[j][z], z, rng.choice(K, N, p=e[j]))
    return z, say(0), say(1), pi, a


def test_model_recovers_competence_and_beats_each_judge_on_disagreements():
    z, h, s, pi, a = _synthetic()
    pidx = np.repeat(np.arange(len(z) // 10), 10)
    f = tj.fit_variant("ds", h, s, np.full(len(z), 0.8), np.full(len(z), 0.8), pidx, K=len(pi))
    m = f.model
    assert np.abs(m.pi - pi).max() < 0.03
    assert np.abs(m.a[0, :, 0] - a[0]).mean() < 0.06
    assert np.all(np.diff(m.loglik) > -1e-6)                  # EM never lowers the likelihood
    y = f.step_map()
    d = h != s
    assert (y[d] == z[d]).mean() > max((h[d] == z[d]).mean(), (s[d] == z[d]).mean())
    assert (y[~d] == h[~d]).mean() > 0.99                     # agreements keep the agreed code


def test_missing_judge_and_variants_run():
    z, h, s, pi, _ = _synthetic(N=5000)
    h = h.copy()
    h[:200] = -1
    pidx = np.repeat(np.arange(len(z) // 10), 10)
    conf = np.random.default_rng(1).random(len(z))
    for kw in ({"n_bands": 3}, {"prior_strength": 5.0}):
        f = tj.fit_variant("v", h, s, conf, conf, pidx, K=len(pi), max_iter=200, **kw)
        y = f.step_map()
        assert (y[:200] == s[:200]).mean() > 0.95             # a lone label is mostly kept
        mb = f.refit(np.ones(len(z)), max_iter=20)
        assert np.isfinite(mb.loglik[-1])


def test_has_switch_and_soft():
    pidx = np.array([0, 0, 0, 1, 1, 2, 2])
    y = np.array([1, 1, 2, 3, 3, 4, 5])
    assert tj.has_switch(y, pidx, 3).tolist() == [1.0, 0.0, 1.0]
    R = np.eye(6)[y]
    assert tj.soft_has_switch(R, pidx, 3, 5, 0).tolist() == [1.0, 0.0, 1.0]
    assert tj.soft_switch(R, np.array([0, 2]), np.array([1, 3])).tolist() == [0.0, 1.0]


def test_run_on_small_csv(tmp_path):
    z, h, s, pi, _ = _synthetic(K=5, N=3000, seed=2)
    n = len(z)
    pid = [f"p{i // 12}" for i in range(n)]
    step = [i % 12 for i in range(n)]
    codes = np.array(["03", "05", "11", "26", "28"])
    rows = []
    for j, lab in ((tj.HAIKU, h), (tj.SONNET, s)):
        rows.append(pd.DataFrame({"proof_id": pid, "step": step, "judge": j, "msc": codes[lab], "confidence": 0.8}))
    pd.concat(rows).to_csv(tmp_path / "labels.csv", index=False)
    pd.DataFrame({"proof_id": pid, "step": step, "file_path": "Mathlib/X.lean", "tactic": "simp",
                  "state_before": "⊢ x = x"}).to_csv(tmp_path / "steps.csv", index=False)
    S = tj.run(tmp_path / "labels.csv", tmp_path / "steps.csv", None, tmp_path / "out", None, n_boot=20,
               n_boot_prior=3, n_draws=3, skip_ratio=True, log=lambda *_: None)
    assert S["data"]["proofs"] == n // 12
    p = S["prevalence"]
    assert 0 <= p["ds"]["value"] <= 1 and p["ds"]["ci"][0] <= p["ds"]["ci"][1]
    assert p["ds"]["n_proofs"] >= p["consensus"]["n_proofs"]
    assert json.loads((tmp_path / "out" / "summary.json").read_text())["model"]["iterations"] > 0
    assert "Two-judge model" in (tmp_path / "out" / "REPORT.md").read_text()
