"""Synthetic checks for next-area prediction with one-goal labels (markov_lean.next_area_heldout)."""
import json

import numpy as np
import pandas as pd
import pytest

from markov_lean import next_area_heldout as N

ROOT = "x : ℕ\n⊢ 0 ≤ x ∧ x ≤ x"
LEFT = "case left\nx : ℕ\n⊢ 0 ≤ x"
RIGHT = "case right\nx : ℕ\n⊢ x ≤ x"

WORDS = {"11": "prime padic dvd", "13": "ideal ring module", "28": "measure integral ae", "26": "deriv limit real"}


def _split_proof(pid="p", file="Mathlib/A/B.lean"):
    """constructor; linarith (left); le_refl (right): step 2's tree parent is step 0, not step 1."""
    return pd.DataFrame({"proof_id": pid, "step": [0, 1, 2], "file_path": file, "tactic": ["constructor", "linarith", "rfl"],
                         "state_before": [ROOT, LEFT, RIGHT], "state_after": [LEFT + "\n\n" + RIGHT, "no goals", "no goals"],
                         "theorem": "t"})


def test_tree_context_is_the_parent_not_the_previous_step():
    st = _split_proof()
    areas = pd.DataFrame({"proof_id": "p", "step": [0, 1, 2], "area": ["11", "13", "28"]})
    d = N.labelled_table(st, areas)
    assert list(d["prev"]) == [-1, 0, 1]
    assert list(d["parent"]) == [-1, 0, 0]
    assert list(d["ctx"]) == [-1, 0, 0]          # step 2 reads step 0's area, the chain reads step 1's
    assert d["folder"].iloc[0] == "A"
    assert d["prev_goal"].iloc[2] == LEFT


def test_unlinked_step_falls_back_to_the_previous_step():
    st = pd.DataFrame({"proof_id": "q", "step": [0, 1, 2], "file_path": "Mathlib/A/C.lean", "tactic": ["a", "b", "c"],
                       "state_before": ["⊢ P", "⊢ Q", "⊢ R"], "state_after": ["⊢ Q", "⊢ S", "no goals"], "theorem": "t"})
    areas = pd.DataFrame({"proof_id": "q", "step": [0, 1, 2], "area": ["11", "11", "13"]})
    d = N.labelled_table(st, areas)
    assert list(d["parent"]) == [-1, 0, -1]      # "⊢ R" was never created by an earlier step
    assert list(d["ctx"]) == [-1, 0, 1]
    assert list(d["linked"]) == [False, True, False]


def test_past_counts_see_only_earlier_steps_of_the_same_proof():
    y = np.array([0, 1, 1, 2, 0, 0])
    pidx = np.array([0, 0, 0, 0, 1, 1])
    C = N.past_counts(y, pidx, 3)
    assert C[0].tolist() == [0, 0, 0]
    assert C[3].tolist() == [1, 2, 0]
    assert C[4].tolist() == [0, 0, 0]              # a new proof starts empty
    assert C[5].tolist() == [1, 0, 0]
    P = N.home_proba(C[[3]], np.array([1 / 3] * 3), 0.5)
    assert P.argmax() == 1                         # most frequent past area


def test_metrics_match_direct_computation():
    from sklearn.metrics import f1_score

    rng = np.random.default_rng(1)
    n, k = 200, 4
    P = rng.dirichlet(np.ones(k), n)
    y = rng.integers(0, k, n)
    sw = (rng.random(n) < 0.3).astype(float)
    br = (rng.random(n) < 0.2).astype(float)
    pidx = np.arange(n) // 5
    W = N.boot_matrix(pidx.max() + 1, 3, 0)
    m = N.metric_draws(P, y, sw, br, pidx, W)
    top = P.argmax(1)
    assert m["top1"][0] == pytest.approx((top == y).mean())
    top3 = np.argsort(-P, 1)[:, :3]
    assert m["top3"][0] == pytest.approx((top3 == y[:, None]).any(1).mean())
    assert m["switch_top1"][0] == pytest.approx((top == y)[sw == 1].mean())
    assert m["macro_f1"][0] == pytest.approx(f1_score(y, top, average="macro"))
    conf = P.max(1)
    b = np.minimum((conf * 10).astype(int), 9)
    ece = sum(abs(((top == y) - conf)[b == i].sum()) for i in range(10)) / n
    assert m["ece"][0] == pytest.approx(ece)
    assert m["log_loss"][0] == pytest.approx(-np.log(P[np.arange(n), y]).mean())
    assert m["top1"].shape == (4,)


