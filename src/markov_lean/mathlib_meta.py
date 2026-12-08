"""Per-file metadata of the Mathlib version LeanDojo traced: imports, dependency depth, age.

    git clone --filter=blob:none --no-checkout https://github.com/leanprover-community/mathlib4 /tmp/mathlib4
    git -C /tmp/mathlib4 checkout 29dcec074de168ac2bf835a77ef68bbe069194c5 -- Mathlib
    git -C /tmp/mathlib4 log --no-renames --diff-filter=A --name-only --format='C %cs' \\
        29dcec074de168ac2bf835a77ef68bbe069194c5 -- Mathlib > /tmp/mathlib_adds.txt
    python -m markov_lean.mathlib_meta --root /tmp/mathlib4 --adds /tmp/mathlib_adds.txt \\
        --out data/repro/mathlib_files.csv.gz

No API call; about a minute.  LeanDojo Benchmark 4 (Zenodo record 12740403) was traced on Mathlib commit
``29dcec074de168ac2bf835a77ef68bbe069194c5`` (July 1, 2024): every one of the 3,565 Mathlib file paths in the
premise-label table exists at that commit (the 41 other paths are Batteries and Aesop files under
``.lake/packages``), while the commits one month earlier and later each miss more than 100 of them.

One row per ``Mathlib/**/*.lean`` file at that commit:

* ``file_path``, ``module`` (``Mathlib.Foo.Bar``), ``folder`` (top-level Mathlib folder);
* ``n_imports`` (direct ``import Mathlib.*`` lines), ``depth`` (longest chain of Mathlib imports down to a file
  that imports no Mathlib file; 0 for those), ``n_ancestors`` (Mathlib files it depends on, transitively);
* ``n_importers`` (files importing it directly) and ``n_dependents`` (files depending on it transitively), the
  "most imported" measure;
* ``copyright_year``: the earliest year in the file's ``Copyright (c) YYYY`` header, the year the material was
  first written (for files ported from Lean 3 Mathlib this predates Lean 4 Mathlib itself);
* ``added``: the date the path first appeared in Lean 4 Mathlib's git history (renames count as new paths, and
  ported files carry their port date), ``lines``: lines of source.
"""
from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path

import pandas as pd

LEANDOJO_MATHLIB_COMMIT = "29dcec074de168ac2bf835a77ef68bbe069194c5"
_IMPORT = re.compile(r"^\s*import\s+(.+)$")
_COPYRIGHT = re.compile(r"Copyright\s*\(c\)\s*(\d{4})", re.IGNORECASE)


def parse_header(text: str) -> tuple[list[str], int | None]:
    """Mathlib modules imported by a file and the earliest copyright year in its header comment."""
    imports: list[str] = []
    years = [int(y) for y in _COPYRIGHT.findall(text[:3000])]
    in_comment = False
    for line in text.splitlines():
        s = line.strip()
        if in_comment:
            if "-/" in s:
                in_comment = False
            continue
        if s.startswith("/-"):
            in_comment = "-/" not in s[2:]
            continue
        if not s or s.startswith("--"):
            continue
        m = _IMPORT.match(line)
        if m:
            imports += [w for w in m.group(1).split() if w.startswith("Mathlib")]
            continue
        break                                    # first non-import command ends the header
    return imports, (min(years) if years else None)


def module_of(rel: str) -> str:
    return rel[:-5].replace("/", ".")


def read_adds(path: str | Path | None) -> dict[str, str]:
    """First date each path was added, from ``git log --diff-filter=A --name-only --format='C %cs'``."""
    out: dict[str, str] = {}
    if not path:
        return out
    date = None
    for line in Path(path).read_text().splitlines():
        if line.startswith("C "):
            date = line[2:].strip()
        elif line.strip() and date:
            out[line.strip()] = date              # newest-first log: the last write is the oldest add
    return out


def build(root: str | Path, adds: str | Path | None = None) -> pd.DataFrame:
    root = Path(root)
    files = sorted(p for p in (root / "Mathlib").rglob("*.lean"))
    rel = [str(p.relative_to(root)) for p in files]
    mods = {module_of(r): r for r in rel}
    imp: dict[str, list[str]] = {}
    year: dict[str, int | None] = {}
    lines: dict[str, int] = {}
    for p, r in zip(files, rel):
        text = p.read_text(encoding="utf-8", errors="replace")
        im, y = parse_header(text)
        imp[r] = sorted({mods[m] for m in im if m in mods})
        year[r] = y
        lines[r] = text.count("\n") + 1
    # depth: longest import chain (memoised DFS; Mathlib's import graph is acyclic)
    depth: dict[str, int] = {}

    def d(r: str) -> int:
        stack = [(r, False)]
        while stack:
            x, done = stack.pop()
            if x in depth:
                continue
            if done:
                depth[x] = 1 + max((depth[y] for y in imp[x]), default=-1)
                continue
            stack.append((x, True))
            stack += [(y, False) for y in imp[x] if y not in depth]
        return depth[r]

    for r in rel:
        d(r)
    order = sorted(rel, key=lambda r: depth[r])
    idx = {r: i for i, r in enumerate(rel)}
    anc: dict[str, int] = {}
    for r in order:                               # ancestors as bitsets, in depth order
        b = 0
        for y in imp[r]:
            b |= anc[y] | (1 << idx[y])
        anc[r] = b
    importers: dict[str, int] = defaultdict(int)
    for r in rel:
        for y in imp[r]:
            importers[y] += 1
    dependents = [0] * len(rel)
    for r in rel:
        b = anc[r]
        while b:
            low = b & -b
            dependents[low.bit_length() - 1] += 1
            b ^= low
    added = read_adds(adds)
    df = pd.DataFrame({
        "file_path": rel, "module": [module_of(r) for r in rel],
        "folder": [r.split("/")[1].removesuffix(".lean") if r.count("/") >= 1 else r for r in rel],
        "n_imports": [len(imp[r]) for r in rel], "depth": [depth[r] for r in rel],
        "n_ancestors": [bin(anc[r]).count("1") for r in rel],
        "n_importers": [importers[r] for r in rel], "n_dependents": dependents,
        "copyright_year": pd.array([year[r] for r in rel], dtype="Int64"),
        "added": [added.get(r) for r in rel], "lines": [lines[r] for r in rel]})
    return df


def load(path: str | Path = "data/repro/mathlib_files.csv.gz") -> pd.DataFrame:
    df = pd.read_csv(path)
    df["copyright_year"] = df["copyright_year"].astype("Int64")
    return df


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", required=True, help="Mathlib checkout at the LeanDojo commit")
    ap.add_argument("--adds", default=None, help="git log of added paths (see the module docstring)")
    ap.add_argument("--out", default="data/repro/mathlib_files.csv.gz")
    a = ap.parse_args(argv)
    df = build(a.root, a.adds)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False)
    print(f"{len(df)} files; depth max {df.depth.max()}; copyright years {df.copyright_year.min()}-"
          f"{df.copyright_year.max()} ({df.copyright_year.isna().sum()} missing); added known for "
          f"{df.added.notna().sum()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
