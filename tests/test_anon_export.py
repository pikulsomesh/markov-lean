"""scripts/anon_export.py on small made-up trees and git repos (no network, made-up identity)."""

from __future__ import annotations

import hashlib
import importlib.util
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("anon_export", ROOT / "scripts" / "anon_export.py")
ae = importlib.util.module_from_spec(_spec)
sys.modules["anon_export"] = ae
_spec.loader.exec_module(ae)

# a made-up author: full name, Mac user name (one word), GitHub owner
FULL, USER, OWNER = "Augusta Byronson", "augustabyronson", "gusowner"
NEEDLES = ae.identity([FULL, USER, OWNER], env={})
SHA = "0123456789abcdef0123456789abcdef01234567"


def scrub(text, path="notes.md"):
    return ae.Scrubber(NEEDLES).scrub(text, path)[0]


def fails(findings):
    return [f for f in findings if f.level == "FAIL"]


# ---- identity -------------------------------------------------------------------------------

def test_identity_adds_name_parts_and_env():
    n = ae.identity([FULL, USER], env={"ANON_STRINGS": "Extra Person, xowner", "ANON_EXTRA": "zz-team"})
    low = {x.lower() for x in n}
    assert {"augusta byronson", "augusta", "byronson", USER, "extra person", "extra", "person", "xowner",
            "zz-team"} <= low
    assert n == sorted(n, key=lambda s: (-len(s), s.lower()))      # longest first


def test_default_identity_covers_every_needle_class(monkeypatch):
    monkeypatch.delenv("ANON_STRINGS", raising=False)
    monkeypatch.delenv("ANON_EXTRA", raising=False)
    n = ae.identity()
    full = [x for x in n if " " in x]
    assert full, "a full name"
    first, last = full[0].split()[0], full[0].split()[-1]
    assert first in n and last in n, "first name and surname"
    assert (first + last).lower() in n, "the one-word Mac user name"
    assert any(x.islower() and x.isalnum() and x != (first + last).lower() and len(x) > 6 for x in n), "owner"
    # nothing comes from paper/main.tex: an anonymised author block cannot empty the list
    assert ae.identity(env={}) == ae.identity(env={})


# ---- scrub ----------------------------------------------------------------------------------

def test_name_needles_scrubbed():
    t = scrub(f"approved by Augusta as written; {FULL.upper()} and augusta\nbyronson; @misc{{byronson2026x,}}; "
              f"user {USER}; https://github.com/{OWNER}/markov-lean.git and https://{OWNER}.github.io/markov-lean/; "
              f"{OWNER}/markov-lean; github.com/{OWNER}")
    assert not any(x.lower() in t.lower() for x in NEEDLES), t
    assert "Anonymous Author" in t and "anonymous2026x" in t and ae.PLACE_URL in t
    assert "markov-lean" in t                                       # the package name stays
    assert not fails(ae.Checker(NEEDLES).check_text("notes.md", t))


def test_tex_author_block_rewritten_only_in_tex():
    tex = ("\\icmlauthor{" + FULL + "}{ind}\n\\icmlaffiliation{ind}{Independent researcher}\n"
           "\\icmlcorrespondingauthor{" + FULL + "}{e-mail}\n\\author{" + FULL + "\\\\Independent researcher}\n"
           "\\ifanonymous\\author{Anonymous Authors}\\fi\n")
    t = scrub(tex, "paper/main.tex")
    assert "\\icmlauthor{Anonymous Author}{ind}" in t
    assert "\\icmlaffiliation{ind}{Anonymous Institution}" in t
    assert "\\icmlcorrespondingauthor{Anonymous Author}{e-mail}" in t
    assert "\\author{Anonymous Author\\\\Anonymous Institution}" in t
    assert not fails(ae.Checker(NEEDLES).check_text("paper/main.tex", t))
    # a made-up author in a test fixture (not .tex) is left alone
    assert scrub("\\icmlauthor{Ada Lovelace}{x}", "tests/test_x.py") == "\\icmlauthor{Ada Lovelace}{x}"


