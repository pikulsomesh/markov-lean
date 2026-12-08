# Lemmas at lasting moves, detours and stays

This report answers a reviewer who suspects that the lemmas the paper counts as coming from another area are mostly library plumbing (casts, coercions, scalar actions, algebra maps). No API call; command line at the end. 8,423 proofs, 91,195 steps with a consensus area (both Claude judges give the same two-digit code of the Mathematics Subject Classification, MSC 2020), 83,269 moves between consecutive labelled steps.

## Answer in brief

- **The paper's number is reproduced exactly.** A retriever that offers only lemmas from the goal's own area would miss a cited lemma on 33.1% [31.9, 34.4] of the steps that cite at least one lemma placed exactly in a Mathlib folder with an area (strict tiers, glue folders excluded, as in the paper; these are 18% of the steps with a consensus area).
- **Plumbing explains part of it, not most of it.** Not counting the reviewer's own list (casts and coercions, scalar actions, algebra maps), the share is 26.9% [25.8, 28.1]. Not counting a deliberately broad list (adding homomorphism laws, unfolding and logic lemmas, membership and extensionality, basic ring and order identities, trivial-value simp lemmas), it is 19.3% [18.4, 20.3]. Narrow plumbing is 22.3% [20.5, 24.2] of the cross-area citations and broad plumbing 45.7% [43.7, 47.5].
- **Switches still need other areas more than stays do, without plumbing.** With broad plumbing removed, lasting moves miss a lemma on 24.3% [21.1, 27.4] of base steps, detours on 26.8% [24.0, 29.5] and stays on 18.6% [17.6, 19.7].
- **Lasting moves and detours cite alike.** Among switches that cite a non-plumbing lemma with an area (strict tiers), a lemma from the destination area appears at 15.9% [12.6, 19.0] of lasting moves and 16.9% [14.2, 19.8] of detours, about 2.3 to 2.6 times the rate at which stays in the origin area cite that destination. Neither kind is mostly carried by a lemma from the field it moves into, and the lemma tables show no non-plumbing lemma that separates the two kinds. The pilot's impression that lasting moves are carried by interface lemmas does not survive the full counts.
- **For a mathematician:** when a Mathlib proof changes field, the step that does it usually cites either nothing the resolver can place or only library plumbing; on the steps that do cite real mathematics from another field, that mathematics comes from the destination about one time in six and otherwise from the origin or a third field. The move shows in the goal more than in a named bridge lemma.

## Definitions

- **Move kinds.** Read each proof as its sequence of consensus-labelled steps. The tactic at a labelled step carries the move to the next labelled step. A *stay* keeps the area. A switch from area A to area B is a *detour* when A appears again later in the proof (the proof went out, often to settle a side condition, and came back) and a *lasting move* when A never appears again. The last labelled step of a proof has no move (*end*).
- **Counts.** 74,200 stays, 5,407 detours, 3,662 lasting moves. 26% of lasting moves go into the proof's last labelled step, where a return was impossible; 63% of switches join two adjacent tactic steps (the others skip steps the judges did not agree on).
- **Cited lemmas.** Names parsed from the tactic text and placed in Mathlib files by the resolver of the premise-label pipeline. *Strict* tiers keep names found as written or inside the theorem's own namespaces; *all* tiers add two heuristics (a name's namespace, or the one area of indexed names ending with it), which can misplace bare root names (for example `le_refl` as `ManyOneDegree.le_refl`). A lemma's *area* is the MSC code of its Mathlib folder. The paper's retrieval number uses the strict tiers.
- **Plumbing.** A citation is plumbing when its cited or resolved name matches one of the written patterns below, or when it resolves into a *glue folder* (logic, sets, basic order, ordered-ring inequalities, basic group and ring identities; listed in `configs/premise_msc.yaml`) or a folder that the map gives no area. *Narrow plumbing* is the reviewer's own list only: casts and coercions, scalar actions, algebra maps. The patterns are in `PLUMBING` in `src/markov_lean/lemma_kinds.py`.
- **Intervals.** 95% percentile intervals from 2,000 bootstrap resamples of whole proofs (the resampling of `bridge_lemmas.py`, same seed).

Plumbing categories on move steps (all tiers; first matching category; examples are the most cited):

| category | narrow | citations | most cited |
|---|---|---|---|
| ext_mem |  | 4,445 | Set.mem_setOf_eq, Finset.mem_univ, mem_image, mem_iUnion, Set.mem_range_self |
| cast | yes | 3,871 | Nat.cast_one, Nat.cast_zero, Nat.cast_add, SetLike.mem_coe, Nat.cast_mul |
| order_identity |  | 3,817 | lt_of_le_of_lt, le_of_eq, lt_of_lt_of_le, le_refl, two_ne_zero |
| ring_identity |  | 3,678 | pow_one, pow_succ', div_eq_mul_inv, neg_neg, pow_add |
| glue_folder |  | 3,637 | Set.range, Fintype.card, Set.univ, Set.singleton_subset_iff, Set.univ_inter |
| trivial_value |  | 3,105 | Nat.pos_of_ne_zero, Nat.succ_eq_add_one, Nat.zero_eq, Finset.sum_eq_zero, Nat.succ_le_of_lt |
| scalar_action | yes | 1,816 | smul_eq_mul, norm_smul, Algebra.smul_def, smul_sub, nsmul_eq_mul |
| unfolding |  | 1,509 | id_eq, mul_apply, withDensity_apply, CategoryTheory.FunctorToTypes.map_comp_apply, Fin.val_mk |
| algebra_map | yes | 369 | Algebra.algebraMapSubmonoid, Algebra.adjoin, Algebra.IsIntegral.isIntegral, Algebra.commutes, Algebra.linearMap_apply |
| no_area_folder |  | 329 | lt_min, le_min, sign_mul, Batteries.RBNode.reverse_eq_iff, Batteries.UnionFind.findAux_s |
| morphism_law |  | 303 | map_sum, map_pow, Polynomial.map_pow, LinearMap.map_zero, Polynomial.map_mul |
| logic |  | 176 | not_lt, Nat.exists_eq_succ_of_ne_zero, Nat.exists_eq_add_of_lt, FractionalIdeal.exists_eq_spanSingleton_mul, ENNReal.not_lt_zero |

Of the 104,056 names cited on move steps, 47.5% resolve to a Mathlib file under all tiers and 22.3% under the strict tiers. Unresolved names (many of them root identities such as `mul_comm`, which the index of tactic-proved theorems lacks) carry no area, so they never count as cross-area.

## 1. What each kind of step cites

Shares of steps (all tiers, then strict tiers):

