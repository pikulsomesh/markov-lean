#!/usr/bin/env python3
"""List every number typed by hand in the paper's prose, and look for where it came from.

    python scripts/numbers_audit.py                                   # results/ and /mnt/project-files/results/
    python scripts/numbers_audit.py --results results --results ~/markov_lean_results
    python scripts/numbers_audit.py --out results/submission/numbers_audit.md

Numbers that reach the PDF through ``results.tex`` macros (``\\resMacroNMI`` and
so on) are written by ``markov-lean paper`` and are not listed. Everything else
typed as digits in ``paper/sections/*.tex`` and ``paper/appendix_drafts/*.tex``
(both print: ``sections/appendix.tex`` inputs the drafts; comments, labels,
references, citations, file names in ``\\texttt``, figure widths and display
equations dropped) is listed with ``file:line`` and the words around it.

Each decimal and percentage is then looked up in the result files (``.json``,
``.jsonl``, ``.csv``, ``.md``, ``.tex``, ``.txt``, ``.yaml``) under every
``--results`` folder and in ``configs/``: a number matches a value that rounds to
it at the precision it is printed with (a percentage also matches a fraction
times 100). A TeX comment above the number that names a ``results/...`` path
counts as its claimed source and is searched first. The verdicts:

* ``claimed``   found in the file or folder a nearby comment names;
* ``found``     found somewhere under the results (``hits`` says in how many files;
  a common value found in many files is weak evidence);
* ``config``    found only in ``configs/`` (a setting, not a result);
* ``NOT FOUND`` no source found: check it by hand before submitting;
* integers under 100, years and version numbers are listed but not looked up.

Heuristic by design: it finds where a number could have come from, not that it
did. Files larger than ``--max-bytes`` (per-proof tables) are skipped, and the
report says which. Standard library only.
"""

from __future__ import annotations

import argparse
import bisect
import datetime as _dt
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RESULTS = [ROOT / "results", Path("/mnt/project-files/results")]
SOURCE_SUFFIXES = {".json", ".jsonl", ".csv", ".md", ".tex", ".txt", ".yaml", ".yml", ".tsv"}
SKIP_DIR_PARTS = {"submission", ".git", "__pycache__"}

# commands whose arguments are names, not prose
SKIP_ARG_CMDS = ("label", "ref", "eqref", "autoref", "cref", "Cref", "cite", "citep", "citet", "citealp", "citeauthor",
                 "input", "include", "includegraphics", "maybefigure", "maybetable", "resultstable", "texttt", "url",
                 "href", "begin", "end", "setlength", "vspace", "hspace", "vskip", "hskip", "IfFileExists",
                 "detokenize", "bibliography", "bibliographystyle", "usepackage", "fbox", "parbox", "rule")
DISPLAY_ENVS = ("equation", "equation*", "align", "align*", "gather", "gather*", "multline", "eqnarray", "displaymath",
                "algorithmic")
VERSION_WORDS = {"lean", "haiku", "sonnet", "opus", "claude", "msc", "benchmark", "python", "icml", "gpt", "qwen",
                 "deepseek-prover-v", "llama", "version", "v", "neurips", "iclr", "pcca"}

NUM_RE = re.compile(
    r"(?<![\w.\\])"                                    # not part of a word, a decimal or a macro
    r"(\d{1,3}(?:(?:\{,\}|,)\d{3})+(?!\d)|\d+(?:\.\d+)?)"  # 8,423 / 8{,}423 / 0.78 / 17
    r"(?![\w])"
)


def strip_comment(line: str) -> tuple[str, str]:
    """(code, comment) of a TeX line."""
    i = 0
    while i < len(line):
        if line[i] == "\\":
            i += 2
            continue
        if line[i] == "%":
            return line[:i], line[i + 1:]
        i += 1
    return line, ""


