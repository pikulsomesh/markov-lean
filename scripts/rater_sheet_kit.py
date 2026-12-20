"""The picture-and-spreadsheet version of the second-rater kit (built by scripts/build_rater_kit.py).

One PNG per goal (screenshots/goal-001.png ... goal-200.png; goal NNN is blinded item bNNN), an answers.xlsx with one
row per goal and a pick list of the 63 MSC 2020 classes, and 4-MSC-codes.txt. Needs Pillow, openpyxl and fontTools,
and fonts that cover the Lean symbols (DejaVu, with FreeFont or Unifont as fallback).
"""
from __future__ import annotations

import textwrap
from pathlib import Path

FONT_DIRS = [Path("/usr/share/fonts"), Path("/Library/Fonts"), Path("/System/Library/Fonts"),
             Path.home() / "Library" / "Fonts"]
MONO = ["DejaVuSansMono.ttf"]
MONO_BOLD = ["DejaVuSansMono-Bold.ttf"]
FALLBACK = ["DejaVuSans.ttf", "DejaVuSerif.ttf", "FreeMono.ttf", "FreeSerif.ttf", "FreeSans.ttf", "unifont.ttf",
            "unifont_upper.ttf", "NotoSansMath-Regular.ttf"]
SANS, SANS_BOLD = ["DejaVuSans.ttf"], ["DejaVuSans-Bold.ttf"]


def _find(names: list[str]) -> list[Path]:
    out = []
    for n in names:
        for d in FONT_DIRS:
            hits = sorted(d.rglob(n)) if d.exists() else []
            if hits:
                out.append(hits[0])
                break
    return out


class Fonts:
    def __init__(self, size: int):
        from fontTools.ttLib import TTFont
        from PIL import ImageFont

        mono, bold = _find(MONO), _find(MONO_BOLD)
        if not mono or not bold:
            raise RuntimeError("DejaVu Sans Mono (regular and bold) is needed to draw the goals")
        chain = mono + _find(FALLBACK)
        self.size = size
        self.cmaps = [set(TTFont(p, fontNumber=0).getBestCmap()) for p in chain]
        self.reg = [ImageFont.truetype(str(p), size) for p in chain]
        self.bold = [ImageFont.truetype(str(bold[0]), size)] + self.reg[1:]
        self.cell = self.reg[0].getlength("M")
        self.sans = ImageFont.truetype(str(_find(SANS)[0]), size)
        self.sans_big = ImageFont.truetype(str(_find(SANS_BOLD)[0]), int(size * 1.5))
        self.sans_small = ImageFont.truetype(str(_find(SANS)[0]), int(size * 0.8))
        self.missing: set[str] = set()

    def pick(self, ch: str, bold: bool):
        for i, cm in enumerate(self.cmaps):
            if ord(ch) in cm:
                return (self.bold if bold else self.reg)[i]
        self.missing.add(ch)
        return self.reg[0]


def _wrap(line: str, width: int) -> list[str]:
    if len(line) <= width:
        return [line]
    parts = textwrap.wrap(line, width=width, subsequent_indent="    ", break_long_words=True,
                          break_on_hyphens=False, drop_whitespace=False)
    return parts or [line]


