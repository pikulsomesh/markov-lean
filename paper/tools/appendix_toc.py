"""Write paper/sections/appendix_toc.tex, the appendix table of contents.

The ICML style switches off \\addcontentsline, so \\tableofcontents stays empty.
This script lists every appendix \\section in input order, grouped under the
headings in GROUPS, as \\ref and \\pageref lines that LaTeX fills in.  SUPPORTS
names, for each section (and for the subsections listed there), the main-text
section or claim it supports, so the contents page doubles as a map.  Run from
the repository root after adding or moving an appendix section:
    python paper/tools/appendix_toc.py
"""
import re
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
OUT = PAPER / "sections" / "appendix_toc.tex"

# First section label of each group -> group heading.
GROUPS = {
    "app:repro": "Data and reproducibility",
    "app:area-chord": "Area switching: every check",
    "app:confound": "Runs at fixed goal similarity",
    "app:third-judge": "Checks on the labels",
    "app:dynamics": "Area dynamics, cited lemmas and retrieval",
    "app:projects": "Case studies and walkthroughs",
    "app:msm": "Without labels, and inside a prover",
    "app:formal": "Formal statements",
    "app:related": "Related work",
}

# DRAFT (Dec 14 r13): appendix map: what each appendix supports in the main text.
# Section labels are always listed; a subsection is listed only if it is a key here.
SUPPORTS = {
    "app:adjacent-far": r"adjacent and far switch rates by context, Sec.~\ref{sec:switches}",
    "app:confound-calibration": r"labeller no-order references, Sec.~\ref{sec:switches}",
    "app:expert-blind": r"blind expert pass, Sec.~\ref{sec:reliability}",
    "app:second-rater": r"second rater on the blind goals, Sec.~\ref{sec:reliability}",
    "app:haiku-noise": r"noise and Haiku's context gap, Sec.~\ref{sec:switches}",
    "app:label-alignment": r"off-by-one labels, Sec.~\ref{sec:switches}",
    "app:paired-stats": r"paired tree contrasts and shift curve, Sec.~\ref{sec:switches}",
    "app:proof-view-step": r"one step per request, Sec.~\ref{sec:switches}",
    # DRAFT r34: the Haiku one-step-per-request run, a subsection next to app:proof-view-step.
    "app:haiku-proof-view": r"one step per request, Haiku, Sec.~\ref{sec:switches}",
    "app:reading-order": r"copying along the reading order, Sec.~\ref{sec:switches}",
    "app:repo-order-compare": r"repositories against Mathlib, Sec.~\ref{sec:cases}",
    "app:rerun-blocks": r"measured one-step shifts, Sec.~\ref{sec:switches}",
    "app:shift-joint": r"shift share and the no-order range, Sec.~\ref{sec:switches}",
    # DRAFT v26 (Dec 20): title and support line no longer cut off after "permutation".
    "app:tree-null-ratio": r"tree ratio against its permutation baseline, Sec.~\ref{sec:tree}",
    "app:wt:rh": r"Riemann hypothesis walkthrough, Sec.~\ref{sec:cases}",
    "app:repro": r"data, code and the source of every number, Sec.~\ref{sec:data}",
    # DRAFT r17: every appendix subsection the main text cites is now listed (A.1, A.2, C.3, C.5, C.6, G.1, V.1, X.3).
    "app:judge-prompt": r"the judges' prompt, Sec.~\ref{sec:method}",
    "app:data-flow": r"the population behind each count",
    "app:area-chord": r"prevalence by rule and merged codes, Secs.~\ref{sec:reliability} and~\ref{sec:discussion}",
    "app:confound": r"$\rho_{\mathrm{wp}}$, Sec.~\ref{sec:coherence-def}",
    # DRAFT v26 (Dec 20): round 4: Tables three-ratios and contexts now sit in Appendix B, so no line names them as a
    # main-text claim (review-checks, error_persistence, names-hidden-vs-batched, one-goal, claude-one-goal, judge-free-agree); subject-notation has no
    # main-text claim (Sec. 7 cites only Appendix B for MSC classes).
    "app:review-checks": r"coherence checks, Sec.~\ref{sec:switches}",
    # DRAFT v26 (Dec 20): round 6: D.2 is cited only in Sec. reliability (disagreements at switches), not Sec. switches.
    "app:spec-resampling": r"disagreements at switches, Sec.~\ref{sec:reliability}; resampling units",
    # DRAFT r24: the relabelling sentence left Section switches; pointer now names the use that still holds.
    "app:order_trims": r"per-area error profiles, App.~\ref{app:error_persistence}",
    # DRAFT v26 (Dec 20): round 3: support lines checked against where the main text cites each appendix (C.5 for
    # the matched subset, Sec. 2.3; G.3, L.6 and H.2 have no main-text claim or sit in Table 1 or Table three-ratios;
    # N.1 to N.3 are background; O.2 holds the area filter; F.3's long proofs belong to Sec. 2's 48-step rule).
    "app:noise_lag": r"matched subset and the one-goal gap, Secs.~\ref{sec:coherence-def} and~\ref{sec:switches}",
    "app:rechecks": r"judge-free chance level, StepFun goal tree, Sec.~\ref{sec:switches}",
    "app:context-free": r"goal-only labellers, Secs.~\ref{sec:reliability} and~\ref{sec:switches}",
    # DRAFT r24: pointers checked against where the main text cites each appendix (sections/reframe/*.tex).
    "app:error_persistence": r"no-order range, Sec.~\ref{sec:switches}",
    "app:goal_focus": r"where label coherence sits, Sec.~\ref{sec:switches}",
    "app:goal_tree": r"goal tree, Sec.~\ref{sec:tree}",
    "app:tree-no-order": r"no-order range for tree edges, Sec.~\ref{sec:tree}",
    "app:routine-tactics": r"routine steps removed, Sec.~\ref{sec:switches}",
    "app:names-hidden-vs-batched": r"StepFun whole-proof and goal-only labels, Sec.~\ref{sec:switches}",
    "app:claude-one-goal": r"Claude one-goal labels, Sec.~\ref{sec:switches}",
    # DRAFT r24: new subsection with the population checks.
    "app:population-checks": r"reweighting, Sec.~\ref{sec:switches}; long proofs, Sec.~\ref{sec:method}",
    "app:two-judge-model": r"latent-class model, Sec.~\ref{sec:reliability} and Figure~\ref{fig:reliability}A",
    "app:third-judge": r"judge choice and the StepFun judge, Secs.~\ref{sec:method} and~\ref{sec:reliability}",
    "app:judge-switch-replication": r"single switches replicate poorly, Sec.~\ref{sec:reliability}",
    "app:judge-families": r"judges from other families, Sec.~\ref{sec:reliability}",  # round 5: "families", as the main text
    "app:gold-by-area": r"accuracy by area, Sec.~\ref{sec:reliability}",
    # DRAFT r20: two subsections the main text now cites.
    "app:gold-by-source": r"accuracy without name cues, Sec.~\ref{sec:reliability}",
    "app:folder-echo": r"labels and the theorem's folder; no main-text claim",
    "app:goal-constants": r"a judge-free labeller, Table~\ref{tab:depends}",
    "app:judge-free-agree": r"judge-free agreement with switches, Table~\ref{tab:depends}",  # r14: "floor" dropped; round 4: Table 1 prints its 22.1%
    "app:expert": r"expert check, Sec.~\ref{sec:reliability}",
    "app:ppi_exact": r"exact intervals, expert-corrected rate, Secs.~\ref{sec:coherence-def} and~\ref{sec:reliability}",
    "app:dynamics": r"detours and dominant area, Sec.~\ref{sec:home}",
    "app:home-model": r"home-and-excursion model, Sec.~\ref{sec:home}",
    "app:home-nulls": r"proofs keep their mix of areas, Sec.~\ref{sec:home}",
    "app:transition-structure": r"Sec.~\ref{sec:transitions} and Figure~\ref{fig:transitions}",
    "app:triggers": r"no main-text claim",
    "app:lemma-kinds": r"no main-text claim",
    "app:lemma-history": r"background to Sec.~\ref{sec:premises}",
    "app:retrieval": r"area filters in retrieval, Sec.~\ref{sec:premises}",
    "app:projects": r"case studies, Sec.~\ref{sec:projects}",
    "app:projects-like": r"one counting rule for every repository, Sec.~\ref{sec:projects}",
    "app:case-pairs": r"area pairs and what each project proves, Sec.~\ref{sec:projects}",
    "app:walkthroughs": r"case studies, Sec.~\ref{sec:projects}",
    # DRAFT r22: the main text cites this appendix (Sec. 4.2 label-free switch share; Sec. 4.4 MSM prior).
    "app:msm": r"no main-text claim",
    # DRAFT r17: the prover results now sit in Sec. 4.4, and the walkthroughs support the case studies of Sec. 4.5.
    "sec:search": r"provers, Sec.~\ref{sec:premises}",
    "app:search-paths": r"background to the provers, Sec.~\ref{sec:premises}",
    # DRAFT v26 (Dec 20): Section 5 no longer makes a next-area prediction claim (next_area_heldout.tex:116).
    "sec:suggest": r"no main-text claim",
    "app:next-area-heldout": r"no main-text claim",
    "app:move-bonus": r"no main-text claim",
    "app:embed": r"no main-text claim",
    "app:formal": r"definitions behind Sec.~\ref{sec:coherence-def}",
    "app:formal-noise": r"Proposition~\ref{prop:noise}, Sec.~\ref{sec:coherence-def}",
    "app:lean": r"no main-text claim",
    "app:related": r"Sec.~\ref{sec:related}",
    # DRAFT r27: subsections that hold text moved out of the main body, and the Figure 2A proof.
    "app:related-main": r"related work in full, Sec.~\ref{sec:related}",
    "app:tree-view-proof": r"Figure~\ref{fig:tree-view}A, Appendix~\ref{app:main-figures}",
    "app:main-full": r"every check behind Secs.~\ref{sec:reliability} and~\ref{sec:switches}",
    "app:downstream": r"retrieval and proof search, Sec.~\ref{sec:premises}",
    # r33: entries checked against where sections/reframe/*.tex cites each label (judge-prompt, area-chord,
    # claude-one-goal, third-judge, goal-constants, ppi_exact, projects-like, main-full corrected).
    # r31: every appendix subsection is listed, including those the main text reaches only through their section.
    "app:order_sim": r"persistent errors without order, Sec.~\ref{sec:switches}",
    "app:coherence-robustness": r"ratio across label sources and codes, Sec.~\ref{sec:switches}",
    # DRAFT v26 (Dec 20): the 269-proof run is the StepFun row of Table contexts, not of Table three-ratios (review_checks.tex).
    "app:one-goal": r"StepFun one goal per call, Sec.~\ref{sec:switches}",
    "app:bridge": r"no main-text claim",
    "app:context-pull": r"one goal read in different proofs, Sec.~\ref{sec:switches}",
    "app:propensity": r"propensity weights for $\rho_{\mathrm{wp}}$, Sec.~\ref{sec:switches}",
    "app:subject-notation": r"no main-text claim",
    "app:ts-order": r"order beyond the area mix, Sec.~\ref{sec:transitions}",
    "app:ts-direction": r"direction and potentials, Figure~\ref{fig:transitions}B",
    "app:ts-clusters": r"two groups of areas, Table~\ref{tab:depends}",
    "app:ts-mixing": r"how fast the area is forgotten, Figure~\ref{fig:transitions}C",
    "app:ts-hubs": r"hubs and bridges, Figure~\ref{fig:transitions}D",
    # DRAFT rebuild v1 (Dec 16): subsections added with the main-text rebuild.
    "app:ts-main-map": r"main text and long versions, Secs.~\ref{sec:reliability} and~\ref{sec:transitions}",
    "app:judge-stability": r"structure across judges, Sec.~\ref{sec:transitions}",
    "app:transfer": r"Figure~\ref{fig:repositories}C, Sec.~\ref{sec:projects}",
    # DRAFT v17: subsections cited from the main text.
    "app:context-structure": r"structure by reading context, Sec.~\ref{sec:transitions}",
    "app:one-goal-wide": r"Table~\ref{tab:depends}, every Mathlib proof, Secs.~\ref{sec:switches} and~\ref{sec:transitions}",
    "app:arrival-baseline": r"arrival against base rates, Sec.~\ref{sec:transitions}",
    "app:transfer-human": r"transfer from human-written repositories, Sec.~\ref{sec:projects}",
    "app:haiku-no-proof-label": r"no proof-level label, Sec.~\ref{sec:switches}",
    "app:embedding-cells": r"sentence-encoder cells, Sec.~\ref{sec:switches}",
    "app:proof-view-wide": r"one step per request on random proofs, Sec.~\ref{sec:switches}",
    "app:retrieval-recall": r"area filter and transition-aware retrieval, Sec.~\ref{sec:premises}",
    "app:main-figures": r"reading contexts and goal tree in full, Secs.~\ref{sec:reliability} and~\ref{sec:switches}",
    "app:triggers-terms": r"definitions for App.~\ref{app:triggers}",
    "app:triggers-families": r"no main-text claim",
    "app:triggers-length": r"no main-text claim",
    "app:triggers-disagree": r"judge disagreements, Sec.~\ref{sec:reliability}",
    "app:triggers-noise": r"disagreements and the ratio, Proposition~\ref{prop:noise}",
    "app:triggers-equal-goals": r"different areas for equal goals; no main-text claim",
    "app:triggers-limits": r"limits of App.~\ref{app:triggers}",
    "app:lh-reuse": r"reuse of crossing lemmas, background to Sec.~\ref{sec:premises}",
    "app:lh-at-switch": r"lemmas cited at switches, background to Sec.~\ref{sec:premises}",
    "app:lh-history": r"switching by file age and depth, background to Sec.~\ref{sec:premises}",
    "app:wt:navier_stokes": r"Navier--Stokes walkthrough, Sec.~\ref{sec:cases}",
    "app:wt:euler": r"Euler equations walkthrough, Sec.~\ref{sec:cases}",
    "app:wt:sphere_packing": r"sphere packing walkthrough, Sec.~\ref{sec:cases}",
    "app:wt:pnt": r"PNT+ walkthrough, Sec.~\ref{sec:cases}",
    "app:wt:carleson": r"Carleson walkthrough, Sec.~\ref{sec:cases}",
    "app:wt:pfr": r"PFR walkthrough, Sec.~\ref{sec:cases}",
    "sec:msm": r"no main-text claim",
    "sec:msm-results": r"no main-text claim",
    "app:checks": r"no main-text claim",
    "app:search": r"search settings and tables, Sec.~\ref{sec:premises}",
    "app:formal-msm": r"definitions behind App.~\ref{app:msm}",
    "app:formal-switch": r"switch statistics, Sec.~\ref{sec:coherence-def}",
    "app:formal-premise": r"definitions behind App.~\ref{app:bridge}",
    "app:formal-prior": r"area prior, Sec.~\ref{sec:premises}",
    "app:formal-embed": r"definitions behind App.~\ref{app:embed}",
    "app:related-more": r"earlier provers and further strands, Sec.~\ref{sec:related}",
}