def _blank_group(text: str, start: int) -> str:
    """Blank (with spaces) the {...} or [...] groups that follow ``start``."""
    i = start
    while True:
        while i < len(text) and text[i] in " \t*":
            i += 1
        if i >= len(text) or text[i] not in "{[":
            return text
        open_, close = text[i], "}" if text[i] == "{" else "]"
        depth, j = 0, i
        while j < len(text):
            if text[j] == "\\":
                j += 2
                continue
            if text[j] == open_:
                depth += 1
            elif text[j] == close:
                depth -= 1
                if depth == 0:
                    break
            j += 1
        text = text[:i] + " " * (min(j, len(text) - 1) - i + 1) + text[j + 1:]
        i = j + 1


def prose_code(code: str) -> str:
    """Blank arguments of name-like commands, keeping columns (so offsets still map to the line)."""
    for cmd in SKIP_ARG_CMDS:
        for m in list(re.finditer(r"\\" + cmd + r"(?![A-Za-z])", code)):
            code = code[:m.start()] + " " * (m.end() - m.start()) + _blank_group(code, m.end())[m.end():]
    code = re.sub(r"\\\\\[[^\]]*\]", lambda m: " " * len(m.group(0)), code)          # \\[-1pt]
    code = re.sub(r"width\s*=\s*[^,\]}]+", lambda m: " " * len(m.group(0)), code)
    code = re.sub(r"\\begin\{[^}]*\}\[[^\]]*\]", lambda m: " " * len(m.group(0)), code)
    code = re.sub(r"\\[A-Za-z]+", lambda m: " " * len(m.group(0)), code)               # other macro names
    return code


@dataclass
class Number:
    file: str
    line: int
    text: str            # as printed, e.g. "0.78", "8,423"
    value: float
    decimals: int
    kind: str            # decimal, percent, integer, year, version
    context: str
    claims: list[str] = field(default_factory=list)
    verdict: str = ""
    where: str = ""
    hits: int = 0


def tidy(s: str) -> str:
    s = re.sub(r"\\(?:cite[pt]?|ref|eqref|label)\{[^}]*\}", "", s)
    s = s.replace("\\%", "%").replace("~", " ").replace("{,}", ",")
    s = re.sub(r"\\(res[A-Za-z]+)(\{\})?", r"<\1>", s)
    s = re.sub(r"\\[A-Za-z]+\*?", " ", s)
    s = re.sub(r"[{}$]", "", s)
    return " ".join(s.split())


def context_window(lines: list[str], idx: int, token: str, width: int = 7) -> str:
    """About ``width`` words either side of ``token`` on line ``idx``, borrowing from neighbours."""
    before = tidy(" ".join(strip_comment(l)[0] for l in lines[max(0, idx - 1):idx]))
    here = tidy(strip_comment(lines[idx])[0])
    after = tidy(" ".join(strip_comment(l)[0] for l in lines[idx + 1:idx + 2]))
    words = (before + " " + here + " " + after).split()
    tok = tidy(token)
    offset = len(before.split())
    pos = next((i for i in range(offset, len(words)) if tok in words[i]), offset)
    lo, hi = max(0, pos - width), min(len(words), pos + width + 1)
    return ("... " if lo else "") + " ".join(words[lo:hi]) + (" ..." if hi < len(words) else "")


CLAIM_RE = re.compile(r"results/[A-Za-z0-9_./<>*-]+")


def claims_near(lines: list[str], idx: int) -> list[str]:
    """results/... paths named in comments of the paragraph around line ``idx`` and in the file's header."""
    lo = idx
    while lo > 0 and lines[lo - 1].strip() and idx - lo < 25:
        lo -= 1
    hi = idx
    while hi + 1 < len(lines) and lines[hi + 1].strip() and hi - idx < 8:
        hi += 1
    out: list[str] = []
    for j in list(range(lo, hi + 1)) + list(range(0, min(12, len(lines)))):
        _, comment = strip_comment(lines[j])
        for m in CLAIM_RE.finditer(comment):
            p = m.group(0).rstrip(".,;:)")
            if p not in out:
                out.append(p)
    return out


