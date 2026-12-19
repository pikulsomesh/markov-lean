# Where switches arrive, against base rates

Free, no API call. Command: `python -m markov_lean.arrival_baseline --out results/rebuild/arrival_baseline`. Run time 20 s; 1000 paired bootstrap resamples of proofs. Lift: arrival share over step share. Merged: MSC codes {26, 28, 54} and {12, 13, 16} merged in both labellings.

| reference | other | proofs | core areas | arrival rank | lift rank | arrival vs step share (ref) | arrival vs step share (other) | arrival rank, codes merged |
|---|---|---|---|---|---|---|---|---|
| Haiku, whole proof | Haiku, goal only | 8,184 | 22 | 0.87 [0.82, 0.88] | 0.63 [0.53, 0.68] | 0.84 [0.82, 0.88] | 0.84 [0.80, 0.87] | 0.86 [0.82, 0.88] |
| Haiku, whole proof | Sonnet, whole proof | 8,191 | 22 | 0.94 [0.91, 0.96] | 0.91 [0.85, 0.93] | 0.84 [0.82, 0.88] | 0.81 [0.75, 0.84] | 0.96 [0.93, 0.97] |
| consensus (whole proof) | Haiku, goal only | 7,571 | 22 | 0.80 [0.74, 0.83] | 0.66 [0.54, 0.71] | 0.70 [0.64, 0.74] | 0.81 [0.77, 0.84] | 0.82 [0.76, 0.85] |

Top five areas by lift and by arrival share (reference labelling, first row): {"lift": [["40", 2.2313212359190437, 0.02113469424541481], ["26", 1.4965669957680339, 0.1374431075661304], ["03", 1.4702802565214335, 0.1633995764048488], ["06", 1.3929232201802253, 0.041999008607092964], ["30", 1.307723449845202, 0.02455950610607904]], "arrival": [["03", 0.1633995764048488, 1.4702802565214335], ["26", 0.1374431075661304, 1.4965669957680339], ["28", 0.0940921995403542, 0.9031562540650531], ["54", 0.0940921995403542, 1.2143268946780377], ["11", 0.0816547248884683, 1.0134541249358697]]}
