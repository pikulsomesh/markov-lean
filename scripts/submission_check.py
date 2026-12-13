#!/usr/bin/env python3
"""Check the paper against the ICML 2027 submission rules that a script can check.

    python scripts/submission_check.py                         # sources in paper/ only
    python scripts/submission_check.py --pdf paper/main.pdf    # also the built PDF
    python scripts/submission_check.py --format md > report.md
    python scripts/submission_check.py --print-identity        # the identifying strings it looks for

Prints one line per finding, ``PASS``, ``WARN``, ``FAIL`` or ``INFO``, with
``file:line`` details under it, and exits 1 when any check FAILs (0 otherwise).
Standard library only; the PDF checks use ``pdftotext``, ``pdfinfo`` and
``pdffonts`` (poppler-utils) when they are installed and are skipped otherwise.

What it checks (docs/submission.md has the full list and the manual items):

* main-body length from the PDF: pages before the first Impact / AI Disclosure /
  Acknowledgements / References heading, limit 8;
* anonymity: plain ``\\usepackage{icml2027}`` (no ``[preprint]``/``[accepted]``),
  the style file is present (else the build falls back to a non-anonymous
  article), and no author name, user name, e-mail, personal site, local path or
  repo name in text that prints (sources minus comments, and the PDF text);
* TODO notes that print, acknowledgements (FAIL before the camera-ready),
  synthetic-preview figures and red placeholders;
* the required Impact Statement and AI Disclosure Statement;
* abstract: one paragraph of 4 to 6 sentences;
* ``\\includegraphics`` widths (``\\columnwidth`` or ``\\textwidth``);
* fonts: no Type 3 (``pdffonts``);
* ``refs.bib``: capitals of proper nouns brace-protected in titles (WARN).

Identifying strings come from ``$ANON_STRINGS`` (comma- or newline-separated)
when set; otherwise from the repo: the author names in ``paper/main.tex``, and
the owner and repo of every ``github.com/<owner>/<repo>`` URL in tracked files.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE_LIMIT = 8

# Commands whose arguments the anonymous ICML build replaces with "Anonymous ..."
# (\author belongs to the article fallback, used only without icml2027.sty).
HIDDEN_WHEN_ANONYMOUS = ("icmlauthor", "icmlcorrespondingauthor", "icmlaffiliation", "author")

# Headings that end the main body (ICML: none of these count toward the limit).
END_OF_BODY = ("Impact Statement", "Impact Statements", "AI Disclosure Statement", "AI Use Statement", "Acknowledgements",
               "Acknowledgments", "Software and Data", "References")

# Proper nouns that bibtex would lowercase in a title unless braced.
BIB_PROPER_NOUNS = (
    "Lean", "Markov", "Mathlib", "Coq", "Isabelle", "HOL", "Metamath", "Mizar", "Flyspeck", "PCCA",
    "MSC", "LLM", "LLMs", "GPT", "Monte", "Carlo", "Chapman", "Kolmogorov", "Perron", "Bayesian",
    "Gaussian", "Euler", "Fourier", "Freiman", "Ruzsa", "Python", "DeepSeek", "LeanDojo", "miniF2F",
    "PutnamBench", "zbMATH", "Putnam", "AlphaProof", "Wikipedia", "English",
)

STYLE_OK_WIDTHS = {r"\columnwidth", r"\textwidth"}


# --------------------------------------------------------------------------- results


@dataclass
class Finding:
    level: str            # PASS, WARN, FAIL, INFO
    check: str
    message: str
    details: list[str] = field(default_factory=list)


class Report:
    def __init__(self) -> None:
        self.items: list[Finding] = []

    def add(self, level: str, check: str, message: str, details: list[str] | None = None) -> None:
        self.items.append(Finding(level, check, message, list(details or [])))

    @property
    def failed(self) -> bool:
        return any(f.level == "FAIL" for f in self.items)

    def counts(self) -> dict[str, int]:
        out = {k: 0 for k in ("PASS", "WARN", "FAIL", "INFO")}
        for f in self.items:
            out[f.level] += 1
        return out

    def text(self, max_details: int = 40) -> str:
        lines = []
        for f in self.items:
            lines.append(f"{f.level:<4}  {f.check}: {f.message}")
            for d in f.details[:max_details]:
                lines.append(f"        {d}")
            if len(f.details) > max_details:
                lines.append(f"        ... and {len(f.details) - max_details} more")
        c = self.counts()
        lines.append("")
        lines.append(f"{c['FAIL']} FAIL, {c['WARN']} WARN, {c['PASS']} PASS, {c['INFO']} INFO")
        return "\n".join(lines)

    def markdown(self, title: str = "Submission check", preamble: str = "", max_details: int = 60) -> str:
        icon = {"PASS": "PASS", "WARN": "WARN", "FAIL": "**FAIL**", "INFO": "INFO"}
        c = self.counts()
        out = [f"## {title}", ""]
        if preamble:
            out += [preamble, ""]
        out += [f"{c['FAIL']} FAIL, {c['WARN']} WARN, {c['PASS']} PASS, {c['INFO']} INFO", ""]
        for f in self.items:
            out.append(f"- {icon[f.level]} **{f.check}**: {_md_escape(f.message)}")
            for d in f.details[:max_details]:
                out.append(f"  - `{d.replace('`', '')}`")
            if len(f.details) > max_details:
                out.append(f"  - ... and {len(f.details) - max_details} more")
        return "\n".join(out) + "\n"


def _md_escape(s: str) -> str:
    return s.replace("|", "\\|")


# --------------------------------------------------------------------------- tex helpers


def strip_comments(line: str) -> str:
    """Drop a TeX comment: everything from the first unescaped %."""
    out = []
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line):
            out.append(line[i:i + 2])
            i += 2
            continue
        if ch == "%":
            break
        out.append(ch)
        i += 1
    return "".join(out)


def is_comment_only(line: str) -> bool:
    s = line.lstrip()
    return s.startswith("%")


def brace_arg(text: str, start: int) -> tuple[str, int] | None:
    """The {...} group starting at or after ``start`` (skipping spaces); (content, end index)."""
    i = start
    while i < len(text) and text[i] in " \t\n":
        i += 1
    if i >= len(text) or text[i] != "{":
        return None
    depth = 0
    for j in range(i, len(text)):
        c = text[j]
        if c == "\\":
            continue
        if c == "{" and (j == 0 or text[j - 1] != "\\"):
            depth += 1
        elif c == "}" and text[j - 1] != "\\":
            depth -= 1
            if depth == 0:
                return text[i + 1:j], j + 1
    return None


@dataclass
class TexLine:
    path: Path
    lineno: int
    raw: str
    code: str        # without comments, hidden-when-anonymous arguments blanked

    def where(self, root: Path) -> str:
        return f"{_rel(self.path, root)}:{self.lineno}"


def _rel(p: Path, root: Path) -> str:
    try:
        return str(p.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(p)


INPUT_RE = re.compile(r"\\(?:input|include)\s*\{([^}]+)\}")


NAMED_ONLY_RE = re.compile(r"\s*%\s*named-build-only:\s*(begin|end)\b")


def flatten(paper: Path, main: str = "main.tex") -> list["TexLine"]:
    """Lines of main.tex in document order, each \\input file spliced in after its line.

    Lines between ``% named-build-only: begin`` and ``% named-build-only: end`` belong to
    the named arXiv build (``make arxiv``) and are blanked, since the anonymous build
    never prints them.

    Every existing file is read once; ``#`` arguments (macro definitions) are not followed.
    """
    seen: set[Path] = set()
    out: list[TexLine] = []

    def visit(p: Path) -> None:
        if p in seen or not p.is_file():
            return
        seen.add(p)
        named_only = False  # lines between the markers print only in the named arXiv build
        for i, raw in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            marker = NAMED_ONLY_RE.match(raw)
            if marker:
                named_only = marker.group(1) == "begin"
            if named_only or marker:
                out.append(TexLine(p, i, raw, ""))
                continue
            code = _blank_hidden_args(strip_comments(raw))
            out.append(TexLine(p, i, raw, code))
            for m in INPUT_RE.finditer(strip_comments(raw)):
                name = m.group(1).strip()
                if "#" in name:
                    continue
                cand = paper / name
                if not cand.is_file() and cand.suffix != ".tex":
                    cand = cand.with_name(cand.name + ".tex")
                visit(cand.resolve())

    visit((paper / main).resolve())
    return out


def _blank_hidden_args(code: str) -> str:
    """Blank the arguments of commands the anonymous build hides (keeps columns)."""
    for cmd in HIDDEN_WHEN_ANONYMOUS:
        for m in list(re.finditer(r"\\" + cmd + r"(?![A-Za-z])", code)):
            pos = m.end()
            # up to two arguments (\icmlcorrespondingauthor{name}{email})
            for _ in range(2):
                got = brace_arg(code, pos)
                if not got:
                    break
                _, end = got
                code = code[:pos] + re.sub(r"[^\s{}]", " ", code[pos:end]) + code[end:]
                pos = end
    return code


def in_macro_definition(code: str) -> bool:
    return bool(re.search(r"\\(?:re)?newcommand|\\providecommand|\\def\\", code))


# --------------------------------------------------------------------------- identity


def _git_ls_files(root: Path) -> list[Path]:
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files"], capture_output=True, text=True,
                             check=True).stdout
        return [root / p for p in out.splitlines() if p]
    except (OSError, subprocess.CalledProcessError):
        return [p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts]


GITHUB_RE = re.compile(r"github\.com[/:]([A-Za-z0-9-]{1,39})/([A-Za-z0-9._-]+?)(?:\.git)?(?=[/\s)\]'\"`>#,]|$)")
NON_PERSONAL_OWNERS = {"actions", "leanprover", "leanprover-community", "deepseek-ai", "openai", "anthropics",
                       "lean-dojo", "facebookresearch", "google", "google-deepmind", "huggingface",
                       "trishullab", "openai", "deeptime-ml", "ggerganov", "ggml-org", "teorth",
                       "microsoft", "features", "orgs", "user-attachments", "astral-sh", "pypa"}


def identity_strings(root: Path) -> dict[str, list[str]]:
    """Identifying strings: {"names": [...], "users": [...], "repos": [...], "urls": [...]}.

    ``$ANON_STRINGS`` (comma/newline separated) replaces names+users when set.
    """
    names: list[str] = []
    users: list[str] = []
    repos: list[str] = []
    urls: list[str] = []
    main = root / "paper" / "main.tex"
    if main.is_file():
        text = "\n".join(strip_comments(l) for l in main.read_text(encoding="utf-8").splitlines())
        for cmd in ("icmlauthor", "icmlcorrespondingauthor", "author"):
            for m in re.finditer(r"\\" + cmd + r"(?![A-Za-z])", text):
                got = brace_arg(text, m.end())
                if not got:
                    continue
                name = re.split(r"\\\\|\\and|,", got[0])[0]
                name = re.sub(r"\\[A-Za-z]+|[{}]", " ", name)
                name = " ".join(name.split())
                if name and name.lower() not in ("anonymous", "todo") and name not in names:
                    names.append(name)
    for p in _git_ls_files(root):
        if p.suffix.lower() in {".pdf", ".png", ".jpg", ".parquet", ".npy", ".zip", ".gz", ".sty", ".bst"}:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for m in GITHUB_RE.finditer(text):
            owner, repo = m.group(1), m.group(2)
            if owner.lower() in NON_PERSONAL_OWNERS:
                continue
            # an owner counts as personal when it shares a name part with the author
            parts = [w.lower() for n in names for w in n.split() if len(w) >= 4]
            if parts and not any(w in owner.lower() for w in parts):
                continue
            if owner not in users:
                users.append(owner)
            if repo not in repos:
                repos.append(repo)
            url = f"github.com/{owner}/{repo}"
            if url not in urls:
                urls.append(url)
    env = os.environ.get("ANON_STRINGS")
    if env:
        extra = [s.strip() for s in re.split(r"[,\n]", env) if s.strip()]
        names, users = extra, []
    return {"names": names, "users": users, "repos": repos, "urls": urls}


def identity_needles(ident: dict[str, list[str]]) -> list[str]:
    """Case-insensitive substrings that must not print: full names, name parts, users, URLs."""
    needles: list[str] = []
    for n in ident["names"]:
        needles.append(n)
        needles += [w for w in n.split() if len(w) >= 4]
    needles += ident["users"]
    needles += [u for u in ident["urls"]]
    seen, out = set(), []
    for s in needles:
        if s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
PATH_RE = re.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+")
ANON_EMAIL = "anon.email@domain.com"


# --------------------------------------------------------------------------- source checks


def check_style(paper: Path, lines: list[TexLine], rep: Report) -> None:
    main = (paper / "main.tex").resolve()
    uses = [l for l in lines if l.path == main and re.search(r"\\usepackage\s*(\[[^\]]*\])?\s*\{icml2027\}", l.code)]
    if not uses:
        rep.add("FAIL", "anonymity/style", "main.tex never loads \\usepackage{icml2027}, so the build is not anonymous")
        return
    bad = []
    for l in uses:
        m = re.search(r"\\usepackage\s*\[([^\]]*)\]\s*\{icml2027\}", l.code)
        opts = [o.strip() for o in m.group(1).split(",")] if m else []
        if any(o in ("preprint", "accepted") for o in opts):
            bad.append(f"{l.where(paper.parent)}: {l.code.strip()}")
    if bad:
        rep.add("FAIL", "anonymity/style", "icml2027 loaded with [preprint] or [accepted]: the PDF shows the authors", bad)
    else:
        rep.add("PASS", "anonymity/style", "plain \\usepackage{icml2027} (anonymous submission build)",
                [l.where(paper.parent) for l in uses])
    if not (paper / "icml2027.sty").is_file():
        rep.add("FAIL", "anonymity/style", "paper/icml2027.sty is missing: main.tex falls back to the article "
                "class, which prints the author block")
    hidden = [l for l in lines if l.path == main and re.search(r"\\(" + "|".join(HIDDEN_WHEN_ANONYMOUS) + r")(?![A-Za-z])",
                                                                  strip_comments(l.raw))]
    if hidden:
        rep.add("INFO", "anonymity/author block", "author details sit only in commands the anonymous build hides "
                "(\\icmlauthor, \\icmlcorrespondingauthor, \\icmlaffiliation; \\author is the article fallback)",
                [l.where(paper.parent) for l in hidden])


def check_identity(paper: Path, lines: list[TexLine], needles: list[str], repos: list[str], rep: Report) -> None:
    root = paper.parent
    hits, comment_hits = [], []
    for l in lines:
        code_low = l.code.lower()
        for s in needles:
            if s.lower() in code_low:
                hits.append(f"{l.where(root)}: '{s}' in: {l.code.strip()[:100]}")
        for m in EMAIL_RE.finditer(l.code):
            if m.group(0) != ANON_EMAIL:
                hits.append(f"{l.where(root)}: e-mail {m.group(0)}")
        for m in PATH_RE.finditer(l.code):
            hits.append(f"{l.where(root)}: local path {m.group(0)}")
        for repo in repos:
            if re.search(r"(?<![\w-])" + re.escape(repo) + r"(?![\w-])", l.code, re.I):
                hits.append(f"{l.where(root)}: repo name '{repo}' in: {l.code.strip()[:100]}")
        # comments: never printed, but they travel with any source upload (arXiv, supplementary)
        comment = l.raw[len(strip_comments(l.raw)):]
        if comment and any(s.lower() in comment.lower() for s in needles):
            comment_hits.append(l.where(root))
    if hits:
        rep.add("FAIL", "anonymity/text", f"{len(hits)} identifying string(s) in text that prints", hits)
    else:
        what = ", ".join(needles + repos) if needles or repos else "(no identifying strings found)"
        rep.add("PASS", "anonymity/text", f"no identifying strings in printed source text (looked for: {what}; "
                "e-mails; local paths)")
    if comment_hits:
        rep.add("INFO", "anonymity/comments", f"{len(comment_hits)} TeX comment line(s) name the author; they do not "
                "print, but strip them before uploading sources anywhere anonymous", comment_hits)


def check_todos(paper: Path, lines: list[TexLine], rep: Report) -> None:
    root = paper.parent
    todo_def = next((l for l in lines if re.search(r"command\s*\{?\\todo\}?", l.code)), None)
    prints = True
    if todo_def is not None:
        body = todo_def.code.split("]", 1)[-1] if "]" in todo_def.code else todo_def.code
        prints = "#1" in body
    found = []
    for l in lines:
        if in_macro_definition(l.code):
            continue
        for m in re.finditer(r"\\todo\s*\{", l.code):
            found.append(f"{l.where(root)}: {l.code[m.start():].strip()[:110]}")
        if re.search(r"\bTODO\b", re.sub(r"\\todo\s*\{", "", l.code)):
            found.append(f"{l.where(root)}: {l.code.strip()[:110]}")
    if not found:
        rep.add("PASS", "todo", "no TODO notes in printed text")
    elif prints:
        rep.add("FAIL", "todo", f"{len(found)} TODO note(s) would print in the PDF", found)
    else:
        rep.add("WARN", "todo", f"{len(found)} TODO note(s) in the text; \\todo is defined to print nothing, "
                "but the sentences around them may still read as unfinished", found)
    tbd = [l.where(root) for l in lines if not in_macro_definition(l.code) and re.search(r"\\tbd(?![A-Za-z])", l.code)]
    if tbd:
        rep.add("WARN", "placeholders", f"{len(tbd)} line(s) use \\tbd (a red dash for a number still waiting on a run)", tbd)


MAYBE_RE = re.compile(r"\\(?:maybefigure|maybetable|resultstable)\s*\{([^}]+)\}|\\lettered\s*\{[^}]*\}\s*\{([^}]+)\}")


def check_previews(paper: Path, rep: Report, lines: list["TexLine"] | None = None) -> None:
    """Flag previews that would print. With ``lines`` (the flattened source), only stems the paper names in a
    \\maybefigure, \\maybetable, \\resultstable or \\lettered count, plus the results macros; a preview no section uses never prints."""
    prev = paper / "figures" / "preview"
    figs = paper / "figures"
    snap = paper / "snapshot"   # the committed copy a fresh clone builds from (scripts/paper_snapshot.sh)
    named = None if lines is None else {n for l in lines for m in MAYBE_RE.findall(l.code) for n in m if n} | {"results_macros"}

    def real(name: str) -> bool:
        return (figs / name).is_file() or (snap / name).is_file()

    if prev.is_dir() and any(prev.iterdir()):
        used = sorted(p.stem for p in prev.glob("*.pdf")
                      if not real(p.name) and (named is None or p.stem in named))
        tables = sorted(p.stem for p in prev.glob("*.tex")
                        if not real(p.name) and (named is None or p.stem in named))
        details = [f"figure preview in use: {n}" for n in used] + [f"table/macros preview in use: {n}" for n in tables]
        if details:
            rep.add("FAIL", "placeholders", f"{len(details)} synthetic preview(s) would print in place of results "
                    "(paper/figures/preview/; delete the folder before submitting)", details)
        else:
            rep.add("WARN", "placeholders", "paper/figures/preview/ still exists, though every item has a real version")
    else:
        rep.add("PASS", "placeholders", "no synthetic previews in use")


def check_ack(paper: Path, lines: list[TexLine], rep: Report) -> None:
    hits = [l.where(paper.parent) for l in lines
            if re.search(r"\\section\*?\s*\{\s*Acknowledg|\\begin\s*\{ack(nowledg\w*)?\}", l.code, re.I)]
    if hits:
        rep.add("FAIL", "acknowledgements", "acknowledgements present; leave them out until the camera-ready", hits)
    else:
        rep.add("PASS", "acknowledgements", "no acknowledgements section")


def check_statements(paper: Path, lines: list[TexLine], rep: Report) -> None:
    root = paper.parent
    bib_line = next((i for i, l in enumerate(lines) if re.search(r"\\bibliography\s*\{", l.code)), None)
    for name, pat in (("Impact Statement", r"Impact\s+Statements?"), ("AI Disclosure Statement", r"AI\s+(?:Disclosure|Use)\s+Statement")):
        idx = next((i for i, l in enumerate(lines) if re.search(r"\\section(\*?)\s*\{\s*" + pat + r"\s*\}", l.code)), None)
        if idx is None:
            rep.add("FAIL", "statements", f"no \\section*{{{name}}}; ICML 2027 requires it")
            continue
        l = lines[idx]
        msg = f"{name} present"
        level = "PASS"
        notes = [l.where(root)]
        if not re.search(r"\\section\*", l.code):
            level, msg = "WARN", f"{name} is numbered; ICML asks for an unnumbered \\section*"
        if bib_line is not None and idx > bib_line:
            level, msg = "WARN", f"{name} comes after \\bibliography; ICML puts it before the references"
        rep.add(level, "statements", msg, notes)


SENTENCE_PROTECT = ("e.g.", "i.e.", "et al.", "etc.", "vs.", "cf.", "Fig.", "Eq.", "Sec.", "approx.", "resp.", "w.r.t.")


def latex_to_text(s: str) -> str:
    s = re.sub(r"\\(?:cite[pt]?|citep|citet|ref|eqref|label)\s*\{[^}]*\}", "", s)
    s = re.sub(r"\\res[A-Za-z]+\s*(\{\})?", "0", s)          # results macros print a number
    s = re.sub(r"\\%", "%", s)
    s = re.sub(r"~", " ", s)
    s = re.sub(r"\\[A-Za-z]+\*?", " ", s)
    s = re.sub(r"[{}$]", "", s)
    return " ".join(s.split())


def count_sentences(text: str) -> int:
    t = text
    for abbr in SENTENCE_PROTECT:
        t = t.replace(abbr, abbr.replace(".", "<dot>"))
    t = re.sub(r"(\d)\.(\d)", r"\1<dot>\2", t)
    parts = [p for p in re.split(r"(?<=[.!?])[\")\]]*\s+(?=[A-Z(\[\"0-9\\])", t.strip()) if p.strip()]
    return len(parts)


def abstract_source(paper: Path) -> tuple[str, Path] | None:
    main = paper / "main.tex"
    text = main.read_text(encoding="utf-8")
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", text, re.S)
    if not m:
        return None
    body = m.group(1)
    src = main
    inp = INPUT_RE.search("\n".join(strip_comments(l) for l in body.splitlines()))
    if inp:
        p = paper / inp.group(1)
        p = p if p.suffix == ".tex" else p.with_name(p.name + ".tex")
        if p.is_file():
            body, src = p.read_text(encoding="utf-8"), p
    # comment-only lines vanish in TeX (they make no paragraph break)
    kept = [strip_comments(l) for l in body.splitlines() if not is_comment_only(l)]
    return "\n".join(kept), src


def check_abstract(paper: Path, rep: Report) -> None:
    got = abstract_source(paper)
    if got is None:
        rep.add("FAIL", "abstract", "no abstract environment found in main.tex")
        return
    body, src = got
    paras = [p for p in re.split(r"\n\s*\n|\\par(?![A-Za-z])", body) if p.strip()]
    text = latex_to_text(body)
    n = count_sentences(text)
    where = _rel(src, paper.parent)
    words = len(text.split())
    if len(paras) > 1:
        rep.add("WARN", "abstract", f"{len(paras)} paragraphs in {where}; ICML asks for one")
    if 4 <= n <= 6:
        rep.add("PASS", "abstract", f"{n} sentences, {words} words ({where}; results macros counted as numbers)")
    else:
        rep.add("FAIL", "abstract", f"{n} sentences ({where}); ICML asks for 4 to 6")


def check_widths(paper: Path, lines: list[TexLine], rep: Report) -> None:
    root = paper.parent
    bad, ok = [], 0
    for l in lines:
        if in_macro_definition(l.code) or "#" in l.code:
            continue
        for m in re.finditer(r"\\includegraphics\s*\[([^\]]*)\]", l.code):
            wm = re.search(r"width\s*=\s*([^,\]]+)", m.group(1))
            w = wm.group(1).strip() if wm else "(no width)"
            if w in STYLE_OK_WIDTHS:
                ok += 1
            else:
                bad.append(f"{l.where(root)}: width={w}")
        for m in re.finditer(r"\\includegraphics\s*\{", l.code):
            bad.append(f"{l.where(root)}: no width")
        for m in re.finditer(r"\\maybefigure\s*\{[^}]*\}\s*\{([^}]*)\}", l.code):
            w = m.group(1).strip()
            if w in STYLE_OK_WIDTHS:
                ok += 1
            else:
                bad.append(f"{l.where(root)}: \\maybefigure width {w}")
    if bad:
        rep.add("WARN", "figure widths", f"{len(bad)} figure(s) not at \\columnwidth or \\textwidth (text gets "
                "rescaled; README: draw at print width)", bad)
    else:
        rep.add("PASS", "figure widths", f"all {ok} figure inclusions at \\columnwidth or \\textwidth")


def bib_entries(text: str):
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text):
        kind = m.group(1).lower()
        if kind in ("comment", "string", "preamble"):
            continue
        start = m.end()
        depth, i = 1, start
        while i < len(text) and depth:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        yield m.group(2), text[start:i - 1], text.count("\n", 0, m.start()) + 1


def bib_field(body: str, name: str) -> str | None:
    m = re.search(r"(?<![A-Za-z])" + name + r"\s*=\s*", body, re.I)
    if not m:
        return None
    i = m.end()
    if i < len(body) and body[i] == "{":
        got = brace_arg(body, i)
        return got[0] if got else None
    if i < len(body) and body[i] == '"':
        j = body.find('"', i + 1)
        return body[i + 1:j]
    return None


def unprotected_words(title: str) -> list[str]:
    """Words of a title that bibtex's change.case$ would lowercase."""
    out, depth, buf = [], 0, []
    chunks = []
    for ch in title:
        if ch == "{":
            if depth == 0 and buf:
                chunks.append("".join(buf))
                buf = []
            depth += 1
            if depth == 1:
                chunks.append(" \x00 ")      # protected group
            continue
        if ch == "}":
            depth -= 1
            continue
        if depth == 0:
            buf.append(ch)
    chunks.append("".join(buf))
    text = "".join(chunks)
    # first word of the title and first word after ": " keep their case
    first = True
    for tok in re.finditer(r"\S+", text):
        w = tok.group(0)
        prev = text[:tok.start()].rstrip()
        keep = first or prev.endswith(":")
        first = False
        word = re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9+]+$", "", w)
        if not word or word == "\x00" or keep:
            continue
        out.append(word)
    return out


