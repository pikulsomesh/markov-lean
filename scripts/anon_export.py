#!/usr/bin/env python3
"""Build the anonymous code archive for a double-blind submission.

    python scripts/anon_export.py                                  # HEAD -> dist/code-anon.zip
    python scripts/anon_export.py --results-ref archive/mac-results # add that ref's results/, scrubbed
    python scripts/anon_export.py --tree /tmp/anon --out /tmp/code-anon.zip   # keep the unpacked tree
    python scripts/anon_export.py --check-only /tmp/anon           # only run the checker on a tree
    ANON_STRINGS="Full Name,username" python scripts/anon_export.py   # more strings to scrub

Steps:

1. ``git archive REF`` (committed files only: no history, nothing untracked or ignored) into a
   temporary ``code/`` folder. With ``--results-ref``, ``git archive`` of that ref's ``results/`` is
   laid over it (files the main ref already has win). Nothing is checked out and no branch changes.
2. Drop what should not travel: the built ``paper/main.pdf``, ``MAC_*.md`` machine notes, patches,
   this tooling itself (it lists the identity strings), writing-process material (``skills/``,
   ``docs/archive/``, internal notes), and, to keep the upload small, copies nothing in the rebuild
   reads: PNG copies of the paper figures, the built website (``docs/*.html``, ``docs/assets/``,
   ``docs/cases/``) and the goal-state dumps of the RH case study. Full-line comments in the paper's
   ``.tex`` files (drafting notes) are removed. Then give internal review-round names neutral ones (``RENAMES``:
   ``results/review2`` -> ``results/checks2``, ``reviewer_checks.py`` -> ``robustness_extra.py``, ...).
3. Scrub every text file (and the text inside ``.gz``): the author's names and accounts, repo URLs,
   the named author block of the paper, home folders (``/Users/<u>/...`` and ``/home/<u>/...``
   become ``~/...``, or repo-relative inside a checkout of the repo), workspace paths
   (``/mnt/project-files/...`` becomes repo-relative), Anthropic batch ids, ``"commit": "<sha>"``
   fields, ``commit <sha>`` and ``PR <n>`` references, claude.ai links, ``Co-Authored-By`` lines;
   local time-zone offsets in timestamps become UTC; the moved names and wording that reads as
   mock-review or rebuttal material become neutral (``NEUTRAL_TEXT``).
4. Check the tree (``check_tree``): the regexes of the anonymity audit with their allowlists, on
   every file (text, the text in ``.gz``, string columns of ``.parquet``, raw bytes and deflated PDF
   streams of other binaries), including words that read as review material (reviewer, rebuttal,
   mock review, area chair, review2/3, ``skills/``) in text and in file names; no symlinks; every file ``scripts/rebuild.py`` and the reproduce
   workflow read is present; ``data/repro/SHA256SUMS`` still matches. Any FAIL: no zip is written.
5. Write the zip (neutral name, default ``dist/code-anon.zip``).

The identity strings are an explicit list: the built-in ``DEFAULT_STRINGS`` plus ``$ANON_STRINGS``
and ``$ANON_EXTRA`` (comma- or newline-separated). They never come from ``paper/main.tex``, so an
already anonymised author block cannot hide them. Nothing is uploaded and nothing is fetched.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
import zlib
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Who must not be named in the export. Full name first; every word of 4+ letters of a multi-word
# entry is added as its own needle (first name, surname).
DEFAULT_STRINGS = [
    "Somesh Mohapatra",   # full name
    "someshmohapatra",    # Mac user name (first name + surname, one word)
    "pikulsomesh",        # GitHub owner
    "pikul",              # owner prefix, also a nickname
]
REPO_NAME = "markov-lean"   # kept: it is the package and CLI name

PLACE_URL = "https://anonymous.4open.science/r/ANONYMOUS"
PLACE_NAME = "Anonymous Author"
PLACE_INST = "Anonymous Institution"
PLACE_PART = "Anonymous"
PLACE_USER = "anonymous"
PLACE_DIR = "<data-dir>"
REDACTED = "<redacted>"

# made-up users in tests; `ubuntu` is the EC2 default user and fine anywhere
FAKE_USERS = ("someone", "s", "x", "alex", "ada", "ubuntu")
ANY_PLACE_USERS = ("ubuntu",)

DROP_EXACT = {"paper/main.pdf": "built paper"}
DROP_EXACT.update({f"docs/{n}": "internal notes" for n in
                   ("draft_mismatches.md", "submission.md", "cloud_extract.md", "ci_extract.md")})
DROP_PREFIX = {"skills/": "writing-process skill", "docs/archive/": "internal notes", "docs/mac/": "machine notes",
               "docs/assets/": "website", "docs/cases/": "website"}
# size only: copies and dumps that no rebuild stage reads
DROP_PATTERN = [
    (re.compile(r"paper/figures/.*\.png"), "PNG copy of a PDF figure"),
    (re.compile(r"docs/[^/]+\.html|docs/\.nojekyll"), "website"),
    (re.compile(r"results/cases/rh/csv/steps_full-\d+\.csv"), "RH goal-state dump, not read by the rebuild"),
]
TEX_COMMENT_LINE = re.compile(r"(?m)^[ \t]*%[^\n]*(?:\n|$)")
TOOLING = {"scripts/anon_export.py", "scripts/anon_export.sh", "tests/test_anon_export.py"}

# Neutral names: nothing in the export should read as internal mock-review or rebuttal material.
# Each (old, new) path prefix is moved in the tree, and NEUTRAL_TEXT rewrites the same strings in
# every text file, so imports, CLI defaults, rebuild outputs and repro/expected.json still point at
# the moved files. The private repo keeps its own names.
RENAMES = [
    ("results/review2/", "results/checks2/"),
    ("results/review3/", "results/checks3/"),
    ("results/robustness/reviewer/", "results/robustness/extra/"),
    ("src/markov_lean/reviewer_checks.py", "src/markov_lean/robustness_extra.py"),
    ("paper/sections/review_checks.tex", "paper/sections/coherence_appendix.tex"),
]
# Files whose headings carry the ids of an internal question list ("(A1, B2)", "(C3-C5)"); the ids
# are dropped in these files only (Lean code and other reports use such names for real things).
QUESTION_ID_FILES = re.compile(r"^(?:src/markov_lean/(?:robustness_extra|judge_checks)\.py|"
                               r"results/robustness/(?:extra|judge)/|docs/robustness_checks\.md)")
TEXT_SUFFIXES_SKIP_EMAIL = (".sty", ".bst", ".cls")
GITHUB_IO_OK = ("teorth.github.io", "thefundamentaltheor3m.github.io")
EMAIL_OK = re.compile(r"^(anon\.email@(domain|example)\.com|[\w.+-]+@example\.(com|org)|someone@uni\.edu)$", re.I)


# ---------------------------------------------------------------------------------------------
# identity
# ---------------------------------------------------------------------------------------------

def split_list(s: str | None) -> list[str]:
    return [x.strip() for x in re.split(r"[,\n]", s or "") if x.strip()]


def identity(strings: list[str] | None = None, env: dict | None = None) -> list[str]:
    """The needles: ``strings`` (default ``DEFAULT_STRINGS``) plus ``$ANON_STRINGS``/``$ANON_EXTRA``,
    plus each 4+ letter word of a multi-word entry; longest first, case-insensitively unique."""
    env = os.environ if env is None else env
    base = list(DEFAULT_STRINGS if strings is None else strings)
    base += split_list(env.get("ANON_STRINGS")) + split_list(env.get("ANON_EXTRA"))
    out: list[str] = []
    for s in base:
        out.append(s)
        if " " in s:
            out += [w for w in s.split() if len(w) >= 4]
    seen, uniq = set(), []
    for s in out:
        if s.lower() not in seen:
            seen.add(s.lower())
            uniq.append(s)
    return sorted(uniq, key=lambda s: (-len(s), s.lower()))


def _needle_re(s: str) -> str:
    return r"\s+".join(re.escape(w) for w in s.split())


# ---------------------------------------------------------------------------------------------
# scrub
# ---------------------------------------------------------------------------------------------

_FAKE = "|".join(FAKE_USERS)
# a user name, not a made-up one and not a placeholder in prose or a regex (`/Users/...`, `/home/<user>`,
# `/home/$USER`, `(?:/Users/|/home/)[A-Za-z]+`)
_USER = r"(?!(?:%s)\b)(?![.<$\[{(*)\\|])[^\s/\"'`\\)]+" % _FAKE
HOME_IN_REPO = re.compile(r"(?<![\w.~])/(?:Users|home)/%s/%s(/|\b)" % (_USER, re.escape(REPO_NAME)))
HOME = re.compile(r"(?<![\w.~])/(?:Users|home)/" + _USER)
ROOT_HOME = re.compile(r"(?<![\w.~])/root(?=/)")
WIN_HOME = re.compile(r"[A-Za-z]:\\+Users\\+(?!(?:%s)\b)[^\s\\\"']+" % _FAKE)
PROJECT_FILES = re.compile(r"(?<![\w.])/mnt/project-files(/|\b)")
BATCH = re.compile(r"\bmsgbatch_[A-Za-z0-9]{10,}")
COMMIT_FIELD = re.compile(r"(\"(?:git_)?commit(?:_sha)?\"\s*:\s*)\"[0-9a-f]{7,40}\"")
COMMIT_REF = re.compile(r"(?i)\b(at\s+)?commit\s+[0-9a-f]{7,40}\b")
# "PR" is matched upper-case only: Lean code in the data uses `pr 0 τ`
PR_REF = re.compile(r"\s*\(\s*(?:open\s+)?(?:PR|(?i:pull request))\s*#?\d+(?:\s+merged)?\s*\)|"
                    r"\b(?:PR|(?i:pull request))\s*#?\d+\b")
# a pull request of another project, quoted in Lean sources in the data ("comes from mathlib PR #36495")
UPSTREAM_PR = re.compile(r"(?i)\b(?:mathlib4?|lean4?|batteries|std4?|aesop|leanprover(?:-community)?)\W{0,3}$")


def upstream_pr(m: re.Match) -> bool:
    return bool(UPSTREAM_PR.search(m.string, max(0, m.start() - 30), m.start()))


CLAUDE_LINK = re.compile(r"(?i)(?:https?://)?(?:www\.)?claude\.ai/(?:code|chat)/[^\s)\]>\"'`]*")
COAUTHOR_LINE = re.compile(r"(?im)^[^\n]*Co-Authored-By:[^\n]*(?:\n|$)")
TIMESTAMP = re.compile(r"(\d{4}-\d{2}-\d{2})([T ])(\d{2}:\d{2}:\d{2})(\.\d{1,6})?([+-])(\d{2}):?(\d{2})\b")
TEX_AUTHOR = re.compile(r"\\(icmlauthor|icmlcorrespondingauthor)\{(?!Anonymous)[^{}#]*\}")
TEX_ARTICLE_AUTHOR = re.compile(r"\\author\{(?!Anonymous)[^{}#]*\}")
INDEPENDENT = re.compile(r"(?i)independent researcher")
# (pattern, replacement), in order: wording first, then the moved names of RENAMES. Every rule needs
# "review" or "skills/" in the text; REVIEW_MATERIAL in the checker catches whatever these miss.
NEUTRAL_TEXT = [(re.compile(p), r) for p, r in [
    (r"(?m)^\|\s*`skills/[^\n]*\n", ""),                                   # README row of the skill
    (r"(?m)^Each section names the question it answers \(the reviewer bank's ids\)\.\n\n?", ""),
    (r"Answers to the reviewer-bank questions that need", "Robustness checks that need"),
    (r"Reviewer-bank checks on the existing labels", "Further robustness checks on the existing labels"),
    (r"reviewer-bank questions [^(|\n]*\(", "further checks ("),
    (r" ?\(reviewer bank [A-Z]\d+(?:-[A-Z]?\d+)?\)", ""),
    (r" ?\(mock reviews? [A-Z]\d+(?: and [A-Z]\d+)*\)", ""),
    (r"The second mock review's main point: ", "One objection: "),
    (r"Both mock reviews asked the same two things of", "Two questions apply to"),
    (r"reviewers' \"", "the \""),
    (r"(?i)\b(robustness) and reviewer checks\b", r"\1 checks"),
    (r" ?\(review[- ][23]\)", ""),
    (r"\(review[- ][23](?:,\s*|\s+)", "("),
    (r"\b([Tt])he review's\b", r"\1he original"),
    (r"the_review_edges", "the_original_edges"),                          # test names: no \b after "_"
    (r"\breview checks\b", "coherence checks"),
    (r"The question comes from a reviewer: ", "The question: "),
    (r"\bthe reviewer's own (list|definition)\b", r"the narrow \1"),
    (r"\b([Tt])he reviewer's narrow\b", r"\1he narrow"),
    (r"The reviewer's question: retrieval", "Retrieval"),
    (r"\bthe reviewer's retrieval question\b", "the retrieval question"),
    (r"reviewers_list", "narrow_list"),
    (r"\b([Aa]) reviewer\b", r"\1 reader"),
    (r"\breview([23])\b", r"checks\1"),                                    # results/review2, branch names
    (r"\breviewer_checks\b", "robustness_extra"),
    (r"\brobustness/reviewer\b", "robustness/extra"),
    (r"(robustness/\{[^}\n]*?)\breviewer\b", r"\1extra"),             # results/robustness/{judge,reviewer}/
    (r"\breview_checks\b", "coherence_appendix"),
    (r"\breview-checks\b", "coherence-checks"),
    (r"\bapp:review-checks\b", "app:coherence-checks"),
]]
QUESTION_IDS = re.compile(r" ?\((?:(?:[A-D]\d+(?:-[A-D]?\d+)?|[A-D]?\d+ of the twelve|twelve-question #\d+)"
                          r"(?:,\s*|\s+and\s+)?)+\)")


def _to_utc(m: re.Match) -> str:
    date, sep, time, frac, sign, hh, mm = m.groups()
    if hh == "00" and mm == "00":
        return m.group(0)
    try:
        dt = datetime.fromisoformat(f"{date}T{time}{frac or ''}{sign}{hh}:{mm}")
    except ValueError:
        return m.group(0)
    u = dt.astimezone(timezone.utc)
    out = u.strftime("%Y-%m-%d") + sep + u.strftime("%H:%M:%S")
    if frac:
        out += "." + f"{u.microsecond:06d}"[: len(frac) - 1]
    return out + "+00:00"


@dataclass
class Scrubber:
    needles: list[str]

    def __post_init__(self):
        single = [n for n in self.needles if " " not in n]
        self.owners = [n for n in single if n.isalnum()]
        self.full = [n for n in self.needles if " " in n]
        self.words = single
        self.parts = {w.lower() for f in self.full for w in f.split()}
        own = "|".join(re.escape(o) for o in self.owners) or "(?!)"
        repo = re.escape(REPO_NAME)
        self.url_res = [
            re.compile(r"(?i)(?:https?://)?(?:www\.)?github\.com[/:](?:%s)/%s(?:\.git)?/?" % (own, repo)),
            re.compile(r"(?i)(?:https?://)?(?:%s)\.github\.io(?:/%s)?/?" % (own, repo)),
            re.compile(r"(?i)(?:https?://)?(?:www\.)?github\.com[/:](?:%s)\b/?" % own),
            re.compile(r"(?i)(?:https?://)?(?:www\.)?github\.com/[^/\s\"'`]+/%s(?:\.git)?/?" % repo),
        ]
        self.owner_repo = re.compile(r"(?i)(?<![/\w.~-])(?:%s)/%s\b" % (own, repo))   # not a home folder

    def scrub(self, text: str, path: str = "") -> tuple[str, Counter]:
        """Scrub ``text``; ``path`` (repo-relative) limits the TeX author rules to ``.tex`` files.
        Each rule first checks a literal it needs, so a 50 MB CSV costs one ``lower()`` per rule set."""
        c: Counter = Counter()
        low = text.lower()

        def sub(name, rx, repl, s, need=None):
            if need is not None and not any(x in low for x in need):
                return s
            s2, n = rx.subn(repl, s)
            if n:
                c[name] += n
            return s2

        t = text
        t = sub("claude.ai link", CLAUDE_LINK, REDACTED, t, ["claude.ai/"])
        t = sub("co-author line", COAUTHOR_LINE, "", t, ["co-authored-by:"])
        for rx in self.url_res:
            t = sub("repo url", rx, PLACE_URL, t, ["github."])
        t = sub("owner/repo", self.owner_repo, REPO_NAME, t, [REPO_NAME])
        if path.endswith(".tex"):
            t = sub("tex author", TEX_AUTHOR, lambda m: "\\%s{%s}" % (m.group(1), PLACE_NAME), t)
            t = sub("tex author", TEX_ARTICLE_AUTHOR,
                    lambda m: "\\author{%s%s}" % (PLACE_NAME, "\\\\" + PLACE_INST if "\\\\" in m.group(0) else ""), t)
        t = sub("affiliation", INDEPENDENT, PLACE_INST, t, ["independent researcher"])
        homes = ["/users/", "/home/"]
        t = sub("home path", HOME_IN_REPO, lambda m: "" if m.group(1) == "/" else ".", t, homes)
        t = sub("home path", HOME, "~", t, homes)
        t = sub("home path", ROOT_HOME, "~", t, ["/root/"])
        t = sub("home path", WIN_HOME, "~", t, ["users\\"])
        t = sub("workspace path", PROJECT_FILES, lambda m: "" if m.group(1) == "/" else PLACE_DIR, t,
                ["/mnt/project-files"])
        for n in self.full:
            t = sub("name", re.compile("(?i)" + _needle_re(n)), PLACE_NAME, t, [n.split()[0].lower()])
        for n in self.words:   # longest first, so an account name goes before the name inside it
            part = n.lower() in self.parts
            t = sub("name", re.compile("(?i)" + re.escape(n)),
                    lambda m, part=part: PLACE_PART if part and not m.group(0).islower()
                    else (PLACE_USER if not part else PLACE_PART.lower()), t, [n.lower()])
        t = sub("batch id", BATCH, REDACTED, t, ["msgbatch_"])
        t = sub("commit field", COMMIT_FIELD, r'\1"anonymous"', t, ['commit'])
        t = sub("commit ref", COMMIT_REF, lambda m: "at an earlier commit" if m.group(1) else "an earlier commit",
                t, ["commit"])   # "commit" may end a line, with the hash on the next
        if "PR" in text or "pull request" in low:
            t = sub("PR ref", PR_REF, lambda m: m.group(0) if upstream_pr(m)
                    else ("" if m.group(0).lstrip().startswith("(") else "an earlier change"), t)
        t = sub("tz offset", TIMESTAMP, _to_utc, t, [":00"])
        if "review" in low or "skills/" in low:
            for rx, repl in NEUTRAL_TEXT:
                t = sub("neutral name", rx, repl, t)
        if QUESTION_ID_FILES.match(path):
            t = sub("question id", QUESTION_IDS, "", t)
        return t, c


# ---------------------------------------------------------------------------------------------
# check
# ---------------------------------------------------------------------------------------------

@dataclass
class Finding:
    level: str      # FAIL or WARN
    rule: str
    path: str
    line: int
    text: str

    def __str__(self):
        return f"{self.level} [{self.rule}] {self.path}:{self.line}: {self.text}"


EMAIL_TAIL = re.compile(r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:com|org|edu|net|io|ai|in|us|co|dev|me)\b")
EMAIL_LOCAL = re.compile(r"[A-Za-z0-9._%+-]+$")
LOCAL_PATH = re.compile(r"(?<![\w.~])/(?:Users|home|root)/([^\s/\"'`]+)")
SYS_PATH = re.compile(r"(?<![\w.])/(?:mnt|Volumes|private/var|var/folders|opt/homebrew)/[^\s\"'`]+")
WIN_PATH = re.compile(r"[A-Za-z]:\\+Users\\+([^\s\\]+)")
# (rule, regex, literals one of which the lower-cased text must hold for the regex to run)
STRONG_RULES = [   # also run on raw bytes of binaries
    ("batch id", re.compile(r"\bmsgbatch_[A-Za-z0-9]{10,}"), ["msgbatch_"]),
    ("secret", re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"), ["sk-ant-"]),
    ("secret", re.compile(r"\bnvapi-[A-Za-z0-9_\-]{8,}"), ["nvapi-"]),
    ("secret", re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"), ["hf_"]),
    ("secret", re.compile(r"\b(?:ghp|gho|ghs|ghu|github_pat)_[A-Za-z0-9_]{20,}\b"), ["ghp_", "gho_", "ghs_", "ghu_", "github_pat_"]),
    ("secret", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), ["akia", "asia"]),
    ("secret", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), ["private key"]),
    ("claude.ai link", re.compile(r"(?i)claude\.ai/(?:code|chat)/"), ["claude.ai/"]),
    ("workspace path", SYS_PATH, ["/mnt/", "/volumes/", "/private/var/", "/var/folders/", "/opt/homebrew/"]),
]
TEXT_RULES = [
    ("tex author", re.compile(r"(?i)\\(?:icmlauthor|icmlcorrespondingauthor|author)\{(?!Anonymous)"), ["author{"]),
    ("affiliation", re.compile(r"(?i)independent researcher"), ["independent researcher"]),
    ("hostname", re.compile(r"(?i)\b[\w-]+-(?:mac-mini|macbook(?:-pro|-air)?|imac)\b"), ["mac-mini", "macbook", "imac"]),
    ("hostname", re.compile(r"\b[a-z0-9-]+\.local\b"), [".local"]),
    ("commit field", re.compile(r"\"commit\"\s*:\s*\"[0-9a-f]{40}\""), ['"commit"']),
    ("commit ref", re.compile(r"(?i)\bcommit\s+[0-9a-f]{7,40}\b"), ["commit"]),
    # "PR" upper-case only: Lean code in the data uses `pr 0 τ`
    ("PR ref", re.compile(r"\bPR\s*#?\d+\b|(?i:\bpull request\s*#?\d+\b)"), ["pr"]),
    ("repo url", re.compile(r"(?i)github\.com/[^/\s]+/markov-lean"), ["github.com/"]),
    ("co-author", re.compile(r"(?i)Co-Authored-By:"), ["co-authored-by:"]),
    # internal mock-review or rebuttal material, or the writing skill (NEUTRAL_TEXT rewrites the known cases)
    # (a letter may not precede a word, "_" may: identifiers like test_..._reviewers_list count)
    ("review material", re.compile(r"(?i)(?<![a-z])(?:reviewer|rebuttal|mock[-_ ]?reviews?(?![a-z])|"
                                   r"area[-_ ]chairs?(?![a-z])|review[-_ ]?[23](?![0-9])|review[-_]checks|"
                                   r"the[-_ ]review(?:'s|[-_]))|"
                                   r"(?<![\w.~/-])skills/"),
     ["review", "rebuttal", "area chair", "area-chair", "area_chair", "skills/"]),
]
# a file or folder name that reads as review material ("preview" is fine)
REVIEW_NAME = re.compile(r"(?i)(?<![a-z])(?:reviewer|rebuttal|mock[-_]?review|review[-_]?[23](?![0-9])|"
                         r"review[-_]checks|area[-_]chair)")
WARN_RULES = [
    ("tz offset", re.compile(r"[+-]0[4-8]:00\""), [':00"']),
    ("github.io", re.compile(r"(?i)\b[\w.-]*github\.io\b"), ["github.io"]),
    ("machine hint", re.compile(r"(?i)self-hosted|~/\.zshrc|atlas-figures"), ["self-hosted", ".zshrc", "atlas-figures"]),
]
MAX_PER_RULE = 20
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".parquet", ".zip", ".pkl", ".npz", ".npy",
                   ".ico", ".woff", ".woff2", ".ttf", ".otf", ".pyc", ".olean", ".db", ".sqlite"}


def is_binary(data: bytes) -> bool:
    if b"\0" in data[:8192]:
        return True
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def _pdf_streams(data: bytes):
    for m in re.finditer(rb"stream\r?\n", data):
        start = m.end()
        end = data.find(b"endstream", start)
        if end < 0:
            break
        try:
            yield zlib.decompress(data[start:end].rstrip(b"\r\n"))
        except zlib.error:
            continue


def _parquet_strings(path: Path) -> str | None:
    try:
        import pyarrow.parquet as pq
    except ImportError:
        return None
    t = pq.read_table(path)
    parts = list(t.column_names)
    meta = t.schema.metadata or {}
    parts += [v.decode("utf-8", "replace") for v in meta.values()]
    for name in t.column_names:
        col = t.column(name)
        if str(col.type) in ("string", "large_string") or "dictionary" in str(col.type):
            parts += {str(v) for v in col.to_pylist() if v is not None}
    return "\n".join(parts)


class Checker:
    def __init__(self, needles: list[str]):
        self.needles = needles
        self.name_re = re.compile("(?i)" + "|".join(_needle_re(n) for n in needles)) if needles else None

    def _path_ok(self, rel: str, user: str) -> bool:
        if user in ANY_PLACE_USERS or re.match(r"[.<$\[{(*)\\|]", user):   # EC2 user, or a placeholder
            return True
        return rel.startswith("tests/") and user in FAKE_USERS

    def _allowed(self, rel: str, rule: str, m: re.Match) -> bool:
        suffix = Path(rel).suffix.lower()
        if rule == "tex author":
            return suffix != ".tex"                      # TeX sources only; .sty macro bodies take #1
        if rule == "hostname" and suffix == ".js":
            return ".local" in m.group(0)                # `t.local` property access in minified JS
        if rule == "secret" and rel.startswith("tests/"):
            return bool(re.search(r"(?i)test|fake|example|x{4}", m.group(0)))   # made-up keys in tests
        if rule == "PR ref":
            return upstream_pr(m)
        if rule == "workspace path":
            return m.group(0).startswith("/opt/homebrew/bin")   # the stock Homebrew PATH entry
        if rule == "review material":
            return suffix in TEXT_SUFFIXES_SKIP_EMAIL         # LaTeX style files ("review version")
        if rule == "github.io":
            return m.group(0).lower() in GITHUB_IO_OK
        return False

    def check_text(self, rel: str, text: str, strong_only: bool = False) -> list[Finding]:
        """Each rule runs over the whole text (fast on 50 MB CSVs) and only when the text holds one
        of its literals; at most ``MAX_PER_RULE`` findings per rule and file are listed."""
        out: list[Finding] = []
        suffix = Path(rel).suffix.lower()
        low = text.lower()

        def add(level, rule, pos):
            a = text.rfind("\n", 0, pos) + 1
            b = text.find("\n", pos)
            line = text[a: b if b >= 0 else len(text)]
            out.append(Finding(level, rule, rel, text.count("\n", 0, pos) + 1, line.strip()[:160]))

        def scan(level, rule, rx, need=None, ok=None):
            if need is not None and not any(x in low for x in need):
                return
            n = 0
            for m in rx.finditer(text):
                if (ok and ok(m)) or self._allowed(rel, rule, m):
                    continue
                add(level, rule, m.start())
                n += 1
                if n >= MAX_PER_RULE:
                    break

        if self.name_re:
            scan("FAIL", "name", self.name_re, [n.split()[0].lower() for n in self.needles])
        homes = ["/users/", "/home/", "/root/"]
        scan("FAIL", "home path", LOCAL_PATH, homes, lambda m: self._path_ok(rel, m.group(1)))
        scan("FAIL", "windows home", WIN_PATH, ["users\\"], lambda m: self._path_ok(rel, m.group(1)))
        for rule, rx, need in STRONG_RULES:
            scan("FAIL", rule, rx, need)
        if strong_only:
            return out
        if suffix not in TEXT_SUFFIXES_SKIP_EMAIL and "@" in text:
            n = 0
            for m in EMAIL_TAIL.finditer(text):
                lm = EMAIL_LOCAL.search(text, max(0, m.start() - 64), m.start())
                if not lm or (m.start() > 0 and lm.end() != m.start()):
                    continue
                addr = lm.group(0) + m.group(0)
                if EMAIL_OK.match(addr):
                    continue
                add("FAIL", "email", lm.start())
                n += 1
                if n >= MAX_PER_RULE:
                    break
        for rule, rx, need in TEXT_RULES:
            scan("FAIL", rule, rx, need)
        for rule, rx, need in WARN_RULES:
            scan("WARN", rule, rx, need)
        return out

    def check_file(self, tree: Path, p: Path) -> list[Finding]:
        rel = p.relative_to(tree).as_posix()
        data = p.read_bytes()
        suffix = p.suffix.lower()
        if suffix == ".gz":
            try:
                inner = gzip.decompress(data)
            except (OSError, EOFError):
                inner = None
            if inner is not None:
                return self.check_text(rel, inner.decode("utf-8", "replace"), strong_only=is_binary(inner))
        if suffix == ".parquet":
            s = _parquet_strings(p)
            out = self.check_text(rel, data.decode("latin-1"), strong_only=True)
            if s is None:
                out.append(Finding("WARN", "parquet", rel, 0, "pyarrow missing: only raw bytes searched"))
            else:
                out += self.check_text(rel, s, strong_only=True)
            return out
        if suffix in BINARY_SUFFIXES or is_binary(data):
            out = self.check_text(rel, data.decode("latin-1"), strong_only=True)
            if suffix == ".pdf":
                for s in _pdf_streams(data):
                    out += [Finding(f.level, f.rule, rel, 0, "(pdf stream) " + f.text)
                            for f in self.check_text(rel, s.decode("latin-1"), strong_only=True)]
            return out
        return self.check_text(rel, data.decode("utf-8"))


def required_paths(tree: Path) -> set[str]:
    """Files the reproduce workflow and scripts/rebuild.py read, repo-relative (LeanDojo inputs,
    which come from scripts/fetch_data.sh, are not in the repo and not required)."""
    req = {"pyproject.toml", "scripts/rebuild.py", "scripts/check_numbers.py", "repro/expected.json",
           "src/markov_lean/__init__.py",
           ".github/workflows/reproduce.yml", "data/repro/SHA256SUMS"}
    wf = tree / ".github" / "workflows" / "reproduce.yml"
    if wf.exists():
        req |= set(re.findall(r"\b((?:scripts|src|repro|configs)/[\w./-]+\.(?:py|json|yaml|yml|sh))\b", wf.read_text()))
    sums = tree / "data" / "repro" / "SHA256SUMS"
    if sums.exists():
        for line in sums.read_text().splitlines():
            parts = line.split(None, 1)
            if len(parts) == 2:
                req.add("data/repro/" + parts[1].lstrip("*").strip())
    rb = tree / "scripts" / "rebuild.py"
    if rb.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("_anon_rebuild", rb)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["_anon_rebuild"] = mod
        dont_write = sys.dont_write_bytecode
        sys.dont_write_bytecode = True       # no scripts/__pycache__ (with the tree's path) in the zip
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.modules.pop("_anon_rebuild", None)
            sys.dont_write_bytecode = dont_write
        for st in mod.STAGES:
            req.add("src/" + st.module.replace(".", "/") + ".py")
            for a in st.args:
                if "{leandojo}" in a or "{out}" in a or "{figs}" in a:
                    continue
                if a.startswith("{data}/"):
                    req.add("data/repro/" + a[len("{data}/"):].rstrip("/"))
                elif re.match(r"^(?:configs|results|data|repro)/", a):
                    req.add(a.rstrip("/"))
            for inp in st.inputs:
                if "{" in inp or " " in inp or "*" in inp:
                    continue
                req.add("data/repro/" + inp.rstrip("/"))
    return req


def check_tree(tree: Path, needles: list[str]) -> list[Finding]:
    tree = Path(tree)
    ck = Checker(needles)
    out: list[Finding] = []
    for dirpath, dirnames, filenames in os.walk(tree, followlinks=False):
        d = Path(dirpath)
        for name in list(dirnames) + filenames:
            p = d / name
            rel = p.relative_to(tree).as_posix()
            if p.is_symlink():
                out.append(Finding("FAIL", "symlink", rel, 0, f"-> {os.readlink(p)}"))
                continue
            if REVIEW_NAME.search(name) or rel == "skills":
                out.append(Finding("FAIL", "review material", rel, 0, "file or folder name"))
            if name in filenames:
                if any(n.lower() in name.lower() for n in needles):
                    out.append(Finding("FAIL", "name", rel, 0, "file name"))
                out += ck.check_file(tree, p)
        dirnames[:] = [n for n in dirnames if not (d / n).is_symlink()]
    for r in sorted(required_paths(tree)):
        p = tree / r
        if not p.exists() or p.is_symlink():
            out.append(Finding("FAIL", "missing input", r, 0, "read by scripts/rebuild.py or the reproduce workflow"))
    sums = tree / "data" / "repro" / "SHA256SUMS"
    if sums.exists():
        for i, line in enumerate(sums.read_text().splitlines(), 1):
            parts = line.split(None, 1)
            if len(parts) != 2:
                continue
            f = tree / "data" / "repro" / parts[1].lstrip("*").strip()
            if f.is_file() and not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest() != parts[0]:
                out.append(Finding("FAIL", "checksum", f.relative_to(tree).as_posix(), 0, "changed by the scrub"))
    return out


# ---------------------------------------------------------------------------------------------
# export
# ---------------------------------------------------------------------------------------------

def git_archive(ref: str, dest: Path, paths: list[str] | None = None, repo: Path = ROOT) -> None:
    subprocess.run(["git", "rev-parse", "--verify", "--quiet", ref + "^{commit}"], cwd=repo, check=True,
                   stdout=subprocess.DEVNULL)
    tar = subprocess.run(["git", "archive", "--format=tar", ref] + (["--"] + paths if paths else []),
                         cwd=repo, check=True, stdout=subprocess.PIPE).stdout
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(tar)) as tf:
        kw = {"filter": "tar"} if hasattr(tarfile, "tar_filter") else {}
        tf.extractall(dest, **kw)   # symlinks stay symlinks (never followed); the check fails on them


def overlay(src: Path, dst: Path) -> tuple[int, int]:
    """Copy files of ``src`` into ``dst`` that ``dst`` lacks; returns (added, kept from dst)."""
    added = kept = 0
    for dirpath, _, filenames in os.walk(src, followlinks=False):
        for name in filenames:
            s = Path(dirpath) / name
            t = dst / s.relative_to(src)
            if t.exists() or t.is_symlink():
                kept += 1
                continue
            t.parent.mkdir(parents=True, exist_ok=True)
            if s.is_symlink():
                os.symlink(os.readlink(s), t)
            else:
                shutil.copy2(s, t)
            added += 1
    return added, kept


def drop_files(tree: Path) -> list[str]:
    dropped = []
    for dirpath, _, filenames in os.walk(tree, followlinks=False):
        for name in filenames:
            p = Path(dirpath) / name
            rel = p.relative_to(tree).as_posix()
            why = DROP_EXACT.get(rel) or next((w for pre, w in DROP_PREFIX.items() if rel.startswith(pre)), None)
            if rel in TOOLING:
                why = "export tooling"
            elif "/" not in rel and re.match(r"MAC_.*\.md$", name):
                why = "machine notes"
            elif not why and (hit := next((w for rx, w in DROP_PATTERN if rx.fullmatch(rel)), None)):
                why = hit
            elif name.endswith((".patch", ".diff")) or "/patches/" in "/" + rel:
                why = "patch"
            if why:
                p.unlink()
                dropped.append(f"{rel}  ({why})")
    return dropped


def rename_paths(tree: Path) -> list[str]:
    """Move every file under an old prefix of ``RENAMES`` to the new one (the text that names them is
    rewritten by the scrub). Refuses to overwrite: a clash is an error in ``RENAMES``."""
    moved = []
    for old, new in RENAMES:
        src = tree / old.rstrip("/")
        if not (src.exists() or src.is_symlink()):
            continue
        dst = tree / new.rstrip("/")
        if dst.exists() or dst.is_symlink():
            raise SystemExit(f"anon_export: cannot rename {old} to {new}: {new} exists")
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.rename(src, dst)
        moved.append(f"{old} -> {new}")
    return moved


def strip_tex_comments(tree: Path) -> int:
    """Remove full-line comments from the paper's ``.tex`` files (LaTeX ignores them, so the build is
    unchanged). Returns the number of lines removed."""
    n = 0
    for p in sorted(tree.glob("paper/**/*.tex")):
        if p.is_symlink():
            continue
        text = p.read_text(encoding="utf-8")
        new, k = TEX_COMMENT_LINE.subn("", text)
        if k:
            p.write_text(new, encoding="utf-8")
            n += k
    return n


def resum_redacted_ids(tree: Path, before: dict[str, bytes]) -> list[str]:
    """API batch ids are redacted in a few saved run records under ``data/repro``. Where that is the
    only change to a file, its line in ``SHA256SUMS`` is rewritten to match; any other change to a
    checksummed file still fails the check."""
    swap = {}
    for rel, old in before.items():
        new = (tree / rel).read_bytes()
        if new != old and new == BATCH.sub(REDACTED, old.decode("utf-8")).encode("utf-8"):
            swap[hashlib.sha256(old).hexdigest()] = (hashlib.sha256(new).hexdigest(), rel)
    done = []
    for sums in sorted(tree.glob("data/repro/**/SHA256SUMS")):
        text = sums.read_text()
        for old, (new, rel) in swap.items():
            if old in text:
                text = text.replace(old, new)
                done.append(rel)
        sums.write_text(text)
    return sorted(set(done))


def scrub_tree(tree: Path, scrubber: Scrubber) -> dict[str, Counter]:
    changed: dict[str, Counter] = {}
    for dirpath, _, filenames in os.walk(tree, followlinks=False):
        for name in filenames:
            p = Path(dirpath) / name
            if p.is_symlink():
                continue
            rel = p.relative_to(tree).as_posix()
            data = p.read_bytes()
            if p.suffix.lower() == ".gz":
                try:
                    inner = gzip.decompress(data)
                except (OSError, EOFError):
                    continue
                if is_binary(inner):
                    continue
                new, c = scrubber.scrub(inner.decode("utf-8"), rel)
                if c:
                    p.write_bytes(gzip.compress(new.encode("utf-8"), mtime=0))
                    changed[rel] = c
                continue
            if p.suffix.lower() in BINARY_SUFFIXES or is_binary(data):
                continue
            text = data.decode("utf-8")
            new, c = scrubber.scrub(text, rel)
            if new != text:
                p.write_bytes(new.encode("utf-8"))
                changed[rel] = c
    for dirpath, dirnames, filenames in os.walk(tree, topdown=False):
        if dirpath != str(tree) and not dirnames and not filenames:
            os.rmdir(dirpath)
        elif dirpath != str(tree) and not os.listdir(dirpath):
            os.rmdir(dirpath)
    return changed


def write_zip(tree: Path, out: Path, prefix: str = "code") -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in tree.rglob("*") if p.is_file() and not p.is_symlink())
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            zi = zipfile.ZipInfo(f"{prefix}/{p.relative_to(tree).as_posix()}", date_time=(2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = (0o755 if os.access(p, os.X_OK) else 0o644) << 16
            z.writestr(zi, p.read_bytes())
    return len(files)


def export(ref: str, out: Path | None, tree: Path, needles: list[str], results_ref: str | None = None,
           results_prefix: str = "results", repo: Path = ROOT, log=print) -> int:
    """Build ``tree`` from ``ref`` (and ``results_ref``), scrub, check, then write ``out``.
    Returns 0 when the zip was written (or would be, with ``out=None``), 1 on a FAIL."""
    if out is not None and out.exists():
        out.unlink()                         # never leave an older zip behind when this run stops
    if tree.exists() and any(tree.iterdir()):
        raise SystemExit(f"anon_export: {tree} is not empty")
    git_archive(ref, tree, repo=repo)
    if results_ref:
        with tempfile.TemporaryDirectory(prefix="anon_results.") as tmp:
            git_archive(results_ref, Path(tmp), [results_prefix], repo=repo)
            added, kept = overlay(Path(tmp) / results_prefix, tree / results_prefix)
        log(f"results from {results_ref}: added {added} file(s), kept {kept} from {ref} where both have one")
    dropped = drop_files(tree)
    moved = rename_paths(tree)
    n_comments = strip_tex_comments(tree)
    saved = {p.relative_to(tree).as_posix(): p.read_bytes() for p in tree.glob("data/repro/**/*.json*")
             if p.is_file() and not p.is_symlink()}
    changed = scrub_tree(tree, Scrubber(needles))
    resummed = resum_redacted_ids(tree, saved)
    findings = check_tree(tree, needles)
    fails = [f for f in findings if f.level == "FAIL"]
    warns = [f for f in findings if f.level == "WARN"]

    log(f"dropped {len(dropped)} file(s):")
    for d in dropped:
        log("  " + d)
    log(f"renamed {len(moved)} path(s):")
    for m in moved:
        log("  " + m)
    log(f"removed {n_comments} comment line(s) from paper/*.tex")
    if resummed:
        log("updated SHA256SUMS for redacted batch ids: " + ", ".join(resummed))
    total = Counter()
    for c in changed.values():
        total.update(c)
    log(f"scrubbed {len(changed)} file(s): " + ", ".join(f"{k} {v}" for k, v in sorted(total.items())))
    for rel in sorted(changed):
        log(f"  {rel}: " + ", ".join(f"{k} {v}" for k, v in sorted(changed[rel].items())))
    n_repo = sum(1 for p in tree.rglob("*") if p.is_file() and not p.is_symlink()
                 and REPO_NAME.encode() in p.read_bytes())
    log(f"kept the repo name '{REPO_NAME}' (package and CLI name) in {n_repo} file(s)")
    if warns:
        log(f"{len(warns)} warning(s):")
        for f in warns[:40]:
            log("  " + str(f))
    if fails:
        log(f"anon_export: FAIL, {len(fails)} finding(s); no zip written:")
        for f in fails[:60]:
            log("  " + str(f))
        return 1
    n = sum(1 for p in tree.rglob("*") if p.is_file())
    if out is None:
        log(f"check passed ({n} files); no zip requested")
        return 0
    write_zip(tree, out)
    log(f"wrote {out} ({n} files, {out.stat().st_size / 1e6:.1f} MB); check passed")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ref", default=os.environ.get("REF", "HEAD"))
    ap.add_argument("--results-ref", default=os.environ.get("RESULTS_REF") or None,
                    help="also take this ref's results/ (scrubbed the same way; the ref is only read)")
    ap.add_argument("--out", default=os.environ.get("OUT", "dist/code-anon.zip"))
    ap.add_argument("--tree", help="unpack here and keep it (must be empty or absent)")
    ap.add_argument("--no-zip", action="store_true", help="scrub and check only")
    ap.add_argument("--check-only", metavar="DIR", help="only run the checker on an existing tree")
    a = ap.parse_args(argv)
    needles = identity()
    if a.check_only:
        fs = check_tree(Path(a.check_only), needles)
        for f in fs:
            print(f)
        bad = sum(f.level == "FAIL" for f in fs)
        print(f"{bad} FAIL, {len(fs) - bad} WARN")
        return 1 if bad else 0
    out = None if a.no_zip else Path(a.out).resolve()
    if a.tree:
        return export(a.ref, out, Path(a.tree).resolve(), needles, a.results_ref)
    with tempfile.TemporaryDirectory(prefix="anon_export.") as tmp:
        return export(a.ref, out, Path(tmp) / "code", needles, a.results_ref)


if __name__ == "__main__":
    sys.exit(main())