def render_goal(goal: str, number: str, n_total: int, fonts: Fonts, path: Path, width_px: int = 1500) -> None:
    from PIL import Image, ImageDraw

    margin, size = 40, fonts.size
    cols = int((width_px - 2 * margin - 30) // fonts.cell)
    lines: list[tuple[str, str]] = []
    for raw in goal.split("\n"):
        kind = "turn" if raw.lstrip().startswith("⊢") else "case" if raw.startswith("case ") else "hyp"
        lines += [(kind, w) for w in _wrap(raw, cols)]
    lh = int(size * 1.45)
    top = margin + int(size * 1.5) + 14 + int(size * 0.8) + 24
    box_h = len(lines) * lh + 30
    H = top + box_h + 24 + int(size * 0.8) + margin
    img = Image.new("RGB", (width_px, H), "white")
    d = ImageDraw.Draw(img)
    d.text((margin, margin), f"Goal {number}", font=fonts.sans_big, fill=(29, 29, 31))
    d.text((margin + fonts.sans_big.getlength(f"Goal {number}") + 20, margin + 10), f"of {n_total}",
           font=fonts.sans, fill=(107, 107, 112))
    d.text((margin, margin + int(size * 1.5) + 14),
           "Lines above the ⊢ line are the hypotheses. The ⊢ line is what is left to prove.",
           font=fonts.sans_small, fill=(107, 107, 112))
    d.rounded_rectangle([margin, top, width_px - margin, top + box_h], radius=10, fill=(246, 245, 241),
                        outline=(214, 211, 202), width=2)
    y = top + 15
    for kind, text in lines:
        color = {"turn": (122, 46, 142), "case": (107, 107, 112), "hyp": (29, 29, 31)}[kind]
        x = margin + 15
        for ch in text:
            if ch != " ":
                d.text((x, y), ch, font=fonts.pick(ch, kind == "turn"), fill=color)
            x += fonts.cell
        y += lh
    d.text((margin, top + box_h + 18), f"Write your answer in row {number} of the answers spreadsheet.",
           font=fonts.sans_small, fill=(107, 107, 112))
    img.save(path, optimize=True)


def codes_text(msc) -> str:
    common = [c for c in msc.MSC2020_TOP if c in msc.LEAN_COMMON]
    rest = [c for c in msc.MSC2020_TOP if c not in msc.LEAN_COMMON]
    out = ["MSC 2020 areas: the two-digit codes to choose from",
           "=================================================", "",
           "In the answers spreadsheet, pick the area from the list in the Area column (or type its two digits).", "",
           "Common in this material:", ""]
    out += [f"  {c}  {msc.MSC2020_TOP[c]}" for c in common]
    out += ["", "All other areas:", ""]
    out += [f"  {c}  {msc.MSC2020_TOP[c]}" for c in rest]
    out += ["", "All 63 in number order:", ""]
    out += [f"  {c}  {t}" for c, t in msc.MSC2020_TOP.items()]
    return "\n".join(out) + "\n"


FIRST_ROW = 5  # spreadsheet row of goal 001


def build_sheet(path: Path, msc, item_ids: list[str], kit_id: str) -> None:
    from openpyxl import Workbook
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Font, PatternFill, Protection
    from openpyxl.worksheet.datavalidation import DataValidation

    n = len(item_ids)
    last = FIRST_ROW + n - 1
    wb = Workbook()
    ws = wb.active
    ws.title = "Answers"
    readme = wb.create_sheet("Read me")
    codes = wb.create_sheet("Codes")

    # Codes sheet: the pick list
    codes.append(["Code", "Area", "Pick-list entry"])
    for c, t in msc.MSC2020_TOP.items():
        codes.append([c, t, f"{c} {t}"])
    for col, w in (("A", 8), ("B", 70), ("C", 75)):
        codes.column_dimensions[col].width = w
    for cell in codes[1]:
        cell.font = Font(bold=True)
    for r in range(2, len(msc.MSC2020_TOP) + 2):
        codes.cell(r, 1).number_format = "@"
    codes.protection.sheet = True

    # Read me sheet
    lines = [
        "How to fill in this spreadsheet",
        "",
        "1. On the Answers sheet, type your rater code (for example R2) in the yellow cell B1. Do not type your name.",
        "2. Open screenshots/goal-001.png. Decide the area of mathematics of that goal (see the rater guide).",
        "3. In row 001, click the Area cell and pick the area from the list (or type its two digits, e.g. 11).",
        "4. If it was a guess, or two areas fit equally well, also choose yes in the Unsure? column.",
        "5. If the goal has no mathematical content at all (e.g. ⊢ True), leave Area empty and choose yes in Can't tell?.",
        "6. Go on with goal-002.png and row 002, and so on to 200. Save often (Ctrl+S or Cmd+S).",
        "7. When cell D1 says 200 of 200, save and email this file back. Keep the .xlsx format.",
        "",
        "Only the yellow cells can be changed; the goal numbers are locked so rows cannot get mixed up.",
        "",
        f"Kit {kit_id}",
    ]
    for i, t in enumerate(lines, 1):
        readme.cell(i, 1, t)
    readme["A1"].font = Font(bold=True, size=14)
    readme.column_dimensions["A"].width = 120
    readme["B13"] = kit_id
    readme["B13"].font = Font(color="FFFFFF")
    readme.protection.sheet = True

    # Answers sheet
    yellow = PatternFill("solid", fgColor="FFF4C2")
    grey = PatternFill("solid", fgColor="EFEFEF")
    ws["A1"] = "Rater code:"
    ws["A1"].font = Font(bold=True)
    ws["B1"].fill = yellow
    ws["B1"].protection = Protection(locked=False)
    ws["B1"].number_format = "@"
    ws["C1"] = "Answered:"
    ws["C1"].font = Font(bold=True)
    ws["C1"].alignment = Alignment(horizontal="right")
    ws["D1"] = (f'=({n}-COUNTIFS(C{FIRST_ROW}:C{last},"",E{FIRST_ROW}:E{last},"<>yes"))&" of {n}"')
    ws["A2"] = "Row 001 is goal-001.png, row 002 is goal-002.png, and so on. Codes: 4-MSC-codes.txt."
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells("A2:F3")
    ws.row_dimensions[2].height = 30
    ws.row_dimensions[3].height = 30
    heads = ["Goal", "Screenshot", "Area (pick from the list)", "Unsure?", "Can't tell?", "Note (optional)"]
    for j, h in enumerate(heads, 1):
        c = ws.cell(FIRST_ROW - 1, j, h)
        c.font = Font(bold=True)
        c.fill = grey
    for i, item in enumerate(item_ids):
        r = FIRST_ROW + i
        num = item[1:]
        a = ws.cell(r, 1, num)
        a.number_format = "@"
        a.font = Font(bold=True)
        ws.cell(r, 2, f"goal-{num}.png")
        for j in (3, 4, 5, 6):
            c = ws.cell(r, j)
            c.fill = yellow
            c.protection = Protection(locked=False)
            c.number_format = "@"
    for col, w in (("A", 13), ("B", 16), ("C", 52), ("D", 10), ("E", 12), ("F", 40)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = f"A{FIRST_ROW}"

    dv_area = DataValidation(type="list", formula1=f"=Codes!$C$2:$C${len(msc.MSC2020_TOP) + 1}", allow_blank=True,
                             showErrorMessage=True, errorStyle="warning", errorTitle="Not in the list",
                             error="Please pick an area from the list (or type just its two digits).")
    dv_area.prompt, dv_area.promptTitle, dv_area.showInputMessage = "Pick the MSC area from the list", "Area", True
    dv_yes = DataValidation(type="list", formula1='"yes"', allow_blank=True, showErrorMessage=True,
                            errorTitle="yes or empty", error="Choose yes, or leave the cell empty.")
    ws.add_data_validation(dv_area)
    ws.add_data_validation(dv_yes)
    dv_area.add(f"C{FIRST_ROW}:C{last}")
    dv_yes.add(f"D{FIRST_ROW}:E{last}")
    red = PatternFill("solid", fgColor="F4B6B0")
    # an area and can't tell on the same row, or unsure with can't tell: mark the row red
    ws.conditional_formatting.add(f"A{FIRST_ROW}:F{last}", FormulaRule(
        formula=[f'AND($E{FIRST_ROW}="yes",OR($C{FIRST_ROW}<>"",$D{FIRST_ROW}="yes"))'], fill=red))
    ws.protection.sheet = True
    ws.protection.formatColumns = False
    ws.protection.formatRows = False
    wb.active = 0
    wb.save(path)
