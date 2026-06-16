# Web Debug Panel

This is a local development debug panel for manually exercising the FastAPI
session runtime. It is not the final product UI.

## Start backend

From the repository root:

```bash
cd packages/py-core
python -m mahjong_agent.api.app
```

## Start frontend

From the repository root:

```bash
cd apps/web-debug
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

The page can create an in-memory API session, send mjai event JSON, and render
the latest `SessionStepResult` JSON response.

Session creation includes debug engine selection for `mock`, `none`,
`mjai-process`, and `mortal`. `mock` is the safe default. Process-style engines
require a local command and can choose a `one-shot` or `persistent` lifecycle.
Persistent mode keeps one local mjai subprocess alive for the session and the
backend closes it on reset/delete. Process-style engines are only accepted by
the backend when it is started with:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.api.app
```

External engines are local/debug-only and do not enable live capture or any
platform adapter. Real Mortal binaries and model files remain user-provided and
are not required for tests.

Engine decisions are validated by the backend before the debug panel shows them
as recommendations. Invalid, unsupported, malformed, or unavailable external
engine output is ignored safely, while shanten, waits, ukeire, and other rule
analysis remain visible. The readable panel shows the engine guard status and
first warning, and the raw JSON includes the full `engine_validation`
diagnostics. This validation is structural only; it is not scoring, yaku
validation, full legal action generation, live capture, or production Mortal
inference.

Real Mortal smoke testing is handled by the backend CLI
`python -m mahjong_agent.engines.mortal_smoke_cli`, not by this debug panel.
That harness uses user-provided Mortal/mjai-compatible commands and the same
backend guardrails. It does not download models, manage weights, implement live
capture, or add platform integration.

The debug panel can also enable optional local session recording during session
creation. When enabled, the backend writes `manifest.json`, `events.jsonl`, and
`steps.jsonl` under the configured recording directory. The panel can fetch
recording info, finalize the recording, and export event or step JSONL through
the local API. This is a local debug aid only; it is not a database, cloud sync,
live capture, platform adapter, or production storage UI.

It also shows a small readable view model panel for round info, hands, dora,
discards, shanten, waits, ukeire, recommendation, engine guard status, and
explanation. The raw JSON output remains available for debugging.

The replay playback section can load a local backend-side mjai JSONL path, step
through events one at a time, and show the same readable view plus raw JSON.
Default path:

```text
examples/simple_round.jsonl
```

This uses the backend replay playback API and is still only a debug aid, not a
final review UI.

The realtime WebSocket section can connect to the selected session at
`/sessions/{session_id}/ws`. It shows connection status, the latest pushed
message type and sequence, and updates the readable view from pushed session
messages. HTTP controls remain the write path; the WebSocket is only a local
subscription layer, not a live-capture adapter.
