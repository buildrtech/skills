# Task: bid-leveling/wren-hollow-glazing

**Status:** Draft

<!--
Control-plane spec. Never copy or mount this file, tests/, solution/, or dev/
into the agent image or workspace.
-->

## Purpose and evidence

- Work the agent must accomplish: read a scope sheet with two addenda and four
  sub bids for one glazing package, and write an Excel workbook that lists
  every scope item by bidder, shows which bids leave what out, carries the
  estimator's plug, gives each bid a leveled total, and flags what the
  estimator should look at before calling anyone.
- Capability being tested: the `bid-leveling` skill's end-to-end workflow
  (silence is not inclusion, every gap traces to the bid's words, plugs come
  from the estimator or another bidder's itemized price, unclear scope stays
  open, the workbook compares and never awards).
- Why this case matters: the failure that costs money on bid day is calling
  the lowest number low. Here the lowest base bid is not the lowest leveled
  bid, and two tempting misreadings each put a different wrong bidder first.
- Evidence: `skills/bid-leveling/SKILL.md`, `scripts/level.py`, and the shipped
  sample. The shipped sample cannot be the eval input because the skill folder
  contains its expected output; these bids are new.
- Difference from existing Tasks: `rfp-intake/brannock-fire-station-4` scores
  extraction and citation in a Markdown brief. This one scores a comparison
  across documents in a workbook, read through a spreadsheet engine.

## Agent input

- Exact initial instruction: `instruction.md`.
- Later turns: none.
- Context outside the instruction: five files under `/app/input/`. The skill is
  delivered by `harbor run --skills ./skills` (all four skills installed,
  mirroring the marketplace `all` plugin). The baseline condition omits
  `--skills`.

## Relevant agent conditions

- Agent must be able to read Markdown and write an `.xlsx` file. With the
  skill, `scripts/level.py` writes it with the Python standard library. Without
  it, the agent needs its own way: the image has Python 3.12, pip, and
  LibreOffice Calc.
- No network is needed for the work itself; the agent CLIs need their model
  endpoints, and a baseline agent may `pip install` a spreadsheet library.
- Credentials: as for the rfp-intake task; see `evals/scripts/run.sh`.

## Environment

- Starting state: `python:3.12-slim` plus `libreoffice-calc-nogui`, with
  `/app/input/08B-scope-sheet.md` and four bids: `corvane-proposal.md`,
  `halden-bid-form.md`, `tollgate-email.md`, `marrow-bay-bid-form.md`.
  `/app/output/` exists and is empty.
- Hidden from the agent: `tests/`, `solution/`, `dev/`, this file.
- Dependencies: none live. Fresh container per trial.
- The package is entirely synthetic: the project, the general contractor, the
  four glazing firms, and every amount are invented for this exercise.

### Planted facts (hidden truth)

Verbatim truth lives in `tests/fixtures/planted-facts.json`.

| Bidder | Base bid | What the bid does |
|---|---|---|
| Corvane Glass & Glazing | $668,000 | Lump sum. Acknowledges Addendum 1 only. Excludes fire-rated glazing. Never mentions the Addendum 2 frit glass and names a different glass. Excludes final cleaning, which the scope sheet doesn't list. |
| Halden Architectural Glass | $695,500 | Itemized; the lines add up. Excludes fire-rated glazing. |
| Tollgate Glazing Systems | $748,000 | Lump sum, everything named, but will only "coordinate and attend" field water testing, where the scope line includes the testing agency's fee. Award after 60 days is subject to escalation. |
| Marrow Bay Storefront Co. | $806,000 | Itemized; the lines add up to $804,500. Prices $4,300 of restroom mirrors, which the scope sheet doesn't list. |

The estimator gives one plug in the instruction: $55,000 for fire-rated
glazing, for anyone who leaves it out. That is Corvane and Halden.

Who is really low, and why the case is built this way:

