import ProofAreas.Basic

/-!
# The within-proof shuffle null

The shuffle null puts a proof's own labels in uniformly random order: it draws a permutation
`σ` of the `n` positions uniformly from the `n!` permutations and looks at `y ∘ σ`. An
expectation under this null is therefore an average over all permutations,
`shuffleMean F y = (Σ_σ F (y ∘ σ)) / n!`.

Main results:

* `ProofAreas.shuffleMean_switchRate` — the paper's closed form
  `E_shuf[s_p] = 1 - Σ_a n_{p,a}(n_{p,a} - 1) / (L_p (L_p - 1))`;
* `ProofAreas.shuffleMean_lagStays` — for every lag `k ≥ 1`, the expected share of pairs
  `(t, t + k)` that share an area is `Σ_a n_a (n_a - 1) / (n (n - 1))`, independent of `k`
  (the shuffle is exchangeable);
* `ProofAreas.shuffleMean_switches` — expected number of switches
  `(n - 1) (1 - Σ_a n_a (n_a - 1) / (n (n - 1)))`;
* invariants: the shuffle keeps every area count, hence whether a proof switches at all and its
  off-mode share (`count_comp_perm`, `hasSwitch_comp_perm` in `ProofAreas.Basic`).
-/

open Finset Equiv

namespace ProofAreas

variable {α : Type*} [DecidableEq α]

/-- Average of a statistic over all `n!` orderings of the sequence. -/
noncomputable def shuffleMean {n : ℕ} (F : (Fin n → α) → ℚ) (y : Fin n → α) : ℚ :=
  (∑ σ : Perm (Fin n), F (y ∘ σ)) / (n.factorial : ℚ)