# DRAFT r18: shorter contents-page titles for the two sections whose full titles overran the line.
SHORT = {
    # DRAFT v26 (Dec 20): round 3: the subsection's own title (rows wrap under a hanging indent since r18).
    "app:claude-one-goal": r"The Claude judges one goal at a time and with neighbours or lemmas",
    "app:rerun-blocks": r"Two identical Haiku calls: shifted labels and blocks",
    "app:shift-joint": r"Labels one step off: three estimates together",
    "app:tree-null-ratio": r"The goal-tree ratio against its permutation baseline",
    "app:paired-stats": r"Paired tree contrasts and the shift curve",
    "app:rechecks": r"Four further checks",
    "app:routine-tactics": r"The headline without routine tactics or classes 03, 06 and 68",
    "app:haiku-proof-view": r"Haiku with the whole proof shown, one step per request",
}

INPUT = re.compile(
    r"^\\input\{((?:sections|appendix_drafts)/[^}]+)\}"
    r"|^\\IfFileExists\{((?:sections|appendix_drafts)/[^}]+)\}",
    re.M,
)
SECTION = re.compile(r"^\\(sub)?section\{(.+?)\}\s*\n(?:\s*%[^\n]*\n)*\s*\\label\{([^}]+)\}", re.M)


def _expand(path: Path) -> str:
    """The file's text with each listed \\input spliced in at its place, so sections come in document order
    (r18: a subsection input at the end of section A used to be listed after section B)."""
    text = path.read_text()

    def sub(m):
        name = m.group(1) or m.group(2)
        f = PAPER / (name if name.endswith(".tex") else name + ".tex")
        if f.name == OUT.name or not f.exists():
            return ""
        return "\n" + f.read_text() + "\n"

    return INPUT.sub(sub, text)


