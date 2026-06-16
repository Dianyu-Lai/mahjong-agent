# Current Task: M5 Session Service and Event-driven Runtime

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
* `--engine mock`
* `--engine none`

Current verification:

```bash id="z79h7x"
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

Expected current result:

```text id="nrvk5z"
113 passed
all replay commands work
```

# Goal of This Task

Implement the first version of the event-driven session runtime.

The goal is to convert the current replay-only pipeline into a reusable runtime service:

```text id="ergv2s"
incoming MjaiEvent
  -> MahjongSession.apply_event(event)
  -> TableState.update(event)
  -> validate_table_state(table)
  -> RealtimeAgent.analyze(table, actor)
  -> SessionStepResult
```

This is the backend core that later FastAPI, Tauri, live capture, and replay tools can all use.

Do not implement UI.
Do not implement FastAPI.
Do not implement LangChain.
Do not implement live capture.
Do not implement real Mortal protocol.
Do not implement scoring.
Do not implement yaku validation.
Do not implement platform-specific adapters.

# Required Work

## 1. Create Services Package

Create:

```text id="137q48"
packages/py-core/mahjong_agent/services/
├── __init__.py
└── session_service.py
```

## 2. Define Session Data Structures

In `services/session_service.py`, define:

```python id="fzyr5c"
@dataclass(frozen=True)
class SessionStepResult:
    event_index: int
    event_type: str
    actor: int
    validation_issues: list[ValidationIssue]
    agent_analysis: AgentAnalysisResult | None
    analysis_error: str | None = None
```

Also add serialization:

```python id="as9icd"
def session_step_result_to_dict(result: SessionStepResult) -> dict:
    ...
```

Serialized output should include:

```text id="m7tyh1"
event_index
event_type
actor
validation_issues
agent_analysis
analysis_error
```

Use existing helpers:

* `agent_analysis_to_dict()`
* validation issue fields

## 3. Implement MahjongSession

Implement:

```python id="5ymc4c"
class MahjongSession:
    def __init__(
        self,
        *,
        actor: int = 0,
        agent: RealtimeAgent | None = None,
        validate: bool = True,
    ):
        ...
```

It should hold:

```text id="z8677z"
table: TableState
actor: int
agent: RealtimeAgent
validate: bool
event_index: int
event_history: list[MjaiEvent]
```

Implement:

```python id="w006ht"
def apply_event(self, event: MjaiEvent) -> SessionStepResult:
    ...

def apply_raw_event(self, raw: dict) -> SessionStepResult:
    ...

def reset(self) -> None:
    ...

def snapshot(self) -> dict:
    ...
```

Behavior:

1. `apply_event()` applies the event to the internal `TableState`.
2. It appends the event to `event_history`.
3. It validates the table if `validate=True`.
4. It runs `RealtimeAgent.analyze(table, actor)` when possible.
5. It returns `SessionStepResult`.
6. If analysis fails, do not crash the session; set `analysis_error`.
7. Validation warnings should not stop the session.
8. Validation errors should be included in the result but should not crash unless the error is unrecoverable.
9. `reset()` should create a fresh `TableState` and clear history.
10. `snapshot()` should return a JSON-serializable summary of current session state.

Keep it simple.

## 4. Add Batch Helper

Implement:

```python id="l91ff5"
def run_session_events(
    events: Iterable[MjaiEvent],
    *,
    actor: int = 0,
    agent: RealtimeAgent | None = None,
    validate: bool = True,
) -> list[SessionStepResult]:
    ...
```

This should create a `MahjongSession`, apply events in order, and return all step results.

## 5. Refactor Replay Agent Analysis to Use Session Service

Update:

```text id="8nr0ar"
packages/py-core/mahjong_agent/replay/agent_analyze.py
```

So it can internally use `MahjongSession` or `run_session_events()` where appropriate.

Do not break the existing CLI behavior:

```bash id="0tmj0r"
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

Existing output can remain similar, but it should now be backed by the session service.

## 6. Add Optional Session CLI

Create:

```text id="fdlo7z"
packages/py-core/mahjong_agent/services/session_cli.py
```

Support:

```bash id="2f4c55"
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

Behavior:

1. Load mjai JSONL.
2. Create a `MahjongSession`.
3. Apply events.
4. Print JSON records.

This CLI is for debugging only.

Keep it simple.

## 7. Add Tests

Create:

```text id="7u691y"
packages/py-core/tests/test_session_service.py
```

Test coverage:

1. `MahjongSession` initializes with a fresh `TableState`.
2. `apply_event()` updates event index.
3. `apply_event()` appends to event history.
4. `apply_event()` returns `SessionStepResult`.
5. `apply_raw_event()` parses raw dicts.
6. Session runs agent analysis when possible.
7. Session works with `MockDecisionEngine`.
8. Session works with no engine.
9. Validation issues are included in results.
10. Analysis errors do not crash the session.
11. `reset()` clears state and history.
12. `snapshot()` returns JSON-serializable data.
13. `run_session_events()` returns one result per event.
14. Existing replay agent analysis still works.

## 8. Update README

Update:

```text id="nw87hl"
packages/py-core/README.md
```

Add:

1. Session service description.
2. Explain that `MahjongSession` is the runtime core for future realtime mode.
3. Add command:

```bash id="7p0gx5"
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

4. Current core pipeline:

```text id="lgqmrs"
MjaiEvent
  -> MahjongSession
  -> TableState
  -> Validator
  -> RealtimeAgent
  -> SessionStepResult
```

5. Current limitations:

   * no UI
   * no FastAPI
   * no live capture
   * no real Mortal protocol
   * no scoring
   * no yaku validation

# Expected Final Check

Run:

```bash id="9dks6g"
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

All tests must pass.

Existing replay commands must keep working.

# Important Constraints

* Keep implementation simple.
* Do not implement UI.
* Do not implement FastAPI.
* Do not implement LangChain.
* Do not implement live capture.
* Do not implement real Mortal protocol.
* Do not implement scoring.
* Do not implement yaku validation.
* Do not copy Mortal source code.
* Preserve existing tests.
* Do not modify completed task files.
* Keep service code isolated under `services/`.
* Do not introduce unnecessary dependencies.

# Success Criteria

This task is successful when:

```text id="d2g5uw"
MjaiEvent
  -> MahjongSession.apply_event(event)
  -> SessionStepResult
```

works, includes validation and agent analysis, and all tests pass.
