"""Second-rater kit: the page carries no labels or proof ids, the order matches the page's JavaScript, and the
agreement analysis reads returned files."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from markov_lean import second_raters as sr

ROOT = Path(__file__).resolve().parents[1]
BLIND = ROOT / "data" / "expert" / "blind"
TEMPLATE = ROOT / "src" / "markov_lean" / "assets" / "second_rater.html"


def _items():
    return sr.kit_items(BLIND / "items.json")


def test_page_has_goals_only():
    items = _items()
    page = sr.render_page(TEMPLATE.read_text(encoding="utf-8"), sr.kit_data(items))
    assert "/*__KIT_DATA__*/" not in page
    for word in ("leandojo:", "proof_id", "haiku", "sonnet", "consensus"):
        assert word not in page
    blob = page.split("const KIT = ", 1)[1].split(";\nconst $", 1)[0]
    data = json.loads(blob.replace("<\\/", "</"))
    assert len(data["items"]) == 200 and set(data["items"][0]) == {"item", "goal"}
    assert len(data["codes"]) == 63


def test_order_matches_the_page():
    # pinned from the page itself (run in jsdom): rater code R1
    ids = [it["item"] for it in _items()]
    assert sr.seed_for("R1") == 1969293227
    assert sr.order_for(sr.seed_for("R1"), ids)[:5] == ["b111", "b009", "b142", "b030", "b064"]
    o2 = sr.order_for(sr.seed_for("R2"), ids)
    assert sorted(o2) == sorted(ids) and o2 != ids


def test_kappa():
    a = np.array(["11", "11", "54", "54"])
    assert sr.cohen_kappa(a, a) == 1.0
    assert sr.cohen_kappa(a, np.array(["11", "54", "11", "54"])) == pytest.approx(0.0)


def _write(path: Path, code: str, labels: dict[str, tuple[str, int, int]], items) -> None:
    ids = [it["item"] for it in items]
    seed = sr.seed_for(code)
    d = {"format": sr.FORMAT, "format_version": 1, "kit_id": sr.kit_id(items), "rater": code, "seed": seed,
         "order": sr.order_for(seed, ids), "exported_at": "2026-12-20T10:00:00Z",
         "labels": [{"item": k, "msc": m, "unsure": u, "cant_tell": c} for k, (m, u, c) in labels.items()]}
    path.write_text(json.dumps(d))


def test_analyse_with_two_raters(tmp_path):
    for f in ("items.json", "design.csv", "design.json", "labels.csv"):
        shutil.copy(BLIND / f, tmp_path / f)
    (tmp_path / "second_raters").mkdir()
    items = _items()
    e = pd.read_csv(BLIND / "labels.csv", dtype={"item": str, "msc": str})
    copy = {r.item: (r.msc, int(r.unsure), 0) for r in e.itertuples()}
    _write(tmp_path / "second_raters" / "second-rater-R1.json", "R1", copy, items)
    other = dict(copy)
    first = e.item.iloc[0]
    other[first] = ("", 0, 1)  # one can't tell
    _write(tmp_path / "second_raters" / "second-rater-R2.json", "R2", other, items)
    res = sr.analyse(tmp_path, B_boot=50, B_rate=200)
    assert res["raters"] == ["R1", "R2"] and res["warnings"] == []
    p = {(x["a"], x["b"]): x for x in res["pairs"]}
    assert p[("R1", "expert")]["all"]["p"] == 1.0 and p[("R1", "expert")]["all"]["kappa"] == pytest.approx(1.0)
    assert p[("R1", "R2")]["all"]["n"] == 199
    assert res["sources"]["R2"]["cant_tell"] == 1
    assert res["judges_identical"] and ("R1", "consensus") in p
    # the expert's own rate matches the blinded check
    assert res["switch_rate"]["expert"]["all"]["rate"] == pytest.approx(0.0509, abs=1e-3)
    assert "Agreement on the two-digit area" in sr.report(res)


def test_bad_file_is_refused(tmp_path):
    items = _items()
    f = tmp_path / "x.json"
    _write(f, "R1", {"b001": ("99", 0, 0)}, items)
    with pytest.raises(ValueError):
        sr.read_rater_file(f, items)
    _write(f, "R1", {"zzz": ("11", 0, 0)}, items)
    with pytest.raises(ValueError):
        sr.read_rater_file(f, items)


def _sheet_kit():
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import rater_sheet_kit

    return rater_sheet_kit


def test_answers_sheet_round_trip(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from markov_lean import msc

    rk = _sheet_kit()
    items = _items()
    path = tmp_path / "3-answers.xlsx"
    rk.build_sheet(path, msc, [it["item"] for it in items], sr.kit_id(items))
    wb = openpyxl.load_workbook(path)
    ws = wb["Answers"]
    assert ws.protection.sheet and not ws["C5"].protection.locked and ws["A5"].protection.locked
    assert ws["A5"].value == "001" and ws["B204"].value == "goal-200.png"
    ws["B1"] = "r7"
    ws["C5"] = "11 Number theory"     # picked from the list
    ws["C6"] = "5"                     # typed digit
    ws["D6"] = "yes"
    ws["E7"] = "yes"                   # can't tell
    ws["C8"] = 54                      # number typed into a cell
    ws["C9"] = "28 Measure and integration"
    ws["E9"] = "yes"                   # both: the area is used, with a warning
    wb.save(path)
    rater, t, warn = sr.read_rater_sheet(path, items)
    assert rater == "R7"
    got = {r.item: (r.msc, r.unsure, r.skip) for r in t.itertuples()}
    assert got == {"b001": ("11", 0, 0), "b002": ("05", 1, 0), "b003": ("", 0, 1), "b004": ("54", 0, 0),
                   "b005": ("28", 0, 0)}
    assert any("area and can't tell" in w for w in warn) and any("5 of 200" in w for w in warn)
    ws["C10"] = "Number theory"         # words only: refused
    wb.save(path)
    with pytest.raises(ValueError):
        sr.read_rater_sheet(path, items)


def test_goal_picture(tmp_path):
    pytest.importorskip("PIL")
    pytest.importorskip("fontTools")
    rk = _sheet_kit()
    try:
        fonts = rk.Fonts(22)
    except (RuntimeError, IndexError):
        pytest.skip("DejaVu fonts not installed")
    goal = next(it["goal"] for it in _items() if it["item"] == "b003")
    rk.render_goal(goal, "003", 200, fonts, tmp_path / "goal-003.png")
    from PIL import Image

    im = Image.open(tmp_path / "goal-003.png")
    assert im.size[0] == 1500 and im.size[1] > 600
