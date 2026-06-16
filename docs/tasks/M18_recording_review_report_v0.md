# M18: Recording Review and Regression Report v0

## Background

The project has completed M17: Session Recording and Replay Artifact Persistence.

Current stable chain:

```text
MjaiEvent
  -> MahjongSession.apply_event(event)
  -> TableState.update(event)
  -> Validator
  -> RealtimeAgent
  -> DecisionEngine boundary
  -> decision guardrails
  -> SessionStepResult
  -> HTTP JSON response
  -> WebSocket pushed update
  -> ViewModel / web-debug
  -> optional recording artifacts
```

M17 added local recording artifacts:

```text
recordings/
  <recording_id>/
    manifest.json
    events.jsonl
    steps.jsonl
```

Current capabilities include:

* replay playback
* event source abstraction
* FastAPI session runtime
* WebSocket push
* ViewModel output
* engine runtime config
* one-shot and persistent mjai subprocess engines
* Mortal local smoke harness
* decision guardrails
* local session recording
* event-only export compatible with existing replay loaders
* structured step logs with `SessionStepResult`, view output, and engine validation diagnostics

Current limitation:

* Recordings can be created and exported, but there is no first-class review/report layer.
* There is no CLI/API to summarize a recording.
* There is no deterministic regression check comparing `events.jsonl` replay output with recorded `steps.jsonl`.
* Future复盘分析 and 玩家训练题库 need a stable intermediate review artifact.
* We should not jump directly to full mistake detection, scoring, yaku validation, or training question generation.

## Goal

Add a v0 recording review and regression report layer.

This task should consume a recording directory and produce a structured review report.

The report should help answer:

1. What happened in this recording?
2. How many events/steps were recorded?
3. What was the shanten/wait/ukeire progression for the target actor?
4. What engine recommendations appeared?
5. Were any engine decisions invalid, unsupported, unavailable, or ignored by guardrails?
6. Can `events.jsonl` be replayed through the current pipeline?
7. Does replay output remain structurally compatible with the recorded steps?

This task is not full gameplay review.

This task is not scoring/yaku validation.

This task is not training question generation.

## Design Principles

* Recording artifacts are the input boundary.
* `events.jsonl` remains the canonical replay source.
* Review logic belongs in a new `review` boundary, not in `state` or `rules`.
* The review report should be deterministic and serializable.
* Do not mutate recordings during review.
* Do not require real Mortal.
* Do not require live capture.
* Keep this v0 structural and diagnostic.
* Preserve all existing tests.
* Do not modify completed task files.

## Required Work

### 1. Add review package

Add a new package/module such as:

```text
packages/py-core/mahjong_agent/review/
```

Suggested files:

```text
mahjong_agent/review/__init__.py
mahjong_agent/review/models.py
mahjong_agent/review/recording_review.py
mahjong_agent/review/regression.py
mahjong_agent/review/review_cli.py
```

Exact structure can follow existing style.

Suggested concepts:

```python
RecordingReviewReport
RecordingReviewSummary
ReviewStepSummary
EngineIssueSummary
RegressionCheckResult
ReviewError
```

The review package should be independent of FastAPI and web-debug.

### 2. Load recording artifacts

Implement a loader that reads:

```text
manifest.json
events.jsonl
steps.jsonl
```

from a recording directory.

Requirements:

* validate required files exist
* parse JSON safely
* return clear errors for missing/malformed artifacts
* preserve event order
* preserve step order
* avoid modifying source files
* support pathlib paths
* use existing recording models/helpers if available

### 3. Generate review summary

Generate a structured report from `steps.jsonl`.

The report should include at least:

```json
{
  "recording_id": "string",
  "session_id": "string",
  "actor": 0,
  "schema_version": 1,
  "event_count": 0,
  "step_count": 0,
  "engine": {},
  "shanten": {
    "first": null,
    "last": null,
    "min": null,
    "max": null,
    "changes": []
  },
  "waits": {
    "latest": [],
    "first_tenpai_step": null
  },
  "ukeire": {
    "latest_total": null,
    "max_total": null
  },
  "engine_decisions": {
    "usable_count": 0,
    "invalid_count": 0,
    "unsupported_count": 0,
    "unavailable_count": 0,
    "error_count": 0,
    "latest_recommendation": null
  },
  "issues": []
}
```

Exact field names may follow existing code style.

Keep the report small but useful.

### 4. Extract per-step summaries

For each recorded step, produce a compact step summary.

Suggested fields:

```json
{
  "sequence": 1,
  "event_type": "tsumo",
  "actor": 0,
  "shanten": 2,
  "waits": [],
  "ukeire_total": 0,
  "recommendation": null,
  "engine_validation_status": "valid",
  "issues": []
}
```

The extractor should tolerate missing fields because old or partial recordings may exist.

### 5. Add structural issue detection

Add lightweight issue detection.

Examples:

* malformed step record
* missing event
* missing result
* missing view
* missing engine validation when engine info suggests an engine was configured
* engine validation status is illegal / unsupported / unavailable / engine_error
* shanten value missing for actor when rule analysis exists
* event count and step count mismatch
* manifest count differs from actual file counts
* replay regression failed

Do not implement gameplay mistake judgment.

Do not say the player made a mistake.

Do not judge discard quality.

