import ProofAreas.Noise
import Mathlib.Data.Matrix.Mul
import Mathlib.Tactic.LinearCombination

/-!
# How far coherence reaches under a first-order chain

The paper reads the lag-`k` coherence excess `c(k) - c_shuf` against a stationary first-order
chain that stays in its area with probability `θ` and otherwise moves to one of the other `K - 1`
areas uniformly. This file proves that the `k`-step transition probabilities of that chain are

`(Pᵏ)_{ab} = 1/K + (1[a = b] - 1/K) λᵏ`,  `λ = θ - (1 - θ)/(K - 1)`,

so, with the `K` areas equally likely, the probability that steps `k` apart share an area is
`1/K + (1 - 1/K) λᵏ`: its excess over `1/K` decays as `λᵏ`.
-/

open Finset Matrix

namespace ProofAreas

variable {K : ℕ}

/-- Transition matrix: stay with probability `θ`, otherwise move uniformly to another area. -/
noncomputable def stayChain (K : ℕ) (θ : ℝ) : Matrix (Fin K) (Fin K) ℝ :=
  fun a b => if a = b then θ else (1 - θ) / ((K : ℝ) - 1)

/-- The chain's second eigenvalue `λ = θ - (1 - θ) / (K - 1)`. -/
noncomputable def stayEigen (K : ℕ) (θ : ℝ) : ℝ := θ - (1 - θ) / ((K : ℝ) - 1)

lemma stayChain_col_sum (hK : 2 ≤ K) (θ : ℝ) (b : Fin K) :
    ∑ c, stayChain K θ c b = 1 := by
  have hK1 : (K : ℝ) - 1 ≠ 0 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  unfold stayChain
  rw [sum_ite_eq_const]
  field_simp; ring

lemma stayChain_sub (hK : 2 ≤ K) (θ : ℝ) (a b : Fin K) :
    stayChain K θ a b - 1 / K = ((if a = b then 1 else 0) - 1 / K) * stayEigen K θ := by
  have hK1 : (K : ℝ) - 1 ≠ 0 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  have hK0 : (K : ℝ) ≠ 0 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  unfold stayChain stayEigen
  split_ifs <;> field_simp <;> ring

/-- **`k`-step transitions.** `(Pᵏ)_{ab} = 1/K + (1[a = b] - 1/K) λᵏ`. -/
theorem stayChain_pow_apply (hK : 2 ≤ K) (θ : ℝ) (k : ℕ) (a b : Fin K) :
    (stayChain K θ ^ k) a b = 1 / K + ((if a = b then 1 else 0) - 1 / K) * stayEigen K θ ^ k := by
  induction k generalizing b with
  | zero =>
    rw [pow_zero, pow_zero, mul_one]
    split_ifs with h
    · subst h; rw [Matrix.one_apply_eq]; ring
    · rw [Matrix.one_apply_ne h]; ring
  | succ k ih =>
    rw [pow_succ, Matrix.mul_apply]
    simp_rw [ih]
    have hsplit : ∀ c, (1 / (K : ℝ) + ((if a = c then 1 else 0) - 1 / K) * stayEigen K θ ^ k) *
        stayChain K θ c b =
        (1 / K - 1 / K * stayEigen K θ ^ k) * stayChain K θ c b +
          stayEigen K θ ^ k * (if a = c then stayChain K θ c b else 0) := by
      intro c; split_ifs <;> ring
    rw [sum_congr rfl fun c _ => hsplit c, sum_add_distrib, ← mul_sum, ← mul_sum,
      stayChain_col_sum hK, sum_ite_eq, ite_eq_left (mem_univ a)]
    have := stayChain_sub hK θ a b
    rw [pow_succ]
    linear_combination stayEigen K θ ^ k * this

/-- **Lag-`k` coherence of the chain.** With the `K` areas equally likely, two steps `k` apart
share an area with probability `1/K + (1 - 1/K) λᵏ`, so the excess over `1/K` decays as `λᵏ`. -/
theorem stayChain_lag_same (hK : 2 ≤ K) (θ : ℝ) (k : ℕ) :
    (∑ a : Fin K, (1 / (K : ℝ)) * (stayChain K θ ^ k) a a) - 1 / K =
      (1 - 1 / K) * stayEigen K θ ^ k := by
  have hK0 : (K : ℝ) ≠ 0 := by
    have : (2 : ℝ) ≤ K := by exact_mod_cast hK
    linarith
  simp_rw [stayChain_pow_apply hK, ite_true]
  rw [sum_const, card_univ, Fintype.card_fin, nsmul_eq_mul]
  field_simp; ring

end ProofAreas
