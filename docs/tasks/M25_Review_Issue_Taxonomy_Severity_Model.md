# M25: Review Issue Taxonomy and Severity Model v0

## Goal

Introduce a stable, structured issue model for review / regression / diff / golden QA / engine snapshot outputs.

M25 should convert current scattered warnings, validation messages, diagnostics-derived issues, artifact errors, and regression problems into a machine-readable taxonomy:

```text id="u6cqut"
category
severity
code
message
details
source
location
```

The goal is to make review reports and downstream tooling depend on stable issue codes instead of fragile natural-language messages.

## Background

The project already has:

* M18 recording review and regression report
* M19 review diff and baseline comparison
* M20 golden QA harness
* M21 engine adapter contract
* M22 Mortal subprocess adapter
* M23 Mortal-like raw output normalization
* M24 engine decision snapshot stability and regression fixtures

Current risk:

Review / regression / diff / QA outputs may contain warning-like or error-like information in multiple shapes. Future UI, review diff, training case extraction, and engine regression checks need stable structured issue fields.

M25 should add a taxonomy layer without rewriting completed review logic.

## Non-goals

Do not implement:

* real Mortal production integration
* Mortal weight loading
* Mortal weight downloading
* direct Mortal import or vendoring
* platform adapters
* Mahjong Soul / Tenhou integration
* browser capture
* live capture
* scoring
* yaku validation
* frontend UI
* training question generation
* large review algorithm rewrite
* behavioral policy recommendation logic

## Scope

### 1. Add structured issue model

Add a module such as:

```text id="mawu67"
packages/py-core/mahjong_agent/review/issues.py
```

Suggested public types:

```python id="g527vq"
IssueSeverity
IssueCategory
ReviewIssue
IssueLocation
IssueSource
```

Suggested severity values:

```text id="59b7ed"
info
warning
error
```

Suggested category values:

```text id="i8e2fd"
recording
replay
state
review
regression
diff
engine
snapshot
fixture
cli
unknown
```

Suggested stable issue shape:

```json id="izeg0r"
{
  "severity": "warning",
  "category": "engine",
  "code": "engine.invalid_response",
  "message": "Engine returned an invalid response.",
  "details": {
    "engine_name": "mortal_subprocess"
  },
  "source": {
    "component": "review",
    "name": "engine_validation"
  },
  "location": {
    "event_index": 3,
    "step_index": 3,
    "actor": 0
  }
}
```

All fields should be JSON-serializable and deterministic.

### 2. Define stable issue codes

Add constants or helper constructors for stable issue codes.

Initial code groups may include:

```text id="i3q1td"
recording.missing_artifact
recording.malformed_artifact
recording.manifest_count_mismatch
recording.invalid_manifest
replay.event_error
replay.state_error
review.missing_step
review.unexpected_step
regression.step_mismatch
regression.event_mismatch
regression.actor_mismatch
regression.engine_validation_changed
diff.issue_count_changed
diff.engine_invalid_increased
engine.unavailable
engine.timeout
engine.process_exit
engine.broken_pipe
engine.malformed_json
engine.invalid_response
engine.warning
snapshot.changed
snapshot.invalid_fixture
fixture.missing_file
fixture.invalid_case
cli.invalid_args
unknown.issue
```

Do not overfit to future features. Keep the initial taxonomy small but extensible.

### 3. Add conversion helpers

Add pure helper functions that convert existing outputs into structured issues without breaking old report fields.

Suggested APIs:

```python id="ng41b0"
issue_to_dict(issue: ReviewIssue) -> dict[str, Any]

issue_from_dict(value: Mapping[str, Any]) -> ReviewIssue

normalize_issue(value: Mapping[str, Any] | ReviewIssue) -> dict[str, Any]

make_issue(
    *,
    severity: IssueSeverity | str,
    category: IssueCategory | str,
    code: str,
    message: str,
    details: Mapping[str, Any] | None = None,
    source: Mapping[str, Any] | None = None,
    location: Mapping[str, Any] | None = None,
) -> ReviewIssue

collect_review_issues(report: Mapping[str, Any] | Any) -> list[ReviewIssue]

collect_regression_issues(report: Mapping[str, Any] | Any) -> list[ReviewIssue]

collect_diff_issues(report: Mapping[str, Any] | Any) -> list[ReviewIssue]
```

The helpers must be deterministic and must not require external engines.

### 4. Integrate with review report output

