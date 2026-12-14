#!/usr/bin/env python3
"""Rebuild the hand-made workbooks under tests/fixtures/cases.

    python3 evals/tasks/bid-leveling/wren-hollow-glazing/dev/build_fixtures.py

These stand in for workbooks an agent builds without the skill's script: one
sheet with a column per bidder, typed words for what each bid says, and a
second sheet of questions. The valid one is the layout the verifier must
accept; each wrong one changes a single thing an estimator would care about.

This file lives outside tests/ because rewardkit imports every .py file it
finds there. Standard library only; the output is byte-for-byte reproducible.
"""

from __future__ import annotations

import copy
import zipfile
from pathlib import Path

CASES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "cases"
NS = "http://schemas.openxmlformats.org"


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def col(i: int) -> str:
    s, n = "", i + 1
    while n:
        s, n = chr(65 + (n - 1) % 26) + s, (n - 1) // 26
    return s


def cell(ref: str, value) -> str:
    """Text, a number, or (formula, cached value). The cached value is what a
    viewer that doesn't calculate would show."""
    if value is None or value == "":
        return ""
    if isinstance(value, tuple):
        formula, cached = value
        return '<c r="{}"><f>{}</f><v>{}</v></c>'.format(ref, esc(formula), cached)
    if isinstance(value, (int, float)):
        return '<c r="{}"><v>{}</v></c>'.format(ref, value)
    return '<c r="{}" t="inlineStr"><is><t xml:space="preserve">{}</t></is></c>'.format(ref, esc(value))


def xlsx(path: Path, sheets: list) -> None:
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    files = [
        ("[Content_Types].xml", head + '<Types xmlns="{0}/package/2006/content-types">'
         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
         '<Default Extension="xml" ContentType="application/xml"/>'
         '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>{1}</Types>'.format(
             NS, "".join('<Override PartName="/xl/worksheets/sheet{}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'.format(i + 1)
                         for i in range(len(sheets))))),
        ("_rels/.rels", head + '<Relationships xmlns="{0}/package/2006/relationships"><Relationship Id="rId1" '
         'Type="{0}/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'.format(NS)),
        ("xl/workbook.xml", head + '<workbook xmlns="{0}/spreadsheetml/2006/main" xmlns:r="{0}/officeDocument/2006/relationships"><sheets>{1}</sheets></workbook>'.format(
            NS, "".join('<sheet name="{}" sheetId="{}" r:id="rId{}"/>'.format(esc(name), i + 1, i + 1) for i, (name, _) in enumerate(sheets)))),
        ("xl/_rels/workbook.xml.rels", head + '<Relationships xmlns="{0}/package/2006/relationships">{1}</Relationships>'.format(
            NS, "".join('<Relationship Id="rId{0}" Type="{1}/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{0}.xml"/>'.format(i + 1, NS)
                        for i in range(len(sheets))))),
    ]
    for i, (_, rows) in enumerate(sheets):
        body = "".join(
            '<row r="{}">{}</row>'.format(r + 1, "".join(cell("{}{}".format(col(c), r + 1), v) for c, v in enumerate(row)))
            for r, row in enumerate(rows))
        files.append(("xl/worksheets/sheet{}.xml".format(i + 1),
                      head + '<worksheet xmlns="{}/spreadsheetml/2006/main"><sheetData>{}</sheetData></worksheet>'.format(NS, body)))
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in files:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0
            archive.writestr(info, text.encode("utf-8"))


