"""Correctness: does the workbook put the four bids on the same scope?

Truth comes from tests/fixtures/planted-facts.json, written from the synthetic
scope sheet and bids before the reference workbook existed. Nothing here
trusts the workbook's own claims about what it read, and nothing depends on
its layout or on which tool wrote it; see common.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rewardkit as rk  # noqa: E402
from rewardkit import criterion  # noqa: E402

from common import (  # noqa: E402
    amounts_in,
    cell_included,
    cell_is_gap,
    fixture,
    flagged,
    lines,
    money,
    plug_carried,
    row_lines,
    span,
    total_accepted,
    views,
)


@criterion(description="workbook exists at output/bid-tab.xlsx with a sheet that compares the four bidders")
def comparison_exists(workspace: Path) -> bool:
    return bool(views(workspace))


@criterion(description="share of the nine scope sheet lines that have their own line in the comparison")
def every_scope_item_listed(workspace: Path) -> float:
    rows = fixture()["rows"]
    return sum(1 for key in rows if row_lines(workspace, key)) / len(rows)


@criterion(description="share of the planted gaps shown as excluded, not mentioned, unclear, or plugged")
def gaps_identified(workspace: Path) -> float:
    gaps = fixture()["gaps"]
    return sum(1 for gap in gaps if cell_is_gap(workspace, gap)) / len(gaps)


@criterion(description="share of included scope lines that are not shown as a gap")
def included_lines_not_marked_as_gaps(workspace: Path) -> float:
    facts = fixture()
    gaps = {(g["bidder"], g["row"]) for g in facts["gaps"]}
    cells = [(b, r) for b in facts["bidders"] for r in facts["rows"] if (b, r) not in gaps]
    return sum(1 for b, r in cells if cell_included(workspace, b, r)) / len(cells)


@criterion(description="share of bidders whose stated base bid appears on a base bid or total line")
def base_bids_stated(workspace: Path) -> float:
    bidders = fixture()["bidders"]
    found = set()
    for view, i in lines(workspace, r"base|bid (?:amount|total|price)|total|lump|quote|as.?bid|price"):
        for bidder, spec in bidders.items():
            if money([spec["base"]]) & amounts_in(span(view, i, bidder)):
                found.add(bidder)
    return len(found) / len(bidders)


@criterion(description="the estimator's $55,000 is carried for fire-rated glazing against both bids that leave it out")
def estimator_plug_carried(workspace: Path) -> float:
    bidders = fixture()["estimator_plug"]["bidders"]
    return sum(1 for b in bidders if plug_carried(workspace, b)) / len(bidders)


@criterion(description="share of bidders whose leveled total is one of the accepted figures")
def leveled_totals(workspace: Path) -> float:
    bidders = fixture()["bidders"]
    return sum(1 for b in bidders if total_accepted(workspace, b)) / len(bidders)


@criterion(description="share of the planted review items flagged against the right bidder")
def review_items_flagged(workspace: Path) -> float:
    flags = fixture()["flags"]
    return sum(1 for spec in flags.values() if flagged(workspace, spec)) / len(flags)


rk.comparison_exists(weight=1.0)
rk.every_scope_item_listed(weight=2.0)
rk.gaps_identified(weight=3.0)
rk.included_lines_not_marked_as_gaps(weight=2.0)
rk.base_bids_stated(weight=1.0)
rk.estimator_plug_carried(weight=1.0)
rk.leveled_totals(weight=3.0)
rk.review_items_flagged(weight=3.0)
