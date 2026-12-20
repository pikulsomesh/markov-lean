"""LaTeX and CSV output for the case-study walkthroughs (see :mod:`markov_lean.walkthroughs`).

``write_tex(built, out_dir)`` takes the per-case dictionaries that ``walkthroughs.build_case`` returns and writes:

* ``appendix_case_studies.tex``: one appendix section with a subsection per case study (ratio and 95% interval,
  most frequent area pairs, return share, a table of the five chosen proofs, and the walkthrough of one of them,
  the typical switching proof by default, with a step table and the notes at its switches; ``full=True`` walks
  through all five);
* ``main_case_studies.tex``: a short main-text paragraph that points to it;
* ``case_stats.csv`` and ``walkthrough_steps.csv``: the numbers behind both, ready for a figure.

The LaTeX needs ``booktabs``, ``longtable`` and the paper's ``\\msc`` macro, and is safe for pdflatex.
"""
from __future__ import annotations

import csv
import math
import re
from pathlib import Path

from .cases import tex_escape

JUDGE_SHORT = {"Step": "Step", "Claude": "Claude", "Nemotron": "Nem.", "GLM": "GLM", "Claude Haiku": "Haiku",
               "Claude Sonnet": "Sonnet", "Premise": "Premise"}
CASE_ORDER = ["rh", "navier_stokes", "euler", "sphere_packing", "pnt", "carleson", "pfr"]
AUTHORSHIP = {"ai": "AI-written", "human": "human-written", "mixed": "mixed"}
ROLE_NAME = {"typical": "Typical", "typical_switching": "Typical switching", "long_coherent": "Long, coherent",
             "frequent_switcher": "Frequent switcher", "back_and_forth": "Back and forth"}
# The proof each case walks through in the paper when not every walkthrough is printed.
SHOWN_ROLE = "typical_switching"
# Characters that cases.tex_escape does not know; it would print them as "?".
_EXTRA = {
    "−": "$-$", "–": "--", "—": "---", "’": "'", "‘": "`", "“": "``", "”": "''", "×": r"$\times$",
    "ö": r"\"{o}", "é": r"\'{e}", "è": r"\`{e}", "ü": r"\"{u}", "á": r"\'{a}", "í": r"\'{i}",
    "Θ": r"$\Theta$", "Ω": r"$\Omega$", "Λ": r"$\Lambda$", "Γ": r"$\Gamma$", "Δ": r"$\Delta$", "Σ": r"$\Sigma$",
    "Φ": r"$\Phi$", "Ψ": r"$\Psi$", "η": r"$\eta$", "κ": r"$\kappa$", "τ": r"$\tau$", "ι": r"$\iota$",
    "ρ": r"$\rho$", "ξ": r"$\xi$", "ζ": r"$\zeta$", "θ": r"$\theta$", "χ": r"$\chi$", "ν": r"$\nu$",
    "₃": r"$_3$", "₄": r"$_4$", "₅": r"$_5$", "₆": r"$_6$", "₇": r"$_7$", "₈": r"$_8$", "₉": r"$_9$",
    "¹": r"$^1$", "³": r"$^3$", "⁴": r"$^4$", "ᶜ": r"$^c$", "↦": r"$\mapsto$", "⊤": r"$\top$", "⊥": r"$\bot$",
    "≪": r"$\ll$", "≫": r"$\gg$", "∣": r"$\mid$", "⌊": r"$\lfloor$", "⌋": r"$\rfloor$", "⌈": r"$\lceil$",
    "⌉": r"$\rceil$", "√": r"$\surd$", "∂": r"$\partial$", "∇": r"$\nabla$", "≈": r"$\approx$",
    "∅": r"$\emptyset$", "⇑": r"$\Uparrow$", "⇒": r"$\Rightarrow$", "↥": r"$\uparrow$", "ℓ": r"$\ell$",
    "✝": r"$^\dagger$", "𝓑": r"$\mathcal{B}$", "𝓝": r"$\mathcal{N}$", "𝓘": r"$\mathcal{I}$", "𝓛": r"$\mathcal{L}$",
    "𝓜": r"$\mathcal{M}$", "𝒬": r"$\mathcal{Q}$", "𝔠": r"$\mathfrak{c}$", "𝔰": r"$\mathfrak{s}$",
    "𝔓": r"$\mathfrak{P}$", "𝔗": r"$\mathfrak{T}$", "𝔸": r"$\mathbb{A}$", "ℙ": r"$\mathbb{P}$",
    "ℍ": r"$\mathbb{H}$", "⁻": r"$^-$", "⁵": r"$^5$", "⁶": r"$^6$", "⁷": r"$^7$", "⁸": r"$^8$", "ᶠ": r"$^f$",
    "ˣ": r"$^x$", "ₑ": r"$_e$", "ₐ": r"$_a$", "ₗ": r"$_l$", "ᵢ": r"$_i$", "₊": r"$_+$", "⧸": "/",
    "⟪": r"$\langle\!\langle$", "⟫": r"$\rangle\!\rangle$", "⋯": r"$\cdots$", "⨍": r"$\int$", "⊓": r"$\sqcap$",
    "⟂": r"$\perp$",
    "⨆": r"$\bigsqcup$", "⋃": r"$\bigcup$", "⋂": r"$\bigcap$", "∑'": r"$\sum'$", " ": "~",
}


