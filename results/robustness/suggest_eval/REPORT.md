# The saturation and next-area tool, evaluated offline

Inputs: {"labels": "data/pilot3/judge_labels.parquet", "steps": "data/pilot3/sample_steps.parquet", "rc_cache": "<retrieval_check cache>", "cases": "data/case_labels", "traces": "<mac-results branch results/>"}. No API call. Command: `python -m markov_lean.suggest_eval --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet --rc-cache <retrieval_check cache> --cases data/case_labels --traces <mac-results branch results/> --out results/robustness/suggest_eval --n-boot 1000` (952 s).

Every number is held out: Mathlib files are hashed into five folds, fold 0 tunes the pooling weights, and each of folds 1 to 4 is scored by models fitted on the other four folds. Research projects are scored by models fitted on all Mathlib proofs. Brackets are 95% intervals from 1000 bootstrap resamples of proofs (of problems for the search trees).

## 1. Next area (Mathlib, held out by file)

6227 proofs, 66366 moves, 7278 switches in folds 1 to 4. The model sees the areas and goals of steps 1..i and predicts the area of step i+1. *Switch AUROC*: the chance that a random switching move gets a higher switch probability than a random staying move. *ECE*, expected calibration error: the gap between predicted probability and observed frequency, averaged over ten equal-width bins weighted by their share of moves (0 is perfectly calibrated). *Dest.*: on switches, the rank of the true destination among the areas other than the current one; MRR is the mean reciprocal rank. The deployable tool tags the areas of steps 1..i itself, with no judge, and its current area can be wrong.

| model | log loss | switch AUROC | switch ECE | dest. top-1 | dest. top-3 | dest. MRR | dest. ECE | top-3, return | top-3, new area |
|---|---|---|---|---|---|---|---|---|---|
| most frequent area | 2.885 [2.865, 2.907] | 0.520 [0.509, 0.530] | 0.821 [0.816, 0.826] | 0.159 [0.146, 0.173] | 0.362 [0.345, 0.380] | 0.328 [0.316, 0.341] | 0.034 [0.021, 0.048] | 0.399 [0.378, 0.423] | 0.308 [0.292, 0.323] |
| current area only | 0.641 [0.618, 0.665] | 0.482 [0.469, 0.496] | 0.001 [0.000, 0.006] | 0.221 [0.206, 0.238] | 0.447 [0.428, 0.467] | 0.397 [0.383, 0.411] | 0.029 [0.021, 0.045] | 0.474 [0.450, 0.500] | 0.408 [0.390, 0.426] |
| first-order chain | 0.581 [0.559, 0.602] | 0.664 [0.655, 0.674] | 0.009 [0.005, 0.014] | 0.312 [0.296, 0.328] | 0.597 [0.578, 0.613] | 0.502 [0.490, 0.515] | 0.044 [0.031, 0.060] | 0.610 [0.586, 0.631] | 0.578 [0.559, 0.595] |
| home and excursion | 0.464 [0.446, 0.483] | 0.779 [0.773, 0.785] | 0.005 [0.003, 0.008] | 0.546 [0.533, 0.561] | 0.788 [0.776, 0.800] | 0.688 [0.678, 0.698] | 0.023 [0.015, 0.036] | 0.903 [0.892, 0.914] | 0.620 [0.602, 0.638] |
| goal-text model | 0.453 [0.435, 0.472] | 0.776 [0.768, 0.784] | 0.016 [0.013, 0.020] | 0.601 [0.586, 0.618] | 0.840 [0.829, 0.851] | 0.735 [0.724, 0.746] | 0.049 [0.039, 0.061] | 0.907 [0.895, 0.918] | 0.743 [0.728, 0.759] |
| tool | 0.422 [0.406, 0.439] | 0.807 [0.802, 0.814] | 0.012 [0.010, 0.015] | 0.617 [0.601, 0.633] | 0.872 [0.862, 0.883] | 0.754 [0.744, 0.765] | 0.056 [0.049, 0.072] | 0.934 [0.925, 0.945] | 0.782 [0.768, 0.797] |
| tool, goal after the step | 0.433 [0.415, 0.450] | 0.813 [0.807, 0.819] | 0.009 [0.007, 0.012] | 0.599 [0.584, 0.613] | 0.836 [0.825, 0.847] | 0.731 [0.722, 0.742] | 0.047 [0.038, 0.059] | 0.913 [0.903, 0.923] | 0.725 [0.710, 0.742] |
| tool with the goal-text model | 0.438 [0.420, 0.456] | 0.812 [0.806, 0.819] | 0.009 [0.008, 0.012] | 0.603 [0.587, 0.618] | 0.837 [0.826, 0.848] | 0.734 [0.723, 0.745] | 0.073 [0.062, 0.087] | 0.921 [0.910, 0.931] | 0.716 [0.700, 0.732] |
| tool, deployable (tagged areas) | 0.953 [0.917, 0.990] | 0.645 [0.633, 0.656] | 0.149 [0.143, 0.155] | 0.294 [0.282, 0.306] | 0.500 [0.488, 0.512] | 0.419 [0.409, 0.428] | 0.266 [0.255, 0.279] | 0.447 [0.431, 0.463] | 0.578 [0.560, 0.595] |
| tool, deployable (confidently tagged areas) | 0.954 [0.918, 0.991] | 0.645 [0.632, 0.655] | 0.146 [0.141, 0.152] | 0.288 [0.276, 0.300] | 0.494 [0.482, 0.506] | 0.413 [0.403, 0.422] | 0.259 [0.246, 0.271] | 0.429 [0.415, 0.446] | 0.588 [0.570, 0.606] |