def sections():
    for m in SECTION.finditer(_expand(PAPER / "sections" / "appendix.tex")):
        sub, title, label = m.group(1), m.group(2), m.group(3)
        if sub and label not in SUPPORTS:
            continue
        yield bool(sub), SHORT.get(label, title), label


def main():
    lines = [
        "% Generated by paper/tools/appendix_toc.py; edit GROUPS and SUPPORTS there, not this file.",
        "% DRAFT (Dec 14 r13): contents page turned into a map: each line names the main-text claim it supports.",
        "\\noindent{\\large\\bfseries Appendix contents}\\par\\medskip",
        "{\\small\\setlength{\\parindent}{0pt}",
        "Each line gives the appendix, its page and, in italics, the main-text section or claim it supports. "
        # DRAFT v26 (Dec 20): round 3: the appendix-only word in titles glossed at its first use (defined in App. A).
        "In titles, \\emph{coherence} is the main text's order within proofs (Section~\\ref{sec:switches}); "
        "Appendix~\\ref{app:data-flow} defines this and the other words used only in the appendix.\\par",
    ]
    for sub, title, label in sections():
        if label in GROUPS:
            lines.append(f"\\smallskip\\textbf{{{GROUPS[label]}}}\\par")
        indent, box = ("2em", "3.2em") if sub else ("1em", "2.2em")
        what = SUPPORTS.get(label)
        what = f"\\hfill{{\\footnotesize\\itshape {what}}}" if what else ""
        # r18: hanging indent, so a line that wraps starts under the title, not at the margin
        hang = "3.2em" if not sub else "5.2em"
        lines.append(f"\\hangindent={hang}\\hangafter=1\\hspace*{{{indent}}}\\makebox[{box}][l]{{\\ref{{{label}}}}}"
                     f"{title}{what}\\quad\\pageref{{{label}}}\\par")
    lines.append("}")
    lines.append("\\clearpage")
    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT} ({len(lines) - 5} lines)")


if __name__ == "__main__":
    main()
