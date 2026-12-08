# Ingest ai-cases

Source: `branch mac-results 0e7660f79c17df1766ea800cb6a66da6b7329b79`. Lands in: Sec. projects (AI vs human paragraph, experiments.tex), app:third-judge (judges_ai_human.tex), fig:project-gaps, case_studies_appendix.tex table, discussion.tex (one system, one field).

151 macros: 0 moved, 0 newly filled, 0 now missing, 151 new names, 0 dropped names, 0 unchanged.

## New macro names

| macro | value | note |
|---|---|---|
| `\resACNemAIProjects` | navier\_stokes, euler | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis: AI side |
| `\resACNemNAI` | 2 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis: AI projects |
| `\resACNemNHuman` | 3 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis: human projects |
| `\resACNemDiffPlain` | +0.071 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis exact_denested:judge: AI - human switch-ratio difference, plain |
| `\resACNemDiffPlainLo` | +0.025 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis exact_denested:judge: AI - human switch-ratio difference, plain (95% CI low) |
| `\resACNemDiffPlainHi` | +0.111 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis exact_denested:judge: AI - human switch-ratio difference, plain (95% CI high) |
| `\resACNemDiffLenAdj` | +0.028 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis exact_denested:judge: AI - human switch-ratio difference, length_adjusted |
| `\resACNemDiffLenAdjLo` | -0.005 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis exact_denested:judge: AI - human switch-ratio difference, length_adjusted (95% CI low) |
| `\resACNemDiffLenAdjHi` | +0.064 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis exact_denested:judge: AI - human switch-ratio difference, length_adjusted (95% CI high) |
| `\resACNemPermP` | 0.20 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis: project-permutation p |
| `\resACNemPermPMin` | 0.100 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis: smallest attainable p |
| `\resACNemNavierStokesRatio` | 0.828 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis navier_stokes (ai): switch rate over shuffle |
| `\resACNemNavierStokesRatioLo` | 0.810 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis navier_stokes (ai): switch rate over shuffle (95% CI low) |
| `\resACNemNavierStokesRatioHi` | 0.847 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis navier_stokes (ai): switch rate over shuffle (95% CI high) |
| `\resACNemNavierStokesProofs` | 2,099 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis navier_stokes: proofs |
| `\resACNemNavierStokesRhoAll` | 0.859 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis navier_stokes: rho_wp all3 |
| `\resACNemNavierStokesRhoAllLo` | 0.819 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis navier_stokes: rho_wp all3 (95% CI low) |
| `\resACNemNavierStokesRhoAllHi` | 0.903 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis navier_stokes: rho_wp all3 (95% CI high) |
| `\resACNemEulerRatio` | 0.852 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis euler (ai): switch rate over shuffle |
| `\resACNemEulerRatioLo` | 0.821 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis euler (ai): switch rate over shuffle (95% CI low) |
| `\resACNemEulerRatioHi` | 0.882 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis euler (ai): switch rate over shuffle (95% CI high) |
| `\resACNemEulerProofs` | 868 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis euler: proofs |
| `\resACNemEulerRhoAll` | 0.892 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis euler: rho_wp all3 |
| `\resACNemEulerRhoAllLo` | 0.828 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis euler: rho_wp all3 (95% CI low) |
| `\resACNemEulerRhoAllHi` | 0.967 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis euler: rho_wp all3 (95% CI high) |
| `\resACNemCarlesonRatio` | 0.743 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis carleson (human): switch rate over shuffle |
| `\resACNemCarlesonRatioLo` | 0.714 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis carleson (human): switch rate over shuffle (95% CI low) |
| `\resACNemCarlesonRatioHi` | 0.771 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis carleson (human): switch rate over shuffle (95% CI high) |
| `\resACNemCarlesonProofs` | 820 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis carleson: proofs |
| `\resACNemCarlesonRhoAll` | 0.849 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis carleson: rho_wp all3 |
| `\resACNemCarlesonRhoAllLo` | 0.815 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis carleson: rho_wp all3 (95% CI low) |
| `\resACNemCarlesonRhoAllHi` | 0.888 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis carleson: rho_wp all3 (95% CI high) |
| `\resACNemPntRatio` | 0.759 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis pnt (human): switch rate over shuffle |
| `\resACNemPntRatioLo` | 0.726 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis pnt (human): switch rate over shuffle (95% CI low) |
| `\resACNemPntRatioHi` | 0.791 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis pnt (human): switch rate over shuffle (95% CI high) |
| `\resACNemPntProofs` | 610 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis pnt: proofs |
| `\resACNemPntRhoAll` | 0.889 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis pnt: rho_wp all3 |
| `\resACNemPntRhoAllLo` | 0.842 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis pnt: rho_wp all3 (95% CI low) |
| `\resACNemPntRhoAllHi` | 0.944 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis pnt: rho_wp all3 (95% CI high) |
| `\resACNemSpherePackingRatio` | 0.803 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis sphere_packing (human): switch rate over shuffle |
| `\resACNemSpherePackingRatioLo` | 0.749 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis sphere_packing (human): switch rate over shuffle (95% CI low) |
| `\resACNemSpherePackingRatioHi` | 0.853 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis sphere_packing (human): switch rate over shuffle (95% CI high) |
| `\resACNemSpherePackingProofs` | 246 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis sphere_packing: proofs |
| `\resACNemSpherePackingRhoAll` | 0.853 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis sphere_packing: rho_wp all3 |
| `\resACNemSpherePackingRhoAllLo` | 0.760 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis sphere_packing: rho_wp all3 (95% CI low) |
| `\resACNemSpherePackingRhoAllHi` | 0.973 | nvidia_nemotron-3.5-super-vl-120b-a12b/analysis sphere_packing: rho_wp all3 (95% CI high) |
| `\resACStepAIProjects` | navier\_stokes, euler | stepfun-ai_step-5-preview/analysis: AI side |
| `\resACStepNAI` | 2 | stepfun-ai_step-5-preview/analysis: AI projects |
| `\resACStepNHuman` | 3 | stepfun-ai_step-5-preview/analysis: human projects |
| `\resACStepDiffPlain` | +0.052 | stepfun-ai_step-5-preview/analysis exact_denested:judge: AI - human switch-ratio difference, plain |
| `\resACStepDiffPlainLo` | -0.001 | stepfun-ai_step-5-preview/analysis exact_denested:judge: AI - human switch-ratio difference, plain (95% CI low) |
| `\resACStepDiffPlainHi` | +0.108 | stepfun-ai_step-5-preview/analysis exact_denested:judge: AI - human switch-ratio difference, plain (95% CI high) |
| `\resACStepDiffLenAdj` | +0.016 | stepfun-ai_step-5-preview/analysis exact_denested:judge: AI - human switch-ratio difference, length_adjusted |
| `\resACStepDiffLenAdjLo` | -0.032 | stepfun-ai_step-5-preview/analysis exact_denested:judge: AI - human switch-ratio difference, length_adjusted (95% CI low) |
| `\resACStepDiffLenAdjHi` | +0.068 | stepfun-ai_step-5-preview/analysis exact_denested:judge: AI - human switch-ratio difference, length_adjusted (95% CI high) |
| `\resACStepPermP` | 0.70 | stepfun-ai_step-5-preview/analysis: project-permutation p |
| `\resACStepPermPMin` | 0.100 | stepfun-ai_step-5-preview/analysis: smallest attainable p |
| `\resACStepNavierStokesRatio` | 0.751 | stepfun-ai_step-5-preview/analysis navier_stokes (ai): switch rate over shuffle |
| `\resACStepNavierStokesRatioLo` | 0.726 | stepfun-ai_step-5-preview/analysis navier_stokes (ai): switch rate over shuffle (95% CI low) |
| `\resACStepNavierStokesRatioHi` | 0.776 | stepfun-ai_step-5-preview/analysis navier_stokes (ai): switch rate over shuffle (95% CI high) |
| `\resACStepNavierStokesProofs` | 1,978 | stepfun-ai_step-5-preview/analysis navier_stokes: proofs |
| `\resACStepNavierStokesRhoAll` | 0.863 | stepfun-ai_step-5-preview/analysis navier_stokes: rho_wp all3 |
| `\resACStepNavierStokesRhoAllLo` | 0.797 | stepfun-ai_step-5-preview/analysis navier_stokes: rho_wp all3 (95% CI low) |
| `\resACStepNavierStokesRhoAllHi` | 0.928 | stepfun-ai_step-5-preview/analysis navier_stokes: rho_wp all3 (95% CI high) |
| `\resACStepEulerRatio` | 0.769 | stepfun-ai_step-5-preview/analysis euler (ai): switch rate over shuffle |
| `\resACStepEulerRatioLo` | 0.725 | stepfun-ai_step-5-preview/analysis euler (ai): switch rate over shuffle (95% CI low) |
| `\resACStepEulerRatioHi` | 0.811 | stepfun-ai_step-5-preview/analysis euler (ai): switch rate over shuffle (95% CI high) |
| `\resACStepEulerProofs` | 804 | stepfun-ai_step-5-preview/analysis euler: proofs |
| `\resACStepEulerRhoAll` | 0.782 | stepfun-ai_step-5-preview/analysis euler: rho_wp all3 |
| `\resACStepEulerRhoAllLo` | 0.674 | stepfun-ai_step-5-preview/analysis euler: rho_wp all3 (95% CI low) |
| `\resACStepEulerRhoAllHi` | 0.895 | stepfun-ai_step-5-preview/analysis euler: rho_wp all3 (95% CI high) |
| `\resACStepCarlesonRatio` | 0.666 | stepfun-ai_step-5-preview/analysis carleson (human): switch rate over shuffle |
| `\resACStepCarlesonRatioLo` | 0.626 | stepfun-ai_step-5-preview/analysis carleson (human): switch rate over shuffle (95% CI low) |
| `\resACStepCarlesonRatioHi` | 0.710 | stepfun-ai_step-5-preview/analysis carleson (human): switch rate over shuffle (95% CI high) |
| `\resACStepCarlesonProofs` | 666 | stepfun-ai_step-5-preview/analysis carleson: proofs |
| `\resACStepCarlesonRhoAll` | 0.887 | stepfun-ai_step-5-preview/analysis carleson: rho_wp all3 |
| `\resACStepCarlesonRhoAllLo` | 0.808 | stepfun-ai_step-5-preview/analysis carleson: rho_wp all3 (95% CI low) |
| `\resACStepCarlesonRhoAllHi` | 0.969 | stepfun-ai_step-5-preview/analysis carleson: rho_wp all3 (95% CI high) |
| `\resACStepPntRatio` | 0.707 | stepfun-ai_step-5-preview/analysis pnt (human): switch rate over shuffle |
| `\resACStepPntRatioLo` | 0.657 | stepfun-ai_step-5-preview/analysis pnt (human): switch rate over shuffle (95% CI low) |
| `\resACStepPntRatioHi` | 0.756 | stepfun-ai_step-5-preview/analysis pnt (human): switch rate over shuffle (95% CI high) |
| `\resACStepPntProofs` | 527 | stepfun-ai_step-5-preview/analysis pnt: proofs |
| `\resACStepPntRhoAll` | 0.883 | stepfun-ai_step-5-preview/analysis pnt: rho_wp all3 |
| `\resACStepPntRhoAllLo` | 0.784 | stepfun-ai_step-5-preview/analysis pnt: rho_wp all3 (95% CI low) |
| `\resACStepPntRhoAllHi` | 0.983 | stepfun-ai_step-5-preview/analysis pnt: rho_wp all3 (95% CI high) |
| `\resACStepSpherePackingRatio` | 0.739 | stepfun-ai_step-5-preview/analysis sphere_packing (human): switch rate over shuffle |
| `\resACStepSpherePackingRatioLo` | 0.674 | stepfun-ai_step-5-preview/analysis sphere_packing (human): switch rate over shuffle (95% CI low) |
| `\resACStepSpherePackingRatioHi` | 0.802 | stepfun-ai_step-5-preview/analysis sphere_packing (human): switch rate over shuffle (95% CI high) |
| `\resACStepSpherePackingProofs` | 209 | stepfun-ai_step-5-preview/analysis sphere_packing: proofs |
| `\resACStepSpherePackingRhoAll` | 0.885 | stepfun-ai_step-5-preview/analysis sphere_packing: rho_wp all3 |
| `\resACStepSpherePackingRhoAllLo` | 0.718 | stepfun-ai_step-5-preview/analysis sphere_packing: rho_wp all3 (95% CI low) |
| `\resACStepSpherePackingRhoAllHi` | 1.086 | stepfun-ai_step-5-preview/analysis sphere_packing: rho_wp all3 (95% CI high) |
| `\resACStepMixedAIProjects` | navier\_stokes, euler | stepfun-ai_step-5-preview/analysis_mixed: AI side |
| `\resACStepMixedNAI` | 2 | stepfun-ai_step-5-preview/analysis_mixed: AI projects |
| `\resACStepMixedNHuman` | 3 | stepfun-ai_step-5-preview/analysis_mixed: human projects |
| `\resACStepMixedDiffPlain` | +0.052 | stepfun-ai_step-5-preview/analysis_mixed exact_denested:judge: AI - human switch-ratio difference, plain |
| `\resACStepMixedDiffPlainLo` | -0.001 | stepfun-ai_step-5-preview/analysis_mixed exact_denested:judge: AI - human switch-ratio difference, plain (95% CI low) |
| `\resACStepMixedDiffPlainHi` | +0.108 | stepfun-ai_step-5-preview/analysis_mixed exact_denested:judge: AI - human switch-ratio difference, plain (95% CI high) |
| `\resACStepMixedDiffLenAdj` | +0.016 | stepfun-ai_step-5-preview/analysis_mixed exact_denested:judge: AI - human switch-ratio difference, length_adjusted |
| `\resACStepMixedDiffLenAdjLo` | -0.032 | stepfun-ai_step-5-preview/analysis_mixed exact_denested:judge: AI - human switch-ratio difference, length_adjusted (95% CI low) |
| `\resACStepMixedDiffLenAdjHi` | +0.068 | stepfun-ai_step-5-preview/analysis_mixed exact_denested:judge: AI - human switch-ratio difference, length_adjusted (95% CI high) |
| `\resACStepMixedPermP` | 0.70 | stepfun-ai_step-5-preview/analysis_mixed: project-permutation p |
| `\resACStepMixedPermPMin` | 0.100 | stepfun-ai_step-5-preview/analysis_mixed: smallest attainable p |
| `\resACStepMixedMixedVsHumanLenAdj` | +0.105 | stepfun-ai_step-5-preview/analysis_mixed: mixed vs human length-adjusted difference |
| `\resACStepMixedMixedVsHumanLenAdjLo` | +0.057 | stepfun-ai_step-5-preview/analysis_mixed: mixed vs human length-adjusted difference (95% CI low) |
| `\resACStepMixedMixedVsHumanLenAdjHi` | +0.155 | stepfun-ai_step-5-preview/analysis_mixed: mixed vs human length-adjusted difference (95% CI high) |
| `\resACStepMixedMixedVsAiLenAdj` | +0.093 | stepfun-ai_step-5-preview/analysis_mixed: mixed vs ai length-adjusted difference |
| `\resACStepMixedMixedVsAiLenAdjLo` | +0.053 | stepfun-ai_step-5-preview/analysis_mixed: mixed vs ai length-adjusted difference (95% CI low) |
| `\resACStepMixedMixedVsAiLenAdjHi` | +0.130 | stepfun-ai_step-5-preview/analysis_mixed: mixed vs ai length-adjusted difference (95% CI high) |
| `\resACStepMixedNavierStokesRatio` | 0.751 | stepfun-ai_step-5-preview/analysis_mixed navier_stokes (ai): switch rate over shuffle |
| `\resACStepMixedNavierStokesRatioLo` | 0.726 | stepfun-ai_step-5-preview/analysis_mixed navier_stokes (ai): switch rate over shuffle (95% CI low) |
| `\resACStepMixedNavierStokesRatioHi` | 0.776 | stepfun-ai_step-5-preview/analysis_mixed navier_stokes (ai): switch rate over shuffle (95% CI high) |
| `\resACStepMixedNavierStokesProofs` | 1,978 | stepfun-ai_step-5-preview/analysis_mixed navier_stokes: proofs |
| `\resACStepMixedNavierStokesRhoAll` | 0.863 | stepfun-ai_step-5-preview/analysis_mixed navier_stokes: rho_wp all3 |
| `\resACStepMixedNavierStokesRhoAllLo` | 0.797 | stepfun-ai_step-5-preview/analysis_mixed navier_stokes: rho_wp all3 (95% CI low) |
| `\resACStepMixedNavierStokesRhoAllHi` | 0.928 | stepfun-ai_step-5-preview/analysis_mixed navier_stokes: rho_wp all3 (95% CI high) |
| `\resACStepMixedEulerRatio` | 0.769 | stepfun-ai_step-5-preview/analysis_mixed euler (ai): switch rate over shuffle |
| `\resACStepMixedEulerRatioLo` | 0.725 | stepfun-ai_step-5-preview/analysis_mixed euler (ai): switch rate over shuffle (95% CI low) |
| `\resACStepMixedEulerRatioHi` | 0.811 | stepfun-ai_step-5-preview/analysis_mixed euler (ai): switch rate over shuffle (95% CI high) |
| `\resACStepMixedEulerProofs` | 804 | stepfun-ai_step-5-preview/analysis_mixed euler: proofs |
| `\resACStepMixedEulerRhoAll` | 0.782 | stepfun-ai_step-5-preview/analysis_mixed euler: rho_wp all3 |
| `\resACStepMixedEulerRhoAllLo` | 0.674 | stepfun-ai_step-5-preview/analysis_mixed euler: rho_wp all3 (95% CI low) |
| `\resACStepMixedEulerRhoAllHi` | 0.895 | stepfun-ai_step-5-preview/analysis_mixed euler: rho_wp all3 (95% CI high) |
| `\resACStepMixedCarlesonRatio` | 0.666 | stepfun-ai_step-5-preview/analysis_mixed carleson (human): switch rate over shuffle |
| `\resACStepMixedCarlesonRatioLo` | 0.626 | stepfun-ai_step-5-preview/analysis_mixed carleson (human): switch rate over shuffle (95% CI low) |
| `\resACStepMixedCarlesonRatioHi` | 0.710 | stepfun-ai_step-5-preview/analysis_mixed carleson (human): switch rate over shuffle (95% CI high) |
| `\resACStepMixedCarlesonProofs` | 666 | stepfun-ai_step-5-preview/analysis_mixed carleson: proofs |
| `\resACStepMixedCarlesonRhoAll` | 0.887 | stepfun-ai_step-5-preview/analysis_mixed carleson: rho_wp all3 |
| `\resACStepMixedCarlesonRhoAllLo` | 0.808 | stepfun-ai_step-5-preview/analysis_mixed carleson: rho_wp all3 (95% CI low) |
| `\resACStepMixedCarlesonRhoAllHi` | 0.969 | stepfun-ai_step-5-preview/analysis_mixed carleson: rho_wp all3 (95% CI high) |
| `\resACStepMixedPntRatio` | 0.707 | stepfun-ai_step-5-preview/analysis_mixed pnt (human): switch rate over shuffle |
| `\resACStepMixedPntRatioLo` | 0.657 | stepfun-ai_step-5-preview/analysis_mixed pnt (human): switch rate over shuffle (95% CI low) |
| `\resACStepMixedPntRatioHi` | 0.756 | stepfun-ai_step-5-preview/analysis_mixed pnt (human): switch rate over shuffle (95% CI high) |
| `\resACStepMixedPntProofs` | 527 | stepfun-ai_step-5-preview/analysis_mixed pnt: proofs |
| `\resACStepMixedPntRhoAll` | 0.883 | stepfun-ai_step-5-preview/analysis_mixed pnt: rho_wp all3 |
| `\resACStepMixedPntRhoAllLo` | 0.784 | stepfun-ai_step-5-preview/analysis_mixed pnt: rho_wp all3 (95% CI low) |
| `\resACStepMixedPntRhoAllHi` | 0.983 | stepfun-ai_step-5-preview/analysis_mixed pnt: rho_wp all3 (95% CI high) |
| `\resACStepMixedSpherePackingRatio` | 0.739 | stepfun-ai_step-5-preview/analysis_mixed sphere_packing (human): switch rate over shuffle |
| `\resACStepMixedSpherePackingRatioLo` | 0.674 | stepfun-ai_step-5-preview/analysis_mixed sphere_packing (human): switch rate over shuffle (95% CI low) |
| `\resACStepMixedSpherePackingRatioHi` | 0.802 | stepfun-ai_step-5-preview/analysis_mixed sphere_packing (human): switch rate over shuffle (95% CI high) |
| `\resACStepMixedSpherePackingProofs` | 209 | stepfun-ai_step-5-preview/analysis_mixed sphere_packing: proofs |
| `\resACStepMixedSpherePackingRhoAll` | 0.885 | stepfun-ai_step-5-preview/analysis_mixed sphere_packing: rho_wp all3 |
| `\resACStepMixedSpherePackingRhoAllLo` | 0.718 | stepfun-ai_step-5-preview/analysis_mixed sphere_packing: rho_wp all3 (95% CI low) |
| `\resACStepMixedSpherePackingRhoAllHi` | 1.086 | stepfun-ai_step-5-preview/analysis_mixed sphere_packing: rho_wp all3 (95% CI high) |
| `\resACStepMixedRhRatio` | 0.846 | stepfun-ai_step-5-preview/analysis_mixed rh (mixed): switch rate over shuffle |
| `\resACStepMixedRhRatioLo` | 0.817 | stepfun-ai_step-5-preview/analysis_mixed rh (mixed): switch rate over shuffle (95% CI low) |
| `\resACStepMixedRhRatioHi` | 0.874 | stepfun-ai_step-5-preview/analysis_mixed rh (mixed): switch rate over shuffle (95% CI high) |
| `\resACStepMixedRhProofs` | 1,636 | stepfun-ai_step-5-preview/analysis_mixed rh: proofs |
| `\resACStepMixedRhRhoAll` | 0.892 | stepfun-ai_step-5-preview/analysis_mixed rh: rho_wp all3 |
| `\resACStepMixedRhRhoAllLo` | 0.811 | stepfun-ai_step-5-preview/analysis_mixed rh: rho_wp all3 (95% CI low) |
| `\resACStepMixedRhRhoAllHi` | 0.974 | stepfun-ai_step-5-preview/analysis_mixed rh: rho_wp all3 (95% CI high) |

