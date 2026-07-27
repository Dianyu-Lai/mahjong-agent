# M42: Stable Discard Options in Recording Review

## Background

M41 stores full draw-phase discard options inside recorded step results. The
M18 review model currently extracts only shanten, waits, ukeire total, and the
engine recommendation. Consequently M29 decision-point indexes lose all M41
shape candidates even though the source artifact contains them.

Copying every candidate's nested waits and ukeire into every derived report
would unnecessarily inflate recordings and make snapshots fragile.

## Goal

Add a bounded stable summary that is sufficient for review UI, regression
diagnostics, and later training-data plumbing without claiming gameplay
quality judgment.

## Stable candidate summary

Keep at most eight already-ranked candidates per step:

```text
rank
tile
tile_kind
resulting_shanten
best_types
total_effective_tiles
wait_count
ukeire_kind_count
```

Also retain the total untruncated candidate count.

## Required work

1. Extend `ReviewStepSummary` and `RecordingReviewReport` with bounded discard
   option fields.
2. Parse old recordings with missing fields as zero options.
3. Flag malformed candidate entries as structural review warnings.
4. Add the summary to decision-point index schema v1.
5. Count decision points that contain shape candidates.
6. Compare recording-level candidate summaries as warning-level review diffs.
7. Show shape-candidate counts and top tiles in web-debug decision points.
8. Add recording, report, CLI, diff, and compatibility tests.

## Non-goals

* full nested candidate duplication;
* mistake detection or discard-quality labels;
* score/yaku/danger analysis;
* changing Mortal/Akagi decisions;
* production UI.

## Validation

```text
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
npm run build
cargo test
```

## Implementation results

Review steps now retain the total valid candidate count and up to eight stable
summaries. Recording reports expose the latest draw-phase summary and number of
draw-phase steps. Malformed entries are skipped with an
`invalid_discard_option` warning. Decision-point index v1 exposes the same
bounded fields and counts points with shape candidates. Review diff classifies
candidate-summary changes as warnings.

Compatibility and validation results:

```text
Pre-M41 report compatibility: passed
Golden recording QA: 3/3 passed
Python: 466 passed, 3 skipped
Web: Vite production build passed
Rust: 12 tests passed
```