### 6. Add replay regression check

Implement a deterministic check that replays `events.jsonl` through the current pipeline.

The regression check should:

* use existing replay/session services where possible
* use a deterministic engine mode by default, preferably `none` or `mock`
* not require real Mortal
* compare structural counts:

  * replayed event count
  * produced step count
  * final actor hand if available
  * final shanten if available
* report pass/fail and diagnostics

This is not a byte-for-byte comparison requirement.

The purpose is to catch broken replay compatibility and major schema drift.

### 7. Add review CLI

Add a CLI entry point.

Suggested usage:

```bash
python -m mahjong_agent.review.review_cli summarize recordings/<recording_id>
```

Optional commands:

```bash
python -m mahjong_agent.review.review_cli regression recordings/<recording_id>
python -m mahjong_agent.review.review_cli report recordings/<recording_id> --pretty
```

Expected behavior:

* output JSON by default
* support `--pretty`
* non-zero exit for missing/malformed recording directory
* no real Mortal required
* clear error messages

### 8. Add optional API endpoints

If it fits the current FastAPI structure, add local debug endpoints:

```text
GET /recordings/{recording_id}/review
GET /recordings/{recording_id}/regression
```

or session-scoped alternatives if easier:

```text
GET /sessions/{session_id}/recording/review
GET /sessions/{session_id}/recording/regression
```

Keep this minimal.

Requirements:

* endpoints must be local/debug oriented
* missing recording returns clear HTTP error
* existing session APIs remain compatible

If adding generic `/recordings/{recording_id}` lookup is awkward because the API does not yet manage a global recording store, prefer session-scoped endpoints.

### 9. Update web-debug minimally

If API endpoints are added, update `apps/web-debug` to show:

* review summary button
* regression check button
* latest review JSON/raw output

Keep this debug-only.

Do not polish product UI.

Do not add charts.

### 10. Add tests

Add backend tests for:

1. loading a valid recording directory
2. missing manifest returns clear error
3. malformed steps JSONL returns clear error
4. review report includes event/step counts
5. review report includes shanten summary
6. review report includes latest waits if available
7. review report includes engine validation counts
8. invalid engine fake bot recording produces issue summary
9. manifest count mismatch is detected
10. events.jsonl replay regression passes for a valid recording
11. regression failure is reported clearly for malformed events
12. review CLI outputs JSON
13. review CLI `--pretty` works if implemented
14. optional API endpoint returns review summary if implemented
15. optional API endpoint returns regression result if implemented
16. existing recording tests still pass
17. WebSocket/API/session behavior remains compatible
18. web-debug build passes if frontend is touched

Use `tmp_path`.

Do not require real Mortal.

### 11. Documentation update

Update current docs only:

```text
docs/ARCHITECTURE.md
packages/py-core/README.md
apps/web-debug/README.md
docs/SESSION_RECORDING.md
```

Optionally add a focused doc:

```text
docs/RECORDING_REVIEW.md
```

Document:

* review report purpose
* input artifact layout
* summary fields
* issue detection scope
* replay regression check
* CLI usage
* API usage if implemented
* this is not full mistake detection
* this is not scoring/yaku validation
* this is not training question generation

Do not modify completed task files.

## Non-goals

Do not implement:

* full mistake detection
* discard quality judgment
* training question generation
* scoring
* yaku validation
* agari validation
* full legal action generation
* live capture
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* OCR
* Tauri
* polished UI
* charts
* database persistence
* cloud sync
* authentication
* distributed runtime
* Redis/pubsub
* LangChain or any agent framework

## Acceptance Criteria

The task is complete when:

1. Existing tests still pass.
2. New review tests pass.
3. `python -m pytest` passes.
4. A recording directory can be loaded.
5. A structured review report can be generated.
6. Review report includes event/step counts.
7. Review report includes shanten/waits/ukeire summaries when available.
8. Review report includes engine validation issue counts.
9. Structural issues are reported without gameplay judgment.
10. `events.jsonl` replay regression can be run.
11. Review CLI works with JSON output.
12. No real Mortal binary is required.
13. No review logic leaks into `state` or `rules`.
14. Existing session recording remains compatible.
15. Completed task files are not modified.

## Suggested Manual Verification

From `packages/py-core`:

```bash
python -m pytest
```

Create a recording if session CLI recording exists:

```bash
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl \
  --actor 0 \
  --engine mock \
  --record recordings
```

Review a recording:

```bash
python -m mahjong_agent.review.review_cli summarize recordings/<recording_id> --pretty
```

Run regression check:

```bash
python -m mahjong_agent.review.review_cli regression recordings/<recording_id> --pretty
```

Replay exported events:

```bash
python -m mahjong_agent.replay.agent_analyze recordings/<recording_id>/events.jsonl --actor 0 --engine mock
```

If frontend is touched:

```bash
cd apps/web-debug
npm install
npm run build
```

## Implementation Notes

Preferred structure:

```text
recording artifacts
  -> review loader
  -> review summarizer
  -> regression checker
  -> CLI/API/debug output
```

Avoid this:

```text
review
  -> mutates recording files
```

Avoid this:

```text
review
  -> implements player mistake judgment
```

Avoid this:

```text
state/rules
  -> knows review exists
```

Keep M18 focused on artifact review and regression diagnostics.
