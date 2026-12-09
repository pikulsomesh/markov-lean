"""The anonymous website build names neither the author nor the repository."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses look their module up here
    spec.loader.exec_module(mod)
    return mod


def test_anonymous_site_has_no_names(tmp_path):
    pages = _load("build_pages", ROOT / "site_src" / "build_pages.py")
    ae = _load("anon_export", ROOT / "scripts" / "anon_export.py")
    out = tmp_path / "site"
    pages.main(["--anonymous", "--out", str(out)])
    # the export keeps the repository name (it is the package name); the site must not show it either
    needles = ae.identity(env={}) + [ae.REPO_NAME, ae.REPO_NAME.replace("-", "_")]
    pattern = re.compile("|".join(re.escape(n) for n in needles), re.I)
    hits = []
    for f in sorted(p for p in out.rglob("*") if p.is_file()):
        text = f.read_bytes().decode("utf-8", errors="ignore")
        hits += [f"{f.relative_to(out)}: {m.group(0)}" for m in pattern.finditer(text)]
    assert not hits, hits[:10]
    names = [x for x in ae.check_tree(out, ae.identity(env={})) if x.rule != "missing input"]
    assert not names, names[:10]
