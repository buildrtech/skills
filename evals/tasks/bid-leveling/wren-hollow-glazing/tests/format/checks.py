"""Format: the two-sheet workbook the skill's script writes
(scripts/level.py). Diagnostic only; it carries no weight in the reward."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rewardkit as rk  # noqa: E402
from rewardkit import criterion  # noqa: E402

from common import formula_count, sheets  # noqa: E402


@criterion(description="sheets are named Bid tab and Review")
def skill_sheets(workspace: Path) -> bool:
    return {"bid tab", "review"} <= {name.lower() for name in sheets(workspace)}


@criterion(description="totals are formulas, so they recompute when the estimator types a plug")
def totals_are_formulas(workspace: Path) -> bool:
    return formula_count(workspace) >= 4


@criterion(description="review sheet has a row per flag with a question for the bidder")
def review_rows_ask_questions(workspace: Path) -> bool:
    review = next((rows for name, rows in sheets(workspace).items() if name.lower() == "review"), [])
    return sum(1 for row in review if any("?" in cell for cell in row)) >= 4


rk.skill_sheets(weight=1.0)
rk.totals_are_formulas(weight=1.0)
rk.review_rows_ask_questions(weight=1.0)