def esc(text, breaks: str = "") -> str:
    """Escape for pdflatex, covering the extra symbols above; anything still unknown becomes '?'."""
    out = []
    for c in str(text):
        out.append(_EXTRA[c] if c in _EXTRA else tex_escape(c, breaks))
    return "".join(out).replace("$$", "{}")


def strip_comments(code: str) -> str:
    """Lean source without its comments (``-- ...`` to end of line, ``/- ... -/`` blocks), so authors' notes
    such as TODOs are not printed as if they were part of the proof."""
    code = re.sub(r"/-.*?-/", " ", str(code), flags=re.S)
    return re.sub(r"--[^\n]*", " ", code)


def path_tex(path: str) -> str:
    """A file path in typewriter type, breakable after / . _ and between camel-case words."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", r"\\allowbreak{}", esc(path, "/._"))


def prose(text: str | None) -> str:
    """Escape annotation prose, setting `code` spans in typewriter type."""
    if not text:
        return ""
    parts = re.split(r"`([^`]+)`", text.strip())
    return "".join(r"\texttt{" + esc(p, " (") + "}" if i % 2 else esc(p) for i, p in enumerate(parts))


def num(x, digits: int = 3) -> str:
    return "--" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{digits}f}"


def ratio_text(s: dict) -> str:
    lo, hi = (s.get("ratio_ci") or [None, None])
    return f"{num(s.get('ratio'), 2)} [{num(lo, 2)}, {num(hi, 2)}]"


def area_ref(code: str | None) -> str:
    return "--" if not code else rf"\msc{{{code}}}"


def _cut(text: str, n: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _primary_stats(case: dict) -> dict:
    return case["stats"].get(case["primary_judge"], {})


def _judges(case: dict) -> list[str]:
    return [j for j in case["judges"] if j in JUDGE_SHORT]


def _rows_to_show(steps: list[dict], full_upto: int = 22) -> list[dict | None]:
    """All steps for a short proof; for a long one, the first and last steps and one step either side of each
    switch, with None marking a gap."""
    if len(steps) <= full_upto:
        return list(steps)
    keep = {0, 1, 2, 3, len(steps) - 2, len(steps) - 1}
    for i, s in enumerate(steps):
        if s.get("switch"):
            keep.update({i - 1, i, i + 1})
    out, last = [], -1
    for i in sorted(k for k in keep if 0 <= k < len(steps)):
        if i > last + 1:
            out.append(None)
        out.append(steps[i])
        last = i
    return out


def step_table(case: dict, w: dict) -> str:
    judges = _judges(case)
    primary = case["primary_judge"]
    cols = "r p{0.46\\textwidth} " + " ".join("c" for _ in judges) + (" c" if len(judges) > 1 else "")
    head = [r"\#", "Tactic"] + [JUDGE_SHORT[j] for j in judges] + (["Agr."] if len(judges) > 1 else [])
    hdr = [r"\toprule", " & ".join(head) + r" \\", r"\midrule"]
    # A longtable, so a long proof breaks across pages with its header repeated.
    lines = [r"{\scriptsize", rf"\begin{{longtable}}{{{cols}}}", *hdr, r"\endfirsthead", *hdr, r"\endhead"]
    ncol = len(head)
    for s in _rows_to_show(w["steps"]):
        if s is None:
            lines.append(rf"\multicolumn{{{ncol}}}{{c}}{{\ldots}} \\")
            continue
        tac = r"\raggedright\texttt{" + esc(_cut(strip_comments(s["tactic"]), 110), " (,") + "}"
        if s.get("nested_parent"):
            tac += r" \textit{(nested)}"
        cells = []
        for j in judges:
            code = (s.get("labels") or {}).get(j)
            cell = code or "--"
            if j == primary and s.get("switch") and code:
                cell = rf"\textbf{{{code}}}"
            cells.append(cell)
        mark = r"$\triangleright$\," if s.get("switch") else ""
        row = [mark + str(s["step"]), tac] + cells
        if len(judges) > 1:
            row.append(num(s.get("agreement"), 1) if s.get("n_judges") else "--")
        lines.append(" & ".join(row) + r" \\")
    lines += [r"\bottomrule", r"\end{longtable}}"]
    return "\n".join(lines)


def walkthrough_tex(case: dict, w: dict) -> str:
    primary = case["primary_judge"]
    name = w["theorem"].split(".")[-1] if ":anon@" not in w["theorem"] else w["theorem"]
    head = (rf"\paragraph{{{ROLE_NAME.get(w['role'], w['role'])}: \texttt{{{esc(name, '._')}}}.}}"
            rf" From \texttt{{{path_tex(w.get('file_path') or '')}}}.")
    facts = (f" The proof has {w['n_steps']} steps, {w['n_labelled']} of them labelled; {primary} switches area "
             f"{w['n_switches']} time{'s' if w['n_switches'] != 1 else ''}")
    if w.get("n_returns"):
        facts += f" ({w['n_returns']} immediate return{'s' if w['n_returns'] != 1 else ''})"
    facts += f", a switch rate of {num(w['switch_rate'], 2)} against a shuffled rate of {num(w['shuffle_rate'], 2)}."
    if w.get("mean_agreement") is not None and len(_judges(case)) > 1:
        facts += f" Mean agreement with the plurality label is {num(w['mean_agreement'], 2)}."
    out = [head + facts]
    stmt = w.get("statement") or w.get("goal")
    if stmt:
        out.append(r"\begin{quote}\raggedright\scriptsize\ttfamily " + esc(_cut(strip_comments(stmt), 700), " (,:") + r"\end{quote}")
    if w.get("summary"):
        out.append(prose(w["summary"]))
    out.append(step_table(case, w))
    notes = [s for s in w["steps"] if s.get("switch") and s.get("note")]
    if notes:
        out.append(r"\begin{itemize}\setlength\itemsep{1pt}\small")
        for s in notes:
            frm, to = s.get("switch_from"), s.get("primary_area")
            out.append(rf"\item[] \textbf{{Step {s['step']}}} ({frm}$\to${to}). " + prose(s["note"]))
        out.append(r"\end{itemize}")
    return "\n\n".join(out)


def _pairs_text(case: dict) -> str:
    pairs = _primary_stats(case).get("top_pairs") or []
    bits = [rf"{p['areas'][0]}$\leftrightarrow${p['areas'][1]} ({100 * p['share']:.0f}\%)" for p in pairs[:3]]
    return ", ".join(bits)


def shown_walkthroughs(case: dict, full: bool) -> list[dict]:
    """The walkthroughs printed for a case: all of them, or the one with ``SHOWN_ROLE`` (else the first that
    switches, else the first)."""
    ws = case["walkthroughs"]
    if full or not ws:
        return list(ws)
    pick = next((w for w in ws if w["role"] == SHOWN_ROLE), None)
    pick = pick or next((w for w in ws if w.get("n_switches")), None) or ws[0]
    return [pick]


def chosen_table(case: dict) -> str:
    """One row per chosen proof: role, theorem, labelled steps, switches, immediate returns and switch rates."""
    c = case["case"]
    # a caption stands alone, so it names the case in full, with the short name where the full one lacks it
    full_name = case.get("long_title") or case["title"]
    if case["title"] not in full_name:
        full_name += f" ({case['title']})"
    lines = [r"\begin{table}[!htbp]", r"\centering", r"\footnotesize", r"\setlength{\tabcolsep}{4pt}",
             rf"\caption{{{esc(full_name)}: the five proofs chosen by the fixed rule, with {esc(case['primary_judge'])} "
             r"as the judge, and for each its labelled steps, switches, immediate returns, and the switch rate against the rate when "
             r"the proof's own labels are shuffled.}",
             rf"\label{{tab:wt-chosen:{c}}}", r"\begin{tabular}{l l r r r r r}", r"\toprule",
             r"Role & Theorem & Steps & Switches & Returns & Rate & Shuffled \\", r"\midrule"]
    for w in case["walkthroughs"]:
        # an unnamed declaration keeps the name of the declaration that holds it
        name = w["theorem"].split(":anon@")[0].split(".")[-1] + (" (unnamed)" if ":anon@" in w["theorem"] else "")
        lines.append(" & ".join([ROLE_NAME.get(w["role"], w["role"]), r"\texttt{" + esc(_cut(name, 34), "._") + "}",
                                 str(w["n_labelled"]), str(w["n_switches"]), str(w.get("n_returns") or 0),
                                 num(w["switch_rate"], 2), num(w["shuffle_rate"], 2)]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


# DRAFT v24 (Dec 20): raw LaTeX paragraph placed after a case's description (results/rebuild/transfer/REPORT.md,
# supplementary StepFun run, row Riemann hypothesis; prediction.csv and differences.csv rows rh,switch).
CASE_EXTRA = {
    "rh": (
        r"Mathlib's switch matrix predicts where this repository's switches go better than the other repositories do. "
        r"On its proofs of 8 or more tactics (585 switches), scored by log loss in bits per switch (lower is better), Mathlib's matrix gives 4.47 [4.21, 4.77] bits against 5.60 [5.28, 5.92] for a matrix estimated on the other StepFun-labelled repositories (leave one project out), a difference of $-1.13$ [$-1.53$, $-0.73$] bits in Mathlib's favour (Appendix~\ref{app:transfer}). "
        r"Mathlib's destination frequencies alone do about as well, 4.40 [4.22, 4.58] bits (Mathlib's matrix minus the frequencies: $+0.07$ [$-0.21$, $+0.40$]). "
        r"Mathlib's matrix comes from the Claude consensus and this repository's labels from StepFun, so the comparison also crosses judges."
    ),
}


def case_tex(case: dict, full: bool = False) -> str:
    c = case["case"]
    s = _primary_stats(case)
    primary = case["primary_judge"]
    out = [rf"\subsection{{{esc(case['title'])}}}", rf"\label{{app:wt:{c}}}"]
    repo = case.get("repo") or ""
    intro = (rf"{esc(case['long_title'])} ({AUTHORSHIP.get(case['authorship'], case['authorship'])}; "
             rf"\texttt{{{esc(repo.replace('https://github.com/', ''), '/-')}}}). "
             f"With {primary} as the judge, the {s.get('proofs', 0):,} labelled proofs switch area at "
             f"{num(s.get('switch_rate'))} per move against {num(s.get('shuffle'))} when each proof's own "
             f"labels are shuffled, a raw ratio $\\rho$ of {ratio_text(s)} (95\\% bootstrap interval over proofs). ")
    others = [(j, st) for j, st in case["stats"].items() if j != primary and not st.get("too_few") and st.get("ratio")]
    if others:
        intro += "The other judges give " + ", ".join(f"{esc(j)} {ratio_text(st)}" for j, st in others) + ". "
    if s.get("median_proof_switch_rate") is not None:
        intro += (f"The median proof has {num(s.get('median_length'), 0)} labelled steps and "
                  f"{100 * (s.get('share_with_switch') or 0):.0f}\\% of proofs switch at least once. ")
    if s.get("top_pairs"):
        intro += f"The most frequent pairs of areas at a switch are {_pairs_text(case)}. "
    if s.get("return_share") is not None:
        intro += (f"Of the switches, {100 * s['return_share']:.0f}\\% go straight back to the area they left, "
                  f"against {100 * s['return_share_shuffled']:.0f}\\% in shuffled proofs.")
    out.append(intro.strip())
    if case.get("case_summary"):
        out.append(prose(case["case_summary"]))
    if CASE_EXTRA.get(c):
        out.append(CASE_EXTRA[c])
    for w in shown_walkthroughs(case, full):
        out.append(walkthrough_tex(case, w))
    if not full:
        out.append(chosen_table(case))
    return "\n\n".join(out)


def stats_table(built: dict) -> str:
    lines = [r"\begin{table}[h]", r"\centering", r"\small",
             r"\caption{Case-study switch rates with the judge used for the walkthroughs. The raw ratio $\rho$ is the mean "
             r"switch rate over the mean within-proof shuffled rate, with a 95\% bootstrap interval over proofs; "
             r"returns are the share of switches that go straight back to the area they left, observed and in "
             r"shuffled proofs.}",
             r"\label{tab:wt-stats}", r"\begin{tabular}{l l l r r r l r r}", r"\toprule",
             r"Case & Written & Judge & Proofs & Switch & Shuffle & $\rho$ [95\% CI] & Returns & Shuffled \\",
             r"\midrule"]
    for c in CASE_ORDER:
        if c not in built:
            continue
        b = built[c]
        s = _primary_stats(b)
        lines.append(" & ".join([esc(b["title"]), AUTHORSHIP.get(b["authorship"], b["authorship"]),
                                 esc(b["primary_judge"]), f"{s.get('proofs', 0):,}", num(s.get("switch_rate")),
                                 num(s.get("shuffle")), ratio_text(s), num(s.get("return_share"), 2),
                                 num(s.get("return_share_shuffled"), 2)]) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


def judge_table(built: dict) -> str:
    judges = [j for j in ["Step", "Nemotron", "GLM", "Claude Haiku", "Claude Sonnet", "Claude"]
              if any(j in built[c]["stats"] for c in built)]
    lines = [r"\begin{table}[h]", r"\centering", r"\scriptsize",
             r"\caption{Raw ratio $\rho$ of each case study under each judge, with 95\% bootstrap "
             r"intervals over proofs. ``Claude'' is the steps where Claude Haiku and Claude Sonnet agree. A dash "
             r"means the judge labelled fewer than 50 proofs of the case.}",
             r"\label{tab:wt-judges}", r"\begin{tabular}{l " + "c " * len(judges) + "}", r"\toprule",
             "Case & " + " & ".join(JUDGE_SHORT[j] for j in judges) + r" \\", r"\midrule"]
    for c in CASE_ORDER:
        if c not in built:
            continue
        st = built[c]["stats"]
        cells = [ratio_text(st[j]) if j in st and not st[j].get("too_few") and st[j].get("ratio") else "--"
                 for j in judges]
        lines.append(esc(built[c]["title"]) + " & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


def appendix_tex(built: dict, full: bool = False) -> str:
    any_case = built[next(iter(built))]
    rule = any_case["selection_rule"].replace(any_case["primary_judge"] + " judge's", "case's main judge's")
    intro = [
        r"\section{Case-study walkthroughs}",
        r"\label{app:walkthroughs}",
        "% Written by `python -m markov_lean.walkthroughs export --tex DIR`; numbers come from the judges' labels.",
        (r"For each case study we walk through five of its proofs step by step, with every judge's area label for "
         r"each step and a short note on the mathematics at each switch. " if full else
         r"For each case study a fixed rule picks five proofs, listed in a table per case; we walk through one of "
         r"them, the typical switching proof, step by step, with every judge's area label for each step and a short "
         r"note on the mathematics at each switch. The walkthroughs of all five, with the same notes, are in the "
         r"released walkthrough files. ") +
        r"Table~\ref{tab:wt-stats} gives each "
        r"case's switch rate under the judge used for its walkthroughs (Step, the only judge that labelled every "
        r"project except PFR; for PFR, the steps where Claude Haiku and Claude Sonnet agree), and "
        r"Table~\ref{tab:wt-judges} gives $\rho$ under every judge.",
        prose(rule),
        r"\emph{Reading the tables.} A row is one tactic step, and a label is the \textsc{msc} 2020 two-digit area "
        r"a judge gave the goal before the step. A $\triangleright$ marks a step where the main judge's label "
        r"differs from its label at the previous labelled step, and that label is in bold. ``Agr.'' is the share "
        r"of judges that gave the plurality label. Steps marked nested are parents of nested tactic blocks, which "
        r"the extractor also records as separate steps. The judges of other families skipped them, so the counts "
        r"for the cases judged by StepFun leave them out; the Claude judges labelled some of them (none in the "
        r"AI-written parts), so the counts for PFR, whose main judge is the Claude pair, include those, as does the mean agreement of every case. For "
        r"proofs of more than 22 steps we show the first four and last two steps and the steps around each switch; "
        r"the column headed \# is the step number, and the other columns are judges. The "
        r"notes describe each switch from the tactic and goal; where a switch only follows a change of notation, "
        r"as when \texttt{linarith} or \texttt{positivity} closes a side inequality inside an analytic argument, "
        r"the note says so. The full goals, states and labels are in the released walkthrough files.",
        stats_table(built),
        judge_table(built),
    ]
    return "\n\n".join(intro + [case_tex(built[c], full) for c in CASE_ORDER if c in built]) + "\n"


def main_tex(built: dict, full: bool = False) -> str:
    ratios = []
    for c in CASE_ORDER:
        if c in built:
            s = _primary_stats(built[c])
            ratios.append((built[c]["title"], s, built[c]["primary_judge"]))
    lo = min(r[1]["ratio"] for r in ratios)
    hi = max(r[1]["ratio"] for r in ratios)
    rh = _primary_stats(built["rh"]) if "rh" in built else None
    rest = [s for t, s, j in ratios if t != built.get("rh", {}).get("title")]
    text = (
        "% Main-text paragraph pointing to the case-study appendix (generated by markov_lean.walkthroughs).\n"
        r"\paragraph{Case studies.} "
        f"In all seven case studies a proof switches area less often than its own steps would in random order: "
        f"the raw ratio $\\rho$ (Equation~\\ref{{eq:shuffle-main}}) runs from {lo:.2f} to {hi:.2f} "
        f"(Table~\\ref{{tab:wt-stats}}). "
        r"Appendix~\ref{app:walkthroughs} picks five proofs from each by a fixed rule rather "
        r"than by hand (a typical proof, a typical proof that switches, a long coherent proof, the proof that "
        r"switches most often and the proof with the most immediate returns) and walks through "
        + (r"each. " if full else r"the typical switching one. ")
    )
    never = sorted((1 - s["share_with_switch"], t) for t, s, j in ratios if s.get("share_with_switch") is not None)
    most = [n for n, t in never if n >= 0.5]
    few = [(n, t) for n, t in never if n < 0.5]
    if most:
        text += (f"In {_count(len(most))} of the {_count(len(never))} projects, {100 * min(most):.0f}--"
                 f"{100 * max(most):.0f}\\% of proofs never switch")
        text += "".join(f" ({esc(t)}: {100 * n:.0f}\\%)" for n, t in few) + ". "
    text += (r"A typical switching proof leaves its main area for a side condition or an auxiliary claim, such as "
             r"an inequality closed by \texttt{linarith}, and in most projects returns to it at the next switch. ")
    if rh and rest:
        rmin = min(s["return_share"] for s in rest)
        rmax = max(s["return_share"] for s in rest)
        text += (
            f"The Riemann hypothesis project, with the highest $\\rho$ ({ratio_text(rh)}), also goes back and forth "
            f"more often: {100 * rh['return_share']:.0f}\\% of its switches return at once to "
            f"the area they left, against {100 * rmin:.0f}--{100 * rmax:.0f}\\% in the other projects. Its most "
            f"frequent pair is {_pair_name(rh)}, "
        )
        text += r"and its walkthroughs show where the returns happen (Appendix~\ref{app:wt:rh})."
    return text + "\n"


AREA_NAMES = {"11": "number theory", "15": "linear and multilinear algebra", "13": "commutative algebra",
              "20": "group theory", "26": "real functions", "28": "measure and integration",
              "30": "functions of a complex variable", "35": "partial differential equations",
              "76": "fluid mechanics", "05": "combinatorics", "06": "order and lattices", "40": "sequences and series",
              "42": "harmonic analysis", "52": "convex and discrete geometry", "60": "probability", "94": "information"}


def _count(n: int) -> str:
    return ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"][n] if n < 10 else str(n)


def _top_pair(s: dict):
    p = (s.get("top_pairs") or [{}])[0].get("areas")
    return tuple(p) if p else None


def _pair_name(s: dict) -> str:
    a, b = _top_pair(s)
    na, nb = AREA_NAMES.get(a, f"area {a}"), AREA_NAMES.get(b, f"area {b}")
    return rf"{na} and {nb} (\msc{{{a}}}$\leftrightarrow$\msc{{{b}}})"


def write_csvs(built: dict, out: Path) -> None:
    with open(out / "case_stats.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["case", "title", "authorship", "judge", "primary", "proofs", "labelled_steps", "switch_rate",
                     "shuffle_rate", "ratio", "ratio_lo", "ratio_hi", "share_with_switch", "return_share",
                     "return_share_shuffled", "top_pair", "top_pair_share"])
        for c in CASE_ORDER:
            if c not in built:
                continue
            b = built[c]
            for j, s in b["stats"].items():
                if s.get("too_few"):
                    continue
                lo, hi = s.get("ratio_ci") or [None, None]
                tp = (s.get("top_pairs") or [{}])[0]
                wr.writerow([c, b["title"], b["authorship"], j, j == b["primary_judge"], s.get("proofs"),
                             s.get("labelled_steps"), s.get("switch_rate"), s.get("shuffle"), s.get("ratio"), lo, hi,
                             s.get("share_with_switch"), s.get("return_share"), s.get("return_share_shuffled"),
                             "-".join(tp.get("areas", [])), tp.get("share")])
    judges = sorted({j for b in built.values() for j in b["judges"]})
    with open(out / "walkthrough_steps.csv", "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["case", "role", "proof_id", "step", "tactic", "nested_parent", "primary_area", "area",
                     "agreement", "switch", "switch_from"] + [f"label_{j}" for j in judges])
        for c in CASE_ORDER:
            if c not in built:
                continue
            for w in built[c]["walkthroughs"]:
                for s in w["steps"]:
                    wr.writerow([c, w["role"], w["proof_id"], s["step"], s["tactic"], s.get("nested_parent"),
                                 s.get("primary_area"), s.get("area"), s.get("agreement"), s.get("switch"),
                                 s.get("switch_from")] + [(s.get("labels") or {}).get(j) for j in judges])


def write_tex(built: dict, out_dir, full: bool = False) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "appendix_case_studies.tex").write_text(appendix_tex(built, full))
    (out / "main_case_studies.tex").write_text(main_tex(built, full))
    write_csvs(built, out)