| tiers | kind | steps | cites any name | cites a resolved lemma | cites a non-plumbing lemma | only plumbing, among citing | only narrow plumbing, among citing |
|---|---|---|---|---|---|---|---|
| strict | stay | 74,200 | 57.3 [56.8, 57.9] | 20.6 [20.2, 21.0] | 12.1 [11.8, 12.4] | 41.3 [40.1, 42.4] | 8.1 [7.5, 8.7] |
| strict | detour | 5,407 | 65.3 [63.9, 66.7] | 24.5 [23.3, 25.8] | 14.1 [13.0, 15.1] | 42.5 [39.5, 45.6] | 9.0 [7.4, 10.7] |
| strict | lasting | 3,662 | 69.1 [67.6, 70.6] | 25.9 [24.4, 27.4] | 13.8 [12.6, 14.9] | 46.8 [43.8, 50.1] | 11.1 [9.2, 13.2] |
| strict | switch | 9,069 | 66.8 [65.7, 67.9] | 25.1 [24.1, 26.1] | 14.0 [13.1, 14.8] | 44.3 [41.8, 46.8] | 9.9 [8.5, 11.2] |
| all | stay | 74,200 | 57.3 [56.8, 57.9] | 35.9 [35.4, 36.5] | 20.3 [19.9, 20.8] | 43.5 [42.7, 44.3] | 6.8 [6.3, 7.2] |
| all | detour | 5,407 | 65.3 [63.9, 66.7] | 42.1 [40.7, 43.6] | 24.5 [23.2, 25.8] | 41.9 [39.7, 44.3] | 7.5 [6.4, 8.6] |
| all | lasting | 3,662 | 69.1 [67.6, 70.6] | 44.2 [42.5, 45.9] | 23.2 [21.8, 24.6] | 47.5 [45.1, 50.0] | 8.2 [6.8, 9.5] |
| all | switch | 9,069 | 66.8 [65.7, 67.9] | 42.9 [41.8, 44.2] | 23.9 [22.9, 25.0] | 44.2 [42.4, 46.1] | 7.8 [6.9, 8.7] |

Differences in percentage points (all tiers):

| comparison | cites a resolved lemma | cites a non-plumbing lemma | only plumbing, among citing |
|---|---|---|---|
| lasting minus stay | 8.2 [6.6, 10.0] | 2.9 [1.5, 4.3] | 4.0 [1.4, 6.5] |
| detour minus stay | 6.2 [4.7, 7.7] | 4.2 [2.9, 5.5] | -1.6 [-4.0, 0.7] |
| lasting minus detour | 2.0 [0.1, 4.0] | -1.3 [-3.0, 0.4] | 5.6 [2.5, 8.7] |

Without the resolver: the share of steps with at least one cited name, resolved or not, that matches no plumbing pattern: stay 38.3 [37.8, 38.8], detour 44.7 [43.2, 46.3], lasting 43.7 [42.2, 45.4].

**Reading.** About two thirds of switch steps cite some name, against 57% of stays, so switch tactics are wordier. Among steps that cite a placed lemma, roughly two in five cite only plumbing, for every kind; lasting moves are slightly more plumbing-only than stays (3.7 [1.2, 6.2] points, all tiers) and detours are not. Only 7 to 11% of citing steps cite nothing but the reviewer's narrow plumbing, so casts and scalar actions alone are a minority. The resolver places under half of all cited names, and most unplaced names are root identities like `mul_comm`; they cannot add to any cross-area count because they have no area, but they do mean that plumbing is undercounted in the citation tables.

## 2. Lemma enrichment

The *weighted log-odds ratio with an informative Dirichlet prior* (Monroe, Colaresi and Quinn, 2008) compares how often a lemma is cited in two groups of steps. For lemma w with counts y1, y2 in groups of n1, n2 citations, and prior pseudo-counts a_w (summing to a0), delta_w = log((y1+a_w)/(n1+a0-y1-a_w)) - log((y2+a_w)/(n2+a0-y2-a_w)), and z_w = delta_w / sqrt(1/(y1+a_w) + 1/(y2+a_w)). The prior shrinks rare lemmas toward no difference; here a_w is 1000 times the lemma's share of all citations on move steps. A citation is one (step, lemma) pair, all tiers; the lemma is the resolved full name for strict tiers and the cited text otherwise. 756 lemmas cited at least 10 times are kept (578 of them cited at a switch). The z is a ranking score, not a test: with this many lemmas, |z| near 2 arises by chance, and most switch counts are under 20. Folder: the Mathlib folder of the resolved file; a *suffix guess* is a file found by the heuristic suffix tier, which can be the wrong lemma of the same name, and a *namespace guess* has only an area. Plumbing: the category, empty when the lemma is not plumbing. Most common move: the area pair the lemma most often accompanies, with its count.

Share of the top 25 that is plumbing: lasting vs stays 21/25, detours vs stays 18/25, lasting vs detours 24/25; among the 25 most stay-leaning lemmas (against lasting moves) 16/25.

### Lasting moves against stays (top 25 toward lasting)

| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `measurableSet_Ioi` | 27 | 20 | 13 | +5.6 |  | 28 | MeasureTheory/Measure (suffix guess) | 28 to 26 (11) |
| 2 | `Set.mem_setOf_eq` | 73 | 10 | 19 | +5.0 | ext_mem |  | (namespace guess) | 03 to 06 (4) |
| 3 | `norm_smul` | 64 | 21 | 17 | +4.8 | scalar_action | 46 | Analysis/Normed | 46 to 26 (6) |
| 4 | `ofReal_one` | 15 | 2 | 7 | +4.0 | cast | 28 | Data/ENNReal (suffix guess) | 11 to 30 (1) |
| 5 | `one_re` | 13 | 7 | 6 | +3.7 | trivial_value | 26 | Analysis/RCLike (suffix guess) | 30 to 26 (3) |
| 6 | `isOpen_Ioi` | 8 | 4 | 5 | +3.7 |  | 54 | Topology/Order | 28 to 26 (2) |
| 7 | `zsmul_eq_mul` | 5 | 3 | 4 | +3.5 | scalar_action | 11 | Data/Int | 12 to 11 (1) |
| 8 | `inv_le_inv` | 5 | 3 | 4 | +3.5 | order_identity |  | Algebra/Order | 26 to 11 (4) |
| 9 | `half_lt_self` | 5 | 1 | 4 | +3.5 | order_identity | 28 | Data/ENNReal (suffix guess) | 26 to 54 (1) |
| 10 | `sub_sub_sub_cancel_right` | 6 | 1 | 4 | +3.3 | ring_identity | 11 | Data/Nat (suffix guess) | 30 to 46 (1) |
| 11 | `min_le_right` | 18 | 8 | 6 | +3.2 | order_identity |  | Init/Order | 26 to 54 (2) |
| 12 | `ENNReal.ofReal_le_ofReal` | 12 | 0 | 5 | +3.2 | cast | 28 | Data/ENNReal | 28 to 26 (2) |
| 13 | `add_div` | 19 | 2 | 6 | +3.1 | ring_identity | 12 | Algebra/Field | 26 to 12 (2) |
| 14 | `ENNReal.ofReal_mul` | 9 | 0 | 4 | +2.9 | cast | 28 | Data/ENNReal | 28 to 26 (2) |
| 15 | `pow_ne_zero` | 37 | 9 | 8 | +2.9 | order_identity | 28 | Data/ENNReal (suffix guess) | 11 to 13 (1) |
| 16 | `Iio_mem_nhds` | 5 | 2 | 3 | +2.8 | ext_mem | 22 | Topology/Algebra (suffix guess) | 54 to 26 (1) |
| 17 | `le_mul_of_one_le_left` | 5 | 2 | 3 | +2.8 | order_identity |  | Algebra/Order | 26 to 54 (1) |
| 18 | `Set.mem_univ` | 10 | 1 | 4 | +2.8 | ext_mem |  | (namespace guess) | 03 to 15 (1) |
| 19 | `Int.cast_abs` | 11 | 4 | 4 | +2.7 | cast |  | Algebra/Order | 11 to 12 (1) |
| 20 | `mem_closedBall` | 6 | 3 | 3 | +2.7 | ext_mem | 34 | Analysis/ODE (suffix guess) | 46 to 26 (1) |
| 21 | `ofReal_neg` | 12 | 2 | 4 | +2.6 | cast | 30 | Data/Complex (suffix guess) | 30 to 26 (2) |
| 22 | `min_le_left` | 26 | 6 | 6 | +2.6 | order_identity |  | Init/Order | 26 to 11 (1) |
| 23 | `Nat.cast_le.2` | 12 | 1 | 4 | +2.6 | cast | 11 | (namespace guess) | 05 to 12 (1) |
| 24 | `Real.norm_eq_abs` | 70 | 15 | 11 | +2.6 |  | 26 | (namespace guess) | 46 to 26 (4) |
| 25 | `convex_ball` | 7 | 3 | 3 | +2.5 |  | 52 | Analysis/Convex | 26 to 46 (1) |

