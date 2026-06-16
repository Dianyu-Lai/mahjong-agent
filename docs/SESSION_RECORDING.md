# Session Recording Artifacts

M17 adds optional local file-based session recording. Recording is disabled by
default and is intended for replay reproduction, debugging, regression tests,
and future review/training pipelines.

Recording does not implement a database, cloud sync, live capture, platform
adapter, scoring, yaku validation, training question generation, or production
storage management.

## Layout

```text
recordings/
  <recording_id>/
    manifest.json
    events.jsonl
    steps.jsonl
```

## `manifest.json`

The manifest contains safe metadata:

```json
{
  "recording_id": "string",
  "session_id": "string",
  "actor": 0,
  "created_at": "ISO timestamp",
  "ended_at": null,
  "event_count": 0,
  "step_count": 0,
  "engine": {"kind": "mock"},
  "schema_version": 1
}
```

It intentionally omits secrets, environment variables, and subprocess command
environment data.

## `events.jsonl`

Each line is one mjai event JSON object. This file is compatible with existing
replay loaders.

Replay exported events:

```bash
cd packages/py-core
python -m mahjong_agent.replay.agent_analyze ../../recordings/<recording_id>/events.jsonl --actor 0 --engine mock
```

Adjust the path according to where the recording directory was created.

## `steps.jsonl`

Each line contains structured output for one applied event:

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

`result` uses the existing `SessionStepResult` serializer. `view` uses the
readable session view model. `engine_validation` contains M15 guardrail
diagnostics when an engine was configured.

## Enable Recording

FastAPI session creation:

```json
{
  "actor": 0,
  "engine": {"kind": "mock"},
  "recording": {
    "enabled": true,
    "directory": "recordings"
  }
}
```

Recording API:

```text
GET  /sessions/{session_id}/recording
GET  /sessions/{session_id}/recording/events
GET  /sessions/{session_id}/recording/steps
POST /sessions/{session_id}/recording/finalize
```

Session reset finalizes the active recording. Session delete finalizes before
cleanup.

## CLI

```bash
python -m mahjong_agent.recording.recording_cli inspect recordings/<recording_id>
python -m mahjong_agent.recording.recording_cli export-events recordings/<recording_id>
python -m mahjong_agent.recording.recording_cli export-steps recordings/<recording_id>
```

The CLI reads existing artifacts only. It does not create sessions or mutate
recordings.
