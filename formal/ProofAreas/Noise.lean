import ProofAreas.Shuffle
import Mathlib.Tactic.Positivity
import Mathlib.Basic.Real.Basic
import Mathlib.Data.Rat.BigOperators

/-!
# Label noise and the coherence ratio

The paper's noise model: an observed label equals the true area with probability `1 - ε` and is
otherwise uniform over the `K - 1` other areas, independently across steps. This file proves:

* `ProofAreas.agree_same`, `ProofAreas.agree_diff` — the agreement probabilities `q₌` and `q≠` of
  two independently observed steps whose true areas are equal or different;
* `ProofAreas.gamma_eq_sq` — `γ = q₌ - q≠ = (1 - ε K / (K - 1))²`, so `γ ≥ 0` for every `ε`;
* `ProofAreas.expObsRate_eq` — the affine law `E[s̃] = c + γ s`, `c = 1 - q₌`, for any true
  sequence, and `ProofAreas.shuffleMean_expObsRate` — the same map sends the shuffle rate to the
  observed shuffle rate;
* `ProofAreas.deattenuate`, `ProofAreas.observed_ratio_sub_one` and
  `ProofAreas.noise_pulls_toward_one` — the paper's Proposition: the true ratio is recovered as
  `(s̃ - c) / (s̃_shuf - c)`, and `ρ̃ - 1 = κ (ρ - 1)` with `0 < κ ≤ 1`, so independent label
  noise pulls the observed ratio toward 1 and never creates runs.

Independence across steps enters through `agree`: the probability that two steps are observed
in the same area is the sum over areas of the product of their two observation probabilities.
-/

open Finset

namespace ProofAreas

variable {K : ℕ}

/-- Probability that a step whose true area is `a` is observed in area `x`. -/
noncomputable def noise (K : ℕ) (ε : ℝ) (a x : Fin K) : ℝ :=
  if x = a then 1 - ε else ε / ((K : ℝ) - 1)

lemma sum_ite_eq_const (a : Fin K) (A B : ℝ) :
    ∑ x : Fin K, (if x = a then A else B) = A + ((K : ℝ) - 1) * B := by
  rw [sum_ite, sum_const, sum_const]
  have h1 : (univ.filter fun x : Fin K => x = a) = {a} := by ext; simp
  have h2 : (univ.filter fun x : Fin K => ¬ x = a) = univ.erase a := by ext; simp
  have hK : 1 ≤ K := Nat.pos_of_ne_zero (by rintro rfl; exact a.elim0)
  rw [h1, h2, card_singleton, card_erase_of_mem (mem_univ a), card_univ, Fintype.card_fin]
  simp only [nsmul_eq_mul]
  push_cast [hK]; ring

/-- The observation probabilities of one step sum to one. -/
lemma sum_noise (hK : 2 ≤ K) (ε : ℝ) (a : Fin K) : ∑ x, noise K ε a x = 1 := by
  have : (K : ℝ) - 1 ≠ 0 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  unfold noise
  rw [sum_ite_eq_const]
  field_simp; ring

/-- Probability that two independently observed steps with true areas `a` and `b` are observed
in the same area. -/
noncomputable def agree (K : ℕ) (ε : ℝ) (a b : Fin K) : ℝ :=
  ∑ x, noise K ε a x * noise K ε b x

/-- `q₌ = (1 - ε)² + ε² / (K - 1)`. -/
noncomputable def qSame (K : ℕ) (ε : ℝ) : ℝ := (1 - ε) ^ 2 + ε ^ 2 / ((K : ℝ) - 1)

/-- `q≠ = 2 ε (1 - ε) / (K - 1) + ε² (K - 2) / (K - 1)²`. -/
noncomputable def qDiff (K : ℕ) (ε : ℝ) : ℝ :=
  2 * ε * (1 - ε) / ((K : ℝ) - 1) + ε ^ 2 * ((K : ℝ) - 2) / ((K : ℝ) - 1) ^ 2

theorem agree_same (hK : 2 ≤ K) (ε : ℝ) (a : Fin K) : agree K ε a a = qSame K ε := by
  have hK1 : (K : ℝ) - 1 ≠ 0 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  unfold agree qSame noise
  have : ∀ x : Fin K, ((if x = a then 1 - ε else ε / ((K : ℝ) - 1)) *
      (if x = a then 1 - ε else ε / ((K : ℝ) - 1))) =
      if x = a then (1 - ε) ^ 2 else (ε / ((K : ℝ) - 1)) ^ 2 := by
    intro x; split_ifs <;> ring
  rw [sum_congr rfl fun x _ => this x, sum_ite_eq_const]
  field_simp

