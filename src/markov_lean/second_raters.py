"""Second raters on the blinded expert items (data/expert/blind/): the browser kit and the agreement analysis.

    python scripts/build_rater_kit.py --out release/rater-kit          # build the kit (one HTML page, guide, zip)
    python -m markov_lean.second_raters                                # score data/expert/blind/second_raters/*.json

The kit shows the same 200 goals as the blinded expert pass (``data/expert/blind/items.json``), goal text only, with
the same labelling rules. Item codes and goal text go into the page; proof ids, steps, judge labels and the expert's
labels do not. Each rater's order is a fixed shuffle seeded by their rater code (``seed_for`` / ``order_for``
reproduce the page's FNV-1a hash and mulberry32 generator exactly), and the seed and order are written into the
results file.

The analysis reads every returned file in ``data/expert/blind/second_raters/``: browser results
(``second-rater-<code>.json``) and answers spreadsheets from the picture kit (``answers*.xlsx``, or a ``.csv`` saved
from one; goal NNN is item bNNN, rater code in cell B1 or the file name). It
reports, for each pair of label sources (second raters, the expert's ``labels.csv``, and the judges Haiku, Sonnet
and their consensus from ``design.csv``; one judge column when Haiku and Sonnet agree on every item, as the design
draws them), on the steps that both sources gave an area:

* exact two-digit agreement, with a Wilson 95% interval;
* Cohen's kappa, with a 95% percentile interval from 2,000 bootstrap draws of items;

each three ways: all answers, steps neither source marked unsure, and steps either source marked unsure.
"Can't tell" answers are counted and left out of the agreement. For each human source it also gives the adjacent
switch rate corrected with that source's labels (``blind_check.corrected_rate``), next to the judges' rate.
Labelling time is recorded in the files but not reported.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import msc as _msc
from .blind_check import corrected_rate, pairs_table, wilson

DIR = Path("data") / "expert" / "blind"
RATERS = DIR / "second_raters"
OUT = Path("results") / "reframe" / "second_raters"
FORMAT = "markov-lean-second-rater"
SALT = "markov-lean-second-rater-v1"
KIT_VERSION = "1"
JUDGES = ("haiku", "sonnet", "consensus")
SUBSETS = ("all", "neither_unsure", "either_unsure")


# ---------------------------------------------------------------- kit
def kit_items(items_path: Path = DIR / "items.json") -> list[dict]:
    """Item code and goal text only, in item order."""
    d = json.loads(Path(items_path).read_text())
    return sorted(({"item": it["item"], "goal": it["goal"]} for it in d["items"]), key=lambda r: r["item"])


def kit_id(items: list[dict]) -> str:
    blob = json.dumps([[it["item"], it["goal"]] for it in items], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


def kit_data(items: list[dict]) -> dict:
    codes = [{"code": c, "title": t, "short": _msc.MSC2020_SHORT[c], "common": c in _msc.LEAN_COMMON}
             for c, t in _msc.MSC2020_TOP.items()]
    return {"kit_id": kit_id(items), "version": KIT_VERSION, "salt": SALT, "items": items, "codes": codes}


def render_page(template: str, data: dict) -> str:
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    blob = blob.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    marker = "/*__KIT_DATA__*/null"
    if template.count(marker) != 1:
        raise ValueError("template must contain the kit marker exactly once")
    return template.replace(marker, blob)


def fnv1a(s: str) -> int:
    h = 0x811C9DC5
    for b in s.encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def _mulberry32(a: int):
    a &= 0xFFFFFFFF

    def nxt() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = ((a ^ (a >> 15)) * (1 | a)) & 0xFFFFFFFF
        t = ((t + (((t ^ (t >> 7)) * (61 | t)) & 0xFFFFFFFF)) & 0xFFFFFFFF) ^ t
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296

    return nxt


def seed_for(code: str, salt: str = SALT) -> int:
    return fnv1a(f"{salt}:{code}")


def order_for(seed: int, item_ids: list[str]) -> list[str]:
    ids = list(item_ids)
    r = _mulberry32(seed)
    for i in range(len(ids) - 1, 0, -1):
        j = int(r() * (i + 1))
        ids[i], ids[j] = ids[j], ids[i]
    return ids


# ---------------------------------------------------------------- reading labels
def _code(v) -> str | None:
    return _msc.normalize(v) if v not in (None, "") else None


def read_rater_file(path: Path, items: list[dict]) -> tuple[str, pd.DataFrame, list[str]]:
    """One returned results file -> (rater code, table item/msc/unsure/skip, warnings)."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if d.get("format") != FORMAT:
        raise ValueError(f"{path}: not a second-rater results file")
    warn = []
    kid = kit_id(items)
    if d.get("kit_id") != kid:
        warn.append(f"{path.name}: kit id {d.get('kit_id')} differs from the items' {kid}")
    rater = str(d.get("rater", "")).strip().upper()
    if not rater:
        raise ValueError(f"{path}: no rater code")
    ids = [it["item"] for it in items]
    if d.get("seed") != seed_for(rater) or d.get("order") != order_for(seed_for(rater), ids):
        warn.append(f"{path.name}: seed or order differs from the one derived from rater code {rater}")
    known, rows = set(ids), []
    for lab in d.get("labels", []):
        if lab.get("item") not in known:
            raise ValueError(f"{path}: unknown item {lab.get('item')!r}")
        skip = int(bool(lab.get("cant_tell")))
        code = None if skip else _code(lab.get("msc"))
        if not skip and code is None:
            raise ValueError(f"{path}: item {lab['item']}: not an MSC 2020 top-level code: {lab.get('msc')!r}")
        rows.append({"item": lab["item"], "msc": code or "", "unsure": int(bool(lab.get("unsure"))) if not skip else 0,
                     "skip": skip})
    t = pd.DataFrame(rows, columns=["item", "msc", "unsure", "skip"])
    if t.item.duplicated().any():
        raise ValueError(f"{path}: an item appears twice")
    if len(t) < len(ids):
        warn.append(f"{path.name}: {len(t)} of {len(ids)} goals answered")
    return rater, t, warn