Paired differences (same resamples):

| model | log loss | switch AUROC | dest. top-1 | dest. top-3 | dest. MRR |
|---|---|---|---|---|---|
| tool minus first-order chain | -0.158 [-0.165, -0.151] | 0.143 [0.132, 0.154] | 0.305 [0.286, 0.322] | 0.275 [0.261, 0.291] | 0.252 [0.239, 0.263] |
| tool, goal after the step minus first-order chain | -0.148 [-0.154, -0.141] | 0.149 [0.138, 0.160] | 0.286 [0.270, 0.301] | 0.239 [0.225, 0.254] | 0.229 [0.218, 0.240] |
| tool with the goal-text model minus first-order chain | -0.142 [-0.149, -0.135] | 0.148 [0.138, 0.158] | 0.291 [0.273, 0.307] | 0.240 [0.227, 0.255] | 0.231 [0.220, 0.242] |
| tool, deployable (tagged areas) minus first-order chain | 0.372 [0.345, 0.404] | -0.019 [-0.034, -0.006] | -0.018 [-0.035, -0.002] | -0.097 [-0.113, -0.079] | -0.084 [-0.097, -0.071] |
| tool, deployable (confidently tagged areas) minus first-order chain | 0.374 [0.346, 0.405] | -0.019 [-0.034, -0.007] | -0.024 [-0.042, -0.008] | -0.103 [-0.119, -0.085] | -0.090 [-0.103, -0.077] |
| tool minus home and excursion | -0.042 [-0.046, -0.038] | 0.028 [0.026, 0.032] | 0.071 [0.057, 0.084] | 0.085 [0.074, 0.094] | 0.067 [0.058, 0.075] |
| tool, goal after the step minus home and excursion | -0.032 [-0.034, -0.029] | 0.034 [0.031, 0.038] | 0.053 [0.042, 0.062] | 0.049 [0.041, 0.056] | 0.044 [0.038, 0.049] |
| tool with the goal-text model minus home and excursion | -0.026 [-0.029, -0.023] | 0.033 [0.031, 0.036] | 0.057 [0.047, 0.067] | 0.049 [0.042, 0.057] | 0.046 [0.040, 0.052] |
| tool, deployable (tagged areas) minus home and excursion | 0.488 [0.460, 0.520] | -0.134 [-0.145, -0.122] | -0.252 [-0.267, -0.238] | -0.287 [-0.302, -0.274] | -0.269 [-0.281, -0.258] |
| tool, deployable (confidently tagged areas) minus home and excursion | 0.490 [0.462, 0.520] | -0.134 [-0.146, -0.123] | -0.258 [-0.274, -0.242] | -0.294 [-0.308, -0.280] | -0.275 [-0.287, -0.263] |


