# M10: Realtime Transport Layer with WebSocket

## Background

The project has completed M9: Event Source Abstraction and Replay Playback.

Current working chain:

```text
MjaiEvent
  -> MahjongSession.apply_event(event)
  -> TableState.update(event)
  -> Validator
  -> RealtimeAgent
  -> SessionStepResult
  -> API JSON response + ViewModel
```

Current local backend already supports:

* FastAPI app
* in-memory SessionManager
* session create/list/get/apply_event/reset/delete
* replay playback endpoints:

  * POST /sessions/{session_id}/replay/load
  * POST /sessions/{session_id}/replay/next
  * POST /sessions/{session_id}/replay/reset
* web-debug panel with replay load/next/reset
* ViewModel response for readable frontend display

The next task is to add a local realtime transport layer using WebSocket.

This task must not implement live capture, Mahjong Soul adapter, Tenhou adapter, real Mortal protocol, Tauri, scoring, yaku validation, or polished production UI.

## Goal

Add a WebSocket-based realtime subscription layer so the frontend can subscribe to a session and receive pushed updates whenever that session changes.

This is a transport-layer task only.

HTTP remains the canonical write path for now.

WebSocket should be used for server-to-client realtime updates, not as a replacement for the existing HTTP event/replay/session APIs.

## Design Principles

* Keep the core event chain mjai-event based.
* Do not put platform-specific logic into state/rules/agent.
* Do not modify completed task files.
* Preserve all existing tests.
* Keep the implementation deterministic and easy to test.
* Avoid introducing LangChain or any agent framework.
* Avoid implementing real Mortal integration in this task.
* Avoid changing the meaning of existing API responses.
* WebSocket should observe and broadcast `SessionStepResult` / ViewModel outputs, not create a separate analysis path.

## Required Backend Work

### 1. Add WebSocket session subscription endpoint

Add a WebSocket endpoint under the existing FastAPI app.

Recommended endpoint:

```text
GET /sessions/{session_id}/ws
```

Behavior:

* Client connects to a specific session.
* If the session does not exist, close the WebSocket with an appropriate close code or send an error message and close.
* On successful connection, immediately send a session snapshot message.
* When the same session receives new events through HTTP or replay playback, broadcast the new result to all connected clients for that session.
* Multiple clients may subscribe to the same session.
* Clients subscribed to other sessions must not receive this session’s messages.

### 2. Add connection manager

Create a small WebSocket connection manager.

Suggested location:

```text
packages/py-core/mahjong_agent/api/ws.py
```

or another clean API-layer module.

The manager should support:

* connect session client
* disconnect session client
* broadcast to all clients of one session
* safe cleanup of disconnected clients
* no dependency on frontend code

Do not place this manager in `state`, `rules`, or `agent`.

### 3. Define server message shape

Use a simple structured JSON message format.

Recommended shape:

```json
{
  "type": "session_snapshot",
  "session_id": "string",
  "sequence": 0,
  "data": {
    "session": "...",
    "view": "..."
  }
}
```

Recommended message types:

```text
session_snapshot
session_step
session_reset
session_deleted
replay_loaded
replay_reset
error
```

Exact internal structure may follow existing API response serializers, but every WebSocket message must have:

* `type`
* `session_id`
* `sequence`
* `data`

Sequence should be monotonic per session within the current process lifetime.

Keep this simple. It does not need persistence.

### 4. Broadcast after existing HTTP mutations

Add broadcast calls after successful state-changing API operations.

At minimum:

* applying an event through HTTP
* resetting a session
* deleting a session
* loading replay
* stepping replay next
* resetting replay

Expected examples:

```text
POST /sessions/{session_id}/event
  -> returns existing HTTP JSON
  -> broadcasts session_step

POST /sessions/{session_id}/reset
  -> returns existing HTTP JSON
  -> broadcasts session_reset

POST /sessions/{session_id}/replay/load
  -> returns existing HTTP JSON
  -> broadcasts replay_loaded

POST /sessions/{session_id}/replay/next
  -> returns existing HTTP JSON
  -> broadcasts session_step if an event was applied
  -> broadcasts replay status if end-of-replay or no event

POST /sessions/{session_id}/replay/reset
  -> returns existing HTTP JSON
  -> broadcasts replay_reset
```

Do not break existing HTTP response bodies.