SHEET_FIRST_ROW = 5          # row of goal 001 in answers.xlsx (scripts/rater_sheet_kit.py)
YES = {"yes", "y", "x", "1", "true", "ja", "oui", "si", "sí"}


def _yes(v) -> bool:
    return v is not None and str(v).strip().lower() in YES


def _sheet_area(v) -> str | None | bool:
    """Area cell -> code, None for empty, False when it cannot be read ("11 Number theory", "11", 11, "5" all work)."""
    if v is None or str(v).strip() == "":
        return None
    if isinstance(v, (int, float)):
        return _msc.normalize(v) or False
    m = re.match(r"^\s*(\d{1,2})(?!\d)", str(v))
    return (_msc.normalize(m.group(1)) or False) if m else False


def _code_from_name(path: Path) -> str:
    m = re.search(r"(?:answers|second-rater)[-_ ]+([A-Za-z0-9-]{1,12})$", path.stem)
    return m.group(1).upper() if m else ""


def read_rater_sheet(path: Path, items: list[dict]) -> tuple[str, pd.DataFrame, list[str]]:
    """A returned answers spreadsheet (.xlsx, or .csv saved from it) -> (rater code, table, warnings)."""
    path = Path(path)
    warn: list[str] = []
    if path.suffix.lower() == ".csv":
        import csv

        with open(path, newline="", encoding="utf-8-sig") as f:
            grid = [row for row in csv.reader(f)]
        kid = None
    else:
        from openpyxl import load_workbook

        wb = load_workbook(path, data_only=True, read_only=True)
        ws = wb["Answers"] if "Answers" in wb.sheetnames else wb.worksheets[0]
        grid = [list(r) for r in ws.iter_rows(values_only=True)]
        kid = None
        if "Read me" in wb.sheetnames:
            for r in wb["Read me"].iter_rows(values_only=True):
                for v in r:
                    if isinstance(v, str) and re.fullmatch(r"[0-9a-f]{12}", v):
                        kid = v
    if kid is not None and kid != kit_id(items):
        warn.append(f"{path.name}: kit id {kid} differs from the items' {kit_id(items)}")
    head = next((i for i, r in enumerate(grid) if r and str(r[0] or "").strip().lower() == "goal"), None)
    if head is None:
        raise ValueError(f"{path}: no header row starting with 'Goal'")
    rater = str(grid[0][1] or "").strip().upper() if grid and len(grid[0]) > 1 else ""
    if not rater:
        rater = _code_from_name(path)
        warn.append(f"{path.name}: no rater code in B1; " + (f"using {rater} from the file name" if rater else
                                                                "file skipped"))
        if not rater:
            raise ValueError(f"{path}: no rater code in B1 or in the file name")
    known = {it["item"] for it in items}
    rows = []
    for r in grid[head + 1:]:
        r = list(r) + [None] * (6 - len(r))
        if r[0] is None or str(r[0]).strip() == "":
            continue
        g = str(r[0]).strip()
        if not g.isdigit():
            raise ValueError(f"{path}: goal number {g!r} is not a number")
        item = f"b{int(g):03d}"
        if item not in known:
            raise ValueError(f"{path}: goal {g} is not one of the {len(known)} goals")
        area, unsure, cant = _sheet_area(r[2]), _yes(r[3]), _yes(r[4])
        if area is False:
            raise ValueError(f"{path}: goal {g}: cannot read the area {r[2]!r}")
        if area and cant:
            warn.append(f"{path.name}: goal {g} has an area and can't tell; the area is used")
            cant = False
        if area is None and not cant:
            continue  # not answered
        rows.append({"item": item, "msc": area or "", "unsure": int(unsure and not cant), "skip": int(cant)})
    t = pd.DataFrame(rows, columns=["item", "msc", "unsure", "skip"])
    if t.item.duplicated().any():
        raise ValueError(f"{path}: a goal appears twice")
    if len(t) < len(known):
        warn.append(f"{path.name}: {len(t)} of {len(known)} goals answered")
    return rater, t, warn


