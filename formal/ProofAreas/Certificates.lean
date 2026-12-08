import ProofAreas.Certify
import ProofAreas.Data.SpherePacking
import ProofAreas.Data.Pnt
import ProofAreas.Data.Carleson

/-!
# Certified case-study ratios

The raw within-proof coherence ratio `ρ = s̄ / s̄_shuf` of three human-written case studies,
computed by the Lean kernel from the consensus area labels (`ProofAreas.Data`). Each list holds,
for one proof, the two-digit MSC 2020 codes of its labelled steps in order; proofs with fewer than
two labelled steps are already dropped, exactly as in the analysis pipeline.

For each case the file certifies the number of proofs and steps, that every proof has at least two
labelled steps (so the shuffle closed form applies, `ProofAreas.rawRatio_eq`), and four-decimal
bounds on the mean switch rate, the mean expected switch rate under the within-proof shuffle, and
their ratio. The ratios match the values reported in the paper (0.74, 0.69 and 0.67).

The data lists are written by `formal/scripts/export_certificates.py` from the label files; the
proofs are by `decide +kernel`, so the kernel itself evaluates every statistic.
-/

namespace ProofAreas.Certificates

open ProofAreas ProofAreas.Data

/-! ### Sphere packing -/

theorem spherePacking_size :
    spherePacking.length = 495 ∧ (spherePacking.map List.length).sum = 3950 := by
  decide +kernel

theorem spherePacking_valid : ∀ l ∈ spherePacking, 2 ≤ l.length := by
  decide +kernel

theorem spherePacking_switchRate :
    (1774 : ℚ) / 10000 < meanSwitchRate spherePacking ∧
      meanSwitchRate spherePacking < 1775 / 10000 := by
  decide +kernel

theorem spherePacking_shuffleRate :
    (2400 : ℚ) / 10000 < meanShuffleRate spherePacking ∧
      meanShuffleRate spherePacking < 2401 / 10000 := by
  decide +kernel

theorem spherePacking_ratio :
    (7390 : ℚ) / 10000 < rawRatio spherePacking ∧ rawRatio spherePacking < 7391 / 10000 := by
  decide +kernel

/-! ### Prime number theorem and more -/

theorem pnt_size : pnt.length = 1311 ∧ (pnt.map List.length).sum = 15413 := by
  decide +kernel

theorem pnt_valid : ∀ l ∈ pnt, 2 ≤ l.length := by
  decide +kernel

theorem pnt_switchRate :
    (1731 : ℚ) / 10000 < meanSwitchRate pnt ∧ meanSwitchRate pnt < 1732 / 10000 := by
  decide +kernel

theorem pnt_shuffleRate :
    (2518 : ℚ) / 10000 < meanShuffleRate pnt ∧ meanShuffleRate pnt < 2519 / 10000 := by
  decide +kernel

theorem pnt_ratio : (6876 : ℚ) / 10000 < rawRatio pnt ∧ rawRatio pnt < 6877 / 10000 := by
  decide +kernel

/-! ### Carleson's theorem -/

theorem carleson_size : carleson.length = 1562 ∧ (carleson.map List.length).sum = 16310 := by
  decide +kernel

theorem carleson_valid : ∀ l ∈ carleson, 2 ≤ l.length := by
  decide +kernel

theorem carleson_switchRate :
    (1663 : ℚ) / 10000 < meanSwitchRate carleson ∧ meanSwitchRate carleson < 1664 / 10000 := by
  decide +kernel

theorem carleson_shuffleRate :
    (2489 : ℚ) / 10000 < meanShuffleRate carleson ∧ meanShuffleRate carleson < 2490 / 10000 := by
  decide +kernel

theorem carleson_ratio :
    (6682 : ℚ) / 10000 < rawRatio carleson ∧ rawRatio carleson < 6683 / 10000 := by
  decide +kernel

/-! ### Reading the certificates through the specification -/

/-- In every case study, proofs switch area less often than the same labels in random order:
the ratio of the mean observed switch rate to the mean expected switch rate under the
within-proof shuffle (`ProofAreas.shuffleMean`) is below `3/4`. -/
theorem cases_below_shuffle :
    ∀ ps ∈ [spherePacking, pnt, carleson],
      (ps.map fun l => switchRate l.get).sum /
        (ps.map fun l => shuffleMean switchRate l.get).sum < 3 / 4 := by
  intro ps hps
  simp only [List.mem_cons, List.not_mem_nil, or_false] at hps
  rcases hps with rfl | rfl | rfl
  · rw [← rawRatio_eq _ spherePacking_valid]; linarith [spherePacking_ratio.2]
  · rw [← rawRatio_eq _ pnt_valid]; linarith [pnt_ratio.2]
  · rw [← rawRatio_eq _ carleson_valid]; linarith [carleson_ratio.2]

end ProofAreas.Certificates
