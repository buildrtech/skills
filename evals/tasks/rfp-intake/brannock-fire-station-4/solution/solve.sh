#!/bin/bash
# Reference path for the oracle agent. The reference review is the brief the
# skill's script writes from intake-data.json and company-profile.json, which
# were extracted by hand from the inputs the agent sees. Rebuild it with:
#   node skills/rfp-intake/scripts/intake.mjs solution/intake-data.json \
#     solution/company-profile.json --brief solution/reference-intake-review.md
# It doubles as the verifier's known-good fixture.
set -e
mkdir -p /app/output
cp /solution/reference-intake-review.md /app/output/intake-review.md