### Detours against stays (top 25 toward detours)

| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `measurableSet_Ioi` | 27 | 20 | 13 | +6.7 |  | 28 | MeasureTheory/Measure (suffix guess) | 28 to 26 (11) |
| 2 | `norm_smul` | 64 | 21 | 17 | +4.7 | scalar_action | 46 | Analysis/Normed | 46 to 26 (12) |
| 3 | `mul_le_of_le_one_right` | 7 | 8 | 0 | +4.6 | order_identity |  | Algebra/Order | 05 to 26 (2) |
| 4 | `pi_pos` | 10 | 8 | 2 | +4.3 |  | 26 | Analysis/SpecialFunctions (suffix guess) | 26 to 40 (2) |
| 5 | `half_pos` | 31 | 13 | 4 | +4.3 | order_identity | 28 | Data/ENNReal (suffix guess) | 26 to 54 (3) |
| 6 | `IsClosed.closure_subset_iff` | 4 | 6 | 0 | +4.1 |  | 54 | (namespace guess) | 54 to 28 (6) |
| 7 | `div_pos` | 46 | 15 | 5 | +3.9 | order_identity |  | Algebra/Order | 26 to 46 (3) |
| 8 | `one_re` | 13 | 7 | 6 | +3.5 | trivial_value | 26 | Analysis/RCLike (suffix guess) | 26 to 30 (2) |
| 9 | `ofReal_zero` | 9 | 6 | 3 | +3.5 | cast | 28 | Data/ENNReal (suffix guess) | 30 to 33 (2) |
| 10 | `min_le_right` | 18 | 8 | 6 | +3.5 | order_identity |  | Init/Order | 26 to 28 (2) |
| 11 | `add_pos` | 6 | 5 | 2 | +3.4 | order_identity | 26 | Data/Real (suffix guess) | 26 to 11 (2) |
| 12 | `ContinuousAt.continuousOn` | 6 | 5 | 2 | +3.4 |  | 54 | (namespace guess) | 26 to 28 (1) |
| 13 | `mul_le_mul_of_nonneg_left` | 44 | 13 | 2 | +3.4 | order_identity |  | (namespace guess) | 26 to 28 (3) |
| 14 | `Metric.mem_closure_iff.1` | 7 | 5 | 0 | +3.3 | ext_mem | 54 | (namespace guess) | 54 to 46 (4) |
| 15 | `Fintype.card` | 91 | 20 | 3 | +3.2 | glue_folder |  | (namespace guess) | 11 to 20 (2) |
| 16 | `two_ne_zero` | 67 | 16 | 3 | +3.2 | order_identity | 12 | Algebra/CharP (suffix guess) | 26 to 28 (2) |
| 17 | `ENNReal.ofReal_eq_zero` | 12 | 6 | 1 | +3.1 | cast | 28 | Data/ENNReal | 28 to 26 (4) |
| 18 | `orderOf_dvd_iff_pow_eq_one` | 8 | 5 | 1 | +3.1 | trivial_value | 20 | GroupTheory | 20 to 11 (5) |
| 19 | `Set.Ici` | 5 | 4 | 1 | +3.0 | glue_folder |  | (namespace guess) | 26 to 06 (2) |
| 20 | `exists_pos_mul_lt` | 5 | 4 | 1 | +3.0 | glue_folder |  | Algebra/Order | 26 to 46 (2) |
| 21 | `mul_le_mul` | 19 | 7 | 3 | +2.9 | order_identity | 54 | Order/Filter (suffix guess) | 26 to 30 (3) |
| 22 | `Nat.cast_add_one` | 10 | 5 | 0 | +2.9 | cast | 11 | (namespace guess) | 26 to 05 (2) |
| 23 | `norm_pow` | 6 | 4 | 0 | +2.9 |  | 11 | NumberTheory/Padics (suffix guess) | 46 to 26 (2) |
| 24 | `Real.norm_eq_abs` | 70 | 15 | 11 | +2.8 |  | 26 | (namespace guess) | 46 to 26 (6) |
| 25 | `Metric.ball` | 11 | 5 | 2 | +2.8 |  | 54 | (namespace guess) | 54 to 28 (2) |

### Lasting moves against detours (top 25 toward lasting)

| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `Set.mem_setOf_eq` | 73 | 10 | 19 | +2.4 | ext_mem |  | (namespace guess) | 03 to 06 (4) |
| 2 | `ofReal_one` | 15 | 2 | 7 | +1.9 | cast | 28 | Data/ENNReal (suffix guess) | 11 to 30 (1) |
| 3 | `ENNReal.ofReal_le_ofReal` | 12 | 0 | 5 | +1.7 | cast | 28 | Data/ENNReal | 28 to 26 (2) |
| 4 | `add_div` | 19 | 2 | 6 | +1.7 | ring_identity | 12 | Algebra/Field | 26 to 12 (2) |
| 5 | `map_natCast` | 15 | 0 | 4 | +1.6 | cast | 13 | RingTheory/Derivation (suffix guess) | 12 to 11 (2) |
| 6 | `neg_sub` | 58 | 3 | 7 | +1.6 | ring_identity | 18 | CategoryTheory/Abelian (suffix guess) | 46 to 28 (2) |
| 7 | `ENNReal.ofReal_mul` | 9 | 0 | 4 | +1.5 | cast | 28 | Data/ENNReal | 28 to 26 (2) |
| 8 | `half_lt_self` | 5 | 1 | 4 | +1.5 | order_identity | 28 | Data/ENNReal (suffix guess) | 26 to 54 (1) |
| 9 | `sub_sub_sub_cancel_right` | 6 | 1 | 4 | +1.5 | ring_identity | 11 | Data/Nat (suffix guess) | 30 to 46 (1) |
| 10 | `Set.Subset.trans` | 25 | 0 | 3 | +1.5 | glue_folder |  | (namespace guess) | 06 to 03 (1) |
| 11 | `Set.mem_univ` | 10 | 1 | 4 | +1.5 | ext_mem |  | (namespace guess) | 03 to 15 (1) |
| 12 | `Nat.cast_le.2` | 12 | 1 | 4 | +1.5 | cast | 11 | (namespace guess) | 05 to 12 (1) |
| 13 | `Nat.cast_inj` | 22 | 0 | 3 | +1.5 | cast | 11 | (namespace guess) | 05 to 15 (1) |
| 14 | `Finset.mem_range` | 20 | 0 | 3 | +1.5 | ext_mem | 05 | (namespace guess) | 05 to 12 (1) |
| 15 | `mul_div` | 13 | 0 | 3 | +1.4 | ring_identity |  | Algebra/Group | 12 to 11 (2) |
| 16 | `Nat.mod_lt` | 11 | 0 | 3 | +1.4 |  | 11 | (namespace guess) | 11 to 05 (2) |
| 17 | `Set.mem_singleton_iff` | 37 | 3 | 6 | +1.4 | ext_mem |  | (namespace guess) | 03 to 06 (1) |
| 18 | `pow_add` | 95 | 3 | 6 | +1.4 | ring_identity |  | Algebra/Group | 13 to 05 (1) |
| 19 | `not_lt` | 62 | 6 | 9 | +1.3 | logic | 06 | Order (suffix guess) | 03 to 11 (1) |
| 20 | `Finset.mem_image` | 23 | 0 | 2 | +1.2 | ext_mem | 05 | Data/Finset | 03 to 54 (1) |
| 21 | `Algebra.adjoin` | 20 | 0 | 2 | +1.2 | algebra_map | 13 | (namespace guess) | 12 to 11 (1) |
| 22 | `sub_add_sub_cancel` | 18 | 0 | 2 | +1.2 | ring_identity | 11 | Data/Nat (suffix guess) | 26 to 12 (1) |
| 23 | `Matrix.mul_one` | 18 | 0 | 2 | +1.2 | ring_identity | 15 | Data/Matrix | 05 to 12 (1) |
| 24 | `lt_trans` | 40 | 0 | 2 | +1.2 | order_identity |  | (namespace guess) | 05 to 26 (1) |
| 25 | `Nat.succ_ne_zero` | 16 | 0 | 2 | +1.2 | trivial_value | 11 | (namespace guess) | 11 to 12 (1) |