Pooling weights tuned on fold 0 (destination = geometric mean with weights a for the sequence model and b for the text model; switch = logistic regression on both models' switch logits):

```
{
 "tool": {
  "a": 0.5,
  "b": 0.75,
  "dest_loglik": -1.1409249453744683,
  "switch_coef": [
   0.8124170888752348,
   0.19144437473186432
  ],
  "switch_intercept": -0.319581758541735
 },
 "tool, goal after the step": {
  "a": 0.75,
  "b": 0.5,
  "dest_loglik": -1.267359705412995,
  "switch_coef": [
   0.8884398868901843,
   0.23554256707697016
  ],
  "switch_intercept": -0.372774531607092
 },
 "tool with the goal-text model": {
  "a": 0.5,
  "b": 0.75,
  "dest_loglik": -1.2919016910017271,
  "switch_coef": [
   0.696539027134747,
   0.5240887527929741
  ],
  "switch_intercept": 0.6223671592934266
 },
 "tool, deployable (tagged areas)": {
  "a": 0.5,
  "b": 0.75,
  "dest_loglik": -1.6195751615357958,
  "switch_coef": [
   0.4151494675941487,
   0.6076456147033279
  ],
  "switch_intercept": 0.6948567948811539
 },
 "tool, deployable (confidently tagged areas)": {
  "a": 0.5,
  "b": 0.75,
  "dest_loglik": -1.626739929100882,
  "switch_coef": [
   0.33462737181368574,
   0.6236279761750657
  ],
  "switch_intercept": 0.5234518049165684
 }
}
```

## 2. Research projects (transfer from Mathlib)

Claude consensus labels, the same labelling as Mathlib. Proofs whose steps fall in areas never seen in Mathlib lose those steps. *First-order chain fitted in the project* is the only model trained on the project itself (five folds by file inside the project).

### Carleson: 1562 proofs, 14748 moves, 2803 switches

| model | log loss | switch AUROC | switch ECE | dest. top-1 | dest. top-3 | dest. ECE |
|---|---|---|---|---|---|---|
| most frequent area | 2.830 [2.769, 2.899] | 0.592 [0.578, 0.606] | 0.722 [0.711, 0.732] | 0.299 [0.280, 0.316] | 0.628 [0.605, 0.651] | 0.175 [0.157, 0.193] |
| current area only | 1.006 [0.952, 1.060] | 0.499 [0.492, 0.507] | 0.081 [0.070, 0.092] | 0.428 [0.397, 0.457] | 0.721 [0.697, 0.743] | 0.238 [0.207, 0.268] |
| first-order chain | 0.940 [0.894, 0.986] | 0.560 [0.545, 0.577] | 0.029 [0.019, 0.040] | 0.557 [0.530, 0.582] | 0.664 [0.637, 0.691] | 0.271 [0.246, 0.295] |
| first-order chain fitted in the project | 0.793 [0.759, 0.827] | 0.572 [0.557, 0.588] | 0.018 [0.013, 0.030] | 0.504 [0.476, 0.532] | 0.816 [0.793, 0.838] | 0.039 [0.027, 0.067] |
| home and excursion | 0.809 [0.768, 0.851] | 0.644 [0.628, 0.657] | 0.066 [0.060, 0.073] | 0.583 [0.557, 0.605] | 0.812 [0.796, 0.830] | 0.123 [0.107, 0.145] |
| tool | 0.820 [0.780, 0.865] | 0.680 [0.666, 0.693] | 0.042 [0.036, 0.048] | 0.483 [0.455, 0.508] | 0.771 [0.750, 0.792] | 0.165 [0.144, 0.193] |
| tool, deployable (tagged areas) | 2.380 [2.244, 2.512] | 0.541 [0.523, 0.557] | 0.168 [0.156, 0.180] | 0.272 [0.253, 0.291] | 0.436 [0.415, 0.455] | 0.303 [0.283, 0.323] |
| tool, deployable (confidently tagged areas) | 2.376 [2.240, 2.509] | 0.537 [0.519, 0.554] | 0.163 [0.151, 0.175] | 0.274 [0.255, 0.293] | 0.432 [0.409, 0.451] | 0.288 [0.268, 0.308] |


### PNT+: 1311 proofs, 14102 moves, 2550 switches

| model | log loss | switch AUROC | switch ECE | dest. top-1 | dest. top-3 | dest. ECE |
|---|---|---|---|---|---|---|
| most frequent area | 2.954 [2.905, 3.005] | 0.551 [0.531, 0.568] | 0.749 [0.737, 0.760] | 0.103 [0.087, 0.122] | 0.553 [0.526, 0.582] | 0.024 [0.006, 0.040] |
| current area only | 0.933 [0.879, 0.990] | 0.506 [0.490, 0.523] | 0.072 [0.061, 0.084] | 0.443 [0.419, 0.470] | 0.619 [0.594, 0.645] | 0.259 [0.235, 0.286] |
| first-order chain | 0.865 [0.821, 0.911] | 0.496 [0.478, 0.515] | 0.034 [0.028, 0.045] | 0.459 [0.436, 0.484] | 0.551 [0.530, 0.574] | 0.153 [0.129, 0.179] |
| first-order chain fitted in the project | 0.769 [0.731, 0.809] | 0.589 [0.572, 0.605] | 0.025 [0.018, 0.037] | 0.485 [0.459, 0.514] | 0.835 [0.816, 0.853] | 0.079 [0.056, 0.107] |
| home and excursion | 0.727 [0.686, 0.768] | 0.687 [0.672, 0.702] | 0.054 [0.047, 0.061] | 0.602 [0.578, 0.628] | 0.817 [0.801, 0.835] | 0.135 [0.119, 0.156] |
| tool | 0.683 [0.646, 0.721] | 0.708 [0.692, 0.724] | 0.034 [0.028, 0.041] | 0.604 [0.580, 0.631] | 0.863 [0.847, 0.878] | 0.088 [0.069, 0.111] |
| tool, deployable (tagged areas) | 1.603 [1.510, 1.704] | 0.542 [0.522, 0.564] | 0.182 [0.168, 0.195] | 0.262 [0.242, 0.283] | 0.472 [0.450, 0.493] | 0.259 [0.238, 0.280] |
| tool, deployable (confidently tagged areas) | 1.602 [1.511, 1.702] | 0.540 [0.518, 0.562] | 0.182 [0.168, 0.196] | 0.258 [0.239, 0.279] | 0.462 [0.441, 0.483] | 0.249 [0.229, 0.270] |


### Sphere packing: 495 proofs, 3455 moves, 664 switches

| model | log loss | switch AUROC | switch ECE | dest. top-1 | dest. top-3 | dest. ECE |
|---|---|---|---|---|---|---|
| most frequent area | 3.320 [3.222, 3.425] | 0.508 [0.478, 0.535] | 0.752 [0.733, 0.771] | 0.096 [0.069, 0.132] | 0.345 [0.298, 0.397] | 0.030 [0.004, 0.058] |
| current area only | 1.052 [0.948, 1.147] | 0.555 [0.527, 0.583] | 0.083 [0.064, 0.102] | 0.274 [0.234, 0.321] | 0.372 [0.320, 0.428] | 0.087 [0.046, 0.134] |
| first-order chain | 0.983 [0.889, 1.069] | 0.517 [0.483, 0.548] | 0.065 [0.049, 0.082] | 0.297 [0.254, 0.340] | 0.426 [0.378, 0.480] | 0.074 [0.046, 0.114] |
| first-order chain fitted in the project | 0.946 [0.860, 1.031] | 0.572 [0.540, 0.604] | 0.069 [0.052, 0.089] | 0.390 [0.342, 0.440] | 0.711 [0.656, 0.768] | 0.148 [0.108, 0.193] |
| home and excursion | 0.853 [0.767, 0.935] | 0.662 [0.634, 0.690] | 0.059 [0.045, 0.073] | 0.479 [0.436, 0.523] | 0.655 [0.614, 0.697] | 0.075 [0.051, 0.120] |
| tool | 0.812 [0.729, 0.886] | 0.669 [0.641, 0.697] | 0.042 [0.030, 0.056] | 0.470 [0.421, 0.524] | 0.726 [0.674, 0.774] | 0.116 [0.085, 0.156] |
| tool, deployable (tagged areas) | 2.164 [1.954, 2.387] | 0.502 [0.465, 0.541] | 0.247 [0.222, 0.274] | 0.211 [0.179, 0.245] | 0.411 [0.368, 0.454] | 0.284 [0.252, 0.319] |
| tool, deployable (confidently tagged areas) | 2.145 [1.938, 2.358] | 0.503 [0.466, 0.541] | 0.248 [0.221, 0.276] | 0.218 [0.182, 0.251] | 0.411 [0.361, 0.455] | 0.261 [0.231, 0.294] |


### PFR: 548 proofs, 4606 moves, 1068 switches

| model | log loss | switch AUROC | switch ECE | dest. top-1 | dest. top-3 | dest. ECE |
|---|---|---|---|---|---|---|
| most frequent area | 3.336 [3.254, 3.426] | 0.508 [0.480, 0.532] | 0.711 [0.691, 0.731] | 0.309 [0.274, 0.345] | 0.390 [0.359, 0.423] | 0.187 [0.152, 0.224] |
| current area only | 1.265 [1.163, 1.369] | 0.493 [0.476, 0.511] | 0.123 [0.103, 0.143] | 0.093 [0.066, 0.120] | 0.398 [0.368, 0.433] | 0.101 [0.073, 0.128] |
| first-order chain | 1.200 [1.102, 1.300] | 0.460 [0.437, 0.482] | 0.111 [0.095, 0.128] | 0.308 [0.276, 0.343] | 0.622 [0.577, 0.665] | 0.128 [0.116, 0.162] |
| first-order chain fitted in the project | 0.891 [0.835, 0.946] | 0.528 [0.499, 0.556] | 0.036 [0.018, 0.056] | 0.553 [0.511, 0.600] | 0.846 [0.819, 0.871] | 0.082 [0.054, 0.120] |
| home and excursion | 1.017 [0.932, 1.097] | 0.620 [0.596, 0.643] | 0.089 [0.078, 0.102] | 0.542 [0.504, 0.582] | 0.739 [0.706, 0.770] | 0.091 [0.060, 0.124] |
| tool | 0.885 [0.819, 0.948] | 0.635 [0.609, 0.659] | 0.065 [0.053, 0.079] | 0.524 [0.489, 0.561] | 0.818 [0.788, 0.848] | 0.048 [0.035, 0.082] |
| tool, deployable (tagged areas) | 2.069 [1.944, 2.188] | 0.512 [0.486, 0.539] | 0.240 [0.218, 0.263] | 0.239 [0.210, 0.269] | 0.473 [0.439, 0.506] | 0.271 [0.240, 0.298] |
| tool, deployable (confidently tagged areas) | 2.050 [1.930, 2.175] | 0.510 [0.484, 0.537] | 0.229 [0.207, 0.250] | 0.218 [0.187, 0.247] | 0.465 [0.433, 0.496] | 0.258 [0.229, 0.288] |


### Navier-Stokes (AI-written): 987 proofs, 4467 moves, 471 switches

| model | log loss | switch AUROC | switch ECE | dest. top-1 | dest. top-3 | dest. ECE |
|---|---|---|---|---|---|---|
| most frequent area | 2.605 [2.557, 2.672] | 0.572 [0.540, 0.603] | 0.806 [0.793, 0.820] | 0.170 [0.132, 0.211] | 0.620 [0.575, 0.665] | 0.042 [0.004, 0.084] |
| current area only | 0.577 [0.518, 0.646] | 0.505 [0.494, 0.516] | 0.003 [0.000, 0.018] | 0.586 [0.540, 0.631] | 0.764 [0.718, 0.807] | 0.403 [0.359, 0.448] |
| first-order chain | 0.575 [0.527, 0.632] | 0.419 [0.390, 0.451] | 0.081 [0.067, 0.096] | 0.565 [0.516, 0.616] | 0.783 [0.738, 0.826] | 0.273 [0.227, 0.323] |
| first-order chain fitted in the project | 0.522 [0.472, 0.582] | 0.665 [0.639, 0.691] | 0.049 [0.038, 0.061] | 0.541 [0.500, 0.582] | 0.817 [0.778, 0.857] | 0.138 [0.122, 0.185] |
| home and excursion | 0.463 [0.418, 0.515] | 0.706 [0.680, 0.731] | 0.020 [0.014, 0.030] | 0.662 [0.615, 0.708] | 0.828 [0.791, 0.861] | 0.177 [0.143, 0.221] |
| tool | 0.471 [0.427, 0.524] | 0.739 [0.715, 0.763] | 0.043 [0.034, 0.053] | 0.626 [0.578, 0.672] | 0.790 [0.751, 0.828] | 0.057 [0.044, 0.112] |
| tool, deployable (tagged areas) | 1.400 [1.291, 1.536] | 0.539 [0.493, 0.575] | 0.291 [0.273, 0.310] | 0.257 [0.216, 0.298] | 0.425 [0.380, 0.470] | 0.272 [0.234, 0.310] |
| tool, deployable (confidently tagged areas) | 1.409 [1.299, 1.541] | 0.538 [0.491, 0.574] | 0.291 [0.272, 0.309] | 0.285 [0.244, 0.323] | 0.431 [0.388, 0.476] | 0.240 [0.198, 0.281] |


### Euler (AI-written): 462 proofs, 2176 moves, 335 switches

| model | log loss | switch AUROC | switch ECE | dest. top-1 | dest. top-3 | dest. ECE |
|---|---|---|---|---|---|---|
| most frequent area | 3.086 [2.924, 3.260] | 0.578 [0.537, 0.614] | 0.773 [0.749, 0.796] | 0.191 [0.143, 0.242] | 0.588 [0.534, 0.648] | 0.065 [0.016, 0.115] |
| current area only | 0.865 [0.739, 0.994] | 0.476 [0.452, 0.498] | 0.045 [0.022, 0.070] | 0.445 [0.391, 0.507] | 0.612 [0.564, 0.663] | 0.261 [0.206, 0.325] |
| first-order chain | 0.847 [0.741, 0.953] | 0.515 [0.473, 0.558] | 0.073 [0.048, 0.096] | 0.412 [0.350, 0.476] | 0.660 [0.595, 0.719] | 0.114 [0.084, 0.181] |
| first-order chain fitted in the project | 0.731 [0.640, 0.824] | 0.655 [0.618, 0.692] | 0.074 [0.051, 0.096] | 0.496 [0.428, 0.560] | 0.875 [0.834, 0.913] | 0.207 [0.154, 0.274] |
| home and excursion | 0.699 [0.609, 0.797] | 0.658 [0.615, 0.696] | 0.042 [0.024, 0.061] | 0.534 [0.470, 0.599] | 0.675 [0.617, 0.728] | 0.173 [0.135, 0.215] |
| tool | 0.686 [0.600, 0.782] | 0.708 [0.669, 0.745] | 0.032 [0.019, 0.049] | 0.496 [0.442, 0.549] | 0.725 [0.675, 0.775] | 0.118 [0.083, 0.168] |
| tool, deployable (tagged areas) | 2.224 [1.981, 2.475] | 0.547 [0.501, 0.588] | 0.209 [0.186, 0.242] | 0.173 [0.131, 0.221] | 0.301 [0.244, 0.359] | 0.309 [0.254, 0.356] |
| tool, deployable (confidently tagged areas) | 2.225 [1.982, 2.477] | 0.538 [0.494, 0.580] | 0.204 [0.183, 0.236] | 0.185 [0.140, 0.235] | 0.307 [0.250, 0.366] | 0.287 [0.237, 0.336] |


## 3. Detour or lasting move, right after a switch (Mathlib, held out)

7278 switches, 4317 detours (the proof comes back to the area it left). Logistic regressions with five-fold file splits; the label is censored by the end of the proof, as in the paper's detour share.

| model | AUROC | ECE | Brier | base rate |
|---|---|---|---|---|
| time in the area before leaving | 0.534 [0.521, 0.546] | 0.008 [0.002, 0.019] | 0.240 [0.239, 0.243] | 0.593 [0.582, 0.604] |
| leaving the first area | 0.545 [0.533, 0.558] | 0.000 [0.001, 0.014] | 0.239 [0.237, 0.241] | 0.593 [0.582, 0.604] |
| leaving the first area minus time in the area before leaving | 0.011 [-0.004, 0.026] | -0.007 [-0.014, 0.006] | -0.001 [-0.003, -0.000] | 0.000 [0.000, 0.000] |
| home-and-excursion posterior | 0.552 [0.538, 0.565] | 0.002 [0.002, 0.016] | 0.239 [0.237, 0.242] | 0.593 [0.582, 0.604] |
| home-and-excursion posterior minus time in the area before leaving | 0.018 [0.004, 0.032] | -0.005 [-0.012, 0.007] | -0.001 [-0.002, -0.000] | 0.000 [0.000, 0.000] |
| all features | 0.622 [0.609, 0.636] | 0.011 [0.007, 0.023] | 0.231 [0.228, 0.234] | 0.593 [0.582, 0.604] |
| all features minus time in the area before leaving | 0.088 [0.074, 0.104] | 0.004 [-0.007, 0.017] | -0.010 [-0.012, -0.007] | 0.000 [0.000, 0.000] |


## 4. Stall detection on search trees

1989 expanded non-root nodes of 75 solved miniF2F problems (mac_overnight/minif2f/area_l0.3, mac_overnight/minif2f/lm, mac_overnight/minif2f/random_l0.3, mac_overnight_b64/minif2f/area_l0.3, mac_overnight_b64/minif2f/classifier_l0.3, mac_overnight_b64/minif2f/lm, mac_overnight_b64/minif2f/random_l0.3); 783 stalled (no proof found below). Nodes of unsolved problems (15451) are left out, since every node there is stalled. Five folds by problem.

| model | AUROC | ECE | Brier | base rate |
|---|---|---|---|---|
| depth only | 0.610 [0.507, 0.692] | 0.027 [0.021, 0.105] | 0.225 [0.200, 0.245] | 0.394 [0.284, 0.483] |
| depth only minus goal shape | 0.002 [-0.053, 0.060] | -0.041 [-0.078, 0.008] | -0.005 [-0.017, 0.008] | 0.000 [0.000, 0.000] |
| search score | 0.712 [0.610, 0.787] | 0.043 [0.035, 0.104] | 0.209 [0.179, 0.235] | 0.394 [0.284, 0.483] |
| search score minus goal shape | 0.104 [0.024, 0.193] | -0.026 [-0.078, 0.029] | -0.020 [-0.044, 0.002] | 0.000 [0.000, 0.000] |
| goal shape | 0.608 [0.488, 0.704] | 0.068 [0.044, 0.140] | 0.229 [0.201, 0.255] | 0.394 [0.284, 0.483] |
| goal shape and area readouts | 0.542 [0.428, 0.648] | 0.094 [0.065, 0.184] | 0.254 [0.215, 0.289] | 0.394 [0.284, 0.483] |
| goal shape and area readouts minus goal shape | -0.066 [-0.117, -0.010] | 0.026 [-0.024, 0.097] | 0.024 [0.007, 0.045] | 0.000 [0.000, 0.000] |
| search score and goal shape | 0.702 [0.591, 0.786] | 0.051 [0.040, 0.110] | 0.211 [0.180, 0.238] | 0.394 [0.284, 0.483] |
| search score and goal shape minus goal shape | 0.094 [0.029, 0.158] | -0.017 [-0.071, 0.037] | -0.019 [-0.040, 0.003] | 0.000 [0.000, 0.000] |
| search score, goal shape and area readouts | 0.651 [0.537, 0.748] | 0.079 [0.057, 0.158] | 0.231 [0.192, 0.265] | 0.394 [0.284, 0.483] |
| search score, goal shape and area readouts minus goal shape | 0.043 [-0.036, 0.121] | 0.010 [-0.046, 0.082] | 0.001 [-0.025, 0.029] | 0.000 [0.000, 0.000] |


## 5. Lemmas at the first step after a switch

1801 steps right after a switch, in folds 1 to 4, with at least one cited premise in the retrieval corpus (2366 cited premises). Recall@k: the share of a step's cited premises among the k premises ranked highest, averaged over steps. Bonus weights tuned on fold 0: {'BM25 + area B bonus (true B)': 0.1, 'BM25 + bridge bonus (true B)': 0.2, 'BM25 + bridge bonus (predicted B)': 0.2}.

| model | recall@1 | recall@10 | recall@50 | recall@100 |
|---|---|---|---|---|
| popularity | 0.004 [0.002, 0.007] | 0.041 [0.032, 0.050] | 0.134 [0.119, 0.151] | 0.197 [0.178, 0.218] |
| popularity minus BM25 | -0.054 [-0.066, -0.043] | -0.142 [-0.165, -0.122] | -0.154 [-0.184, -0.122] | -0.129 [-0.165, -0.092] |
| area B lemmas (true B) | 0.018 [0.013, 0.025] | 0.086 [0.073, 0.100] | 0.189 [0.172, 0.208] | 0.262 [0.241, 0.284] |
| area B lemmas (true B) minus BM25 | -0.041 [-0.054, -0.028] | -0.098 [-0.121, -0.073] | -0.099 [-0.131, -0.066] | -0.065 [-0.100, -0.026] |
| area B lemmas (true B) minus popularity | 0.014 [0.008, 0.021] | 0.045 [0.032, 0.058] | 0.055 [0.038, 0.073] | 0.064 [0.044, 0.083] |
| bridge lemmas (true B) | 0.020 [0.014, 0.028] | 0.072 [0.061, 0.086] | 0.184 [0.165, 0.204] | 0.245 [0.226, 0.267] |
| bridge lemmas (true B) minus BM25 | -0.038 [-0.051, -0.026] | -0.111 [-0.134, -0.088] | -0.104 [-0.137, -0.072] | -0.081 [-0.115, -0.045] |
| bridge lemmas (true B) minus popularity | 0.016 [0.009, 0.024] | 0.032 [0.019, 0.044] | 0.050 [0.032, 0.067] | 0.048 [0.027, 0.068] |
| bridge lemmas (predicted B) | 0.015 [0.009, 0.020] | 0.060 [0.050, 0.070] | 0.142 [0.126, 0.159] | 0.197 [0.179, 0.217] |
| bridge lemmas (predicted B) minus BM25 | -0.044 [-0.057, -0.032] | -0.123 [-0.146, -0.100] | -0.146 [-0.175, -0.114] | -0.129 [-0.163, -0.096] |
| bridge lemmas (predicted B) minus popularity | 0.010 [0.004, 0.017] | 0.019 [0.007, 0.031] | 0.008 [-0.009, 0.026] | -0.000 [-0.021, 0.020] |
| BM25 | 0.059 [0.048, 0.070] | 0.183 [0.164, 0.202] | 0.288 [0.266, 0.310] | 0.326 [0.303, 0.350] |
| BM25 minus popularity | 0.054 [0.043, 0.066] | 0.142 [0.122, 0.165] | 0.154 [0.122, 0.184] | 0.129 [0.092, 0.165] |
| BM25 + area B bonus (true B) | 0.058 [0.048, 0.069] | 0.188 [0.169, 0.208] | 0.305 [0.281, 0.328] | 0.354 [0.330, 0.377] |
| BM25 + area B bonus (true B) minus BM25 | -0.000 [-0.003, 0.002] | 0.004 [-0.001, 0.010] | 0.017 [0.009, 0.025] | 0.027 [0.020, 0.035] |
| BM25 + area B bonus (true B) minus popularity | 0.054 [0.044, 0.065] | 0.147 [0.126, 0.170] | 0.171 [0.138, 0.202] | 0.156 [0.118, 0.193] |
| BM25 + bridge bonus (true B) | 0.061 [0.050, 0.071] | 0.196 [0.176, 0.216] | 0.320 [0.297, 0.343] | 0.380 [0.356, 0.403] |
| BM25 + bridge bonus (true B) minus BM25 | 0.002 [-0.003, 0.006] | 0.012 [0.004, 0.021] | 0.032 [0.021, 0.044] | 0.054 [0.042, 0.065] |
| BM25 + bridge bonus (true B) minus popularity | 0.056 [0.046, 0.068] | 0.155 [0.133, 0.178] | 0.186 [0.154, 0.217] | 0.183 [0.145, 0.219] |
| BM25 + bridge bonus (predicted B) | 0.060 [0.050, 0.071] | 0.190 [0.171, 0.210] | 0.315 [0.290, 0.338] | 0.377 [0.351, 0.402] |
| BM25 + bridge bonus (predicted B) minus BM25 | 0.002 [-0.003, 0.006] | 0.006 [-0.002, 0.015] | 0.026 [0.016, 0.038] | 0.051 [0.038, 0.063] |
| BM25 + bridge bonus (predicted B) minus popularity | 0.056 [0.046, 0.067] | 0.149 [0.127, 0.171] | 0.181 [0.148, 0.212] | 0.180 [0.142, 0.216] |


Only premises that are not infrastructure (casts, coercions, algebra maps, basic identities, glue folders), on the 1314 steps that cite one:

| model | recall@1 | recall@10 | recall@50 | recall@100 |
|---|---|---|---|---|
| popularity | 0.000 [0.000, 0.000] | 0.019 [0.012, 0.028] | 0.068 [0.054, 0.084] | 0.100 [0.082, 0.121] |
| popularity minus BM25 | -0.080 [-0.095, -0.066] | -0.225 [-0.252, -0.199] | -0.309 [-0.344, -0.275] | -0.325 [-0.362, -0.284] |
| area B lemmas (true B) | 0.021 [0.014, 0.030] | 0.074 [0.061, 0.089] | 0.140 [0.122, 0.160] | 0.189 [0.168, 0.210] |
| area B lemmas (true B) minus BM25 | -0.059 [-0.077, -0.042] | -0.170 [-0.201, -0.138] | -0.237 [-0.273, -0.198] | -0.236 [-0.276, -0.196] |
| bridge lemmas (true B) | 0.025 [0.016, 0.035] | 0.070 [0.057, 0.084] | 0.156 [0.137, 0.176] | 0.197 [0.175, 0.220] |
| bridge lemmas (true B) minus BM25 | -0.055 [-0.073, -0.039] | -0.173 [-0.204, -0.144] | -0.221 [-0.260, -0.182] | -0.228 [-0.270, -0.187] |
| bridge lemmas (predicted B) | 0.019 [0.012, 0.027] | 0.054 [0.042, 0.068] | 0.115 [0.097, 0.134] | 0.150 [0.131, 0.172] |
| bridge lemmas (predicted B) minus BM25 | -0.061 [-0.079, -0.045] | -0.189 [-0.217, -0.160] | -0.263 [-0.299, -0.227] | -0.275 [-0.312, -0.237] |
| BM25 | 0.080 [0.066, 0.095] | 0.243 [0.218, 0.267] | 0.377 [0.349, 0.406] | 0.425 [0.397, 0.453] |
| BM25 + area B bonus (true B) | 0.079 [0.065, 0.094] | 0.247 [0.223, 0.273] | 0.396 [0.367, 0.425] | 0.455 [0.427, 0.485] |
| BM25 + area B bonus (true B) minus BM25 | -0.001 [-0.004, 0.003] | 0.004 [-0.003, 0.012] | 0.018 [0.008, 0.029] | 0.030 [0.021, 0.040] |
| BM25 + bridge bonus (true B) | 0.082 [0.067, 0.096] | 0.255 [0.230, 0.281] | 0.412 [0.384, 0.439] | 0.481 [0.452, 0.508] |
| BM25 + bridge bonus (true B) minus BM25 | 0.002 [-0.005, 0.007] | 0.012 [0.000, 0.024] | 0.034 [0.019, 0.050] | 0.056 [0.042, 0.072] |
| BM25 + bridge bonus (predicted B) | 0.081 [0.066, 0.096] | 0.247 [0.223, 0.273] | 0.405 [0.377, 0.433] | 0.476 [0.447, 0.504] |
| BM25 + bridge bonus (predicted B) minus BM25 | 0.001 [-0.005, 0.007] | 0.004 [-0.006, 0.016] | 0.027 [0.012, 0.043] | 0.051 [0.037, 0.067] |


## Reading

* Next area: the tool puts the true destination of a switch in its top three 87.2% of the time, against 59.7% for a first-order chain and 78.8% for the home-and-excursion model alone; deployable (areas tagged without judges) 50.0%.
* Switch AUROC 0.807 (chain 0.664); switch ECE 0.012, destination ECE 0.056.
* Detour or lasting move: AUROC 0.622 with all features, 0.534 from time in the area alone.
* Stalls: AUROC depth only 0.610, search score 0.712, goal shape 0.608, goal shape and area readouts 0.542, search score and goal shape 0.702, search score, goal shape and area readouts 0.651.
* Lemmas, recall@10: popularity 0.041, area B lemmas (true B) 0.086, bridge lemmas (true B) 0.072, bridge lemmas (predicted B) 0.060, BM25 0.183, BM25 + area B bonus (true B) 0.188, BM25 + bridge bonus (true B) 0.196, BM25 + bridge bonus (predicted B) 0.190.
