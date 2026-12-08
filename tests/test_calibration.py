"""Tests for calibration.py on the committed expert sample (synthetic expert answers) and a synthetic one-goal run."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from markov_lean import calibration as K
from markov_lean import coherence_checks as CC
from markov_lean import judge
from test_context_control import make_steps

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "data" / "expert"


def expert_csv(tmp_path, noise=0.0, skip=0.0, seed=0):
    units = pd.read_csv(DESIGN / "design.csv", dtype=str)
    cons = dict(zip(units["item_i"], units["consensus_i"])) | dict(zip(units["item_j"], units["consensus_j"]))
    items = json.loads((DESIGN / "items.json").read_text())["items"]
    rng = np.random.default_rng(seed)
    rows = []
    for it in items:
        code, sk = cons[it["item"]], int(rng.random() < skip)
        if rng.random() < noise:
            code = rng.choice(["11", "26", "54", "05"])
        rows.append({"item": it["item"], "proof_id": it["proof_id"], "step": it["step"], "msc": "" if sk else code,
                     "unsure": int(rng.random() < 0.1), "skip": sk, "note": "", "seconds": 20, "labelled_at": ""})
    p = tmp_path / "labels.csv"
    pd.DataFrame(rows).to_csv(p, index=False)
    return p


def test_expert_agreeing_with_judges_changes_nothing(tmp_path):
    res = K.run_expert(DESIGN, expert_csv(tmp_path), out=tmp_path / "out", B=50, echo=lambda _: None)
    for k in ("all3", "head"):
        r = res["all"]["rho_wp"][k]
        assert abs(r["calibrated"] - r["judge"]) < 1e-9 and abs(r["calibrated_over_judge"] - 1) < 1e-9
    assert res["all"]["switch_precision"]["estimate"] == 1.0 and res["all"]["switch_recall"]["estimate"] == 1.0
    assert res["all"]["step_accuracy"]["consensus"]["agreement_all_items"] == 1.0
    assert abs(res["all"]["switch_rate"]["calibrated"] - res["all"]["switch_rate"]["judge"]) < 1e-12
    prev = pd.read_csv(tmp_path / "out" / "area_prevalence.csv")
    assert np.allclose(prev["judge_share"], prev["calibrated_share"])
    for f in ("REPORT.md", "summary.json", "pairs.csv", "items.csv"):
        assert (tmp_path / "out" / f).exists()


def test_noisy_expert_moves_the_estimate(tmp_path):
    res = K.run_expert(DESIGN, expert_csv(tmp_path, noise=0.2, skip=0.05), out=tmp_path / "out", B=50,
                       echo=lambda _: None)
    a = res["all"]
    assert a["switch_rate"]["calibrated"] > a["switch_rate"]["judge"]  # random errors add switches
    assert 0 < a["step_accuracy"]["consensus"]["agreement_all_items"] < 1
    assert res["items_skipped"] > 0
    assert all(v["usable"] <= v["drawn"] for v in a["usable_pairs"].values())
    lo, hi = a["rho_wp"]["all3"]["calibrated_ci"]
    assert lo <= a["rho_wp"]["all3"]["calibrated"] <= hi


def test_one_goal_analysis(tmp_path):
    steps = make_steps(n_proofs=30, n_steps=12)
    steps["state_before"] = [f"x : T\n⊢ goal {i % 4}" for i in range(len(steps))]
    sp = tmp_path / "steps.parquet"
    steps.to_parquet(sp)
    area = steps["tactic"].str[1:3]
    rows = []
    for j in (CC.HAIKU, CC.SONNET):
        rows += [{"proof_id": p, "step": s, "judge": j, "msc": a, "confidence": 0.9}
                 for p, s, a in zip(steps["proof_id"], steps["step"], area)]
    lab = pd.DataFrame(rows)
    lab.to_parquet(tmp_path / "claude.parquet")
    run = tmp_path / "run"
    run.mkdir()
    rng = np.random.default_rng(0)
    nim = []
    for cond, noise in (("batched", 0.0), ("one_goal", 0.25)):
        for p, s, a in zip(steps["proof_id"], steps["step"], area):
            nim.append({"proof_id": p, "step": s, "judge": f"nim/m#{cond}",
                        "msc": a if rng.random() > noise else "54", "confidence": 0.9})
    pd.DataFrame(nim).to_parquet(run / "labels.parquet")
    (run / "sample.json").write_text(json.dumps({"model": "m", "proof_ids": sorted(steps["proof_id"].unique())}))
    res = K.run_one_goal(run / "labels.parquet", str(sp), str(tmp_path / "claude.parquet"), out=tmp_path / "out",
                         B=100, echo=lambda _: None)
    r = res["all_common"]
    assert r["steps"] == len(steps)
    # one-goal noise adds switches the batched judge does not make
    assert r["paired"]["all3"]["batched/one_goal"]["ratio"] < 1
    assert "consensus/one_goal" in res["claude_consensus_common"]["paired"]["all3"]
    assert r["kappa"]["batched vs one_goal"]["agreement"] < 1
    assert (tmp_path / "out" / "REPORT.md").exists()
