# Recording Review and Regression

M18 adds a small structural review layer for local session recordings. It reads
existing recording artifacts and produces deterministic JSON summaries for
debugging, replay compatibility checks, and future review pipelines.

This is not full gameplay review. It does not judge discard quality, detect
player mistakes, score hands, validate yaku, generate training questions, or
call real Mortal.

## Input Layout

```text
recordings/
  <recording_id>/
    manifest.json
    events.jsonl
    steps.jsonl
```

`events.jsonl` remains the canonical replay source. `steps.jsonl` is used for
the recorded structural summary.

## Review Summary

The review report includes:

* manifest metadata such as recording id, session id, actor, schema version,
  and engine info
* actual event and step counts
* compact per-step summaries
* shanten first/last/min/max and change points
* latest waits and first tenpai step when available
* latest and maximum total ukeire when available
* engine guardrail counts for usable, illegal, unsupported, unavailable, and
  engine-error decisions
* structural issues such as missing fields, manifest count mismatches,
  malformed artifacts, and unusable engine output

Issue summaries are structural only. They do not claim the player made a
mistake.

## Regression Check

The regression check replays `events.jsonl` through the current
`MahjongSession` pipeline using no decision engine. It compares broad structure:

* replayed event count
* produced step count
* final actor hand when available
* final shanten when available

The check is intentionally not byte-for-byte. It is meant to catch replay
compatibility breaks and major schema drift.

## CLI

From `packages/py-core`:

```bash
python -m mahjong_agent.review.review_cli summarize recordings/<recording_id>
python -m mahjong_agent.review.review_cli summarize recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli regression recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli report recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli diff recordings/<baseline_id> recordings/<candidate_id> --pretty
python -m mahjong_agent.review.review_cli diff-reports baseline-report.json candidate-report.json --pretty
python -m mahjong_agent.review.review_cli engine-snapshot recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
python -m mahjong_agent.review.review_cli qa-golden --pretty
```

The CLI outputs JSON. Missing or malformed artifacts return a non-zero exit and
a clear error message. Regression failures also return a non-zero exit with a
structured JSON result.

## Review Diff

M19 adds a deterministic baseline comparison for recording reviews. The `diff`
command loads two recording directories, generates M18 review reports, runs the
M18 regression check for each directory, and compares stable summary fields.
The `diff-reports` command compares two saved review report JSON files without
rerunning regression.

The diff compares high-value structural fields:

* event count, step count, and actor
* shanten, waits, and ukeire summaries
* engine validation counts and latest recommendation
* structural issue counts
* regression pass/fail status for recording directory diffs
* non-critical metadata such as recording id, session id, schema version, and
  engine metadata

It intentionally does not compare `steps.jsonl` byte-for-byte, judge gameplay
quality, score hands, validate yaku, call real Mortal, or generate training
questions.

Severity meanings:

* `breaking`: likely regression or incompatible behavior, such as event/step
  count changes, actor changes, increased structural issues, increased invalid
  or unavailable engine output, or regression pass changing to fail
* `warning`: analysis or recommendation summary changed and should be inspected
* `info`: non-critical metadata changed or a diagnostic count improved

Identical reports produce `ok=true`, `changed=false`, and an empty `diffs`
array. API support is deferred in M19; review diff is CLI-first to avoid unsafe
arbitrary path handling in the local API.

## Golden QA

M20 adds a CLI-first golden recording QA suite. The suite discovers small
curated mjai `events.jsonl` fixtures, records them through the session manager,
generates M18 review/regression reports, and runs an M19 self-diff. It reports
per-case pass/fail results in JSON.

Default fixtures live under:

```text
packages/py-core/tests/fixtures/golden_recordings/
```

Expected snapshots compare stable normalized fields only, such as event/step
counts, actor, issue counts, engine validation counts, shanten, waits, ukeire,
and regression status. They intentionally ignore generated ids, timestamps,
absolute paths, temporary directories, and full step log bytes.

See `docs/GOLDEN_QA.md` for fixture authoring guidance.

## Engine Diagnostics

M21 adds a stable engine adapter contract. Recording review continues to consume
the existing `engine_validation` summary, while agent output may also include
an `engine_result` object with adapter diagnostics. Mock engine output maps to
`ok` diagnostics and then passes through the existing guardrails. The
unavailable engine maps to `unavailable` diagnostics and is counted as
unavailable engine output without crashing review, regression, or golden QA.

Engine diagnostics are structural. They do not judge gameplay quality or
discard correctness.

## Engine Snapshots

M24 adds stable engine decision snapshots for recorded steps. The snapshot
command reads existing recording artifacts and emits deterministic JSON for
`engine_result`, `engine_decision`, and `engine_validation` fields.

The snapshot layer preserves semantic fields such as request id, engine name,
recommended action, candidate action/score/rank/metadata, diagnostics status,
and engine validation. It normalizes non-semantic noise such as dictionary key
order, candidate ordering, score precision, warning/error list order, path
separators, subprocess pid values, and timing fields.

These snapshots are regression fixtures for engine behavior. They are not
mistake detection, scoring, yaku validation, real Mortal integration, or
training generation. See `docs/ENGINE_SNAPSHOTS.md`.

## API

Session-scoped local debug endpoints are available when recording is enabled:

```text
GET /sessions/{session_id}/recording/review
GET /sessions/{session_id}/recording/regression
```

These endpoints read the active session recording artifacts. They do not create,
mutate, or upload recordings.
