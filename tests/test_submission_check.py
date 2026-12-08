"""scripts/submission_check.py on small made-up papers (no TeX, no poppler needed)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("submission_check", ROOT / "scripts" / "submission_check.py")
sc = importlib.util.module_from_spec(_spec)
sys.modules["submission_check"] = sc
_spec.loader.exec_module(sc)

MAIN = r"""\documentclass{article}
\usepackage{graphicx}
\usepackage{icml2027}
\input{macros}
\begin{document}
\twocolumn[
  \icmltitle{Area Moves}
  \begin{icmlauthorlist}
    \icmlauthor{Ada Lovelace}{ind}
  \end{icmlauthorlist}
  \icmlcorrespondingauthor{Ada Lovelace}{ada@example.org}
]
\begin{abstract}
\input{sections/abstract}
\end{abstract}
\input{sections/body}
\input{sections/statements}
\bibliography{refs}
\end{document}
"""

MACROS = r"""\newcommand{\todo}[1]{\textcolor{red}{[TODO: #1]}}
\newcommand{\resRate}{--}
"""

ABSTRACT = r"""% a comment line that is not a paragraph break
A proof is a sequence of steps. We ask whether proofs move between areas,
e.g.\ from analysis to algebra. Two judges label steps and reach
\resRate\% accuracy. Adjacent steps switch at 0.78 [0.75, 0.81] of the
shuffle rate (Section~\ref{sec:x}). A label-free model does not recover
the areas.
"""

BODY = r"""\section{Introduction}
Proofs stay in one area \citep{a}.
\begin{figure}[t]
  \includegraphics[width=\columnwidth]{figures/a.pdf}
\end{figure}
"""

STATEMENTS = r"""\section*{AI Use Statement}
We used tools.
\section*{Impact Statement}
None.
"""

BIB = r"""@article{a,
  title = {{Markov} State Models for {Lean} Proofs},
  author = {Doe, J.},
  year = {2020}
}
"""


def make_paper(tmp_path: Path, **override: str) -> Path:
    root = tmp_path / "repo"
    paper = root / "paper"
    (paper / "sections").mkdir(parents=True)
    files = {
        "main.tex": MAIN, "macros.tex": MACROS, "sections/abstract.tex": ABSTRACT,
        "sections/body.tex": BODY, "sections/statements.tex": STATEMENTS, "refs.bib": BIB,
        "icml2027.sty": "% style\n",
    }
    files.update({k.replace("__", "/"): v for k, v in override.items()})
    for name, text in files.items():
        if text is None:
            continue
        (paper / name).write_text(text)
    (root / "README.md").write_text("git clone https://github.com/alovelace/proof-areas\n")
    return paper


def levels(rep, check_prefix: str) -> list[str]:
    return [f.level for f in rep.items if f.check.startswith(check_prefix)]


def details(rep, check_prefix: str) -> list[str]:
    return [d for f in rep.items if f.check.startswith(check_prefix) for d in f.details]


@pytest.fixture(autouse=True)
def _no_env(monkeypatch):
    monkeypatch.delenv("ANON_STRINGS", raising=False)


def test_clean_paper_passes(tmp_path):
    rep = sc.run(make_paper(tmp_path), None)
    assert not rep.failed, rep.text()
    assert "WARN" not in levels(rep, ""), rep.text()
    assert levels(rep, "abstract") == ["PASS"]


def test_identity_strings_from_repo(tmp_path):
    paper = make_paper(tmp_path)
    ident = sc.identity_strings(paper.parent)
    assert ident["names"] == ["Ada Lovelace"]
    assert ident["users"] == ["alovelace"]
    assert ident["repos"] == ["proof-areas"]
    needles = sc.identity_needles(ident)
    assert "Lovelace" in needles and "Ada" not in needles   # short name parts are too common


def test_anon_strings_env_overrides(tmp_path, monkeypatch):
    paper = make_paper(tmp_path, **{"sections__body.tex": BODY + "Thanks to Grace Hopper.\n"})
    assert not sc.run(paper, None).failed
    monkeypatch.setenv("ANON_STRINGS", "Grace Hopper")
    rep = sc.run(paper, None)
    assert "FAIL" in levels(rep, "anonymity/text")


@pytest.mark.parametrize("opt", ["preprint", "accepted"])
def test_non_anonymous_style_fails(tmp_path, opt):
    paper = make_paper(tmp_path, **{"main.tex": MAIN.replace(r"\usepackage{icml2027}", rf"\usepackage[{opt}]{{icml2027}}")})
    rep = sc.run(paper, None)
    assert "FAIL" in levels(rep, "anonymity/style")


def test_commented_preprint_is_ignored(tmp_path):
    main = MAIN.replace(r"\usepackage{icml2027}", "\\usepackage{icml2027}\n% \\usepackage[preprint]{icml2027}")
    assert levels(sc.run(make_paper(tmp_path, **{"main.tex": main}), None), "anonymity/style")[0] == "PASS"


def test_missing_style_file_fails(tmp_path):
    paper = make_paper(tmp_path, **{"icml2027.sty": None})
    assert "FAIL" in levels(sc.run(paper, None), "anonymity/style")


def test_author_name_in_printed_text_fails_but_not_in_author_block_or_comments(tmp_path):
    body = BODY + "% Lovelace: rewrite this\nCode at github.com/alovelace/proof-areas.\n"
    rep = sc.run(make_paper(tmp_path, **{"sections__body.tex": body}), None)
    hits = details(rep, "anonymity/text")
    assert any("sections/body.tex:7" in h and "alovelace" in h for h in hits), hits
    assert not any("main.tex" in h for h in hits), hits            # \icmlauthor is hidden when anonymous
    assert any("sections/body.tex:6" in d for d in details(rep, "anonymity/comments"))


def test_named_build_only_block_is_skipped(tmp_path):
    main = MAIN.replace(r"\usepackage{icml2027}",
                        "\\ifanonymous\n\\usepackage{icml2027}\n\\else\n% named-build-only: begin\n"
                        "\\usepackage[preprint]{icml2027}\nCode at github.com/alovelace/proof-areas.\n"
                        "% named-build-only: end\n\\fi")
    rep = sc.run(make_paper(tmp_path, **{"main.tex": main}), None)
    assert levels(rep, "anonymity/style")[0] == "PASS"
    assert not any("alovelace" in h for h in details(rep, "anonymity/text"))


def test_email_and_local_path_fail(tmp_path):
    body = BODY + "Write to someone@uni.edu or see /Users/ada/data.\n"
    hits = details(sc.run(make_paper(tmp_path, **{"sections__body.tex": body}), None), "anonymity/text")
    assert any("someone@uni.edu" in h for h in hits)
    assert any("/Users/ada" in h for h in hits)


def test_todos_listed_with_file_and_line(tmp_path):
    body = BODY + "Text \\todo{fill the number}.\n% \\todo{commented out}\n"
    rep = sc.run(make_paper(tmp_path, **{"sections__body.tex": body}), None)
    assert levels(rep, "todo") == ["FAIL"]
    d = details(rep, "todo")
    assert len(d) == 1 and d[0].startswith("paper/sections/body.tex:6"), d


def test_todo_defined_silent_is_warn(tmp_path):
    body = BODY + "Text \\todo{fill the number}.\n"
    macros = MACROS.replace(r"\newcommand{\todo}[1]{\textcolor{red}{[TODO: #1]}}", r"\newcommand{\todo}[1]{}")
    rep = sc.run(make_paper(tmp_path, **{"sections__body.tex": body, "macros.tex": macros}), None)
    assert levels(rep, "todo") == ["WARN"]


def test_acknowledgements_fail(tmp_path):
    st = STATEMENTS + "\\section*{Acknowledgements}\nThanks.\n"
    assert "FAIL" in levels(sc.run(make_paper(tmp_path, **{"sections__statements.tex": st}), None), "acknowledgements")


def test_missing_impact_statement_fails(tmp_path):
    st = "\\section*{AI Use Statement}\nWe used tools.\n"
    rep = sc.run(make_paper(tmp_path, **{"sections__statements.tex": st}), None)
    msgs = [f.message for f in rep.items if f.check == "statements" and f.level == "FAIL"]
    assert msgs and "Impact Statement" in msgs[0]


def test_statement_after_bibliography_warns(tmp_path):
    main = MAIN.replace("\\input{sections/statements}\n\\bibliography{refs}", "\\bibliography{refs}\n\\input{sections/statements}")
    rep = sc.run(make_paper(tmp_path, **{"main.tex": main}), None)
    assert levels(rep, "statements") == ["WARN", "WARN"]


def test_abstract_too_short_fails(tmp_path):
    rep = sc.run(make_paper(tmp_path, **{"sections__abstract.tex": "One sentence. Two sentences here.\n"}), None)
    assert levels(rep, "abstract") == ["FAIL"]


def test_abstract_two_paragraphs_warns(tmp_path):
    rep = sc.run(make_paper(tmp_path, **{"sections__abstract.tex": ABSTRACT.replace("e.g.", "\n\ne.g.")}), None)
    assert "WARN" in levels(rep, "abstract")


@pytest.mark.parametrize("text,n", [
    ("A is 0.5 of B. It rises, e.g. to 0.7. Done.", 3),
    ("We test it (Smith et al. 2020). Then we stop.", 2),
    ("Rates are 0.78 [0.75, 0.81]. Proofs vary.", 2),
    ("It ends with a parenthesis (0 points).", 1),
])
def test_count_sentences(text, n):
    assert sc.count_sentences(text) == n


def test_figure_width_warns(tmp_path):
    body = BODY + "\\includegraphics[width=0.6\\textwidth]{figures/b.pdf}\n\\maybefigure{c}{0.5\\columnwidth}\n"
    rep = sc.run(make_paper(tmp_path, **{"sections__body.tex": body}), None)
    assert levels(rep, "figure widths") == ["WARN"]
    assert len(details(rep, "figure widths")) == 2


def test_bib_unprotected_capitals_warn(tmp_path):
    bib = BIB.replace("{{Markov} State Models for {Lean} Proofs}",
                      "{Hidden Markov models: Lean proofs and Mathlib with PCCA}")
    rep = sc.run(make_paper(tmp_path, **{"refs.bib": bib}), None)
    words = " ".join(details(rep, "bib"))
    assert levels(rep, "bib") == ["WARN"]
    assert "'Markov'" in words and "'Mathlib'" in words and "'PCCA'" in words
    assert "'Lean'" not in words        # first word after ": " keeps its capital


def test_unprotected_words_skips_braced_groups():
    assert "Lean" not in sc.unprotected_words("Proving in {Lean} and {{Coq}}")
    assert sc.unprotected_words("{{Everything Braced}}") == []


def test_body_length_from_pages():
    page = "000\n001\nIntroduction text\n" + "body line\n" * 50
    pages = [page] * 8 + ["more body\n" * 10 + "Impact Statement\n" + "x\n" * 10, "References\n"]
    est, pageno, heading = sc.body_length(pages)
    assert pageno == 9 and heading == "Impact Statement"
    assert 8.6 < est < 8.9     # 100 of 136 characters come before the heading


def _fake_pdf(monkeypatch, pages, fonts="", info="Author:          Anonymous Authors\n"):
    monkeypatch.setattr(sc, "pdf_pages", lambda pdf: pages)

    def fake_run(cmd):
        return {"pdffonts": fonts, "pdfinfo": info}.get(cmd[0], "")
    monkeypatch.setattr(sc, "_run", fake_run)


FONTS_HEAD = ("name                                 type              encoding         emb sub uni object ID\n"
              "------------------------------------ ----------------- ---------------- --- --- --- ---------\n")


def test_pdf_checks(tmp_path, monkeypatch):
    paper = make_paper(tmp_path)
    pdf = paper / "main.pdf"
    pdf.write_bytes(b"%PDF-1.5\n")
    body = "Anonymous Authors\nUnder review by the International Conference on Machine Learning\n" + "text\n" * 40
    pages = [body] * 9 + ["end\n" * 20 + "AI Use Statement\nx\nImpact Statement\ny\nReferences\n"]
    fonts = FONTS_HEAD + ("ABCDEF+NimbusRomNo9L-Regu            Type 1            Custom           yes yes yes     40  0\n"
                          "DejaVuSans                           Type 3            Custom           yes no  no      51  0\n")
    _fake_pdf(monkeypatch, pages, fonts)
    rep = sc.run(paper, pdf)
    assert levels(rep, "page limit") == ["FAIL"]       # statements start on page 10
    assert "FAIL" in levels(rep, "fonts")
    assert details(rep, "fonts") == ["DejaVuSans"]


def test_pdf_identity_todo_and_metadata(tmp_path, monkeypatch):
    paper = make_paper(tmp_path)
    pdf = paper / "main.pdf"
    pdf.write_bytes(b"%PDF-1.5\n")
    pages = ["Ada Lovelace\nIntro [TODO: fill this] and synthetic preview, not a result\n" + "t\n" * 30,
             "AI Use Statement\nImpact Statement\n"]
    _fake_pdf(monkeypatch, pages, FONTS_HEAD, info="Author:          Ada Lovelace\n")
    rep = sc.run(paper, pdf)
    assert "FAIL" in levels(rep, "pdf/metadata")
    assert any("Lovelace" in d for d in details(rep, "pdf/anonymity"))
    assert any("TODO" in d for d in details(rep, "pdf/leftovers"))
    assert any("synthetic preview" in d for d in details(rep, "pdf/leftovers"))
    assert levels(rep, "page limit") == ["PASS"]


def test_cli_exit_codes_and_markdown(tmp_path, capsys):
    paper = make_paper(tmp_path)
    assert sc.main([str(paper)]) == 0
    bad = make_paper(tmp_path / "b", **{"sections__body.tex": BODY + "\\todo{x}\n"})
    assert sc.main([str(bad), "--format", "md"]) == 1
    out = capsys.readouterr().out
    assert "## Submission check" in out and "**FAIL** **todo**" in out


def test_print_identity(tmp_path, capsys):
    paper = make_paper(tmp_path)
    assert sc.main([str(paper), "--print-identity"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert "names\tAda Lovelace" in out and "users\talovelace" in out


def test_previews_in_use_fail(tmp_path):
    paper = make_paper(tmp_path, **{"sections__body.tex": BODY + "\\maybefigure{area_flow}{3.25in}\n"})
    (paper / "figures" / "preview").mkdir(parents=True)
    (paper / "figures" / "preview" / "area_flow.pdf").write_bytes(b"x")
    rep = sc.run(paper, None)
    assert levels(rep, "placeholders") == ["FAIL"]
    (paper / "figures" / "area_flow.pdf").write_bytes(b"x")
    assert levels(sc.run(paper, None), "placeholders") == ["WARN"]


def test_unused_preview_does_not_fail(tmp_path):
    paper = make_paper(tmp_path)
    (paper / "figures" / "preview").mkdir(parents=True)
    (paper / "figures" / "preview" / "three_judges.pdf").write_bytes(b"x")
    assert levels(sc.run(paper, None), "placeholders") == ["WARN"]