def test_mixture_tuning_prefers_the_informative_model():
    rng = np.random.default_rng(0)
    n, k = 300, 3
    y = rng.integers(0, k, n)
    good = np.full((n, k), 0.1)
    good[np.arange(n), y] = 0.8
    noise = rng.dirichlet(np.ones(k), n)
    w = N.tune_mixture(good, noise, y)
    assert w["a"] > 0 and w["b"] == 0
    assert N.mixture(good, noise, 1.0, 0.0) == pytest.approx(good / good.sum(1, keepdims=True))


def _synthetic(n_proofs=90, seed=0):
    """Proofs in three folders; each step's goal names its area, and the tree parent's area predicts the
    area of a split's second child better than the previous step does."""
    rng = np.random.default_rng(seed)
    folders = ["Algebra", "NumberTheory", "MeasureTheory"]
    codes = list(WORDS)
    steps, labels = [], []
    for p in range(n_proofs):
        pid = f"leandojo:t{p}"
        file = f"Mathlib/{folders[p % 3]}/F{p}.lean"
        home = codes[p % len(codes)]
        other = codes[(p + 1) % len(codes)]
        a1 = other if rng.random() < 0.6 else home
        root = ROOT.replace("x : ℕ", f"x : ℕ\nh : {WORDS[home]}") + f" -- {p}"
        left = LEFT.replace("⊢", f"h : {WORDS[a1]}\n⊢") + f" -- {p}"
        right = RIGHT.replace("⊢", f"h : {WORDS[home]}\n⊢") + f" -- {p}"
        seq = [(root, left + "\n\n" + right, home), (left, "no goals", a1), (right, "no goals", home)]
        for s, (sb, sa, a) in enumerate(seq):
            steps.append({"proof_id": pid, "step": s, "file_path": file, "tactic": "t", "state_before": sb,
                          "state_after": sa, "theorem": f"t{p}"})
            labels.append({"proof_id": pid, "step": s, "judge": "nim/stepfun-ai/step-5-preview" + N.JUDGE_SUFFIX,
                           "msc": a, "confidence": 0.9})
    return pd.DataFrame(steps), pd.DataFrame(labels)


def test_past_labels_of_later_steps_never_change_a_prediction():
    st, lab = _synthetic()
    d = N.labelled_table(st, N.one_goal_areas(lab))
    codes = sorted(d["area"].unique())
    y = d["area"].map({c: i for i, c in enumerate(codes)}).to_numpy()
    k = len(codes)
    r1 = N.run_split(d, y, k, "file", home_excursion=False, say=lambda *_: None)
    # change the label of every proof's last step: predictions of every other target stay put
    last = np.r_[d["pidx"].to_numpy()[1:] != d["pidx"].to_numpy()[:-1], True]
    y2 = y.copy()
    y2[last] = (y2[last] + 1) % k
    r2 = N.run_split(d, y2, k, "file", home_excursion=False, say=lambda *_: None)
    keep = r1["target"][~last[r1["target"]]]
    # sequence models of held-out rows depend on training labels too, so compare inside one fitted fold:
    # refit with the same training labels by changing only held-out labels of fold 1
    f1 = d["fold"].to_numpy() == 1
    y3 = y.copy()
    y3[last & f1] = (y3[last & f1] + 1) % k
    d_tr = np.flatnonzero(~f1)
    te = np.flatnonzero(f1 & (d["prev"].to_numpy() >= 0) & ~last)
    a = N.fit_predict(d, y, d_tr, te, k, home_excursion=False)
    b = N.fit_predict(d, y3, d_tr, te, k, home_excursion=False)
    for m in ("first-order chain", "goal tree", "goal text", "goal text, previous goal"):
        assert np.allclose(a[m], b[m]), m
    assert len(keep) and r2["target"].tolist() == r1["target"].tolist()