## Current values typed as literals (swap in the macro)

| macro | value | typed at |
|---|---|---|
| `\resACNemNavierStokesRhoAll` | 0.859 [0.819, 0.903] | sections/review_checks.tex:91 |
| `\resACNemCarlesonRhoAll` | 0.849 [0.815, 0.888] | sections/experiments.tex:81, sections/review_checks.tex:60, sections/review_checks.tex:86 |
| `\resACNemPntRhoAll` | 0.889 [0.842, 0.944] | sections/review_checks.tex:102 |
| `\resACStepNavierStokesProofs` | 1,978 | sections/case_studies_appendix.tex:23, sections/case_studies_appendix.tex:266 |
| `\resACStepEulerProofs` | 804 | sections/case_studies_appendix.tex:24, sections/case_studies_appendix.tex:471 |
| `\resACStepCarlesonProofs` | 666 | sections/case_studies_appendix.tex:27, sections/case_studies_appendix.tex:1098 |
| `\resACStepCarlesonRhoAll` | 0.887 [0.808, 0.969] | sections/review_checks.tex:84 |
| `\resACStepPntProofs` | 527 | sections/case_studies_appendix.tex:26, sections/case_studies_appendix.tex:872 |
| `\resACStepSpherePackingProofs` | 209 | sections/case_studies_appendix.tex:25, sections/case_studies_appendix.tex:676 |
| `\resACStepMixedNavierStokesProofs` | 1,978 | sections/case_studies_appendix.tex:23, sections/case_studies_appendix.tex:266 |
| `\resACStepMixedEulerProofs` | 804 | sections/case_studies_appendix.tex:24, sections/case_studies_appendix.tex:471 |
| `\resACStepMixedCarlesonProofs` | 666 | sections/case_studies_appendix.tex:27, sections/case_studies_appendix.tex:1098 |
| `\resACStepMixedCarlesonRhoAll` | 0.887 [0.808, 0.969] | sections/review_checks.tex:84 |
| `\resACStepMixedPntProofs` | 527 | sections/case_studies_appendix.tex:26, sections/case_studies_appendix.tex:872 |
| `\resACStepMixedSpherePackingProofs` | 209 | sections/case_studies_appendix.tex:25, sections/case_studies_appendix.tex:676 |
| `\resACStepMixedRhProofs` | 1,636 | sections/case_studies_appendix.tex:22, sections/case_studies_appendix.tex:57 |
