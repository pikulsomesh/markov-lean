import json

import pandas as pd
import pytest

from markov_lean import folder_echo as fe
from markov_lean.premise_areas import AreaMap

H, S = fe.HAIKU, fe.SONNET


def _amap():
    return AreaMap({"NumberTheory": "11", "Topology": "54", "Logic": "03"}, frozenset({"Logic"}))


def _data():
    rows, lab = [], []
    # proof a: NumberTheory, consensus 11, 11, 54 (one switch away from the folder area)
    # proof b: Topology, consensus 54, 54
    # proof c: Logic (glue), consensus 03, 03
    # proof d: one consensus step only (not a headline proof)
    spec = {"a": ("Mathlib/NumberTheory/X.lean", [("11", "11"), ("11", "11"), ("54", "54")]),
            "b": ("Mathlib/Topology/Y.lean", [("54", "54"), ("54", "54"), ("54", "26")]),
            "c": ("Mathlib/Logic/Z.lean", [("03", "03"), ("03", "03")]),
            "d": ("Mathlib/Topology/W.lean", [("54", "54"), ("54", "11")])}
    for p, (f, labs) in spec.items():
        rows.append({"proof_id": p, "step": -1, "file_path": f})
        lab += [{"proof_id": p, "step": -1, "judge": H, "msc": "11"}, {"proof_id": p, "step": -1, "judge": S, "msc": "11"}]
        for i, (h, s) in enumerate(labs):
            rows.append({"proof_id": p, "step": i, "file_path": f})
            lab += [{"proof_id": p, "step": i, "judge": H, "msc": h}, {"proof_id": p, "step": i, "judge": S, "msc": s}]
    return pd.DataFrame(lab), pd.DataFrame(rows)


def test_step_table_and_headline():
    lab, st = _data()
    t = fe.step_table(lab, st)
    assert (t["step"] >= 0).all()
    assert list(t.loc[t.proof_id == "b", "consensus"]) == ["54", "54", ""]
    h = fe.headline(t)
    assert set(h["proof_id"]) == {"a", "b", "c"}
    assert len(h) == 7


def test_folder_area_glue():
    lab, st = _data()
    t = fe.step_table(lab, st)
    assert fe.add_folder_area(t, _amap()).set_index("proof_id")["folder_area"].loc["c"].isna().all()
    assert (fe.add_folder_area(t, _amap(), glue=True).set_index("proof_id")["folder_area"].loc["c"] == "03").all()


def test_analyse_counts():
    lab, st = _data()
    S = fe.analyse(fe.step_table(lab, st), _amap(), n_boot=50, seed=0)
    assert S["headline_proofs"] == 3 and S["headline_steps"] == 7
    m = S["maps"]["main"]
    assert m["proofs"] == 2 and m["steps"] == 5
    # consensus echoes on a:0, a:1 and b:0, b:1, not on a:2
    assert m["consensus"]["echo"] == pytest.approx(4 / 5)
    assert m["proof_level"]["dominant_is_folder"] == pytest.approx(1.0)
    assert m["proof_level"]["every_step_is_folder"] == pytest.approx(0.5)
    mv = m["moves"]
    assert mv["moves"] == 3 and mv["switches"] == 1 and mv["stays"] == 2
    assert mv["stay_in_folder_area"] == pytest.approx(1.0)
    assert mv["switch_leaving_folder_area"] == pytest.approx(1.0)
    # Sonnet on all its labels in a and b: a 11, 11, 54 and b 54, 54, 26 -> 4 of 6
    assert m["sonnet"]["echo"] == pytest.approx(4 / 6)
    g = S["maps"]["glue_kept"]
    assert g["proofs"] == 3 and g["consensus"]["echo"] == pytest.approx(6 / 7)


def test_run_writes_outputs(tmp_path, monkeypatch):
    lab, st = _data()
    lp, sp = tmp_path / "l.parquet", tmp_path / "s.parquet"
    lab.to_parquet(lp)
    st.to_parquet(sp)
    monkeypatch.setattr(fe.AreaMap, "load", classmethod(lambda cls, path=None: _amap()))
    fe.run(lp, sp, tmp_path / "out", expert=None, n_boot=20)
    s = json.loads((tmp_path / "out" / "summary.json").read_text())
    assert s["maps"]["main"]["consensus"]["steps"] == 5
    assert "Folder echo" in (tmp_path / "out" / "REPORT.md").read_text()
    assert (tmp_path / "out" / "by_area.csv").exists()


def test_expert_echo():
    _, st = _data()
    items = pd.DataFrame({"proof_id": ["a", "a", "b", "c"], "step": [0, 2, 0, 0],
                          "expert": [11, 11, 54, 3], "consensus": [11, 54, 54, 3]})
    x = fe.expert_echo(items, st, _amap())
    assert x["items"] == 3
    assert x["expert_echo"] == pytest.approx(1.0)
    assert x["consensus_echo"] == pytest.approx(2 / 3)