def check_bib(paper: Path, rep: Report) -> None:
    bib = paper / "refs.bib"
    if not bib.is_file():
        rep.add("WARN", "bib", "paper/refs.bib not found")
        return
    text = bib.read_text(encoding="utf-8")
    nouns = set(BIB_PROPER_NOUNS)
    issues = []
    n = 0
    for key, body, line in bib_entries(text):
        title = bib_field(body, "title")
        if title is None:
            continue
        n += 1
        for w in unprotected_words(title):
            base = w.split("-")
            flagged = [p for p in base if p in nouns or re.search(r"[a-z][A-Z]|^[A-Z]{2,}", p)]
            if flagged:
                issues.append(f"refs.bib:{line} {key}: '{w}' would be lowercased; brace it as {{{w}}}")
    if issues:
        rep.add("WARN", "bib", f"{len(issues)} title word(s) need brace protection", issues)
    else:
        rep.add("PASS", "bib", f"{n} titles: proper nouns and acronyms are brace-protected")


# --------------------------------------------------------------------------- PDF checks


def _run(cmd: list[str]) -> str | None:
    if shutil.which(cmd[0]) is None:
        return None
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=120).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return None


def pdf_pages(pdf: Path) -> list[str] | None:
    out = _run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"])
    if out is None:
        return None
    pages = out.split("\f")
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


