# Blinded expert labels (goal text only)

- Items: 200 of 200 labelled; 0 can't tell, 64 unsure.
- Judges' adjacent switch rate (consensus): 0.109 (A1 9,069 of 83,269 moves).

## Step agreement with the judges

| steps | n | consensus | Haiku | Sonnet |
|---|---|---|---|---|
| ends of a judge switch | 100 | 0.370 [0.282, 0.468] | 0.370 [0.282, 0.468] | 0.370 [0.282, 0.468] |
| judge stays | 100 | 0.800 [0.711, 0.867] | 0.800 [0.711, 0.867] | 0.800 [0.711, 0.867] |
| all | 200 | 0.585 [0.516, 0.651] | 0.585 [0.516, 0.651] | 0.585 [0.516, 0.651] |

## Adjacent switch rate with the expert's labels

- All labelled pairs (A1 50, A0 50 pairs): judge switches the expert also labels a switch 0.140 [0.070, 0.262]; judge stays the expert labels a switch 0.040 [0.011, 0.135]; corrected switch rate 0.051, exact interval [0.011, 0.131] (Jeffreys [0.021, 0.125]; bootstrap [0.011, 0.107], which under-covers when a stratum has few switches) against the judges' 0.109.
- Pairs with no unsure label (A1 26, A0 35 pairs): judge switches the expert also labels a switch 0.038 [0.007, 0.189]; judge stays the expert labels a switch 0.000 [0.000, 0.099]; corrected switch rate 0.004, exact interval [0.000, 0.090] (Jeffreys [0.002, 0.068]; bootstrap [0.000, 0.013], which under-covers when a stratum has few switches) against the judges' 0.109.

Labels from one expert with the goal alone carry their own error, so the corrected rate is the rate this labeller would give, not a true rate. Pairs with a can't-tell are left out.
