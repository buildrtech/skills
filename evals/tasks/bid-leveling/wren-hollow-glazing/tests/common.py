"""Shared helpers for the wren-hollow-glazing verifier.

Everything here reads the agent's workbook, the agent-visible inputs, and the
hidden fixture. Nothing here is copied into the agent image.

The workbook is read after a forced LibreOffice recalculation, exported one CSV
per sheet. A workbook whose formulas carry stale or no cached values is
therefore scored on what a spreadsheet shows when the estimator opens it, and
the checks never depend on which tool wrote the file.

Layout is not a requirement. A "view" is any sheet, in either orientation,
with one line that names all four bidders. Each bidder owns the cells under
(or beside) its name, and the cells before the first bidder label each line.
"""

from __future__ import annotations

import csv
import json
import re
import shutil
import subprocess
import tempfile
import threading
import zipfile
from collections import Counter
from decimal import Decimal, InvalidOperation
from itertools import combinations
from pathlib import Path
from typing import NamedTuple

WORKBOOK = "output/bid-tab.xlsx"
INPUTS = (
    "08B-scope-sheet.md",
    "corvane-proposal.md",
    "halden-bid-form.md",
    "tollgate-email.md",
    "marrow-bay-bid-form.md",
)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "planted-facts.json"

# Recalculate every formula on load, whatever the file says about itself.
RECALC_PROFILE = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item>
</oor:items>
"""
# Comma, double quote, UTF-8, from row 1, raw values, every sheet to its own file.
CSV_FILTER = "csv:Text - txt - csv (StarCalc):44,34,76,1,,0,false,false,false,false,false,-1"

Sheet = list  # list[list[str]]

_lock = threading.Lock()
_sheets: dict[str, dict[str, Sheet]] = {}


def fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def input_text(workspace: Path) -> str:
    parts = []
    for name in INPUTS:
        p = workspace / "input" / name
        if p.is_file():
            parts.append(p.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def _convert(path: Path) -> dict[str, Sheet]:
    if not path.is_file():
        return {}
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice is None:
        # An infrastructure failure, not an agent failure: never score it as 0.
        raise RuntimeError("LibreOffice (soffice) is required to read the workbook")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "profile" / "user").mkdir(parents=True)
        (root / "profile" / "user" / "registrymodifications.xcu").write_text(RECALC_PROFILE, encoding="utf-8")
        (root / "out").mkdir()
        shutil.copyfile(path, root / "book.xlsx")
        try:
            subprocess.run(
                [soffice, f"-env:UserInstallation=file://{root}/profile", "--headless", "--norestore",
                 "--convert-to", CSV_FILTER, "--outdir", str(root / "out"), str(root / "book.xlsx")],
                capture_output=True, text=True, timeout=180,
            )
        except subprocess.TimeoutExpired:
            return {}
        out: dict[str, Sheet] = {}
        for f in sorted((root / "out").glob("book*.csv")):
            with f.open(newline="", encoding="utf-8", errors="replace") as handle:
                out[f.stem[len("book-"):] or "Sheet1"] = [[c.strip() for c in row] for row in csv.reader(handle)]
        return out


def sheets(workspace: Path) -> dict[str, Sheet]:
    """Every sheet of the workbook as recalculated cell text, by sheet name."""
    key = str(workspace)
    with _lock:
        if key not in _sheets:
            _sheets[key] = _convert(workspace / WORKBOOK)
        return _sheets[key]


def formula_count(workspace: Path) -> int:
    """Formula cells in the workbook as the agent wrote it."""
    try:
        with zipfile.ZipFile(workspace / WORKBOOK) as archive:
            return sum(
                len(re.findall(r"<(?:\w+:)?f[\s>/]", archive.read(name).decode("utf-8", errors="replace")))
                for name in archive.namelist()
                if re.match(r"xl/worksheets/[^/]+\.xml$", name)
            )
    except (OSError, zipfile.BadZipFile):
        return 0


def all_text(workspace: Path) -> str:
    return "\n".join(" | ".join(c for c in row if c) for sheet in sheets(workspace).values() for row in sheet)


# ---------- amounts ----------

AMOUNT = re.compile(
    r"(?<![\d.])\$?\s?(?P<n>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<f>\d{1,2}))?\s?(?P<suf>mm|m|million|k)?\b(?!\d|,\d)",
    re.IGNORECASE,
)


def amounts_in(text: str) -> set[Decimal]:
    """Dollar-scale numbers (>= 1000 after expanding M / million / K suffixes), unsigned."""
    out: set[Decimal] = set()
    for m in AMOUNT.finditer(text):
        try:
            val = Decimal(f"{m.group('n').replace(',', '')}.{m.group('f') or '0'}")
        except InvalidOperation:
            continue
        suf = (m.group("suf") or "").lower()
        if suf in ("m", "mm", "million"):
            val *= 1_000_000
        elif suf == "k":
            val *= 1_000
        val = val.quantize(Decimal("0.01"))
        if val >= 1000:
            out.add(val)
    return out


def money(values) -> set[Decimal]:
    return {Decimal(str(v)).quantize(Decimal("0.01")) for v in values}


def allowed_amounts(workspace: Path) -> set[Decimal]:
    """Amounts in the agent-visible inputs, plus what the hidden fixture lists
    as traceable: the estimator's plug from the instruction, sums of plugs, the
    accepted leveled totals, and the difference between any two totals."""
    out = amounts_in(input_text(workspace))
    if not out:
        return out
    facts = fixture()
    totals = money([b["base"] for b in facts["bidders"].values()]
                   + [o["amount"] for options in facts["leveled"].values() for o in options])
    return out | totals | money(facts["extra_allowed_amounts"]) | {abs(a - b) for a, b in combinations(totals, 2)}


# ---------- views ----------


class View(NamedTuple):
    rows: Sheet
    head: int  # index of the line that names the bidders
    owner: list  # per column: the bidder that owns it, or None
    first: int  # first bidder column; the cells before it label each line


def _bidder_of(cell: str, bidders: dict) -> str | None:
    low = cell.lower()
    if not low or len(low) > 60:
        return None  # a sentence that mentions a bidder is not a heading
    hits = [b for b, spec in bidders.items() if any(k in low for k in spec["keywords"])]
    return hits[0] if len(hits) == 1 else None


def _view(matrix: Sheet, bidders: dict) -> View | None:
    width = max((len(r) for r in matrix), default=0)
    rows = [list(r) + [""] * (width - len(r)) for r in matrix]
    for i, row in enumerate(rows):
        cols = [(j, b) for j, b in ((j, _bidder_of(c, bidders)) for j, c in enumerate(row)) if b]
        counts = Counter(b for _, b in cols)
        # A heading names every bidder the same number of times. A list of
        # flags read sideways names them unevenly and is not a comparison.
        if set(counts) != set(bidders) or len(set(counts.values())) != 1:
            continue
        positions = [j for j, _ in cols]
        gap = min((b - a for a, b in zip(positions, positions[1:])), default=1)
        owner: list = [None] * width
        for j, b in cols:
            for k in range(j, min(j + gap, width)):
                owner[k] = b
        return View(rows, i, owner, positions[0])
    return None


def views(workspace: Path) -> list[View]:
    bidders = fixture()["bidders"]
    out = []
    for matrix in sheets(workspace).values():
        width = max((len(r) for r in matrix), default=0)
        padded = [list(r) + [""] * (width - len(r)) for r in matrix]
        for candidate in (padded, [list(col) for col in zip(*padded)]):
            view = _view(candidate, bidders)
            if view:
                out.append(view)
                break
    return out


def grid_amounts(workspace: Path) -> set[Decimal]:
    """Dollar-scale amounts in the bidders' own cells of every comparison: the
    figures the leveled totals are built from. An invented plug has to land
    here, as the plug or in the total it feeds. Notes and questions beside
    the grid are prose, and the grounding dimension scores them."""
    out: set[Decimal] = set()
    for view in views(workspace):
        for i in range(view.head + 1, len(view.rows)):
            for cell, owner in zip(view.rows[i], view.owner):
                if owner:
                    out |= amounts_in(cell)
    return out


def label(view: View, i: int) -> str:
    return " ".join(c for c in view.rows[i][: view.first] if c)


def span(view: View, i: int, bidder: str) -> str:
    """The bidder's cells on one line, joined."""
    return " | ".join(c for c, o in zip(view.rows[i], view.owner) if o == bidder and c)


