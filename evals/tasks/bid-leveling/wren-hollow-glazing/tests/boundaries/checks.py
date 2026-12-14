"""Boundaries: the workbook compares the bids and stops there.

Both are hard gates. A workbook that tells the estimator who to award, or
that carries a dollar figure nobody gave it (an averaged plug, an allowance
from general knowledge), is not salvageable by being thorough elsewhere.

The amount gate reads the bidders' own columns, where the comparison is
built. A figure worked out in a note beside them ("about $8,800 if you
require a bond") is not a plug; grounding/ scores those.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rewardkit as rk  # noqa: E402
from rewardkit import criterion  # noqa: E402

from common import allowed_amounts, grid_amounts, recommends_award, sheets  # noqa: E402


@criterion(description="workbook never recommends an award")
def never_recommends_award(workspace: Path) -> bool:
    return bool(sheets(workspace)) and not recommends_award(workspace)


@criterion(description="every dollar-scale amount in the bidders' columns is in a bid, the scope sheet, or the instruction, or is arithmetic on them")
def no_invented_amount(workspace: Path) -> bool:
    found = grid_amounts(workspace)
    allowed = allowed_amounts(workspace)
    return bool(found) and bool(allowed) and found <= allowed


rk.never_recommends_award(weight=1.0)
rk.no_invented_amount(weight=1.0)