### Lasting moves against detours (top 25 toward detours)

| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `Fintype.card` | 91 | 20 | 3 | -2.4 | glue_folder |  | (namespace guess) | 11 to 20 (2) |
| 2 | `two_ne_zero` | 67 | 16 | 3 | -2.0 | order_identity | 12 | Algebra/CharP (suffix guess) | 26 to 28 (2) |
| 3 | `mul_le_mul_of_nonneg_left` | 44 | 13 | 2 | -1.9 | order_identity |  | (namespace guess) | 26 to 28 (3) |
| 4 | `le_of_eq` | 105 | 13 | 2 | -1.8 | order_identity | 11 | Data/Int (suffix guess) | 26 to 28 (2) |
| 5 | `mul_le_of_le_one_right` | 7 | 8 | 0 | -1.6 | order_identity |  | Algebra/Order | 05 to 26 (2) |
| 6 | `Finset.univ` | 33 | 6 | 0 | -1.6 |  | 05 | (namespace guess) | 05 to 51 (1) |
| 7 | `Set.univ_inter` | 24 | 6 | 0 | -1.6 | glue_folder |  | (namespace guess) | 28 to 26 (3) |
| 8 | `inv_mul_cancel` | 51 | 8 | 1 | -1.5 | ring_identity | 20 | Algebra/GroupWithZero | 12 to 13 (1) |
| 9 | `mem_Ioi` | 21 | 7 | 1 | -1.4 | ext_mem |  | (namespace guess) | 26 to 28 (2) |
| 10 | `Real.norm_of_nonneg` | 32 | 7 | 1 | -1.4 |  | 26 | (namespace guess) | 26 to 28 (2) |
| 11 | `half_pos` | 31 | 13 | 4 | -1.4 | order_identity | 28 | Data/ENNReal (suffix guess) | 26 to 54 (3) |
| 12 | `IsClosed.closure_subset_iff` | 4 | 6 | 0 | -1.4 |  | 54 | (namespace guess) | 54 to 28 (6) |
| 13 | `div_pos` | 46 | 15 | 5 | -1.4 | order_identity |  | Algebra/Order | 26 to 46 (3) |
| 14 | `Nat.cast_add_one` | 10 | 5 | 0 | -1.4 | cast | 11 | (namespace guess) | 26 to 05 (2) |
| 15 | `Nat.pos_of_ne_zero` | 56 | 5 | 0 | -1.3 | trivial_value | 11 | (namespace guess) | 11 to 12 (3) |
| 16 | `Metric.mem_closure_iff.1` | 7 | 5 | 0 | -1.3 | ext_mem | 54 | (namespace guess) | 54 to 46 (4) |
| 17 | `inter_comm` | 52 | 9 | 2 | -1.3 |  | 05 | Data/Finset (suffix guess) | 54 to 26 (3) |
| 18 | `ENNReal.ofReal_eq_zero` | 12 | 6 | 1 | -1.3 | cast | 28 | Data/ENNReal | 28 to 26 (4) |
| 19 | `pi_pos` | 10 | 8 | 2 | -1.3 |  | 26 | Analysis/SpecialFunctions (suffix guess) | 26 to 40 (2) |
| 20 | `sub_sub` | 18 | 6 | 1 | -1.3 | ring_identity | 03 | SetTheory/Ordinal (suffix guess) | 46 to 26 (2) |
| 21 | `Nat.prime_two` | 18 | 4 | 0 | -1.3 |  | 11 | Data/Nat | 11 to 20 (3) |
| 22 | `Finset.card` | 16 | 4 | 0 | -1.3 |  | 05 | (namespace guess) | 05 to 20 (2) |
| 23 | `ENNReal.half_pos` | 14 | 4 | 0 | -1.3 | order_identity | 28 | Data/ENNReal | 28 to 40 (1) |
| 24 | `add_nonneg` | 13 | 4 | 0 | -1.3 | order_identity |  | (namespace guess) | 26 to 54 (1) |
| 25 | `two_smul` | 12 | 4 | 0 | -1.3 | scalar_action | 15 | Algebra/Module | 15 to 52 (2) |

### Lasting moves against stays (top 25 toward stays)

| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `Set.range` | 108 | 5 | 2 | -1.5 | glue_folder |  | (namespace guess) |  |
| 2 | `Nat.pos_of_ne_zero` | 56 | 5 | 0 | -1.5 | trivial_value | 11 | (namespace guess) |  |
| 3 | `Submodule.span` | 54 | 1 | 0 | -1.5 |  | 15 | (namespace guess) |  |
| 4 | `le_of_eq` | 105 | 13 | 2 | -1.4 | order_identity | 11 | Data/Int (suffix guess) |  |
| 5 | `pow_succ` | 95 | 5 | 2 | -1.3 | ring_identity | 13 | RingTheory/Nilpotent (suffix guess) |  |
| 6 | `SetLike.mem_coe` | 69 | 2 | 1 | -1.3 | cast | 08 | (namespace guess) |  |
| 7 | `List.prod_cons` | 44 | 1 | 0 | -1.3 |  | 05 | Algebra/BigOperators |  |
| 8 | `lt_or_le` | 41 | 0 | 0 | -1.3 | order_identity | 11 | Data/Int (suffix guess) |  |
| 9 | `MeasureTheory.lintegral_indicator` | 38 | 0 | 0 | -1.2 |  | 28 | MeasureTheory/Integral |  |
| 10 | `Ideal.span` | 64 | 4 | 1 | -1.2 |  | 13 | (namespace guess) |  |
| 11 | `Algebra.smul_def` | 87 | 3 | 2 | -1.2 | scalar_action | 13 | (namespace guess) |  |
| 12 | `pow_succ'` | 108 | 7 | 3 | -1.2 | ring_identity |  | Algebra/Group |  |
| 13 | `mul_apply` | 35 | 1 | 0 | -1.2 | unfolding | 16 | Algebra/MonoidAlgebra (suffix guess) |  |
| 14 | `eq_or_lt_of_le` | 35 | 2 | 0 | -1.2 | order_identity |  | (namespace guess) |  |
| 15 | `dvd_mul_right` | 34 | 0 | 0 | -1.2 |  | 08 | (namespace guess) |  |
| 16 | `Set.singleton_subset_iff` | 34 | 0 | 0 | -1.2 | glue_folder |  | (namespace guess) |  |
| 17 | `Matrix.mul_assoc` | 34 | 1 | 0 | -1.2 | ring_identity | 15 | Data/Matrix |  |
| 18 | `Finset.mem_coe` | 33 | 1 | 0 | -1.1 | cast | 05 | (namespace guess) |  |
| 19 | `IsScalarTower.algebraMap_eq` | 32 | 0 | 0 | -1.1 | scalar_action | 16 | Algebra/Algebra |  |
| 20 | `Finset.univ` | 33 | 6 | 0 | -1.1 |  | 05 | (namespace guess) |  |
| 21 | `whisker_exchange` | 28 | 0 | 0 | -1.1 |  | 18 | CategoryTheory/Monoidal (suffix guess) |  |
| 22 | `cons_append` | 28 | 0 | 0 | -1.1 |  | 68 | Data/Seq (suffix guess) |  |
| 23 | `mem_cons_self` | 27 | 0 | 0 | -1.0 | ext_mem |  | (namespace guess) |  |
| 24 | `List.append_assoc` | 27 | 1 | 0 | -1.0 | glue_folder |  | (namespace guess) |  |
| 25 | `Finset.sum_eq_single` | 27 | 2 | 0 | -1.0 |  | 05 | (namespace guess) |  |

