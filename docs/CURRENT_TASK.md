# Current Task: M25 Review Issue Taxonomy and Severity Model v0

## Current phase

The project currently has the following offline backend chain:

```text id="xh3u29"
mjai events
  -> state / replay
  -> event source abstraction
  -> recording artifacts
  -> review report
  -> regression check
  -> review diff
  -> golden QA
  -> engine adapter contract
  -> mock / unavailable engine
  -> Mortal subprocess transport
  -> Mortal-like raw output normalization
  -> engine snapshot stability / regression fixtures
```

M18 introduced recording review and regression reports.

M19 introduced review diff and baseline comparison.

M20 introduced golden QA.

M21 introduced the stable engine adapter contract.

M22 introduced Mortal subprocess transport.

M23 introduced Mortal-like raw output normalization.

M24 introduced engine decision snapshot stability and regression fixtures.

M25 now introduces a stable structured issue taxonomy and severity model.

## Task objective

Add a deterministic issue model for review-related outputs:

```text id="niqm8a"
review / regression / diff / golden QA / engine snapshot messages
  -> structured ReviewIssue taxonomy
```

The goal is to detect and classify problems using stable machine-readable issue codes instead of relying on natural-language warning text.

## In scope

* Add a structured issue model.
* Add stable severity values.
* Add stable category values.
* Add stable issue codes.
* Add issue serialization / normalization helpers.
* Add helpers to collect issues from review / regression / diff outputs.
* Add engine diagnostics to issue mapping.
* Add additive issue output to review-related reports or CLI outputs where safe.
* Add CLI support for listing issues from a recording or report.
* Add deterministic issue fixtures.
* Add unit and CLI tests.
* Update documentation.

## Out of scope

Do not implement:

* real Mortal production integration
* Mortal model weight loading
* Mortal weight downloading
* direct Mortal import
* AGPL Mortal vendoring
* platform adapters
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* live capture
* scoring
* yaku validation
* frontend UI
* training question generation
* large review algorithm rewrite

## Expected new files

Likely new files:

```text id="y9re06"
packages/py-core/mahjong_agent/review/issues.py
packages/py-core/tests/test_review_issues.py
packages/py-core/tests/test_review_issues_cli.py
packages/py-core/tests/fixtures/review_issues/
docs/REVIEW_ISSUES.md
```

## Expected modified files

Likely modified files:

```text id="g3ig5f"
packages/py-core/mahjong_agent/review/review_cli.py
docs/RECORDING_REVIEW.md
docs/GOLDEN_QA.md
docs/ENGINE_SNAPSHOTS.md
docs/ENGINE_ADAPTERS.md
docs/ARCHITECTURE.md
packages/py-core/README.md
```

## Stable issue shape

Suggested issue schema:

```json id="e5dyc3"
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

## Severity model

Use:

```text id="b3os32"
info
warning
error
```

Meaning:

```text id="2vawav"
info: useful structured note, not a failure
warning: suspicious or degraded result, but processing can continue
error: invalid or failed result that should be treated as a failure by QA / regression
```

## Category model

Use an initial small taxonomy:

```text id="dyyaec"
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

## Initial issue codes

Suggested initial codes:

```text id="rzx65a"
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

The exact set can be adjusted during implementation, but issue codes must be stable, machine-readable strings.

## Compatibility rules

* Additive changes are preferred.
* Do not remove old warning / validation / diagnostics fields.
* Do not make message text the stable API.
* Existing M18-M24 tests should continue to pass.
* Existing CLI behavior should remain compatible.
* New issue fields and issue CLI output should be deterministic JSON.

## CLI target

Add:

```bash id="tsk6w5"
python -m mahjong_agent.review.review_cli issues <recording_dir> --pretty
```

Optional:

```bash id="0zi43x"
python -m mahjong_agent.review.review_cli issues-report <report.json> --pretty
```

Suggested output:

```json id="kgh5xm"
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

## Validation commands

Run from repository root:

```bash id="c3w8ze"
cd packages/py-core
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
```

Expected result:

```text id="5n3pgf"
all tests pass
qa-golden ok: true
qa-engine-snapshots ok: true
```

If the normal Windows managed shell hits the known WindowsApps Python login-session issue, rerun in elevated shell and record the elevated-shell result.

## Current known baseline

Before M25:

```text id="18yyus"
python -m pytest
347 passed, 1 skipped
```

`qa-golden --pretty`:

```text id="lt8kp3"
normal managed shell: known WindowsApps Python login-session issue
elevated shell: ok=true, passed_count=3, failed_count=0
```
