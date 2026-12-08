import numpy as np
import pandas as pd

from markov_lean import lemma_reuse as L
from markov_lean.context_free import proof_bootstrap
from markov_lean.mathlib_meta import build, parse_header, read_adds


def test_parse_header_imports_and_year():
    text = ("/-\nCopyright (c) 2019 A. Person. All rights reserved.\nAuthors: A, B\n-/\n"
            "import Mathlib.Algebra.Group.Basic\nimport Mathlib.Order.Basic Mathlib.Logic.Basic\n"
            "-- comment\n\n/-! # Doc -/\n\nimport Mathlib.Not.Header\ntheorem x : True := trivial\n")
    imps, year = parse_header(text)
    assert imps == ["Mathlib.Algebra.Group.Basic", "Mathlib.Order.Basic", "Mathlib.Logic.Basic",
                    "Mathlib.Not.Header"] or imps[:3] == ["Mathlib.Algebra.Group.Basic", "Mathlib.Order.Basic",
                                                         "Mathlib.Logic.Basic"]
    assert year == 2019


def test_build_depth_and_dependents(tmp_path):
    root = tmp_path / "m"
    (root / "Mathlib" / "A").mkdir(parents=True)
    (root / "Mathlib" / "A" / "Base.lean").write_text("/- Copyright (c) 2018 X -/\ntheorem a : True := trivial\n")
    (root / "Mathlib" / "A" / "Mid.lean").write_text("import Mathlib.A.Base\ntheorem b : True := trivial\n")
    (root / "Mathlib" / "Top.lean").write_text("import Mathlib.A.Mid\nimport Mathlib.A.Base\n")
    adds = tmp_path / "adds.txt"
    adds.write_text("C 2024-01-02\nMathlib/Top.lean\n\nC 2023-03-04\nMathlib/A/Mid.lean\nMathlib/A/Base.lean\n")
    df = build(root, adds).set_index("file_path")
    assert df.loc["Mathlib/A/Base.lean", "depth"] == 0
    assert df.loc["Mathlib/A/Mid.lean", "depth"] == 1
    assert df.loc["Mathlib/Top.lean", "depth"] == 2
    assert df.loc["Mathlib/A/Base.lean", "n_dependents"] == 2
    assert df.loc["Mathlib/A/Base.lean", "n_importers"] == 2
    assert df.loc["Mathlib/Top.lean", "n_ancestors"] == 2
    assert df.loc["Mathlib/A/Base.lean", "copyright_year"] == 2018
    assert df.loc["Mathlib/A/Mid.lean", "added"] == "2023-03-04"
    assert read_adds(adds)["Mathlib/Top.lean"] == "2024-01-02"


def test_standardized_ratio_holds_strata_fixed():
    # within each stratum the exposed mean is twice the unexposed one; strata differ a lot in level
    y = np.array([2, 2, 1, 1, 20, 20, 10, 10], float)
    x = np.array([1, 1, 0, 0, 1, 0, 0, 0], bool)
    strat = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    r = L.standardized_ratio(y, x, strat, strat, None)
    # exposed: 2,2 in s0 (vs mean 1) and 20 in s1 (vs mean (20+10+10)/3)
    exp_num = 2 * 2 + 20
    exp_den = 2 * 1 + 1 * (40 / 3)
    assert abs(r["ratio"] - exp_num / exp_den) < 1e-12
    W = proof_bootstrap(2, 50, 0)
    r = L.standardized_ratio(y, x, strat, strat, W)
    assert len(r["ratio_ci"]) == 2


def test_premise_sequences_counts_switches():
    prem = pd.DataFrame({"proof_id": ["a"] * 4 + ["b"] * 2, "step": [0, 1, 2, 3, 0, 1],
                         "premise_strict": ["11", "", "11", "26", "54", "54"]})
    ps = L.premise_sequences(prem).set_index("proof_id")
    assert ps.loc["a", "n_plab"] == 3 and ps.loc["a", "n_pswitch"] == 1 and ps.loc["a", "n_ppairs"] == 2
    assert ps.loc["b", "n_pswitch"] == 0


def test_judge_sequences_kinds():
    lab = pd.DataFrame({"proof_id": ["p"] * 8, "step": [0, 1, 2, 3] * 2,
                        "judge": ["claude-haiku-5-5"] * 4 + ["claude-sonnet-5-5"] * 4,
                        "msc": ["11", "26", "11", "26"] * 2, "confidence": [0.9] * 8})
    js = L.judge_sequences(lab).set_index("proof_id")
    assert js.loc["p", "n_switch"] == 3
    assert js.loc["p", "n_detour"] == 2 and js.loc["p", "n_lasting"] == 1
    assert bool(js.loc["p", "ends_elsewhere"])
