# Current Task: M9 Event Source Abstraction and Replay Playback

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

## M4: RealtimeAgent Decision Coordinator

* AgentAnalysisResult
* RealtimeAgent
* deterministic explanation
* agent_analysis_to_dict()

## M5: Session Service and Event-driven Runtime

* MahjongSession
* SessionStepResult
* session_step_result_to_dict()
* session_cli.py

## M6: FastAPI Local Backend Boundary

* FastAPI app
* in-memory SessionManager
* session create/list/get/apply_event/reset/delete
* local API tests

## M7: Web Debug Panel

* Vite + React + TypeScript debug panel
* API client
* session controls
* event JSON input
* quick event buttons
* local CORS support

## M8: ViewModel Layer

* table_state_to_view()
* session_step_result_to_view()
* API responses include readable `view`
* web debug panel displays readable round / hand / shanten / ukeire / recommendation
* raw JSON still available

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
150 passed
all replay/session/api commands work
web-debug builds successfully
```

# Goal of This Task

Implement the first input source abstraction.

The goal is to prepare the project for real-time table analysis by making all event inputs go through a common source interface.

Target flow:

```text
EventSource
  -> MjaiEvent stream
  -> MahjongSession.apply_event(event)
  -> SessionStepResult
  -> ViewModel
```

This task should implement replay/manual sources only.

Do not implement live capture.
Do not implement Mahjong Soul adapter.
Do not implement Tenhou adapter.
Do not implement Tauri.
Do not implement real Mortal protocol.
Do not implement LangChain.
Do not implement scoring.
Do not implement yaku validation.

# Required Work

## 1. Create Sources Package

Create:

```text
packages/py-core/mahjong_agent/sources/
├── __init__.py
├── base.py
├── manual.py
└── replay_source.py
```

## 2. Define EventSource Interface

In `sources/base.py`, define a simple interface:

```python
from typing import Iterable, Protocol

class EventSource(Protocol):
    def events(self) -> Iterable[MjaiEvent]:
        ...
```

Also define a helper result if useful:

```python
@dataclass(frozen=True)
class SourceInfo:
    name: str
    kind: str
    event_count: int | None = None
```

Keep it simple and synchronous for now.

Async can be added later when live capture is implemented.

## 3. Implement ManualEventSource

In `sources/manual.py`, implement:

```python
class ManualEventSource:
    def __init__(self, events: Iterable[MjaiEvent | dict]):
        ...

    def events(self) -> Iterable[MjaiEvent]:
        ...
```

Behavior:

1. Accept already parsed `MjaiEvent` objects or raw dict events.
2. Convert raw dicts into `MjaiEvent`.
3. Yield events in order.
4. Do not mutate the input events.

## 4. Implement ReplayEventSource

In `sources/replay_source.py`, implement:

```python
class ReplayEventSource:
    def __init__(self, path: str | Path):
        ...

    def events(self) -> Iterable[MjaiEvent]:
        ...
```

Behavior:

1. Load mjai JSONL from path.
2. Yield `MjaiEvent` objects in order.
3. Use existing replay loader logic if appropriate.
4. Do not duplicate too much code from `replay/runner.py`.

## 5. Add Source-driven Session Runner

Create:

```text
packages/py-core/mahjong_agent/services/source_runner.py
```

Implement:

```python
def run_source(
    source: EventSource,
    *,
    actor: int = 0,
    agent: RealtimeAgent | None = None,
    validate: bool = True,
) -> list[SessionStepResult]:
    ...
```

Behavior:

1. Create a `MahjongSession`.
2. Iterate through `source.events()`.
3. Apply each event.
4. Return one `SessionStepResult` per event.

Also add JSON helper if useful:

```python
def run_source_to_dicts(...) -> list[dict]:
    ...
```

Use `session_step_result_to_dict()` or ViewModel serialization where appropriate.

## 6. Add Source CLI

Create:

```text
packages/py-core/mahjong_agent/sources/source_cli.py
```

Support:

```bash
python -m mahjong_agent.sources.source_cli examples/simple_round.jsonl --actor 0 --engine mock
```

Behavior:

1. Create `ReplayEventSource`.
2. Run it through `run_source()`.
3. Print JSON records.
4. Include readable `view` if available.
5. Keep output stable and simple.

## 7. Add Replay Playback API

Extend FastAPI with minimal replay playback support.

Update API package to support an in-memory playback object per session.

Add endpoints:

```text
POST /sessions/{session_id}/replay/load
POST /sessions/{session_id}/replay/next
POST /sessions/{session_id}/replay/reset
```

For this stage, keep it local-development only.

### POST /sessions/{session_id}/replay/load

Input:

```json
{
  "path": "examples/simple_round.jsonl"
}
```

Behavior:

1. Load events from the given path using `ReplayEventSource`.
2. Store them in memory associated with the session.
3. Do not automatically apply events.
4. Return metadata:

   * event_count
   * current_index

### POST /sessions/{session_id}/replay/next

Behavior:

1. Apply the next replay event to the session.
2. Advance current replay index.
3. Return `SessionStepResult` plus readable `view`.
4. If no more events remain, return a clear response.

### POST /sessions/{session_id}/replay/reset

Behavior:

1. Reset replay cursor to 0.
2. Reset the session state.
3. Return session snapshot.

Do not add file upload yet.

Do not add database storage yet.

## 8. Update Web Debug Panel

Update `apps/web-debug` with a small replay playback section:

1. Replay path input

   * default: `examples/simple_round.jsonl`
2. Load replay button
3. Next event button
4. Replay status display:

   * current index
   * event count
5. Show latest `view` and raw JSON response as already supported.

Keep this minimal.

Do not build polished UI.

## 9. Add Tests

Create or update tests:

```text
packages/py-core/tests/test_sources.py
packages/py-core/tests/test_source_runner.py
packages/py-core/tests/test_api_replay.py
```

Test coverage:

1. ManualEventSource yields events in order.
2. ManualEventSource accepts raw dicts.
3. ReplayEventSource loads `examples/simple_round.jsonl`.
4. run_source returns one result per event.
5. Source CLI module can be imported.
6. API can load replay into a session.
7. API can step next event.
8. API replay next response includes view.
9. API replay reset resets cursor and session.
10. Existing API tests still pass.

## 10. Update README

Update:

```text
packages/py-core/README.md
apps/web-debug/README.md
```

Mention:

1. EventSource abstraction.
2. ReplayEventSource.
3. Source CLI command:

```bash
python -m mahjong_agent.sources.source_cli examples/simple_round.jsonl --actor 0 --engine mock
```

4. Replay playback API endpoints.
5. Web debug replay playback section.

# Expected Final Check

Run:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.sources.source_cli examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

If Node is available:

```bash
cd apps/web-debug
npm run build
```

All Python tests must pass.

The web debug panel should still build.

# Important Constraints

* Keep input source logic under `sources/`.
* Keep runtime orchestration under `services/`.
* Do not implement live capture.
* Do not implement platform-specific adapters.
* Do not implement Tauri.
* Do not implement real Mortal protocol.
* Do not implement LangChain.
* Do not implement scoring.
* Do not implement yaku validation.
* Do not add database storage.
* Do not add file upload.
* Do not modify completed task files.
* Preserve existing tests.

# Success Criteria

This task is successful when:

```text
ReplayEventSource
  -> run_source()
  -> MahjongSession
  -> SessionStepResult + ViewModel
```

works from CLI, API, and web debug panel.