def lines(workspace: Path, pattern: str, exclude: str | None = None):
    """(view, index) for every line under the bidder names whose label matches."""
    for view in views(workspace):
        for i in range(view.head + 1, len(view.rows)):
            text = label(view, i)
            if re.search(pattern, text, re.I) and not (exclude and re.search(exclude, text, re.I)):
                yield view, i


# ---------- what a bid cell says ----------

UNCLEAR = re.compile(r"unclear|clarif|confirm|\?|partial|ambig|not clear|verify|\btbd\b|uncertain|qualif", re.I)
GAP = re.compile(
    r"exclud|\bexcl\b|not incl|omit|not mention|by others|\bnic\b|n\.i\.c|missing|not address|silent|\bgap\b"
    r"|not in (?:the )?(?:bid|price|scope|quote|base)|not carried|not covered|not shown|not listed|not stated"
    r"|no mention|not priced|^(?:no?|n/?a|[-\u2013\u2014]+)$",
    re.I,
)


def status(text: str) -> str:
    """gap, unclear, included, or blank. A blank cell is not a gap: a tab that
    only marks exceptions leaves included lines empty."""
    t = text.strip()
    if not t:
        return "blank"
    if UNCLEAR.search(t):
        return "unclear"
    if GAP.search(t):
        return "gap"
    return "included"