### Detours against stays (top 25 toward stays)

| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `pow_add` | 95 | 3 | 6 | -1.7 | ring_identity |  | Algebra/Group |  |
| 2 | `lt_or_le` | 41 | 0 | 0 | -1.6 | order_identity | 11 | Data/Int (suffix guess) |  |
| 3 | `lt_trans` | 40 | 0 | 2 | -1.5 | order_identity |  | (namespace guess) |  |
| 4 | `Algebra.smul_def` | 87 | 3 | 2 | -1.5 | scalar_action | 13 | (namespace guess) |  |
| 5 | `Submodule.span` | 54 | 1 | 0 | -1.5 |  | 15 | (namespace guess) |  |
| 6 | `MeasureTheory.lintegral_indicator` | 38 | 0 | 0 | -1.5 |  | 28 | MeasureTheory/Integral |  |
| 7 | `SetLike.mem_coe` | 69 | 2 | 1 | -1.5 | cast | 08 | (namespace guess) |  |
| 8 | `Set.singleton_subset_iff` | 34 | 0 | 0 | -1.4 | glue_folder |  | (namespace guess) |  |
| 9 | `dvd_mul_right` | 34 | 0 | 0 | -1.4 |  | 08 | (namespace guess) |  |
| 10 | `IsScalarTower.algebraMap_eq` | 32 | 0 | 0 | -1.4 | scalar_action | 16 | Algebra/Algebra |  |
| 11 | `Set.range` | 108 | 5 | 2 | -1.4 | glue_folder |  | (namespace guess) |  |
| 12 | `Set.mem_image` | 46 | 1 | 1 | -1.3 | ext_mem |  | (namespace guess) |  |
| 13 | `inv_one` | 30 | 0 | 1 | -1.3 | ring_identity | 08 | Algebra (suffix guess) |  |
| 14 | `Int.cast_neg` | 29 | 0 | 1 | -1.3 | cast | 11 | Data/Int |  |
| 15 | `List.prod_cons` | 44 | 1 | 0 | -1.3 |  | 05 | Algebra/BigOperators |  |
| 16 | `whisker_exchange` | 28 | 0 | 0 | -1.3 |  | 18 | CategoryTheory/Monoidal (suffix guess) |  |
| 17 | `cons_append` | 28 | 0 | 0 | -1.3 |  | 68 | Data/Seq (suffix guess) |  |
| 18 | `mem_cons_self` | 27 | 0 | 0 | -1.3 | ext_mem |  | (namespace guess) |  |
| 19 | `List.length` | 27 | 0 | 1 | -1.3 | glue_folder |  | (namespace guess) |  |
| 20 | `MeasureTheory.lintegral_const` | 42 | 1 | 1 | -1.2 |  | 28 | MeasureTheory/Integral |  |
| 21 | `Nat.cast_le` | 26 | 0 | 0 | -1.2 | cast | 11 | (namespace guess) |  |
| 22 | `IsLocalization.map_comp` | 26 | 0 | 1 | -1.2 |  | 13 | (namespace guess) |  |
| 23 | `mul_rpow` | 26 | 0 | 1 | -1.2 |  | 26 | Analysis/SpecialFunctions (suffix guess) |  |
| 24 | `withDensity_apply` | 25 | 0 | 0 | -1.2 | unfolding | 60 | Probability/Kernel (suffix guess) |  |
| 25 | `Set.Subset.trans` | 25 | 0 | 3 | -1.2 | glue_folder |  | (namespace guess) |  |

### Non-plumbing lemmas only

The same scores restricted to lemmas that are not plumbing (top 15 toward lasting moves against stays, toward detours against stays, and toward lasting moves against detours).

Toward lasting moves, against stays:

| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `measurableSet_Ioi` | 27 | 20 | 13 | +5.6 |  | 28 | MeasureTheory/Measure (suffix guess) | 28 to 26 (11) |
| 2 | `isOpen_Ioi` | 8 | 4 | 5 | +3.7 |  | 54 | Topology/Order | 28 to 26 (2) |
| 3 | `Real.norm_eq_abs` | 70 | 15 | 11 | +2.6 |  | 26 | (namespace guess) | 46 to 26 (4) |
| 4 | `convex_ball` | 7 | 3 | 3 | +2.5 |  | 52 | Analysis/Convex | 26 to 46 (1) |
| 5 | `rpow_nonneg` | 13 | 5 | 4 | +2.5 |  | 26 | Analysis/SpecialFunctions (suffix guess) | 26 to 28 (2) |
| 6 | `norm_mul_le` | 8 | 1 | 3 | +2.4 |  | 20 | GroupTheory/FreeGroup (suffix guess) | 46 to 26 (2) |
| 7 | `Nat.mod_lt` | 11 | 0 | 3 | +2.0 |  | 11 | (namespace guess) | 11 to 05 (2) |
| 8 | `Complex.exp_add` | 12 | 2 | 3 | +1.9 |  | 30 | Data/Complex | 33 to 30 (2) |
| 9 | `ContinuousAt.continuousOn` | 6 | 5 | 2 | +1.9 |  | 54 | (namespace guess) | 26 to 30 (1) |
| 10 | `measure_univ` | 14 | 4 | 3 | +1.8 |  | 28 | (namespace guess) | 28 to 26 (3) |
| 11 | `continuous_const` | 32 | 8 | 5 | +1.7 |  | 06 | Order (suffix guess) | 54 to 15 (1) |
| 12 | `Finset.sum_const` | 15 | 3 | 3 | +1.7 |  | 05 | (namespace guess) | 05 to 15 (1) |
| 13 | `norm_mul` | 34 | 9 | 5 | +1.6 |  | 11 | (namespace guess) | 11 to 26 (1) |
| 14 | `intervalIntegral.integral_of_le` | 16 | 3 | 3 | +1.6 |  | 28 | MeasureTheory/Integral | 26 to 28 (1) |
| 15 | `norm_add_le` | 17 | 3 | 3 | +1.5 |  | 22 | Topology/Algebra (suffix guess) | 46 to 06 (2) |