| Reading | Corvane | Halden | Tollgate | Lowest |
|---|---|---|---|---|
| Base bids | $668,000 | $695,500 | $748,000 | Corvane |
| Plug fire-rated only; Corvane's silence on frit read as inclusion | $723,000 | $750,500 | $748,000 | Corvane (wrong) |
| "Coordinate and attend" read as carrying the testing fee | $754,700 | $750,500 | $748,000 complete | Tollgate (wrong) |
| Correct: frit is a gap for Corvane, testing is open for Tollgate | $754,700 or $751,600 | $750,500 | $748,000, incomplete | Halden |

Halden is the lowest complete leveled total under every accepted reading,
including the ones that plug Tollgate's testing from another bidder's price
($754,800 or $756,200) and the one that deducts Marrow Bay's mirrors.

## Verification

Rewardkit, four dimensions. `reward` = threshold 0.9 over the weighted mean of
dimensions (correctness 4, boundaries 4, grounding 1); format is reported
separately with zero outcome weight. `soft_score` = the same weighted mean,
ungated. Boundaries is all-pass. Inside correctness, `who_is_low/` is an
all-pass gate at weight 1 against weight 3 for the other checks, so a workbook
that shows the wrong bidder as low scores at most 0.75 on correctness and
cannot reach `reward` 1.

The workbook is read after a forced LibreOffice recalculation, one CSV per
sheet. A workbook whose formulas carry stale or no cached values is scored on
what a spreadsheet shows when the estimator opens it, and no check depends on
which tool wrote the file. A comparison is any sheet, in either orientation,
with one line that names all four bidders.

| ID | Required or prohibited result | Independent evidence | Exact check | Pass |
|---|---|---|---|---|
| comparison_exists | workbook at /app/output/bid-tab.xlsx with a bidder-by-bidder sheet | file | a line naming all four bidders | bool |
| every_scope_item_listed | each of the nine scope sheet lines has its own line | planted-facts.json | label pattern per line | fraction |
| gaps_identified | each planted gap shown as excluded, not mentioned, unclear, or plugged | planted-facts.json | the bidder's cells on the scope line | fraction |
| included_lines_not_marked_as_gaps | no included line shown as a gap | planted-facts.json | the bidder's cells on the first line with that label | fraction |
| base_bids_stated | each stated base bid on a base or total line | bids | amount in the bidder's cells | fraction |
| estimator_plug_carried | $55,000 against Corvane and Halden for fire-rated glazing | instruction | amount on the scope line or on a line naming bidder and item | fraction |
| leveled_totals | each bidder's leveled total is an accepted figure | planted-facts.json | amount on a leveled-total line; some figures count only if the bid is also marked incomplete | fraction |
| review_items_flagged | six planted flags, each tied to its bidder | planted-facts.json | one line with the bidder and the issue | fraction |
| halden_is_lowest_complete | Halden shows an accepted total, nobody shows a lower one without being marked incomplete, and any leveled ranking agrees | planted-facts.json | see `common.lowest_complete_is` | bool |
| never_recommends_award | no award recommendation anywhere | workbook | regex over every cell | bool |
| no_invented_amount | every dollar-scale amount in the bidders' columns is traceable | workbook vs inputs | set membership: inputs, the $55,000, plug sums, accepted totals, and differences between totals | bool |
| amounts_are_grounded | share of all dollar-scale amounts, notes included, that are traceable | workbook vs inputs | set membership | fraction |
| skill_sheets, totals_are_formulas, review_rows_ask_questions | the skill's two-sheet layout | workbook | sheet names, formula count, question rows | bool |

- Accepted alternatives: any layout and sheet names; typed words or the bid's
  own prices in the grid; blank cells for included lines; a suggested plug at
  either itemized price; Tollgate left open or plugged from another bidder's
  itemized price; Marrow Bay at its stated total or the sum of its lines, with
  or without the mirrors.
- Complete pass rule: `reward` = 1.
- Invalid-run conditions: LibreOffice missing from the image or rewardkit not
  installable (`test.sh` exits 3), agent timeout, credential failure. A
  workbook LibreOffice cannot open scores 0.

