"""The blinded expert pass: the shipped design, the stdlib labelling server and the analysis."""
from __future__ import annotations

import csv
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from markov_lean import blind_check

ROOT = Path(__file__).resolve().parents[1]
BLIND = ROOT / "data" / "expert" / "blind"


def test_shipped_items_show_only_the_goal():
    d = json.loads((BLIND / "items.json").read_text())
    assert d["mode"] == "blind"
    assert len(d["items"]) == 200
    for it in d["items"]:
        assert set(it) == {"item", "proof_id", "step", "goal"}
    design = json.loads((BLIND / "design.json").read_text())
    assert design["strata"]["A1"]["n"] == 50 and design["strata"]["A0"]["n"] == 50


def _server():
    spec = importlib.util.spec_from_file_location("blind_labels", ROOT / "scripts" / "blind_labels.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_clean_row_checks_codes(tmp_path):
    bl = _server()
    items = {"b001": {"proof_id": "p", "step": 3}}
    msc = bl._msc()
    row = bl.clean_row({"item": "b001", "msc": "5"}, items, msc)
    assert row["msc"] == "05" and row["skip"] == 0
    assert bl.clean_row({"item": "b001", "skip": True}, items, msc)["msc"] == ""
    with pytest.raises(ValueError):
        bl.clean_row({"item": "b001", "msc": "99"}, items, msc)
    with pytest.raises(ValueError):
        bl.clean_row({"item": "zzz", "msc": "11"}, items, msc)
    p = tmp_path / "labels.csv"
    bl.write_labels({"b001": row}, ["b001"], p)
    assert bl.read_labels(p)["b001"]["msc"] == "05"


def _copy_design(tmp_path: Path) -> Path:
    d = tmp_path / "blind"
    d.mkdir()
    for f in ("design.csv", "design.json"):
        shutil.copy(BLIND / f, d / f)
    return d


def _write_labels(d: Path, rule) -> None:
    import pandas as pd

    units = pd.read_csv(d / "design.csv", dtype=str)
    rows = {}
    for u in units.itertuples():
        for side in ("i", "j"):
            item = getattr(u, f"item_{side}")
            rows[item] = {"item": item, "proof_id": u.proof_id, "step": getattr(u, f"step_{side}"),
                          "msc": rule(getattr(u, f"consensus_{side}")), "unsure": 0, "skip": 0, "note": "",
                          "seconds": 1, "labelled_at": "x"}
    with open(d / "labels.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(next(iter(rows.values()))))
        w.writeheader()
        w.writerows(rows.values())


def test_agreeing_expert_reproduces_the_judges(tmp_path):
    d = _copy_design(tmp_path)
    _write_labels(d, lambda c: c)
    res = blind_check.analyse(d, B=500)
    assert res["agreement"]["all"]["consensus"][0] == 1.0
    c = res["corrected"]
    assert c["confirm_A1"][0] == 1.0 and c["switch_in_A0"][0] == 0.0
    assert abs(c["rate"] - res["judge_switch_rate"]) < 1e-12
    assert "corrected switch rate" in blind_check.report(res)


def test_constant_expert_sees_no_switches(tmp_path):
    d = _copy_design(tmp_path)
    _write_labels(d, lambda c: "11")
    res = blind_check.analyse(d, B=500)
    assert res["corrected"]["rate"] == 0.0


def test_no_labels_yet(tmp_path):
    d = _copy_design(tmp_path)
    res = blind_check.analyse(d, B=100)
    assert res["labelled"] == 0 and res["corrected"]["rate"] is None
    assert "not enough labelled pairs" in blind_check.report(res)