@pytest.mark.parametrize("before,after", [
    (f"--model-path /Users/{USER}/models/m.gguf", "--model-path ~/models/m.gguf"),
    (f"--config /Users/{USER}/markov-lean/configs/judge.yaml", "--config configs/judge.yaml"),
    (f"cd /Users/{USER}/markov-lean && make", "cd . && make"),
    ("state in /home/gus/markov-lean/results/q/state.json", "state in results/q/state.json"),
    ("/home/gus/.elan/toolchains", "~/.elan/toolchains"),
    ("/root/repl", "~/repl"),
    ("C:\\Users\\gus\\proj", "~\\proj"),
    ("Inputs: `/mnt/project-files/data/pilot3/a.parquet`", "Inputs: `data/pilot3/a.parquet`"),
    ("All paths under `/mnt/project-files`.", "All paths under `<data-dir>`."),
    # made-up users, the EC2 user and placeholders stay
    ("/Users/someone/x and /home/ubuntu/repl", "/Users/someone/x and /home/ubuntu/repl"),
    ("a local path (`/Users/...`, `/home/<user>`)", "a local path (`/Users/...`, `/home/<user>`)"),
    ('re.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+")', 're.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+")'),
])
def test_home_and_workspace_paths_scrubbed(before, after):
    assert scrub(before) == after


def test_batch_id_redacted():
    t = scrub('{"batch_ids": ["msgbatch_01AbCdEfGhIjKlMnOp", "msgbatch_0123456789xyz"]}', "x.json")
    assert t == '{"batch_ids": ["<redacted>", "<redacted>"]}'


def test_commit_field_redacted():
    t = scrub(f'{{"argv": [], "commit": "{SHA}", "x": 1}}\n{{"commit":"{SHA[:7]}"}}', "runs.jsonl")
    assert SHA not in t and SHA[:7] not in t
    assert t.count('"anonymous"') == 2


def test_pr_commit_claude_and_coauthor_references_stripped():
    t = scrub("% matches the code at commit 0dfe7e8 (main after PR 71);\n"
              "# Saved model (after PR #13), used\n"
              "rho_wp (`confound.py`, PR 83) is not on main (PR 83); see pull request #7\n"
              "session https://claude.ai/code/session_01ABC and claude.ai/chat/abc-123\n"
              "Co-Authored-By: Someone <x@example.org>\nkeep this\n"
              "Lean: min (a (pr 0 τ) + a' (pr 0 τ))\n"
              "tactic: /-- comes from mathlib PR #36495 -/\n")
    ck = fails(ae.Checker(NEEDLES).check_text("notes.md", t))
    assert not ck, ck
    assert "0dfe7e8" not in t and "#13" not in t and "83" not in t and "#7" not in t
    assert "claude.ai" not in t and "Co-Authored-By" not in t and "keep this" in t
    assert "(pr 0 τ)" in t                                         # Lean code is not a PR number
    assert "mathlib PR #36495" in t                                # nor is another project's PR


def test_tz_offset_to_utc():
    t = scrub('{"started_at": "2026-11-25T18:49:50-06:00", "t": "2026-11-25 18:49:50.123-06:00", '
              '"u": "2026-11-25T18:49:50+00:00"}', "guard.json")
    assert '"2026-11-26T00:49:50+00:00"' in t and '"2026-11-26 00:49:50.123+00:00"' in t
    assert "-06:00" not in t and '"u": "2026-11-25T18:49:50+00:00"' in t


def test_review_material_gets_neutral_names():
    t = scrub("--out results/review3/confound; from .reviewer_checks import f; results/robustness/reviewer/x;\n"
              "branch review2-analyses; \\input{sections/review_checks} \\ref{app:review-checks}\n"
              "The second mock review's main point: x. Both mock reviews asked the same two things of y.\n"
              "(mock reviews D4 and C8) (reviewer bank C3-C5) (review-3 confound analysis) (review 3, check)\n"
              "the review's bins; a reviewer would push; A reviewer can say; the reviewer's own list;\n"
              "Robustness and reviewer checks; App. review checks; results/robustness/{judge,reviewer,case}/\n"
              "| `skills/iclr-paper-writing/` | the writing skill |\nkept line\n"
              "def test_narrow_set_is_the_reviewers_list(): def test_bins_follow_the_review_edges():\n")
    assert "results/checks3/confound" in t and "from .robustness_extra import" in t
    assert "results/robustness/extra/x" in t and "checks2-analyses" in t
    assert "\\input{sections/coherence_appendix}" in t and "\\ref{app:coherence-checks}" in t
    assert "One objection: x." in t and "Two questions apply to y." in t
    assert "(confound analysis)" in t and "(check)" in t and "the original bins" in t
    assert "a reader would push" in t and "the narrow list" in t and "{judge,extra,case}" in t
    assert "skills/" not in t and "kept line" in t
    assert "test_narrow_set_is_the_narrow_list" in t and "test_bins_follow_the_original_edges" in t
    assert not fails(ae.Checker(NEEDLES).check_text("notes.md", t)), t


