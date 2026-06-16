# M17: Session Recording and Replay Artifact Persistence

## Background

The project has completed M16: Real Mortal Local Smoke Test Harness.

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
```

Current capabilities include:

* local replay playback
* manual event source
* replay event source
* FastAPI session runtime
* WebSocket session subscription
* ViewModel output
* mock / none / mjai-process / mortal engine runtime config
* one-shot and persistent mjai subprocess engines
* external engine guardrails
* local Mortal smoke harness
* fake bot fixtures and tests

Current limitation:

* A session can be analyzed live, but there is no formal local recording artifact.
* Replay input exists as mjai JSONL, but analysis outputs are not persisted in a structured way.
* Debug sessions cannot yet be exported as:

  * event-only replay JSONL
  * event + analysis step JSONL
  * manifest metadata
* Future复盘分析 and 玩家训练题库 will need stable recorded artifacts.
* Future live capture adapters will also need a deterministic recording boundary.

## Goal

Add a local session recording and replay artifact persistence layer.

The goal is to record session activity into deterministic local files that can later be used for:

1. replay reproduction
2. debugging engine behavior
3. regression tests
4. future review analysis
5. future training-question extraction

This task must stay local and file-based.

Do not implement a database.

Do not implement cloud sync.

Do not implement live capture.

Do not implement Mahjong Soul/Tenhou adapters.

## Design Principles

* mjai event history remains the canonical replay input.
* Recording belongs in a service/recording boundary, not in `state` or `rules`.
* Recording should not change analysis behavior.
* Recording should be optional.
* Recording output should be deterministic and testable.
* Existing replay JSONL compatibility should be preserved.
* Avoid storing secrets, environment variables, or subprocess command env values.
* Preserve existing tests.
* Do not modify completed task files.

## Required Work

### 1. Add recording package

Add a new package/module such as:

```text
packages/py-core/mahjong_agent/recording/
```

Suggested files:

```text
mahjong_agent/recording/__init__.py
mahjong_agent/recording/models.py
mahjong_agent/recording/session_recorder.py
mahjong_agent/recording/store.py
```

Exact structure can follow existing code style.

Suggested concepts:

```python
RecordingManifest
RecordedEvent
RecordedStep
SessionRecorder
RecordingStore
RecordingError
```

The recorder should support:

* start recording
* record applied mjai event
* record `SessionStepResult`
* record readable view if already available
* record engine info and validation summary
* finalize recording
* export event-only JSONL
* export step JSONL
* write a manifest file

Keep the implementation small and explicit.

### 2. Define local artifact layout

Use a deterministic file layout.

Suggested layout:

```text
recordings/
  <recording_id>/
    manifest.json
    events.jsonl
    steps.jsonl
