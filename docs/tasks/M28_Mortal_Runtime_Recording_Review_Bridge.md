# M28 Mortal Runtime Recording Review Bridge v0

## Current phase

The project now has:

```text
M21 EngineRequest / EngineResult contract
  -> M22 MortalSubprocessEngine JSONL transport
  -> M23 Mortal-like raw output normalization
  -> M24 stable engine snapshots
  -> M25 structured review issues
  -> M26 local runtime preflight and one-request smoke
  -> M27 redacted local wrapper profiles and saved reports
```

M28 verifies that a configured Mortal-compatible runtime can feed the existing
recording and review pipeline from a replay JSONL file.

## Task objective

Add a CLI-first bridge that runs a local replay through a M26/M27 runtime
config, records the session artifacts, and emits a structured report containing
review, regression, engine snapshots, structured issues, and a self-diff.

This is still local replay/debug tooling only. It must not implement live
capture, platform adapters, production Mortal integration, scoring, yaku
validation, or training generation.

## In scope

* Add a review-side module for runtime recording review.
* Run preflight before starting the engine.
* Replay a local mjai JSONL file through `MahjongSession`.
* Record `manifest.json`, `events.jsonl`, and `steps.jsonl` via
  `SessionRecorder`.
* Generate M18 review and regression outputs from the recording.
* Generate M24 engine snapshots from the recording.
* Collect M25 structured issues from the generated report.
* Add a no-op self-diff using M19 diff to prove compatibility.
* Support M27 redaction and report saving.
* Add CLI command:

```bash
python -m mahjong_agent.review.review_cli mortal-recording-review --config configs/mortal.local.json --replay examples/simple_round.jsonl --recording-root recordings --pretty
```

* Add deterministic fixture tests.
* Add optional manual runtime recording review hook that skips unless env config
  is present.
* Update documentation.

## Out of scope

Do not implement:

* real Mortal production integration
* Mortal weight downloading
* Mortal weight loading inside this project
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
* gameplay mistake detection
* discard quality judgment

## Expected new files

```text
packages/py-core/mahjong_agent/review/mortal_runtime_recording.py
packages/py-core/tests/test_mortal_runtime_recording.py
docs/MORTAL_RUNTIME_RECORDING_REVIEW.md
```

## Expected modified files

```text
docs/CURRENT_TASK.md
packages/py-core/mahjong_agent/review/review_cli.py
packages/py-core/pyproject.toml
docs/ARCHITECTURE.md
docs/RECORDING_REVIEW.md
docs/MORTAL_RUNTIME.md
docs/MORTAL_WRAPPER_PROFILE.md
packages/py-core/README.md
```

## Report shape

The report should include:

```text
ok
preflight
recording
review
regression
engine_snapshots
issues_summary
self_diff
events_applied
analysis_errors
```

If preflight fails, the report must be structured and must not start the
subprocess or create partial recording artifacts.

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
