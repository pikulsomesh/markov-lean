import ProofAreas.Shuffle
import Mathlib.Algebra.Order.BigOperators.Group.Finset

/-!
# The within-proof matched ratio

Pairs of labelled steps of one proof are put in strata `s` (a proof crossed with a similarity
cell). In stratum `s` there are `na s` adjacent pairs, of which `sa s` switch area, and `nf s`
far pairs, of which `sf s` switch. Over the strata that hold both kinds of pair the matched
ratio is

`ρ_wp = Σ_s sa_s / Σ_s na_s (sf_s / nf_s)`,

the adjacent switch rate over the far switch rate reweighted to the adjacent pairs' strata
(`matched_ratio` in `confound.py`).

Main results:

* `ProofAreas.matchedRatio_le_of_forall` / `ProofAreas.le_matchedRatio_of_forall` — `ρ_wp` is a
  weighted mean of the per-stratum ratios `(sa/na) / (sf/nf)`, so if every stratum's ratio is at
  most (at least) `r`, so is `ρ_wp`; `ProofAreas.matchedRatio_eq_one` — if adjacent and far
  pairs switch equally often in every stratum, `ρ_wp = 1`;
* `ProofAreas.null_numerator_mean`, `ProofAreas.null_denominator_mean` — under the stratified
  permutation null (a uniform random order of each stratum's pairs, the first `na` of them tagged
  adjacent, as in `permutation_null`), the numerator and the denominator of `ρ_wp` have the
  same expectation in every stratum, `na K / N` with `K` the stratum's switches and `N` its
  pairs. This is also the Mantel–Haenszel expectation.
-/

open Finset Equiv

namespace ProofAreas

section Ratio

variable {σ : Type*} (S : Finset σ) (na nf : σ → ℕ) (sa sf : σ → ℚ)

/-- Strata that hold at least one adjacent and one far pair. -/
def okStrata [DecidablePred fun s => 0 < na s ∧ 0 < nf s] : Finset σ :=
  S.filter fun s => 0 < na s ∧ 0 < nf s

variable [DecidablePred fun s => 0 < na s ∧ 0 < nf s]

/-- Numerator of `ρ_wp`: adjacent switches in the matched strata. -/
def matchedNum : ℚ := ∑ s ∈ okStrata S na nf, sa s

/-- Denominator of `ρ_wp`: far switch rate of each matched stratum, weighted by its adjacent
pairs. -/
def matchedDen : ℚ := ∑ s ∈ okStrata S na nf, (na s : ℚ) * (sf s / nf s)

/-- The within-proof matched ratio `ρ_wp`. -/
def matchedRatio : ℚ := matchedNum S na nf sa / matchedDen S na nf sf

theorem matchedRatio_le_of_forall {r : ℚ} (hden : 0 < matchedDen S na nf sf)
    (h : ∀ s ∈ okStrata S na nf, sa s ≤ r * ((na s : ℚ) * (sf s / nf s))) :
    matchedRatio S na nf sa sf ≤ r := by
  unfold matchedRatio
  rw [div_le_iff₀ hden]
  unfold matchedNum matchedDen
  rw [mul_sum]
  exact sum_le_sum h

theorem le_matchedRatio_of_forall {r : ℚ} (hden : 0 < matchedDen S na nf sf)
    (h : ∀ s ∈ okStrata S na nf, r * ((na s : ℚ) * (sf s / nf s)) ≤ sa s) :
    r ≤ matchedRatio S na nf sa sf := by
  unfold matchedRatio
  rw [le_div_iff₀ hden]
  unfold matchedNum matchedDen
  rw [mul_sum]
  exact sum_le_sum h