def body_length(pages: list[str]) -> tuple[float, int, str] | None:
    """(estimated main-body pages, 1-based page of the first end-of-body heading, heading)."""
    pat = re.compile(r"^\s*(" + "|".join(re.escape(h) for h in END_OF_BODY) + r")\s*$", re.M)
    for i, page in enumerate(pages):
        # drop the line-number gutter (lines that are only a number) before measuring
        text = "\n".join(l for l in page.splitlines() if not re.fullmatch(r"\s*\d{1,3}\s*", l))
        m = pat.search(text)
        if m:
            frac = m.start() / max(len(text), 1)
            return i + frac, i + 1, m.group(1)
    return None


def check_pdf(pdf: Path, paper: Path, needles: list[str], repos: list[str], rep: Report) -> None:
    if not pdf.is_file():
        rep.add("FAIL", "pdf", f"{pdf} not found")
        return
    pages = pdf_pages(pdf)
    if pages is None:
        rep.add("WARN", "pdf", "pdftotext not installed; PDF checks skipped (install poppler-utils)")
        return
    rep.add("INFO", "pdf", f"{pdf} has {len(pages)} pages")

    # staleness: sources committed after the PDF was built
    info = _run(["pdfinfo", str(pdf)]) or ""
    built = re.search(r"^CreationDate:\s*(.+)$", info, re.M)
    last = _run(["git", "-C", str(paper.parent), "log", "-1", "--format=%cI", "--", "paper/main.tex",
                 "paper/sections", "paper/macros.tex", "paper/refs.bib", "paper/figures"])
    if built and last and last.strip():
        try:
            b = _dt.datetime.strptime(built.group(1).strip().replace(" UTC", ""), "%a %b %d %H:%M:%S %Y")
            b = b.replace(tzinfo=_dt.timezone.utc)
            s = _dt.datetime.fromisoformat(last.strip())
            if s > b:
                rep.add("WARN", "pdf/stale", f"PDF built {b:%Y-%m-%d %H:%M} UTC, but paper sources were committed "
                        f"later ({s.astimezone(_dt.timezone.utc):%Y-%m-%d %H:%M} UTC); the PDF findings may be out of date")
        except ValueError:
            pass
    author = re.search(r"^Author:\s*(.*)$", info, re.M)
    if author:
        a = author.group(1).strip()
        if a and a != "Anonymous Authors":
            rep.add("FAIL", "pdf/metadata", f"PDF Author metadata is '{a}' (anonymous build sets 'Anonymous Authors')")
        else:
            rep.add("PASS", "pdf/metadata", f"PDF Author metadata: '{a or '(empty)'}'")

    # length
    got = body_length(pages)
    if got is None:
        rep.add("WARN", "page limit", f"no Impact/AI Disclosure/References heading found in the PDF text; "
                f"{len(pages)} pages in total")
    else:
        est, page, heading = got
        msg = (f"main body is about {est:.1f} pages ('{heading}' starts on page {page}, "
               f"{(est - (page - 1)) * 100:.0f}% into it in reading order); limit {PAGE_LIMIT}")
        if est > PAGE_LIMIT + 0.02:
            rep.add("FAIL", "page limit", msg)
        elif est > PAGE_LIMIT - 0.25:
            rep.add("WARN", "page limit", msg + " (close to the limit; check by eye)")
        else:
            rep.add("PASS", "page limit", msg)

    # anonymity in the printed text
    hits = []
    for i, page in enumerate(pages, 1):
        low = page.lower()
        for s in needles:
            if s.lower() in low:
                hits.append(f"page {i}: '{s}'")
        for m in EMAIL_RE.finditer(page):
            if m.group(0) != ANON_EMAIL:
                hits.append(f"page {i}: e-mail {m.group(0)}")
        for m in PATH_RE.finditer(page):
            hits.append(f"page {i}: local path {m.group(0)}")
        for repo in repos:
            if re.search(r"(?<![\w-])" + re.escape(repo) + r"(?![\w-])", page, re.I):
                hits.append(f"page {i}: repo name '{repo}'")
    if hits:
        rep.add("FAIL", "pdf/anonymity", f"{len(hits)} identifying string(s) in the PDF text", hits)
    else:
        rep.add("PASS", "pdf/anonymity", "no identifying strings in the PDF text")
    full = "\n".join(pages)
    if "Anonymous Authors" in full or "Under review by the International Conference on Machine Learning" in full:
        rep.add("PASS", "pdf/anonymity", "PDF shows the anonymous author block / under-review notice")
    else:
        rep.add("FAIL", "pdf/anonymity", "PDF has neither 'Anonymous Authors' nor the under-review notice; "
                "was it built with [preprint] or [accepted]?")

    # leftovers that print
    left = []
    for i, page in enumerate(pages, 1):
        flat = " ".join(page.split())
        for m in re.finditer(r"\[TODO[^\]]{0,80}\]?", flat):
            left.append(f"page {i}: {m.group(0)[:90]}")
        for phrase in ("synthetic preview", "not rendered yet"):
            k = flat.count(phrase)
            if k:
                left.append(f"page {i}: '{phrase}' x{k}")
    if left:
        rep.add("FAIL", "pdf/leftovers", f"{len(left)} TODO note(s) or placeholder(s) printed in the PDF", left)
    else:
        rep.add("PASS", "pdf/leftovers", "no TODO notes or placeholders in the PDF text")
    if re.search(r"^\s*Acknowledge?ments\s*$", full, re.M):
        rep.add("FAIL", "pdf/acknowledgements", "an Acknowledgements heading prints in the PDF")
    for name, pat in (("Impact Statement", r"Impact Statement"), ("AI Disclosure Statement", r"AI (?:Disclosure|Use) Statement")):
        if not re.search(r"^\s*" + pat + r"s?\s*$", full, re.M):
            rep.add("FAIL", "pdf/statements", f"no '{name}' heading in the PDF text")

    # fonts
    fonts = _run(["pdffonts", str(pdf)])
    if fonts is None:
        rep.add("WARN", "fonts", "pdffonts not installed; Type 3 check skipped")
    else:
        rows = fonts.splitlines()[2:]
        t3 = [r.split()[0] for r in rows if " Type 3 " in r]
        unemb = []
        dash = fonts.splitlines()[1] if len(fonts.splitlines()) > 1 else ""
        cols = [m.span() for m in re.finditer(r"-+", dash)]
        if len(cols) >= 4:
            s, e = cols[3]
            unemb = [r[:cols[0][1]].strip() for r in rows if r[s:e].strip() == "no"]
        if t3:
            rep.add("FAIL", "fonts", f"{len(t3)} Type 3 font(s); ICML asks for Type 1 (see figures.save_pdf)", t3)
        else:
            rep.add("PASS", "fonts", f"no Type 3 fonts ({len(rows)} fonts)")
        if unemb:
            rep.add("WARN", "fonts", f"{len(unemb)} font(s) not embedded", unemb)


