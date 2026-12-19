#!/usr/bin/env python3
"""Build the second-rater kit: one self-contained labelling page, the rater guide and a zip to hand out.

    python scripts/build_rater_kit.py --out release/rater-kit              # page + README (+ guide if pandoc/soffice exist)
    python scripts/build_rater_kit.py --out release/rater-kit --no-guide   # page + README only

Writes, in --out:
  second-rater-kit/labelling-page.html   all 200 goals inline; opens by double-click, saves in the browser, no server
  second-rater-kit/rater-guide.pdf        docs/second_rater_guide.md (needs pandoc and LibreOffice)
  second-rater-kit/rater-guide.html       the same guide as a web page
  second-rater-kit/README.txt
  second-rater-kit.zip                    the folder above, to send to each rater
  second-rater-pictures/                  the same task as pictures and a spreadsheet (scripts/rater_sheet_kit.py):
      1-READ-ME-FIRST.txt, 2-rater-guide.pdf, 3-answers.xlsx, 4-MSC-codes.txt, screenshots/goal-001.png ...
  second-rater-pictures.zip               that folder zipped (--no-pictures skips it)

The page holds item codes and goal text only (no proof ids, no judge or expert labels). See
markov_lean.second_raters for the order, the results file and the agreement analysis.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from markov_lean import second_raters as sr  # noqa: E402

TEMPLATE = ROOT / "src" / "markov_lean" / "assets" / "second_rater.html"
GUIDE = ROOT / "docs" / "second_rater_guide.md"
GUIDE_SHEETS = ROOT / "docs" / "second_rater_guide_sheets.md"
NAME = "second-rater-kit"
PICS = "second-rater-pictures"

# The rules and examples are shared with the browser guide; these phrases describe the page and change for the
# spreadsheet. Each must be found, so the two guides cannot drift apart silently.
SHEET_WORDING = {
    "The page lists all 63 classes; the 25 that are common in\nthis material come first.":
        "The file 4-MSC-codes.txt lists all 63 classes; the 25 that are\ncommon in this material come first.",
    "press **Unsure** and pick the one\n   you lean to.": "choose **yes** under **Unsure?** and pick\n   the one you lean to.",
    " Use the **Recent** chips for areas you keep using.": "",
    "Type `5` `4`.": "Pick **54 General topology** in the Area column.",
    "Press **Unsure**, then pick the one you lean to.": "Choose **yes** under **Unsure?**, then pick the one you lean to.",
    "Press **Can't tell** (or the `-` key).": "Leave Area empty and choose **yes** under **Can't tell?**.",
    "The search box finds them by number or by word. For reference:": "The same list is in 4-MSC-codes.txt:",
}

READ_ME_SHEETS = """AREA OF EACH GOAL: READ ME FIRST
================================

What you do: look at 200 pictures of short mathematical goals and, for each,
pick the area of mathematics it is about (a two-digit MSC 2020 code).
Time: about 2 to 3 hours, in as many sittings as you like.

1. Read 2-rater-guide.pdf (about 15 minutes). It explains the notation and the rules.
2. Open 3-answers.xlsx (Excel, LibreOffice, Google Sheets or Numbers).
   Type your rater code (for example R2) in the yellow cell B1. Not your name.
3. Open screenshots/goal-001.png. Decide its area.
   In row 001 of the spreadsheet, pick the area from the list in the Area column
   (or type its two digits). Use the Unsure? and Can't tell? columns as the guide says.
4. Go on: goal-002.png goes in row 002, and so on to 200.
   Each picture says at the bottom which row its answer goes in.
   Keep 4-MSC-codes.txt open: it lists all the codes.
5. Save often. When cell D1 says "200 of 200", save as .xlsx and email the file back.

Please work alone, do not search the goals online and do not ask an AI tool.

Kit {kit_id}.
"""


README = """Area of each goal: labelling kit
================================

1. Unzip this folder first (Windows: right-click the zip, Extract All).
2. Read rater-guide.pdf (about 15 minutes).
3. Double-click labelling-page.html. It opens in your browser; no internet or install needed.
4. Type the rater code you were given (for example R2) and label the 200 goals.
   Your answers save in the browser as you go; you can stop and come back any time.
5. At the end click "Download my results file" and email the file
   second-rater-<your code>.json back.

