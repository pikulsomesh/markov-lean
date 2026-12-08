"""Classifier-based area prior: training on a tiny synthetic table, the prior's scores, the search config.

No network, no Lean, no model.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from markov_lean import classifier_prior as CP
from markov_lean.prior_loader import build_classifier_prior

REPO = Path(__file__).resolve().parents[1]
NAT = ["Nat.succ n", "Nat.Prime p", "n + 1 = Nat.succ n", "Nat.factorial n", "Nat.gcd a b"]
REAL = ["Real.sqrt x", "Real.exp x", "Real.log y", "Real.pi", "Real.cos θ"]


def _state(words: list[str], i: int) -> str:
    return f"x : T\n⊢ {words[i % len(words)]} ≤ {words[(i + 2) % len(words)]}"


def _tables(n_files: int = 8, steps: int = 8):
    """Half the files are number theory (11) with Nat goals, half analysis (26) with Real goals. Each proof
    stays in its area except one step labelled with the other area (so the transition matrix is not pure)."""
    srows, lrows = [], []
    for f in range(n_files):
        area, words, other = ("11", NAT, "26") if f % 2 == 0 else ("26", REAL, "11")
        pid = f"leandojo:t{f}"
        for s in range(steps):
            srows.append({"proof_id": pid, "step": s, "file_path": f"Mathlib/F{f}.lean", "tactic": "simp",
                          "state_before": _state(words, s + f)})
            lab = other if s == steps - 1 else area
            for judge in ("judge-a", "judge-b"):
                lrows.append({"proof_id": pid, "step": s, "judge": judge, "msc": lab, "confidence": 0.8})
        for judge in ("judge-a", "judge-b"):  # a whole-proof label, which training leaves out
            lrows.append({"proof_id": pid, "step": -1, "judge": judge, "msc": area, "confidence": 0.8})
    # one step the judges disagree on: no consensus, so not a training row
    lrows.append({"proof_id": "leandojo:t0", "step": 0, "judge": "judge-c", "msc": "26", "confidence": 0.5})
    return pd.DataFrame(srows), pd.DataFrame(lrows)


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    d = tmp_path_factory.mktemp("clf")
    steps, labels = _tables()
    steps.to_parquet(d / "steps.parquet")
    labels.to_parquet(d / "labels.parquet")
    report = CP.train(d / "labels.parquet", d / "steps.parquet", d / "out", n_splits=4, min_class_count=2,
                      log=lambda *a: None)
    return d / "out", report


def test_training_table_uses_step_consensus_only():
    steps, labels = _tables()
    t = CP.training_table(labels, steps)
    assert len(t) == 8 * 8 and (t["step"] >= 0).all()
    assert set(t["area"]) == {"11", "26"} and t["state_before"].str.contains("⊢").all()


def test_transition_matrix_counts_consecutive_steps():
    t = pd.DataFrame({"proof_id": ["a"] * 4 + ["b"] * 3, "step": [0, 1, 2, 4, 0, 1, 2],
                      "area": ["x", "x", "y", "y", "y", "y", "x"]})
    T, n = CP.transition_matrix(t, ["x", "y"], pseudocount=0.0)
    assert n == 4  # a: 0-1, 1-2 (2-4 is not consecutive); b: 0-1, 1-2
    np.testing.assert_allclose(T, [[0.5, 0.5], [0.5, 0.5]])
    T, _ = CP.transition_matrix(t, ["x", "y"], pseudocount=1.0)
    np.testing.assert_allclose(T.sum(axis=1), 1.0)


def test_train_writes_artifact_and_report(trained):
    out, report = trained
    assert (out / CP.ARTIFACT).exists()
    saved = json.loads((out / CP.REPORT).read_text())
    assert saved["classes"] == ["11", "26"] and saved["n"] == 64
    assert saved["cv"]["grouped_by"] == "file_path" and saved["cv"]["n"] == 64
    assert saved["cv"]["accuracy"] >= 0.8  # 7 of 8 steps per proof follow the vocabulary
    assert saved["transition_moves"] == 8 * 7 and saved["transition_stay"] > 0.6
    art = CP.load_artifact(out)
    assert art["transition"].shape == (2, 2)
    np.testing.assert_allclose(art["transition"].sum(axis=1), 1.0)


def test_train_if_missing_skips(trained, capsys):
    out, _ = trained
    before = (out / CP.ARTIFACT).stat().st_mtime_ns
    assert CP.main(["train", "--if-missing", "--out", str(out), "--labels", "nope", "--steps", "nope"]) == 0
    assert (out / CP.ARTIFACT).stat().st_mtime_ns == before and "not training again" in capsys.readouterr().out


def test_prior_prefers_the_target_area(trained):
    out, _ = trained
    prior = build_classifier_prior(out)
    assert prior.lam == 0.3 and prior.diversity_alpha == 0.0 and prior.escape_strength == 0.0
    nat_state = "n : ℕ\n⊢ Nat.succ n ≤ Nat.factorial n"
    p = prior.area_of(nat_state)
    assert p.shape == (2,) and abs(p.sum() - 1) < 1e-9 and p[0] > 0.5
    cands = [{"tactic": "a", "state_after": "⊢ Real.exp x ≤ Real.sqrt x", "logprob": -1.0},
             {"tactic": "b", "state_after": "⊢ Nat.gcd a b ≤ Nat.Prime p", "logprob": -1.0},
             {"tactic": "c", "state_after": "no goals", "logprob": -1.0}]
    s = prior.area_scores(nat_state, cands)
    assert s[1] > s[0] and s[2] == 1.0
    w = np.asarray(prior(nat_state, cands))
    assert w.shape == (3,) and abs(w.sum() - 1) < 1e-9 and w[1] > w[0]
    flat = build_classifier_prior(out, use_T=False, lam=0.3)
    assert flat.coarse_T is None
    assert len(prior._cache) >= 3
    prior.reset()
    assert prior._cache == {} and prior.history == []


def test_prior_loads_through_the_search_spec(trained):
    pytest.importorskip("httpx")  # markov_lean.search imports the prover client
    from markov_lean.search.runner import load_prior

    out, _ = trained
    prior = load_prior({"factory": "markov_lean.prior_loader:build_classifier_prior",
                        "kwargs": {"model_dir": str(out), "lam": 0.3}})
    assert len(prior("⊢ Nat.succ n = n + 1", [{"tactic": "t", "state_after": "⊢ Real.pi > 0", "logprob": 0.0}])) == 1


def test_missing_artifact_is_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="classifier_prior train"):
        build_classifier_prior(tmp_path / "nothing")


def test_classifier_config_matches_b64():
    """configs/search_eval_cpu_classifier.yaml is the b64 config with one new condition, same OUT pairing."""
    import yaml

    from markov_lean.search_eval import EvalConfig

    clf = EvalConfig.load(REPO / "configs/search_eval_cpu_classifier.yaml")
    b64 = EvalConfig.load(REPO / "configs/search_eval_cpu_b64.yaml")
    assert list(clf.conditions) == ["classifier_l0.3"]
    assert clf.search_config == b64.search_config  # prover, lean and budget
    assert clf.search_config["search"]["max_expansions"] == 64
    assert (clf.seeds, clf.subset_seed, clf.workers, clf.msm_dir) == (b64.seeds, b64.subset_seed, b64.workers,
                                                                       b64.msm_dir)
    assert clf.benchmarks == b64.benchmarks and clf.cost == b64.cost
    spec = clf.prior_spec("classifier_l0.3", 0)
    area = b64.prior_spec("area_l0.3", 0)["kwargs"]
    assert spec["factory"] == "markov_lean.prior_loader:build_classifier_prior"
    for k in ("lam", "diversity_alpha", "escape_strength"):
        assert spec["kwargs"][k] == area[k]
    assert spec["kwargs"]["use_T"] is True and spec["kwargs"]["model_dir"] == "results/pilot3/classifier_prior"
    raw = yaml.safe_load((REPO / "configs/search_eval_cpu_classifier.yaml").read_text())
    assert "lm" not in raw["conditions"]


def test_second_config_into_the_same_out_leaves_other_conditions_alone(tmp_path):
    """A classifier run planned into the b64 folder sees only its own summaries; lm's stay untouched."""
    from markov_lean.search_eval import append_result, plan_tasks, run_dir

    class Thm:
        def __init__(self, i):
            self.proof_id, self.name = f"minif2f:p{i}", f"p{i}"

    problems = {"minif2f": [Thm(i) for i in range(4)]}
    lm = run_dir(tmp_path, "minif2f", "lm", 0)
    for i in range(4):
        append_result(lm, {"proof_id": f"minif2f:p{i}", "solved": False}, [])
    before = (lm / "summary.jsonl").read_text()
    tasks, skipped = plan_tasks(problems, ["classifier_l0.3"], [0], tmp_path)
    assert skipped == 0 and [t.condition for t in tasks] == ["classifier_l0.3"] * 4
    append_result(run_dir(tmp_path, "minif2f", "classifier_l0.3", 0), {"proof_id": "minif2f:p0", "solved": True}, [])
    tasks, skipped = plan_tasks(problems, ["classifier_l0.3"], [0], tmp_path)
    assert skipped == 1 and len(tasks) == 3
    assert (lm / "summary.jsonl").read_text() == before