def test_question_ids_dropped_only_in_their_files():
    text = "## 1. Prevalence (A1, A2, B1, D9)\n## 2. Intervals (C7 of the twelve, D9)\n## 3. Label (twelve-question #5)\n"
    t = scrub(text, "results/robustness/extra/REPORT.md")
    assert t == "## 1. Prevalence\n## 2. Intervals\n## 3. Label\n", t
    assert scrub("switch pairs (A1, F1); (A1, A2)", "results/robustness/move_triggers/REPORT.md") == \
        "switch pairs (A1, F1); (A1, A2)"


# ---- check ----------------------------------------------------------------------------------

def test_checker_allowlists():
    ck = ae.Checker(NEEDLES)
    ok = ("/Users/someone/x anon.email@example.com ada@example.org someone@uni.edu consensus@all3.csv "
          "@Foo.bar teorth.github.io /home/ubuntu/repl /opt/homebrew/bin")
    assert not fails(ck.check_text("tests/test_x.py", ok + ' SECRET = "sk-ant-test-0123456789"'))
    assert not fails(ck.check_text("paper/icml.sty", "\\author{#1} maintainer@ctan.org"))
    bad = ck.check_text("docs/x.md", "mail real.person@gmail.com /Users/alex/x /Volumes/data/x "
                                      "my-mac-mini box.local sk-ant-api03-abcdefghij Co-Authored-By: x")
    rules = {f.rule for f in fails(bad)}
    assert {"email", "home path", "workspace path", "hostname", "secret", "co-author"} <= rules


def test_checker_flags_review_material(tmp_path):
    ck = ae.Checker(NEEDLES)
    for bad in ("as the reviewer asked", "Reviewers: see", "the rebuttal", "after the mock review", "mock-reviews",
                "the Area Chair", "results/review2/x", "review-3 analysis", "app:review-checks",
                "the review's bins", "see skills/iclr-paper-writing", "`skills/x`", "reviewer_checks.py",
                "def test_narrow_set_is_the_reviewers_list", "def test_bins_follow_the_review_edges"):
        assert [f.rule for f in fails(ck.check_text("docs/x.md", bad))] == ["review material"], bad
    ok = ("preview figures; Under double-blind review; peer-reviewed; reviewed and authorized by the authors; "
          "Mathematical Reviews; ~/.agents/skills/x; a pull request for review; the mock Ollama server; review of x")
    assert not fails(ck.check_text("docs/x.md", ok))
    assert not fails(ck.check_text("paper/icml2027.sty", "% the reviewer version"))   # style files
    (tmp_path / "results" / "review2").mkdir(parents=True)
    (tmp_path / "results" / "review2" / "a.md").write_text("clean\n")
    (tmp_path / "skills").mkdir()
    (tmp_path / "skills" / "b.md").write_text("clean\n")
    (tmp_path / "preview_figures.py").write_text("clean\n")
    found = {f.path for f in fails(ae.check_tree(tmp_path, NEEDLES)) if f.rule == "review material"}
    assert found == {"results/review2", "skills"}, found


def test_checker_fails_on_leftover_needle(tmp_path):
    (tmp_path / "a.md").write_text("all clean\n")
    assert not [f for f in fails(ae.check_tree(tmp_path, NEEDLES)) if f.rule != "missing input"]
    (tmp_path / "b.txt").write_text(f"thanks to {FULL.split()[1]}\n")
    (tmp_path / "fig.png").write_bytes(b"\x89PNG\0\0" + USER.encode() + b"\0")
    found = {(f.rule, f.path) for f in fails(ae.check_tree(tmp_path, NEEDLES))}
    assert ("name", "b.txt") in found and ("name", "fig.png") in found


# ---- export (git repos in tmp_path) ---------------------------------------------------------

def git(repo, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args], cwd=repo,
                          check=True, capture_output=True, text=True).stdout.strip()