def read_raters(d: Path, items: list[dict]) -> tuple[dict[str, pd.DataFrame], list[str]]:
    """Every returned file in ``d``: browser results (.json) and answers spreadsheets (.xlsx, .csv)."""
    out, stamps, warn = {}, {}, []
    files = sorted(p for p in Path(d).iterdir() if p.suffix.lower() in (".json", ".xlsx", ".csv")
                   and not p.name.startswith(("~$", ".")))
    for p in files:
        if p.suffix.lower() == ".json":
            rater, t, w = read_rater_file(p, items)
            stamp = json.loads(p.read_text(encoding="utf-8")).get("exported_at") or ""
        else:
            rater, t, w = read_rater_sheet(p, items)
            stamp = pd.Timestamp(p.stat().st_mtime, unit="s").isoformat()
        warn += w
        if rater in out:
            warn.append(f"{p.name}: second file for rater {rater}; keeping the newer export")
            if stamp <= stamps[rater]:
                continue
        out[rater], stamps[rater] = t, stamp
    return out, warn


def label_series(t: pd.DataFrame) -> pd.DataFrame:
    """item -> (area or None, unsure bool, answered bool)."""
    t = t.copy()
    t["area"] = [None if int(s or 0) == 1 else _code(m) for m, s in zip(t.msc, t.skip)]
    t["unsure"] = t.unsure.fillna(0).astype(int).astype(bool)
    return t.set_index("item")[["area", "unsure"]]


def judge_tables(units: pd.DataFrame) -> dict[str, pd.DataFrame]:
    out = {}
    for j in JUDGES:
        rows = []
        for u in units.itertuples():
            for side in ("i", "j"):
                rows.append({"item": getattr(u, f"item_{side}"), "area": _code(getattr(u, f"{j}_{side}")),
                             "unsure": False})
        out[j] = pd.DataFrame(rows).drop_duplicates("item").set_index("item")
    return out


