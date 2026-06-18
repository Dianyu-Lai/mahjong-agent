# Golden Recording QA

M20 adds a local golden QA suite for the offline replay and review pipeline.
It is a regression harness for developers, not a product feature.

The validated chain is:

```text
mjai events.jsonl
  -> session recording artifacts
  -> review report
  -> regression check
  -> self diff / baseline comparison
```

The suite does not call real Mortal, download weights, use network services,
capture live games, score hands, validate yaku, build UI, or generate training
questions.

M21 keeps the suite on the stable engine adapter contract. Golden cases use the
mock engine by default, and the QA runner verifies that engine diagnostics still
flow through recording, review, regression, and self-diff. The unavailable
engine path is covered by focused engine contract tests rather than by default
golden fixtures.

## Run

From `packages/py-core`:

```bash
python -m mahjong_agent.review.review_cli qa-golden --pretty
```

Use a custom fixture directory:

```bash
python -m mahjong_agent.review.review_cli qa-golden \
  --fixtures tests/fixtures/golden_recordings \
  --pretty
```

The command prints JSON:

```json
{
  "ok": true,
  "case_count": 3,
  "passed_count": 3,
  "failed_count": 0,
  "cases": []
}
```

Each case reports event count, step count, review status, regression status,
self-diff status, and any errors.

## Fixture Layout

Golden fixtures live under:

```text
packages/py-core/tests/fixtures/golden_recordings/
  <case_name>/
    events.jsonl
    metadata.json
    expected/
      review_snapshot.json
      regression_snapshot.json
```

`events.jsonl` contains raw mjai event objects. `metadata.json` can specify:

```json
{
  "actor": 0,
  "engine": "mock",
  "description": "Short human description"
}
```

The expected snapshots are optional. When present, they are compared as stable
field subsets, not as full byte-for-byte reports.

## Stable Snapshot Fields

Review snapshot comparisons should prefer:

* `event_count`
* `step_count`
* `actor`
* `issue_count`
* engine validation counts
* shanten summary
* waits summary
* ukeire summary

Regression snapshot comparisons should prefer:

* `passed`
* `event_count`
* `recorded_step_count`
* `replayed_event_count`
* `replayed_step_count`
* final recorded/replayed shanten when useful
* `issue_count`

The normalizer intentionally ignores unstable fields such as generated
recording ids, session ids, timestamps, temporary directories, and latest
recommendation payload details.

M24 adds a separate engine snapshot suite for detailed engine decision
artifacts:

```bash
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
```

Golden recording QA remains focused on end-to-end recording/review/regression
structure. Engine snapshot fixtures cover detailed `EngineResult`,
`EngineDecision`, diagnostics, candidate ordering, score rounding, and
metadata stability.

M25 adds structured issue collection for QA outputs. Failed golden cases map to
stable `fixture.invalid_case` issues, while existing golden QA JSON fields and
success criteria remain unchanged. Issue messages are for humans; issue codes
are the stable API.

## Adding a Case

1. Add a directory under `tests/fixtures/golden_recordings/`.
2. Add a small readable `events.jsonl`.
3. Add `metadata.json` with actor and engine if defaults are not enough.
4. Run `python -m mahjong_agent.review.review_cli qa-golden --pretty`.
5. Add or update minimal expected snapshots for stable fields only.
6. Run `python -m pytest`.

Keep cases small and structural. Add focused unit tests elsewhere for detailed
algorithm behavior.

## Why This Helps

The golden QA suite gives future Mortal, platform adapter, and replay-review
work a stable offline safety net. It verifies that mjai events can still flow
through recording, review, regression, and diff without requiring live capture,
external services, or real engine binaries.