/-- The permutation group of a type is 2-transitive on ordered pairs of distinct points. -/
lemma exists_perm_pair {β : Type*} [DecidableEq β] {i j i' j' : β} (h : i ≠ j) (h' : i' ≠ j') :
    ∃ τ : Perm β, τ i = i' ∧ τ j = j' := by
  set j₁ := swap i i' j with hj₁
  have hj₁i' : j₁ ≠ i' := by
    intro e
    rw [hj₁, swap_apply_eq_iff, swap_apply_right] at e
    exact h e.symm
  refine ⟨swap j₁ j' * swap i i', ?_, ?_⟩
  · simp only [Perm.mul_apply, swap_apply_left]
    exact swap_apply_of_ne_of_ne hj₁i'.symm h'
  · simp only [Perm.mul_apply]
    rw [← hj₁, swap_apply_left]

/-- Summing over all permutations, `Σ_σ f (σ i) (σ j)` does not depend on the pair of distinct
positions `(i, j)`. -/
lemma sum_perm_pair_eq {n : ℕ} (f : Fin n → Fin n → ℚ) {i j i' j' : Fin n} (h : i ≠ j)
    (h' : i' ≠ j') :
    ∑ σ : Perm (Fin n), f (σ i) (σ j) = ∑ σ : Perm (Fin n), f (σ i') (σ j') := by
  obtain ⟨τ, hi, hj⟩ := exists_perm_pair h' h
  rw [← Equiv.sum_comp (Equiv.mulRight τ) (fun σ : Perm (Fin n) => f (σ i') (σ j'))]
  simp [Perm.mul_apply, hi, hj]

/-- Summing over all permutations and all ordered pairs of distinct positions gives `n!` times
the sum over ordered pairs of distinct points. -/
lemma sum_perm_offDiag {n : ℕ} (f : Fin n → Fin n → ℚ) :
    ∑ σ : Perm (Fin n), ∑ i, ∑ j, (if i ≠ j then f (σ i) (σ j) else 0) =
      (n.factorial : ℚ) * ∑ a, ∑ b, (if a ≠ b then f a b else 0) := by
  have key : ∀ σ : Perm (Fin n),
      ∑ i, ∑ j, (if i ≠ j then f (σ i) (σ j) else 0) =
        ∑ a, ∑ b, (if a ≠ b then f a b else 0) := by
    intro σ
    have h1 : ∀ i j : Fin n, (if i ≠ j then f (σ i) (σ j) else 0) =
        if σ i ≠ σ j then f (σ i) (σ j) else 0 := by
      intro i j; simp [σ.injective.ne_iff]
    simp_rw [h1]
    rw [Equiv.sum_comp σ (fun a => ∑ j, if a ≠ σ j then f a (σ j) else 0)]
    exact sum_congr rfl fun a _ => Equiv.sum_comp σ (fun b => if a ≠ b then f a b else 0)
  rw [sum_congr rfl fun σ _ => key σ, sum_const, card_univ, Fintype.card_perm,
    Fintype.card_fin, nsmul_eq_mul]

lemma card_offDiag_fin (n : ℕ) :
    ∑ i : Fin n, ∑ j : Fin n, (if i ≠ j then (1 : ℚ) else 0) = (n : ℚ) * ((n : ℚ) - 1) := by
  have : ∀ i : Fin n, ∑ j : Fin n, (if i ≠ j then (1 : ℚ) else 0) = (n : ℚ) - 1 := by
    intro i
    rw [sum_ite, sum_const_zero, add_zero, sum_const, nsmul_eq_mul, mul_one]
    have : (univ.filter fun j : Fin n => i ≠ j) = univ.erase i := by
      ext j; simp [eq_comm]
    rw [this, card_erase_of_mem (mem_univ i), card_univ, Fintype.card_fin]
    have : 1 ≤ n := Nat.pos_of_ne_zero (by rintro rfl; exact i.elim0)
    push_cast [this]; ring
  rw [sum_congr rfl fun i _ => this i, sum_const, card_univ, Fintype.card_fin, nsmul_eq_mul]

/-- **Pair lemma.** For distinct positions `i ≠ j`, the number of orderings that put two steps
of the same area at `i` and `j`, divided by `n!`, is `Σ_a n_a (n_a - 1) / (n (n - 1))`. -/
theorem shuffle_pair_same {n : ℕ} (y : Fin n → α) {i j : Fin n} (h : i ≠ j) :
    (∑ σ : Perm (Fin n), (if y (σ i) = y (σ j) then (1 : ℚ) else 0)) / (n.factorial : ℚ) =
      (samePairs y : ℚ) / ((n : ℚ) * ((n : ℚ) - 1)) := by
  set f : Fin n → Fin n → ℚ := fun a b => if y a = y b then 1 else 0 with hf
  set V := ∑ σ : Perm (Fin n), f (σ i) (σ j) with hV
  have hall : ∀ i' j' : Fin n, i' ≠ j' → ∑ σ : Perm (Fin n), f (σ i') (σ j') = V :=
    fun i' j' h' => sum_perm_pair_eq f h' h
  have hsum := sum_perm_offDiag f
  rw [sum_comm] at hsum
  have lhs : ∑ i', ∑ σ : Perm (Fin n), ∑ j', (if i' ≠ j' then f (σ i') (σ j') else 0) =
      V * ((n : ℚ) * ((n : ℚ) - 1)) := by
    rw [← card_offDiag_fin n, mul_sum]
    refine sum_congr rfl fun i' _ => ?_
    rw [sum_comm, mul_sum]
    refine sum_congr rfl fun j' _ => ?_
    by_cases e : i' = j'
    · subst e; simp
    · simp only [ne_eq, e, not_false_eq_true, ↓reduceIte, mul_one]; exact hall i' j' e
  have hD : ∑ a, ∑ b, (if a ≠ b then f a b else 0) = (samePairs y : ℚ) := by
    unfold samePairs; push_cast
    refine sum_congr rfl fun a _ => sum_congr rfl fun b _ => ?_
    simp only [hf]; split_ifs <;> simp_all
  rw [lhs, hD] at hsum
  have hn2 : (n.factorial : ℚ) ≠ 0 := by exact_mod_cast (Nat.factorial_pos n).ne'
  show V / _ = _
  have h2 : 2 ≤ n := by
    by_contra hlt
    have := i.isLt; have := j.isLt
    apply h; ext; omega
  have hq : (2 : ℚ) ≤ n := by exact_mod_cast h2
  have hn : (n : ℚ) * ((n : ℚ) - 1) ≠ 0 := mul_ne_zero (by linarith) (by linarith)
  rw [div_eq_div_iff hn2 hn]
  linarith [hsum]

/-- **Lag-`k` coherence under the shuffle.** For every lag `1 ≤ k < n`, the expected share of
the `n - k` pairs `(t, t + k)` whose steps share an area is `Σ_a n_a (n_a - 1) / (n (n - 1))`,
whatever `k` is. -/
theorem shuffleMean_lagStays {n : ℕ} (y : Fin n → α) {k : ℕ} (hk : 1 ≤ k) (hkn : k < n) :
    shuffleMean (fun z => (lagStays k z : ℚ) / ((n : ℚ) - k)) y =
      (samePairs y : ℚ) / ((n : ℚ) * ((n : ℚ) - 1)) := by
  have hf : (n.factorial : ℚ) ≠ 0 := by exact_mod_cast (Nat.factorial_pos n).ne'
  have hnk : ((n : ℚ) - k) ≠ 0 := by
    have : (k : ℚ) < n := by exact_mod_cast hkn
    linarith
  have hpair : ∀ t : Fin (n - k), ∑ σ : Perm (Fin n),
      (if y (σ (lagPair n k t).1) = y (σ (lagPair n k t).2) then (1 : ℚ) else 0) =
        (samePairs y : ℚ) / ((n : ℚ) * ((n : ℚ) - 1)) * n.factorial := by
    intro t
    rw [← shuffle_pair_same y (lagPair_ne hk t)]
    field_simp
  have hsum : ∑ σ : Perm (Fin n), (lagStays k (y ∘ σ) : ℚ) =
      ((n : ℚ) - k) * ((samePairs y : ℚ) / ((n : ℚ) * ((n : ℚ) - 1)) * n.factorial) := by
    unfold lagStays
    push_cast
    rw [sum_comm]
    simp only [Function.comp_apply]
    rw [sum_congr rfl fun t _ => hpair t, sum_const, card_univ, Fintype.card_fin, nsmul_eq_mul]
    congr 1
    push_cast [hkn.le]
    ring
  unfold shuffleMean
  dsimp only
  rw [← sum_div, hsum]
  field_simp

/-- **Expected switch rate under the shuffle** (the paper's closed form): for a proof with at
least two labelled steps,
`E_shuf[s] = 1 - Σ_a n_a (n_a - 1) / (n (n - 1))`. -/
theorem shuffleMean_switchRate {n : ℕ} (y : Fin n → α) (hn : 2 ≤ n) :
    shuffleMean switchRate y = shuffleRate y := by
  have h1 := shuffleMean_lagStays y (k := 1) le_rfl (by omega)
  unfold shuffleMean at h1 ⊢
  unfold switchRate shuffleRate
  have hsw : ∀ z : Fin n → α, (switches z : ℚ) = ((n : ℚ) - 1) - (lagStays 1 z : ℚ) := by
    intro z
    have := switches_add_lagStays z
    have h' : ((switches z + lagStays 1 z : ℕ) : ℚ) = ((n - 1 : ℕ) : ℚ) := by rw [this]
    push_cast [show 1 ≤ n by omega] at h'
    linarith
  have hn1 : ((n : ℚ) - 1) ≠ 0 := by
    have : (2 : ℚ) ≤ n := by exact_mod_cast hn
    linarith
  have hf : (n.factorial : ℚ) ≠ 0 := by exact_mod_cast (Nat.factorial_pos n).ne'
  dsimp only at h1 ⊢
  simp_rw [hsw]
  simp only [Nat.cast_one] at h1
  rw [← sum_div] at h1
  rw [← sum_div, sum_sub_distrib, sum_const, card_univ, Fintype.card_perm, Fintype.card_fin,
    nsmul_eq_mul, ← h1]
  field_simp

/-- Expected number of switches under the shuffle,
`(n - 1) (1 - Σ_a n_a (n_a - 1) / (n (n - 1)))`. -/
theorem shuffleMean_switches {n : ℕ} (y : Fin n → α) (hn : 2 ≤ n) :
    shuffleMean (fun z => (switches z : ℚ)) y = ((n : ℚ) - 1) * shuffleRate y := by
  rw [← shuffleMean_switchRate y hn]
  unfold shuffleMean switchRate
  have hn1 : ((n : ℚ) - 1) ≠ 0 := by
    have : (2 : ℚ) ≤ n := by exact_mod_cast hn
    linarith
  dsimp only
  rw [← sum_div]
  field_simp

/-- The shuffle keeps the closed form: averaging `shuffleRate` over orderings changes nothing,
because the area counts are the same in every ordering. -/
theorem shuffleMean_shuffleRate {n : ℕ} (y : Fin n → α) :
    shuffleMean shuffleRate y = shuffleRate y := by
  unfold shuffleMean
  simp_rw [shuffleRate_comp_perm]
  rw [sum_const, card_univ, Fintype.card_perm, Fintype.card_fin, nsmul_eq_mul]
  have hf : (n.factorial : ℚ) ≠ 0 := by exact_mod_cast (Nat.factorial_pos n).ne'
  field_simp

end ProofAreas
