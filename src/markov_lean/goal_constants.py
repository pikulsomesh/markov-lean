"""Judge-free step areas from the constants in each goal: where in Mathlib do they live?

Every other step-level area in this project comes from a language-model judge, or from the
premises a tactic *cites* (`premise_areas`).  This module labels a step by what its *goal* is
about, with no model: it reads the pretty-printed goal state (``state_before``), finds the
Mathlib constants in it (definitions, structures, classes, structure fields, constructors, and a
curated list of notations such as ``∑``, ``∫``, ``‖x‖``, ``𝓝``), places each constant in the
Mathlib file that defines it, and maps the file to a top-level MSC 2020 code with the same
reviewed folder table as the premise labels (``configs/premise_msc.yaml``).  The step's area is
the majority area of its distinct constants.

    python -m markov_lean.goal_constants index --mathlib /path/to/mathlib4 --out data/goal_constants/decls.parquet
    python -m markov_lean.goal_constants label --decls ... --steps STEPS.parquet --out labels.parquet
    python -m markov_lean.goal_constants analyse --decls ... --out results/goal-constants   (everything below)

**Constants.**  The data carry no Lean-elaborated constant lists, only pretty-printed text, so
constants are read from the text:

* the declaration index is a light parse of the Mathlib sources (namespaces, sections,
  ``def/abbrev/structure/class/inductive/opaque/irreducible_def`` and the fields of structures
  and classes, and constructors of inductives); theorems are left out because they do not occur
  in goals as constants;
* an identifier is a *local* name (a hypothesis, or a variable bound by ``fun/∀/∃/∑/⋃``...) when it
  is declared in the state, and is then skipped;
* a global identifier is resolved by exact full name, else by name suffix (the printer drops
  opened namespaces: ``IsTopologicalBasis`` is ``TopologicalSpace.IsTopologicalBasis``); for dot
  notation on a local (``f.Finite``) only the field part is matched;
* a name with several candidates gets an area only if at least ``majority`` (0.6) of the candidate
  files share it; otherwise it is *ambiguous* and gives no area.

**Plumbing.**  Constants in ``null`` folders (tactics, ``Init``, most of ``Data``), outside Mathlib
(Lean core, Batteries: ``Nat``, ``Int``, ``List``, ``Eq``, ``HAdd``...) and in the ``glue`` folders of
the table (logic, sets, basic order, intervals, ordered-ring inequalities, the basic group and ring
identities) are ignored in the main labels.  The ``glue`` variant keeps glue folders.

**Step label.**  The majority area of the distinct resolved constants of the full state
(hypotheses and targets, as the judges see it).  Ties go to the area of the rarest constant
(smallest share of states it appears in).  A step with no resolved constant is unlabelled.

Variants (``VARIANTS``): ``no_inst`` (the type-class context, hypotheses named ``inst✝``, left out), ``target`` (targets only), ``glue`` (glue folders kept), ``first`` (ties to the
constant printed first in the target), ``idf`` (each constant weighted by -log of its state share),
``strict`` (exact and own-namespace names only: no suffix matches), ``drop:<folder>`` (leave one
top-level Mathlib folder out: its constants give no area).

Caveat: this labels what a goal *mentions*, not what it is about.  A goal about the continuity of a
real function mentions ``Continuous`` (54) and ``ℝ`` (26); the label is whichever has more
distinct constants.  The comparison with the judges is the point, not a claim that either is
right.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from .premise_areas import AreaMap

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DECLS = ROOT / "data" / "goal_constants" / "decls.parquet"
MAJORITY = 0.6
VARIANTS = ("main", "no_inst", "target", "glue", "first", "idf", "strict", "no_overrides")

# --------------------------------------------------------------------------- Mathlib declaration index

_DECL_KINDS = ("def", "abbrev", "structure", "class", "inductive", "opaque", "irreducible_def", "instance")
_MODS = r"(?:(?:private|protected|noncomputable|nonrec|partial|unsafe|scoped|local|public)\s+)*"
_ATTR = r"(?:@\[[^\]]*\]\s*)*"
_DECL = re.compile(
    r"^\s*" + _ATTR + _MODS + r"(?P<kind>class\s+inductive|class|structure|inductive|def|abbrev|opaque|irreducible_def"
    r"|theorem|lemma|instance)\s+(?P<name>[^\s:({\[⦃]+)")
_NS = re.compile(r"^\s*(?:noncomputable\s+)?(namespace|section|end)\b\s*([^\s]*)")
_FIELD = re.compile(r"^(\s{2,})(?:\(?\s*)?(?P<names>[^\W\d][\w'.]*(?:\s+[^\W\d][\w'.]*)*)\s*(?:\{[^}]*\}\s*|\[[^\]]*\]\s*|\([^)]*\)\s*)*:(?!=)")
_CTOR = re.compile(r"^\s*\|\s*(?P<name>[^\W\d][\w'.]*)")
_PRIVATE = re.compile(r"^\s*" + _ATTR + r"private\b")


def _strip_comments(text: str) -> str:
    out, i, depth, n = [], 0, 0, len(text)
    while i < n:
        if text.startswith("/-", i):
            depth += 1
            i += 2
            continue
        if depth and text.startswith("-/", i):
            depth -= 1
            i += 2
            continue
        if depth:
            if text[i] == "\n":
                out.append("\n")
            i += 1
            continue
        if text.startswith("--", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


_TO_ADD = re.compile(r"to_additive(?:\s*\(attr\s*:=[^)]*\))?(?:\s+(?P<name>[^\W\d][\w'.]*))?")
_ADD_WORDS = [("Monoid", "AddMonoid"), ("Group", "AddGroup"), ("Submonoid", "AddSubmonoid"), ("Subgroup", "AddSubgroup"),
              ("Units", "AddUnits"), ("Semigroup", "AddSemigroup"), ("Mul", "Add"), ("One", "Zero"), ("Inv", "Neg"),
              ("Div", "Sub"), ("Prod", "Sum"), ("Pow", "SMul")]
_ADD_LOWER = [("prod", "sum"), ("mul", "add"), ("one", "zero"), ("inv", "neg"), ("div", "sub"), ("pow", "nsmul"),
              ("monoid", "addMonoid"), ("group", "addGroup"), ("units", "addUnits")]


def additive_name(full: str, attrs: str) -> str | None:
    """The name ``@[to_additive]`` gives the additive copy of ``full``: the explicit name if the attribute
    names one, else a word-by-word translation of the last component (``Finset.prod`` -> ``Finset.sum``,
    ``MonoidHom`` -> ``AddMonoidHom``).  ``None`` without the attribute."""
    m = _TO_ADD.search(attrs)
    if not m:
        return None
    parts = full.split(".")
    if m.group("name") and not m.group("name").startswith('"'):
        nm = m.group("name")
        return nm if "." in nm and nm.split(".")[0] == parts[0] else ".".join(parts[:-1] + [nm])
    last = parts[-1]
    if last[:1].isupper():
        for a, b in _ADD_WORDS:
            if a in last and b not in last:
                last = last.replace(a, b, 1)
                break
    else:
        for a, b in _ADD_LOWER:
            if last.startswith(a):
                last = b + last[len(a):]
                break
    return ".".join(parts[:-1] + [last])


def parse_file(text: str) -> list[tuple[str, str]]:
    """``(full_name, kind)`` of the definitions, fields and constructors declared in one Lean file."""
    stack: list[tuple[str, list[str]]] = []          # (kind, namespace parts it pushed)
    out: list[tuple[str, str]] = []
    in_struct: str | None = None                      # full name of the structure whose fields follow
    in_ind: str | None = None

    def ns() -> list[str]:
        return [p for _, parts in stack for p in parts]

    def full(name: str) -> str:
        if name.startswith("_root_."):
            return name[len("_root_."):]
        return ".".join(ns() + [name])

    pending = ""                                      # attribute lines waiting for their declaration
    for line in _strip_comments(text).split("\n"):
        if not line.strip():
            continue
        if line.startswith("@[") and not _DECL.match(line):
            pending += " " + line
            continue
        m = _NS.match(line)
        if m and not line.startswith(" "):
            kw, arg = m.group(1), m.group(2)
            if kw == "namespace":
                stack.append(("namespace", arg.split(".")))
            elif kw == "section":
                stack.append(("section", []))
            elif kw == "end" and stack:
                stack.pop()
            in_struct = in_ind = None
            continue
        d = _DECL.match(line)
        if d and not line.startswith(" "):
            kind = d.group("kind").replace("class inductive", "inductive")
            name = d.group("name").strip()
            in_struct = in_ind = None
            attrs, pending = pending + " " + line, ""
            if kind in ("theorem", "lemma", "instance") or _PRIVATE.match(line):
                continue
            fn = full(name)
            out.append((fn, kind))
            add = additive_name(fn, attrs)
            if add and add != fn:
                out.append((add, kind))
            if kind in ("structure", "class"):
                in_struct = fn
            elif kind == "inductive":
                in_ind = fn
            continue
        if not line.startswith(" ") and not line.startswith("|"):
            # any other top-level command ends a structure body
            if line.split()[0] not in ("extends", "where", "deriving", "|"):
                in_struct = in_ind = None
            continue
        if in_struct:
            f = _FIELD.match(line)
            if f and len(f.group(1)) <= 4:
                for nm in f.group("names").split():
                    if nm not in ("extends", "where", "mk", "toFun") and not nm.startswith("to"):
                        out.append((f"{in_struct}.{nm}", "field"))
                    elif nm.startswith("to") and len(nm) > 2 and nm[2].isupper():
                        continue                         # parent projections (toMonoid, ...)
        if in_ind:
            c = _CTOR.match(line)
            if c:
                out.append((f"{in_ind}.{c.group('name')}", "ctor"))
    return out


def build_index(mathlib: str | Path, log=print) -> pd.DataFrame:
    root = Path(mathlib)
    if (root / "Mathlib").is_dir():
        root = root / "Mathlib"
    rows = []
    files = sorted(root.rglob("*.lean"))
    for k, f in enumerate(files):
        rel = f.relative_to(root).with_suffix("").as_posix()
        try:
            for name, kind in parse_file(f.read_text(encoding="utf-8", errors="replace")):
                rows.append((name, kind, "Mathlib/" + rel + ".lean"))
        except Exception as e:                           # noqa: BLE001 - one bad file must not stop the index
            log(f"  skipped {rel}: {e}")
    d = pd.DataFrame(rows, columns=["name", "kind", "file"]).drop_duplicates(["name", "file"])
    log(f"indexed {len(d)} declarations in {len(files)} files")
    return d.reset_index(drop=True)


def load_index(path: str | Path = DEFAULT_DECLS) -> pd.DataFrame:
    """The declaration index: ``name, kind, file, version``.  A name defined in the pinned Mathlib
    (``v4.16.0``) keeps that file; names only in the newer checkout keep theirs."""
    d = pd.read_parquet(path)
    if "version" in d.columns and d.version.nunique() > 1:
        old = d[d.version == "v4.16.0"]
        new = d[(d.version != "v4.16.0") & ~d.name.isin(set(old.name))]
        d = pd.concat([old, new], ignore_index=True)
    return d


# --------------------------------------------------------------------------- notation and area table

# printed notation -> the Mathlib constant it stands for (looked up in the index like any name)
NOTATION: dict[str, str] = {
    "∑": "Finset.sum", "∏": "Finset.prod", "∫⁻": "MeasureTheory.lintegral", "∫": "MeasureTheory.integral",
    "∮": "circleIntegral", "‖₊": "NNNorm.nnnorm", "‖ₑ": "ENorm.enorm", "‖": "Norm.norm", "⟪": "Inner.inner",
    "𝓝[": "nhdsWithin", "𝓝": "nhds", "𝓤": "uniformity", "∀ᶠ": "Filter.Eventually", "∃ᶠ": "Filter.Frequently",
    "=ᶠ[": "Filter.EventuallyEq", "≤ᶠ[": "Filter.EventuallyLE", "∀ᵐ": "MeasureTheory.ae", "=ᵐ[": "MeasureTheory.ae",
    "≤ᵐ[": "MeasureTheory.ae", "∃ᵐ": "MeasureTheory.ae", "≪": "MeasureTheory.Measure.AbsolutelyContinuous",
    "ℝ≥0∞": "ENNReal", "ℝ≥0": "NNReal", "ℝ": "Real", "ℂ": "Complex", "ℚ": "Rat", "EReal": "EReal",
    "π": "Real.pi", "rexp": "Real.exp", "cexp": "Complex.exp", "√": "Real.sqrt", "⌊": "Int.floor", "⌈": "Int.ceil",
    "[X]": "Polynomial", "[X,": "Polynomial", "→L[": "ContinuousLinearMap", "→ₗ[": "LinearMap", "→ₐ[": "AlgHom",
    "→+*": "RingHom", "→*": "MonoidHom", "→+": "AddMonoidHom", "≃ₗ[": "LinearEquiv", "≃L[": "ContinuousLinearEquiv",
    "≃+*": "RingEquiv", "≃*": "MulEquiv", "⊗[": "TensorProduct", "⊗ₜ": "TensorProduct.tmul", "ᵀ": "Matrix.transpose",
    "!![": "Matrix.of", "≡ [MOD": "Nat.ModEq", "≡ [ZMOD": "Int.ModEq", "∠": "EuclideanGeometry.angle",
    "⥤": "CategoryTheory.Functor", "⟶": "Quiver.Hom", "≅": "CategoryTheory.Iso", "𝟙": "CategoryTheory.CategoryStruct.id",
    "≫": "CategoryTheory.CategoryStruct.comp", "ℍ": "UpperHalfPlane", "𝔼[": "MeasureTheory.integral",
    "ℙ": "MeasureTheory.MeasureSpace.volume", "volume": "MeasureTheory.MeasureSpace.volume",
}
_NOTATION_RE = re.compile("|".join(re.escape(k) for k in sorted(NOTATION, key=len, reverse=True)))

# Ambiguous rows of the folder table for *goal* constants (premise_msc.yaml was written for premises).
# Each is a file whose constants belong elsewhere than its folder, or a namespace that overrides its file.
FILE_OVERRIDES: dict[str, str | None] = {
    "Data/Complex/Exponential": "26",   # Real.exp/sin/cos live with Complex.exp; Complex.* overridden below
    "Data/Complex/ExponentialBounds": "26",
    "Analysis/SpecialFunctions/Complex": "30",
    "Topology/Instances/Real": "26",     # the topology of ℝ: what analysis goals mention
    "Topology/Instances/ENNReal": "28",
    "MeasureTheory/Integral/IntervalIntegral": "26",   # ∫ x in a..b: one-variable calculus
    "Analysis/Calculus": "26",
    "Analysis/Calculus/FDeriv": "46",   # Fréchet derivative on normed spaces
    "Combinatorics/Quiver": "18",       # ⟶ (Quiver.Hom) is the arrow of a category in goals
}
NAMESPACE_OVERRIDES: dict[str, str] = {"Complex.": "30", "Real.": "26", "NNReal.": "26", "ENNReal.": "28",
                                       "Polynomial.": "12", "Matrix.": "15", "ZMod.": "11", "Nat.ArithmeticFunction.": "11",
                                       "ArithmeticFunction.": "11", "CategoryTheory.": "18", "ProbabilityTheory.": "60"}


def _norm_path(path: str) -> str:
    return path.replace("Mathlib/Basic/", "Mathlib/Data/", 1)


class Labeller:
    """Resolve goal identifiers to Mathlib constants and areas, with caches; one instance per variant setting."""

    def __init__(self, decls: pd.DataFrame, amap: AreaMap | None = None, *, glue: bool = False, strict: bool = False,
                 drop_folder: str | None = None, majority: float = MAJORITY, overrides: bool = True):
        self.amap = amap or AreaMap.load()
        self.glue, self.strict, self.drop_folder, self.majority, self.overrides = glue, strict, drop_folder, majority, overrides
        self.files: dict[str, list[str]] = defaultdict(list)
        self.suffix: dict[str, list[str]] = defaultdict(list)
        for n, f in zip(decls["name"].astype(str), decls["file"].astype(str)):
            self.files[n].append(f)
            parts = n.split(".")
            for k in range(1, len(parts)):
                self.suffix[".".join(parts[k:])].append(n)
        self._area_c: dict = {}
        self._res_c: dict = {}

    def name_area(self, name: str) -> str | None:
        """Area of one constant (``None``: outside Mathlib, a null or glue folder, or a dropped folder)."""
        if name in self._area_c:
            return self._area_c[name]
        votes = []
        for f in self.files.get(name, ()):
            p = _norm_path(f)
            rel = p.split("Mathlib/", 1)[-1][:-5] if p.endswith(".lean") else p
            top = rel.split("/")[0]
            if self.drop_folder and top == self.drop_folder:
                votes.append(None)
                continue
            a = self.amap.area(p, glue=self.glue)
            if a is not None and self.overrides:
                for k, v in FILE_OVERRIDES.items():
                    if rel == k or rel.startswith(k + "/"):
                        a = v
                for ns, v in NAMESPACE_OVERRIDES.items():
                    if name.startswith(ns):
                        a = v
            votes.append(a)
        out = Counter(votes).most_common(1)[0][0] if votes else None
        self._area_c[name] = out
        return out

    def resolve(self, token: str, namespaces: tuple[str, ...] = ()) -> tuple[str | None, str | None, str]:
        """``(constant, area, tier)`` of a global identifier; tier ``open``/``exact``/``suffix``/``ambiguous``/``none``."""
        key = (token, namespaces)
        if key in self._res_c:
            return self._res_c[key]
        out: tuple[str | None, str | None, str] = (None, None, "none")
        for ns in namespaces:
            cand = f"{ns}.{token}"
            if cand in self.files:
                out = (cand, self.name_area(cand), "open")
                break
        else:
            if token in self.files:
                out = (token, self.name_area(token), "exact")
            elif not self.strict and token in self.suffix:
                names = sorted(set(self.suffix[token]))
                c = Counter(self.name_area(n) for n in names)
                top, k = c.most_common(1)[0]
                if k / len(names) >= self.majority:
                    rep = min((n for n in names if self.name_area(n) == top), key=lambda n: (n.count("."), len(n), n))
                    out = (rep, top, "suffix")
                else:
                    out = (None, None, "ambiguous")
        self._res_c[key] = out
        return out


_IDENT = re.compile(r"(?<![\w'.])(\.?)([^\W\d][\w'!?]*(?:\.[^\W\d][\w'!?]*)*)", re.UNICODE)
_BINDER = re.compile(r"(?:fun|λ|∀|∃!?|∑|∏|⋃|⋂|⨆|⨅|∫⁻?|Σ|Π)\s+((?:[^\W\d][\w'₀-₉✝]*\s*|\([^)]*\)\s*|\{[^}]*\}\s*|⦃[^⦄]*⦄\s*|_\s*)+)")
_HYP = re.compile(r"^([^\W\d][\w'₀-₉✝]*(?:\s+[^\W\d][\w'₀-₉✝]*)*)\s+:\s", re.UNICODE)
_KEYWORDS = frozenset("fun let have show from in if then else match with do by at Type Sort Prop case this motive".split())
_VARLIKE = re.compile(r"[₀-₉✝]|^h[A-Z0-9_']|^h[a-z]{0,2}$|^[a-zA-Z][₀-₉0-9']*$|^[uv]_\d|^inst")


def split_state(state: str, drop_instances: bool = False) -> tuple[list[str], list[str], set[str]]:
    """Hypothesis lines (types), target texts, and local names of a pretty-printed state.  ``drop_instances``
    leaves out the type-class context (hypotheses named ``inst✝``)."""
    hyps, targets, local = [], [], set()
    cur: list[str] = []
    for line in (state or "").split("\n"):
        if line.startswith("⊢"):
            targets.append(line[1:])
            cur = targets
            continue
        if line.startswith("case "):
            continue
        m = _HYP.match(line)
        if m and not line.startswith(" "):
            local.update(m.group(1).split())
            if drop_instances and m.group(1).startswith("inst"):
                cur = None
                continue
            hyps.append(line[m.end():])
            cur = hyps
        elif line.startswith(" ") and cur is not None:
            cur.append(line)
    if not targets and not hyps:
        targets = [state or ""]
    for text in hyps + targets:
        for b in _BINDER.finditer(text):
            for nm in re.findall(r"[^\W\d][\w'₀-₉✝]*", b.group(1)):
                local.add(nm)
    return hyps, targets, local


def constants(text: str, local: set[str], lab: Labeller, namespaces: tuple[str, ...]) -> list[tuple[str, str | None, str]]:
    """``(constant, area, tier)`` of every global constant and notation in ``text`` in printed order (repeats kept)."""
    out = []
    for m in _NOTATION_RE.finditer(text):
        nm = NOTATION[m.group(0)]
        out.append((m.start(), nm, lab.name_area(nm) if nm in lab.files else None, "notation"))
    for m in _IDENT.finditer(text):
        dot, tok = m.group(1), m.group(2)
        if tok in _KEYWORDS:
            continue
        parts = tok.split(".")
        if dot or parts[0] in local:
            parts = parts[1:] if not dot else parts
            if not parts:
                continue
            field = parts[0]
            if len(field) <= 2 or _VARLIKE.search(field):
                continue
            c, a, t = lab.resolve(field, ())
            out.append((m.start(), c or field, a, "field:" + t))
            continue
        if len(tok) <= 2 or tok in local or _VARLIKE.search(parts[0]):
            continue
        c, a, t = lab.resolve(tok, namespaces)
        out.append((m.start(), c or tok, a, t))
    out.sort(key=lambda r: r[0])
    return [(c, a, t) for _, c, a, t in out]


def theorem_namespaces(proof_id: str) -> tuple[str, ...]:
    name = str(proof_id).split(":", 1)[-1]
    parts = name.split(".")[:-1]
    return tuple(".".join(parts[:k]) for k in range(len(parts), 0, -1))


def step_constants(steps: pd.DataFrame, lab: Labeller, *, target_only: bool = False, drop_instances: bool = False,
                   max_chars: int = 20000, log=print) -> list[list[tuple[str, str | None, str]]]:
    out = []
    t0 = time.time()
    for k, (pid, st) in enumerate(zip(steps["proof_id"].astype(str), steps["state_before"].fillna("").astype(str))):
        st = st[:max_chars]
        hyps, targets, local = split_state(st, drop_instances)
        text = "\n".join(targets if target_only else hyps + targets)
        out.append(constants(text, local, lab, theorem_namespaces(pid)))
        if k and k % 50000 == 0:
            log(f"  {k} states ({time.time() - t0:.0f}s)")
    return out


def label_steps(consts: list[list[tuple[str, str | None, str]]], *, tie: str = "rare", weight: str = "count",
                df: Counter | None = None, n_states: int | None = None) -> tuple[list[str | None], pd.DataFrame]:
    """Majority area of each step's distinct resolved constants.  ``tie``: ``rare`` (area of the rarest
    constant) or ``first`` (first printed).  ``weight``: ``count`` or ``idf``."""
    if df is None:
        df = Counter(c for cs in consts for c in {c for c, a, _ in cs if a})
        n_states = len(consts)
    n = max(n_states or len(consts), 1)
    labels, rows = [], []
    for cs in consts:
        seen: dict[str, str] = {}
        for c, a, _ in cs:
            if a and c not in seen:
                seen[c] = a
        if not seen:
            labels.append(None)
            rows.append((0, 0.0, None))
            continue
        score: Counter = Counter()
        for c, a in seen.items():
            score[a] += math.log(n / max(df.get(c, 1), 1)) + 1e-9 if weight == "idf" else 1.0
        best = max(score.values())
        top = [a for a, v in score.items() if abs(v - best) < 1e-12]
        if len(top) == 1:
            lab = top[0]
        elif tie == "first":
            lab = next(a for c, a in seen.items() if a in top)
        else:
            lab = min(((df.get(c, 1), a) for c, a in seen.items() if a in top))[1]
        labels.append(lab)
        rows.append((len(seen), best / sum(score.values()), len(top) > 1))
    return labels, pd.DataFrame(rows, columns=["n_constants", "top_share", "tie"])


# --------------------------------------------------------------------------- the mapping in use


def mapping_rows(decls: pd.DataFrame, consts: list[list[tuple[str, str | None, str]]], amap: AreaMap | None = None) -> pd.DataFrame:
    """One row per folder key of the table (plus each override) that some goal constant used: the code it gives,
    whether it is glue, how many distinct constants and goal states it labelled, and the three most frequent
    constants.  ``override`` marks rows where a goal-specific override replaces the table's code."""
    amap = amap or AreaMap.load()
    files = decls.groupby("name")["file"].first().to_dict()
    per: dict = defaultdict(lambda: {"constants": Counter(), "areas": Counter()})
    for cs in consts:
        seen = set()
        for c, a, _ in cs:
            if c in seen or c not in files:
                continue
            seen.add(c)
            rel = _norm_path(files[c]).split("Mathlib/", 1)[-1][:-5]
            key = amap._match(rel, amap.areas) or rel.split("/")[0]
            ov = next((k for k in FILE_OVERRIDES if rel == k or rel.startswith(k + "/")), None)
            ns = next((k for k in NAMESPACE_OVERRIDES if c.startswith(k)), None)
            row = (key, ov or "", ns or "")
            per[row]["constants"][c] += 1
            per[row]["areas"][a or "none"] += 1
    out = []
    for (key, ov, ns), v in per.items():
        out.append({"folder": key, "table_code": amap.areas.get(key), "glue": amap._match(key, amap.glue) is not None,
                    "file_override": ov, "namespace_override": ns,
                    "codes_used": ", ".join(f"{a} {n / sum(v['areas'].values()):.0%}" for a, n in v["areas"].most_common(3)),
                    "distinct_constants": len(v["constants"]), "mentions": int(sum(v["constants"].values())),
                    "top_constants": ", ".join(c for c, _ in v["constants"].most_common(3))})
    return pd.DataFrame(out).sort_values("mentions", ascending=False).reset_index(drop=True)


