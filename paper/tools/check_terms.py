"""Check that every term in the paper is defined before it is used.

Reads paper/main.tex in input order, splits the text into parts (abstract, main
text, appendix, and each figure or table caption on its own), and for each term
reports where it is first used and where it is first defined.  A term is defined
in a part when its definition pattern matches there; the appendix may also rely
on a definition in the main text.  Captions must stand alone, so an acronym or
symbol used in a caption needs its definition (or its spelled-out name) in that
caption.  Run from the repository root:  python paper/tools/check_terms.py
"""
import re
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]

# (term, use pattern, definition pattern, checked in captions)
TERMS = [
    ("Lean", r"\bLean\b", r"Lean proof assistant|proof assistant Lean|Lean is a proof assistant", False),
    ("Mathlib", r"\bMathlib\b", r"Mathlib,\s+(Lean's|the)\s+[\w\s-]*librar|Lean's\s+[\w\s-]*library,?\s+Mathlib", False),
    ("tactic", r"\btactics?\b", r"tactics?,\s+commands?\s+that", False),
    ("goal", r"\bgoals?\b", r"goals?,\s+the\s+propositions?\s+(that|still|left)", False),
    ("LLM", r"\bLLMs?\b", r"large\s+language\s+model\s+\(LLM", True),
    ("MSC", r"\bMSC\b", r"Mathematics Subject\s+Classification", True),
    ("judge", r"\bjudges?\b", r"judges?,\s+(models|LLMs)\s+that", False),
    ("area", r"\bareas?\b", r"areas?\s+(is|are)\s+(its|their|the|a)\s+(two-digit|top-level)|area,\s+(its|the|a)\s+(two-digit|top-level)|areas?\s+to\s+be\s+(its|their)\s+(two-digit|top-level)", False),
    ("switch", r"\bswitch(es|ed|ing)?\b", r"switch(es)?\s+area\s+when|change\s+area\s+at\s+least\s+once", False),
    ("gold set", r"\bgold\b", r"gold\s+set\s+of", False),
    ("Cohen's kappa", r"Cohen's", r"chance-corrected\s+agreement|corrected\s+for\s+chance|extension\s+of\s+Cohen's", True),
    ("kappa", r"\\kappa", r"Cohen's\s+\$\\kappa\$|Fleiss' \$\\kappa|chance-corrected|corrected\s+for\s+chance", True),
    ("Fleiss' kappa", r"Fleiss", r"Fleiss'\s+\$\\kappa\$,\s+(the|which)|Fleiss'\s+\$\\kappa\s*=[^$]*\$,\s+(where|the)", True),
    ("raw ratio rho", r"\$\\rho\$|\$\\rho\s*=|raw\s+(coherence\s+)?ratio", r"raw\s+coherence\s+ratio\s+\$\\rho", False),
    ("matched ratio rho_wp", r"\\rho_\{\\mathrm\{wp\}\}|matched\s+ratio", r"within-proof\s+matched\s+ratio\s+(\$\\rho_\{\\mathrm\{wp\}\}\$\s+)?compares|matched\s+ratio[^.]*compares\s+adjacent|compares\s+adjacent\s+steps\s+with\s+steps|\(the\s+matched\s+ratio\)|\(adjacent\s+steps\s+against", True),
    ("classifier-adjusted ratio", r"classifier-adjusted", r"classifier-adjusted\s+ratio\s+divides|dividing\s+by\s+the\s+classifier's\s+ratio", False),
    ("goal-only classifier", r"goal-only\s+(classifier|labeller|model)", r"classifier\s+that\s+(reads|labels|sees)\s+(one|each)\s+goal|labellers?\s+that\s+see\s+one\s+goal|label\s+each\s+goal\s+on\s+its\s+own", True),
    ("premise", r"\bpremises?\b", r"\((its|their)\s+premises\)|\(premises\)|their\s+premises|areas?\s+of\s+(the\s+)?(a\s+)?lemmas?\s+(a\s+)?(the\s+)?step\s+cites|premises?,\s+the\s+lemmas|premises\s+of\s+a\s+step\s+are\s+the\s+lemmas", True),
    ("consensus", r"\bconsensus\b", r"consensus\s+(label|area|code)s?,?\s+(\(?the\s+)?(code|areas?)\s+both|[Cc]onsensus\s+labels?\s+(are|is)\s+the|consensus\s+labels?,\s+the\s+areas?\s+both|consensus\s+codes?\s+\(the\s+code|consensus\s+\(the\s+area", True),
    ("TF-IDF", r"TF-IDF", r"term\s+frequency", True),
    ("Jaccard", r"Jaccard", r"Jaccard\s+similarity\s+\(|Jaccard\s+similarity,\s+the", True),
    ("Markov state model", r"Markov\s+state\s+model|\bMSM\b", r"Markov\s+state\s+model[^.,]*,\s+(a|which)\s|Markov\s+state\s+models?\s+\(MSMs?\)", True),
    ("MSM (acronym)", r"\bMSMs?\b", r"\(MSMs?\)", True),
    ("macrostate", r"macrostates?", r"macrostates?,\s+(sets|groups)|macrostates?\s+\(|\(sets\s+of\s+goal\s+states|metastable\s+sets,\s+the\s+macrostates", True),
    ("microstate", r"microstates?", r"microstates?,\s+(small|clusters|groups)|microstates?\s+\(", True),
    ("NMI", r"\bNMI\b", r"normalized\s+mutual\s+information", True),
    ("AMI", r"\bAMI\b", r"adjusted\s+mutual\s+information", True),
    ("ARI", r"\bARI\b", r"adjusted\s+Rand", True),
    ("PCCA+", r"PCCA", r"PCCA\+?,?\s+(a|which)|Perron", True),
    ("VAMP", r"VAMP", r"variational\s+approach", True),
    ("Wilson interval", r"Wilson", r"Wilson\s+(score\s+)?intervals?\s+(for|,)|Wilson\s+score", True),
    ("Holm", r"Holm", r"Holm('s)?\s+(step-down|correction|method|adjustment)|Holm-adjusted\s+for", True),
    ("UMAP", r"umap|UMAP", r"uniform\s+manifold\s+approximation", True),
    ("SVD", r"\bSVD\b", r"singular\s+value\s+decomposition", True),
    ("LeanDojo", r"LeanDojo", r"LeanDojo,\s+(a|which)", False),
    ("miniF2F", r"miniF2F", r"miniF2F\s+benchmark\s+of", False),
    ("PutnamBench", r"PutnamBench", r"PutnamBench[\w\s,]*(benchmark|problems)", False),
    ("ProofNet", r"ProofNet", r"ProofNet[\w\s,]*(benchmark|problems)", False),
    ("miniCTX", r"miniCTX", r"miniCTX\s+evaluates", False),
    ("PNT+", r"PNT\+", r"\(PNT\+\)", True),
    ("PFR", r"\bPFR\b", r"\(PFR\)", True),
    ("RH", r"\bRH\b", r"\(RH\)", True),
    ("shuffle expectation", r"shuffle\s+expectation", r"expectation\s+when\s+the\s+proof's\s+own\s+labels|shuffle\s+expectation,\s+the|shuffle\s+expectation\s+\(", True),
    ("rho_cm", r"\\rho_\{\\mathrm\{cm\}\}", r"cross-proof\s+(matched\s+)?ratio\s+\$\\rho_\{\\mathrm\{cm\}\}", True),
    ("PPI", r"\bPPI\b", r"\(PPI\)", True),
    ("DSL", r"\bDSL\b", r"\(DSL\)", True),
    ("prevalence", r"[Pp]revalence", r"[Pp]revalence,?\s+the\s+share|at\s+least\s+once\s+\(the\s+prevalence\)", False),
    ("bridge lemma", r"bridge\s+lemmas?", r"bridge\s+lemmas?,\s+(a|lemmas)", False),
    ("pilot", r"\bpilot\b", r"pilot\s+(set|proofs),\s+the", True),
    ("Nemotron", r"Nemotron", r"Nemotron\s+3\.5", False),
    ("GLM", r"\bGLM\b", r"GLM\s+5\.3", False),
    ("MiniMax", r"MiniMax", r"MiniMax\s+M", False),
    ("Mistral", r"Mistral", r"Mistral\s+(Large|Medium|Small|\d)", False),
    # DRAFT (Dec 14 r13): the Step judge is now the StepFun judge (defined as StepFun's Step~5 preview).
    ("StepFun judge", r"StepFun|\bStep\b(?!\s+\d|~\d|-)", r"StepFun's\s+Step~?\s*5", False),
    ("implied timescale", r"implied\s+timescales?", r"implied\s+timescales?\s+\$t_i|implied\s+timescales?,\s+the", True),
    ("Chapman-Kolmogorov", r"Chapman", r"Chapman--Kolmogorov\s+test\s+checks", True),
    ("target", r"\btargets?\b", r"target\s+is\s+the\s+statement|targets?,\s+the\s+statements?|targets?\s+\(the\s+statements?|the\s+target\s+is\s+the\s+statement", True),
    ("best-first search", r"best-first", r"best-first\s+search,\s+which|best-first\s+search\s+\(|search,\s+which\s+expands", False),
]