Where feasible, add a structured issue list to review outputs while preserving existing fields.

Suggested new field:

```text id="4ry5ih"
issues
```

Rules:

* Do not remove old warning / validation fields.
* Do not rename existing public fields unless tests already allow it.
* Existing M18-M24 tests should continue to pass.
* New `issues` field should be additive and stable.
* If full integration is risky, first add issue generation through CLI/helper functions and document that old fields remain canonical for backward compatibility.

### 5. Integrate engine diagnostics

Map engine diagnostics and engine validation into structured issues.

Examples:

```text id="w8zlbg"
EngineDiagnostics.status == "ok" -> no issue
EngineDiagnostics.status == "warning" -> severity warning, category engine
EngineDiagnostics.status == "invalid_response" -> severity error, category engine
timeout / process_exit / broken_pipe / malformed_json -> severity error
unavailable external engine -> severity warning or error depending on current behavior
```

Preserve diagnostic details in `details`.

Do not change M21-M24 engine behavior just to fit the issue model.

### 6. Integrate snapshot QA and golden QA

Add structured issues to M20/M24 QA outputs where appropriate.

Examples:

```text id="yok219"
invalid golden fixture -> fixture.invalid_case
missing fixture dir -> fixture.missing_file
engine snapshot mismatch -> snapshot.changed
invalid snapshot fixture -> snapshot.invalid_fixture
```

Do not change the success criteria of existing QA commands.

### 7. Add CLI support

Extend `review_cli.py` with a structured issue command:

```bash id="kb8qxn"
python -m mahjong_agent.review.review_cli issues <recording_dir> --pretty
```

Optional report-file command:

```bash id="ftu2kh"
python -m mahjong_agent.review.review_cli issues-report <report.json> --pretty
```

The CLI output should be stable JSON.

Suggested output shape:

```json id="m6g54c"
{
  "ok": true,
  "recording_dir": "...",
  "issue_count": 2,
  "error_count": 1,
  "warning_count": 1,
  "info_count": 0,
  "issues": []
}
```

Normalize paths to be stable across Windows and POSIX where possible.

### 8. Add deterministic fixtures

Add fixtures such as:

```text id="nofwva"
packages/py-core/tests/fixtures/review_issues/
```

Suggested cases:

```text id="tc8hj3"
valid_no_issues
missing_artifact
manifest_count_mismatch
engine_warning
engine_invalid_response
regression_mismatch
snapshot_changed
invalid_fixture
```

Each case may contain:

```text id="lvdwhz"
input.json
expected_issues.json
metadata.json
```

Keep fixtures deterministic and offline.

### 9. Add tests

Add tests such as:

```text id="f5cvpo"
packages/py-core/tests/test_review_issues.py
packages/py-core/tests/test_review_issues_cli.py
```

Cover:

* issue dataclass / enum serialization
* stable issue code validation
* severity validation
* category validation
* issue normalization key ordering
* details normalization
* source normalization
* location normalization
* engine diagnostics to issue mapping
* review report issue collection
* regression report issue collection
* diff report issue collection
* fixture issue snapshots
* CLI JSON output
* CLI pretty output
* missing recording dir clear error
* backward compatibility with old report fields
* golden QA still passes
* engine snapshot QA still passes

### 10. Documentation

Add or update:

```text id="p0u88h"
docs/REVIEW_ISSUES.md
docs/RECORDING_REVIEW.md
docs/GOLDEN_QA.md
docs/ENGINE_SNAPSHOTS.md
docs/ENGINE_ADAPTERS.md
docs/ARCHITECTURE.md
packages/py-core/README.md
```

Document:

* issue schema
* severity model
* category model
* stable issue codes
* backward compatibility with existing report fields
* how issue codes should be used by future UI / diff / training extraction
* how to add new issue codes
* why issue messages are not the stable API

## Acceptance criteria

Run from repository root:

```bash id="ljh01b"
cd packages/py-core
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
```

Expected result:

```text id="m3doba"
all tests pass
qa-golden ok: true
qa-engine-snapshots ok: true
```

If the normal Windows managed shell hits the known WindowsApps Python login-session issue, rerun in elevated shell and record the elevated-shell result.

## Implementation notes

Prefer additive integration.

Prefer pure functions.

Keep the taxonomy small and stable.

Do not make natural-language message text the primary API.

Do not weaken existing review / regression / diff / golden QA behavior to make M25 pass.

Do not modify completed task files except for documentation index updates when necessary.
