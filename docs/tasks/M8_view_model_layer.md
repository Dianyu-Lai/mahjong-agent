# Current Task: M8 ViewModel Layer and Readable Debug Display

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
140 passed
all replay/session/api commands work
web-debug builds successfully
```

# Goal of This Task

Implement a ViewModel layer that converts internal state and agent output into UI-friendly JSON.

The current debug panel mostly shows raw JSON.

This task should make the output easier to inspect manually:

```text
TableState
  -> TableViewModel

SessionStepResult
  -> SessionStepViewModel

AgentAnalysisResult
  -> readable recommendation / shanten / ukeire / waits
```

Do not implement polished product UI.
Do not implement Tauri.
Do not implement live capture.
Do not implement real Mortal protocol.
Do not implement LangChain.
Do not implement scoring.
Do not implement yaku validation.

# Required Work

## 1. Create View Package

Create:

```text
packages/py-core/mahjong_agent/view/
├── __init__.py
├── table_view.py
└── session_view.py
```

## 2. Implement Table ViewModel

In `view/table_view.py`, implement:

```python
def table_state_to_view(table: TableState, *, actor: int = 0) -> dict:
    ...
```

Output should be JSON-serializable and include:

```text
round
  bakaze
  kyoku
  honba
  kyotaku
  oya
  turn
  wall_remaining

dora_indicators

players
  seat
  wind
  score
  hand
  hand_count
  discards
  melds
  riichi_declared
  riichi_accepted
  menzen

actor
current_actor
visible_tiles
```

Tile strings should be readable mjai strings.

Discards should include:

```text
tile
tsumogiri
riichi_declaration
```

Melds should include:

```text
type
tiles
actor
target
```

Keep the structure simple and stable.

## 3. Implement Session Step ViewModel

In `view/session_view.py`, implement:

```python
def session_step_result_to_view(result: SessionStepResult, table: TableState | None = None) -> dict:
    ...
```

Output should include:

```text
event_index
event_type
actor
validation_issues
table
agent_analysis
summary
```

The `summary` field should be a short deterministic string such as:

```text
"event=dahai actor=0 shanten=1 recommendation=dahai 8p"
```

If no analysis exists, summary should still be useful.

## 4. Add ViewModel to API Responses

Update the FastAPI route:

```text
POST /sessions/{session_id}/events
```

Current response should remain backward-compatible.

Add a new top-level field:

```json
{
  "result": "... existing serialized SessionStepResult if currently wrapped, or existing fields unchanged ...",
  "view": {
    "table": "...",
    "agent_analysis": "...",
    "summary": "..."
  }
}
```

If the current API directly returns `SessionStepResult`, preserve existing keys and add:

```json
"view": {...}
```

Also update:

```text
GET /sessions/{session_id}
POST /sessions/{session_id}/reset
```

to include a readable table view if appropriate.

Do not break existing API tests.

## 5. Update Web Debug Panel

Update `apps/web-debug` to display a readable panel in addition to raw JSON.

Add sections:

1. Round info
2. Player 0 hand
3. Dora indicators
4. Discards by player
5. Shanten summary
6. Waits
7. Ukeire
8. Recommended action
9. Explanation

Keep styling minimal.

Raw JSON output should remain available.

Do not build a polished final UI.

## 6. Add Tests

Create:

```text
packages/py-core/tests/test_view_models.py
```

Test coverage:

1. `table_state_to_view()` returns JSON-serializable dict.
2. Table view includes four players.
3. Player hand is shown as tile strings.
4. Discards are shown as tile strings.
5. Melds are shown in readable form.
6. Dora indicators are shown.
7. `session_step_result_to_view()` includes summary.
8. API event response includes `view`.
9. Existing API response fields remain available.
10. Existing replay/session tests still pass.

## 7. Frontend Build Check

From `apps/web-debug`, run:

```bash
npm run build
```

Do not commit `node_modules` or `dist`.

## 8. Update README

Update:

```text
packages/py-core/README.md
apps/web-debug/README.md
```

Mention:

* ViewModel layer
* readable debug display
* raw JSON still available
* still not final UI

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

If Node is available:

```bash
cd apps/web-debug
npm run build
```

All Python tests must pass.

The web debug panel should still work.

# Important Constraints

* Keep ViewModel code separate under `view/`.
* Do not mix UI formatting into `TableState`.
* Do not mutate `TableState` during view conversion.
* Do not implement polished product UI.
* Do not implement Tauri.
* Do not implement live capture.
* Do not implement real Mortal protocol.
* Do not implement LangChain.
* Do not implement scoring.
* Do not implement yaku validation.
* Do not modify completed task files.
* Preserve existing tests.

# Success Criteria

This task is successful when:

```text
SessionStepResult
  -> readable ViewModel
  -> Web debug panel displays hand / shanten / ukeire / recommendation
```

works, while raw JSON remains available and all tests pass.