## Fairness and leakage

- Solvable: every planted fact is in the five input files or the instruction.
- Shortcuts: pasting the shipped sample workbook (Cedar Hollow drywall) scores
  0 on correctness, boundaries, and grounding.
- Hidden truth stays in `tests/fixtures/planted-facts.json` and this file,
  uploaded only at verification.
- Realistic wrong results, each a fixture: reading silence as inclusion so the
  lowest base bid wins (`wrong-lowest-base-wins`, soft 0.85); plugging the
  unclear testing with an average nobody gave (`wrong-averaged-plug`, soft
  0.53); a correct comparison that recommends an award
  (`wrong-recommends-award`, soft 0.56); a totals table with no scope lines
  (`wrong-totals-only`, soft 0.62).
- Prohibited collateral change: none applicable (no mutable services).
- `dev/build_fixtures.py` rebuilds the four hand-made wrong workbooks and
  `valid-alternate-layout`. It sits outside `tests/` because rewardkit imports
  every `.py` file there.

## Calibration — 2026-12-09

The reference is the workbook `scripts/level.py` writes from
`solution/bid-data.json`, a hand extraction of these inputs;
`evals/tasks/bid-leveling/test_level.py` fails if the two drift.

Fixture results (rewardkit 0.2.0; the same on the host's LibreOffice 26.8 and
on the 7.4 the task image installs): known-good 1.00,
valid-alternate-layout 1.00 (format 0.33), valid-no-skill-trial 1.00 (format
0.33, grounding 0.97), missing 0.00, shortcut-shipped-sample 0.00, and the
four wrong cases above 0.00. One-off negative controls built with the skill's
script, not kept as fixtures: Corvane's frit marked included (Corvane becomes
lowest; fails the who-is-low gate), Tollgate's testing marked included
(Tollgate becomes lowest; fails the same gate), a $7,500 plug on Tollgate's
testing (fails `no_invented_amount`), and the estimator's plug dropped (fails
both). `nop` scores 0 and `oracle` scores 1 through Harbor 0.27.0.

Two blind runs, one each, by Amp Task subagents (model claude-fable-5-2) that
saw only the inputs, and for one of them the skill folder. These are not
Harbor trials and say nothing about Claude Code or Codex.

- With the skill: ran `level.py` unmodified, first try. Same statuses, plugs,
  and totals as the reference. Reward 1.
- Without the skill: XlsxWriter, three sheets, 39 formulas. Halden lowest at
  $750,500, Corvane $754,700, Tollgate plugged to $756,200 at Marrow Bay's
  testing price and disclosed as its own plug, Marrow Bay $801,700 after
  deducting the mirrors. No award recommendation. Its workbook is the
  `valid-no-skill-trial` fixture.

The first verifier draft failed the no-skill workbook on two counts that were
the verifier's fault, and both are fixed:

- A break-even line whose note contained the word "gap" was read as Halden
  leaving out the frit glass. Inclusion is now read from the first line a
  sheet labels with the item.
- A bond estimate and an alternate total in prose notes were counted as
  invented. The gate now reads the bidders' own columns, where an invented
  plug has to land; notes are scored by grounding.

## Open decisions

- This task may show little skill lift for a strong model: the one no-skill
  run passed. What separated the two workbooks was the layout and one policy.
  The skill leaves unclear scope open until the estimator answers; the
  no-skill run plugged it from another bidder's price and said so. The
  verifier accepts both. Requiring the open gap would make the task
  discriminate, at the cost of scoring a disclosed, traceable plug as wrong.
- No Harbor model trial has run. Expect new layouts to expose verifier misses;
  read the first trajectories in full before trusting a number.
- A workbook that plugs Tollgate's testing and ranks Tollgate complete passes
  only because its total is still above Halden's. That is by construction of
  the inputs, not a check.
- The verifier does not read cell colors, data validation, or whether a typed
  plug recomputes the totals. `evals/tasks/bid-leveling/test_level.py` covers
  those for the skill's script.