### 5. Keep WebSocket read-only for this milestone

For M10, WebSocket should not become a second write path.

Allowed incoming client messages:

* ping
* optional lightweight keepalive

Do not implement client-sent mjai events over WebSocket in this task.

Reason: event ingestion should remain explicit and deterministic through existing services/API until the transport layer is validated.

### 6. Add frontend WebSocket support in web-debug

Update `apps/web-debug` to support realtime subscription.

The debug panel should show:

* WebSocket connection status
* connect/disconnect behavior for selected/current session
* latest pushed message summary
* pushed session view update

Expected frontend behavior:

* When a session is selected or created, the user can connect to its WebSocket.
* When replay next is clicked, the UI should update from the pushed WebSocket message as well as from the HTTP response.
* Raw JSON output should remain available.
* Existing manual HTTP controls must continue to work.

Keep this a debug feature, not a polished product UI.

### 7. Add tests

Add backend tests using FastAPI TestClient WebSocket support.

Recommended tests:

1. Connect to existing session and receive initial `session_snapshot`.
2. Connect to missing session and verify graceful error/close behavior.
3. Apply event through HTTP and verify connected WebSocket receives `session_step`.
4. Two clients connected to the same session both receive updates.
5. Clients connected to different sessions do not receive each other’s updates.
6. Reset session broadcasts `session_reset`.
7. Replay next broadcasts a pushed update when an event is applied.
8. Disconnect cleanup does not break later broadcasts.

Preserve all existing tests.

### 8. Documentation updates

Update only active/current docs that describe the current implementation.

Allowed documentation updates:

* `docs/ARCHITECTURE.md` if it has a current architecture section that should mention the WebSocket boundary.
* `packages/py-core/README.md` if it lists API usage.
* `apps/web-debug/README.md` if it documents debug panel usage.

Do not modify completed task files.

Add a concise note that WebSocket is currently a local realtime subscription layer and not a platform live-capture adapter.

## Non-goals

Do not implement:

* real Mortal protocol
* Mortal subprocess integration
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* OCR
* Tauri
* scoring
* yaku validation
* production UI styling
* authentication
* persistent sessions
* distributed WebSocket fanout
* Redis/pubsub
* LangChain or any agent framework

## Acceptance Criteria

The task is complete when:

1. Existing tests still pass.
2. New WebSocket backend tests pass.
3. `python -m pytest` passes.
4. Existing HTTP API behavior remains compatible.
5. Web debug panel builds successfully with `npm run build`.
6. A frontend client can subscribe to a session WebSocket.
7. Applying an event through HTTP pushes a `session_step` message to connected clients.
8. Replay next pushes updates through WebSocket.
9. Reset/delete/replay reset produce appropriate pushed messages.
10. No platform-specific adapter logic leaks into state/rules/agent.
11. No completed task files are modified.

## Suggested Manual Verification

From `packages/py-core`:

```bash
python -m pytest
```

Start backend:

```bash
python -m mahjong_agent.api.app
```

From `apps/web-debug`:

```bash
npm install
npm run build
npm run dev
```

Manual flow:

1. Open web-debug.
2. Health check backend.
3. Create session.
4. Connect WebSocket for that session.
5. Load replay path.
6. Click next event repeatedly.
7. Confirm readable view updates through pushed messages.
8. Confirm raw JSON remains available.
9. Reset replay and session.
10. Confirm WebSocket status/messages update correctly.

## Implementation Notes

Prefer minimal, explicit code.

A possible backend structure:

```text
mahjong_agent/api/
  app.py
  schemas.py
  ws.py
```

A possible WebSocket manager API:

```python
class WebSocketManager:
    async def connect(self, session_id: str, websocket: WebSocket) -> None: ...
    def disconnect(self, session_id: str, websocket: WebSocket) -> None: ...
    async def broadcast(self, session_id: str, message: dict[str, Any]) -> None: ...
```

A possible broadcaster helper:

```python
async def broadcast_session_message(
    session_id: str,
    message_type: str,
    data: dict[str, Any],
) -> None:
    ...
```

Keep serialization aligned with existing `session_step_result_to_dict()` and `session_step_result_to_view()` helpers where applicable.

Do not duplicate analysis logic inside the WebSocket layer.

WebSocket should only publish already-computed session state/results.
