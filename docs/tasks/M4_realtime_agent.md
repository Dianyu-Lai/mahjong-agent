# Current Task: M4 RealtimeAgent Decision Coordinator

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

Current verification:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

Expected current result:

```text
99 passed
all replay commands work
```

# Goal of This Task

Implement the first version of the deterministic RealtimeAgent layer.

The RealtimeAgent is not a LangChain agent.

It is a backend decision coordinator that combines:

```text
TableState
  -> RuleAnalyzer
  -> DecisionEngine
  -> AgentAnalysisResult
```

This layer should prepare the project for later real-time UI and real Mortal integration, but should not implement either yet.

Do not implement UI.
Do not implement FastAPI.
Do not implement LangChain.
Do not implement live capture.
Do not implement scoring.
Do not implement yaku validation.
Do not implement real Mortal protocol.
Do not copy Mortal source code.

# Required Work

## 1. Create Agent Package

Create:

```text
packages/py-core/mahjong_agent/agent/
├── __init__.py
├── realtime_agent.py
└── explanation.py
```

## 2. Define Agent Data Structures

In `agent/realtime_agent.py`, define:

```python
@dataclass(frozen=True)
class AgentAnalysisResult:
    actor: int
    rule_analysis: RuleAnalysisResult
    engine_decision: EngineDecision | None
    recommended_action: DecisionCandidate | None
    explanation: str
```

Also add serialization:

```python
def agent_analysis_to_dict(result: AgentAnalysisResult) -> dict:
    ...
```

The serialized output should be JSON-compatible and include:

```text
actor
rule_analysis
engine_decision
recommended_action
explanation
```

Use existing helpers:

* rule_analysis_to_dict()
* engine_decision_to_dict()
* decision_candidate_to_dict()

## 3. Implement RealtimeAgent

Implement:

```python
class RealtimeAgent:
    def __init__(
        self,
        rule_analyzer: RuleAnalyzer | None = None,
        engine: DecisionEngine | None = None,
    ):
        ...

    def analyze(self, table: TableState, actor: int) -> AgentAnalysisResult:
        ...
```

Behavior:

1. Run `RuleAnalyzer.analyze_player(table, actor)`.
2. If an engine is provided, run `engine.predict(table, actor)`.
3. Select the top engine candidate as `recommended_action` if available.
4. If no engine is provided, `engine_decision` and `recommended_action` should be `None`.
5. Generate a short deterministic explanation.
6. Do not mutate `TableState`.

## 4. Implement Explanation Helper

In `agent/explanation.py`, implement a simple deterministic explanation function.

Example:

```python
def build_explanation(
    rule_analysis: RuleAnalysisResult,
    engine_decision: EngineDecision | None,
    recommended_action: DecisionCandidate | None,
) -> str:
    ...
```

Keep it simple.

Example outputs:

```text
"Current hand is 1-shanten with 16 total ukeire tiles. Mock engine recommends discarding 8p."

"Current hand is tenpai with waits: 3m, 6m. No engine recommendation is available."

"Current hand is complete. No recommendation is available."
```

Do not use LLMs.

Do not add LangChain.

## 5. Add Replay Agent Analysis

Create:

```text
packages/py-core/mahjong_agent/replay/agent_analyze.py
```

Implement:

```python
def analyze_replay_with_agent(
    events: Iterable[MjaiEvent],
    agent: RealtimeAgent,
    *,
    actor: int = 0,
    validate: bool = True,
) -> list[dict]:
    ...
```

Behavior:

1. Create a new `TableState`.
2. Apply events in order.
3. Validate state after each event if requested.
4. Run `agent.analyze(table, actor)` when possible.
5. Return JSON-serializable records.

Each record should include:

```text
event_index
event_type
actor
agent_analysis
```

If analysis fails safely, include:

```text
analysis_error
```

Unsupported events should not crash the replay agent analysis.

Add CLI:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

For this stage, support:

```text
--engine none
--engine mock
```

Default should be `mock`.

## 6. Add Tests

Create:

```text
packages/py-core/tests/test_realtime_agent.py
packages/py-core/tests/test_replay_agent_analysis.py
```

Test coverage:

### RealtimeAgent

1. Agent runs RuleAnalyzer.
2. Agent works without engine.
3. Agent works with MockDecisionEngine.
4. Agent chooses the top engine candidate as recommended_action.
5. Agent result serialization is JSON-compatible.
6. Agent does not mutate TableState.
7. Explanation is non-empty.

### Replay Agent Analysis

1. `analyze_replay_with_agent` returns records.
2. Records include event index and event type.
3. Records include agent analysis when possible.
4. CLI module can be imported.
5. Existing replay runner still works.
6. Existing replay analyze still works.
7. Existing replay engine analyze still works.

## 7. Update README

Update:

```text
packages/py-core/README.md
```

Add:

1. RealtimeAgent description.
2. Explain that RealtimeAgent is deterministic and not LangChain.
3. Explain that it coordinates RuleAnalyzer and DecisionEngine.
4. Add command:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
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

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

All tests must pass.

Existing replay commands must keep working.

# Important Constraints

* Keep implementation simple.
* Do not implement UI.
* Do not implement FastAPI.
* Do not implement LangChain.
* Do not implement live capture.
* Do not implement scoring.
* Do not implement yaku validation.
* Do not implement real Mortal protocol.
* Do not copy Mortal source code.
* Preserve existing tests.
* Do not modify completed task files.
* Keep agent code isolated under `agent/`.
* Keep engine code isolated under `engines/`.

# Success Criteria

This task is successful when:

```text
TableState
  -> RuleAnalyzer
  -> MockDecisionEngine
  -> RealtimeAgent
  -> structured agent output
```

works through replay and all tests pass.
