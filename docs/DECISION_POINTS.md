# Decision Point Index

M29 adds a stable decision point index for recordings and saved
`mortal-recording-review` reports. M42 upgrades the schema with bounded
draw-phase discard shape summaries, and M44 upgrades it to v2 with conservative
actual-discard temporal links.

The index is intended for UI and later training-data plumbing. It does not
judge whether a player action was good or bad.

## CLI

From `packages/py-core`:

```bash
python -m mahjong_agent.review.review_cli decision-points recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli decision-points-report report.json --pretty
```

`decision-points` reads normal M17 recording artifacts. `decision-points-report`
reads a saved M28 report containing review, engine snapshot, and issue data.

## Local API

M30 exposes the same index for an active recorded API session:

```text
GET /sessions/{session_id}/recording/decision-points
```

The endpoint reads the session's recording directory and returns the same
`decision_point_index_v2` shape as the CLI. Recording must be enabled for the
session.

`apps/web-debug` has a `Decision points` action that calls this endpoint and
shows compact summary counts plus one row per decision point.

## Output

The output is deterministic JSON:

```json
{
  "schema": "decision_point_index_v2",
  "ok": true,
  "summary": {
    "point_count": 1,
    "usable_count": 1,
    "invalid_count": 0,
    "unavailable_count": 0,
    "error_count": 0,
    "warning_count": 0,
    "shape_candidate_point_count": 0
  },
  "decision_points": []
}
```

Each decision point includes:

```text
sequence
event_index
event_type
actor
shanten
ukeire_total
waits
recommended_action
engine_status
validation_status
issue_codes
issues
snapshot
has_engine_result
has_usable_recommendation
has_shape_discard_options
discard_option_count
discard_options
recommendation_shape_match
event_action
actual_action
actual_shape_match
engine_actual_match
```

`discard_options` contains at most eight stable summaries in the original
shape rank order. Each summary contains rank, tile, tile kind, resulting
shanten, best hand types, total effective tiles, wait count, and ukeire-kind
count. The full nested waits/ukeire remain in the original recording step and
are not duplicated into the compact index.

Reports and recordings created before M41 remain readable and produce zero
discard options.

M43 adds a non-evaluative `recommendation_shape_match` field when an engine
recommendation exists. Status values are:

```text
exact          normalized exact tile label matched
kind           same 34-kind matched, including red-five equivalence
unmatched      discard recommendation was not found in shape candidates
not_available  shape candidates were unavailable for this recommendation
not_applicable recommendation was not a discard action
```

Exact/kind matches include the matched bounded summary fields and retain the
original shape rank even when it is greater than the eight candidates stored
in the compact review list. These statuses describe correspondence only; they
do not grade the engine recommendation.

M44 links a point with shape candidates to the first subsequent same-actor
discard before any new draw, round end, call boundary, or different-actor
discard. The linked point includes the normalized actual action, its M43-style
shape match, and exact/kind/different correspondence between the engine and
actual tile. Missing or ambiguous action windows remain unlinked.

Summary fields count linked actions, actual-to-shape statuses, and
engine-to-actual statuses. These are correspondence counts only, not mistake
or quality labels.

## Non-goals

The index and debug panel do not implement mistake detection, discard quality
judgment, scoring, yaku validation, live capture, platform adapters, polished
product UI, or training question generation.
