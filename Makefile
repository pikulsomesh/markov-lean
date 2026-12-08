# Release and reproduction shortcuts. Nothing here uploads anything or calls an API.
#   make release            write release/ from the pilot run (RUN=results/pilot3)
#   make release-check      check release/ is complete, consistent and free of keys and local paths
#   make reproduce          scripts/reproduce.sh with cached judge labels (see REPRODUCE.md)
#   make reproduce-plan     print every stage and command without running anything
#   make rebuild            rebuild every analysis number and figure from the saved labels in data/repro/
#                           into rebuild/, then check them against the paper (scripts/rebuild.py; no API calls)
#   make rebuild-fast       the same with fewer bootstrap draws (about 15 min; what CI runs)
#   make check-numbers      check an existing rebuild/ against repro/expected.json

PY ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
RUN ?= results/pilot3
RELEASE ?= release

.PHONY: release release-check reproduce reproduce-plan paper-assets rebuild rebuild-fast check-numbers

release:
	$(PY) -m markov_lean.cli export-dataset --run $(RUN) --out $(RELEASE) --force

release-check:
	$(PY) -m markov_lean.cli check-release $(RELEASE)

paper-assets:
	$(PY) scripts/paper_assets.py --pilot $(RUN)

reproduce:
	PY=$(PY) bash scripts/reproduce.sh --pilot $(RUN) --release $(RELEASE)

reproduce-plan:
	PY=$(PY) bash scripts/reproduce.sh --dry-run --pilot $(RUN) --release $(RELEASE)

LEANDOJO ?=
REBUILD ?= rebuild

rebuild:
	$(PY) scripts/rebuild.py --out $(REBUILD) $(if $(LEANDOJO),--leandojo $(LEANDOJO))

rebuild-fast:
	$(PY) scripts/rebuild.py --fast --out $(REBUILD) $(if $(LEANDOJO),--leandojo $(LEANDOJO))

check-numbers:
	$(PY) scripts/check_numbers.py --rebuilt $(REBUILD) --out $(REBUILD)/CHECK.md