def test_goal_tree_beats_the_chain_on_branch_steps_of_the_fixture():
    st, lab = _synthetic(n_proofs=150)
    res = N.analyse(st, N.one_goal_areas(lab), n_boot=20, seed=0, home_excursion=False, say=lambda *_: None)
    F = res["splits"]["file"]
    assert res["branch_steps"] > 0
    assert F["metrics"]["goal tree"]["branch_top1"]["est"] == pytest.approx(1.0)
    assert F["differences"]["goal tree minus first-order chain"]["branch_top1"]["est"] > 0.3
    # both splits score the same steps
    assert set(res["splits"]) == {"file", "folder"}
    assert res["data"]["branch_share"] == pytest.approx(0.5)


def test_run_writes_every_output(tmp_path):
    st, lab = _synthetic()
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    lab.to_parquet(run_dir / "labels.parquet")
    keys = [f"{p}|one_goal|{s}" for p, s in zip(lab["proof_id"], lab["step"])] + ["x|one_goal|9"]
    (run_dir / "sample.json").write_text(json.dumps({"proof_ids": sorted(st["proof_id"].unique()), "unit_keys": keys}))
    st.to_parquet(tmp_path / "steps.parquet")
    claude = lab.assign(judge="claude-haiku-5-5")
    claude = pd.concat([claude, lab.assign(judge="claude-sonnet-5-5")])
    claude.to_parquet(tmp_path / "claude.parquet")
    out, figs = tmp_path / "out", tmp_path / "figs"
    S = N.run(labels=str(run_dir / "labels.parquet"), steps=str(tmp_path / "steps.parquet"),
              claude=str(tmp_path / "claude.parquet"), out=out, figures=str(figs), n_boot=10, home_excursion=False,
              say=lambda *_: None)
    for f in ("REPORT.md", "summary.json", "metrics.csv", "differences.csv", "weights.csv", "next_area_heldout.pdf",
              "PARTIAL.txt"):
        assert (out / f).exists(), f
    assert (figs / "fig_next_area_heldout.pdf").exists()
    assert S["run"]["labelled"] == len(lab) and S["run"]["requested"] == len(lab) + 1
    rep = (out / "REPORT.md").read_text()
    assert "PARTIAL" in rep and "Leakage comparison" in rep and "\u2014" not in rep
    m = pd.read_csv(out / "metrics.csv")
    assert set(m["split"]) == {"file", "folder"} and set(m["labels"]) == {"one_goal", "claude"}
    assert N.main(["--out", str(out), "--figures", "", "--redraw"]) == 0


def test_read_label_run_reads_final_status(tmp_path):
    import json

    import pandas as pd

    from markov_lean.next_area_heldout import read_label_run

    pd.DataFrame({"proof_id": ["p"], "step": [0], "judge": ["x#one_goal_bare"], "msc": ["11"]}).to_parquet(
        tmp_path / "labels.parquet")
    (tmp_path / "sample.json").write_text(json.dumps({"proof_ids": ["p"]}))
    (tmp_path / "summary.json").write_text(json.dumps({"status": {"proofs:one_goal": {"ok": 1, "max_tokens": 2}}}))
    L = read_label_run(str(tmp_path / "labels.parquet"), "unused")
    assert L["status"]["proofs:one_goal"] == {"ok": 1, "max_tokens": 2}
    (tmp_path / "summary.json").unlink()
    assert read_label_run(str(tmp_path / "labels.parquet"), "unused")["status"] == {}
