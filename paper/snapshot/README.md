# Frozen paper inputs

`markov-lean paper` writes the paper's `\res...` numbers (`results_macros.tex`), the table bodies
(`table_*.tex`) and the model figures into `paper/figures/`, which is not committed. This folder is
a committed copy of those outputs, so that `make -C paper` in a fresh clone, and the paper-build
workflow, print the same numbers as the authors' build instead of red dashes and synthetic previews.

`paper/results.tex` and `paper/macros.tex` read a file here only when `paper/figures/` has no
generated file of that name, so a local `markov-lean paper` run still wins.

Regenerate it after a result changes, and check it, with `scripts/paper_snapshot.sh` (its header
lists the inputs). `SOURCES.txt` records the `mac-results` commit and the checksums of the inputs
that are not in the repo. Do not edit the files by hand.