def extract(sections: list[Path], root: Path) -> list[Number]:
    out: list[Number] = []
    for path in sections:
        lines = path.read_text(encoding="utf-8").splitlines()
        rel = _rel(path, root)
        in_display = 0
        for i, raw in enumerate(lines):
            code, _ = strip_comment(raw)
            # display maths, tables built by hand, algorithms: constants and layout, not claims
            for env in DISPLAY_ENVS:
                if re.search(r"\\begin\{" + re.escape(env) + r"\}", code):
                    in_display += 1
            ended = sum(1 for env in DISPLAY_ENVS if re.search(r"\\end\{" + re.escape(env) + r"\}", code))
            if in_display:
                in_display = max(0, in_display - ended)
                continue
            code = re.sub(r"\\\[.*?\\\]", lambda m: " " * len(m.group(0)), code)
            prose = prose_code(code)
            for m in NUM_RE.finditer(prose):
                tok = m.group(1)
                text = tok.replace("{,}", ",")
                plain = text.replace(",", "")
                value = float(plain)
                decimals = len(plain.split(".")[1]) if "." in plain else 0
                after = code[m.end():m.end() + 3]
                pm = re.search(r"([A-Za-z][A-Za-z-]*)[ ~-]*$", code[:m.start()])
                prev = pm.group(1).lower() if pm else ""
                if after.startswith("\\%"):
                    kind = "percent"
                elif prev in VERSION_WORDS or code[max(0, m.start() - 1):m.start()] in ("v", "V"):
                    kind = "version"
                elif decimals == 0 and 1900 <= value <= 2099 and "," not in text:
                    kind = "year"
                elif decimals:
                    kind = "decimal"
                else:
                    kind = "integer"
                out.append(Number(rel, i + 1, text, value, decimals, kind, context_window(lines, i, tok),
                                  claims_near(lines, i)))
    return out


