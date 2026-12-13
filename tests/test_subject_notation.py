"""Tags and classes of markov_lean.subject_notation on hand-made goals (no data files needed)."""
import pandas as pd

from markov_lean.subject_notation import carry_labels, classify, jaccard, main_goal, name_family


def test_name_family_by_name_and_folder():
    assert name_family("Filter.Tendsto", ["Mathlib/Order/Filter/Defs.lean"]) == "filter"
    assert name_family("nhds", ["Mathlib/Topology/Defs/Filter.lean"]) == "filter"
    assert name_family("MeasureTheory.integral", ["Mathlib/MeasureTheory/Integral/Bochner.lean"]) == "measure"
    assert name_family("Norm.norm", ["Mathlib/Analysis/Normed/Group/Basic.lean"]) == "norm"
    assert name_family("Continuous", ["Mathlib/Topology/Defs/Basic.lean"]) == "topology"
    assert name_family("deriv", ["Mathlib/Analysis/Calculus/Deriv/Basic.lean"]) is None
    assert name_family("ContinuousLinearMap", ["Mathlib/Topology/Algebra/Module/LinearMap.lean"]) is None


def test_classify():
    # number system changes: subject, whatever the vocabulary does
    assert classify("", "filter", "Nat", "Real", None, None, True) == "subject"
    # object areas both known and different: subject
    assert classify("", "", "Real", "Real", "26", "28", True) == "subject"
    # vocabulary changes over the same objects: notation only
    assert classify("measure", "", "Real", "Real", "26", "26", True) == "notation"
    assert classify("norm", "", "", "", None, None, True) == "notation"
    # vocabulary changes but the objects differ: a new goal
    assert classify("norm", "measure", "", "", None, None, False) == "new_goal"
    # nothing tagged changes
    assert classify("filter", "filter", "Real", "Real", "26", None, True) == "no_change"
    assert classify("filter", "filter", "Real", "Real", None, None, False) == "new_goal"


def test_jaccard_and_main_goal():
    assert jaccard("f x", "f x") == 1.0
    assert jaccard("", "") == 1.0
    assert abs(jaccard("f x y", "f z") - 0.25) < 1e-12
    st = "x : ℝ\n⊢ 0 ≤ x\n\ny : ℕ\n⊢ y = y"
    assert main_goal(st) == "x : ℝ\n⊢ 0 ≤ x"


def test_carry_labels_chain():
    st = pd.DataFrame({"proof_id": ["p"] * 4, "step": [0, 1, 2, 3], "area": ["26", "28", "54", "54"]})
    drop = pd.DataFrame({"proof_id": ["p", "p"], "step": [0, 1]})
    assert list(carry_labels(st, "area", drop)) == ["26", "26", "26", "54"]