# --------------------------------------------------------------------------- analysis

DEFAULT_PILOT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_PILOT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_EXPERT = "data/expert/labels.csv"
DEFAULT_CASE_STEPS = "data/case_labels/data/cases/nim"
DEFAULT_CASE_JUDGES = "data/case_labels/results/ai_vs_human_nim"
DEFAULT_OUT = "results/goal-constants"
CASE_GROUPS = {"human": ("carleson", "pnt", "sphere_packing"), "ai": ("navier_stokes", "euler"), "mixed": ("rh",)}
CASE_JUDGES = {"nemotron": "nvidia_nemotron-3.5-super-vl-120b-a12b", "stepfun": "stepfun-ai_step-5-preview",
               "glm": "z-ai_glm-5.3-flash"}
LOFO_FOLDERS = ("Algebra", "Analysis", "Topology", "MeasureTheory", "Order", "Data", "CategoryTheory", "RingTheory",
                "LinearAlgebra", "NumberTheory", "GroupTheory", "FieldTheory", "Probability", "Combinatorics",
                "SetTheory", "AlgebraicGeometry", "Geometry")


def _key(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["proof_id"] = df["proof_id"].astype(str)
    df["step"] = pd.to_numeric(df["step"]).astype("int64")
    return df


def kappa(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, object), np.asarray(b, object)
    if len(a) == 0:
        return float("nan")
    po = float((a == b).mean())
    cats = sorted(set(a) | set(b))
    pa = np.array([(a == c).mean() for c in cats])
    pb = np.array([(b == c).mean() for c in cats])
    pe = float((pa * pb).sum())
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def agreement(a: pd.Series, b: pd.Series, *, n_boot: int = 1000, seed: int = 0, groups: np.ndarray | None = None) -> dict:
    """Exact agreement and Cohen's kappa on the steps both label, with a bootstrap over ``groups`` (proofs)."""
    ok = a.notna().to_numpy() & b.notna().to_numpy()
    x, y = a.to_numpy(object)[ok], b.to_numpy(object)[ok]
    out = {"n_both": int(ok.sum()), "n_a": int(a.notna().sum()), "n_b": int(b.notna().sum()),
           "agreement": float((x == y).mean()) if len(x) else float("nan"), "kappa": kappa(x, y)}
    if len(x) and n_boot:
        rng = np.random.default_rng(seed)
        g = np.asarray(groups)[ok] if groups is not None else np.arange(len(x))
        ug, gi = np.unique(g, return_inverse=True)
        hit = np.bincount(gi, weights=(x == y).astype(float), minlength=len(ug))
        cnt = np.bincount(gi, minlength=len(ug)).astype(float)
        W = rng.multinomial(len(ug), np.full(len(ug), 1 / len(ug)), size=n_boot)
        b = (W @ hit) / np.maximum(W @ cnt, 1)
        out["agreement_ci"] = [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))]
    return out


