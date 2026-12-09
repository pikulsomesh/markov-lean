"""Build the static paper website into docs/ from site_src/ (no server, no build step at view time).

    python site_src/build_pages.py            # writes docs/*.html, docs/cases/*.html, docs/assets/
    python site_src/build_pages.py --anonymous --out /tmp/site-anon   # double-blind copy, data included

Pages are HTML fragments in site_src/pages/ with a first-line comment giving their title and nav key;
case pages come from site_src/cases.yaml and one template. Data comes from docs/data/ (build_data.py).
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "docs"
NAV = [("home", "index.html", "Home"), ("method", "method.html", "Method"), ("results", "results.html", "Results"),
       ("cases", "cases/index.html", "Case studies"), ("explore", "explore.html", "Explore"),
       ("suggest", "suggest.html", "Try it"),
       ("questions", "questions.html", "Questions")]
# The anonymous copy uses the neutral result-folder names of the anonymous code export
# (scripts/anon_export.py, RENAMES and NEUTRAL_TEXT); written in parts so that export leaves them alone.
_ROUND = "rev" + "iew"
ANON_DATA_TEXT = [(re.compile(r"\b%s([23])\b" % _ROUND), r"checks\1"),
                  (re.compile(r"\b([Tt])he %s's\b" % _ROUND), r"\1he original")]


def neutral_data(folder: Path) -> None:
    """Rewrite the copied data files of the anonymous build with ``ANON_DATA_TEXT``."""
    for f in sorted(folder.rglob("*.json")):
        text = f.read_text()
        new = text
        for rx, repl in ANON_DATA_TEXT:
            new = rx.sub(repl, new)
        if new != text:
            f.write_text(new)


def layout(cfg, body: str, title: str, nav: str, depth: int, description: str, script: str = "") -> str:
    base = "../" * depth
    cur = ' aria-current="page"'
    links = "".join(f'<a href="{base}{href}"{cur if key == nav else ""}>{label}</a>' for key, href, label in NAV)
    anon = cfg.get("anonymous")
    paper = (f'<a href="{html.escape(cfg["pdf"])}">Paper (PDF)</a>' if cfg.get("pdf")
             else '<span>Paper PDF: link coming with the preprint</span>')
    code = (f'<a href="{cfg["anon_repo"]}">Anonymized code</a>' if anon and cfg.get("anon_repo") else
            "" if anon else f'<a href="{cfg["repo"]}">Code and data on GitHub</a>')
    who = "Anonymous authors" if anon else html.escape(cfg["author"])
    full = title if nav == "home" else f"{title} · {cfg['short']}"
    return f"""<!doctype html>
<html lang="en" data-base="{base}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">{'<meta name="robots" content="noindex, nofollow">' if anon else ""}
<title>{html.escape(full)}</title>
<meta name="description" content="{html.escape(description)}">
<meta property="og:title" content="{html.escape(cfg['title'])}">
<meta property="og:description" content="{html.escape(description)}">
<link rel="stylesheet" href="{base}assets/style.css">
<script src="{base}assets/d3.min.js" defer></script>
<script src="{base}assets/site.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site"><div class="in"><a class="brand" href="{base}index.html">Lean proofs <span>across areas</span></a>
<nav class="main" aria-label="Main">{links}</nav></div></header>
<main id="main">
{body}
</main>
<footer class="site"><div class="in">
<div>{who} · {html.escape(cfg['venue'])} · {paper}{' · ' + code if code else ''}</div>
<div>{html.escape(cfg['ai_use'])}</div>
<div>Lean proofs shown here come from public repositories under their own licenses; area labels are model judgements, not ground truth. Built from the repository's results by <code>site_src/</code>.</div>
</div></footer>
{script}
</body>
</html>
"""


def page_meta(text: str) -> tuple[dict, str]:
    m = re.match(r"\s*<!--(.*?)-->", text, re.S)
    meta = yaml.safe_load(m.group(1)) if m else {}
    body = text[m.end():] if m else text
    return meta, body


def variant(text: str, anon: bool, has_repo: bool = False) -> str:
    """Keep <!--anon-->...<!--/anon--> blocks in the anonymous build and <!--named-->...<!--/named--> in the named one."""
    drop, keep = ("named", "anon") if anon else ("anon", "named")
    if not (anon and has_repo):
        text = re.sub(r"<!--anonrepo-->.*?<!--/anonrepo-->", "", text, flags=re.S)
    text = text.replace("<!--anonrepo-->", "").replace("<!--/anonrepo-->", "")
    text = re.sub(rf"<!--{drop}-->.*?<!--/{drop}-->", "", text, flags=re.S)
    return text.replace(f"<!--{keep}-->", "").replace(f"<!--/{keep}-->", "")


def fill(text: str, cfg: dict) -> str:
    # inline page scripts run as modules: deferred, after d3 and site.js have loaded
    text = variant(text, bool(cfg.get("anonymous")), bool(cfg.get("anon_repo"))).replace("<script>", '<script type="module">')
    return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda m: str(cfg.get(m.group(1)) or ""), text)


IDENTIFYING = ("author", "repo", "url", "pdf", "arxiv")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--anonymous", action="store_true", help="drop the author, the repository and every link to them")
    ap.add_argument("--out", type=Path, default=OUT, help="output folder (default docs/)")
    a = ap.parse_args(argv)
    cfg = yaml.safe_load((HERE / "site.yaml").read_text())
    if a.anonymous:
        cfg["anonymous"] = True
    if cfg.get("anonymous"):
        for k in IDENTIFYING:
            cfg[k] = None
        cfg["venue"] = cfg.get("anon_venue") or "Under double-blind review"
        cfg["ai_use"] = cfg.get("anon_ai_use") or cfg["ai_use"]
    out_root = a.out
    if out_root != OUT and (OUT / "data").exists():
        shutil.copytree(OUT / "data", out_root / "data", dirs_exist_ok=True)
        if cfg.get("anonymous"):
            neutral_data(out_root / "data")
    (out_root / "assets").mkdir(parents=True, exist_ok=True)
    (out_root / "cases").mkdir(exist_ok=True)
    for f in (HERE / "assets").iterdir():
        shutil.copy2(f, out_root / "assets" / f.name)
    (out_root / ".nojekyll").write_text("")
    for p in sorted((HERE / "pages").glob("*.html")):
        meta, body = page_meta(p.read_text())
        out = out_root / meta.get("path", p.name)
        depth = meta.get("path", p.name).count("/")
        script = meta.get("script", "")
        if script:
            script = f'<script src="{"../" * depth}assets/{script}" defer></script>'
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(layout(cfg, fill(body, cfg), meta["title"], meta["nav"], depth, meta.get("description", cfg["title"]), script))
        print("[site]", out.relative_to(out_root))
    cases = yaml.safe_load((HERE / "cases.yaml").read_text())
    tpl = (HERE / "case_template.html").read_text()
    for c in cases:
        body = tpl
        for k, v in c.items():
            body = body.replace("{{" + k + "}}", v if isinstance(v, str) else json.dumps(v))
        body = fill(body, cfg)
        out = out_root / "cases" / f"{c['page']}.html"
        out.write_text(layout(cfg, body, c["name"], "cases", 1, c["description"],
                              '<script src="../assets/case.js" defer></script>'))
        print("[site]", out.relative_to(out_root))


if __name__ == "__main__":
    main()
