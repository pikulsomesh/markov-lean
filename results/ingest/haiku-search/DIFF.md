# Ingest haiku-search

Source: `results/ingest/haiku-search/reports`. Lands in: app:search (search_appendix.tex: Haiku search on research-project lemmas, tab:haiku-search).

45 macros: 0 moved, 0 newly filled, 0 now missing, 45 new names, 0 dropped names, 0 unchanged.

## New macro names

| macro | value | note |
|---|---|---|
| `\resHSGoals` | 1,032 | lemmas both arms searched, statement errors left out |
| `\resHSStatementErrors` | 25 | lemmas whose statement does not elaborate |
| `\resHSLm` | 156 | lemmas solved with Haiku's own ranking |
| `\resHSCls` | 155 | lemmas solved with the classifier area prior |
| `\resHSLmRate` | 15.1 | share solved with Haiku's ranking (%) |
| `\resHSClsRate` | 15.0 | share solved with the classifier prior (%) |
| `\resHSGain` | -0.1 | classifier prior minus Haiku's ranking, in points (paired, normal approximation) |
| `\resHSGainLo` | -0.3 | classifier prior minus Haiku's ranking, in points (paired, normal approximation) (95% CI low) |
| `\resHSGainHi` | +0.1 | classifier prior minus Haiku's ranking, in points (paired, normal approximation) (95% CI high) |
| `\resHSOnlyCls` | 0 | lemmas solved only with the classifier prior |
| `\resHSOnlyLm` | 1 | lemmas solved only with Haiku's ranking |
| `\resHSP` | 1.00 | exact McNemar p |
| `\resHSExhausted` | 564 | lemmas whose search expanded every state it reached (lm arm) |
| `\resHSFirstExpansion` | 66 | lemmas closed at the first expansion (lm) |
| `\resHSRoomGoals` | 402 | lemmas where the order of expansion could matter |
| `\resHSRoomLm` | 90 | of those, solved with Haiku's ranking |
| `\resHSRoomCls` | 89 | of those, solved with the classifier prior |
| `\resHSUsd` | 8.21 | API spend over all cases, US dollars |
| `\resHSRequests` | 25,261 | API requests over all cases |
| `\resHSExpansions` | 64 | expansions per lemma and arm |
| `\resHSWallTime` | 400 | wall time per lemma and arm, seconds |
| `\resHSGoalsPnt` | 195 | pnt: lemmas both arms searched |
| `\resHSLmPnt` | 50 | pnt: solved with Haiku's ranking |
| `\resHSClsPnt` | 50 | pnt: solved with the classifier prior |
| `\resHSStatementErrorsPnt` | 5 | pnt: statement errors |
| `\resHSGoalsCarleson` | 193 | carleson: lemmas both arms searched |
| `\resHSLmCarleson` | 27 | carleson: solved with Haiku's ranking |
| `\resHSClsCarleson` | 27 | carleson: solved with the classifier prior |
| `\resHSStatementErrorsCarleson` | 7 | carleson: statement errors |
| `\resHSGoalsSpherePacking` | 106 | sphere_packing: lemmas both arms searched |
| `\resHSLmSpherePacking` | 19 | sphere_packing: solved with Haiku's ranking |
| `\resHSClsSpherePacking` | 18 | sphere_packing: solved with the classifier prior |
| `\resHSStatementErrorsSpherePacking` | 3 | sphere_packing: statement errors |
| `\resHSGoalsRh` | 190 | rh: lemmas both arms searched |
| `\resHSLmRh` | 26 | rh: solved with Haiku's ranking |
| `\resHSClsRh` | 26 | rh: solved with the classifier prior |
| `\resHSStatementErrorsRh` | 10 | rh: statement errors |
| `\resHSGoalsEuler` | 148 | euler: lemmas both arms searched |
| `\resHSLmEuler` | 11 | euler: solved with Haiku's ranking |
| `\resHSClsEuler` | 11 | euler: solved with the classifier prior |
| `\resHSStatementErrorsEuler` | 0 | euler: statement errors |
| `\resHSGoalsNavierStokes` | 200 | navier_stokes: lemmas both arms searched |
| `\resHSLmNavierStokes` | 23 | navier_stokes: solved with Haiku's ranking |
| `\resHSClsNavierStokes` | 23 | navier_stokes: solved with the classifier prior |
| `\resHSStatementErrorsNavierStokes` | 0 | navier_stokes: statement errors |

## Current values typed as literals (swap in the macro)

| macro | value | typed at |
|---|---|---|
| `\resHSGoalsCarleson` | 193 | sections/dynamics_appendix.tex:72 |