def shuffle_ratio(steps: pd.DataFrame, labels, *, n_boot: int = 2000, seed: int = 0) -> dict:
    """Switch rate over the exact within-proof shuffle expectation (``context_free.switch_summary``) on the
    labelled steps, proofs with 2+ labelled steps."""
    from .context_free import switch_summary

    a = pd.DataFrame({"proof_id": steps["proof_id"].to_numpy(), "step": steps["step"].to_numpy(),
                      "area": pd.Series(labels, dtype=object).to_numpy()})
    a = a[a["area"].notna()]
    n = a.groupby("proof_id")["area"].transform("size")
    a = a[n >= 2]
    if a.proof_id.nunique() < 2:
        return {"n_proofs": int(a.proof_id.nunique())}
    s, _ = switch_summary(a, n_boot=n_boot, n_shuffle=20, seed=seed)
    return {k: s[k] for k in ("n_proofs", "n_steps", "switch_rate", "shuffle_rate", "ratio", "ratio_ci")}


class Matcher:
    """The paper's within-proof matched ratio (``confound.matched_ratio``) for any label column of one steps
    table, building the content matrices once.  Bootstrap weights are drawn once over all proofs of the table,
    so ratios of two label columns can be compared on the same resamples (``calibrated``)."""

    def __init__(self, steps: pd.DataFrame, *, n_boot: int = 2000, seed: int = 0, log=print):
        from .confound import build_matrices
        from .context_free import proof_bootstrap

        self.steps = steps.reset_index(drop=True)
        self.M = build_matrices(self.steps, log)
        self.ids = np.unique(self.steps["proof_id"].astype(str).to_numpy())
        self.W = proof_bootstrap(len(self.ids), n_boot, seed)
        self.parts: dict = {}

    def ratio(self, labels, *, n_boot: int | None = None, cells: tuple[str, ...] = ("all3", "headline"),
              name: str | None = None) -> dict:
        from .confound import Pairs, matched_ratio, strip

        y = pd.Series(labels, dtype=object).replace("", None).to_numpy(object)
        pr = Pairs(self.steps, y, self.M)
        if pr.P < 2:
            return {"proofs": int(pr.P)}
        g = np.searchsorted(self.ids, pr.proof_ids.astype(str))
        W = self.W[: (n_boot if n_boot is not None else len(self.W)), g]
        out: dict = {"proofs": int(pr.P)}
        for c in cells:
            raw = matched_ratio(pr.switch, pr.lag, pr.cells(c), pr.proof, pr.P, W=W if len(W) else None)
            A, N, F, _ = raw["_per_proof"]
            if name:
                Ag, Fg = np.zeros(len(self.ids)), np.zeros(len(self.ids))
                Ag[g], Fg[g] = A, F
                self.parts[(name, c)] = (Ag, Fg)
            r = strip(raw)
            keys = ("ratio_wp", "ratio_wp_ci", "ratio_pooled", "n_adjacent_matched", "adjacent_rate", "far_rate_matched",
                    "mh_z")
            sub = {k: r[k] for k in keys if k in r}
            if c == cells[0]:
                out.update(sub)
            else:
                out[c] = sub
        out["cell"] = cells[0]
        return out

    def calibrated(self, num: str, den: str, cell: str = "all3") -> dict:
        """``ratio(num) / ratio(den)`` with paired bootstrap over the same proof resamples."""
        An, Fn = self.parts[(num, cell)]
        Ad, Fd = self.parts[(den, cell)]
        point = (An.sum() / Fn.sum()) / (Ad.sum() / Fd.sum())
        with np.errstate(invalid="ignore", divide="ignore"):
            b = ((self.W @ An) / (self.W @ Fn)) / ((self.W @ Ad) / (self.W @ Fd))
        b = b[np.isfinite(b)]
        return {"ratio": float(point), "ratio_ci": [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))]}


