"""Proof-search goals from a research formalization project (configs/cases/<name>.yaml), for the Haiku search.

A goal is a short lemma of the project whose recorded proof switches area (the judges' labels): the search
must prove its statement from the start, with everything above it in its file available and the lemma's own
proof removed. Inputs are the case-study tables on the mac-results branch (``results/cases/<name>/``):
``steps.parquet`` (theorem, file, tactics), ``switches/proofs.csv`` (proof length, whether the judges' labels
switch area) and ``raw/<module>.jsonl`` (the source line of each tactic), plus a checkout of the project at
the config's commit to read the files.

:class:`ProjectLeanEnv` checks tactics in that file's context: the REPL starts with the file's imports, then
elaborates everything above the lemma (the preamble) once, then the lemma's statement with ``sorry``.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from markov_lean.search.lean_env import LeanEnv, LeanError, LeanTimeout, TheoremState, _errors, as_sorry_command

_DECL = re.compile(
    r"^\s*(?:@\[[^\]]*\]\s*)?(?:(?:private|protected|noncomputable|nonrec|unsafe|partial)\s+)*"
    r"(?:theorem|lemma)\s+([^\s:({\[⦃]+)")
_IMPORT = re.compile(r"^(?:(?:public|private)\s+)?(?:meta\s+)?import\s+(?:all\s+)?\S")
_CONTEXT = re.compile(r"^\s*(open|namespace|section|end|variable|universe|noncomputable section|local notation|"
                      r"notation|set_option|attribute|scoped)\b")


@dataclass
class Goal:
    proof_id: str
    case: str
    theorem: str
    file_path: str
    module: str
    decl_line: int
    imports: list[str]
    preamble: str        # the file above the lemma, imports removed
    statement: str       # the lemma's signature, ending ':= by'
    context: str         # opens, namespaces and variables above the lemma, for the prompt
    ref_length: int      # tactic steps in the recorded proof
    ref_tactics: list[str]

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


def read_goals(path: str | Path) -> list[Goal]:
    return [Goal(**json.loads(l)) for l in Path(path).read_text().splitlines() if l.strip()]


def split_imports(text: str) -> tuple[list[str], str]:
    """The header (``module`` and the ``import`` lines, ``public import`` and the like included) and the rest.
    Comments and blank lines among the header lines are dropped."""
    lines = text.splitlines(keepends=True)
    imports: list[str] = []
    i = 0
    in_block = False
    while i < len(lines):
        s = lines[i].strip()
        if in_block:
            in_block = "-/" not in s
        elif s.startswith("/-"):
            in_block = "-/" not in s[2:]
        elif s == "module" or _IMPORT.match(s):
            imports.append(s)
        elif s and not s.startswith("--"):
            break
        i += 1
    return imports, "".join(lines[i:])


def _trailing_attr_start(r: str) -> int | None:
    """Where an ``@[...]`` block that ends ``r`` starts (it opens at column 0 and its other lines are
    indented), or None."""
    lines = r.split("\n")
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].startswith("@["):
            return sum(len(l) + 1 for l in lines[:i])
        if lines[i] and not lines[i][0].isspace():
            return None
    return None


def split_tail(pre: str) -> tuple[str, str]:
    """Cut what belongs to the lemma off the end of the text above it: a docstring and attributes are
    dropped (they don't change the proof), ``set_option ... in`` lines are returned as a statement prefix."""
    prefix: list[str] = []
    while True:
        r = pre.rstrip()
        if r.endswith("-/"):
            j = r.rfind("/--")
            if j >= 0 and "-/" not in r[j + 3:-2]:
                pre = r[:j]
                continue
        k = _trailing_attr_start(r)
        if k is not None:
            pre = r[:k]
            continue
        lines = r.splitlines()
        if lines and re.match(r"^(set_option|open|include|omit|variable)\b.*\sin\s*$", lines[-1]):
            prefix.insert(0, lines[-1].strip())
            pre = "\n".join(lines[:-1])
            continue
        return r + "\n", "".join(p + "\n" for p in prefix)


def _name_matches(full: str, name: str) -> bool:
    name = name.strip("«»")
    return full == name or full.endswith("." + name)


def extract_decl(text: str, theorem: str, first_line: int) -> tuple[int, str, str] | None:
    """(decl line, preamble with imports, statement ending ':= by') of ``theorem`` whose first tactic is on
    ``first_line`` (1-based), or None when it can't be cut out cleanly."""
    lines = text.splitlines(keepends=True)
    if not 1 <= first_line <= len(lines):
        return None
    start = None
    for i in range(first_line - 1, max(-1, first_line - 80), -1):
        m = _DECL.match(lines[i])
        if m:
            if _name_matches(theorem, m.group(1)):
                start = i
            break
    if start is None:
        return None
    off = sum(len(l) for l in lines[:start])
    end = sum(len(l) for l in lines[:first_line])  # end of the first tactic's line
    region = text[off:end]
    k = region.rfind(":= by", 0, max(0, len(region) - len(lines[first_line - 1])) or None)
    if k < 0:
        k = region.rfind(":= by")
    if k < 0:
        return None
    stmt = region[:k + len(":= by")]
    if re.search(r"\bsorry\b", stmt):
        return None
    pre, prefix = split_tail(text[:off])
    return start + 1, pre, prefix + stmt.rstrip()


def context_lines(preamble: str, max_chars: int = 1500) -> str:
    keep = [l.rstrip() for l in preamble.splitlines() if _CONTEXT.match(l) and not l.rstrip().endswith(" in")]
    out: list[str] = []
    n = 0
    for l in reversed(keep):
        if n + len(l) + 1 > max_chars:
            break
        out.append(l)
        n += len(l) + 1
    return "\n".join(reversed(out))


def _order(proof_ids: list[str], seed: int) -> list[str]:
    return sorted(proof_ids, key=lambda p: hashlib.sha256(f"{seed}:{p}".encode()).hexdigest())


def locate_first_tactic(text: str, theorem: str) -> int | None:
    """1-based line of the first tactic of ``theorem``, found by its name (for cases whose tables carry no
    source lines): the first ``theorem``/``lemma`` line with that name, then the text after its ``:= by``."""
    lines = text.splitlines()
    for i, l in enumerate(lines):
        m = _DECL.match(l)
        if not m or not _name_matches(theorem, m.group(1)):
            continue
        for j in range(i, min(len(lines), i + 60)):
            k = lines[j].find(":= by")
            if k < 0:
                continue
            if lines[j][k + 5:].strip():
                return j + 1
            for t in range(j + 1, len(lines)):
                if lines[t].strip():
                    return t + 1
            return None
        return None
    return None


def _steps_table(data_dir: Path) -> pd.DataFrame:
    cols = ["proof_id", "step", "theorem", "file_path", "tactic"]
    if (data_dir / "steps.parquet").exists():
        return pd.read_parquet(data_dir / "steps.parquet", columns=cols)
    return pd.read_csv(data_dir / "csv" / "steps_compact.csv", usecols=cols)


def pick_goals(case: str, data_dir: str | Path, checkout: str | Path, n: int, seed: int = 0,
               min_len: int = 2, max_len: int = 8, skip: int = 0, require_switch: bool = True,
               log=print) -> list[Goal]:
    """The first ``n`` usable goals in a fixed seeded order (``skip`` usable ones first, for later batches).
    With ``require_switch`` (the default) only proofs whose judge labels switch area; without it, any proof of
    the right length (for a case the judges did not label)."""
    data_dir, checkout = Path(data_dir), Path(checkout)
    S = _steps_table(data_dir)
    if require_switch:
        P = pd.read_csv(data_dir / "switches" / "proofs.csv")
        if "source" in P:
            P = P[P["source"] == "judge"]
        P = P[(P["has_switch"] > 0) & P["length"].between(min_len, max_len)]
    else:
        L = S.groupby("proof_id").size()
        P = pd.DataFrame({"proof_id": L.index, "length": L.values})
        P = P[P["length"].between(min_len, max_len)]
    S = S[S["proof_id"].isin(set(P["proof_id"]))].sort_values(["proof_id", "step"])
    lines: dict[tuple[str, str], int] = {}
    for f in sorted((data_dir / "raw").glob("*.jsonl")) if (data_dir / "raw").is_dir() else []:
        for l in f.read_text().splitlines():
            try:
                r = json.loads(l)
            except json.JSONDecodeError:
                continue
            k = (r.get("file_path", ""), r.get("theorem", ""))
            if r.get("line") is not None:
                lines[k] = min(lines.get(k, 10**9), int(r["line"]))
    by = {pid: g for pid, g in S.groupby("proof_id")}
    length = dict(zip(P["proof_id"], P["length"]))
    out: list[Goal] = []
    seen_ok = 0
    reasons: dict[str, int] = {}
    for pid in _order(list(by), seed):
        g = by[pid]
        r0 = g.iloc[0]
        fp, thm = str(r0["file_path"]), str(r0["theorem"])
        ln = lines.get((fp, thm))
        src = checkout / fp
        why = None
        if not src.exists():
            why = "file missing"
        else:
            text = src.read_text(encoding="utf-8")
            ln = ln or locate_first_tactic(text, thm)
            cut = extract_decl(text, thm, ln) if ln else None
            if cut is None:
                why = "declaration not found"
            else:
                decl_line, pre, stmt = cut
                imports, rest = split_imports(pre)
                if not any(_IMPORT.match(i) for i in imports):
                    why = "no imports"
        if why:
            reasons[why] = reasons.get(why, 0) + 1
            continue
        seen_ok += 1
        if seen_ok <= skip:
            continue
        module = fp[:-5].replace("/", ".") if fp.endswith(".lean") else fp
        out.append(Goal(pid, case, thm, fp, module, decl_line, imports, rest, stmt, context_lines(rest),
                        int(length.get(pid, len(g))), [str(t) for t in g["tactic"]]))
        if len(out) >= n:
            break
    log(f"{case}: {len(out)} goals picked ({len(by)} candidates; skipped: {reasons or 'none'})")
    return out


def demodule(text: str) -> str:
    """The same file without Lean's module system (``module``, ``public import``, ``@[expose] public
    section``), for a REPL that won't take a module header."""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if s == "module":
            continue
        m = re.match(r"^(?:(?:public|private)\s+)?(?:meta\s+)?import\s+(?:all\s+)?(\S+)\s*$", s)
        if m:
            out.append(f"import {m.group(1)}")
            continue
        line = re.sub(r"^(\s*)(?:@\[expose\]\s*)?public\s+section\b", r"\1section", line)
        line = re.sub(r"^(\s*)(?:public|meta)\s+(?=(?:noncomputable\s+)?(?:def|theorem|lemma|abbrev|instance|structure|"
                      r"class|inductive|section|irreducible_def)\b)", r"\1", line)
        out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def import_modules(imports: list[str]) -> list[str]:
    """Module names from header lines (``public import all Foo`` -> ``Foo``)."""
    out = []
    for i in imports:
        m = _IMPORT.match(i)
        if m:
            out.append(i.split()[-1])
    return out


class ProjectLeanEnv(LeanEnv):
    """A REPL whose base environment holds one file's imports, with that file's preamble elaborated once
    per REPL generation. Set ``preamble`` before searching; ``init_theorem`` takes the bare statement."""

    def __init__(self, *args, preamble: str = "", preamble_timeout: float = 1800.0, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.preamble = preamble
        self.preamble_timeout = preamble_timeout
        self._pre_env: tuple[int, str, int] | None = None   # (generation, preamble hash, env)
        self.split_ok = True    # False once the REPL is seen not to keep namespaces between commands
        self.demoduled = False  # True once a module header failed and the plain-import form is in use

    def start(self) -> None:
        try:
            super().start()
        except LeanTimeout:
            raise
        except LeanError:
            if self.demoduled or not re.search(r"(?m)^\s*module\s*$", self.header):
                raise
            self.demoduled = True
            self.header = demodule(self.header)
            self.preamble = demodule(self.preamble)
            super().start()

    def set_file(self, header: str, preamble: str) -> None:
        """Point the REPL at another file (restarting it if the imports differ)."""
        if self.demoduled:
            header, preamble = demodule(header), demodule(preamble)
        if header != self.header:
            self.close()
            self.header = header
            self.split_ok = True
        self.preamble = preamble

    def _preamble_env(self) -> int:
        h = hashlib.sha256(self.preamble.encode()).hexdigest()
        if self._pre_env and self._pre_env[0] == self.generation and self._pre_env[1] == h:
            return self._pre_env[2]
        self._ensure()
        try:
            resp = self._send({"cmd": self.preamble, "env": self.base_env}, self.preamble_timeout)
        except LeanTimeout:
            self.start()
            raise
        errors = _errors(resp)
        if "env" not in resp or errors:
            raise LeanError("file above the lemma does not elaborate: " + " | ".join(errors[:3]))
        self._pre_env = (self.generation, h, int(resp["env"]))
        return self._pre_env[2]

    def _one_sorry(self, resp: dict, last: bool) -> TheoremState:
        if "message" in resp and "sorries" not in resp:
            raise LeanError(resp["message"])
        errors = _errors(resp)
        if errors:
            raise LeanError("statement does not elaborate: " + " | ".join(errors[:3]))
        sorries = [s for s in resp.get("sorries") or [] if s.get("proofState") is not None]
        if not sorries or (not last and len(sorries) != 1):
            raise LeanError(f"expected one sorry with a proofState, got {len(sorries)}")
        s = sorries[-1]
        return TheoremState(statement="", proof_state=int(s["proofState"]),
                            goals=[s["goal"]] if s.get("goal") else [], generation=self.generation)

    def init_theorem(self, statement: str) -> TheoremState:
        cmd = as_sorry_command(statement)
        if self.split_ok and self.preamble.strip():
            env = self._preamble_env()
            try:
                resp = self._send({"cmd": cmd, "env": env}, self.timeout)
            except LeanTimeout:
                self.start()
                raise
            try:
                st = self._one_sorry(resp, last=False)
                st.statement = statement
                return st
            except LeanError:
                self.split_ok = False   # e.g. names from the file's namespaces did not resolve; send it whole
        self._ensure()
        try:
            resp = self._send({"cmd": self.preamble + "\n" + cmd, "env": self.base_env}, self.preamble_timeout)
        except LeanTimeout:
            self.start()
            raise
        st = self._one_sorry(resp, last=True)
        st.statement = statement
        return st
