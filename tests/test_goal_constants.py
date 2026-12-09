"""Judge-free goal-constant areas: parsing Mathlib sources, reading goals, labelling steps."""
import numpy as np
import pandas as pd

from markov_lean import goal_constants as gc

LEAN = '''
/-- doc -/
namespace TopologicalSpace
variable {α : Type*}

/-- A basis -/
structure IsTopologicalBasis (s : Set (Set α)) : Prop where
  exists_subset_inter : ∀ t₁ ∈ s, True
  sUnion_eq : True

def generateFrom (g : Set (Set α)) : TopologicalSpace α := sorry

theorem not_indexed : True := trivial

end TopologicalSpace

@[to_additive "sum"]
def Finset.prod (s : Finset α) (f : α → β) : β := sorry

inductive Foo
  | bar
  | baz (n : ℕ)
'''


def test_parse_file_defs_fields_ctors_and_to_additive():
    got = dict(gc.parse_file(LEAN))
    assert got["TopologicalSpace.IsTopologicalBasis"] == "structure"
    assert got["TopologicalSpace.IsTopologicalBasis.exists_subset_inter"] == "field"
    assert got["TopologicalSpace.generateFrom"] == "def"
    assert "TopologicalSpace.not_indexed" not in got
    assert got["Finset.prod"] == "def" and got["Finset.sum"] == "def"
    assert got["Foo.bar"] == "ctor" and got["Foo.baz"] == "ctor"


def test_additive_name():
    assert gc.additive_name("MonoidHom", "@[to_additive]") == "AddMonoidHom"
    assert gc.additive_name("Finset.prod_comm", "@[to_additive]") == "Finset.sum_comm"
    assert gc.additive_name("Foo.mul_x", "@[to_additive add_y]") == "Foo.add_y"
    assert gc.additive_name("Foo.mul_x", "@[simp]") is None


def toy_index() -> pd.DataFrame:
    rows = [("TopologicalSpace.IsTopologicalBasis", "structure", "Mathlib/Topology/Bases.lean"),
            ("TopologicalSpace", "class", "Mathlib/Topology/Defs/Basic.lean"),
            ("Set.Finite", "def", "Mathlib/Data/Set/Finite.lean"),
            ("Real", "def", "Mathlib/Data/Real/Basic.lean"),
            ("Real.exp", "def", "Mathlib/Data/Complex/Exponential.lean"),
            ("MeasureTheory.Measure", "structure", "Mathlib/MeasureTheory/Measure/MeasureSpaceDef.lean"),
            ("MeasureTheory.integral", "def", "Mathlib/MeasureTheory/Integral/Bochner.lean"),
            ("Finset.sum", "def", "Mathlib/Algebra/BigOperators/Basic.lean"),
            ("Ring", "class", "Mathlib/Algebra/Ring/Defs.lean"),
            ("Foo.card", "def", "Mathlib/Data/Finset/Card.lean"),
            ("Bar.card", "def", "Mathlib/SetTheory/Cardinal/Basic.lean")]
    return pd.DataFrame(rows, columns=["name", "kind", "file"])


def test_resolve_tiers_and_overrides():
    lab = gc.Labeller(toy_index())
    assert lab.resolve("IsTopologicalBasis", ("TopologicalSpace",))[1:] == ("54", "open")
    assert lab.resolve("IsTopologicalBasis")[1:] == ("54", "suffix")
    assert lab.resolve("card")[2] == "ambiguous"                # 05 vs 03: no majority
    assert lab.name_area("Real.exp") == "26"                   # namespace override over the Complex file
    assert lab.name_area("Ring") is None                       # glue folder
    assert gc.Labeller(toy_index(), glue=True).name_area("Ring") == "16"
    assert gc.Labeller(toy_index(), strict=True).resolve("IsTopologicalBasis")[2] == "none"
    assert gc.Labeller(toy_index(), drop_folder="Topology").name_area("TopologicalSpace") is None


def test_split_state_locals_and_instances():
    st = "α : Type u\ninst✝ : TopologicalSpace α\ns t : Set α\n⊢ ∀ x ∈ s, IsTopologicalBasis t"
    hyps, targets, local = gc.split_state(st)
    assert {"α", "s", "t", "x", "inst✝"} <= local
    assert len(hyps) == 3 and targets == [" ∀ x ∈ s, IsTopologicalBasis t"]
    hyps2, _, _ = gc.split_state(st, drop_instances=True)
    assert len(hyps2) == 2


def test_label_steps_majority_and_ties():
    lab = gc.Labeller(toy_index())
    steps = pd.DataFrame({"proof_id": ["leandojo:TopologicalSpace.foo"] * 3, "step": [0, 1, 2], "state_before": [
        "s : Set ℝ\n⊢ IsTopologicalBasis s ∧ s.Finite",                       # 54 (IsTopologicalBasis) + 26 (ℝ): tie
        "μ : MeasureTheory.Measure ℝ\nf : ℝ → ℝ\n⊢ ∫ x, f x ∂μ = ∑ i ∈ s, rexp i",   # 28 x2, 26 x2, 05 x1
        "⊢ True"]})
    cs = gc.step_constants(steps, lab)
    labels, info = gc.label_steps(cs)
    assert labels[2] is None
    assert labels[0] in {"54", "26"} and bool(info.tie[0])
    assert labels[1] in {"28", "26"}
    first, _ = gc.label_steps(cs, tie="first")
    assert first[0] == "26"                                     # ℝ is printed first


def test_agreement_and_kappa():
    a = pd.Series(["11", "11", "54", None], dtype=object)
    b = pd.Series(["11", "26", "54", "54"], dtype=object)
    r = gc.agreement(a, b, n_boot=50, groups=np.array([0, 0, 1, 1]))
    assert r["n_both"] == 3 and abs(r["agreement"] - 2 / 3) < 1e-12
    assert gc.kappa(np.array(["a", "b"]), np.array(["a", "b"])) == 1.0
