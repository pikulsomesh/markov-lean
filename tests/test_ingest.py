"""The ingest step that turns an incoming result into paper/numbers/<result>.tex and a diff report."""

import json
from pathlib import Path

import pytest

from markov_lean import ingest as I


def test_formatting():
    assert I.fnum(0.0456) == "0.046"
    assert I.fnum(1234.5, 1) == "1{,}234.5"
    assert I.fnum(0.031, 3, signed=True) == r"\ensuremath{+0.031}"
    assert I.fnum(-0.5, 2) == r"\ensuremath{-0.50}"
    assert I.fnum(None) == I.TBD and I.fnum(float("nan")) == I.TBD and I.fnum("x") == I.TBD
    assert I.fint(5756) == "5{,}756"
    assert I.fpct(0.771) == "77.1" and I.fpct(None) == I.TBD
    assert I.plain(r"\ensuremath{-0.50}") == "-0.50" and I.plain("1{,}234") == "1,234"
    assert I.camel("claude-haiku-5-5") == "ClaudeHaiku"
    assert I.judge_short("nvidia_nemotron-3.5-super") == "Nem" and I.judge_short("z-ai_glm-5.3-flash") == "GLM"


def test_macro_names_are_letters_only_and_unique():
    m = I.Macros("resT")
    m.ci("Rate", 0.1, [0.05, 0.2])
    assert list(m.items) == ["resTRate", "resTRateLo", "resTRateHi"]
    with pytest.raises(ValueError):
        m.num("Rate", 1)
    with pytest.raises(ValueError):
        m.num("Rate2", 1)


def test_tex_round_trip(tmp_path):
    m = I.Macros("resT")
    m.num("A", 0.5, note="a note")
    m.text("B", None)
    m.ci("C", -0.2, [-0.4, 0.1], signed=True)
    f = tmp_path / "t.tex"
    f.write_text(m.tex("t", "src"))
    assert I.read_tex(f) == {k: v["value"] for k, v in m.items.items()}


def test_typed_in_finds_ci_triples_and_long_numbers(tmp_path):
    (tmp_path / "sections").mkdir()
    (tmp_path / "sections" / "a.tex").write_text(
        "rate 0.046 [0.014, 0.089] here\n% 0.046 [0.014, 0.089] in a comment\nagree 77.1\\% and 1{,}551 steps\n"
        "short 0.63 alone\n")
    assert I.typed_in(tmp_path, "0.046", "0.014", "0.089") == ["sections/a.tex:1"]
    assert I.typed_in(tmp_path, "77.1") == ["sections/a.tex:3"]
    assert I.typed_in(tmp_path, "1{,}551") == ["sections/a.tex:3"]
    assert I.typed_in(tmp_path, "0.63") == []  # too short to match alone
    assert I.typed_in(tmp_path, I.TBD) == []


def _expert_summary(rate):
    return {"items_labelled": 301, "items_in_sample": 300, "items_unsure": 47, "items_skipped": 2,
            "minutes_spent": 18.8, "median_seconds_per_item": 3.3,
            "all": {"step_accuracy": {"consensus": {"agreement_all_items": 0.771, "kappa_all_items": 0.755}},
                    "switch_rate": {"judge": 0.109, "judge_ci": [0.09, 0.13], "calibrated": rate,
                                    "calibrated_ci": [0.014, 0.089]}}}


def test_numbers_writes_tex_and_reports_moves(tmp_path):
    paper, out, src = tmp_path / "paper", tmp_path / "out", tmp_path / "src"
    (paper / "sections").mkdir(parents=True)
    (paper / "sections" / "x.tex").write_text("calibrated 0.046 [0.014, 0.089].\n")
    src.mkdir()
    (src / "summary.json").write_text(json.dumps(_expert_summary(0.046)))
    I.numbers("expert", src, paper, out, echo=lambda s: None)
    tex = I.read_tex(paper / "numbers" / "expert.tex")
    assert tex["resExpSwitchCal"] == "0.046" and tex["resExpItems"] == "301"
    assert tex["resExpAgreeOneGoal"] == I.TBD
    assert "numbers/expert.tex" in (paper / "numbers" / "all.tex").read_text()
    assert "sections/x.tex:1" in (out / "expert" / "DIFF.md").read_text()

    (src / "summary.json").write_text(json.dumps(_expert_summary(0.050)))
    stats = I.numbers("expert", src, paper, out, echo=lambda s: None)
    assert stats["moved"] == ["resExpSwitchCal"]
    report = (out / "expert" / "DIFF.md").read_text()
    assert "| `\\resExpSwitchCal` | 0.046 | 0.050 | sections/x.tex:1 |" in report