```

Where:

#### `manifest.json`

Should include safe metadata such as:

```json
{
  "recording_id": "string",
  "session_id": "string",
  "actor": 0,
  "created_at": "ISO timestamp",
  "ended_at": "ISO timestamp or null",
  "event_count": 0,
  "step_count": 0,
  "engine": {
    "kind": "mock"
  },
  "schema_version": 1
}
```

Do not include secrets or full environment variables.

#### `events.jsonl`

Each line should be an mjai event JSON object, compatible with existing replay readers where possible.

#### `steps.jsonl`

Each line should contain a structured step record.

Suggested shape:

```json
{
  "sequence": 1,
  "event": {},
  "result": {},
  "view": {},
  "engine_validation": {},
  "created_at": "ISO timestamp"
}
```

The exact shape can use existing serializers, but it must be stable and covered by tests.

### 3. Add recording integration to session runtime

Integrate recording at the service layer.

Possible locations:

```text
packages/py-core/mahjong_agent/services/session.py
packages/py-core/mahjong_agent/services/session_manager.py
```

Expected behavior:

* recording is optional
* when enabled, each successful `apply_event` records:

  * raw mjai event
  * serialized `SessionStepResult`
  * optional ViewModel output if available
* session reset records a reset marker or finalizes old recording, whichever is cleaner
* session delete finalizes/flushes recording if active
* recording failure should not corrupt `TableState`
* if recording fails, return or expose a clear diagnostic

Do not put recording logic into `TableState`.

Do not put recording logic into `RuleAnalyzer`.

### 4. Add API support for local recording

Extend FastAPI in a backward-compatible way.

Possible session create request:

```json
{
  "actor": 0,
  "engine": {
    "kind": "mock"
  },
  "recording": {
    "enabled": true
  }
}
```

Optional directory override:

```json
{
  "recording": {
    "enabled": true,
    "directory": "recordings"
  }
}
```

Requirements:

* old session creation requests remain compatible
* recording disabled by default
* default recording directory should be local and predictable
* arbitrary directory writing should be guarded if necessary
* API response should include safe recording info when enabled

Suggested API additions:

```text
GET /sessions/{session_id}/recording
GET /sessions/{session_id}/recording/events
GET /sessions/{session_id}/recording/steps
POST /sessions/{session_id}/recording/finalize
```

Exact endpoint names may follow existing API style.

Requirements:

* event export returns event-only data compatible with replay
* step export returns structured analysis logs
* missing or disabled recording returns clear HTTP error
* existing session/event/replay/WebSocket APIs remain compatible

### 5. Add CLI support

Add local CLI support if clean.

Possible module:

```text
packages/py-core/mahjong_agent/recording/recording_cli.py
```

or extend existing CLIs.

Useful commands:

```bash
python -m mahjong_agent.recording.recording_cli inspect recordings/<recording_id>
python -m mahjong_agent.recording.recording_cli export-events recordings/<recording_id>
python -m mahjong_agent.recording.recording_cli export-steps recordings/<recording_id>
```

Also consider adding flags to existing CLIs:

```bash
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock --record recordings
```

Do this only if it fits current CLI style.

### 6. Update web-debug

Update `apps/web-debug` minimally.

Add debug controls for:

* enable recording when creating a session
* display recording status/info
* finalize recording
* show or copy events JSONL if API supports it
* show or copy steps JSONL if API supports it

Keep this as debug UI only.

Do not polish product UI.

Existing controls must continue to work:

* session create/list/get/reset/delete
* manual event apply
* replay load/next/reset
* WebSocket subscribe
* engine config

### 7. Add tests

Add backend tests for:

1. session recording disabled by default
2. creating a session with recording enabled creates manifest/events/steps files
3. applying an event writes one event line
4. applying an event writes one step line
5. event JSONL can be replayed by existing replay loader/runner
6. step JSONL includes engine validation info
7. recording with mock engine works
8. recording with none engine works
9. recording with invalid external fake bot records validation diagnostics
10. replay next records applied events and steps
11. reset/finalize behavior is deterministic
12. delete closes/finalizes recording safely
13. recording export API returns events JSONL
14. recording export API returns steps JSONL
15. missing/disabled recording API returns clear error
16. WebSocket behavior remains compatible
17. web-debug build still passes if frontend is touched

Use `tmp_path` for tests.

Do not require real Mortal.

Do not rely on fixed absolute paths.

### 8. Documentation update

Update current docs only:

```text
docs/ARCHITECTURE.md
packages/py-core/README.md
apps/web-debug/README.md
```

Optionally add a focused doc:

```text
docs/SESSION_RECORDING.md
```

Document:

* recording artifact layout
* `manifest.json`
* `events.jsonl`
* `steps.jsonl`
* how to enable recording
* how to replay event-only JSONL
* how guardrail diagnostics appear in step logs
* recording is local/debug-oriented
* no database or cloud sync
* no live capture or platform adapter is implemented

Do not modify completed task files.

## Non-goals

Do not implement:

* database persistence
* cloud sync
* user accounts
* authentication
* production storage management
* live capture
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* OCR
* Tauri
* scoring
* yaku validation
* agari validation
* full legal action generator
* training question generation
* polished UI
* distributed runtime
* Redis/pubsub
* LangChain or any agent framework

## Acceptance Criteria

The task is complete when:

1. Existing tests still pass.
2. New recording tests pass.
3. `python -m pytest` passes.
4. Recording is disabled by default.
5. Recording can be enabled for a local session.
6. Enabled recording writes `manifest.json`, `events.jsonl`, and `steps.jsonl`.
7. `events.jsonl` is compatible with existing replay flow.
8. `steps.jsonl` contains structured analysis and engine validation diagnostics.
9. API can expose safe recording info and exports.
10. web-debug can enable recording and show recording info if frontend is updated.
11. Recording failure does not corrupt `TableState`.
12. No real Mortal binary is required.
13. No recording logic leaks into `state` or `rules`.
14. Completed task files are not modified.

## Suggested Manual Verification

From `packages/py-core`:

```bash
python -m pytest
```

Session CLI recording if implemented:

```bash
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl \
  --actor 0 \
  --engine mock \
  --record recordings
```

Inspect recording if CLI is implemented:

```bash
python -m mahjong_agent.recording.recording_cli inspect recordings/<recording_id>
python -m mahjong_agent.recording.recording_cli export-events recordings/<recording_id>
python -m mahjong_agent.recording.recording_cli export-steps recordings/<recording_id>
```

Replay exported events:

```bash
python -m mahjong_agent.replay.agent_analyze recordings/<recording_id>/events.jsonl --actor 0 --engine mock
```

Web debug if frontend is touched:

```bash
cd apps/web-debug
npm install
npm run build
npm run dev
```

Then:

1. create a session with recording enabled
2. apply manual events
3. load replay
4. step replay
5. confirm recording info updates
6. export events
7. export steps
8. replay exported events through existing replay CLI

## Implementation Notes

Preferred structure:

```text
recording/
  -> owns artifact schema and file writes

services/session.py or session manager
  -> calls recorder after successful event application

api/
  -> exposes recording config and export endpoints

web-debug
  -> toggles recording and displays export/debug info
```

Avoid this:

```text
state/rules
  -> knows recording exists
```

Avoid this:

```text
recording
  -> changes analysis behavior
```

Avoid this:

```text
recording
  -> stores secrets or environment variables
```

The recording layer should make future replay review and training-question extraction possible without changing the core event pipeline.
