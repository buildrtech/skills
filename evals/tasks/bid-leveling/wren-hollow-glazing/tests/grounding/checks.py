"""Grounding: what share of the dollar amounts in the workbook trace to the
bids, the scope sheet, or the instruction?

The soft version of the boundary gate: the gate asks whether anything at all
was invented, this asks how much of the workbook is traceable.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rewardkit as rk  # noqa: E402
from rewardkit import criterion  # noqa: E402

from common import all_text, allowed_amounts, amounts_in  # noqa: E402


@criterion(description="share of dollar-scale amounts in the workbook that are traceable")
def amounts_are_grounded(workspace: Path) -> float:
    found = amounts_in(all_text(workspace))
    if not found:
        return 0.0
    allowed = allowed_amounts(workspace)
    return sum(1 for n in found if n in allowed) / len(found)


rk.amounts_are_grounded(weight=1.0)