# Plain-English uses that may precede a term's formal definition in the same part
# (the title question itself says "areas of mathematics").
PLAIN = {"area": r"\bareas?\s+of\s+mathematics"}

INPUT = re.compile(r"\\input\{([^}]+)\}|\\IfFileExists\{([^}]+)\}\{\\input\{[^}]+\}\}\{\}")


def strip_comment(line):
    line = re.sub(r"(?<!\\)%.*", "", line)
    # file names and code in \texttt are not prose
    return re.sub(r"\\texttt\{[^}]*\}", lambda m: " " * len(m.group(0)), line)


def flatten(path, out, part):
    for i, raw in enumerate(path.read_text().splitlines(), 1):
        line = strip_comment(raw)
        if path.name == "main.tex":
            if r"\begin{abstract}" in line:
                part = "abstract"
            elif r"\end{abstract}" in line:
                part = "main"
            elif r"\appendix" in line:
                part = "appendix"
            elif "\\bibliography" in line:
                part = None
        m = INPUT.search(line)
        if m:
            name = m.group(1) or m.group(2)
            f = PAPER / (name if name.endswith(".tex") else name + ".tex")
            if f.exists() and not name.startswith(("macros", "results")):
                part = flatten(f, out, part) or part
            continue
        if part:
            out.append((part, f"{path.relative_to(PAPER)}:{i}", line))
    return part