def _fmt(v, d=3) -> str:
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "–"
    return f"{v:.{d}f}"


def _ci(r: dict, k: str, d=3) -> str:
    v = r.get(k)
    lo, hi = r.get(k + "_ci", [None, None]) if isinstance(r.get(k + "_ci"), (list, tuple)) else (None, None)
    return f"{_fmt(v, d)} [{_fmt(lo, d)}, {_fmt(hi, d)}]" if lo is not None else _fmt(v, d)


def variant_labels(steps: pd.DataFrame, decls: pd.DataFrame, amap: AreaMap, variants: Iterable[str], log=print) -> dict:
    """Label columns for each variant name (see the module notes) and per-step constant lists of the main one."""
    cache: dict = {}
    out: dict = {}

    def consts(glue=False, strict=False, drop=None, target=False, overrides=True, no_inst=False):
        k = (glue, strict, drop, target, overrides, no_inst)
        if k not in cache:
            lab = Labeller(decls, amap, glue=glue, strict=strict, drop_folder=drop, overrides=overrides)
            cache[k] = step_constants(steps, lab, target_only=target, drop_instances=no_inst, log=log)
        return cache[k]

    for v in variants:
        if v == "main":
            c = consts()
            out[v], info = label_steps(c)
            out["_main_consts"], out["_main_info"] = c, info
        elif v == "target":
            out[v] = label_steps(consts(target=True))[0]
        elif v == "glue":
            out[v] = label_steps(consts(glue=True))[0]
        elif v == "no_inst":
            out[v] = label_steps(consts(no_inst=True))[0]
        elif v == "first":
            out[v] = label_steps(consts(), tie="first")[0]
        elif v == "idf":
            out[v] = label_steps(consts(), weight="idf")[0]
        elif v == "strict":
            out[v] = label_steps(consts(strict=True))[0]
        elif v == "no_overrides":
            out[v] = label_steps(consts(overrides=False))[0]
        elif v.startswith("drop:"):
            out[v] = label_steps(consts(drop=v.split(":", 1)[1]))[0]
            cache.pop((False, False, v.split(":", 1)[1], False, True, False), None)
        log(f"  variant {v}: {np.mean([x is not None for x in out[v]]):.3f} labelled")
    return out


