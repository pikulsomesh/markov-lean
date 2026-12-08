import Mathlib.Data.Fintype.Perm
import Mathlib.Algebra.BigOperators.Fin
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.BigOperators.Field
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Linarith

/-!
# Area sequences and switches

The labelled steps of one proof, in order, form a sequence `y : Fin n → α` of areas
(two-digit MSC classes in the paper; any type with decidable equality here). A *move* is a
pair of consecutive labelled steps `(t, t + 1)`, and a *switch* is a move whose two steps
have different areas.

Main definitions (the paper's notation in brackets):

* `ProofAreas.switches y` — number of switches `S_p`;
* `ProofAreas.count y a` — number of steps in area `a`, `n_{p,a}`;
* `ProofAreas.samePairs y` — ordered pairs of distinct steps that share an area,
  `Σ_a n_{p,a} (n_{p,a} - 1)`;
* `ProofAreas.switchRate y` — `s_p = S_p / (L_p - 1)`;
* `ProofAreas.shuffleRate y` — `1 - Σ_a n_{p,a}(n_{p,a}-1) / (L_p (L_p - 1))`, the closed form
  of the expected switch rate under a within-proof shuffle (proved in `ProofAreas.Shuffle`).
-/

open Finset

namespace ProofAreas

variable {α : Type*} [DecidableEq α]

/-- The pair of positions `(t, t + k)` for `t < n - k`: the `t`-th pair at lag `k`. -/
def lagPair (n k : ℕ) (t : Fin (n - k)) : Fin n × Fin n :=
  (⟨t.val, by have := t.isLt; omega⟩, ⟨t.val + k, by have := t.isLt; omega⟩)

lemma lagPair_ne {n k : ℕ} (hk : 1 ≤ k) (t : Fin (n - k)) :
    (lagPair n k t).1 ≠ (lagPair n k t).2 := by
  simp only [lagPair, ne_eq, Fin.mk.injEq]; omega

/-- Number of pairs at lag `k` whose two steps share an area. -/
def lagStays {n : ℕ} (k : ℕ) (y : Fin n → α) : ℕ :=
  ∑ t : Fin (n - k), if y (lagPair n k t).1 = y (lagPair n k t).2 then 1 else 0

/-- Number of switches `S = Σ_t 1[y_t ≠ y_{t+1}]` over the `n - 1` moves of the sequence. -/
def switches {n : ℕ} (y : Fin n → α) : ℕ :=
  ∑ t : Fin (n - 1), if y (lagPair n 1 t).1 = y (lagPair n 1 t).2 then 0 else 1

/-- Number of steps in area `a`. -/
def count {n : ℕ} (y : Fin n → α) (a : α) : ℕ := #{i | y i = a}

/-- Ordered pairs `(i, j)` of distinct steps that share an area. -/
def samePairs {n : ℕ} (y : Fin n → α) : ℕ :=
  ∑ i, ∑ j, if i ≠ j ∧ y i = y j then 1 else 0

/-- The switch rate `s = S / (n - 1)`. -/
noncomputable def switchRate {n : ℕ} (y : Fin n → α) : ℚ := (switches y : ℚ) / ((n : ℚ) - 1)

/-- Closed form of the expected switch rate when the sequence is put in uniformly random
order: `1 - Σ_a n_a (n_a - 1) / (n (n - 1))`. -/
noncomputable def shuffleRate {n : ℕ} (y : Fin n → α) : ℚ :=
  1 - (samePairs y : ℚ) / ((n : ℚ) * ((n : ℚ) - 1))

/-- Whether the proof switches area at least once (`h_p`). -/
def hasSwitch {n : ℕ} (y : Fin n → α) : Prop := 0 < switches y

lemma switches_add_lagStays {n : ℕ} (y : Fin n → α) : switches y + lagStays 1 y = n - 1 := by
  unfold switches lagStays
  rw [← sum_add_distrib]
  have : ∀ t : Fin (n - 1),
      ((if y (lagPair n 1 t).1 = y (lagPair n 1 t).2 then 0 else 1) +
        (if y (lagPair n 1 t).1 = y (lagPair n 1 t).2 then 1 else 0) : ℕ) = 1 := by
    intro t; split_ifs <;> rfl
  simp only [this, sum_const, card_univ, Fintype.card_fin, smul_eq_mul, mul_one]

lemma switches_le {n : ℕ} (y : Fin n → α) : switches y ≤ n - 1 := by
  have := switches_add_lagStays y; omega

lemma count_eq_sum {n : ℕ} (y : Fin n → α) (a : α) :
    count y a = ∑ i, if y i = a then 1 else 0 := by
  unfold count; rw [card_filter]

/-- `Σ_{i ≠ j} 1[y_i = y_j] = Σ_i (n_{y_i} - 1)`. -/
lemma samePairs_eq_sum_count {n : ℕ} (y : Fin n → α) :
    samePairs y = ∑ i, (count y (y i) - 1) := by
  unfold samePairs count
  refine sum_congr rfl fun i _ => ?_
  rw [← card_filter]
  have hmem : i ∈ ({j | y j = y i} : Finset (Fin n)) := by simp
  rw [← card_erase_of_mem hmem]
  congr 1
  ext j
  simp only [ne_eq, mem_filter, mem_univ, true_and, mem_erase]
  constructor
  · rintro ⟨h1, h2⟩; exact ⟨fun h => h1 h.symm, h2.symm⟩
  · rintro ⟨h1, h2⟩; exact ⟨fun h => h1 h.symm, h2.symm⟩

/-- The paper's form: `Σ_{i ≠ j} 1[y_i = y_j] = Σ_a n_a (n_a - 1)`, the sum running over the
areas that occur. -/
lemma samePairs_eq_sum_areas {n : ℕ} (y : Fin n → α) :
    samePairs y = ∑ a ∈ univ.image y, count y a * (count y a - 1) := by
  rw [samePairs_eq_sum_count, ← sum_fiberwise_of_maps_to (g := y) (t := univ.image y)
    (fun i _ => mem_image_of_mem y (mem_univ i))]
  refine sum_congr rfl fun a _ => ?_
  rw [sum_congr rfl (g := fun _ => count y a - 1) (fun i hi => by
    rw [(mem_filter.1 hi).2])]
  simp [count]

/-! ### Relabelling the steps -/

lemma count_comp_perm {n : ℕ} (y : Fin n → α) (σ : Equiv.Perm (Fin n)) (a : α) :
    count (y ∘ σ) a = count y a := by
  rw [count_eq_sum, count_eq_sum]
  exact Equiv.sum_comp σ (fun i => if y i = a then 1 else 0)

lemma samePairs_comp_perm {n : ℕ} (y : Fin n → α) (σ : Equiv.Perm (Fin n)) :
    samePairs (y ∘ σ) = samePairs y := by
  unfold samePairs
  simp only [Function.comp_apply]
  have h : ∀ i j : Fin n, (if i ≠ j ∧ y (σ i) = y (σ j) then 1 else 0 : ℕ) =
      if σ i ≠ σ j ∧ y (σ i) = y (σ j) then 1 else 0 := by
    intro i j; simp [σ.injective.ne_iff]
  simp_rw [h]
  rw [Equiv.sum_comp σ (fun a => ∑ j, if a ≠ σ j ∧ y a = y (σ j) then 1 else 0)]
  refine sum_congr rfl fun a _ => ?_
  exact Equiv.sum_comp σ (fun b => if a ≠ b ∧ y a = y b then 1 else 0)

lemma shuffleRate_comp_perm {n : ℕ} (y : Fin n → α) (σ : Equiv.Perm (Fin n)) :
    shuffleRate (y ∘ σ) = shuffleRate y := by
  simp [shuffleRate, samePairs_comp_perm]

/-! ### A proof switches at least once iff its areas are not all equal -/

lemma switches_eq_zero_iff {n : ℕ} (y : Fin n → α) :
    switches y = 0 ↔ ∀ i j, y i = y j := by
  constructor
  · intro h
    have hstep : ∀ (m : ℕ) (hm : m + 1 < n), y ⟨m, by omega⟩ = y ⟨m + 1, hm⟩ := by
      intro m hm
      have := (sum_eq_zero_iff.1 h) ⟨m, by omega⟩ (mem_univ _)
      by_contra he
      simp only [lagPair, he, ↓reduceIte, one_ne_zero] at this
    have hzero : ∀ (m : ℕ) (hm : m < n), y ⟨m, hm⟩ = y ⟨0, by omega⟩ := by
      intro m
      induction m with
      | zero => intro _; rfl
      | succ m ih => intro hm; rw [← hstep m hm, ih]
    intro i j
    rw [hzero i.val i.isLt, hzero j.val j.isLt]
  · intro h
    exact sum_eq_zero fun t _ => by simp only [h (lagPair n 1 t).1 (lagPair n 1 t).2, ↓reduceIte]

lemma hasSwitch_comp_perm {n : ℕ} (y : Fin n → α) (σ : Equiv.Perm (Fin n)) :
    hasSwitch (y ∘ σ) ↔ hasSwitch y := by
  unfold hasSwitch
  rw [Nat.pos_iff_ne_zero, Nat.pos_iff_ne_zero, Ne, Ne, switches_eq_zero_iff,
    switches_eq_zero_iff]
  exact not_congr ⟨fun h i j => by simpa using h (σ.symm i) (σ.symm j), fun h i j => h _ _⟩

end ProofAreas
