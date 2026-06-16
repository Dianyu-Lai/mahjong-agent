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

It also shows a small readable view model panel for round info, hands, dora,
discards, shanten, waits, ukeire, recommendation, and explanation. The raw JSON
output remains available for debugging.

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