def _judge(path: Path, judge: str | None = None) -> pd.DataFrame:
    from .bridges import judge_areas, read_table

    a, _ = judge_areas(read_table(path), judge=judge)
    return _key(a)


def run(decls=DEFAULT_DECLS, pilot_steps=DEFAULT_PILOT_STEPS, pilot_labels=DEFAULT_PILOT_LABELS, expert=DEFAULT_EXPERT,
        case_steps=DEFAULT_CASE_STEPS, case_judges=DEFAULT_CASE_JUDGES, out=DEFAULT_OUT, *, n_boot: int = 2000,
        n_boot_variant: int = 500, lofo: Iterable[str] = LOFO_FOLDERS, skip_cases: bool = False, skip_pilot: bool = False,
        log=print) -> dict:
    from .coherence_checks import HAIKU, SONNET
    from .switches import KEY

    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    D = load_index(decls)
    amap = AreaMap.load()
    S: dict = {"inputs": {"decls": str(decls), "n_decls": int(len(D)), "pilot_steps": str(pilot_steps),
                          "pilot_labels": str(pilot_labels), "expert": str(expert), "case_steps": str(case_steps),
                          "case_judges": str(case_judges)},
               "n_boot": n_boot, "n_boot_variant": n_boot_variant, "majority": MAJORITY}

    def save():
        S["seconds"] = round(time.time() - t0)
        (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
        (out / "REPORT.md").write_text(report(S))

    if skip_pilot and (out / "summary.json").exists():
        S.update({k: v for k, v in json.loads((out / "summary.json").read_text()).items() if k not in ("cases", "seconds")})
    if not skip_pilot:
        # ---------------------------------------------------------------- pilot (LeanDojo, the 0.90 headline set)
        st = _key(pd.read_parquet(pilot_steps, columns=["proof_id", "step", "file_path", "tactic", "state_before"]))
        st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
        variants = ["main", "no_inst", "target", "glue", "first", "idf", "strict", "no_overrides"] + [f"drop:{f}" for f in lofo]
        log(f"pilot: {len(st)} steps, {st.proof_id.nunique()} proofs")
        V = variant_labels(st, D, amap, variants, log)
        lab = st[KEY].copy()
        for v in variants:
            lab["const_" + v.replace(":", "_")] = V[v]
        info = V["_main_info"]
        lab["n_constants"], lab["top_share"], lab["tie"] = info.n_constants.values, info.top_share.values, info.tie.values
        lab["constants"] = [";".join(f"{c}={a}" for c, a in dict((c, a) for c, a, _ in cs if a).items()) for cs in V["_main_consts"]]
        lab.to_parquet(out / "pilot_labels.parquet", index=False)

        # coverage, resolution tiers and area mix
        tiers = Counter(t for cs in V["_main_consts"] for _, _, t in cs)
        main = pd.Series(V["main"], dtype=object)
        S["coverage"] = {"pilot_steps": int(len(st)), "labelled_share": float(main.notna().mean()),
                         "steps_with_any_constant": float(np.mean([len(cs) > 0 for cs in V["_main_consts"]])),
                         "mean_distinct_resolved": float(info.n_constants[info.n_constants > 0].mean()),
                         "tie_share": float(info.tie.fillna(False).astype(bool).mean()),
                         "top_share_median": float(info.top_share[info.n_constants > 0].median()),
                         "tiers": dict(tiers.most_common()),
                         "variants": {v: float(pd.Series(V[v], dtype=object).notna().mean()) for v in variants},
                         "area_mix": {k: float(x) for k, x in main.value_counts(normalize=True).head(15).items()}}
        # constant-level rows: which constants and folders carry the labels (the mapping table in use)
        cnt = Counter((c, a) for cs in V["_main_consts"] for c, a in {(c, a) for c, a, _ in cs if a})
        top = pd.DataFrame([(c, a, n) for (c, a), n in cnt.most_common(300)], columns=["constant", "area", "states"])
        top.to_csv(out / "top_constants.csv", index=False)
        mapping_rows(D, V["_main_consts"], amap).to_csv(out / "mapping_rows.csv", index=False)
        save()

        # judges
        raw = pilot_labels
        J = {"consensus": _judge(raw), "haiku": _judge(raw, HAIKU), "sonnet": _judge(raw, SONNET)}
        for k, a in J.items():
            st = st.drop(columns=[k], errors="ignore").merge(a.rename(columns={"area": k}), on=KEY, how="left")
        for k in J:
            st[k] = st[k].where(st[k].notna(), None)
        assert (st[KEY].to_numpy() == lab[KEY].to_numpy()).all()
        groups = st.proof_id.to_numpy()
        S["agreement"] = {}
        for k in J:
            S["agreement"][f"constants vs {k}"] = agreement(main, st[k], groups=groups)
        S["agreement"]["haiku vs sonnet"] = agreement(st["haiku"], st["sonnet"], groups=groups)
        for v in variants[1:]:
            S["agreement"][f"constants[{v}] vs consensus"] = agreement(pd.Series(V[v], dtype=object), st["consensus"],
                                                                       groups=groups, n_boot=0)
        # agreement by how clear the constant vote is
        S["agreement_by_share"] = []
        ts = info.top_share.to_numpy(float)
        for lo, hi in ((0, 0.5), (0.5, 0.75), (0.75, 1.0001)):
            m = (ts >= lo) & (ts < hi) & (info.n_constants.to_numpy() > 0)
            r = agreement(main[m], st.loc[m, "consensus"], n_boot=0)
            S["agreement_by_share"].append({"top_share": f"[{lo:.2f}, {min(hi, 1):.2f}]", **r})
        # confusion with the consensus judge (top areas)
        both = main.notna() & st["consensus"].notna()
        conf = pd.crosstab(st.loc[both, "consensus"], main[both])
        conf.to_csv(out / "confusion_consensus.csv")
        save()

        # expert labels
        if expert and Path(expert).exists():
            ex = _key(pd.read_csv(expert, dtype={"msc": str}))
            ex = ex[(ex["skip"].fillna(0).astype(int) == 0) & ex["msc"].notna()].copy()
            ex["msc"] = ex["msc"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(2)
            e = ex.merge(st[KEY + list(J)], on=KEY, how="left").merge(
                lab[KEY + ["const_main", "const_target", "n_constants"]], on=KEY, how="left")
            S["expert"] = {"n": int(len(e))}
            for stratum, m in (("all", np.ones(len(e), bool)), ("sure", e["unsure"].fillna(0).astype(int).eq(0).to_numpy()),
                               ("unsure", e["unsure"].fillna(0).astype(int).eq(1).to_numpy())):
                sub = e[m]
                row = {"n": int(len(sub))}
                for k in ["const_main", "const_target"] + list(J):
                    row[k] = agreement(sub["msc"], sub[k].where(sub[k].notna(), None), n_boot=1000, groups=sub["proof_id"].to_numpy())
                # like for like: steps the constants label
                cm = sub["const_main"].notna()
                for k in J:
                    row[f"{k}_on_constant_steps"] = agreement(sub.loc[cm, "msc"], sub.loc[cm, k].where(sub.loc[cm, k].notna(), None),
                                                              n_boot=0)
                S["expert"][stratum] = row
            e.to_csv(out / "expert_comparison.csv", index=False)
            save()

        # within-proof matched ratio (the paper's headline method) and shuffle ratio
        log("pilot matched ratios")
        MT = Matcher(st, n_boot=n_boot, log=log)
        S["matched"] = {}
        for k in ("consensus", "haiku", "sonnet"):
            S["matched"][k] = MT.ratio(st[k].to_numpy(object), name=k)
        S["matched"]["constants"] = MT.ratio(main.to_numpy(object), name="constants")
        on_judged = main.where(st["consensus"].notna(), None)
        S["matched"]["constants on judge-labelled steps"] = MT.ratio(on_judged.to_numpy(object), name="constants_j")
        S["calibrated"] = {f"{k} / constants": {c: MT.calibrated(k, "constants", c) for c in ("all3", "headline")}
                           for k in ("consensus", "haiku", "sonnet")}
        S["calibrated"]["consensus / constants on judge-labelled steps"] = {
            c: MT.calibrated("consensus", "constants_j", c) for c in ("all3", "headline")}
        S["shuffle"] = {"consensus": shuffle_ratio(st, st["consensus"]), "constants": shuffle_ratio(st, main)}
        log(f"  consensus {S['matched']['consensus'].get('ratio_wp')}, constants {S['matched']['constants'].get('ratio_wp')}")
        save()
        S["sensitivity"] = []
        for v in variants:
            y = pd.Series(V[v], dtype=object)
            r = MT.ratio(y.to_numpy(object), n_boot=n_boot_variant, cells=("all3",)) if v != "main" else S["matched"]["constants"]
            S["sensitivity"].append({"variant": v, "labelled": float(y.notna().mean()),
                                     "agree_consensus": S["agreement"].get(f"constants[{v}] vs consensus",
                                                                           S["agreement"]["constants vs consensus"])["agreement"],
                                     **{k: r.get(k) for k in ("ratio_wp", "ratio_wp_ci", "proofs")}})
            log(f"  {v}: {r.get('ratio_wp')}")
            save()
        del MT

    # ---------------------------------------------------------------- case studies
    if not skip_cases:
        S["cases"] = []
        for group, names in CASE_GROUPS.items():
            f = Path(case_steps) / f"{group}_steps.parquet"
            if not f.exists():
                continue
            cs_ = _key(pd.read_parquet(f, columns=["proof_id", "step", "source", "file_path", "tactic", "state_before",
                                                   "nested_parent"]))
            cs_ = cs_[~cs_["nested_parent"].astype(str).str.lower().eq("true")]
            cs_ = cs_.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
            log(f"case group {group}: {len(cs_)} denested steps")
            CV = variant_labels(cs_, D, amap, ["main", "no_inst", "target", "glue", "first", "idf", "strict"], log)
            cs_["constants"] = CV["main"]
            judges = {}
            for jn, jd in CASE_JUDGES.items():
                p = Path(case_judges) / jd / group / "labels.parquet"
                if p.exists():
                    a = _judge(p)
                    judges[jn] = a
                    cs_ = cs_.merge(a.rename(columns={"area": jn}), on=KEY, how="left")
                    cs_[jn] = cs_[jn].where(cs_[jn].notna(), None)
            cs_[["proof_id", "step", "source", "constants"] + list(judges)].to_parquet(out / f"case_{group}_labels.parquet",
                                                                                      index=False)
            for name in names:
                sub = cs_[cs_["source"] == name].reset_index(drop=True)
                if sub.empty:
                    continue
                MTc = Matcher(sub, n_boot=n_boot, log=log)
                row = {"case": name, "group": group, "steps": int(len(sub)), "proofs": int(sub.proof_id.nunique()),
                       "labelled": float(pd.Series(sub["constants"], dtype=object).notna().mean())}
                row["constants_all"] = {**shuffle_ratio(sub, sub["constants"], n_boot=n_boot),
                                        "rho": MTc.ratio(sub["constants"].to_numpy(object))}
                sens = {}
                for v in ("no_inst", "target", "glue", "first", "idf", "strict"):
                    lv = pd.Series(CV[v], dtype=object)[cs_["source"].eq(name).to_numpy()].reset_index(drop=True)
                    sens[v] = shuffle_ratio(sub, lv, n_boot=n_boot_variant).get("ratio")
                row["constants_variants_shuffle_ratio"] = sens
                for jn in judges:
                    jl = sub[jn]
                    judged = sub.proof_id.isin(set(sub.loc[jl.notna(), "proof_id"]))
                    sj = sub[judged].reset_index(drop=True)
                    if sj.empty:
                        continue
                    row[jn] = {"judge": shuffle_ratio(sj, sj[jn], n_boot=n_boot),
                               "constants_same_proofs": shuffle_ratio(sj, sj["constants"], n_boot=n_boot),
                               "agreement": agreement(sj["constants"], sj[jn], groups=sj.proof_id.to_numpy(), n_boot=500)}
                S["cases"].append(row)
                log(f"  {name}: constants ratio {row['constants_all'].get('ratio')} rho {row['constants_all']['rho'].get('ratio_wp')}")
                save()
                del MTc
        log("case contrast (AI minus human)")
        S["case_contrast"] = case_contrast(out, n_boot=n_boot)
    save()
    return S


def case_contrast(out: str | Path, *, n_boot: int = 2000, n_perm: int = 2000, seed: int = 0) -> dict:
    """AI-written minus human-written ratio under the constant labels, with ``ai_human.group_comparison`` (projects
    weighted equally, two-level bootstrap, length adjustment), the same test the paper uses for the judges. Reads
    ``case_<group>_labels.parquet`` from ``out``. ``constants`` uses every proof; ``<judge>`` and
    ``constants on <judge> proofs`` use the proofs that judge labelled, so the two are like for like."""
    from .ai_human import _finish, group_comparison
    from .context_free import switch_summary

    out = Path(out)
    frames = {g: pd.read_parquet(out / f"case_{g}_labels.parquet") for g in ("human", "ai", "mixed")
              if (out / f"case_{g}_labels.parquet").exists()}
    if "human" not in frames or "ai" not in frames:
        return {}
    allc = pd.concat(frames.values(), ignore_index=True)
    groups = {c: g for g, names in CASE_GROUPS.items() for c in names}

    def per_proof(df: pd.DataFrame, col: str, case: str) -> pd.DataFrame | None:
        a = df[["proof_id", "step", col]].rename(columns={col: "area"})
        a = a[a["area"].notna()]
        a = a[a.groupby("proof_id")["area"].transform("size") >= 2]
        if a.proof_id.nunique() < 2:
            return None
        _, d = switch_summary(a, n_boot=2, n_shuffle=1, seed=seed)
        p = d["per_proof"].rename(columns={"rate": "switch_rate", "exp": "shuffle"})
        p["has_switch"] = (p["switch_rate"] > 0).astype(float)
        return _finish(p, case, "constants")

    res = {}
    labellings = {"constants": ("constants", None)}
    for j in CASE_JUDGES:
        if j in allc:
            labellings[j] = (j, j)
            labellings[f"constants on {j} proofs"] = ("constants", j)
    for name, (col, mask) in labellings.items():
        rows = []
        for case in dict.fromkeys(allc["source"]):
            sub = allc[allc["source"] == case]
            if mask is not None:
                keep = set(sub.loc[sub[mask].notna(), "proof_id"])
                sub = sub[sub["proof_id"].isin(keep) & sub[mask].notna()]
            p = per_proof(sub, col, case)
            if p is not None and len(p) >= 30:
                rows.append(p)
        if not rows:
            continue
        d = pd.concat(rows, ignore_index=True)
        r = {}
        for contrast, g in (("ai_vs_human", groups), ("mixed_vs_human", {k: ("ai" if v == "mixed" else v) for k, v in
                                                                         groups.items() if v != "ai"})):
            g2 = {k: v for k, v in g.items() if k in set(d["case"])}
            o = group_comparison(d[d["case"].isin(g2)], g2, n_boot, n_perm, 0.05, seed)
            if "plain" in o:
                r[contrast] = {k: o[k] for k in ("ai_projects", "human_projects", "plain", "length_adjusted")}
                r[contrast]["project_permutation"] = o.get("project_permutation")
        res[name] = r
    return res


def report(S: dict) -> str:
    L = ["# Judge-free step areas from the constants in each goal", ""]
    c = S.get("coverage", {})
    L += ["Each step is labelled by the Mathlib home of the constants its goal mentions (definitions, structures, "
          "classes, fields, constructors and common notation), mapped to top-level MSC 2020 codes by "
          "`configs/premise_msc.yaml` plus the goal-specific overrides in `markov_lean.goal_constants`. "
          "No language model is involved. Logic, set, basic order and coercion constants (the table's glue and null "
          "folders, and Lean core) give no area.", ""]
    if c:
        L += ["## Coverage (LeanDojo pilot proofs)", "",
              f"- {c['pilot_steps']} steps; {c['steps_with_any_constant']:.1%} mention a constant we read, "
              f"**{c['labelled_share']:.1%} get an area**.",
              f"- Mean distinct area-bearing constants per labelled step: {c['mean_distinct_resolved']:.2f}; "
              f"median top-area share {c['top_share_median']:.2f}; ties broken by rarity on {c['tie_share']:.1%} of steps.",
              f"- Resolution tiers (constant mentions): " + ", ".join(f"{k} {v}" for k, v in c["tiers"].items()),
              f"- Area mix: " + ", ".join(f"{k} {v:.1%}" for k, v in c["area_mix"].items()), ""]
    A = S.get("agreement")
    if A:
        L += ["## Agreement with the judges (pilot, steps both label)", "",
              "| pair | steps | agreement [95% CI] | Cohen's kappa |", "|---|---|---|---|"]
        for k, r in A.items():
            if "[" in k:
                continue
            L.append(f"| {k} | {r['n_both']} | {_ci(r, 'agreement')} | {_fmt(r['kappa'])} |")
        L += ["", "By how clear the constant vote is (share of the step's constants in the winning area):", "",
              "| top share | steps | agreement with consensus |", "|---|---|---|"]
        for r in S.get("agreement_by_share", []):
            L.append(f"| {r['top_share']} | {r['n_both']} | {_fmt(r['agreement'])} |")
        L.append("")
    E = S.get("expert")
    if E:
        L += ["## Agreement with the expert labels", "",
              "| stratum | n | constants (full state) | constants (target only) | consensus judge | Haiku | Sonnet |",
              "|---|---|---|---|---|---|---|"]
        for s in ("all", "sure", "unsure"):
            r = E.get(s)
            if not r:
                continue
            cell = lambda k: f"{_ci(r[k], 'agreement')} (n={r[k]['n_both']})"
            L.append(f"| {s} | {r['n']} | {cell('const_main')} | {cell('const_target')} | {cell('consensus')} | "
                     f"{cell('haiku')} | {cell('sonnet')} |")
        L.append("")
    M = S.get("matched")
    if M:
        L += ["## Within-proof matched ratio (pilot)", "",
              "Adjacent-step switch rate over far-step switch rate at matched goal content inside one proof "
              "(`confound.matched_ratio`; the paper reports the version matched on all three similarity measures); below 1 means neighbouring steps share an area more often "
              "than content alone predicts.", "",
              "| labels | proofs | ratio, all three similarity measures [95% CI] | ratio, cosine cells only | adjacent / far switch rate |",
              "|---|---|---|---|---|"]
        for k, r in M.items():
            L.append(f"| {k} | {r.get('proofs')} | {_ci(r, 'ratio_wp')} | {_ci(r.get('headline', {}), 'ratio_wp')} | "
                     f"{_fmt(r.get('adjacent_rate'))} / {_fmt(r.get('far_rate_matched'))} |")
        if S.get("calibrated"):
            L += ["", "Judge ratio over constant-label ratio on the same bootstrap resamples (the constant labels read one "
                  "goal at a time, so their matched ratio is what goal content alone produces):", "",
                  "| ratio | all three measures | cosine cells only |", "|---|---|---|"]
            for k, v in S["calibrated"].items():
                L.append(f"| {k} | {_ci(v['all3'], 'ratio')} | {_ci(v['headline'], 'ratio')} |")
        sh = S.get("shuffle", {})
        if sh:
            L += ["", "Switch rate over the within-proof shuffle: " + "; ".join(
                f"{k} {_ci(v, 'ratio')} ({v.get('n_proofs')} proofs)" for k, v in sh.items())]
        L.append("")
    if S.get("sensitivity"):
        L += ["## Sensitivity to the mapping (pilot)", "",
              "| variant | labelled | agreement with consensus | matched ratio, all three measures [95% CI] |", "|---|---|---|---|"]
        for r in S["sensitivity"]:
            L.append(f"| {r['variant']} | {r['labelled']:.1%} | {_fmt(r['agree_consensus'])} | {_ci(r, 'ratio_wp')} |")
        L.append("")
    if S.get("cases"):
        L += ["## Case studies (denested steps)", "",
              "Shuffle ratio = switch rate / within-proof shuffle expectation (as in the case tables); "
              "rho = within-proof matched ratio.", "",
              "| case | constants: all proofs, shuffle ratio | rho | judge (shuffle ratio, same proofs) | constants, same proofs | agreement |",
              "|---|---|---|---|---|---|"]
        for r in S["cases"]:
            ca = r["constants_all"]
            js = [j for j in CASE_JUDGES if j in r]
            jtxt = "; ".join(f"{j} {_ci(r[j]['judge'], 'ratio')}" for j in js) or "–"
            ctxt = "; ".join(f"{_ci(r[j]['constants_same_proofs'], 'ratio')}" for j in js) or "–"
            atxt = "; ".join(f"{j} {_fmt(r[j]['agreement']['agreement'])}" for j in js) or "–"
            L.append(f"| {r['case']} | {_ci(ca, 'ratio')} ({ca.get('n_proofs')} proofs) | {_ci(ca['rho'], 'ratio_wp')} | "
                     f"{jtxt} | {ctxt} | {atxt} |")
        L += ["", "Constant-label shuffle ratio under each variant:", "",
              "| case | " + " | ".join(("no_inst", "target", "glue", "first", "idf", "strict")) + " |", "|---" * 7 + "|"]
        for r in S["cases"]:
            v = r["constants_variants_shuffle_ratio"]
            L.append(f"| {r['case']} | " + " | ".join(_fmt(v.get(k)) for k in ("no_inst", "target", "glue", "first", "idf", "strict")) + " |")
        L.append("")
    if S.get("case_contrast"):
        L += ["## AI-written minus human-written (constant labels)", "",
              "Projects weighted equally, two-level bootstrap over projects and proofs (`ai_human.group_comparison`, "
              "the paper's test). AI: navier_stokes, euler; human: carleson, pnt, sphere_packing; mixed: rh.", "",
              "| labels | AI ratio | human ratio | AI - human [95% CI] | length-adjusted AI - human [95% CI] | mixed - human |",
              "|---|---|---|---|---|---|"]
        for name, r in S["case_contrast"].items():
            a = r.get("ai_vs_human")
            if not a:
                continue
            m = r.get("mixed_vs_human", {}).get("plain")
            def dd(x):
                return f"{x['ratio_difference']:+.3f} [{x['ratio_difference_ci95'][0]:+.3f}, {x['ratio_difference_ci95'][1]:+.3f}]"
            L.append(f"| {name} | {a['plain']['ai']['ratio']:.3f} | {a['plain']['human']['ratio']:.3f} | {dd(a['plain'])} | "
                     f"{dd(a['length_adjusted'])} | {dd(m) if m else '–'} |")
        L.append("")
    L += [f"_Run time {S.get('seconds', 0)} s; {S.get('n_boot')} bootstrap resamples over proofs "
          f"({S.get('n_boot_variant')} for variants)._", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.goal_constants", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("index", help="build the declaration index from Mathlib checkouts")
    a.add_argument("--mathlib", action="append", required=True, help="checkout[=version]; repeatable, first wins")
    a.add_argument("--out", default=str(DEFAULT_DECLS))
    b = sub.add_parser("label", help="label one steps table")
    b.add_argument("--decls", default=str(DEFAULT_DECLS))
    b.add_argument("--steps", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--target-only", action="store_true")
    c = sub.add_parser("analyse", help="coverage, agreement, matched and case ratios, sensitivity")
    c.add_argument("--decls", default=str(DEFAULT_DECLS))
    c.add_argument("--pilot-steps", default=DEFAULT_PILOT_STEPS)
    c.add_argument("--pilot-labels", default=DEFAULT_PILOT_LABELS)
    c.add_argument("--expert", default=DEFAULT_EXPERT)
    c.add_argument("--case-steps", default=DEFAULT_CASE_STEPS)
    c.add_argument("--case-judges", default=DEFAULT_CASE_JUDGES)
    c.add_argument("--out", default=DEFAULT_OUT)
    c.add_argument("--n-boot", type=int, default=2000)
    c.add_argument("--n-boot-variant", type=int, default=500)
    c.add_argument("--skip-cases", action="store_true")
    c.add_argument("--skip-pilot", action="store_true", help="keep the pilot results in --out/summary.json, redo the cases")
    c.add_argument("--lofo", default=",".join(LOFO_FOLDERS), help="folders to leave out one at a time ('' for none)")
    k = sub.add_parser("contrast", help="AI minus human under the constant labels, from the saved case labels")
    k.add_argument("--out", default=DEFAULT_OUT)
    k.add_argument("--n-boot", type=int, default=2000)
    r = sub.add_parser("report", help="rewrite REPORT.md from summary.json")
    r.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    if args.cmd == "index":
        frames = []
        for spec in args.mathlib:
            path, _, ver = spec.partition("=")
            d = build_index(path)
            d["version"] = ver or Path(path).name
            frames.append(d)
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        pd.concat(frames, ignore_index=True).to_parquet(args.out, index=False)
    elif args.cmd == "label":
        steps = _key(pd.read_parquet(args.steps))
        lab = Labeller(load_index(args.decls))
        cs = step_constants(steps, lab, target_only=args.target_only)
        labels, info = label_steps(cs)
        o = steps[["proof_id", "step"]].assign(area=labels, n_constants=info.n_constants.values,
                                               top_share=info.top_share.values)
        o.to_parquet(args.out, index=False)
        print(f"{np.mean([x is not None for x in labels]):.1%} of {len(o)} steps labelled -> {args.out}")
    elif args.cmd == "analyse":
        run(args.decls, args.pilot_steps, args.pilot_labels, args.expert, args.case_steps, args.case_judges, args.out,
            n_boot=args.n_boot, n_boot_variant=args.n_boot_variant, skip_cases=args.skip_cases, skip_pilot=args.skip_pilot,
            lofo=[f for f in args.lofo.split(",") if f])
    elif args.cmd == "contrast":
        f = Path(args.out) / "summary.json"
        S = json.loads(f.read_text())
        S["case_contrast"] = case_contrast(args.out, n_boot=args.n_boot)
        f.write_text(json.dumps(S, indent=1, default=float))
        (Path(args.out) / "REPORT.md").write_text(report(S))
        print(json.dumps({k: {c: v[c]["plain"]["ratio_difference"] for c in v} for k, v in S["case_contrast"].items()}))
    elif args.cmd == "report":
        S = json.loads((Path(args.out) / "summary.json").read_text())
        (Path(args.out) / "REPORT.md").write_text(report(S))
    return 0


if __name__ == "__main__":
    sys.exit(main())