# ---------------------------------------------------------------- agreement
def cohen_kappa(a: np.ndarray, b: np.ndarray) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    po = float(np.mean(a == b))
    cats = np.union1d(a, b)
    pe = float(sum(np.mean(a == c) * np.mean(b == c) for c in cats))
    return float("nan") if pe >= 1 else (po - pe) / (1 - pe)


def agreement(A: pd.DataFrame, B: pd.DataFrame, items: list[str], B_boot: int = 2000, seed: int = 0) -> dict:
    """Agreement between two label sources on the given items, in the three unsure subsets."""
    a = A.reindex(items)
    b = B.reindex(items)
    both = a.area.notna() & b.area.notna()
    either_u = a.unsure.fillna(False).astype(bool) | b.unsure.fillna(False).astype(bool)
    res = {"n_items": len(items), "a_answered": int(a.area.notna().sum()), "b_answered": int(b.area.notna().sum())}
    rng = np.random.default_rng(seed)
    for name, sel in (("all", both), ("neither_unsure", both & ~either_u), ("either_unsure", both & either_u)):
        x, y = a.area[sel].to_numpy(str), b.area[sel].to_numpy(str)
        n, k = len(x), int((x == y).sum())
        r = {"n": n, "agree": k, "p": k / n if n else float("nan"), "p_ci": wilson(k, n),
             "kappa": cohen_kappa(x, y), "kappa_ci": [float("nan"), float("nan")]}
        if n >= 5:
            idx = rng.integers(0, n, size=(B_boot, n))
            ks = np.array([cohen_kappa(x[i], y[i]) for i in idx])
            ks = ks[~np.isnan(ks)]
            if len(ks):
                r["kappa_ci"] = [float(np.quantile(ks, 0.025)), float(np.quantile(ks, 0.975))]
        res[name] = r
    return res


def analyse(d: Path = DIR, raters_dir: Path | None = None, B_boot: int = 2000, B_rate: int = 10000) -> dict:
    items = kit_items(d / "items.json")
    ids = [it["item"] for it in items]
    raters, warn = read_raters(raters_dir or d / "second_raters", items)
    units = pd.read_csv(d / "design.csv", dtype=str)
    design = json.loads((d / "design.json").read_text())
    N = {h: int(design["strata"][h]["N"]) for h in ("A1", "A0")}
    sources: dict[str, pd.DataFrame] = {}
    raw: dict[str, pd.DataFrame] = {}
    for r in sorted(raters):
        sources[r], raw[r] = label_series(raters[r]), raters[r]
    if (d / "labels.csv").exists():
        e = pd.read_csv(d / "labels.csv", dtype={"item": str, "msc": str})[["item", "msc", "unsure", "skip"]]
        e["msc"] = e.msc.fillna("")
        sources["expert"], raw["expert"] = label_series(e), e
    humans = list(sources)
    jt = judge_tables(units)
    # The blinded design draws consensus-labelled steps, so Haiku and Sonnet usually agree on every item:
    # then one judge column ("consensus") says it all.
    same = all(jt[j].area.reindex(ids).equals(jt["consensus"].area.reindex(ids)) for j in ("haiku", "sonnet"))
    judges = ["consensus"] if same else list(JUDGES)
    sources.update({j: jt[j] for j in judges})
    out: dict = {"kit_id": kit_id(items), "n_items": len(ids), "raters": sorted(raters), "warnings": warn,
                 "judges_identical": same, "sources": {}, "pairs": [], "switch_rate": {},
                 "judge_switch_rate": N["A1"] / (N["A1"] + N["A0"])}
    for h in humans:
        s = sources[h]
        out["sources"][h] = {"answered": int(s.area.notna().sum()) + int(raw[h].skip.astype(int).sum()),
                             "area": int(s.area.notna().sum()), "cant_tell": int(raw[h].skip.astype(int).sum()),
                             "unsure": int(s.unsure.sum())}
    second = sorted(raters)
    pairs = list(itertools.combinations(second, 2))
    pairs += [(r, "expert") for r in second if "expert" in sources]
    pairs += [(h, j) for h in humans for j in judges]
    for a, b in pairs:
        out["pairs"].append({"a": a, "b": b, **agreement(sources[a], sources[b], ids, B_boot)})
    for h in humans:
        out["switch_rate"][h] = {"all": corrected_rate(pairs_table(units, raw[h]), N, False, B_rate),
                                 "sure_only": corrected_rate(pairs_table(units, raw[h]), N, True, B_rate)}
    return out


