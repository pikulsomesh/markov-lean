"""The goal-only second pass: its committed sample and its scoring."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from markov_lean import expert_labels as E
from markov_lean import goal_pass as G

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "data" / "expert"
GOAL = DESIGN / "goal_only" / "items.json"


def test_committed_goal_sample(tmp_path):
    d = json.loads(GOAL.read_text())
    units = pd.read_csv(DESIGN / "design.csv", dtype=str)
    first = {it["item"]: it for it in json.loads((DESIGN / "items.json").read_text())["items"]}
    sel = units[units["stratum"].isin(d["strata"])]
    assert d["mode"] == "goal" and d["pairs"] == len(sel)
    assert {it["source_item"] for it in d["items"]} == set(sel["item_i"]) | set(sel["item_j"])
    for it in d["items"]:
        assert it["item"].startswith("g") and it["item"] not in first   # never collides with the first pass
        assert not {"theorem", "statement", "msc", "consensus"} & set(it)  # goal and tactic only
        src = first[it["source_item"]]
        assert (it["proof_id"], it["step"], it["goal"], it["tactic"]) == (src["proof_id"], src["step"], src["goal"],
                                                                          src["tactic"])
    # reproducible
    again = E.sample_goal(DESIGN, tmp_path / "g", log=lambda _: None)
    assert again == d["items"]


def _labels(tmp_path, source: str) -> tuple[Path, Path]:
    units = pd.read_csv(DESIGN / "design.csv", dtype=str)
    cons = dict(zip(units["item_i"], units["consensus_i"])) | dict(zip(units["item_j"], units["consensus_j"]))
    first_items = json.loads((DESIGN / "items.json").read_text())["items"]
    rows = [{"item": it["item"], "proof_id": it["proof_id"], "step": it["step"], "msc": cons[it["item"]],
             "unsure": 0, "skip": 0, "note": "", "seconds": 3, "labelled_at": ""} for it in first_items]
    fp = tmp_path / "first.csv"
    pd.DataFrame(rows).to_csv(fp, index=False)
    gi = json.loads(GOAL.read_text())["items"]
    rng = np.random.default_rng(0)
    grow = []
    for it in gi:
        code = cons[it["source_item"]] if source == "judges" else rng.choice(["11", "26"])
        grow.append({"item": it["item"], "proof_id": it["proof_id"], "step": it["step"], "msc": code,
                     "unsure": 0, "skip": 0, "note": "", "seconds": 20, "labelled_at": ""})
    gp = tmp_path / "goal.csv"
    pd.DataFrame(grow).to_csv(gp, index=False)
    return fp, gp


def test_goal_pass_agreeing_with_judges_changes_nothing(tmp_path):
    fp, gp = _labels(tmp_path, "judges")
    res = G.run(gp, fp, DESIGN, GOAL, tmp_path / "out", B=40, echo=lambda _: None)
    assert res["agreement"]["goal_vs_consensus"]["agreement"] == 1.0
    assert res["agreement"]["goal_vs_first"]["agreement"] == 1.0
    e = res["estimates_goal_on_switch_pairs"]
    for k in ("all3", "head"):
        assert abs(e["rho_wp"][k]["calibrated"] - e["rho_wp"][k]["judge"]) < 1e-9
    assert all(v["goal_only"]["switch_share"] == 1.0 for v in res["switch_shares"].values())
    assert res["median_seconds_goal"] == 20
    for f in ("REPORT.md", "summary.json", "items.csv", "pairs.csv"):
        assert (tmp_path / "out" / f).exists()


def test_goal_pass_only_touches_switch_strata(tmp_path):
    fp, gp = _labels(tmp_path, "random")
    D = G.C.load_design(DESIGN)
    first, goal = G.C.read_expert(fp), G.read_goal(gp, GOAL)
    a, b = G.C.attach(D["units"], first), G.mixed_units(D["units"], first, goal)
    keep = ~D["units"]["stratum"].isin(E.GOAL_STRATA)
    assert (a.loc[keep, "g"].fillna(-1) == b.loc[keep, "g"].fillna(-1)).all()
    assert list(b.index) == list(D["units"].index)
