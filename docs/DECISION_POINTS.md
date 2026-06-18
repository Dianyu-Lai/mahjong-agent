# Decision Point Index

M29 adds a stable decision point index for recordings and saved
`mortal-recording-review` reports.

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
`decision_point_index_v0` shape as the CLI. Recording must be enabled for the
session.

`apps/web-debug` has a `Decision points` action that calls this endpoint and
shows compact summary counts plus one row per decision point.

## Output

The output is deterministic JSON:

```json
{
  "schema": "decision_point_index_v0",
  "ok": true,
  "summary": {
    "point_count": 1,
    "usable_count": 1,
    "invalid_count": 0,
    "unavailable_count": 0,
    "error_count": 0,
    "warning_count": 0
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
```

## Non-goals

The index and debug panel do not implement mistake detection, discard quality
judgment, scoring, yaku validation, live capture, platform adapters, polished
product UI, or training question generation.
