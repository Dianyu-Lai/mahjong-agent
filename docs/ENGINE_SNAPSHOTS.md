# Engine Decision Snapshots

M24 adds deterministic snapshots for engine decision artifacts. The snapshot
layer is for regression testing the M21-M23 engine chain, not for production
Mortal integration.

Implementation:

```text
packages/py-core/mahjong_agent/review/engine_snapshot.py
```

## Purpose

Engine outputs can contain useful semantics mixed with unstable noise:

* score precision
* candidate ordering differences
* metadata key ordering
* warning/error list ordering
* subprocess timing
* process ids
* platform-specific path separators
* raw response field ordering

Snapshots preserve meaningful decision behavior while normalizing that noise.
They help future Mortal-like engine work detect real behavior changes without
making review, regression, diff, or golden QA brittle.

## Preserved Fields

Snapshots keep stable semantic fields:

```text
request_id
engine_name
engine_version
recommended_action
candidates[].action
candidates[].score
candidates[].rank
candidates[].metadata
decision.metadata
diagnostics.status
diagnostics.code
diagnostics.message
diagnostics.details
engine_validation
```

`DecisionCandidate` and `EngineCandidate` shaped values are both normalized into
a common action snapshot.

## Normalization Policy

The normalizer:

* sorts dictionary keys
* sorts candidate snapshots by rank, then score descending when rank is absent,
  then action, then original index
* rounds finite scores to 6 decimal places
* preserves missing scores as `null`
* removes timing fields such as latency and duration
* replaces pid values with `<pid>`
* normalizes Windows path separators to `/`
* sorts warning/error detail lists
* preserves `warning` and `invalid_response` status changes

It does not mutate recording artifacts or engine results in place.

## CLI

From `packages/py-core`:

```bash
python -m mahjong_agent.review.review_cli engine-snapshot recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
```

`engine-snapshot` reads `manifest.json`, `events.jsonl`, and `steps.jsonl` and
extracts stable engine result and engine validation snapshots from each step.

`qa-engine-snapshots` compares deterministic fixtures under:

```text
packages/py-core/tests/fixtures/engine_snapshots/
```

## Updating Fixtures

Update engine snapshot fixtures only when the intended engine semantics change.
Each fixture case contains:

```text
input.json
expected_snapshot.json
metadata.json
```

`expected_snapshot.json` can assert the stable subset that matters for the
case. Keep expected fields semantic; do not add generated ids, full raw output,
timing values, temporary directories, or process ids.

## Structured Issues

M25 maps engine snapshot QA failures into stable issue codes:

```text
snapshot.changed
snapshot.invalid_fixture
```

The `qa-engine-snapshots` command keeps its existing JSON shape and pass/fail
behavior. Structured issue helpers can collect these failures for downstream
tools without relying on natural-language error text.

## Non-goals

Engine snapshots do not implement real Mortal production deployment, model
weight loading or download, direct Mortal imports, platform adapters, live
capture, scoring, yaku validation, frontend UI, or training generation.
