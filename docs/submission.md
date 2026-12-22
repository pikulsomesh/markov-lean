# ICML 2027 submission checklist

Dates (anywhere on Earth unless the call says otherwise):

| when | what |
|---|---|
| **Dec 31, 2026** | OpenReview profile for every author (needed to be added to the submission) |
| **Jan 14, 2027** | abstract registration; the author list freezes here |
| **Jan 22, 2027** | full paper (PDF) and supplementary material |

The ICML rules this draft follows are in `paper/README.md`. Check the 2027 call for papers itself for anything that changes.

## The scripts

| command | what it checks | exit |
|---|---|---|
| `python scripts/submission_check.py --pdf paper/main.pdf` | **page limit**: main body (pages before the first Impact / AI Disclosure / Acknowledgements / References heading, from the PDF text) at most 8; **anonymity**: plain `\usepackage{icml2027}`, `icml2027.sty` present, no author name, user name, e-mail, local home path, GitHub owner/repo URL or repo name in text that prints (sources minus comments, PDF text, PDF Author field), author names only inside `\icmlauthor` and friends; **TODO notes** that print (file:line), `\tbd` dashes, synthetic previews in use, **acknowledgements** (FAIL); **Impact Statement** and **AI Disclosure Statement** present, unnumbered, before the references; **abstract** one paragraph of 4 to 6 sentences; `\includegraphics` widths `\columnwidth`/`\textwidth` (WARN); **fonts**: no Type 3 (`pdffonts`); **refs.bib** proper nouns brace-protected (WARN). Without `--pdf`, only the source checks run. `--format md` writes markdown. | 1 on any FAIL |
| `python scripts/numbers_audit.py --results <folder> --out <file>` | every number typed by hand in `paper/sections/*.tex` (not via `results.tex` macros), with file:line and context; each decimal and percentage looked up in the result files (JSON/CSV/MD/TeX) and `configs/`, preferring the file a nearby `% ... results/...` comment names. Lists numbers with no source, weak matches, and numbers not found where their comment says. Heuristic: a match means it *could* come from there. | 0 |
| `bash scripts/anon_export.sh` (or `python scripts/anon_export.py`) | builds `dist/code-anon.zip` from `git archive HEAD` (add `--results-ref archive/mac-results` to take that ref's `results/` too, read only): drops `paper/main.pdf`, `MAC_*.md`, patches, the export tooling and writing-process material (see `DROP_PREFIX` in the script); gives internal working paths and modules neutral names (`RENAMES`, with every reference rewritten) and rewrites internal working wording (`NEUTRAL_TEXT`); scrubs the author's names and accounts (a built-in list plus `ANON_STRINGS`, never read from `main.tex`), repo URLs, the named author block, home folders (to `~/` or repo-relative) and `/mnt/project-files` paths, batch ids, `"commit"` hashes, `commit <sha>` / `PR <n>` references, claude.ai links and time-zone offsets; then checks every file (text, `.gz`, parquet strings, binaries) against the anonymity audit's patterns (including internal working names, in text and in file names) and refuses to write the zip on any finding, a symlink, a changed `data/repro` checksum, or a missing input of `scripts/rebuild.py` or the reproduce workflow. `KEEP=1` keeps the tree; `--check-only DIR` checks a tree. | 1 if anything is left |
| `.github/workflows/paper-build.yml` | on PRs touching `paper/**` (and by hand): builds the PDF on `ubuntu-latest`, runs the check and the numbers audit into the job summary, uploads the PDF as an artifact. Never commits the PDF. Stays green on FAIL unless run by hand with `strict` ticked. | |

`python scripts/submission_check.py --print-identity` shows the identifying strings the paper check uses: the author names in `main.tex` and the owner and repo of the repo's `github.com/<owner>/<repo>` URLs. The export uses its own explicit list (`DEFAULT_STRINGS` in `scripts/anon_export.py` plus `ANON_STRINGS`).

## Submission build vs arXiv vs camera-ready

| | `main.tex` | authors | notice | acknowledgements |
|---|---|---|---|---|
| submission | `\usepackage{icml2027}` | "Anonymous Authors" | under review | leave out |
| arXiv | `\usepackage[preprint]{icml2027}` | real names | no venue notice | optional |
| camera-ready | `\usepackage[accepted]{icml2027}` | real names | "Proceedings of ..." | add, before the statements; 9 pages |

Switch back to the plain option before building the PDF you upload to OpenReview; the check FAILs on `[preprint]` or `[accepted]`. Read the ICML 2027 policy on preprints before posting to arXiv during review.

## Before uploading (by hand)

- [ ] `make -C paper` on a fresh checkout, then `python scripts/submission_check.py --pdf paper/main.pdf` with no FAIL; read every WARN.
- [ ] Real results everywhere: run `markov-lean paper`, delete `paper/figures/preview/`, rebuild, and make sure no red text is left (TODOs, `--` dashes, "synthetic preview").
- [ ] Every number in `numbers_audit.md` under "No source found" and "Weak matches" checked by hand or turned into a results macro.
- [ ] Read the PDF once end to end: figures legible at print size, captions under figures, no overfull lines into the margin, references complete.
- [ ] Self-citations in the third person; no "our previous work [X]" that names the authors.
- [ ] No link to the public GitHub repo, a personal site, a Zenodo or Hugging Face page under the author's name, or a public **commit hash** (the appendix asks for one: a hash of a public repo can be searched). Point to "the supplementary material" or an anonymous.4open.science link instead.
- [ ] Supplementary zip from `scripts/anon_export.sh` (`dist/code-anon.zip`): open it and read its README and REPRODUCE.md. Check that data files inside are anonymous too (the script greps them, but only for the strings it knows).
- [ ] AI Disclosure Statement and Impact Statement reworded by the author and accurate.
- [ ] OpenReview: every author has a profile with current affiliations and conflicts; title and abstract on OpenReview match the PDF.
- [ ] After acceptance: `[accepted]`, real author block, acknowledgements, correspondence e-mail, the public repo link.
