# M20: Golden Recording Test Suite and End-to-End QA Harness v0

## Context

This project is `mahjong-agent`, a deterministic backend coordination layer for Japanese riichi mahjong analysis.

The current completed milestone chain is:

* mjai tile/event parsing
* table/player state tracking
* replay runner
* event source abstraction
* recording artifacts
* recording review report
* regression check
* review diff / baseline comparison

M18 added recording review and regression report support.

M19 added recording review diff and baseline comparison:

* `mahjong_agent.review.diff`
* `diff_recording_dirs(...)`
* `diff_review_reports(...)`
* `diff_review_report_files(...)`
* `ReviewDiffItem`
* `ReviewDiffReport`
* CLI:

  * `python -m mahjong_agent.review.review_cli diff <baseline_recording_dir> <candidate_recording_dir> --pretty`
  * `python -m mahjong_agent.review.review_cli diff-reports <baseline_report.json> <candidate_report.json> --pretty`

M20 should not add a new product feature. M20 should create a stable golden test suite and end-to-end QA harness for the existing offline replay / recording / review / regression / diff chain.

## Goal

Build a first version of a golden recording test suite and end-to-end QA harness.

The goal is to make it easy to verify that the whole offline pipeline still works after future changes.

The pipeline to validate is:

```text
mjai jsonl events
  -> replay/source runner
  -> recording artifacts
  -> review report
  -> regression check
  -> optional baseline diff
```

M20 should provide:

1. A small curated set of golden mjai event files or golden recording fixtures.
2. Expected review/regression snapshots where appropriate.
3. A CLI command that runs the end-to-end QA suite.
4. Pytest coverage for the QA suite.
5. Documentation for how to run and extend the golden suite.

Keep this deterministic and local-only.

## Required Features

### 1. Golden fixture directory

Add a golden fixture directory.

Suggested location:

```text
packages/py-core/tests/fixtures/golden_recordings/
```

or, if examples are more appropriate:

```text
packages/py-core/examples/golden_recordings/
```

Prefer test fixtures if these are primarily for automated regression tests.

Each golden case should have a stable name.

Suggested cases:

```text
basic_draw_discard
red_five_equivalence
chi_pon_daiminkan
ankan_kakan
reach_and_reach_accepted
dora_progression
multi_player_turns
invalid_event_guardrail
```

Do not overbuild all cases if that becomes too large. Start with a compact but meaningful set.

Each case should include either:

Option A:

```text
events.jsonl
metadata.json
```

or Option B:

```text
recording/
  manifest.json
  events.jsonl
  steps.jsonl
expected/
  review_report.json
  regression_report.json
```

Choose the structure that best fits the existing test and review code.

The golden fixtures should be small and readable.

### 2. End-to-end QA runner

Add a small QA runner module.

Suggested file:

```text
packages/py-core/mahjong_agent/review/qa.py
```

or:

```text
packages/py-core/mahjong_agent/qa/golden.py
```

Prefer keeping it close to review/recording unless there is already a better package structure.

The QA runner should:

1. Discover golden cases.
2. Run each case through the existing replay/source/recording/review/regression pipeline.
3. Collect per-case results.
4. Return a structured summary.
5. Optionally compare generated review reports against stored expected snapshots if snapshots are present.
6. Report clear failure reasons.

Suggested result model:

```python
@dataclass(frozen=True, slots=True)
class GoldenCaseResult:
    name: str
    ok: bool
    event_count: int | None
    step_count: int | None
    review_ok: bool
    regression_ok: bool
    diff_ok: bool | None
    errors: list[str]


@dataclass(frozen=True, slots=True)
class GoldenSuiteReport:
    ok: bool
    case_count: int
    passed_count: int
    failed_count: int
    cases: list[GoldenCaseResult]
```

The exact structure can differ if it follows the project style better.

### 3. CLI command

Extend the existing review CLI or add a narrowly scoped QA CLI.

Preferred option if clean:

```bash
python -m mahjong_agent.review.review_cli qa-golden --pretty
```

Optional arguments:

```bash
python -m mahjong_agent.review.review_cli qa-golden --fixtures <path> --pretty
```

The CLI should output JSON.

Default output should be compact JSON.

`--pretty` should output indented JSON.

Example output:

```json
{
  "ok": true,
  "case_count": 6,
  "passed_count": 6,
  "failed_count": 0,
  "cases": [
    {
      "name": "basic_draw_discard",
      "ok": true,
      "event_count": 8,
      "step_count": 8,
      "review_ok": true,
      "regression_ok": true,
      "diff_ok": true,
      "errors": []
    }
  ]
}
```

### 4. Snapshot strategy

Use snapshots carefully.

The goal is not brittle byte-for-byte comparison of every generated field.

For expected review snapshots, compare only stable fields, such as:

* event count
* step count
* actor
* issue counts
* engine validation counts
* shanten summary
* waits summary
* ukeire summary
* regression ok status

Ignore unstable fields such as:

* absolute paths
* timestamps
* temporary directory names
* generated session IDs if they are not stable

If full snapshot comparison would be brittle, implement a stable normalized snapshot comparison.

Suggested helper:

```python
normalize_review_report_for_snapshot(report) -> dict[str, object]
```

### 5. Baseline diff integration

At least one golden test should exercise M19 diff behavior.

For example:

* generate a review report from a golden case
* compare it to itself
* assert `changed == False`
* assert `ok == True`
* assert no breaking diffs

Do not create complex artificial diff cases unless simple.

M19 already has focused diff tests. M20 should mainly ensure the diff command participates in the end-to-end QA path.

### 6. Tests

Add focused tests.

Suggested file:

```text
packages/py-core/tests/test_golden_qa.py
```

Required tests:

1. Golden suite discovery finds the expected cases.
2. Running the golden suite returns valid structured JSON.
3. All included valid golden cases pass.
4. Invalid golden case is reported clearly and does not crash the entire suite.
5. `qa-golden --pretty` returns valid pretty JSON.
6. Stable snapshot normalization ignores unstable fields.
7. Self-diff of a golden recording returns unchanged and ok.
8. Missing fixture directory produces a clear error.

Tests must be local and deterministic.

Do not require real Mortal.

Do not require network.

Do not require frontend.

Do not require platform adapters.

### 7. Documentation

Update relevant docs:

```text
docs/RECORDING_REVIEW.md
docs/ARCHITECTURE.md
packages/py-core/README.md
```

If useful, add a new doc:

```text
docs/GOLDEN_QA.md
```

Document:

* what the golden QA suite is
* how to run it
* how to add a new golden case
* what fields are considered stable
* what fields are intentionally ignored
* how this protects future Mortal/platform integration work

### 8. Non-goals

Do not implement:

* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* screen recognition
* live event capture
* real Mortal production integration
* Mortal weight download
* scoring
* yaku validation
* polished frontend UI
* training question generation
* LangChain behavior

Do not move platform logic into state/rules/agent.

Do not rewrite M18 or M19 unnecessarily.

Do not introduce external services.

Do not require network access.

### 9. Validation

Run:

```bash
cd packages/py-core
python -m pytest
```

If frontend was not touched, do not run web-debug build.

If frontend is touched unexpectedly, explain why and run:

```bash
cd apps/web-debug
npm run build
```

Expected result: all tests pass.