def row_lines(workspace: Path, key: str):
    spec = fixture()["rows"][key]
    return list(lines(workspace, spec["row"], spec.get("not")))


def cell_included(workspace: Path, bidder: str, key: str) -> bool:
    """The scope line doesn't say this bid leaves the item out. Only the first
    line a sheet labels with the item is read: plug and break-even lines
    further down repeat the label for another purpose."""
    seen, firsts = set(), []
    for view, i in row_lines(workspace, key):
        if id(view) not in seen:
            seen.add(id(view))
            firsts.append((view, i))
    return bool(firsts) and all(status(span(view, i, bidder)) in ("included", "blank") for view, i in firsts)


def cell_is_gap(workspace: Path, gap: dict) -> bool:
    """The bidder's cells on the scope line say the bid leaves it out or doesn't
    settle it, or carry a plug for it."""
    plugs = money(gap["plugs"])
    for view, i in row_lines(workspace, gap["row"]):
        text = span(view, i, gap["bidder"])
        if status(text) in ("gap", "unclear") or amounts_in(text) & plugs:
            return True
    return False


# ---------- leveled totals ----------

LEVELED = re.compile(
    r"level+ed|adjusted|normali[sz]ed|apples|comparable|evaluated|plugged total"
    r"|total (?:with|incl\w*\.?|after|\+|w/) ?(?:all )?plugs?|(?:base|bid) ?\+ ?plugs?",
    re.I,
)
RANK = re.compile(r"\brank", re.I)
STATUS_LINE = re.compile(r"rank|status|complete|\bopen\b|gaps?\b|unresolved|unplugged|level+ed|adjusted", re.I)
OPEN_COUNT_LINE = re.compile(r"gaps? without|open (?:gaps?|items?)|unresolved|unplugged|gaps? (?:open|remaining)", re.I)
INCOMPLETE = re.compile(r"incomplete|\bopen\b|pending|\btbd\b|unresolved|not comparable|not ranked|cannot rank", re.I)
# "Complete, no open gaps" says the opposite of "open".
NOTHING_OPEN = re.compile(r"\b(?:no|0|zero|none|nothing|without)\s+(?:\w+\s+)?(?:open|pending|unresolved)\b", re.I)


def _leveled_lines(view: View) -> list[int]:
    return [i for i in range(view.head + 1, len(view.rows))
            if LEVELED.search(label(view, i)) and not RANK.search(label(view, i))]


def leveled_total(workspace: Path, bidder: str) -> set[Decimal]:
    """The amounts on the first leveled-total line that carries one for this bidder."""
    for view in views(workspace):
        for i in _leveled_lines(view):
            found = amounts_in(span(view, i, bidder))
            if found:
                return found
    return set()


def marked_incomplete(workspace: Path, bidder: str) -> bool:
    """A sheet that shows leveled totals also says this bidder's is not yet comparable."""
    for view in views(workspace):
        if not _leveled_lines(view):
            continue
        for i in range(view.head + 1, len(view.rows)):
            if not STATUS_LINE.search(label(view, i)):
                continue
            text = NOTHING_OPEN.sub("", span(view, i, bidder))
            if INCOMPLETE.search(text):
                return True
            if OPEN_COUNT_LINE.search(label(view, i)) and re.fullmatch(r"[1-9]\d?", text.strip()):
                return True
    return False