def test_simulated_inputs_never_reach_the_paper(tmp_path):
    paper, out, src = tmp_path / "paper", tmp_path / "out", tmp_path / "src"
    src.mkdir()
    (src / "summary.json").write_text(json.dumps(_expert_summary(0.046)))
    (src / "SIMULATED").write_text("test\n")
    I.numbers("expert", src, paper, out, echo=lambda s: None)
    assert not (paper / "numbers").exists()
    assert (out / "expert" / "expert.tex").exists()
    assert json.loads((out / "expert" / "numbers.json").read_text())["simulated"] is True


def test_missing_inputs_give_tbd_not_errors(tmp_path):
    for name in I.NAMES:
        m = I.EXTRACT[name](tmp_path / "nothing")
        assert all(v["value"] == I.TBD for v in m.items.values() if v["raw"] is None)
        if name != "ai-cases":  # ai-cases names its macros after the analyses it finds, so none here
            assert m.items and all(k.isalpha() for k in m.items)


def test_lands_names_every_result():
    assert set(I.LANDS) == set(I.NAMES) == set(I.EXTRACT)


def test_text_macros_escape_latex_specials():
    m = I.Macros("resT")
    m.text("P", "navier_stokes, euler")
    assert m.items["resTP"]["value"] == r"navier\_stokes, euler"


def test_not_estimable_ratios_never_print_raw_values():
    m = I.Macros("resT")
    m.rho("Rho", {"calibrated": 223.89, "calibrated_ci": [-500.0, 900.0], "estimable": False}, note="x")
    assert [v["value"] for v in m.items.values()] == [I.NE] * 3
    assert m.items["resTRho"]["raw"] == 223.89
    m.rho("Ok", {"calibrated": 0.63, "calibrated_ci": [0.06, 2.65], "estimable": True})
    assert m.items["resTOk"]["value"] == r"\ensuremath{+0.63}"


def test_haiku_search_macros(tmp_path):
    src = tmp_path / "reports"
    (src / "pooled").mkdir(parents=True)
    (src / "pooled" / "report.json").write_text(json.dumps({
        "paired_goals": 1032, "statement_errors": 25,
        "arms": {"lm": {"solved": 156, "rate": 0.1512},
                 "classifier_l0.3": {"solved": 155, "rate": 0.1502, "minus_lm": -0.001, "ci95": [-0.0029, 0.0009],
                                     "only_this_arm": 0, "only_lm": 1, "mcnemar_p": 1.0}},
        "order_matters": {"goals": 402, "lm": 90, "classifier_l0.3": 89}, "cost": {"usd": 8.211}}))
    (src / "pnt").mkdir()
    (src / "pnt" / "report.json").write_text(json.dumps({"paired_goals": 195, "statement_errors": 5,
                                                         "arms": {"lm": {"solved": 50},
                                                                  "classifier_l0.3": {"solved": 50}}}))
    (src / "run.env").write_text("# c\nEXPANSIONS=64\nWALL_TIME=400\n")
    m = I.haiku_search_macros(src).items
    assert m["resHSGoals"]["value"] == "1{,}032" and m["resHSGain"]["value"] == r"\ensuremath{-0.1}"
    assert m["resHSGainLo"]["value"] == r"\ensuremath{-0.3}" and m["resHSGainHi"]["value"] == r"\ensuremath{+0.1}"
    assert m["resHSLmPnt"]["value"] == "50" and m["resHSExpansions"]["value"] == "64"
    assert m["resHSRoomGoals"]["value"] == "402" and m["resHSUsd"]["value"] == "8.21"
    assert m["resHSGoalsEuler"]["value"] == I.TBD  # a case with no report stays a dash