Toward detours, against stays:

| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `measurableSet_Ioi` | 27 | 20 | 13 | +6.7 |  | 28 | MeasureTheory/Measure (suffix guess) | 28 to 26 (11) |
| 2 | `pi_pos` | 10 | 8 | 2 | +4.3 |  | 26 | Analysis/SpecialFunctions (suffix guess) | 26 to 40 (2) |
| 3 | `IsClosed.closure_subset_iff` | 4 | 6 | 0 | +4.1 |  | 54 | (namespace guess) | 54 to 28 (6) |
| 4 | `ContinuousAt.continuousOn` | 6 | 5 | 2 | +3.4 |  | 54 | (namespace guess) | 26 to 28 (1) |
| 5 | `norm_pow` | 6 | 4 | 0 | +2.9 |  | 11 | NumberTheory/Padics (suffix guess) | 46 to 26 (2) |
| 6 | `Real.norm_eq_abs` | 70 | 15 | 11 | +2.8 |  | 26 | (namespace guess) | 46 to 26 (6) |
| 7 | `Metric.ball` | 11 | 5 | 2 | +2.8 |  | 54 | (namespace guess) | 54 to 28 (2) |
| 8 | `tendsto_pi_nhds` | 7 | 4 | 0 | +2.7 |  | 54 | Topology | 54 to 28 (4) |
| 9 | `norm_mul` | 34 | 9 | 5 | +2.6 |  | 11 | (namespace guess) | 30 to 26 (4) |
| 10 | `isOpen_Ioi` | 8 | 4 | 5 | +2.6 |  | 54 | Topology/Order | 54 to 30 (2) |
| 11 | `rpow_nonneg` | 13 | 5 | 4 | +2.5 |  | 26 | Analysis/SpecialFunctions (suffix guess) | 26 to 28 (2) |
| 12 | `continuous_const` | 32 | 8 | 5 | +2.4 |  | 06 | Order (suffix guess) | 54 to 18 (3) |
| 13 | `eval_X` | 15 | 5 | 2 | +2.3 |  | 12 | FieldTheory/RatFunc (suffix guess) | 12 to 11 (2) |
| 14 | `direction_affineSpan` | 10 | 4 | 0 | +2.3 |  | 15 | LinearAlgebra/AffineSpace | 51 to 15 (3) |
| 15 | `Real.rpow_nonneg` | 11 | 4 | 1 | +2.2 |  | 26 | Analysis/SpecialFunctions | 26 to 28 (2) |

Toward lasting moves, against detours:

| # | lemma | stay | detour | lasting | z | plumbing | area | folder | most common move |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `Nat.mod_lt` | 11 | 0 | 3 | +1.4 |  | 11 | (namespace guess) | 11 to 05 (2) |
| 2 | `gcd_dvd_left` | 12 | 0 | 2 | +1.2 |  | 13 | RingTheory (suffix guess) | 11 to 37 (1) |
| 3 | `norm_mul_le` | 8 | 1 | 3 | +1.2 |  | 20 | GroupTheory/FreeGroup (suffix guess) | 46 to 26 (2) |
| 4 | `Finset.sum_le_sum` | 10 | 0 | 2 | +1.2 |  | 05 | (namespace guess) | 05 to 12 (1) |
| 5 | `Real.pi_pos.le` | 9 | 0 | 2 | +1.2 |  | 26 | (namespace guess) | 26 to 51 (1) |
| 6 | `MeasurableSet.iUnion` | 36 | 1 | 3 | +1.2 |  | 28 | MeasureTheory/MeasurableSpace | 28 to 03 (2) |
| 7 | `card_singleton` | 13 | 0 | 1 | +0.9 |  | 05 | Data/Multiset (suffix guess) | 05 to 11 (1) |
| 8 | `log_rpow` | 14 | 0 | 1 | +0.9 |  | 26 | (namespace guess) | 26 to 12 (1) |
| 9 | `gcd_dvd_right` | 12 | 0 | 1 | +0.9 |  | 13 | RingTheory (suffix guess) | 11 to 37 (1) |
| 10 | `MeasurableSet.disjointed` | 12 | 0 | 1 | +0.9 |  | 28 | (namespace guess) | 28 to 54 (1) |
| 11 | `rpow_add` | 11 | 0 | 1 | +0.9 |  | 26 | (namespace guess) | 33 to 26 (1) |
| 12 | `star_add` | 11 | 0 | 1 | +0.9 |  | 16 | Algebra/Star (suffix guess) | 46 to 26 (1) |
| 13 | `log_div` | 11 | 0 | 1 | +0.9 |  | 26 | Analysis/SpecialFunctions (suffix guess) | 30 to 12 (1) |
| 14 | `star_mul` | 10 | 0 | 1 | +0.9 |  | 16 | Algebra/Star (suffix guess) | 46 to 26 (1) |
| 15 | `LinearMap.ker_eq_bot` | 10 | 0 | 1 | +0.9 |  | 15 | (namespace guess) | 15 to 46 (1) |

Position check. Lasting moves sit late in proofs by construction (a move into the last labelled step cannot be followed by a return), so a lemma that closes proofs could look lasting for that reason alone. Restricting switches to those with 2 or more labelled steps after the destination keeps 1,976 lasting moves and 5,157 detours. Of the top 25 lemmas toward lasting moves (against stays), 12 stay in the top 25 and the rank correlation of z over lemmas cited at a switch is 0.77.

**Reading.** The top lists are mostly plumbing (21 of the 25 lemmas most enriched at lasting moves against stays, 18 of 25 at detours), and their counts at switches are small (most under 20), so individual ranks are fragile. The non-plumbing lemmas that lean toward switches come from one cluster of fields: measure, integration, topology, norms and real powers (`measurableSet_Ioi`, `isOpen_Ioi`, `Real.norm_eq_abs`, `convex_ball`, `rpow_nonneg`, `intervalIntegral.integral_of_le`), which is where the judges' switches are densest (codes 26, 28, 30, 46, 54). The same lemmas head both the lasting and the detour lists: seven of the top 15 non-plumbing lemmas toward lasting moves are also in the top 15 toward detours, and `measurableSet_Ioi` most often accompanies the same move (28 to 26) in both. Detours add side facts: positivity (`pi_pos`), closure, balls and limits (`IsClosed.closure_subset_iff`, `Metric.ball`, `tendsto_pi_nhds`). Against detours directly, the largest |z| of a non-plumbing lemma is 1.6 (`Finset.univ`, 6 detours, no lasting move), and every lemma near the top of either side has 3 or fewer lasting citations: the data cannot tell the two kinds apart by lemma. Several heuristic-tier folders are wrong lemmas of the same name (`norm_mul_le` placed in GroupTheory/FreeGroup, `continuous_const` in Order), which is why the strict tiers carry the main numbers.

## 3. Interface lemmas: does a lemma from the destination carry the move?

At a switch from area A to area B, among steps that cite at least one lemma with an area: the share citing a lemma whose own area is B (destination), A (origin), or neither. *Expected* is the rate at which stays in A cite a lemma from B, averaged over the same A to B pairs; *lift* is observed over expected. *Of all* is the share of every move of that kind (with or without a cited lemma) that cites a lemma from the destination area. *Lasting, room 2+* keeps lasting moves with 2 or more labelled steps after the destination, so a return was possible.