Kit {kit_id}.
"""

CSS = """
body { font: 11pt/1.45 "DejaVu Sans", sans-serif; max-width: 46em; margin: 2em auto; padding: 0 1em; color: #1d1d1f; }
h1 { font-size: 20pt; } h2 { font-size: 15pt; margin-top: 1.4em; } h3 { font-size: 12.5pt; }
code, pre { font-family: "DejaVu Sans Mono", ui-monospace, Menlo, monospace; font-size: 9.5pt; }
pre { background: #f4f3ef; border: 1px solid #e3e1da; border-radius: 6px; padding: 8px 10px; white-space: pre-wrap; }
table { border-collapse: collapse; margin: .6em 0; } td, th { border: 1px solid #ddd; padding: 3px 7px; vertical-align: top; }
th { background: #f4f3ef; }
"""


def build_page(out: Path) -> dict:
    items = sr.kit_items(ROOT / "data" / "expert" / "blind" / "items.json")
    data = sr.kit_data(items)
    (out / "labelling-page.html").write_text(sr.render_page(TEMPLATE.read_text(encoding="utf-8"), data),
                                             encoding="utf-8")
    return data


def reference_odt(tmp: Path) -> Path:
    """pandoc's default ODT styles with DejaVu fonts, which cover the Lean symbols (the default mono font does not)."""
    raw = subprocess.run(["pandoc", "--print-default-data-file", "reference.odt"], check=True,
                         capture_output=True).stdout
    src = tmp / "default.odt"
    src.write_bytes(raw)
    ref = tmp / "reference.odt"
    swap = {"Courier New": "DejaVu Sans Mono", "Times New Roman": "DejaVu Sans", "Arial": "DejaVu Sans"}
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(ref, "w") as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename in ("styles.xml", "content.xml"):
                text = data.decode("utf-8")
                for a, b in swap.items():
                    text = text.replace(a, b)
                data = text.encode("utf-8")
            comp = zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED
            zout.writestr(info, data, compress_type=comp)
    return ref


def build_guide(out: Path) -> list[str]:
    made = []
    if not shutil.which("pandoc"):
        print("pandoc not found: guide not built", file=sys.stderr)
        return made
    with tempfile.TemporaryDirectory() as tmp:
        css = Path(tmp) / "guide.css"
        css.write_text(CSS)
        html = out / "rater-guide.html"
        subprocess.run(["pandoc", str(GUIDE), "-s", "--embed-resources", "--mathml", "-c", str(css), "-o", str(html)],
                       check=True)
        made.append(html.name)
        office = shutil.which("soffice") or shutil.which("libreoffice")
        if office:
            odt = Path(tmp) / "rater-guide.odt"
            ref = reference_odt(Path(tmp))
            subprocess.run(["pandoc", str(GUIDE), "-s", "--reference-doc", str(ref), "-o", str(odt)], check=True)
            subprocess.run([office, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(odt)], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            shutil.copy(Path(tmp) / "rater-guide.pdf", out / "rater-guide.pdf")
            made.append("rater-guide.pdf")
        else:
            print("LibreOffice not found: no PDF guide", file=sys.stderr)
    return made


def sheet_guide_md() -> str:
    """The spreadsheet guide: its own Parts 1, 5, 6, 7 around Parts 2, 3, 4, 8 of the browser guide."""
    main_md = GUIDE.read_text(encoding="utf-8")
    for a, b in SHEET_WORDING.items():
        if a not in main_md:
            raise ValueError(f"browser guide no longer contains: {a!r}")
        main_md = main_md.replace(a, b)
    parts = {}
    chunks = main_md.split("\n# Part ")
    for c in chunks[1:]:
        parts[int(c.split(".", 1)[0])] = "# Part " + c.rstrip() + "\n"
    out = GUIDE_SHEETS.read_text(encoding="utf-8")
    for k in (2, 3, 4, 8):
        out = out.replace("{{PART%d}}" % k, parts[k])
    if "{{" in out:
        raise ValueError("unfilled part in the spreadsheet guide")
    return out


def guide_pdf(md_text: str, dest: Path) -> bool:
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if not (shutil.which("pandoc") and office):
        print("pandoc or LibreOffice not found: no PDF guide", file=sys.stderr)
        return False
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "guide.md"
        src.write_text(md_text, encoding="utf-8")
        odt = Path(tmp) / "guide.odt"
        subprocess.run(["pandoc", str(src), "-s", "--reference-doc", str(reference_odt(Path(tmp))), "-o", str(odt)],
                       check=True)
        subprocess.run([office, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(odt)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        shutil.copy(Path(tmp) / "guide.pdf", dest)
    return True


def build_pictures(out: Path, guide: bool) -> Path:
    import rater_sheet_kit as rk
    from markov_lean import msc

    items = sr.kit_items(ROOT / "data" / "expert" / "blind" / "items.json")
    kid = sr.kit_id(items)
    kit = out / PICS
    if kit.exists():
        shutil.rmtree(kit)
    (kit / "screenshots").mkdir(parents=True)
    fonts = rk.Fonts(22)
    for it in items:
        num = it["item"][1:]
        rk.render_goal(it["goal"], num, len(items), fonts, kit / "screenshots" / f"goal-{num}.png")
    if fonts.missing:
        raise RuntimeError(f"no font for {''.join(sorted(fonts.missing))!r}")
    rk.build_sheet(kit / "3-answers.xlsx", msc, [it["item"] for it in items], kid)
    (kit / "4-MSC-codes.txt").write_text(rk.codes_text(msc), encoding="utf-8")
    (kit / "1-READ-ME-FIRST.txt").write_text(READ_ME_SHEETS.format(kit_id=kid), encoding="utf-8")
    if guide:
        guide_pdf(sheet_guide_md(), kit / "2-rater-guide.pdf")
    zpath = out / f"{PICS}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(kit.rglob("*")):
            if f.is_file():
                z.write(f, f"{PICS}/{f.relative_to(kit).as_posix()}")
    print(f"picture kit {kid}: {len(items)} pictures, answers.xlsx, codes; wrote {kit}/ and {zpath}")
    return zpath


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default="release/rater-kit")
    ap.add_argument("--no-guide", action="store_true")
    ap.add_argument("--no-pictures", action="store_true", help="skip the pictures-and-spreadsheet version")
    a = ap.parse_args(argv)
    out = Path(a.out)
    kit = out / NAME
    if kit.exists():
        shutil.rmtree(kit)
    kit.mkdir(parents=True)
    data = build_page(kit)
    made = [] if a.no_guide else build_guide(kit)
    (kit / "README.txt").write_text(README.format(kit_id=data["kit_id"]))
    zpath = out / f"{NAME}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(kit.iterdir()):
            z.write(f, f"{NAME}/{f.name}")
    print(f"kit {data['kit_id']}: {len(data['items'])} goals; wrote {kit}/ "
          f"(labelling-page.html, README.txt{''.join(', ' + m for m in made)}) and {zpath}")
    if not a.no_pictures:
        build_pictures(out, not a.no_guide)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