def _rel(p: Path, root: Path) -> str:
    try:
        return str(p.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(p)


# --------------------------------------------------------------------------- sources


TOKEN_RE = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


class Index:
    """Every numeric value in the source files, sorted, with the files it came from."""

    def __init__(self) -> None:
        self.files: list[Path] = []
        self.labels: list[str] = []
        self.is_config: list[bool] = []
        self.skipped: list[tuple[str, int]] = []
        self._pairs: list[tuple[float, int]] = []
        self.values: list[float] = []
        self.ids: list[int] = []
        self.exact: dict[str, set[int]] = defaultdict(set)   # printed text (<= 4 decimals) -> files
        self.lines: list[dict[str, list[int]]] = []          # per file: printed text -> line numbers

    def add_tree(self, base: Path, label: str, max_bytes: int, config: bool = False, max_rows: int = 500) -> None:
        if not base.exists():
            return
        paths = [base] if base.is_file() else sorted(base.rglob("*"))
        for p in paths:
            if not p.is_file() or p.suffix.lower() not in SOURCE_SUFFIXES:
                continue
            if SKIP_DIR_PARTS & set(p.relative_to(base).parts if base.is_dir() else ()):
                continue
            size = p.stat().st_size
            if size > max_bytes:
                self.skipped.append((f"{label}/{p.relative_to(base)}", size))
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if p.suffix.lower() in (".csv", ".tsv") and text.count("\n") > max_rows:
                # one row per proof or per step: aggregates are not printed there, and its
                # thousands of values would match any two-digit number by chance
                self.skipped.append((f"{label}/{p.relative_to(base)}", size))
                continue
            fid = len(self.files)
            self.files.append(p)
            self.labels.append(f"{label}/{p.relative_to(base)}" if base.is_dir() else label)
            self.is_config.append(config)
            where: dict[str, list[int]] = defaultdict(list)
            for ln, line in enumerate(text.splitlines()):
                for tok in TOKEN_RE.findall(line):
                    t = tok.lstrip("-")
                    if "e" not in t.lower() and len(t.split(".")[1] if "." in t else "") <= 4:
                        where[t].append(ln)
            self.lines.append(dict(where))
            for t in where:
                self.exact[t].add(fid)
            for tok in set(TOKEN_RE.findall(text)):
                try:
                    v = abs(float(tok))
                except ValueError:
                    continue
                self._pairs.append((v, fid))

    def freeze(self) -> None:
        self._pairs = sorted(set(self._pairs))
        self.values = [v for v, _ in self._pairs]
        self.ids = [i for _, i in self._pairs]

    def lookup(self, lo: float, hi: float) -> set[int]:
        a = bisect.bisect_left(self.values, lo)
        b = bisect.bisect_right(self.values, hi)
        return set(self.ids[a:b])


def matching_files(idx: Index, n: Number) -> set[int]:
    half = 0.5 * 10 ** (-n.decimals) + 1e-9
    found = idx.lookup(n.value - half, n.value + half)
    if n.kind == "percent" or (n.kind == "decimal" and n.value > 1):
        f = n.value / 100.0
        h = half / 100.0
        found |= idx.lookup(f - h, f + h)
    return found


def exact_files(idx: Index, n: Number) -> set[int]:
    """Files that print the number with the same digits (a percentage also as its fraction)."""
    t = n.text.replace(",", "")
    out = set(idx.exact.get(t, set()))
    if n.kind == "percent":
        frac = f"{n.value / 100:.{n.decimals + 2}f}".rstrip("0").rstrip(".")
        out |= idx.exact.get(frac, set())
    return out


def _texts(n: Number) -> list[str]:
    t = [n.text.replace(",", "")]
    if n.kind == "percent":
        t.append(f"{n.value / 100:.{n.decimals + 2}f}".rstrip("0").rstrip("."))
    return t


def exact_together(idx: Index, fid: int, n: Number, nbrs: list[Number], window: int = 3) -> int:
    """How many of ``nbrs`` the file prints within ``window`` lines of where it prints ``n`` (0 if it doesn't)."""
    where = idx.lines[fid]
    spots = [ln for t in _texts(n) for ln in where.get(t, [])]
    best = 0
    for ln in spots[:200]:
        k = sum(any(abs(l2 - ln) <= window for t in _texts(m) for l2 in where.get(t, [])) for m in nbrs)
        best = max(best, k)
    return best


def resolve_claims(claims: list[str], roots: list[Path]) -> list[Path]:
    out = []
    for c in claims:
        rel = c[len("results/"):] if c.startswith("results/") else c
        rel = rel.split("<")[0].split("*")[0].rstrip("/")
        for r in roots:
            p = r / rel
            if p.exists():
                out.append(p.resolve())
    return out


def judge(numbers: list[Number], idx: Index, roots: list[Path]) -> None:
    checked = [n for n in numbers if not (n.kind in ("year", "version") or (n.kind == "integer" and n.value < 100))]
    for n in numbers:
        if n not in checked:
            n.verdict = "not checked"
    found = {id(n): matching_files(idx, n) for n in checked}
    for n in checked:
        files = found[id(n)]
        # numbers printed next to each other (an estimate and its interval, a pair of
        # rates) usually come from one file: score files by how many neighbours they hold
        nbrs = [m for m in checked if m is not n and m.file == n.file and abs(m.line - n.line) <= 1]
        claimed = resolve_claims(n.claims, roots)
        in_claim = [i for i in files if any(idx.files[i].resolve() == c or c in idx.files[i].resolve().parents
                                            for c in claimed)]
        exact = exact_files(idx, n)
        results = [i for i in files if not idx.is_config[i]]
        configs = [i for i in files if idx.is_config[i]]
        n.hits = len(results)
        # exact: the file prints this number and its neighbours with the same digits
        # (in a table, only on the same row: rows of similar values sit close by chance)
        sx = {i: (1 + exact_together(idx, i, n, nbrs, 0 if idx.files[i].suffix.lower() in (".csv", ".tsv") else 3))
              if i in exact else 0 for i in results}
        sr = {i: 1 + sum(i in found[id(m)] for m in nbrs) for i in results}
        rank = lambda i: (-sx.get(i, 0), -sr.get(i, 1), idx.files[i].suffix.lower() not in (".json", ".md"),
                          len(idx.labels[i]))
        best = min(results, key=rank) if results else None
        exact_cfg = [i for i in configs if i in exact]
        claim_exact = [i for i in in_claim if i in exact]
        if claim_exact:
            n.verdict, best = "claimed (exact)", min(claim_exact, key=rank)
        elif in_claim:
            n.verdict, best = "claimed (rounded)", min(in_claim, key=rank)
        elif best is not None and best in exact and sx[best] > 1:
            n.verdict = f"found with {sx[best] - 1}/{len(nbrs)} neighbours (exact)"
        elif exact_cfg:
            n.verdict, best = "config", exact_cfg[0]
        elif summary_exact := [i for i in results if i in idx.exact.get(n.text.replace(",", ""), ())
                               and idx.files[i].suffix.lower() not in (".csv", ".tsv")][:11]:
            # alone, only the literal digits count (a percentage's fraction turns up by chance)
            if len(summary_exact) <= 10:
                n.verdict, best = "found (exact text)", min(summary_exact, key=rank)
            else:
                n.verdict, best = "weak", min(summary_exact, key=rank)
        elif best is not None and n.hits <= 3 and _significant(n.text) >= 3:
            n.verdict = "found (rare value)"
        elif best is not None and sr[best] > 1:
            n.verdict = f"weak: rounded, with {sr[best] - 1}/{len(nbrs)} neighbours"
        elif best is not None:
            n.verdict = "weak"
        elif configs:
            n.verdict, best = "config", configs[0]
        else:
            n.verdict = "NOT FOUND"
            continue
        n.where = idx.labels[best]
        if claimed and not n.verdict.startswith(("config", "claimed")):
            n.verdict += "; not in claimed source"


def _significant(text: str) -> int:
    digits = text.replace(",", "").replace(".", "").lstrip("0")
    return len(digits)


# --------------------------------------------------------------------------- report


def md_cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def report(numbers: list[Number], idx: Index, roots: list[Path], sections: list[Path]) -> str:
    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    checked = [n for n in numbers if n.verdict != "not checked"]
    missing = [n for n in checked if n.verdict == "NOT FOUND"]
    by_verdict: dict[str, int] = defaultdict(int)
    for n in numbers:
        by_verdict[re.sub(r" \d+/\d+ neighbours", " neighbours", n.verdict.split(";")[0])] += 1
    lines = [
        "# Numbers typed by hand in the paper",
        "",
        f"Generated {now} by `scripts/numbers_audit.py`. Heuristic: a match means the value *could* have come "
        "from that file, not that it did; NOT FOUND means no file under the results folders holds a value "
        "that rounds to it.",
        "",
        f"- files scanned: {len(sections)} (`paper/sections/*.tex`, `paper/appendix_drafts/*.tex`); numbers via `results.tex` macros are not listed",
        f"- results folders: {', '.join(f'`{r}`' + ('' if r.exists() else ' (missing)') for r in roots)}; plus `configs/`",
        f"- source files indexed: {len(idx.files)}; skipped as too large (per-proof tables): {len(idx.skipped)}",
        f"- literal numbers: {len(numbers)}; looked up: {len(checked)}; "
        + ", ".join(f"{k}: {v}" for k, v in sorted(by_verdict.items())),
        "",
        "## No source found",
        "",
        "Decimals, percentages and integers of 100 or more for which no result file holds a matching value. "
        "Check each by hand, or turn it into a results macro.",
        "",
    ]
    if missing:
        lines += ["| where | number | kind | context | claimed source |", "|---|---|---|---|---|"]
        for n in sorted(missing, key=lambda n: ({"decimal": 0, "percent": 1}.get(n.kind, 2), n.file, n.line)):
            lines.append(f"| {n.file}:{n.line} | {n.text} | {n.kind} | {md_cell(n.context)} | "
                         f"{md_cell(', '.join(n.claims)) or '-'} |")
    else:
        lines.append("None.")
    weak = [n for n in checked if n.verdict.startswith(("weak", "found (rare"))]
    lines += ["", "## Weak matches only", "",
              "Found only as a rounded value, or only on their own in files that hold many values: a two-digit "
              "value turns up in dozens of result files by chance, so treat these as unsourced until checked. "
              "Sorted by `hits` (fewest first).",
              ""]
    if weak:
        lines += ["| where | number | kind | hits | e.g. | context |", "|---|---|---|---|---|---|"]
        for n in sorted(weak, key=lambda n: (n.hits, n.file, n.line)):
            lines.append(f"| {n.file}:{n.line} | {n.text} | {n.kind} | {n.hits} | {md_cell(n.where)} | "
                         f"{md_cell(n.context)} |")
    else:
        lines.append("None.")
    off = [n for n in checked if "not in claimed source" in n.verdict]
    lines += ["", "## Found, but not where the comment says", "",
              "A comment near the number names a results file or folder, and the value is not there (it was found "
              "elsewhere). The comment may be stale, or the number may come from another run.", ""]
    if off:
        lines += ["| where | number | claimed source | found in | context |", "|---|---|---|---|---|"]
        for n in off:
            lines.append(f"| {n.file}:{n.line} | {n.text} | {md_cell(', '.join(n.claims))} | {md_cell(n.where)} | "
                         f"{md_cell(n.context)} |")
    else:
        lines.append("None.")
    lines += ["", "## Per file", "", "| file | literal numbers | looked up | no source | weak |", "|---|---|---|---|---|"]
    per = defaultdict(list)
    for n in numbers:
        per[n.file].append(n)
    for f in sorted(per):
        ns = per[f]
        lines.append(f"| {f} | {len(ns)} | {sum(n.verdict != 'not checked' for n in ns)} | "
                     f"{sum(n.verdict == 'NOT FOUND' for n in ns)} | {sum(n.verdict.startswith('weak') for n in ns)} |")
    lines += ["", "## Every literal number", "",
              "`hits` is the number of result files holding a matching value (high = a common value, weak evidence).",
              ""]
    for f in sorted(per):
        lines += [f"### {f}", "", "| line | number | kind | verdict | hits | source | context |",
                  "|---|---|---|---|---|---|---|"]
        for n in per[f]:
            lines.append(f"| {n.line} | {n.text} | {n.kind} | {n.verdict} | {n.hits or ''} | "
                         f"{md_cell(n.where)} | {md_cell(n.context)} |")
        lines.append("")
    if idx.skipped:
        lines += ["## Skipped source files", "", "Larger than `--max-bytes`, or a CSV with more than 500 rows "
                  "(per-proof or per-step tables); raise `--max-bytes` / `--max-rows` to search them too.", ""]
        lines += [f"- `{name}` ({size / 1e6:.1f} MB)" for name, size in idx.skipped]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--paper", default=str(ROOT / "paper"), help="paper folder (reads sections/*.tex and appendix_drafts/*.tex)")
    ap.add_argument("--results", action="append", help="a results folder to search (repeatable; default: "
                    "results/ and /mnt/project-files/results/)")
    ap.add_argument("--configs", default=str(ROOT / "configs"), help="settings folder, searched as 'config'")
    ap.add_argument("--max-bytes", type=int, default=2_500_000, help="skip source files larger than this")
    ap.add_argument("--max-rows", type=int, default=500, help="skip CSV files with more rows than this")
    ap.add_argument("--out", help="write the markdown report here (default: stdout)")
    args = ap.parse_args(argv)

    paper = Path(args.paper)
    sections = sorted((paper / "sections").glob("*.tex")) + sorted((paper / "appendix_drafts").glob("*.tex"))
    if not sections:
        print(f"no .tex files in {paper / 'sections'}", file=sys.stderr)
        return 2
    roots = [Path(r).expanduser() for r in args.results] if args.results else DEFAULT_RESULTS
    numbers = extract(sections, paper.resolve().parent)
    idx = Index()
    for r in roots:
        idx.add_tree(r, str(r), args.max_bytes, max_rows=args.max_rows)
    idx.add_tree(Path(args.configs), "configs", args.max_bytes, config=True, max_rows=args.max_rows)
    idx.freeze()
    judge(numbers, idx, roots)
    text = report(numbers, idx, roots, sections)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        missing = sum(n.verdict == "NOT FOUND" for n in numbers)
        print(f"{len(numbers)} literal numbers, {missing} with no source found -> {out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