theorem agree_diff (hK : 2 ≤ K) (ε : ℝ) {a b : Fin K} (hab : a ≠ b) :
    agree K ε a b = qDiff K ε := by
  have hK1 : (K : ℝ) - 1 ≠ 0 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  set δ := ε / ((K : ℝ) - 1) with hδ
  unfold agree noise
  have : ∀ x : Fin K, ((if x = a then 1 - ε else δ) * (if x = b then 1 - ε else δ)) =
      δ ^ 2 + (if x = a then (1 - ε) * δ - δ ^ 2 else 0) +
        (if x = b then (1 - ε) * δ - δ ^ 2 else 0) := by
    intro x
    by_cases ha : x = a
    · have hb : x ≠ b := ha ▸ hab
      simp [ha, hab]
    · by_cases hb : x = b
      · simp [hb, hab.symm]; ring
      · simp [ha, hb]; ring
  rw [sum_congr rfl fun x _ => this x, sum_add_distrib, sum_add_distrib, sum_ite_eq',
    sum_ite_eq', ite_eq_left (mem_univ a), ite_eq_left (mem_univ b), sum_const, card_univ,
    Fintype.card_fin, nsmul_eq_mul]
  unfold qDiff
  rw [hδ]; field_simp; ring

/-- `γ = q₌ - q≠ = (1 - ε K / (K - 1))²`. -/
theorem gamma_eq_sq (hK : 2 ≤ K) (ε : ℝ) :
    qSame K ε - qDiff K ε = (1 - ε * K / ((K : ℝ) - 1)) ^ 2 := by
  have hK1 : (K : ℝ) - 1 ≠ 0 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  unfold qSame qDiff
  field_simp; ring

lemma gamma_nonneg (hK : 2 ≤ K) (ε : ℝ) : 0 ≤ qSame K ε - qDiff K ε := by
  rw [gamma_eq_sq hK]; positivity

/-- `γ > 0` unless `ε = (K - 1) / K`, where an observed label carries no information. -/
lemma gamma_pos (hK : 2 ≤ K) {ε : ℝ} (hε : ε < ((K : ℝ) - 1) / K) :
    0 < qSame K ε - qDiff K ε := by
  rw [gamma_eq_sq hK]
  have hK0 : (0 : ℝ) < K := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  have hK1 : (0 : ℝ) < (K : ℝ) - 1 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  have : ε * K / ((K : ℝ) - 1) < 1 := by
    rw [div_lt_one hK1]
    rw [lt_div_iff₀ hK0] at hε
    linarith
  have : 0 < 1 - ε * K / ((K : ℝ) - 1) := by linarith
  positivity

/-- Expected observed switch rate of a proof whose true areas are `y`: each move is observed as a
switch with probability `1 - agree`. -/
noncomputable def expObsRate (ε : ℝ) {n : ℕ} (y : Fin n → Fin K) : ℝ :=
  (∑ t : Fin (n - 1), (1 - agree K ε (y (lagPair n 1 t).1) (y (lagPair n 1 t).2))) /
    ((n : ℝ) - 1)

/-- **Affine law.** For any true sequence, `E[s̃] = c + γ s` with `c = 1 - q₌` and
`γ = q₌ - q≠`. -/
theorem expObsRate_eq (hK : 2 ≤ K) (ε : ℝ) {n : ℕ} (hn : 2 ≤ n) (y : Fin n → Fin K) :
    expObsRate ε y = (1 - qSame K ε) + (qSame K ε - qDiff K ε) * (switchRate y : ℝ) := by
  have hn1 : (n : ℝ) - 1 ≠ 0 := by
    have : (2 : ℝ) ≤ n := by exact_mod_cast hn
    linarith
  unfold expObsRate switchRate switches
  have hmove : ∀ t : Fin (n - 1),
      1 - agree K ε (y (lagPair n 1 t).1) (y (lagPair n 1 t).2) =
        (1 - qSame K ε) + (qSame K ε - qDiff K ε) *
          (if y (lagPair n 1 t).1 = y (lagPair n 1 t).2 then 0 else 1) := by
    intro t
    split_ifs with h
    · rw [h, agree_same hK]; ring
    · rw [agree_diff hK ε h]; ring
  rw [sum_congr rfl fun t _ => hmove t, sum_add_distrib, sum_const, card_univ,
    Fintype.card_fin, nsmul_eq_mul, ← mul_sum]
  have hcast : ((n - 1 : ℕ) : ℝ) = (n : ℝ) - 1 := by push_cast [show 1 ≤ n by omega]; ring
  rw [hcast]
  push_cast
  field_simp
  congr 2
  refine sum_congr rfl fun i _ => ?_
  split_ifs <;> simp