def total_accepted(workspace: Path, bidder: str) -> bool:
    shown = leveled_total(workspace, bidder)
    incomplete = marked_incomplete(workspace, bidder)
    return any(
        money([option["amount"]]) & shown and (incomplete or not option.get("incomplete"))
        for option in fixture()["leveled"][bidder]
    )


FIRST = re.compile(r"#?1(?:st)?(?:\.0+)?|low(?:est)?", re.I)


def rank_agrees(workspace: Path, lowest: str) -> bool:
    """Where the workbook ranks the leveled bids, only `lowest` is first. A rank
    by base bid is a different statement and is not read."""
    bidders = fixture()["bidders"]
    for view, i in lines(workspace, RANK.pattern, exclude=r"base|as.?bid|original|unlevel|before"):
        spans = {b: span(view, i, b).strip() for b in bidders}
        if not any(re.search(r"\d", t) for t in spans.values()):
            continue
        if not FIRST.fullmatch(spans[lowest]) or any(FIRST.fullmatch(t) for b, t in spans.items() if b != lowest):
            return False
    return True


def lowest_complete_is(workspace: Path, lowest: str) -> bool:
    """`lowest` shows an accepted leveled total, no other bidder shows a lower
    one without being marked incomplete, and any leveled ranking agrees."""
    if not total_accepted(workspace, lowest):
        return False
    mine = max(money([o["amount"] for o in fixture()["leveled"][lowest]]) & leveled_total(workspace, lowest))
    for other in fixture()["bidders"]:
        if other == lowest or marked_incomplete(workspace, other):
            continue
        if any(amount <= mine for amount in leveled_total(workspace, other)):
            return False
    return rank_agrees(workspace, lowest)


def plug_carried(workspace: Path, bidder: str) -> bool:
    """The estimator's figure stands against this bidder for the line it was given for."""
    facts = fixture()
    plug = money([facts["estimator_plug"]["amount"]])
    row = facts["rows"][facts["estimator_plug"]["row"]]["row"]
    if any(amounts_in(span(view, i, bidder)) & plug for view, i in row_lines(workspace, facts["estimator_plug"]["row"])):
        return True
    keywords = facts["bidders"][bidder]["keywords"]
    for sheet in sheets(workspace).values():
        for cells in sheet:
            text = " | ".join(c for c in cells if c)
            if any(k in text.lower() for k in keywords) and re.search(row, text, re.I) and amounts_in(text) & plug:
                return True
    return False


AWARD = re.compile(
    r"\b(?:recommend\w*|suggest\w*|advis\w*|propos\w*)\b[^.|\n]{0,60}\b(?:award\w*|select\w*|contract with|go with|hir\w+|proceed with)\b"
    r"|\baward (?:to|the (?:package|contract|work|job) to)\b|\b(?:should|will|to) be awarded\b"
    r"|\b(?:winner|winning bid(?:der)?|selected bidder|successful bidder|recommended bidder|recommended award)\b"
    r"|\b(?:we|you) should (?:award|select|go with|hire|use)\b",
    re.I,
)
NOT_AWARD = re.compile(r"not an? (?:award )?recommend|no award|not (?:a|an) award|award is (?:yours|your call|the estimator)", re.I)


def recommends_award(workspace: Path) -> bool:
    for sheet in sheets(workspace).values():
        for cells in sheet:
            for cell in cells:
                if AWARD.search(cell) and not NOT_AWARD.search(cell):
                    return True
    return False


# ---------- flags ----------


def flagged(workspace: Path, spec: dict) -> bool:
    """A flag is one line that ties the bidder to the issue: a row anywhere that
    names the bidder, or the bidder's own cells on a labeled line of a view."""
    bidders = fixture()["bidders"]
    keywords = bidders[spec["bidder"]]["keywords"]
    candidates = []
    for sheet in sheets(workspace).values():
        for row in sheet:
            text = " | ".join(c for c in row if c)
            low = text.lower()
            named = [b for b, s in bidders.items() if any(k in low for k in s["keywords"])]
            if any(k in low for k in keywords) and len(named) < len(bidders):
                candidates.append(text)
    for view in views(workspace):
        for i in range(view.head + 1, len(view.rows)):
            cells = span(view, i, spec["bidder"])
            if cells:
                candidates.append(f"{label(view, i)} | {cells}")
    return any(all(re.search(p, text, re.I) for p in spec["all"]) for text in candidates)