def make_repo(tmp_path, files: dict[str, str], symlinks: dict[str, str] | None = None, skip=()):
    repo = tmp_path / "repo"
    data = "a,b\n1,2\n"
    base = {
        "pyproject.toml": "[project]\nname = 'markov-lean'\n",
        "src/markov_lean/__init__.py": "",
        "src/markov_lean/stage.py": "",
        "scripts/rebuild.py": (
            "from dataclasses import dataclass, field\n"
            "@dataclass\nclass Stage:\n    name: str\n    module: str\n    args: list\n"
            "    inputs: list = field(default_factory=list)\n"
            "STAGES = [Stage('s', 'markov_lean.stage', ['--labels', '{data}/labels.csv', '--out', '{out}/x',"
            " '--config', 'configs/a.yaml'], ['labels.csv'])]\n"),
        "scripts/check_numbers.py": "",
        "repro/expected.json": "{}",
        "configs/a.yaml": "x: 1\n",
        ".github/workflows/reproduce.yml": "steps:\n  - run: python scripts/rebuild.py --fast\n",
        "data/repro/labels.csv": data,
        "data/repro/SHA256SUMS": f"{hashlib.sha256(data.encode()).hexdigest()}  labels.csv\n",
        "scripts/anon_export.py": f"DEFAULT_STRINGS = ['{FULL}']\n",
        "MAC_NOTES.md": "machine notes\n",
    }
    base.update(files)
    for rel, text in base.items():
        if rel in skip:
            continue
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    for rel, target in (symlinks or {}).items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, repo / rel)
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")
    return repo


def run_export(repo, tmp_path, **kw):
    out = tmp_path / "dist" / "code-anon.zip"
    log = []
    rc = ae.export("HEAD", out, tmp_path / "tree", NEEDLES, repo=repo, log=log.append, **kw)
    return rc, out, "\n".join(log)


def zip_text(out):
    with zipfile.ZipFile(out) as z:
        return {n: z.read(n).decode("utf-8", "replace") for n in z.namelist()}