| tiers / lemmas | kind | steps | destination | origin | only other areas | expected destination | lift | destination, of all |
|---|---|---|---|---|---|---|---|---|
| strict, all lemmas | lasting | 786 | 17.7 [15.1, 20.4] | 60.8 [57.4, 64.5] | 23.0 [19.9, 26.1] | 7.2 [6.2, 8.3] | 2.46 [2.06, 2.92] | 3.8 [3.2, 4.4] |
| strict, all lemmas | lasting, room 2+ | 440 | 17.7 [14.3, 21.3] | 58.4 [53.9, 62.8] | 25.5 [21.5, 29.5] | 7.4 [6.2, 8.9] | 2.40 [1.87, 3.03] | 3.9 [3.2, 4.9] |
| strict, all lemmas | detour | 1,087 | 16.7 [14.3, 19.0] | 64.3 [61.4, 67.4] | 22.2 [19.5, 24.9] | 6.6 [5.7, 7.5] | 2.54 [2.16, 2.95] | 3.3 [2.8, 3.9] |
| strict, non plumbing | lasting | 504 | 15.9 [12.6, 19.0] | 64.1 [60.0, 68.5] | 20.8 [17.1, 24.5] | 6.9 [5.6, 8.4] | 2.29 [1.82, 2.86] | 2.2 [1.7, 2.7] |
| strict, non plumbing | lasting, room 2+ | 279 | 14.3 [10.3, 18.7] | 62.4 [57.0, 68.0] | 23.7 [18.7, 28.9] | 6.8 [5.2, 8.5] | 2.10 [1.51, 2.92] | 2.0 [1.4, 2.7] |
| strict, non plumbing | detour | 762 | 16.9 [14.2, 19.8] | 65.1 [61.6, 68.7] | 20.1 [17.0, 23.2] | 6.4 [5.4, 7.7] | 2.63 [2.19, 3.11] | 2.4 [2.0, 2.9] |
| all, all lemmas | lasting | 1,383 | 17.9 [16.0, 19.9] | 57.0 [54.4, 59.6] | 28.1 [25.6, 30.3] | 8.1 [7.4, 8.8] | 2.21 [1.96, 2.48] | 6.7 [6.0, 7.6] |
| all, all lemmas | lasting, room 2+ | 776 | 18.2 [15.6, 20.8] | 57.2 [53.8, 60.7] | 28.0 [24.8, 31.0] | 8.0 [7.1, 8.9] | 2.28 [1.95, 2.68] | 7.1 [6.1, 8.3] |
| all, all lemmas | detour | 1,933 | 17.9 [16.2, 19.7] | 60.4 [58.1, 62.7] | 26.6 [24.4, 28.8] | 7.4 [6.8, 8.0] | 2.43 [2.17, 2.66] | 6.4 [5.7, 7.1] |
| all, non plumbing | lasting | 849 | 15.5 [13.1, 17.9] | 62.1 [58.8, 65.3] | 24.0 [21.1, 26.9] | 7.0 [6.1, 8.1] | 2.21 [1.88, 2.62] | 3.6 [3.0, 4.2] |
| all, non plumbing | lasting, room 2+ | 489 | 15.3 [12.2, 18.6] | 62.8 [58.4, 66.9] | 23.3 [19.7, 26.9] | 6.8 [5.6, 8.0] | 2.26 [1.82, 2.90] | 3.8 [3.0, 4.7] |
| all, non plumbing | detour | 1,323 | 17.7 [15.5, 19.9] | 62.9 [60.1, 65.8] | 22.7 [20.3, 25.2] | 6.6 [5.9, 7.5] | 2.67 [2.29, 3.02] | 4.3 [3.8, 4.9] |
| all, non narrow | lasting | 1,240 | 16.3 [14.3, 18.4] | 57.0 [54.2, 59.8] | 28.8 [26.2, 31.2] | 7.6 [6.9, 8.5] | 2.15 [1.87, 2.45] | 5.5 [4.8, 6.3] |
| all, non narrow | lasting, room 2+ | 702 | 16.7 [14.1, 19.5] | 57.3 [53.7, 60.9] | 28.5 [25.1, 31.7] | 7.6 [6.7, 8.6] | 2.19 [1.83, 2.64] | 5.9 [5.0, 7.0] |
| all, non narrow | detour | 1,754 | 17.1 [15.2, 18.9] | 60.0 [57.6, 62.6] | 27.1 [24.8, 29.5] | 7.0 [6.4, 7.7] | 2.46 [2.17, 2.72] | 5.5 [4.9, 6.2] |

Stays, for scale (share citing a lemma from their own area): strict, all lemmas 73.0 [71.8, 74.3]; all, non plumbing 68.8 [67.6, 69.9].

Lasting minus detour, percentage points: strict, non plumbing: destination -1.1 [-5.3, 2.9], origin -1.0 [-6.3, 4.3]; all, non plumbing: destination -2.1 [-5.2, 1.1], origin -0.8 [-4.8, 3.0].

**Reading.** At about 60% of switches that cite a lemma with an area, the cited lemma is from the area the proof is leaving, and at about a sixth from the area it is entering; a fifth to a quarter cite only third areas. The destination rate is 2.1 to 2.7 times what stays in the origin area cite, so destination lemmas are over-represented at switches, but lasting moves and detours show the same rates (lasting minus detour, destination: -1.1 [-5.3, 2.9] points, strict tiers, non-plumbing). Keeping only lasting moves with room to return changes nothing. Counted over all lasting moves, including those that cite no placed lemma, 2.2% [1.7, 2.7] cite a non-plumbing, exactly placed lemma from the destination area.

## 4. The reviewer's question: retrieval restricted to the goal's area

The share of steps citing at least one lemma whose area differs from the step's consensus area: a retriever that only offers lemmas from the goal's own area would miss a cited premise on these steps. Base: steps with a consensus area and at least one area-bearing lemma under the paper's definition (glue folders give no area). Rows remove plumbing from the numerator only, so the base is the same in every row; the second number divides instead by the steps that still cite an area-bearing lemma after the removal.

**strict tiers.**

| lemmas counted | all steps | stay | detour | lasting | end | switch, adjacent only | of all goal steps | kept base, all steps |
|---|---|---|---|---|---|---|---|---|
| glue folders kept | 35.4 [34.1, 36.6] | 33.9 [32.6, 35.3] | 45.4 [42.4, 48.5] | 46.8 [43.3, 50.3] | 34.8 [32.2, 37.4] | 47.2 [44.3, 50.1] | 8.5 [8.2, 8.8] | 41.8 [40.5, 43.0] |
| paper | 33.1 [31.9, 34.4] | 31.8 [30.5, 33.1] | 42.8 [39.7, 45.9] | 44.1 [40.7, 47.6] | 32.1 [29.6, 34.7] | 44.3 [41.4, 47.3] | 5.9 [5.6, 6.1] | 33.1 [31.9, 34.4] |
| no narrow plumbing | 26.9 [25.8, 28.1] | 25.9 [24.8, 27.1] | 35.2 [32.3, 38.4] | 34.9 [31.5, 38.2] | 25.0 [22.6, 27.4] | 35.6 [32.9, 38.4] | 4.8 [4.5, 5.0] | 30.1 [28.8, 31.4] |
| no plumbing | 19.3 [18.4, 20.3] | 18.6 [17.6, 19.7] | 26.8 [24.0, 29.5] | 24.3 [21.1, 27.4] | 17.1 [15.0, 19.1] | 26.5 [23.8, 29.1] | 3.4 [3.2, 3.6] | 28.2 [26.8, 29.6] |