# --------------------------------------------------------------------------- main


def run(paper: Path, pdf: Path | None) -> Report:
    rep = Report()
    paper = paper.resolve()
    root = paper.parent
    lines = flatten(paper)
    if not lines:
        rep.add("FAIL", "sources", f"{paper / 'main.tex'} not found")
        return rep
    files = sorted({l.path for l in lines})
    ident = identity_strings(root)
    needles = identity_needles(ident)
    rep.add("INFO", "sources", f"{len(files)} .tex files reach the PDF from main.tex")
    check_style(paper, lines, rep)
    check_identity(paper, lines, needles, ident["repos"], rep)
    check_todos(paper, lines, rep)
    check_previews(paper, rep, lines)
    check_ack(paper, lines, rep)
    check_statements(paper, lines, rep)
    check_abstract(paper, rep)
    check_widths(paper, lines, rep)
    check_bib(paper, rep)
    if pdf is not None:
        check_pdf(pdf.resolve(), paper, needles, ident["repos"], rep)
    else:
        rep.add("INFO", "pdf", "no --pdf given: page count, PDF text and font checks skipped")
    return rep


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("paper", nargs="?", default=str(ROOT / "paper"), help="the paper folder (default: paper/)")
    ap.add_argument("--pdf", help="a built PDF to check as well (e.g. paper/main.pdf)")
    ap.add_argument("--format", choices=("text", "md"), default="text")
    ap.add_argument("--title", default="Submission check", help="heading for --format md")
    ap.add_argument("--note", default="", help="a line printed under the heading in --format md")
    ap.add_argument("--print-identity", action="store_true",
                    help="print the identifying strings (one per line: kind<TAB>string) and exit")
    args = ap.parse_args(argv)
    paper = Path(args.paper)
    if args.print_identity:
        ident = identity_strings(paper.resolve().parent)
        for kind in ("names", "users", "urls", "repos"):
            for s in ident[kind]:
                print(f"{kind}\t{s}")
        return 0
    rep = run(paper, Path(args.pdf) if args.pdf else None)
    if args.format == "md":
        print(rep.markdown(args.title, args.note))
    else:
        print(rep.text())
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
