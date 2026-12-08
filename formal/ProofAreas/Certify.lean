import ProofAreas.Shuffle

/-!
# Computing the statistics on lists, and why that computes the specification

The definitions in `ProofAreas.Basic` are stated for sequences `Fin n → α`, which is the form the
theorems need. To evaluate them on the paper's data, this file gives list versions that the
kernel can run (`switchesL`, `samePairsL`, `rawRatio`) and proves that they agree with the
specification (`switches_get`, `samePairs_get`, `rawRatio_eq`). A certificate about `rawRatio`
on a data list is therefore a statement about the raw coherence ratio
`ρ = s̄ / s̄_shuf` of the specification, with the shuffle mean in its closed form, which
`ProofAreas.shuffleMean_switchRate` proves equal to the expectation under the shuffle.
-/

open Finset

namespace ProofAreas

variable {α : Type*} [DecidableEq α]

/-- Number of switches of a list. -/
def switchesL : List α → ℕ
  | a :: b :: t => (if a = b then 0 else 1) + switchesL (b :: t)
  | _ => 0

/-- `Σ_i (n_{y_i} - 1)`, the number of ordered pairs of distinct positions with equal entries. -/
def samePairsL (l : List α) : ℕ := (l.map fun a => l.count a - 1).sum

/-- Switch rate of a list. -/
def switchRateL (l : List α) : ℚ := (switchesL l : ℚ) / ((l.length : ℚ) - 1)

/-- Closed-form shuffle rate of a list. -/
def shuffleRateL (l : List α) : ℚ :=
  1 - (samePairsL l : ℚ) / ((l.length : ℚ) * ((l.length : ℚ) - 1))

/-- Raw coherence ratio of a list of proofs: mean switch rate over mean shuffle rate (the two
means share the denominator, the number of proofs). -/
def rawRatio (ps : List (List α)) : ℚ :=
  (ps.map switchRateL).sum / (ps.map shuffleRateL).sum

/-- Mean switch rate over the proofs. -/
def meanSwitchRate (ps : List (List α)) : ℚ := (ps.map switchRateL).sum / ps.length

/-- Mean closed-form shuffle rate over the proofs. -/
def meanShuffleRate (ps : List (List α)) : ℚ := (ps.map shuffleRateL).sum / ps.length

/-! ### Agreement with the specification -/

lemma switches_succ {m : ℕ} (y : Fin (m + 2) → α) :
    switches y = (if y 0 = y 1 then 0 else 1) + switches (fun i : Fin (m + 1) => y i.succ) := by
  unfold switches
  show (∑ t : Fin (m + 1), if y (lagPair (m + 2) 1 t).1 = y (lagPair (m + 2) 1 t).2 then 0 else 1)
    = _
  rw [Fin.sum_univ_succ]
  rfl

theorem switches_get (l : List α) : switches l.get = switchesL l := by
  match l with
  | [] => rfl
  | [a] => rfl
  | a :: b :: t =>
    have ih := switches_get (b :: t)
    rw [show switchesL (a :: b :: t) = (if a = b then 0 else 1) + switchesL (b :: t) from rfl,
      ← ih]
    exact switches_succ (m := t.length) (a :: b :: t).get

lemma count_get (l : List α) (x : α) : count l.get x = l.count x := by
  induction l with
  | nil => simp [count]
  | cons a t ih =>
    rw [count_eq_sum] at ih ⊢
    show (∑ i : Fin (t.length + 1), if (a :: t).get i = x then 1 else 0) = _
    rw [Fin.sum_univ_succ]
    simp only [List.get_eq_getElem, Fin.val_zero, List.getElem_cons_zero, Fin.val_succ,
      List.getElem_cons_succ] at ih ⊢
    rw [ih, List.count_cons]
    by_cases h : a = x <;> simp [h, add_comm]

omit [DecidableEq α] in
lemma sum_get (l : List α) (g : α → ℕ) : ∑ i : Fin l.length, g (l.get i) = (l.map g).sum := by
  conv_rhs => rw [← List.ofFn_get l]
  rw [List.map_ofFn, List.sum_ofFn]
  rfl

theorem samePairs_get (l : List α) : samePairs l.get = samePairsL l := by
  rw [samePairs_eq_sum_count, samePairsL, ← sum_get]
  simp_rw [count_get]

theorem switchRateL_eq (l : List α) : switchRateL l = switchRate l.get := by
  simp [switchRateL, switchRate, switches_get]

theorem shuffleRateL_eq (l : List α) : shuffleRateL l = shuffleRate l.get := by
  simp [shuffleRateL, shuffleRate, samePairs_get]

/-- For every proof with at least two labelled steps, `shuffleRateL` is the expected switch rate
when its labels are put in uniformly random order. -/
theorem shuffleRateL_eq_shuffleMean (l : List α) (hl : 2 ≤ l.length) :
    shuffleRateL l = shuffleMean switchRate l.get := by
  rw [shuffleRateL_eq, shuffleMean_switchRate _ hl]

/-- The certified ratio is the specification's ratio: mean switch rate over mean expected switch
rate under the within-proof shuffle. -/
theorem rawRatio_eq (ps : List (List α)) (hps : ∀ l ∈ ps, 2 ≤ l.length) :
    rawRatio ps = (ps.map fun l => switchRate l.get).sum /
      (ps.map fun l => shuffleMean switchRate l.get).sum := by
  unfold rawRatio
  congr 1
  · exact congrArg List.sum (List.map_congr_left fun l _ => switchRateL_eq l)
  · exact congrArg List.sum (List.map_congr_left fun l hl => shuffleRateL_eq_shuffleMean l (hps l hl))

end ProofAreas
