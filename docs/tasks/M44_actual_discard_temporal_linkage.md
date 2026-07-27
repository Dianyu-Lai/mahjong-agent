# M44: Actual Discard Temporal Linkage

## Background

M43 decision points can relate an engine recommendation to shape candidates,
but replay review still lacks an explicit link to what the player actually
discarded after that decision state.

## Goal

Create conservative temporal links that make engine recommendation, shape
candidates, and actual discard available together for inspection without
judging quality.

## Link rule

For each point with shape discard candidates:

1. Scan later points in sequence order.
2. Link the first `dahai` only when it belongs to the same actor.
3. Stop without linking at any different-actor `dahai`, `tsumo`, round end,
   win, new round, call/kan boundary, or accepted reach event.
4. Events such as `reach` between the decision and discard do not break the
   link.

This deliberately prefers missing links over cross-turn guesses.

## Derived fields

```text
actual_action
actual_shape_match
engine_actual_match
```

Shape matching reuses M43 exact/kind/unmatched semantics. Engine-to-actual
status is exact, kind, different, not_available, or not_applicable.

## Required work

1. Retain normalized discard actions in review step summaries.
2. Add a recording-level actual-action summary and warning-level diff.
3. Add a pure engine-to-actual correspondence helper.
4. Apply the conservative temporal linker to decision points.
5. Upgrade the index to `decision_point_index_v2`.
6. Add linked/correspondence summary counts.
7. Expose the fields in web-debug.
8. Cover boundaries, red fives, legacy reports, and missing data.

## Non-goals

* mistake labels or discard grading;
* scoring, yaku, defense, or danger;
* cross-round inference;
* changing engine or gameplay behavior.

## Validation

```text
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
npm run build
cargo test
```

## Implementation results

Review steps now retain normalized discard actions with actor, tile, tile kind,
sequence, event index, and optional tsumogiri. Recording reports expose discard
count and latest action; review diff treats changes as warnings.

Decision-point index v2 performs the conservative temporal scan and exposes
actual-to-shape plus engine-to-actual correspondence. Compact candidate keys
for all at most fourteen physical choices preserve exact/kind matching and rank
even beyond M42's eight detailed summaries. Web-debug displays linked actual
tiles and both correspondence statuses.

Final verification:

```text
Python: 484 passed, 3 skipped
Golden recording QA: 3/3 passed
Web: Vite production build passed
Rust: 12 tests passed
```
