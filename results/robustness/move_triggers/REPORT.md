# What triggers moves between areas, and where the judges disagree

Analysis of existing labels only (no new model calls). Draft numbers for the appendix; every interval is a 95% bootstrap interval over proofs (1000 resamples; the same resamples are used for every label source, so comparisons between judges are paired).

## Terms

- **Consensus label**: the two-digit Mathematics Subject Classification (MSC 2020) code on which both Claude judges (Haiku 5.5 and Sonnet 5.5) agree for a proof step's goal. Steps where they disagree are dropped.
- **Move**: a pair of consecutive labelled steps in one proof, credited to the tactic that produced the first. A **switch** is a move whose two areas differ.
- **Ratio**: observed switch rate divided by the rate expected if the same labels were shuffled within each proof (the paper's raw coherence ratio). Below 1 means the proof stays in an area longer than chance.
- **Lasting move**: a switch after which the proof never returns to the area it left; a **detour** returns. Only switches with at least 3 labelled steps after them count (eligible switches).
- **Tactic family**: structural: introduce, split or destructure the goal (intro, rintro, cases, rcases, obtain, induction, constructor, by_cases, ext, use, left/right, by_contra, specialize, ...); claim: state an intermediate goal (have, show, suffices, calc, change, set, let); rewrite: rewrite with equations (rw, rwa, erw, nth_rw, simp_rw, conv, unfold); simp: simplifier and cast normalisation (simp, simpa, simp_all, dsimp, field_simp, push_cast, norm_cast, exact_mod_cast, push_neg); exact/apply: close or reduce the goal with a named term or lemma (exact, apply, refine, convert, exacts); arith. automation: general decision procedures and solvers (norm_num, linarith, nlinarith, positivity, ring, omega, decide, aesop, tauto, abel, linear_combination, rfl, assumption, trivial); domain automation: field-specific automation (filter_upwards, measurability, fun_prop, continuity, gcongr, bound, mono); other: every other tactic.
- **Boundary step**: a step whose nearest consensus neighbours before and after carry different areas; an **interior step** has the same area on both sides.

## A. Which tactics trigger moves

| family | moves | share_of_moves | switch_rate | ratio | ratio_lo | ratio_hi | eligible_switches | lasting_share | lasting_lo | lasting_hi | shuffle_lasting_share |
|---|---|---|---|---|---|---|---|---|---|---|---|
| structural | 19182 | 0.235 | 0.063 | 0.489 | 0.466 | 0.518 | 921 | 0.187 | 0.162 | 0.211 | 0.122 |
| claim | 13674 | 0.167 | 0.118 | 0.602 | 0.577 | 0.630 | 1408 | 0.126 | 0.109 | 0.143 | 0.102 |
| rewrite | 16969 | 0.208 | 0.102 | 0.602 | 0.577 | 0.626 | 1075 | 0.301 | 0.275 | 0.328 | 0.136 |
| simp | 9457 | 0.116 | 0.117 | 0.742 | 0.708 | 0.780 | 657 | 0.321 | 0.288 | 0.357 | 0.134 |
| exact/apply | 17967 | 0.220 | 0.148 | 0.807 | 0.783 | 0.831 | 1680 | 0.308 | 0.288 | 0.330 | 0.136 |
| arith. automation | 2262 | 0.028 | 0.179 | 0.843 | 0.777 | 0.918 | 233 | 0.275 | 0.221 | 0.335 | 0.135 |
| domain automation | 860 | 0.011 | 0.230 | 0.806 | 0.713 | 0.891 | 137 | 0.277 | 0.202 | 0.346 | 0.142 |
| other | 1281 | 0.016 | 0.058 | 0.508 | 0.407 | 0.615 | 57 | 0.123 | 0.043 | 0.220 | 0.111 |
| all | 81652 | 1.000 | 0.110 | 0.657 | 0.645 | 0.669 | 6168 | 0.245 | 0.235 | 0.255 | 0.125 |

Same table with each Claude judge alone:

| source | family | ratio | ratio_lo | ratio_hi | lasting_share |
|---|---|---|---|---|---|
| haiku | structural | 0.674 | 0.657 | 0.690 | 0.259 |
| haiku | claim | 0.627 | 0.610 | 0.646 | 0.134 |
| haiku | rewrite | 0.615 | 0.598 | 0.633 | 0.261 |
| haiku | simp | 0.719 | 0.697 | 0.742 | 0.291 |
| haiku | exact/apply | 0.777 | 0.761 | 0.792 | 0.270 |
| haiku | arith. automation | 0.905 | 0.861 | 0.950 | 0.296 |
| haiku | domain automation | 0.750 | 0.684 | 0.820 | 0.261 |
| haiku | other | 0.637 | 0.567 | 0.711 | 0.203 |
| haiku | all | 0.691 | 0.683 | 0.699 | 0.243 |
| sonnet | structural | 0.527 | 0.510 | 0.544 | 0.162 |
| sonnet | claim | 0.633 | 0.614 | 0.652 | 0.112 |
| sonnet | rewrite | 0.645 | 0.628 | 0.664 | 0.262 |
| sonnet | simp | 0.743 | 0.718 | 0.765 | 0.254 |
| sonnet | exact/apply | 0.835 | 0.819 | 0.852 | 0.263 |
| sonnet | arith. automation | 0.940 | 0.888 | 0.990 | 0.272 |
| sonnet | domain automation | 0.754 | 0.682 | 0.819 | 0.258 |
| sonnet | other | 0.541 | 0.467 | 0.621 | 0.104 |
| sonnet | all | 0.683 | 0.675 | 0.691 | 0.212 |

### Cross-area lemma citations (Mathlib)

| family | citation | moves | switch_rate | ratio | ratio_lo | ratio_hi | switches_citing_destination | lasting_share |
|---|---|---|---|---|---|---|---|---|
| all | no citation | 34388 | 0.087 | 0.593 | 0.574 | 0.612 | 0.000 | 0.208 |
| all | unplaced names only | 21907 | 0.124 | 0.696 | 0.675 | 0.719 | 0.000 | 0.254 |
| all | current-area lemmas only | 13539 | 0.112 | 0.687 | 0.658 | 0.717 | 0.000 | 0.269 |
| all | other area, plumbing only | 3630 | 0.139 | 0.697 | 0.645 | 0.752 | 0.253 | 0.299 |
| all | other area, non-plumbing | 8188 | 0.151 | 0.705 | 0.671 | 0.740 | 0.360 | 0.264 |
| exact/apply | no citation | 4993 | 0.128 | 0.833 | 0.780 | 0.884 | 0.000 | 0.244 |
| exact/apply | unplaced names only | 6935 | 0.152 | 0.793 | 0.754 | 0.832 | 0.000 | 0.307 |
| exact/apply | current-area lemmas only | 3568 | 0.140 | 0.755 | 0.700 | 0.810 | 0.000 | 0.346 |
| exact/apply | other area, plumbing only | 740 | 0.168 | 0.897 | 0.766 | 1.025 | 0.218 | 0.349 |
| exact/apply | other area, non-plumbing | 1731 | 0.196 | 0.857 | 0.785 | 0.932 | 0.348 | 0.354 |
| rewrite | no citation | 2547 | 0.073 | 0.494 | 0.429 | 0.559 | 0.000 | 0.272 |
| rewrite | unplaced names only | 5736 | 0.095 | 0.565 | 0.525 | 0.604 | 0.000 | 0.307 |
| rewrite | current-area lemmas only | 4695 | 0.098 | 0.623 | 0.577 | 0.673 | 0.000 | 0.301 |
| rewrite | other area, plumbing only | 1321 | 0.127 | 0.611 | 0.533 | 0.694 | 0.280 | 0.324 |
| rewrite | other area, non-plumbing | 2670 | 0.142 | 0.709 | 0.653 | 0.769 | 0.449 | 0.298 |
| simp | no citation | 3590 | 0.107 | 0.722 | 0.660 | 0.782 | 0.000 | 0.249 |
| simp | unplaced names only | 2671 | 0.119 | 0.776 | 0.708 | 0.846 | 0.000 | 0.317 |
| simp | current-area lemmas only | 1333 | 0.105 | 0.766 | 0.665 | 0.869 | 0.000 | 0.353 |
| simp | other area, plumbing only | 698 | 0.148 | 0.742 | 0.626 | 0.854 | 0.243 | 0.418 |
| simp | other area, non-plumbing | 1165 | 0.138 | 0.710 | 0.625 | 0.794 | 0.280 | 0.396 |
| claim | no citation | 4254 | 0.100 | 0.550 | 0.502 | 0.599 | 0.000 | 0.115 |
| claim | unplaced names only | 4107 | 0.129 | 0.646 | 0.601 | 0.690 | 0.000 | 0.145 |
| claim | current-area lemmas only | 2674 | 0.106 | 0.619 | 0.560 | 0.687 | 0.000 | 0.123 |
| claim | other area, plumbing only | 586 | 0.147 | 0.664 | 0.540 | 0.797 | 0.279 | 0.147 |
| claim | other area, non-plumbing | 2053 | 0.141 | 0.579 | 0.523 | 0.638 | 0.311 | 0.104 |

### Position in the proof

| corpus | decile | moves | ratio | ratio_lo | ratio_hi |
|---|---|---|---|---|---|
| mathlib | 0 | 10805 | 0.547 | 0.518 | 0.578 |
| mathlib | 1 | 7206 | 0.593 | 0.558 | 0.634 |
| mathlib | 2 | 7723 | 0.631 | 0.598 | 0.668 |
| mathlib | 3 | 6858 | 0.628 | 0.589 | 0.669 |
| mathlib | 4 | 6192 | 0.643 | 0.600 | 0.684 |
| mathlib | 5 | 8843 | 0.676 | 0.642 | 0.711 |
| mathlib | 6 | 7742 | 0.710 | 0.675 | 0.749 |
| mathlib | 7 | 6839 | 0.700 | 0.662 | 0.741 |
| mathlib | 8 | 8090 | 0.723 | 0.686 | 0.765 |
| mathlib | 9 | 11354 | 0.724 | 0.690 | 0.758 |
| pnt | 0 | 1553 | 0.663 | 0.601 | 0.734 |
| pnt | 1 | 834 | 0.692 | 0.600 | 0.782 |
| pnt | 2 | 943 | 0.688 | 0.616 | 0.765 |
| pnt | 3 | 902 | 0.670 | 0.596 | 0.753 |
| pnt | 4 | 766 | 0.583 | 0.498 | 0.669 |
| pnt | 5 | 1333 | 0.661 | 0.594 | 0.730 |
| pnt | 6 | 995 | 0.578 | 0.504 | 0.654 |
| pnt | 7 | 850 | 0.527 | 0.453 | 0.606 |
| pnt | 8 | 927 | 0.576 | 0.501 | 0.648 |
| pnt | 9 | 1597 | 0.680 | 0.612 | 0.752 |
| carleson | 0 | 1830 | 0.629 | 0.571 | 0.693 |
| carleson | 1 | 974 | 0.578 | 0.507 | 0.648 |
| carleson | 2 | 1127 | 0.558 | 0.499 | 0.617 |
| carleson | 3 | 1031 | 0.548 | 0.486 | 0.610 |
| carleson | 4 | 918 | 0.564 | 0.496 | 0.634 |
| carleson | 5 | 1586 | 0.670 | 0.610 | 0.732 |
| carleson | 6 | 1147 | 0.559 | 0.494 | 0.622 |
| carleson | 7 | 1011 | 0.540 | 0.475 | 0.611 |
| carleson | 8 | 1090 | 0.576 | 0.513 | 0.644 |
| carleson | 9 | 1894 | 0.655 | 0.599 | 0.720 |
| sphere_packing | 0 | 458 | 0.759 | 0.640 | 0.886 |
| sphere_packing | 1 | 208 | 0.840 | 0.657 | 1.027 |
| sphere_packing | 2 | 249 | 0.689 | 0.537 | 0.837 |
| sphere_packing | 3 | 221 | 0.525 | 0.390 | 0.667 |
| sphere_packing | 4 | 192 | 0.559 | 0.405 | 0.710 |
| sphere_packing | 5 | 423 | 0.807 | 0.688 | 0.930 |
| sphere_packing | 6 | 257 | 0.565 | 0.439 | 0.698 |
| sphere_packing | 7 | 213 | 0.520 | 0.378 | 0.667 |
| sphere_packing | 8 | 244 | 0.537 | 0.397 | 0.670 |
| sphere_packing | 9 | 472 | 0.728 | 0.617 | 0.847 |
| pfr | 0 | 735 | 0.705 | 0.637 | 0.776 |
| pfr | 1 | 397 | 0.664 | 0.572 | 0.755 |
| pfr | 2 | 449 | 0.568 | 0.491 | 0.650 |
| pfr | 3 | 415 | 0.557 | 0.482 | 0.635 |
| pfr | 4 | 377 | 0.555 | 0.450 | 0.650 |
| pfr | 5 | 649 | 0.661 | 0.586 | 0.740 |
| pfr | 6 | 464 | 0.615 | 0.538 | 0.696 |
| pfr | 7 | 400 | 0.650 | 0.564 | 0.744 |
| pfr | 8 | 446 | 0.632 | 0.537 | 0.728 |
| pfr | 9 | 760 | 0.680 | 0.611 | 0.752 |
| navier_stokes | 0 | 1279 | 0.715 | 0.639 | 0.798 |
| navier_stokes | 1 | 366 | 0.518 | 0.389 | 0.669 |
| navier_stokes | 2 | 518 | 0.564 | 0.448 | 0.688 |
| navier_stokes | 3 | 481 | 0.564 | 0.431 | 0.706 |
| navier_stokes | 4 | 364 | 0.715 | 0.560 | 0.860 |
| navier_stokes | 5 | 1099 | 0.800 | 0.724 | 0.871 |
| navier_stokes | 6 | 569 | 0.642 | 0.512 | 0.774 |
| navier_stokes | 7 | 430 | 0.616 | 0.489 | 0.752 |
| navier_stokes | 8 | 454 | 0.567 | 0.448 | 0.706 |
| navier_stokes | 9 | 1310 | 0.708 | 0.634 | 0.789 |
| euler | 0 | 480 | 0.799 | 0.685 | 0.922 |
| euler | 1 | 153 | 0.537 | 0.353 | 0.721 |
| euler | 2 | 201 | 0.457 | 0.297 | 0.616 |
| euler | 3 | 195 | 0.598 | 0.438 | 0.779 |
| euler | 4 | 146 | 0.627 | 0.440 | 0.841 |
| euler | 5 | 433 | 0.769 | 0.647 | 0.897 |
| euler | 6 | 229 | 0.707 | 0.517 | 0.883 |
| euler | 7 | 167 | 0.558 | 0.376 | 0.767 |
| euler | 8 | 187 | 0.711 | 0.491 | 0.939 |
| euler | 9 | 489 | 0.692 | 0.572 | 0.811 |

| corpus | third | ratio | ratio_lo | ratio_hi | lasting_share | shuffle_lasting_share |
|---|---|---|---|---|---|---|
| mathlib | early | 0.593 | 0.574 | 0.616 | 0.198 | 0.091 |
| mathlib | middle | 0.672 | 0.650 | 0.697 | 0.248 | 0.134 |
| mathlib | late | 0.714 | 0.691 | 0.737 | 0.373 | 0.207 |
| pnt | early | 0.682 | 0.642 | 0.729 | 0.244 | 0.087 |
| pnt | middle | 0.625 | 0.587 | 0.671 | 0.290 | 0.126 |
| pnt | late | 0.601 | 0.556 | 0.648 | 0.345 | 0.227 |
| carleson | early | 0.589 | 0.553 | 0.626 | 0.242 | 0.074 |
| carleson | middle | 0.598 | 0.561 | 0.634 | 0.253 | 0.118 |
| carleson | late | 0.599 | 0.562 | 0.641 | 0.429 | 0.209 |
| sphere_packing | early | 0.723 | 0.645 | 0.807 | 0.290 | 0.105 |
| sphere_packing | middle | 0.674 | 0.598 | 0.755 | 0.223 | 0.146 |
| sphere_packing | late | 0.613 | 0.541 | 0.694 | 0.575 | 0.235 |
| pfr | early | 0.650 | 0.607 | 0.691 | 0.219 | 0.072 |
| pfr | middle | 0.599 | 0.550 | 0.647 | 0.272 | 0.123 |
| pfr | late | 0.656 | 0.607 | 0.709 | 0.420 | 0.253 |
| navier_stokes | early | 0.624 | 0.565 | 0.689 | 0.309 | 0.110 |
| navier_stokes | middle | 0.742 | 0.677 | 0.805 | 0.381 | 0.132 |
| navier_stokes | late | 0.652 | 0.584 | 0.723 | 0.359 | 0.213 |
| euler | early | 0.648 | 0.567 | 0.735 | 0.342 | 0.108 |
| euler | middle | 0.717 | 0.611 | 0.828 | 0.256 | 0.137 |
| euler | late | 0.669 | 0.578 | 0.773 | 0.303 | 0.177 |

Share of steps in the statement's own area, by decile (shuffle is the same labels shuffled):

| corpus | decile | in_statement_area | lo | hi | shuffle |
|---|---|---|---|---|---|
| mathlib | 0 | 0.913 | 0.905 | 0.919 | 0.838 |
| mathlib | 1 | 0.888 | 0.878 | 0.897 | 0.847 |
| mathlib | 2 | 0.867 | 0.857 | 0.876 | 0.843 |
| mathlib | 3 | 0.846 | 0.834 | 0.856 | 0.836 |
| mathlib | 4 | 0.840 | 0.829 | 0.851 | 0.841 |
| mathlib | 5 | 0.834 | 0.824 | 0.844 | 0.843 |
| mathlib | 6 | 0.815 | 0.804 | 0.826 | 0.834 |
| mathlib | 7 | 0.817 | 0.805 | 0.829 | 0.846 |
| mathlib | 8 | 0.807 | 0.795 | 0.817 | 0.844 |
| mathlib | 9 | 0.784 | 0.774 | 0.794 | 0.838 |
| pnt | 0 | 0.766 | 0.739 | 0.790 | 0.638 |
| pnt | 1 | 0.601 | 0.555 | 0.643 | 0.545 |
| pnt | 2 | 0.573 | 0.532 | 0.615 | 0.567 |
| pnt | 3 | 0.566 | 0.523 | 0.607 | 0.566 |
| pnt | 4 | 0.498 | 0.452 | 0.543 | 0.542 |
| pnt | 5 | 0.550 | 0.513 | 0.589 | 0.597 |
| pnt | 6 | 0.534 | 0.495 | 0.574 | 0.574 |
| pnt | 7 | 0.524 | 0.482 | 0.574 | 0.558 |
| pnt | 8 | 0.494 | 0.449 | 0.534 | 0.555 |
| pnt | 9 | 0.609 | 0.577 | 0.639 | 0.637 |
| carleson | 0 | 0.691 | 0.664 | 0.719 | 0.566 |
| carleson | 1 | 0.546 | 0.498 | 0.590 | 0.463 |
| carleson | 2 | 0.524 | 0.485 | 0.566 | 0.484 |
| carleson | 3 | 0.490 | 0.451 | 0.528 | 0.485 |
| carleson | 4 | 0.452 | 0.405 | 0.494 | 0.460 |
| carleson | 5 | 0.500 | 0.464 | 0.535 | 0.517 |
| carleson | 6 | 0.437 | 0.398 | 0.475 | 0.497 |
| carleson | 7 | 0.402 | 0.362 | 0.441 | 0.470 |
| carleson | 8 | 0.418 | 0.375 | 0.458 | 0.479 |
| carleson | 9 | 0.495 | 0.464 | 0.526 | 0.563 |
| sphere_packing | 0 | 0.811 | 0.773 | 0.851 | 0.668 |
| sphere_packing | 1 | 0.569 | 0.487 | 0.647 | 0.537 |
| sphere_packing | 2 | 0.562 | 0.486 | 0.636 | 0.555 |
| sphere_packing | 3 | 0.574 | 0.493 | 0.661 | 0.579 |
| sphere_packing | 4 | 0.462 | 0.376 | 0.547 | 0.534 |
| sphere_packing | 5 | 0.573 | 0.503 | 0.644 | 0.596 |
| sphere_packing | 6 | 0.563 | 0.496 | 0.637 | 0.591 |
| sphere_packing | 7 | 0.470 | 0.386 | 0.552 | 0.536 |
| sphere_packing | 8 | 0.518 | 0.438 | 0.594 | 0.556 |
| sphere_packing | 9 | 0.614 | 0.563 | 0.667 | 0.668 |
| pfr | 0 | 0.679 | 0.641 | 0.717 | 0.569 |
| pfr | 1 | 0.517 | 0.464 | 0.577 | 0.484 |
| pfr | 2 | 0.468 | 0.416 | 0.525 | 0.490 |
| pfr | 3 | 0.467 | 0.410 | 0.524 | 0.512 |
| pfr | 4 | 0.440 | 0.378 | 0.501 | 0.476 |
| pfr | 5 | 0.453 | 0.402 | 0.506 | 0.510 |
| pfr | 6 | 0.484 | 0.432 | 0.539 | 0.520 |
| pfr | 7 | 0.436 | 0.383 | 0.493 | 0.479 |
| pfr | 8 | 0.484 | 0.429 | 0.538 | 0.495 |
| pfr | 9 | 0.584 | 0.542 | 0.623 | 0.566 |
| navier_stokes | 0 | 0.759 | 0.729 | 0.784 | 0.697 |
| navier_stokes | 1 | 0.648 | 0.582 | 0.710 | 0.633 |
| navier_stokes | 2 | 0.659 | 0.602 | 0.713 | 0.648 |
| navier_stokes | 3 | 0.630 | 0.573 | 0.682 | 0.642 |
| navier_stokes | 4 | 0.606 | 0.530 | 0.674 | 0.634 |
| navier_stokes | 5 | 0.640 | 0.595 | 0.682 | 0.668 |
| navier_stokes | 6 | 0.617 | 0.567 | 0.664 | 0.650 |
| navier_stokes | 7 | 0.593 | 0.535 | 0.652 | 0.638 |
| navier_stokes | 8 | 0.635 | 0.578 | 0.684 | 0.644 |
| navier_stokes | 9 | 0.682 | 0.650 | 0.711 | 0.693 |
| euler | 0 | 0.766 | 0.721 | 0.808 | 0.718 |
| euler | 1 | 0.611 | 0.521 | 0.700 | 0.623 |
| euler | 2 | 0.612 | 0.526 | 0.699 | 0.617 |
| euler | 3 | 0.635 | 0.535 | 0.728 | 0.631 |
| euler | 4 | 0.585 | 0.478 | 0.683 | 0.593 |
| euler | 5 | 0.668 | 0.598 | 0.737 | 0.684 |
| euler | 6 | 0.600 | 0.513 | 0.681 | 0.621 |
| euler | 7 | 0.624 | 0.535 | 0.709 | 0.626 |
| euler | 8 | 0.599 | 0.513 | 0.681 | 0.613 |
| euler | 9 | 0.704 | 0.655 | 0.749 | 0.720 |

Direction of lasting moves and detours relative to the statement's area (Mathlib): `{"lasting": {"n": 1286, "into_statement_area": [0.43468118195956457, 0.40690124431700564, 0.46346439003555623], "out_of_statement_area": [0.37325038880248834, 0.3485946466948492, 0.3984066894477426]}, "detour": {"n": 3933, "into_statement_area": [0.34172387490465295, 0.3305916464652596, 0.3528716652708127], "out_of_statement_area": [0.5191965420798372, 0.5043115885198818, 0.5336935665175077]}}`

## B. Length and difficulty

| corpus | labelled_length | third | proofs | ratio | ratio_lo | ratio_hi |
|---|---|---|---|---|---|---|
| mathlib | 2-7 | all | 2208 | 0.777 | 0.753 | 0.801 |
| mathlib | 2-7 | early | 2043 | 0.696 | 0.649 | 0.742 |
| mathlib | 2-7 | middle | 2010 | 0.770 | 0.716 | 0.830 |
| mathlib | 2-7 | late | 2043 | 0.872 | 0.819 | 0.925 |
| mathlib | 8-9 | all | 1786 | 0.744 | 0.715 | 0.772 |
| mathlib | 8-9 | early | 1786 | 0.597 | 0.544 | 0.650 |
| mathlib | 8-9 | middle | 1786 | 0.785 | 0.713 | 0.856 |
| mathlib | 8-9 | late | 1786 | 0.892 | 0.828 | 0.961 |
| mathlib | 10-12 | all | 1447 | 0.695 | 0.670 | 0.722 |
| mathlib | 10-12 | early | 1447 | 0.587 | 0.539 | 0.640 |
| mathlib | 10-12 | middle | 1447 | 0.769 | 0.712 | 0.824 |
| mathlib | 10-12 | late | 1447 | 0.746 | 0.689 | 0.801 |
| mathlib | 13-17 | all | 1180 | 0.670 | 0.646 | 0.694 |
| mathlib | 13-17 | early | 1180 | 0.595 | 0.548 | 0.638 |
| mathlib | 13-17 | middle | 1180 | 0.687 | 0.644 | 0.736 |
| mathlib | 13-17 | late | 1180 | 0.734 | 0.688 | 0.781 |
| mathlib | 18-29 | all | 881 | 0.581 | 0.558 | 0.605 |
| mathlib | 18-29 | early | 881 | 0.561 | 0.519 | 0.603 |
| mathlib | 18-29 | middle | 881 | 0.587 | 0.543 | 0.629 |
| mathlib | 18-29 | late | 881 | 0.596 | 0.553 | 0.640 |
| mathlib | 30-48 | all | 277 | 0.562 | 0.527 | 0.601 |
| mathlib | 30-48 | early | 277 | 0.542 | 0.477 | 0.614 |
| mathlib | 30-48 | middle | 277 | 0.562 | 0.510 | 0.614 |
| mathlib | 30-48 | late | 277 | 0.584 | 0.522 | 0.651 |
| pnt | 2-7 | all | 743 | 0.824 | 0.782 | 0.868 |
| pnt | 2-7 | early | 526 | 0.781 | 0.684 | 0.878 |
| pnt | 2-7 | middle | 582 | 0.872 | 0.780 | 0.977 |
| pnt | 2-7 | late | 526 | 0.833 | 0.727 | 0.937 |
| pnt | 8-9 | all | 104 | 0.601 | 0.540 | 0.668 |
| pnt | 8-9 | early | 104 | 0.666 | 0.530 | 0.801 |
| pnt | 8-9 | middle | 104 | 0.474 | 0.341 | 0.607 |
| pnt | 8-9 | late | 104 | 0.626 | 0.470 | 0.794 |
| pnt | 10-12 | all | 103 | 0.672 | 0.609 | 0.740 |
| pnt | 10-12 | early | 103 | 0.642 | 0.506 | 0.803 |
| pnt | 10-12 | middle | 103 | 0.648 | 0.490 | 0.799 |
| pnt | 10-12 | late | 103 | 0.727 | 0.586 | 0.884 |
| pnt | 13-17 | all | 107 | 0.625 | 0.561 | 0.685 |
| pnt | 13-17 | early | 107 | 0.632 | 0.525 | 0.735 |
| pnt | 13-17 | middle | 107 | 0.630 | 0.523 | 0.734 |
| pnt | 13-17 | late | 107 | 0.612 | 0.499 | 0.728 |
| pnt | 18-29 | all | 171 | 0.598 | 0.563 | 0.631 |
| pnt | 18-29 | early | 171 | 0.687 | 0.621 | 0.753 |
| pnt | 18-29 | middle | 171 | 0.580 | 0.525 | 0.647 |
| pnt | 18-29 | late | 171 | 0.522 | 0.449 | 0.594 |
| pnt | 30-48 | all | 49 | 0.579 | 0.501 | 0.653 |
| pnt | 30-48 | early | 49 | 0.647 | 0.511 | 0.778 |
| pnt | 30-48 | middle | 49 | 0.576 | 0.433 | 0.707 |
| pnt | 30-48 | late | 49 | 0.512 | 0.401 | 0.635 |
| carleson | 2-7 | all | 912 | 0.787 | 0.748 | 0.830 |
| carleson | 2-7 | early | 638 | 0.722 | 0.629 | 0.817 |
| carleson | 2-7 | middle | 709 | 0.858 | 0.777 | 0.949 |
| carleson | 2-7 | late | 638 | 0.795 | 0.700 | 0.900 |
| carleson | 8-9 | all | 119 | 0.717 | 0.649 | 0.785 |
| carleson | 8-9 | early | 119 | 0.513 | 0.392 | 0.640 |
| carleson | 8-9 | middle | 119 | 0.798 | 0.648 | 0.956 |
| carleson | 8-9 | late | 119 | 0.900 | 0.759 | 1.049 |
| carleson | 10-12 | all | 120 | 0.641 | 0.587 | 0.701 |
| carleson | 10-12 | early | 120 | 0.636 | 0.539 | 0.744 |
| carleson | 10-12 | middle | 120 | 0.640 | 0.518 | 0.758 |
| carleson | 10-12 | late | 120 | 0.648 | 0.539 | 0.755 |
| carleson | 13-17 | all | 120 | 0.545 | 0.489 | 0.598 |
| carleson | 13-17 | early | 120 | 0.524 | 0.432 | 0.619 |
| carleson | 13-17 | middle | 120 | 0.545 | 0.458 | 0.630 |
| carleson | 13-17 | late | 120 | 0.568 | 0.478 | 0.649 |
| carleson | 18-29 | all | 203 | 0.536 | 0.502 | 0.572 |
| carleson | 18-29 | early | 203 | 0.568 | 0.512 | 0.625 |
| carleson | 18-29 | middle | 203 | 0.504 | 0.448 | 0.560 |
| carleson | 18-29 | late | 203 | 0.534 | 0.474 | 0.598 |
| carleson | 30-48 | all | 58 | 0.578 | 0.521 | 0.643 |
| carleson | 30-48 | early | 58 | 0.610 | 0.501 | 0.727 |
| carleson | 30-48 | middle | 58 | 0.618 | 0.522 | 0.718 |
| carleson | 30-48 | late | 58 | 0.506 | 0.410 | 0.615 |
| sphere_packing | 2-7 | all | 324 | 0.806 | 0.745 | 0.878 |
| sphere_packing | 2-7 | early | 204 | 0.729 | 0.564 | 0.887 |
| sphere_packing | 2-7 | middle | 262 | 0.928 | 0.788 | 1.070 |
| sphere_packing | 2-7 | late | 204 | 0.775 | 0.619 | 0.955 |
| sphere_packing | 8-9 | all | 53 | 0.826 | 0.736 | 0.914 |
| sphere_packing | 8-9 | early | 53 | 0.897 | 0.736 | 1.081 |
| sphere_packing | 8-9 | middle | 53 | 0.657 | 0.414 | 0.900 |
| sphere_packing | 8-9 | late | 53 | 0.880 | 0.659 | 1.096 |
| sphere_packing | 10-12 | all | 32 | 0.740 | 0.606 | 0.883 |
| sphere_packing | 10-12 | early | 32 | 0.811 | 0.540 | 1.110 |
| sphere_packing | 10-12 | middle | 32 | 0.750 | 0.435 | 1.105 |
| sphere_packing | 10-12 | late | 32 | 0.652 | 0.394 | 0.888 |
| sphere_packing | 13-17 | all | 34 | 0.621 | 0.517 | 0.729 |
| sphere_packing | 13-17 | early | 34 | 0.700 | 0.516 | 0.900 |
| sphere_packing | 13-17 | middle | 34 | 0.564 | 0.334 | 0.781 |
| sphere_packing | 13-17 | late | 34 | 0.592 | 0.410 | 0.797 |
| sphere_packing | 18-29 | all | 33 | 0.571 | 0.497 | 0.648 |
| sphere_packing | 18-29 | early | 33 | 0.705 | 0.568 | 0.857 |
| sphere_packing | 18-29 | middle | 33 | 0.533 | 0.404 | 0.676 |
| sphere_packing | 18-29 | late | 33 | 0.469 | 0.344 | 0.607 |
| sphere_packing | 30-48 | all | 6 | 0.488 | 0.358 | 0.568 |
| sphere_packing | 30-48 | early | 6 | 0.439 | 0.183 | 0.662 |
| sphere_packing | 30-48 | middle | 6 | 0.671 | 0.447 | 0.817 |
| sphere_packing | 30-48 | late | 6 | 0.360 | 0.283 | 0.413 |
| pfr | 2-7 | all | 364 | 0.818 | 0.766 | 0.874 |
| pfr | 2-7 | early | 241 | 0.782 | 0.669 | 0.893 |
| pfr | 2-7 | middle | 295 | 0.859 | 0.740 | 0.976 |
| pfr | 2-7 | late | 241 | 0.822 | 0.685 | 0.952 |
| pfr | 8-9 | all | 60 | 0.714 | 0.642 | 0.793 |
| pfr | 8-9 | early | 60 | 0.711 | 0.572 | 0.859 |
| pfr | 8-9 | middle | 60 | 0.689 | 0.505 | 0.878 |
| pfr | 8-9 | late | 60 | 0.737 | 0.582 | 0.895 |
| pfr | 10-12 | all | 46 | 0.576 | 0.500 | 0.646 |
| pfr | 10-12 | early | 46 | 0.568 | 0.436 | 0.709 |
| pfr | 10-12 | middle | 46 | 0.584 | 0.426 | 0.734 |
| pfr | 10-12 | late | 46 | 0.578 | 0.452 | 0.706 |
| pfr | 13-17 | all | 59 | 0.634 | 0.577 | 0.694 |
| pfr | 13-17 | early | 59 | 0.646 | 0.533 | 0.750 |
| pfr | 13-17 | middle | 59 | 0.598 | 0.497 | 0.705 |
| pfr | 13-17 | late | 59 | 0.656 | 0.538 | 0.767 |
| pfr | 18-29 | all | 79 | 0.585 | 0.534 | 0.640 |
| pfr | 18-29 | early | 79 | 0.598 | 0.526 | 0.671 |
| pfr | 18-29 | middle | 79 | 0.513 | 0.435 | 0.595 |
| pfr | 18-29 | late | 79 | 0.642 | 0.561 | 0.739 |
| pfr | 30-48 | all | 21 | 0.604 | 0.520 | 0.681 |
| pfr | 30-48 | early | 21 | 0.672 | 0.558 | 0.781 |
| pfr | 30-48 | middle | 21 | 0.579 | 0.465 | 0.702 |
| pfr | 30-48 | late | 21 | 0.560 | 0.420 | 0.715 |
| navier_stokes | 2-7 | all | 1210 | 0.801 | 0.764 | 0.839 |
| navier_stokes | 2-7 | early | 828 | 0.708 | 0.627 | 0.788 |
| navier_stokes | 2-7 | middle | 922 | 0.859 | 0.778 | 0.944 |
| navier_stokes | 2-7 | late | 828 | 0.854 | 0.751 | 0.954 |
| navier_stokes | 8-9 | all | 88 | 0.608 | 0.506 | 0.725 |
| navier_stokes | 8-9 | early | 88 | 0.633 | 0.448 | 0.847 |
| navier_stokes | 8-9 | middle | 88 | 0.774 | 0.584 | 0.987 |
| navier_stokes | 8-9 | late | 88 | 0.438 | 0.250 | 0.660 |
| navier_stokes | 10-12 | all | 93 | 0.637 | 0.560 | 0.722 |
| navier_stokes | 10-12 | early | 93 | 0.622 | 0.491 | 0.771 |
| navier_stokes | 10-12 | middle | 93 | 0.738 | 0.575 | 0.901 |
| navier_stokes | 10-12 | late | 93 | 0.562 | 0.413 | 0.710 |
| navier_stokes | 13-17 | all | 64 | 0.580 | 0.487 | 0.665 |
| navier_stokes | 13-17 | early | 64 | 0.606 | 0.465 | 0.738 |
| navier_stokes | 13-17 | middle | 64 | 0.496 | 0.355 | 0.630 |
| navier_stokes | 13-17 | late | 64 | 0.631 | 0.461 | 0.822 |
| navier_stokes | 18-29 | all | 40 | 0.571 | 0.496 | 0.643 |
| navier_stokes | 18-29 | early | 40 | 0.463 | 0.301 | 0.672 |
| navier_stokes | 18-29 | middle | 40 | 0.746 | 0.547 | 0.927 |
| navier_stokes | 18-29 | late | 40 | 0.514 | 0.336 | 0.696 |
| navier_stokes | 30-48 | all | 10 | 0.361 | 0.158 | 0.659 |
| navier_stokes | 30-48 | early | 10 | 0.343 | 0.000 | 0.788 |
| navier_stokes | 30-48 | middle | 10 | 0.553 | 0.224 | 1.129 |
| navier_stokes | 30-48 | late | 10 | 0.192 | 0.000 | 0.781 |
| euler | 2-7 | all | 471 | 0.795 | 0.739 | 0.855 |
| euler | 2-7 | early | 298 | 0.795 | 0.668 | 0.918 |
| euler | 2-7 | middle | 353 | 0.833 | 0.709 | 0.952 |
| euler | 2-7 | late | 298 | 0.759 | 0.627 | 0.899 |
| euler | 8-9 | all | 38 | 0.728 | 0.593 | 0.864 |
| euler | 8-9 | early | 38 | 0.606 | 0.401 | 0.845 |
| euler | 8-9 | middle | 38 | 0.682 | 0.293 | 1.076 |
| euler | 8-9 | late | 38 | 0.925 | 0.659 | 1.169 |
| euler | 10-12 | all | 31 | 0.729 | 0.588 | 0.862 |
| euler | 10-12 | early | 31 | 0.845 | 0.589 | 1.117 |
| euler | 10-12 | middle | 31 | 0.760 | 0.461 | 1.070 |
| euler | 10-12 | late | 31 | 0.569 | 0.343 | 0.790 |
| euler | 13-17 | all | 17 | 0.673 | 0.534 | 0.820 |
| euler | 13-17 | early | 17 | 0.524 | 0.339 | 0.715 |
| euler | 13-17 | middle | 17 | 0.751 | 0.424 | 1.152 |
| euler | 13-17 | late | 17 | 0.757 | 0.406 | 1.155 |
| euler | 18-29 | all | 22 | 0.479 | 0.355 | 0.599 |
| euler | 18-29 | early | 22 | 0.390 | 0.236 | 0.567 |
| euler | 18-29 | middle | 22 | 0.661 | 0.368 | 1.005 |
| euler | 18-29 | late | 22 | 0.396 | 0.250 | 0.565 |
| euler | 30-48 | all | 6 | 0.564 | 0.475 | 0.775 |
| euler | 30-48 | early | 6 | 0.567 | 0.282 | 0.773 |
| euler | 30-48 | middle | 6 | 0.395 | 0.000 | 0.751 |
| euler | 30-48 | late | 6 | 0.728 | 0.407 | 1.332 |

Difficulty proxies, ratio within terciles after standardising for labelled length (Mathlib):

| proxy | tercile | proofs | ratio_raw | ratio_length_std | ratio_std_lo | ratio_std_hi |
|---|---|---|---|---|---|---|
| statement_chars | low | 2561 | 0.669 | 0.661 | 0.641 | 0.684 |
| statement_chars | middle | 2597 | 0.642 | 0.639 | 0.617 | 0.662 |
| statement_chars | high | 2621 | 0.661 | 0.671 | 0.653 | 0.690 |
| hypotheses | 0 | 80 | 0.644 | 0.629 | 0.543 | 0.716 |
| hypotheses | 1-2 | 539 | 0.710 | 0.706 | 0.663 | 0.747 |
| hypotheses | 3+ | 7160 | 0.654 | 0.654 | 0.642 | 0.667 |
| cites_per_step | low | 2542 | 0.642 | 0.624 | 0.595 | 0.656 |
| cites_per_step | middle | 2587 | 0.660 | 0.664 | 0.644 | 0.683 |
| cites_per_step | high | 2650 | 0.663 | 0.668 | 0.652 | 0.684 |
| claim_share | low | 2505 | 0.676 | 0.631 | 0.593 | 0.670 |
| claim_share | middle | 2615 | 0.652 | 0.657 | 0.638 | 0.677 |
| claim_share | high | 2659 | 0.656 | 0.674 | 0.658 | 0.692 |

Logistic model of a switch at each move (odds ratios; reference family rewrite, reference third early; proof-cluster bootstrap, 200 resamples):

| term | odds_ratio | lo | hi |
|---|---|---|---|
| family: structural | 0.760 | 0.693 | 0.825 |
| family: claim | 1.065 | 0.976 | 1.170 |
| family: simp | 1.353 | 1.197 | 1.501 |
| family: exact/apply | 1.578 | 1.455 | 1.720 |
| family: arith. automation | 1.703 | 1.442 | 2.035 |
| family: domain automation | 1.689 | 1.335 | 2.095 |
| family: other | 0.787 | 0.641 | 1.027 |
| position: middle third | 1.132 | 1.050 | 1.211 |
| position: late third | 1.188 | 1.101 | 1.279 |
| log2 labelled length | 0.846 | 0.815 | 0.879 |
| proof's shuffle rate (x10) | 1.896 | 1.871 | 1.922 |
| log2 statement chars | 1.020 | 0.983 | 1.054 |

Switch-rate gap between each research project and Mathlib, split into tactic mix and within-family rates (Kitagawa-Oaxaca-Blinder):

| project | gap | mix | mix_lo | mix_hi | within | within_lo | within_hi | ratio | ratio_mathlib_mix_pred | ratio_minus_pred | ratio_minus_pred_lo | ratio_minus_pred_hi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pnt | 0.095 | 0.016 | 0.013 | 0.019 | 0.079 | 0.064 | 0.095 | 0.637 | 0.702 | -0.065 | -0.091 | -0.038 |
| carleson | 0.088 | 0.014 | 0.010 | 0.017 | 0.074 | 0.063 | 0.088 | 0.595 | 0.688 | -0.092 | -0.117 | -0.066 |
| sphere_packing | 0.100 | 0.003 | 0.000 | 0.005 | 0.097 | 0.075 | 0.117 | 0.672 | 0.673 | -0.001 | -0.044 | 0.048 |
| pfr | 0.187 | 0.013 | 0.010 | 0.017 | 0.174 | 0.156 | 0.193 | 0.636 | 0.678 | -0.042 | -0.072 | -0.014 |
| navier_stokes | 0.028 | 0.009 | 0.007 | 0.012 | 0.019 | 0.007 | 0.029 | 0.669 | 0.672 | -0.002 | -0.038 | 0.038 |
| euler | 0.063 | 0.017 | 0.014 | 0.020 | 0.046 | 0.026 | 0.066 | 0.676 | 0.688 | -0.012 | -0.059 | 0.038 |

## C. Where the judges disagree

| corpus | context | steps | disagree | lo | hi |
|---|---|---|---|---|---|
| mathlib | interior | 74371 | 0.153 | 0.148 | 0.158 |
| mathlib | boundary | 16588 | 0.345 | 0.335 | 0.357 |
| mathlib | edge | 32396 | 0.515 | 0.503 | 0.528 |
| mathlib | all | 123355 | 0.274 | 0.267 | 0.281 |
| mathlib | decile 0 | 14653 | 0.281 | 0.272 | 0.290 |
| mathlib | decile 1 | 11833 | 0.258 | 0.249 | 0.268 |
| mathlib | decile 2 | 12208 | 0.265 | 0.256 | 0.275 |
| mathlib | decile 3 | 10681 | 0.273 | 0.263 | 0.284 |
| mathlib | decile 4 | 10371 | 0.269 | 0.259 | 0.279 |
| mathlib | decile 5 | 12858 | 0.275 | 0.266 | 0.285 |
| mathlib | decile 6 | 11135 | 0.277 | 0.266 | 0.286 |
| mathlib | decile 7 | 11751 | 0.281 | 0.271 | 0.290 |
| mathlib | decile 8 | 12298 | 0.280 | 0.272 | 0.291 |
| mathlib | decile 9 | 15567 | 0.276 | 0.267 | 0.286 |
| pnt | interior | 8350 | 0.178 | 0.164 | 0.195 |
| pnt | boundary | 3862 | 0.336 | 0.316 | 0.357 |
| pnt | edge | 4220 | 0.332 | 0.310 | 0.353 |
| pnt | all | 16432 | 0.255 | 0.242 | 0.268 |
| pnt | decile 0 | 2494 | 0.254 | 0.237 | 0.274 |
| pnt | decile 1 | 1331 | 0.272 | 0.243 | 0.300 |
| pnt | decile 2 | 1490 | 0.241 | 0.217 | 0.267 |
| pnt | decile 3 | 1416 | 0.253 | 0.225 | 0.278 |
| pnt | decile 4 | 1268 | 0.244 | 0.217 | 0.274 |
| pnt | decile 5 | 1681 | 0.258 | 0.234 | 0.283 |
| pnt | decile 6 | 1532 | 0.247 | 0.222 | 0.274 |
| pnt | decile 7 | 1379 | 0.250 | 0.222 | 0.278 |
| pnt | decile 8 | 1457 | 0.266 | 0.237 | 0.292 |
| pnt | decile 9 | 2384 | 0.260 | 0.241 | 0.280 |
| carleson | interior | 10975 | 0.271 | 0.253 | 0.290 |
| carleson | boundary | 5389 | 0.429 | 0.408 | 0.451 |
| carleson | edge | 7372 | 0.544 | 0.521 | 0.563 |
| carleson | all | 23736 | 0.392 | 0.377 | 0.406 |
| carleson | decile 0 | 3509 | 0.411 | 0.390 | 0.430 |
| carleson | decile 1 | 1966 | 0.405 | 0.376 | 0.435 |
| carleson | decile 2 | 2180 | 0.400 | 0.373 | 0.428 |
| carleson | decile 3 | 2041 | 0.384 | 0.357 | 0.414 |
| carleson | decile 4 | 1879 | 0.395 | 0.366 | 0.423 |
| carleson | decile 5 | 2453 | 0.384 | 0.358 | 0.410 |
| carleson | decile 6 | 2226 | 0.373 | 0.350 | 0.399 |
| carleson | decile 7 | 1980 | 0.394 | 0.367 | 0.421 |
| carleson | decile 8 | 2134 | 0.388 | 0.361 | 0.415 |
| carleson | decile 9 | 3368 | 0.379 | 0.358 | 0.401 |
| sphere_packing | interior | 2250 | 0.209 | 0.175 | 0.244 |
| sphere_packing | boundary | 1037 | 0.349 | 0.305 | 0.393 |
| sphere_packing | edge | 1915 | 0.408 | 0.374 | 0.440 |
| sphere_packing | all | 5202 | 0.310 | 0.286 | 0.334 |
| sphere_packing | decile 0 | 1001 | 0.365 | 0.333 | 0.396 |
| sphere_packing | decile 1 | 369 | 0.331 | 0.278 | 0.386 |
| sphere_packing | decile 2 | 448 | 0.339 | 0.294 | 0.389 |
| sphere_packing | decile 3 | 410 | 0.276 | 0.225 | 0.328 |
| sphere_packing | decile 4 | 359 | 0.273 | 0.217 | 0.327 |
| sphere_packing | decile 5 | 515 | 0.332 | 0.285 | 0.380 |
| sphere_packing | decile 6 | 459 | 0.281 | 0.234 | 0.329 |
| sphere_packing | decile 7 | 404 | 0.252 | 0.202 | 0.304 |
| sphere_packing | decile 8 | 416 | 0.296 | 0.242 | 0.350 |
| sphere_packing | decile 9 | 821 | 0.291 | 0.253 | 0.328 |
| pfr | interior | 3599 | 0.270 | 0.241 | 0.300 |
| pfr | boundary | 2863 | 0.358 | 0.328 | 0.390 |
| pfr | edge | 2774 | 0.490 | 0.454 | 0.527 |
| pfr | all | 9236 | 0.364 | 0.343 | 0.386 |
| pfr | decile 0 | 1393 | 0.363 | 0.334 | 0.394 |
| pfr | decile 1 | 771 | 0.416 | 0.374 | 0.458 |
| pfr | decile 2 | 836 | 0.402 | 0.362 | 0.444 |
| pfr | decile 3 | 820 | 0.411 | 0.371 | 0.451 |
| pfr | decile 4 | 729 | 0.413 | 0.372 | 0.456 |
| pfr | decile 5 | 901 | 0.382 | 0.340 | 0.422 |
| pfr | decile 6 | 869 | 0.320 | 0.285 | 0.359 |
| pfr | decile 7 | 789 | 0.328 | 0.288 | 0.372 |
| pfr | decile 8 | 825 | 0.336 | 0.300 | 0.376 |
| pfr | decile 9 | 1303 | 0.307 | 0.277 | 0.338 |
| navier_stokes | interior | 5447 | 0.200 | 0.181 | 0.218 |
| navier_stokes | boundary | 1571 | 0.359 | 0.327 | 0.391 |
| navier_stokes | edge | 7030 | 0.535 | 0.516 | 0.555 |
| navier_stokes | all | 14048 | 0.385 | 0.368 | 0.403 |
| navier_stokes | decile 0 | 2510 | 0.433 | 0.413 | 0.454 |
| navier_stokes | decile 1 | 920 | 0.378 | 0.344 | 0.417 |
| navier_stokes | decile 2 | 1202 | 0.383 | 0.352 | 0.413 |
| navier_stokes | decile 3 | 1094 | 0.367 | 0.333 | 0.397 |
| navier_stokes | decile 4 | 844 | 0.387 | 0.351 | 0.426 |
| navier_stokes | decile 5 | 1520 | 0.381 | 0.354 | 0.408 |
| navier_stokes | decile 6 | 1276 | 0.371 | 0.342 | 0.400 |
| navier_stokes | decile 7 | 1022 | 0.351 | 0.319 | 0.385 |
| navier_stokes | decile 8 | 1100 | 0.367 | 0.336 | 0.402 |
| navier_stokes | decile 9 | 2560 | 0.380 | 0.358 | 0.402 |
| euler | interior | 2105 | 0.230 | 0.199 | 0.262 |
| euler | boundary | 754 | 0.370 | 0.325 | 0.411 |
| euler | edge | 3090 | 0.589 | 0.560 | 0.615 |
| euler | all | 5949 | 0.434 | 0.408 | 0.462 |
| euler | decile 0 | 1055 | 0.482 | 0.448 | 0.516 |
| euler | decile 1 | 391 | 0.437 | 0.382 | 0.496 |
| euler | decile 2 | 509 | 0.436 | 0.390 | 0.483 |
| euler | decile 3 | 462 | 0.385 | 0.335 | 0.441 |
| euler | decile 4 | 371 | 0.404 | 0.349 | 0.455 |
| euler | decile 5 | 643 | 0.445 | 0.399 | 0.488 |
| euler | decile 6 | 542 | 0.432 | 0.384 | 0.480 |
| euler | decile 7 | 431 | 0.420 | 0.365 | 0.475 |
| euler | decile 8 | 470 | 0.383 | 0.335 | 0.435 |
| euler | decile 9 | 1075 | 0.441 | 0.407 | 0.474 |

- **mathlib**: boundary/interior relative risk `[2.262240809378279, 2.158156470206499, 2.359546725319708]`; split `{"boundary_disagreements": 5730, "exact_split": 0.4150087260034904, "exact_split_null": 0.017472076788830716, "exact_split_null_95": [0.014480802792321118, 0.021653577661431066], "one_judge_neighbour": 0.9157068062827225, "one_judge_neighbour_null": 0.2573534031413613, "interior_disagreements": 11356, "interior_one_judge_run_area": 0.8511799929552659}`; clustering `{"p_dis_given_dis": 0.6400809981056894, "p_dis_given_agree": 0.1333357854857101, "relative_risk": [4.800519198758448, 4.649114757166472, 4.944496361184409], "pairs": 112179}`
- **pnt**: boundary/interior relative risk `[1.8849380819480117, 1.717756864073031, 2.0806875884229132]`; split `{"boundary_disagreements": 1299, "exact_split": 0.40415704387990764, "exact_split_null": 0.08195535026943801, "exact_split_null_95": [0.06926481909160892, 0.09470746728252502], "one_judge_neighbour": 0.9299461123941494, "one_judge_neighbour_null": 0.6256004618937644, "interior_disagreements": 1490, "interior_one_judge_run_area": 0.8288590604026845}`; clustering `{"p_dis_given_dis": 0.5238537794299876, "p_dis_given_agree": 0.16338118705806728, "relative_risk": [3.20632864078656, 2.9758231931824493, 3.4377830410075667], "pairs": 12562}`
- **carleson**: boundary/interior relative risk `[1.5845966583901576, 1.465343722374556, 1.7105347734448717]`; split `{"boundary_disagreements": 2314, "exact_split": 0.3288677614520311, "exact_split_null": 0.07357389801210026, "exact_split_null_95": [0.06439066551426102, 0.0834161624891962], "one_judge_neighbour": 0.8595505617977528, "one_judge_neighbour_null": 0.5581460674157304, "interior_disagreements": 2974, "interior_one_judge_run_area": 0.7726967047747142}`; clustering `{"p_dis_given_dis": 0.6657008830022075, "p_dis_given_agree": 0.2115541829412299, "relative_risk": [3.146715766840405, 2.980661271573818, 3.3137644731081024], "pairs": 18257}`
- **sphere_packing**: boundary/interior relative risk `[1.6711463099366008, 1.387737806638566, 2.07206425070801]`; split `{"boundary_disagreements": 362, "exact_split": 0.3729281767955801, "exact_split_null": 0.04168508287292817, "exact_split_null_95": [0.024861878453038673, 0.0608425414364641], "one_judge_neighbour": 0.8784530386740331, "one_judge_neighbour_null": 0.38212707182320443, "interior_disagreements": 470, "interior_one_judge_run_area": 0.7851063829787234}`; clustering `{"p_dis_given_dis": 0.566358024691358, "p_dis_given_agree": 0.1780636425186188, "relative_risk": [3.1806494390461437, 2.8475777510507094, 3.5650926225108996], "pairs": 4250}`
- **pfr**: boundary/interior relative risk `[1.3255466581278164, 1.1597425118956113, 1.5128966602089668]`; split `{"boundary_disagreements": 1026, "exact_split": 0.24561403508771928, "exact_split_null": 0.08684697855750485, "exact_split_null_95": [0.06920077972709551, 0.1023635477582846], "one_judge_neighbour": 0.8294346978557505, "one_judge_neighbour_null": 0.5737914230019494, "interior_disagreements": 973, "interior_one_judge_run_area": 0.7040082219938335}`; clustering `{"p_dis_given_dis": 0.6570779712339136, "p_dis_given_agree": 0.1983602823958096, "relative_risk": [3.312548073120683, 3.0381596268366113, 3.6315360265539476], "pairs": 7033}`
- **navier_stokes**: boundary/interior relative risk `[1.795694342884899, 1.5945173729013744, 2.026128383428909]`; split `{"boundary_disagreements": 564, "exact_split": 0.3776595744680851, "exact_split_null": 0.105, "exact_split_null_95": [0.08687943262411348, 0.1276595744680851], "one_judge_neighbour": 0.9219858156028369, "one_judge_neighbour_null": 0.6629078014184396, "interior_disagreements": 1089, "interior_one_judge_run_area": 0.8292011019283747}`; clustering `{"p_dis_given_dis": 0.6674656787971236, "p_dis_given_agree": 0.19202749140893471, "relative_risk": [3.4758860510014844, 3.2276968234618417, 3.7227926789395607], "pairs": 11864}`
- **euler**: boundary/interior relative risk `[1.6059914134923021, 1.3418531219753305, 1.906351020780448]`; split `{"boundary_disagreements": 279, "exact_split": 0.4157706093189964, "exact_split_null": 0.05666666666666667, "exact_split_null_95": [0.03216845878136201, 0.08252688172043013], "one_judge_neighbour": 0.8637992831541219, "one_judge_neighbour_null": 0.5149641577060932, "interior_disagreements": 485, "interior_one_judge_run_area": 0.8577319587628865}`; clustering `{"p_dis_given_dis": 0.7021769337656323, "p_dis_given_agree": 0.21677327647476902, "relative_risk": [3.2392227731417855, 2.924646797628087, 3.589277695350166], "pairs": 4973}`

Area pairs (Mathlib): `{"pairs_compared": 187, "spearman": 0.6061666857924957, "spearman_ci": [0.568438736456061, 0.6423354370060423], "disagreements_on_top20_switch_pairs": 0.32830032270479914, "switches_on_top20_switch_pairs": 0.5733837765661511, "distinct_disagreement_pairs": 355, "distinct_switch_pairs": 223, "by_context": {"boundary": {"disagreements": 5730, "spearman_with_switch_pairs": 0.7922816169665755, "share_involving_03": 0.193717277486911, "top_pairs": ["26-28 (320)", "26-54 (244)", "26-46 (220)", "28-60 (172)", "03-28 (170)", "03-05 (140)"]}, "interior": {"disagreements": 11356, "spearman_with_switch_pairs": 0.6874933225243219, "share_involving_03": 0.2939415287072913, "top_pairs": ["03-05 (496)", "26-28 (431)", "12-13 (409)", "03-11 (379)", "03-06 (366)", "03-54 (359)"]}}, "switch_share_involving_03": 0.09936575052854123}`

| pair | disagreements | switches | share_disagreements | share_switches |
|---|---|---|---|---|
| 03-05 | 1505 | 80 | 0.045 | 0.009 |
| 12-13 | 1501 | 112 | 0.044 | 0.012 |
| 03-68 | 1354 | 14 | 0.040 | 0.002 |
| 26-28 | 1079 | 866 | 0.032 | 0.096 |
| 03-06 | 993 | 93 | 0.029 | 0.010 |
| 15-16 | 890 | 20 | 0.026 | 0.002 |
| 26-46 | 886 | 323 | 0.026 | 0.036 |
| 05-68 | 885 | 8 | 0.026 | 0.001 |
| 03-54 | 853 | 143 | 0.025 | 0.016 |
| 03-11 | 797 | 70 | 0.024 | 0.008 |
| 13-16 | 751 | 3 | 0.022 | 0.000 |
| 26-54 | 744 | 548 | 0.022 | 0.061 |
| 03-28 | 734 | 162 | 0.022 | 0.018 |
| 11-12 | 689 | 300 | 0.020 | 0.033 |
| 28-60 | 567 | 310 | 0.017 | 0.034 |

Plumbing lemmas and disagreement (Mathlib):

| grouping | value | steps | disagree | lo | hi | share_at_boundary |
|---|---|---|---|---|---|---|
| citations of the producing tactic | no citation | 49906 | 0.278 | 0.270 | 0.287 | 0.125 |
| citations of the producing tactic | non-plumbing, placed | 24336 | 0.254 | 0.245 | 0.263 | 0.164 |
| citations of the producing tactic | non-plumbing, unplaced | 17668 | 0.261 | 0.251 | 0.271 | 0.152 |
| citations of the producing tactic | plumbing only | 23023 | 0.291 | 0.282 | 0.301 | 0.160 |
| citations of the producing tactic | start | 8422 | 0.286 | 0.276 | 0.296 | 0.000 |
| citations of the step's own tactic | no citation | 53485 | 0.296 | 0.288 | 0.305 | 0.121 |
| citations of the step's own tactic | non-plumbing, placed | 25864 | 0.226 | 0.216 | 0.234 | 0.147 |
| citations of the step's own tactic | non-plumbing, unplaced | 18835 | 0.250 | 0.240 | 0.260 | 0.139 |
| citations of the step's own tactic | plumbing only | 25171 | 0.294 | 0.285 | 0.304 | 0.146 |
| family of the producing tactic | arith. automation | 3581 | 0.289 | 0.266 | 0.308 | 0.173 |
| family of the producing tactic | claim | 18416 | 0.255 | 0.245 | 0.266 | 0.167 |
| family of the producing tactic | domain automation | 1149 | 0.272 | 0.240 | 0.301 | 0.265 |
| family of the producing tactic | exact/apply | 24832 | 0.271 | 0.262 | 0.280 | 0.164 |
| family of the producing tactic | other | 1716 | 0.245 | 0.215 | 0.275 | 0.093 |
| family of the producing tactic | rewrite | 23178 | 0.270 | 0.262 | 0.279 | 0.144 |
| family of the producing tactic | simp | 13900 | 0.296 | 0.285 | 0.308 | 0.144 |
| family of the producing tactic | start | 8422 | 0.286 | 0.276 | 0.296 | 0.000 |
| family of the producing tactic | structural | 28161 | 0.277 | 0.268 | 0.286 | 0.107 |

What the coherence ratio becomes when disagreeing steps are kept and filled in different ways (Mathlib):

| treatment | proofs | switch_rate | shuffle_rate | rho | lo | hi |
|---|---|---|---|---|---|---|
| drop disagreeing steps (paper) | 7779 | 0.116 | 0.163 | 0.713 | 0.701 | 0.725 |
| Haiku's code | 8423 | 0.199 | 0.274 | 0.725 | 0.717 | 0.733 |
| Sonnet's code | 8423 | 0.168 | 0.235 | 0.716 | 0.708 | 0.724 |
| a random judge's code | 8423 | 0.255 | 0.310 | 0.824 | 0.818 | 0.831 |
| the neighbouring consensus area | 7926 | 0.074 | 0.148 | 0.498 | 0.489 | 0.508 |
| the code that differs from the neighbours | 8423 | 0.259 | 0.332 | 0.779 | 0.772 | 0.785 |

Panels with the hosted judges (research projects):

| corpus | panel | context | steps | judges_per_step | all_judges_agree | all_agree_lo | all_agree_hi | other_judges_disagree | other_lo | other_hi | other_rr_boundary_interior | other_rr_lo | other_rr_hi |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pnt | five judges | interior | 2438 | 4.005 | 0.520 | 0.463 | 0.580 | 0.391 | 0.331 | 0.452 | 1.466 | 1.273 | 1.738 |
| pnt | five judges | boundary | 773 | 4.000 | 0.260 | 0.221 | 0.303 | 0.573 | 0.517 | 0.629 | 1.466 | 1.273 | 1.738 |
| carleson | five judges | interior | 2803 | 4.148 | 0.416 | 0.370 | 0.465 | 0.488 | 0.431 | 0.538 | 1.381 | 1.236 | 1.557 |
| carleson | five judges | boundary | 1127 | 4.074 | 0.190 | 0.160 | 0.225 | 0.673 | 0.610 | 0.731 | 1.381 | 1.236 | 1.557 |
| sphere_packing | five judges | interior | 627 | 4.000 | 0.522 | 0.422 | 0.622 | 0.360 | 0.258 | 0.467 | 1.277 | 0.927 | 1.850 |
| sphere_packing | five judges | boundary | 226 | 4.009 | 0.292 | 0.225 | 0.366 | 0.460 | 0.333 | 0.604 | 1.277 | 0.927 | 1.850 |
| navier_stokes | five judges | interior | 4866 | 4.723 | 0.255 | 0.225 | 0.286 | 0.670 | 0.632 | 0.703 | 1.042 | 0.970 | 1.122 |
| navier_stokes | five judges | boundary | 1290 | 4.613 | 0.168 | 0.142 | 0.195 | 0.698 | 0.650 | 0.743 | 1.042 | 0.970 | 1.122 |
| navier_stokes | Claude pair + step-5-preview | interior | 4563 | 3.000 | 0.613 | 0.581 | 0.648 |  |  |  |  |  |  |
| navier_stokes | Claude pair + step-5-preview | boundary | 1170 | 3.000 | 0.377 | 0.341 | 0.411 |  |  |  |  |  |  |
| euler | five judges | interior | 1889 | 4.647 | 0.278 | 0.228 | 0.329 | 0.638 | 0.580 | 0.696 | 1.090 | 0.983 | 1.204 |
| euler | five judges | boundary | 604 | 4.510 | 0.157 | 0.125 | 0.196 | 0.695 | 0.623 | 0.754 | 1.090 | 0.983 | 1.204 |

Expert 'unsure' answers by item type (speculative, small samples): `[{"items": "switch pairs (A1, F1)", "n": 95, "unsure": 32, "share": 0.3368421052631579, "ci": [0.2497925208690738, 0.43657390521505]}, {"items": "stay pairs (A0, F0)", "n": 208, "unsure": 15, "share": 0.07211538461538461, "ci": [0.044186785781555764, 0.11556220320297933]}]`

## Reproduce

```
PYTHONPATH=src python -m markov_lean.move_triggers --cases-root <case_labels>/results --n-boot 1000 --n-boot-logit 200 --seed 0
```

Tomorrow's one-goal labels plug in with `--extra-judges mathlib=results/one_goal/<model>/labels.parquet`, which adds a panel of the Claude pair plus that judge at boundaries and in run interiors.
