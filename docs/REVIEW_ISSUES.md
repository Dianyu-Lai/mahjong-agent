# Review Issue Taxonomy

M25 adds a stable structured issue taxonomy for review-related output.

Implementation:

```text
packages/py-core/mahjong_agent/review/issues.py
```

This layer is additive. Existing review, regression, diff, QA, diagnostics, and
validation fields remain available. Future UI, diff, and training extraction
work should depend on stable issue codes, not natural-language messages.

## Schema

Each structured issue is JSON-compatible:

```json
{
  "severity": "warning",
  "category": "engine",
  "code": "engine.invalid_response",
  "message": "Engine returned an invalid response.",
  "details": {},
  "source": {
    "component": "review",
    "name": "engine_validation"
  },
  "location": {
    "event_index": 3,
    "step_index": 3,
    "sequence": 3,
    "actor": 0,
    "path": null
  }
}
```

Dictionary keys are emitted in stable order. Details, source, and location
payloads are normalized so they remain deterministic across platforms.

## Severity

```text
info
warning
error
```

`info` is a useful note. `warning` means processing continued with degraded or
suspicious output. `error` means invalid or failed output that QA/regression
should treat as a failure.

## Categories

```text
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

## Initial Codes

The initial stable code set is intentionally small:

```text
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
engine.external_not_enabled
engine.executable_missing
engine.executable_not_file
engine.cwd_missing
engine.weights_missing
engine.invalid_timeout
engine.smoke_failed
engine.warning
snapshot.changed
snapshot.invalid_fixture
fixture.missing_file
fixture.invalid_case
cli.invalid_args
unknown.issue
```

Add new codes only when existing codes cannot represent the behavior. Keep
codes machine-readable and stable.

## CLI

From `packages/py-core`:

```bash
python -m mahjong_agent.review.review_cli issues recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli issues-report report.json --pretty
```

Output:

```json
{
  "ok": true,
  "issue_count": 0,
  "error_count": 0,
  "warning_count": 0,
  "info_count": 0,
  "issues": []
}
```

`issues` loads a recording directory, then collects issues from review,
regression, and engine diagnostics. `issues-report` maps a saved review,
regression, diff, report, engine result, golden QA, or engine snapshot QA JSON
object into structured issues.

## Engine Diagnostics

`EngineDiagnostics.status == "ok"` produces no issue.

Warnings produce:

```text
severity=warning
category=engine
code=engine.warning
```

Invalid responses, malformed JSON, timeouts, broken pipes, and process exits
produce engine error issues with stable codes. The original diagnostic fields
remain in existing reports.

M26 local Mortal runtime preflight and smoke commands also use engine issue
codes for setup failures:

```text
engine.external_not_enabled
engine.executable_missing
engine.executable_not_file
engine.cwd_missing
engine.weights_missing
engine.invalid_timeout
engine.smoke_failed
```

These codes describe local harness setup or smoke-test failures only. They do
not mean the project has loaded or validated real Mortal model behavior.

## Fixtures

Deterministic issue fixtures live under:

```text
packages/py-core/tests/fixtures/review_issues/
```

Each fixture contains:

```text
input.json
expected_issues.json
metadata.json
```

Expected files should assert stable issue codes and severity/category fields.
Do not rely on message text as the primary API.

## Non-goals

The taxonomy does not implement real Mortal integration, model weight
management, platform adapters, live capture, scoring, yaku validation, frontend
UI, training generation, or broad gameplay review logic.