/-- **The same map sends the shuffle rate to the observed shuffle rate.** Because the noise does
not depend on position, observing the shuffled true sequence gives, on average over orderings,
`c + γ E_shuf[s]`. -/
theorem shuffleMean_expObsRate (hK : 2 ≤ K) (ε : ℝ) {n : ℕ} (hn : 2 ≤ n) (y : Fin n → Fin K) :
    (∑ σ : Equiv.Perm (Fin n), expObsRate ε (y ∘ σ)) / (n.factorial : ℝ) =
      (1 - qSame K ε) + (qSame K ε - qDiff K ε) * (shuffleRate y : ℝ) := by
  rw [← shuffleMean_switchRate y hn]
  simp_rw [expObsRate_eq hK ε hn]
  unfold shuffleMean
  have hf : (n.factorial : ℝ) ≠ 0 := by exact_mod_cast (Nat.factorial_pos n).ne'
  rw [sum_add_distrib, sum_const, card_univ, Fintype.card_perm, Fintype.card_fin, nsmul_eq_mul,
    ← mul_sum]
  push_cast
  field_simp

/-! ### The proposition on de-attenuation -/

/-- Mean over a finite set of proofs. -/
noncomputable def mean {ι : Type*} (P : Finset ι) (f : ι → ℝ) : ℝ := (∑ p ∈ P, f p) / #P

lemma mean_affine {ι : Type*} {P : Finset ι} (hP : P.Nonempty) (c γ : ℝ) (f : ι → ℝ) :
    mean P (fun p => c + γ * f p) = c + γ * mean P f := by
  unfold mean
  have : (#P : ℝ) ≠ 0 := by exact_mod_cast hP.card_pos.ne'
  rw [sum_add_distrib, sum_const, nsmul_eq_mul, ← mul_sum]
  field_simp

/-- **Proposition (de-attenuation).** If each proof's observed and observed-shuffle rates are
`c + γ s_p` and `c + γ s_shuf,p`, the true ratio `s̄ / s̄_shuf` is
`(s̄̃ - c) / (s̄̃_shuf - c)`. -/
theorem deattenuate {ι : Type*} {P : Finset ι} (hP : P.Nonempty) (s sh : ι → ℝ) (c γ : ℝ)
    (hγ : γ ≠ 0) :
    mean P s / mean P sh =
      (mean P (fun p => c + γ * s p) - c) / (mean P (fun p => c + γ * sh p) - c) := by
  rw [mean_affine hP, mean_affine hP]
  simp only [add_sub_cancel_left]
  rw [mul_div_mul_left _ _ hγ]

/-- `ρ̃ - 1 = γ (s̄ - s̄_shuf) / (c + γ s̄_shuf)`. -/
theorem observed_ratio_sub_one {ι : Type*} {P : Finset ι} (hP : P.Nonempty) (s sh : ι → ℝ)
    (c γ : ℝ) (hden : c + γ * mean P sh ≠ 0) :
    mean P (fun p => c + γ * s p) / mean P (fun p => c + γ * sh p) - 1 =
      γ * (mean P s - mean P sh) / (c + γ * mean P sh) := by
  rw [mean_affine hP, mean_affine hP]
  field_simp; ring

/-- **Independent label noise pulls the ratio toward 1 and never creates runs**: with `c ≥ 0`,
`γ > 0` and a positive shuffle rate, `ρ̃ - 1 = κ (ρ - 1)` for some `0 < κ ≤ 1`. In particular
`ρ̃ < 1` exactly when `ρ < 1`, and `|ρ̃ - 1| ≤ |ρ - 1|`. -/
theorem noise_pulls_toward_one {ι : Type*} {P : Finset ι} (hP : P.Nonempty) (s sh : ι → ℝ)
    {c γ : ℝ} (hc : 0 ≤ c) (hγ : 0 < γ) (hsh : 0 < mean P sh) :
    ∃ κ : ℝ, 0 < κ ∧ κ ≤ 1 ∧
      mean P (fun p => c + γ * s p) / mean P (fun p => c + γ * sh p) - 1 =
        κ * (mean P s / mean P sh - 1) := by
  have hden : 0 < c + γ * mean P sh := by positivity
  refine ⟨γ * mean P sh / (c + γ * mean P sh), by positivity, ?_, ?_⟩
  · rw [div_le_one hden]; linarith
  · rw [observed_ratio_sub_one hP s sh c γ hden.ne']
    field_simp

/-- The switch rate that noise alone gives a proof that never moves: `c = 1 - q₌`. With
`ε = 0.147`, the judges' error rate in the paper, `c > 0.25` for every number of areas `K ≥ 2`;
the paper's value `c ≈ 2ε - ε² ≈ 0.27` is the limit as `K` grows. -/
theorem noise_floor_c_gt (hK : 2 ≤ K) : (0.25 : ℝ) < 1 - qSame K 0.147 := by
  unfold qSame
  have hK1 : (1 : ℝ) ≤ (K : ℝ) - 1 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  have : (0.147 : ℝ) ^ 2 / ((K : ℝ) - 1) ≤ 0.147 ^ 2 := by
    rw [div_le_iff₀ (by linarith)]; nlinarith
  nlinarith

end ProofAreas