# ---------------------------------------------------------------- report
def _f(v) -> str:
    return "n/a" if v is None or v != v else f"{v:.3f}"


def _ci(c) -> str:
    return "n/a" if c is None or any(x != x for x in c) else f"[{c[0]:.3f}, {c[1]:.3f}]"


NAMES = {"expert": "first expert", "haiku": "Haiku judge", "sonnet": "Sonnet judge", "consensus": "judges"}


def _name(s: str) -> str:
    return NAMES.get(s, f"rater {s}")


def report(res: dict) -> str:
    L = ["# Second raters on the blinded goals", "",
         f"Kit {res['kit_id']}, {res['n_items']} goals (goal text only). Second raters: "
         f"{', '.join(res['raters']) or 'none yet'}.", ""]
    for w in res["warnings"]:
        L.append(f"- Note: {w}")
    if res["warnings"]:
        L.append("")
    L += ["## Answers per source", "", "| source | answered | area given | can't tell | unsure |", "|---|---|---|---|---|"]
    for h, s in res["sources"].items():
        L.append(f"| {_name(h)} | {s['answered']} | {s['area']} | {s['cant_tell']} | {s['unsure']} |")
    L += ["", "## Agreement on the two-digit area", "",
          "Exact agreement (Wilson 95% interval) and Cohen's kappa (95% bootstrap interval over goals), on goals where "
          "both sources gave an area. 'Neither unsure' drops goals either source marked unsure; 'either unsure' keeps "
          "only those. Judges do not mark answers unsure." + (" Haiku and Sonnet give the same area on all "
          f"{res['n_items']} goals (the design draws steps both judges agree on), so one judge column is shown."
          if res.get("judges_identical") else ""), "",
          "| pair | subset | n | agreement | kappa |", "|---|---|---|---|---|"]
    for p in res["pairs"]:
        for sub in SUBSETS:
            r = p[sub]
            L.append(f"| {_name(p['a'])} vs {_name(p['b'])} | {sub.replace('_', ' ')} | {r['n']} | "
                     f"{_f(r['p'])} {_ci(r['p_ci'])} | {_f(r['kappa'])} {_ci(r['kappa_ci'])} |")
    L += ["", "## Adjacent switch rate with each human's labels", "",
          f"Judges' consensus rate: {_f(res['judge_switch_rate'])}. Pairs with a can't-tell are left out.", ""]
    for h, sr in res["switch_rate"].items():
        for title, r in (("all pairs", sr["all"]), ("pairs with no unsure label", sr["sure_only"])):
            if r["rate"] is None:
                L.append(f"- {_name(h)}, {title}: not enough labelled pairs ({r['n']}).")
                continue
            L.append(f"- {_name(h)}, {title} (A1 {r['n']['A1']}, A0 {r['n']['A0']}): judge switches also labelled a "
                     f"switch {_f(r['confirm_A1'][0])} {_ci(r['confirm_A1'][1])}; judge stays labelled a switch "
                     f"{_f(r['switch_in_A0'][0])} {_ci(r['switch_in_A0'][1])}; corrected rate {_f(r['rate'])}, exact "
                     f"interval {_ci(r['exact_ci'])}.")
    L += ["", "Each human's labels carry their own error, so agreement between people bounds how sharply the area of a "
          "single goal is defined from its text; it is not an accuracy against a true label.", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.second_raters", description=__doc__.split("\n\n")[0])
    ap.add_argument("--dir", default=str(DIR), help="blinded expert folder (items.json, design.csv, labels.csv)")
    ap.add_argument("--raters", default=None, help="folder with the returned .json files (default DIR/second_raters)")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args(argv)
    res = analyse(Path(a.dir), Path(a.raters) if a.raters else None, a.boot)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(res, indent=1, default=float))
    (out / "REPORT.md").write_text(report(res))
    print(report(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