def test_export_scrubs_and_writes_zip_with_results_ref(tmp_path):
    repo = make_repo(tmp_path, {
        "README.md": f"# Code\nBy {FULL}. git clone https://github.com/{OWNER}/markov-lean\n",
        "results/a/run.log": f"--model-path /Users/{USER}/models/m.gguf\n",
        "results/shared.json": '{"from": "main"}',
    })
    git(repo, "checkout", "-q", "--orphan", "mac-results")
    git(repo, "rm", "-rq", "--cached", ".")
    for p in list(repo.iterdir()):
        if p.name != ".git":
            subprocess.run(["rm", "-rf", str(p)], check=True)
    (repo / "results" / "mac").mkdir(parents=True)
    (repo / "results" / "mac" / "runs.jsonl").write_text(
        f'{{"argv": ["--model-path", "/Users/{USER}/models/m.gguf"], "commit": "{SHA}", '
        '"started_at": "2026-11-25T18:49:50-06:00"}\n')
    (repo / "results" / "mac" / "batches.json").write_text('{"batch_ids": ["msgbatch_01AbCdEfGhIjKlMn"]}')
    (repo / "results" / "shared.json").write_text('{"from": "mac"}')
    (repo / "elsewhere.md").write_text("not under results/\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "snapshot")
    snap = git(repo, "rev-parse", "mac-results")
    git(repo, "checkout", "-q", "main")

    rc, out, log = run_export(repo, tmp_path, results_ref="mac-results")
    assert rc == 0, log
    assert git(repo, "rev-parse", "mac-results") == snap               # the results ref is only read
    files = zip_text(out)
    names = {n.split("/", 1)[1] for n in files}
    assert {"README.md", "results/mac/runs.jsonl", "results/mac/batches.json", "data/repro/labels.csv"} <= names
    assert "elsewhere.md" not in names and "MAC_NOTES.md" not in names and "scripts/anon_export.py" not in names
    assert files["code/results/shared.json"] == '{"from": "main"}'     # main wins where both have a file
    runs = files["code/results/mac/runs.jsonl"]
    assert "~/models/m.gguf" in runs and '"commit": "anonymous"' in runs and "+00:00" in runs
    assert "<redacted>" in files["code/results/mac/batches.json"]
    blob = "\n".join(files.values()).lower()
    assert not [n for n in NEEDLES if n.lower() in blob]
    assert all(n.startswith("code/") for n in files)


def test_export_moves_review_names_and_drops_writing_material(tmp_path):
    repo = make_repo(tmp_path, {
        "src/markov_lean/reviewer_checks.py": "DEFAULT_OUT = 'results/reviewer_checks'\n",
        "src/markov_lean/search.py": "from .reviewer_checks import constant_labels\n",
        "results/review2/coherence/summary.json": '{"ratio": 0.71}',
        "results/robustness/reviewer/REPORT.md": "# Reviewer-bank checks on the existing labels\n## 1. X (A1, B2)\n",
        "repro/expected.json": '{"file": "review2/coherence/summary.json"}',
        "skills/iclr-paper-writing/SKILL.md": "how to answer reviewers\n",
        "docs/draft_mismatches.md": "draft notes\n",
        "README.md": "| `skills/iclr-paper-writing/` | the skill |\n| `src/` | code |\n",
    })
    rc, out, log = run_export(repo, tmp_path)
    assert rc == 0, log
    files = zip_text(out)
    names = {n.split("/", 1)[1] for n in files}
    assert {"src/markov_lean/robustness_extra.py", "results/checks2/coherence/summary.json",
            "results/robustness/extra/REPORT.md"} <= names
    assert not [n for n in names if n.startswith("skills/") or "review" in n or "draft_mismatches" in n], names
    assert files["code/src/markov_lean/search.py"] == "from .robustness_extra import constant_labels\n"
    assert files["code/repro/expected.json"] == '{"file": "checks2/coherence/summary.json"}'
    assert files["code/results/checks2/coherence/summary.json"] == '{"ratio": 0.71}'     # numbers untouched
    assert files["code/results/robustness/extra/REPORT.md"] == \
        "# Further robustness checks on the existing labels\n## 1. X\n"
    assert files["code/README.md"] == "| `src/` | code |\n"
    assert "review" not in "\n".join(files.values()).lower()
    assert not [n for n in names if "__pycache__" in n]          # importing scripts/rebuild.py writes none


def test_symlink_refused(tmp_path):
    repo = make_repo(tmp_path, {}, symlinks={"data/processed": "/mnt/somewhere/else"})
    rc, out, log = run_export(repo, tmp_path)
    assert rc == 1 and not out.exists()
    assert "[symlink] data/processed" in log


def test_missing_reproduce_input_refused(tmp_path):
    repo = make_repo(tmp_path, {}, skip=("configs/a.yaml",))
    rc, out, log = run_export(repo, tmp_path)
    assert rc == 1 and not out.exists() and "[missing input] configs/a.yaml" in log


def test_scrub_that_changes_checksummed_data_refused(tmp_path):
    data = f"path\n/Users/{USER}/x\n"
    repo = make_repo(tmp_path, {
        "data/repro/labels.csv": data,
        "data/repro/SHA256SUMS": f"{hashlib.sha256(data.encode()).hexdigest()}  labels.csv\n"})
    rc, out, log = run_export(repo, tmp_path)
    assert rc == 1 and not out.exists() and "[checksum] data/repro/labels.csv" in log


def test_redacted_batch_id_resums_checksummed_record(tmp_path):
    data = '{"id": "msgbatch_01AbCdEfGhIjKlMn", "n": 2000}\n'
    repo = make_repo(tmp_path, {
        "data/repro/run/state.json": data,
        "data/repro/SHA256SUMS": f"{hashlib.sha256(data.encode()).hexdigest()}  run/state.json\n"})
    rc, out, log = run_export(repo, tmp_path)
    assert rc == 0, log
    files = zip_text(out)
    new = files["code/data/repro/run/state.json"]
    assert new == '{"id": "<redacted>", "n": 2000}\n'
    assert files["code/data/repro/SHA256SUMS"] == f"{hashlib.sha256(new.encode()).hexdigest()}  run/state.json\n"


def test_export_drops_copies_and_tex_comments(tmp_path):
    repo = make_repo(tmp_path, {
        "paper/sections/a.tex": "% DRAFT note\nText 50\\% of it. % trailing\n  % another\nMore.\n",
        "paper/figures/f.png": "not really a png\n",
        "docs/index.html": "<p>site</p>\n",
        "docs/data/numbers.json": "{}",
        "docs/archive/workflows/a.yml": "name: a\n",
        "results/cases/rh/csv/steps_full-001.csv": "a\n",
        "results/cases/euler/csv/steps_full-001.csv": "a\n",
    })
    rc, out, log = run_export(repo, tmp_path)
    assert rc == 0, log
    files = zip_text(out)
    names = {n.split("/", 1)[1] for n in files}
    assert files["code/paper/sections/a.tex"] == "Text 50\\% of it. % trailing\nMore.\n"
    assert {"docs/data/numbers.json", "results/cases/euler/csv/steps_full-001.csv"} <= names
    assert not names & {"paper/figures/f.png", "docs/index.html", "docs/archive/workflows/a.yml",
                        "results/cases/rh/csv/steps_full-001.csv"}


def test_leftover_needle_in_binary_refused(tmp_path):
    repo = make_repo(tmp_path, {"paper/figures/f.pdf": "%PDF-1.4\n\0\0 Author (" + FULL + ")\n"})
    rc, out, log = run_export(repo, tmp_path)
    assert rc == 1 and not out.exists() and "[name] paper/figures/f.pdf" in log