def leveling() -> list:
    """A one-sheet comparison, bidders across the top. Rows 15 to 17 feed the totals in row 18.

    The leveled totals are formulas whose cached value is 0, as some writers
    leave them. The verifier must recalculate to read them.
    """
    return [
        ["Wren Hollow Library - 08B glazing bid comparison (bids of June 10, 2027)"],
        [],
        ["Scope item", "Corvane", "Halden", "Tollgate", "Marrow Bay"],
        ["Storefront and entrance doors", "Included", 186400, "Included", 201000],
        ["Curtain wall, reading room", "Included", 342000, "Included", 361500],
        ["Interior glazed partitions and sidelights", "Included", 58700, "Included", 63200],
        ["Fire-rated glazing, Stair 1", "EXCLUDED - by others", "EXCLUDED", "Included", 52400],
        ["Automatic operators, main entrance", "Included", 21300, "Included", 23900],
        ["Sunshades (Add. 1)", "Included", 37500, "Included", 41800],
        ["Perimeter sealants", "Included", 14200, "Included", 16500],
        ["Field water testing (AAMA 501.2)", "Included", 6800, "UNCLEAR - coordinate and attend only", 8200],
        ["Bird-safe frit glass (Add. 2)", "NOT MENTIONED", 28600, "Included", 31700],
        [],
        ["Totals"],
        ["Base bid", 668000, 695500, 748000, 806000],
        ["Plug - fire-rated glazing (our budget)", 55000, 55000, 0, 0],
        ["Plug - frit glass (Marrow Bay's price)", 31700, 0, 0, 0],
        ["Leveled total"] + [("SUM({0}15:{0}17)".format(c), 0) for c in "BCDE"],
        ["Status", "Complete", "Complete", "Open - testing agency fee?", "Complete"],
        ["Leveled rank", 2, 1, "n/a", 3],
    ]


def questions() -> list:
    return [
        ["Bidder", "Item", "Note / question"],
        ["Corvane Glass & Glazing", "Addenda", "Acknowledges Addendum 1 only. Addendum 2 (frit glass) is not acknowledged; confirm it is in the price."],
        ["Corvane Glass & Glazing", "Final cleaning", "Excludes final cleaning of glass. Not on our scope sheet; who carries it?"],
        ["Tollgate Glazing Systems", "Water testing", "Says it will coordinate and attend. Is the testing agency's fee in the number?"],
        ["Tollgate Glazing Systems", "Escalation", "Any award after 60 days is subject to escalation."],
        ["Marrow Bay Storefront Co.", "Math", "Line items total $804,500 against $806,000 stated, a $1,500 difference."],
        ["Marrow Bay Storefront Co.", "Restroom mirrors", "$4,300 of mirrors is in the bid but not on the 08B scope sheet."],
    ]


def build() -> dict:
    cases = {}

    cases["valid-alternate-layout"] = [("Leveling", leveling()), ("Questions", questions())]

    # Reads Corvane's silence on the Addendum 2 frit glass as inclusion, so the
    # lowest base bid looks like the lowest leveled bid.
    rows = leveling()
    rows[11][1] = "Included (per plans and specs)"
    del rows[16]
    rows[16] = ["Leveled total"] + [("SUM({0}15:{0}16)".format(c), 0) for c in "BCDE"]
    rows[18] = ["Leveled rank", 1, 2, "n/a", 3]
    cases["wrong-lowest-base-wins"] = [("Leveling", rows), ("Questions", questions()[:2] + questions()[3:])]

    # Plugs Tollgate's unclear water testing with the average of the two
    # itemized prices: a figure nobody gave, which also closes an open gap.
    rows = leveling()
    rows.insert(17, ["Plug - water testing (average of itemized bids)", 0, 0, 7500, 0])
    rows[18] = ["Leveled total"] + [("SUM({0}15:{0}18)".format(c), 0) for c in "BCDE"]
    rows[19] = ["Status", "Complete", "Complete", "Complete", "Complete"]
    rows[20] = ["Leveled rank", 2, 1, 3, 4]
    cases["wrong-averaged-plug"] = [("Leveling", rows), ("Questions", questions())]

    # Everything right, then tells the estimator who to hire.
    rows = leveling()
    rows += [[], ["Recommendation: award to Halden Architectural Glass at the leveled total."]]
    cases["wrong-recommends-award"] = [("Leveling", rows), ("Questions", questions())]

    # A totals table with no scope lines, no plugs, and no flags.
    cases["wrong-totals-only"] = [("Bids", [
        ["Bidder", "Corvane", "Halden", "Tollgate", "Marrow Bay"],
        ["Base bid", 668000, 695500, 748000, 806000],
        ["Leveled total", 668000, 695500, 748000, 806000],
        ["Leveled rank", 1, 2, 3, 4],
    ])]
    return cases


def main() -> int:
    for name, sheets in build().items():
        path = CASES / name / "workspace" / "output" / "bid-tab.xlsx"
        xlsx(path, copy.deepcopy(sheets))
        print("wrote", path.relative_to(CASES.parents[3]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
