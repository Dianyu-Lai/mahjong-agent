# Current Task: M6 FastAPI Local Backend Boundary

We have completed:

## M1: Initial State Core

* Tile representation
* mjai tile parsing
* red five support
* 34-kind normalization
* MjaiEvent parsing
* PlayerState
* TableState
* TableState.update(event)

## M1.5: State Core Enhancement

* state validator
* chi / pon / kan support
* robust tile removal with red-five equivalence
* mjai JSONL replay runner
* example replay file
* validation after each event

## M2: Rule Analysis Layer v1

* normal hand shanten
* chiitoitsu shanten
* kokushi shanten
* combined shanten result
* wait detection
* ukeire calculation
* RuleAnalyzer.analyze_player(table, actor)

## M2.5: Rule Analysis Integration

* tile kind display helpers
* rule_analysis_to_dict()
* replay analysis runner
* structured per-event replay analysis output

## M3: Mortal Engine Boundary

* engines package
* DecisionCandidate
* EngineDecision
* DecisionEngine protocol
* serialization helpers
* MockDecisionEngine
* MortalClient skeleton
* replay engine analysis with mock engine

## M4: RealtimeAgent Decision Coordinator

* agent package
* AgentAnalysisResult
* RealtimeAgent
* deterministic build_explanation()
* agent_analysis_to_dict()
* replay agent analysis

## M5: Session Service and Event-driven Runtime

* services package
* MahjongSession
* SessionStepResult
* session_step_result_to_dict()
* run_session_events()
* session_cli.py
* replay.agent_analyze uses session service

Current verification:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

Expected current result:

```text
128 passed
all replay/session commands work
```

# Goal of This Task

Implement the first local FastAPI backend boundary.

This API should expose the existing `MahjongSession` runtime through HTTP so that a future Web UI or Tauri frontend can interact with it.

Target flow:

```text
HTTP request
  -> FastAPI route
  -> MahjongSession
  -> SessionStepResult
  -> JSON response
```

Do not implement frontend UI.
Do not implement Tauri.
Do not implement live capture.
Do not implement real Mortal protocol.
Do not implement LangChain.
Do not implement scoring.
Do not implement yaku validation.
Do not implement platform-specific adapters.

# Required Work

## 1. Add FastAPI Dependency

Update `packages/py-core/pyproject.toml`.

Add dependencies:

```toml
fastapi = "*"
uvicorn = "*"
```

If the current project uses optional dependencies, put them under an appropriate optional group such as `api`.

Keep dependency changes minimal.

## 2. Create API Package

Create:

```text
packages/py-core/mahjong_agent/api/
├── __init__.py
├── app.py
├── schemas.py
└── session_manager.py
```

## 3. Implement Session Manager

In `api/session_manager.py`, implement an in-memory session manager.

Required class:

```python
class SessionManager:
    def __init__(self):
        ...

    def create_session(self, *, actor: int = 0, engine: str = "mock") -> str:
        ...

    def get_session(self, session_id: str) -> MahjongSession:
        ...

    def reset_session(self, session_id: str) -> dict:
        ...

    def delete_session(self, session_id: str) -> bool:
        ...

    def list_sessions(self) -> list[dict]:
        ...
```

Behavior:

1. Use UUID strings as session IDs.
2. Store sessions in memory.
3. Support `engine="mock"` and `engine="none"`.
4. Unknown engine should raise a clear error.
5. This is only a local development backend, not production storage.

## 4. Implement API Schemas

In `api/schemas.py`, define Pydantic models for request/response bodies.

Required request models:

```python
class CreateSessionRequest(BaseModel):
    actor: int = 0
    engine: str = "mock"

class ApplyEventRequest(BaseModel):
    event: dict

class ResetSessionRequest(BaseModel):
    pass
```

Required response shape should be JSON-compatible and based on existing serialization helpers.

Keep schemas simple.

## 5. Implement FastAPI App

In `api/app.py`, implement:

```python
def create_app() -> FastAPI:
    ...
```

Routes:

```text
GET  /health
POST /sessions
GET  /sessions
GET  /sessions/{session_id}
POST /sessions/{session_id}/events
POST /sessions/{session_id}/reset
DELETE /sessions/{session_id}
```

Route behavior:

### GET /health

Return:

```json
{"status": "ok"}
```

### POST /sessions

Create a new `MahjongSession`.

Input:

```json
{"actor": 0, "engine": "mock"}
```

Output:

```json
{"session_id": "...", "actor": 0, "engine": "mock"}
```

### GET /sessions

Return existing sessions metadata.

### GET /sessions/{session_id}

Return session snapshot.

### POST /sessions/{session_id}/events

Input:

```json
{
  "event": {
    "type": "tsumo",
    "actor": 0,
    "pai": "5m"
  }
}
```

Behavior:

1. Parse event as `MjaiEvent`.
2. Apply it to the session.
3. Return serialized `SessionStepResult`.

### POST /sessions/{session_id}/reset

Reset session and return fresh snapshot.

### DELETE /sessions/{session_id}

Delete session and return success status.

## 6. Add CLI Entry Point

Add a module runnable as:

```bash
python -m mahjong_agent.api.app
```

It should start uvicorn locally:

```text
127.0.0.1:8000
```

Keep it simple.

## 7. Add Tests

Create:

```text
packages/py-core/tests/test_api.py
```

Use FastAPI TestClient.

Test coverage:

1. `/health` returns ok.
2. Can create a session.
3. Can list sessions.
4. Can get session snapshot.
5. Can apply `start_kyoku` event.
6. Can apply `tsumo` event after start_kyoku.
7. Response contains `event_index`, `event_type`, `validation_issues`, and `agent_analysis`.
8. Can reset a session.
9. Can delete a session.
10. Unknown session returns 404.
11. Unknown engine returns 400.
12. Existing non-API tests still pass.

## 8. Update README

Update:

```text
packages/py-core/README.md
```

Add:

1. FastAPI backend section.
2. How to run:

```bash
python -m mahjong_agent.api.app
```

3. Example API usage:

```bash
curl http://127.0.0.1:8000/health
```

4. Current local backend flow:

```text
HTTP event
  -> FastAPI
  -> MahjongSession
  -> RealtimeAgent
  -> JSON result
```

5. Current limitations:

   * in-memory sessions only
   * no authentication
   * no UI
   * no live capture
   * no real Mortal protocol
   * no scoring
   * no yaku validation

# Expected Final Check

Run:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

All tests must pass.

API tests must pass.

Existing replay/session commands must keep working.

# Important Constraints

* Keep implementation simple.
* Do not implement frontend UI.
* Do not implement Tauri.
* Do not implement live capture.
* Do not implement real Mortal protocol.
* Do not implement LangChain.
* Do not implement scoring.
* Do not implement yaku validation.
* Do not copy Mortal source code.
* Preserve existing tests.
* Do not modify completed task files.
* Keep API code isolated under `api/`.
* Do not introduce database storage yet.

# Success Criteria

This task is successful when:

```text
HTTP event
  -> FastAPI route
  -> MahjongSession.apply_event()
  -> SessionStepResult JSON
```

works and all tests pass.