/-- If adjacent and far pairs switch at the same rate in every matched stratum, `ρ_wp = 1`. -/
theorem matchedRatio_eq_one (hden : 0 < matchedDen S na nf sf)
    (h : ∀ s ∈ okStrata S na nf, sa s / na s = sf s / nf s) :
    matchedRatio S na nf sa sf = 1 := by
  have h' : ∀ s ∈ okStrata S na nf, sa s = 1 * ((na s : ℚ) * (sf s / nf s)) := by
    intro s hs
    have hna : (0 : ℚ) < na s := by exact_mod_cast (mem_filter.1 hs).2.1
    rw [← h s hs]; field_simp
  exact le_antisymm (matchedRatio_le_of_forall S na nf sa sf hden fun s hs => (h' s hs).le)
    (le_matchedRatio_of_forall S na nf sa sf hden fun s hs => (h' s hs).ge)

end Ratio

/-! ### The stratified permutation null -/

/-- One-point version of the permutation symmetry: `Σ_σ g (σ i) = (N - 1)! Σ_a g a`, written as
`N! / N`. -/
lemma sum_perm_apply {N : ℕ} (g : Fin N → ℚ) (i : Fin N) :
    ∑ τ : Perm (Fin N), g (τ i) = (N.factorial : ℚ) / N * ∑ a, g a := by
  have hN : (N : ℚ) ≠ 0 := by
    have : 0 < N := Nat.pos_of_ne_zero (by rintro rfl; exact i.elim0)
    exact_mod_cast this.ne'
  have hall : ∀ j : Fin N, ∑ τ : Perm (Fin N), g (τ j) = ∑ τ : Perm (Fin N), g (τ i) := by
    intro j
    rw [← Equiv.sum_comp (Equiv.mulRight (swap j i)) (fun τ : Perm (Fin N) => g (τ i))]
    simp [Perm.mul_apply]
  have htot : ∑ j : Fin N, ∑ τ : Perm (Fin N), g (τ j) = (N.factorial : ℚ) * ∑ a, g a := by
    rw [sum_comm]
    rw [sum_congr rfl fun τ _ => Equiv.sum_comp τ g, sum_const, card_univ, Fintype.card_perm,
      Fintype.card_fin, nsmul_eq_mul]
  rw [sum_congr rfl fun j _ => hall j, sum_const, card_univ, Fintype.card_fin,
    nsmul_eq_mul] at htot
  field_simp
  linarith

/-- Under the null, pair `i` of a stratum of `N = na + nf` pairs is tagged adjacent when the
random order `τ` puts it among the first `na`. Number of adjacent switches. -/
def nullAdjSwitches {na nf : ℕ} (w : Fin (na + nf) → ℚ) (τ : Perm (Fin (na + nf))) : ℚ :=
  ∑ i, if (τ i).val < na then w i else 0

/-- **Numerator under the null.** Averaged over the `N!` orders, the adjacent switches of a
stratum are `na K / N`, with `K = Σ_i w_i` the stratum's switches. -/
theorem null_numerator_mean {na nf : ℕ} (hN : 0 < na + nf) (w : Fin (na + nf) → ℚ) :
    (∑ τ : Perm (Fin (na + nf)), nullAdjSwitches w τ) / ((na + nf).factorial : ℚ) =
      (na : ℚ) * (∑ i, w i) / ((na + nf : ℕ) : ℚ) := by
  unfold nullAdjSwitches
  rw [sum_comm]
  have hi : ∀ i : Fin (na + nf), ∑ τ : Perm (Fin (na + nf)),
      (if (τ i).val < na then w i else 0) =
        ((na + nf).factorial : ℚ) / ((na + nf : ℕ) : ℚ) * (na * w i) := by
    intro i
    have := sum_perm_apply (fun a : Fin (na + nf) => if a.val < na then w i else 0) i
    rw [this]
    congr 1
    rw [sum_ite, sum_const_zero, add_zero, sum_const, nsmul_eq_mul]
    congr 1
    have : (univ.filter fun a : Fin (na + nf) => a.val < na) =
        (univ : Finset (Fin na)).map (Fin.castAddEmb nf) := by
      ext a
      simp only [mem_filter, mem_univ, true_and, mem_map, Fin.castAddEmb_apply]
      constructor
      · intro h; exact ⟨⟨a.val, h⟩, by ext; simp⟩
      · rintro ⟨b, -, rfl⟩; simp
    rw [this, card_map, card_univ, Fintype.card_fin]
  rw [sum_congr rfl fun i _ => hi i, ← mul_sum, ← mul_sum]
  have hf : ((na + nf).factorial : ℚ) ≠ 0 := by exact_mod_cast (Nat.factorial_pos _).ne'
  have hN' : ((na + nf : ℕ) : ℚ) ≠ 0 := by exact_mod_cast hN.ne'
  field_simp

/-- **Denominator under the null.** The stratum's contribution to the denominator,
`na (sf / nf)` with `sf = K - sa` the far switches, also averages to `na K / N`. -/
theorem null_denominator_mean {na nf : ℕ} (hna : 0 < na) (hnf : 0 < nf)
    (w : Fin (na + nf) → ℚ) :
    (∑ τ : Perm (Fin (na + nf)),
        (na : ℚ) * (((∑ i, w i) - nullAdjSwitches w τ) / nf)) / ((na + nf).factorial : ℚ) =
      (na : ℚ) * (∑ i, w i) / ((na + nf : ℕ) : ℚ) := by
  have hm := null_numerator_mean (by omega) w
  have hf : ((na + nf).factorial : ℚ) ≠ 0 := by exact_mod_cast (Nat.factorial_pos _).ne'
  have hnf' : (nf : ℚ) ≠ 0 := by exact_mod_cast hnf.ne'
  have hN' : ((na + nf : ℕ) : ℚ) ≠ 0 := by exact_mod_cast (by omega : 0 < na + nf).ne'
  set K := ∑ i, w i
  set M := ∑ τ : Perm (Fin (na + nf)), nullAdjSwitches w τ
  have : ∑ τ : Perm (Fin (na + nf)), (na : ℚ) * ((K - nullAdjSwitches w τ) / nf) =
      (na : ℚ) / nf * (((na + nf).factorial : ℚ) * K - M) := by
    have e : ∀ τ : Perm (Fin (na + nf)), (na : ℚ) * ((K - nullAdjSwitches w τ) / nf) =
        (na : ℚ) / nf * K - (na : ℚ) / nf * nullAdjSwitches w τ := fun τ => by ring
    rw [sum_congr rfl fun τ _ => e τ, sum_sub_distrib, sum_const, card_univ, Fintype.card_perm,
      Fintype.card_fin, nsmul_eq_mul, ← mul_sum]
    ring
  rw [this]
  have hM : M = ((na + nf).factorial : ℚ) * ((na : ℚ) * K / ((na + nf : ℕ) : ℚ)) := by
    rw [← hm]; field_simp
  rw [hM]
  push_cast at hN' ⊢
  field_simp
  ring

end ProofAreas