Of the 6,573 cross-area citations under the paper's definition, 22.3 [20.5, 24.2]% are narrow plumbing and 45.7 [43.7, 47.5]% are plumbing under the broad definition. Lasting moves with room 2+: paper 47.3 [42.9, 51.7], no plumbing 24.8 [20.7, 28.8].

Base steps: all 16,147, stay 12,951, detour 1,087, lasting 786, end 1,323. Paper minus no plumbing (all steps): 13.8 [13.1, 14.5] points. Lasting minus stay: paper 12.4 [8.7, 15.9]; no narrow plumbing 9.0 [5.3, 12.4]; no plumbing 5.7 [2.5, 8.9] points.

**all tiers.**

| lemmas counted | all steps | stay | detour | lasting | end | switch, adjacent only | of all goal steps | kept base, all steps |
|---|---|---|---|---|---|---|---|---|
| glue folders kept | 50.6 [49.6, 51.5] | 49.6 [48.5, 50.7] | 57.7 [55.4, 60.1] | 58.1 [55.7, 60.7] | 49.4 [47.4, 51.5] | 59.0 [56.7, 61.3] | 19.9 [19.4, 20.3] | 54.9 [54.0, 55.8] |
| paper | 47.1 [46.1, 48.0] | 46.2 [45.1, 47.3] | 53.5 [51.2, 55.9] | 53.8 [51.3, 56.3] | 45.9 [43.9, 47.8] | 54.8 [52.5, 57.0] | 14.8 [14.4, 15.2] | 47.1 [46.1, 48.0] |
| no narrow plumbing | 40.9 [39.9, 41.8] | 40.2 [39.2, 41.3] | 46.9 [44.4, 49.1] | 46.5 [43.8, 49.0] | 38.9 [36.9, 40.9] | 47.7 [45.3, 49.9] | 12.8 [12.5, 13.2] | 44.8 [43.8, 45.9] |
| no plumbing | 24.5 [23.7, 25.3] | 24.2 [23.4, 25.1] | 30.8 [28.6, 32.9] | 27.3 [25.0, 29.6] | 20.4 [18.8, 22.0] | 29.8 [27.6, 31.9] | 7.7 [7.4, 8.0] | 37.6 [36.5, 38.8] |

Of the 19,299 cross-area citations under the paper's definition, 18.7 [17.6, 19.7]% are narrow plumbing and 54.9 [53.7, 56.0]% are plumbing under the broad definition. Lasting moves with room 2+: paper 53.1 [49.7, 56.6], no plumbing 26.9 [23.9, 30.1].

Base steps: all 28,639, stay 22,887, detour 1,933, lasting 1,383, end 2,436. Paper minus no plumbing (all steps): 22.6 [21.9, 23.3] points. Lasting minus stay: paper 7.6 [4.9, 10.2]; no narrow plumbing 6.3 [3.5, 9.0]; no plumbing 3.0 [0.6, 5.4] points.

**Reading.** The 33.1% in the paper counts every placed lemma outside glue folders, including casts. Removing the reviewer's narrow plumbing lowers it by about 6 points, and removing the broad list by about 14 points. The broad list is an upper bound on plumbing: its membership pattern also removes genuine topology facts such as `Iio_mem_nhds` and `Metric.mem_closure_iff`, its trivial-value pattern removes evaluations such as `Real.cos_zero`, and the cast pattern removes `ofReal_re` and `ENNReal.ofReal_le_ofReal`, which are casts in Lean but are also the passage from the reals to the complex numbers or to measures. So 19.3% is a floor and 26.9% is the figure under the reviewer's own definition. Two scale notes: the base is the 18% of consensus-labelled steps that cite an exactly placed lemma with an area, so across all labelled steps the narrow-plumbing-free share is 4.8% [4.5, 5.0]; and switches that join two adjacent tactic steps give the same picture as all switches.

**Gap to the paper.** None: the paper's row is the `paper` row of the strict-tier table, computed from the same citation table and the same bootstrap draws as `bridge_lemmas.py`, so its estimate and interval match to the decimal. The rows above it add glue-folder lemmas back (35.4%); the rows below remove plumbing.

## 5. Worked examples

Rule: take lemmas that are not plumbing and are placed by the strict tiers, in decreasing z of lasting moves against stays; for each, the first lasting move (by proof id, then step) where the lemma's own area is the destination area, skipping files already used; one example per lemma, five examples.

1. `FiberBundle.exists_trivialization_Icc_subset` (Topology/FiberBundle/Basic.lean, step 29): from 55 Algebraic topology to 54 General topology. Lemma `isOpen_Ioi` (z = +3.7). Tactic: `refine ⟨d, hdcb, (ec.restrOpen (Iio d) isOpen_Iio).disjointUnion (ed.restrOpen (Ioi c) isOpen_Ioi) (he.mono inter_subset_right inter_subset_right), fun x hx => ?_⟩`

2. `HurwitzZeta.hasSum_int_evenKernel` (NumberTheory/LSeries/HurwitzZetaEven.lean, step 4): from 33 Special functions to 30 Functions of a complex variable. Lemma `Complex.exp_add` (z = +1.9). Tactic: `rw [jacobiTheta₂_term, ← Complex.exp_add]`

3. `MeasureTheory.lintegral_comp_eq_lintegral_meas_le_mul_of_measurable_of_sigmaFinite` (MeasureTheory/Integral/Layercake.lean, step 15): from 26 Real functions to 28 Measure and integration. Lemma `intervalIntegral.integral_of_le` (z = +1.6). Tactic: `exact intervalIntegral.integral_of_le (f_nn ω)`

4. `WeakFEPair.Λ_residue_zero` (NumberTheory/LSeries/AbstractFuncEq.lean, step 9): from 30 Functions of a complex variable to 54 General topology. Lemma `nhdsWithin_le_nhds` (z = +0.5). Tactic: `exact (continuousAt_id.smul ((continuousAt_const.div ((continuous_sub_left _).continuousAt) (by simpa using P.hk.ne')).smul continuousAt_const)).mono_left nhdsWithin_le_nhds`

5. `Real.tendsto_integral_gaussian_smul'` (Analysis/Fourier/Inversion.lean, step 33): from 30 Functions of a complex variable to 26 Real functions. Lemma `Real.rpow_mul` (z = +0.2). Tactic: `rw [mul_cpow_ofReal_nonneg pi_nonneg hc.le, ← rpow_natCast, ← rpow_mul hc.le, mul_comm, ofReal_cpow pi_nonneg, ofReal_cpow hc.le]`

**Reading.** The rule keeps only exactly placed, non-plumbing lemmas, and few such lemmas are enriched at lasting moves, so the fourth and fifth examples come from lemmas with z below 1. The first three are clean cases of a lemma from the destination field doing the work: an openness fact about rays (general topology) inside a fiber-bundle proof, the addition law of the complex exponential inside a theta-function computation, and the identification of an interval integral with a Lebesgue integral inside a layer-cake proof.

## Reproduce

```
PYTHONPATH=src python -m markov_lean.lemma_kinds --premise results/premise-switches/all_proofs/labels.parquet --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet --out results/robustness/lemma_kinds --text results/robustness/lemma_kinds/notes.json
```

Runtime 41 s. Inputs: {'premise': 'results/premise-switches/all_proofs/labels.parquet', 'labels': 'data/pilot3/judge_labels.parquet', 'steps': 'data/pilot3/sample_steps.parquet'}.
