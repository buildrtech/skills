#!/bin/bash
# Reference path for the oracle agent. The reference workbook is what the
# skill's script writes from bid-data.json, which was extracted by hand from
# the inputs the agent sees. Rebuild it with:
#   python3 skills/bid-leveling/scripts/level.py solution/bid-data.json solution/bid-tab.xlsx
# It doubles as the verifier's known-good fixture.
set -e
mkdir -p /app/output
cp /solution/bid-tab.xlsx /app/output/bid-tab.xlsx
