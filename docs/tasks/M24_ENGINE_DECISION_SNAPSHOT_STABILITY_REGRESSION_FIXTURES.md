# M24: Engine Decision Snapshot Stability and Regression Fixtures v0

## Goal

Stabilize engine decision artifacts produced by the M21-M23 engine chain so that future engine changes can be safely checked by deterministic snapshots and regression fixtures.

M24 focuses on snapshot stability for engine outputs flowing through:

```text
EngineRequest
  -> EngineResult
  -> EngineDecision
  -> EngineCandidate
  -> recording artifacts
  -> review / regression / diff / golden QA
```

M24 must not implement real Mortal production integration. It should only make the existing mock / unavailable / subprocess / Mortal-like normalization outputs easier to regression-test.

## Background

The project already has:

* M21 stable engine adapter contract
* M22 Mortal subprocess adapter prototype
* M23 Mortal-like raw output normalization
* recording artifacts
* review reports
* regression checks
* review diff
* golden QA

Current risk:

Engine-related artifacts may become unstable when fields such as scores, diagnostics, metadata, candidate ordering, raw response aliases, or warning messages change.

M24 should introduce a deterministic snapshot layer and fixture suite to detect meaningful changes while ignoring unstable implementation noise.

## Non-goals

Do not implement:

* real Mortal production integration
* Mortal weight loading
* Mortal weight downloading
* direct Mortal import or vendoring
* real Mortal output reverse engineering beyond existing M23 fixtures
* platform adapters
* Mahjong Soul / Tenhou integration
* browser capture
* live capture
* scoring
* yaku validation
* frontend work
* training question generation

## Scope

### 1. Add engine decision snapshot normalization

Add a deterministic snapshot helper module, for example:

```text
packages/py-core/mahjong_agent/review/engine_snapshot.py
```

Suggested public APIs:

```python
normalize_engine_decision_snapshot(value: Mapping[str, Any]) -> dict[str, Any]

normalize_engine_result_snapshot(value: Mapping[str, Any]) -> dict[str, Any]

normalize_recording_engine_snapshots(recording_dir: Path) -> dict[str, Any]
```

The snapshot normalizer should produce stable JSON-compatible dictionaries.

It should normalize or remove unstable fields while preserving semantically important information.

### 2. Fields to preserve

Preserve stable decision information:

```text
request_id
engine_name
recommended_action
diagnostics.status
diagnostics.code
diagnostics.message
diagnostics.details
candidates[].action
candidates[].score
candidates[].rank
candidates[].metadata
decision.metadata
engine_validation
```

Preserve enough data to detect meaningful engine behavior changes.

### 3. Fields to normalize

Normalize:

* dictionary key order
* candidate order
* floating point precision
* missing optional fields
* empty metadata
* diagnostics detail order
* path-like values
* platform-specific path separators
* subprocess process IDs if present
* timing / duration fields if present
* raw response field ordering

Suggested float policy:

```text
round finite float scores to 6 decimal places
preserve null when score is absent
convert non-finite values to stable diagnostic form before snapshotting
```

### 4. Candidate ordering

Candidate snapshots must have stable ordering.

Recommended order:

1. rank if present
2. score descending if rank is absent
3. action string
4. original index as final fallback if needed

If current internal ordering is already meaningful, preserve it in production output, but snapshot normalization should still be deterministic.

### 5. Diagnostics stability

Diagnostics should be snapshot-normalized so that minor wording changes do not break unrelated tests when possible.

Preserve:

```text
status
code
message
details
```

Normalize:

* details key order
* list order where order is not semantically important
* exception class names if already exposed
* path separators

Do not hide actual invalid-response / warning status changes.

### 6. Add engine regression fixtures

Add deterministic engine snapshot fixtures, for example:

```text
packages/py-core/tests/fixtures/engine_snapshots/
```

Suggested cases:

```text
mock_decision
unavailable_engine
mortal_subprocess_simplified
mortal_subprocess_full
mortal_raw_ok
mortal_raw_aliases
mortal_raw_bad_candidate_warning
mortal_raw_invalid_response
```

Each case should contain:

```text
input.json
expected_snapshot.json
metadata.json
```

Where useful, the input can be either:

* raw EngineResult-like JSON
* raw Mortal-like response
* recording fixture containing engine artifacts

Keep all fixtures deterministic and offline.

### 7. Add CLI support

Extend `review_cli.py` with a snapshot command:

```bash
python -m mahjong_agent.review.review_cli engine-snapshot <recording_dir> --pretty
```

Optional fixture command:

```bash
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
```

The CLI should emit stable JSON.

Do not make the CLI depend on external engines.

### 8. Add tests

Add tests such as:

```text
packages/py-core/tests/test_engine_snapshot.py
packages/py-core/tests/test_engine_snapshot_cli.py
```

Cover:

* snapshot output is deterministic
* dictionary key order does not matter
* candidate ordering is stable
* score rounding is stable
* metadata normalization is stable
* diagnostics normalization is stable
* path separator normalization
* mock engine snapshot fixture
* unavailable engine snapshot fixture
* M22 simplified subprocess fixture snapshot
* M23 raw Mortal-like fixture snapshot
* warning response snapshot
* invalid response snapshot
* CLI JSON output
* CLI pretty output
* missing recording dir gives clear error
* review / regression / diff compatibility
* golden QA remains unchanged

### 9. Documentation

Add or update:

```text
docs/ENGINE_SNAPSHOTS.md
docs/RECORDING_REVIEW.md
docs/GOLDEN_QA.md
docs/ENGINE_ADAPTERS.md
docs/MORTAL_OUTPUT_MAPPING.md
docs/ARCHITECTURE.md
packages/py-core/README.md
```

Document:

* why engine snapshots exist
* what fields are preserved
* what fields are normalized
* how to update fixtures intentionally
* how snapshots relate to review / regression / diff / golden QA
* why this is not production Mortal integration

## Acceptance criteria

Run from repository root:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
```

Expected result:

```text
all tests pass
qa-golden ok: true
passed_count: 3
failed_count: 0
```

If the normal Windows managed shell hits the known WindowsApps Python login-session issue, rerun in elevated shell and record the elevated-shell result.

## Implementation notes

Prefer small pure functions.

Do not mutate existing review artifacts in place.

Snapshot normalization should be deterministic, local, and offline.

Do not change completed task files unless required by documentation index updates.

Do not weaken existing M18-M23 behavior to make snapshots pass.
