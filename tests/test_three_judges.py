"""Three-judge agreement (markov_lean.three_judges) on synthetic labels. No API call, no network."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from markov_lean import gold as G
from markov_lean import three_judges as T

NIM = "nim/nvidia/nemotron-3.5-super"
JUDGES = ("claude-haiku-5-5", "claude-sonnet-5-5", NIM)


def gold_labels(accs=(0.9, 0.88, 0.8), seed=0) -> pd.DataFrame:
    """Proof-level (step -1) labels on the strict gold problems: each judge copies the gold code with its accuracy."""
    g = G.read_gold()
    g = g[g.status == "strict"]
    codes = sorted(g.msc.unique())
    rng = np.random.default_rng(seed)
    rows = []
    for _, r in g.iterrows():
        for j, a in zip(JUDGES, accs):
            lab = r.msc if rng.random() < a else rng.choice([c for c in codes if c != r.msc])
            rows.append((r.id, -1, j, lab))
    return pd.DataFrame(rows, columns=["proof_id", "step", "judge", "msc"])


@pytest.fixture(scope="module")
def rep():
    lab = T.synthetic_labels(n_proofs=80, seed=1)
    return T.analyse(lab, gold_labels(), n_boot=100, seed=0, venue_cfg=T.load_venue_config())


def test_judges_split(rep):
    assert rep["claude_judges"] == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    assert rep["nim_judge"] == NIM
    assert len(rep["agreement"]["step"]["common"]["pairwise"]) == 3


def test_kappa_order_follows_accuracy(rep):
    pairs = {(p["a"], p["b"]): p for p in rep["agreement"]["step"]["common"]["pairwise"]}
    k_claude = pairs[("claude-haiku-5-5", "claude-sonnet-5-5")]["kappa"]
    k_nim = pairs[("claude-haiku-5-5", NIM)]["kappa"]
    assert k_claude > k_nim > 0.3


def test_gold_accuracy_recovered(rep):
    acc = {j: r["strict"]["accuracy"] for j, r in rep["gold"]["judges"].items()}
    assert acc["claude-haiku-5-5"] == pytest.approx(0.9, abs=0.05)
    assert acc[NIM] == pytest.approx(0.8, abs=0.05)


def test_third_judge_check_fails_wide_gap(rep):
    # NIM is ~10 points below the best Claude judge; the draft bar allows 5
    assert rep["third_judge"]["status"] == "fail"


def test_third_judge_check_passes_close_judge():
    lab = T.synthetic_labels(n_proofs=80, accuracies=(0.9, 0.88, 0.89), seed=2)
    r = T.analyse(lab, gold_labels((0.9, 0.88, 0.89), seed=3), n_boot=100, venue_cfg=T.load_venue_config())
    assert r["third_judge"]["status"] == "pass"


def test_pick_nim_prefers_requested_then_gold():
    lab = pd.concat([T.synthetic_labels(n_proofs=10, seed=4),
                     T.synthetic_labels(n_proofs=10, seed=5, judges=JUDGES[:2] + ("nim/mistral/large-4",))])
    nims = T.nim_judges(lab)
    assert set(nims) == {NIM, "nim/mistral/large-4"}
    assert T.pick_nim(nims, lab, None, "mistral/large-4") == "nim/mistral/large-4"
    gold = {"judges": {NIM: {"strict": {"accuracy": 0.7}}, "nim/mistral/large-4": {"strict": {"accuracy": 0.8}}}}
    assert T.pick_nim(nims, lab, gold, None) == "nim/mistral/large-4"


def test_two_claude_judges_only():
    lab = T.synthetic_labels(n_proofs=30, seed=6)
    lab = lab[~lab.judge.str.startswith("nim/")]
    r = T.analyse(lab, n_boot=50)
    assert r["nim_judge"] is None and len(r["agreement"]["step"]["common"]["pairwise"]) == 1
    assert "\\begin{tabular}" in T.latex_table(r)


def test_cli_writes_outputs(tmp_path):
    run = tmp_path / "pilot"
    (run / "judge" / "nim" / "nvidia" / "nemotron-3.5-super").mkdir(parents=True)
    lab = T.synthetic_labels(n_proofs=40, seed=7)
    lab[~lab.judge.str.startswith("nim/")].to_parquet(run / "judge" / "labels.parquet")
    lab[lab.judge.str.startswith("nim/")].to_parquet(run / "judge" / "nim" / "nvidia" / "nemotron-3.5-super" / "labels.parquet")
    gdir = tmp_path / "gold"
    gdir.mkdir()
    gold_labels().to_parquet(gdir / "labels.parquet")
    out, paper = tmp_path / "out", tmp_path / "fig"
    rc = T.main(["--run", str(run), "--gold-labels", str(gdir), "--out", str(out), "--paper", str(paper),
                 "--n-boot", "50"])
    assert rc == 0
    rep = json.loads((out / "three_judges.json").read_text())
    assert rep["nim_judge"] == NIM
    tex = (paper / "table_three_judges.tex").read_text()
    assert "Fleiss" in tex and "{,}" not in tex.split("Items")[0].split("Fleiss")[0]
    assert (paper / "three_judges.pdf").stat().st_size > 1000


def test_cli_no_labels(tmp_path):
    assert T.main(["--run", str(tmp_path), "--out", str(tmp_path / "o"), "--paper", ""]) == 2


def test_judge_checks_every_nim_matched_gold():
    """Every NIM judge gets the check; gold is compared on the problems it labelled; one with gold labels only
    (no pilot labels, so no kappa) passes on gold but is not complete, so the venue does not count it."""
    lab = T.synthetic_labels(n_proofs=80, accuracies=(0.9, 0.88, 0.89), seed=2)
    gl = gold_labels((0.9, 0.88, 0.89), seed=3)
    ids = sorted(gl.proof_id.unique())
    nim_ids = set(ids[: len(ids) // 2])
    gl = gl[(gl.judge != NIM) | gl.proof_id.isin(nim_ids)]
    extra = gl[gl.judge == NIM].assign(judge="nim/mistralai/large-4")
    r = T.analyse(lab, pd.concat([gl, extra]), n_boot=60, venue_cfg=T.load_venue_config())
    jc = r["judge_checks"]
    assert set(jc) == {NIM, "nim/mistralai/large-4"}
    assert jc[NIM]["gold_problems_matched"] == len(nim_ids)
    assert jc[NIM]["complete"] and jc[NIM]["status"] in ("pass", "fail")
    g = G.read_gold()
    sub = gl[(gl.judge == "claude-haiku-5-5") & gl.proof_id.isin(nim_ids) & (gl.step == -1)]
    acc = (sub.merge(g, left_on="proof_id", right_on="id").pipe(lambda d: (d.msc_x == d.msc_y).mean()))
    sub_s = gl[(gl.judge == "claude-sonnet-5-5") & gl.proof_id.isin(nim_ids)]
    acc_s = (sub_s.merge(g, left_on="proof_id", right_on="id").pipe(lambda d: (d.msc_x == d.msc_y).mean()))
    assert jc[NIM]["best_claude_gold_accuracy"] == pytest.approx(max(acc, acc_s), abs=0.02)
    assert jc["nim/mistralai/large-4"]["complete"] is False
    assert "Every NIM judge" in T.markdown(r)


def test_gold_comparison_all_uses_own_problems():
    cfg = T.load_venue_config()
    cfg["third_judge"]["gold_comparison"] = "all"
    lab = T.synthetic_labels(n_proofs=40, seed=2)
    r = T.analyse(lab, gold_labels(), n_boot=60, venue_cfg=cfg)
    assert "gold_problems_matched" not in r["third_judge"]


def test_gate(tmp_path, capsys):
    gdir = tmp_path / "gold"
    gdir.mkdir()
    gold_labels((0.9, 0.88, 0.89), seed=3).to_parquet(gdir / "labels.parquet")
    rc = T.main(["--gate", "nvidia/nemotron-3.5-super", "--gold-labels", str(gdir)])
    assert rc in (0, 1) and "best Claude" in capsys.readouterr().out
    assert T.main(["--gate", "z-ai/glm-5.3-flash", "--gold-labels", str(gdir)]) == 2
