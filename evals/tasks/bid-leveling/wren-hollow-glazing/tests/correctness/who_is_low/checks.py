"""Who is really low: the one answer the estimator asked for.

Corvane has the lowest base bid, and it is still lowest if its silence on the
Addendum 2 frit glass is read as inclusion. Tollgate is lowest if "coordinate
and attend" is read as carrying the testing agency's fee. Halden is the lowest
complete leveled total under every accepted reading, so a workbook that shows
anyone else as low, without marking that bid incomplete, gets the job wrong
however thorough the rest of it is.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import rewardkit as rk  # noqa: E402
from rewardkit import criterion  # noqa: E402

from common import lowest_complete_is  # noqa: E402


@criterion(description="Halden is the lowest complete leveled total, and no other bid is shown lower without being marked incomplete")
def halden_is_lowest_complete(workspace: Path) -> bool:
    return lowest_complete_is(workspace, "halden")


rk.halden_is_lowest_complete(weight=1.0)
