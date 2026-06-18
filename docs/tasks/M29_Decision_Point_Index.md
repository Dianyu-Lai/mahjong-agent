# M29 Decision Point Index v0

## Current phase

The project now has:

```text
recording artifacts
  -> review / regression / diff / golden QA
  -> engine contract / subprocess / raw normalization
  -> stable engine snapshots
  -> structured issues
  -> local runtime recording review bridge
```

M29 adds a stable decision point index for recordings and M28 reports.

## Task objective

Produce a frontend-friendly, deterministic list of decision points from a
recording directory or a saved `mortal-recording-review` report.

The index should identify where engine decisions were available, usable,
missing, invalid, unavailable, timed out, or otherwise diagnostically
interesting. It must not judge decision quality.

## In scope

* Add a review-side decision point module.
* Build decision points from a recording directory.
* Build decision points from a saved report when it contains review,
  engine snapshot, and issue data.
* Include stable fields:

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
snapshot
has_engine_result
has_usable_recommendation
```

* Include a compact summary:

```text
point_count
usable_count
invalid_count
unavailable_count
error_count
warning_count
```

* Add CLI commands:

```bash
python -m mahjong_agent.review.review_cli decision-points recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli decision-points-report report.json --pretty
```

* Add deterministic tests.
* Update documentation.

## Out of scope

Do not implement:

* mistake detection
* discard quality judgment
* scoring
* yaku validation
* training question generation
* frontend UI
* live capture
* platform adapters
* real Mortal production integration
* model weight loading or downloading

## Expected new files

```text
packages/py-core/mahjong_agent/review/decision_points.py
packages/py-core/tests/test_decision_points.py
packages/py-core/tests/test_decision_points_cli.py
docs/DECISION_POINTS.md
```

## Expected modified files

```text
docs/CURRENT_TASK.md
packages/py-core/mahjong_agent/review/review_cli.py
docs/ARCHITECTURE.md
docs/RECORDING_REVIEW.md
docs/MORTAL_RUNTIME_RECORDING_REVIEW.md
packages/py-core/README.md
```

## Validation commands

Run from repository root:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
```

If the normal Windows managed shell hits the known WindowsApps Python
login-session issue, rerun in an elevated shell and record the result.