def build():
    rows = []
    flatten(PAPER / "main.tex", rows, None)
    parts, captions = {}, []
    text, where = {}, {}
    for part, loc, line in rows:
        text.setdefault(part, []).append(line)
        where.setdefault(part, []).append(loc)
    for part in text:
        s, idx = "", []
        for line, loc in zip(text[part], where[part]):
            s += line + "\n"
            idx += [loc] * (len(line) + 1)
        # pull captions out as their own parts
        out, oidx, k = "", [], 0
        for m in re.finditer(r"\\caption\{", s):
            if m.start() < k:
                continue
            depth, j = 1, m.end()
            while depth and j < len(s):
                depth += {"{": 1, "}": -1}.get(s[j], 0)
                j += 1
            label = re.search(r"\\label\{([^}]+)\}", s[j:j + 400])
            captions.append((f"caption {label.group(1) if label else '?'}", s[m.end():j - 1], idx[m.end():j - 1]))
            out += s[k:m.start()]
            oidx += idx[k:m.start()]
            k = j
        out += s[k:]
        oidx += idx[k:]
        parts[part] = (out, oidx)
    return parts, captions


def first(pattern, s, idx):
    m = re.search(pattern, s)
    return (m.start(), idx[m.start()]) if m else (None, None)


def main():
    parts, captions = build()
    problems, table = 0, []
    for term, use, dfn, in_caps in TERMS:
        for part in ("abstract", "main", "appendix"):
            s, idx = parts.get(part, ("", []))
            u, uloc = first(use, s, idx)
            if u is None:
                continue
            d, dloc = first(dfn, s, idx)
            ok = d is not None and d <= u + 400
            if not ok and d is not None and term in PLAIN:
                # every use before the definition must be the plain-English phrase
                early = [m.start() for m in re.finditer(use, s[:d])]
                plain = {m.start() for m in re.finditer(PLAIN[term], s[:d])}
                ok = all(e in plain for e in early)
                if ok:
                    uloc += " (plain English)"
            if part == "appendix" and not ok:
                ms, midx = parts["main"]
                md, mdloc = first(dfn, ms, midx)
                if md is not None:
                    ok, dloc = True, "main " + mdloc
            if not ok and d is not None:
                dloc = f"{dloc} (after use)"
            table.append((term, part, uloc, dloc or "-", "ok" if ok else "FIX"))
            problems += not ok
        if in_caps:
            for name, s, idx in captions:
                u, uloc = first(use, s, idx)
                if u is None:
                    continue
                d, dloc = first(dfn, s, idx)
                ok = d is not None and d <= u + 400
                table.append((term, name, uloc, dloc or "-", "ok" if ok else "FIX"))
                problems += not ok
    show = sys.argv[1:] != ["--all"]
    for row in table:
        if not show or row[4] == "FIX":
            print(" | ".join(row))
    print(f"{problems} term uses before definition", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
