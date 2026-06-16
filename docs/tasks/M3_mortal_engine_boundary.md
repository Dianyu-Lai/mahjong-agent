# Current Task: M3 Mortal Engine Boundary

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
* regression tests for shanten, ukeire, replay analysis

Current verification:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
```

Expected current result:

```text
85 passed
replay runner works
replay analysis outputs structured JSON
```

# Goal of This Task

Implement the first version of the external engine boundary for Mortal.

This task should not require a real Mortal model or real Mortal weights.

The goal is to define a clean interface so that later we can call Mortal as an external subprocess.

Target architecture:

```text
TableState / mjai event history
  -> MortalClient
  -> external subprocess boundary
  -> raw engine output
  -> normalized DecisionCandidate
```

Do not implement UI.
Do not implement FastAPI.
Do not implement LangChain.
Do not implement live capture.
Do not implement scoring.
Do not implement yaku validation.
Do not implement real platform adapters.
Do not copy Mortal source code into this project.

# Required Work

## 1. Create Engines Package

Create:

```text
packages/py-core/mahjong_agent/engines/
├── __init__.py
├── base.py
├── mortal_client.py
└── mock_engine.py
```

## 2. Define Common Engine Data Structures

In `engines/base.py`, define:

```python
@dataclass(frozen=True)
class DecisionCandidate:
    action_type: str
    tile: str | None
    tile_kind: int | None
    rank: int
    score: float | None
    source: str
    raw: dict[str, Any] | None = None
```

Also define:

```python
@dataclass(frozen=True)
class EngineDecision:
    actor: int
    candidates: list[DecisionCandidate]
    raw: dict[str, Any] | None = None
```

Define a protocol or abstract base class:

```python
class DecisionEngine(Protocol):
    def predict(self, table: TableState, actor: int) -> EngineDecision:
        ...
```

Keep this simple. Async support can be added later if needed.

## 3. Implement Mock Engine

In `engines/mock_engine.py`, implement:

```python
class MockDecisionEngine:
    def predict(self, table: TableState, actor: int) -> EngineDecision:
        ...
```

Behavior:

1. Use the player's current hand.
2. Return discard candidates for unique tiles in the hand.
3. Rank candidates deterministically by tile kind.
4. Use `source="mock"`.
5. Do not mutate the table.
6. This is only for testing the engine boundary.

Example candidate:

```python
DecisionCandidate(
    action_type="dahai",
    tile="8p",
    tile_kind=16,
    rank=1,
    score=None,
    source="mock",
)
```

## 4. Implement MortalClient Skeleton

In `engines/mortal_client.py`, implement a subprocess-boundary skeleton.

Define:

```python
class MortalClient:
    def __init__(self, command: Sequence[str], *, cwd: str | Path | None = None):
        ...
```

Implement methods:

```python
def build_input(self, table: TableState, actor: int) -> dict:
    ...

def parse_output(self, payload: dict, actor: int) -> EngineDecision:
    ...

def predict(self, table: TableState, actor: int) -> EngineDecision:
    ...
```

For this stage:

1. `build_input()` should produce a JSON-serializable dict containing:

   * actor
   * current hand as mjai strings
   * discards per player as mjai strings
   * dora indicators
   * basic round info
2. `parse_output()` should parse a simple generic output format such as:

```json
{
  "candidates": [
    {"action_type": "dahai", "tile": "8p", "score": 0.91}
  ]
}
```

3. `predict()` may either:

   * call the subprocess if command is provided and safe to run
   * or raise `NotImplementedError` with a clear message
4. Do not assume the real Mortal protocol yet.
5. Add TODO comments explaining that real Mortal protocol adaptation will be done later.

This task is about the boundary, not full Mortal compatibility.

## 5. Add Serialization Helpers

Add helper functions where appropriate:

```python
def decision_candidate_to_dict(candidate: DecisionCandidate) -> dict:
    ...

def engine_decision_to_dict(decision: EngineDecision) -> dict:
    ...
```

Output should be JSON-serializable.

## 6. Add Tests

Create:

```text
packages/py-core/tests/test_engines.py
```

Test coverage:

1. `MockDecisionEngine` returns discard candidates.
2. Mock candidates are deterministic.
3. Mock engine does not mutate TableState.
4. `DecisionCandidate` serialization works.
5. `EngineDecision` serialization works.
6. `MortalClient.build_input()` returns JSON-serializable data.
7. `MortalClient.parse_output()` converts generic payload into `EngineDecision`.
8. `MortalClient.predict()` behavior is explicit if real subprocess is not configured.

## 7. Add Replay Engine Analysis

Create:

```text
packages/py-core/mahjong_agent/replay/engine_analyze.py
```

Implement:

```python
def analyze_replay_with_engine(
    events: Iterable[MjaiEvent],
    engine: DecisionEngine,
    *,
    actor: int = 0,
    validate: bool = True,
) -> list[dict]:
    ...
```

Behavior:

1. Apply events in order.
2. Validate state after each event if requested.
3. Run `RuleAnalyzer` when possible.
4. Run the provided engine when possible.
5. Return JSON-serializable records containing:

   * event_index
   * event_type
   * actor
   * rule_analysis
   * engine_decision

Also add a CLI using `MockDecisionEngine`:

```bash
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

The CLI should print structured JSON.

## 8. Add Tests for Replay Engine Analysis

Create:

```text
packages/py-core/tests/test_replay_engine_analysis.py
```

Test:

1. replay engine analysis returns records.
2. records contain rule analysis.
3. records contain mock engine decision.
4. CLI module can be imported.
5. existing replay runner still works.
6. existing replay analyze still works.

## 9. Update README

Update:

```text
packages/py-core/README.md
```

Add:

1. Engine boundary description.
2. Mock engine usage.
3. MortalClient status as skeleton only.
4. Command:

```bash
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

5. Current limitations:

   * real Mortal protocol not implemented yet
   * no real model weights used
   * no UI
   * no live capture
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
```

All tests must pass.

Existing replay commands must keep working.

# Important Constraints

* Keep implementation simple.
* Do not implement real Mortal protocol yet.
* Do not copy Mortal source code.
* Do not add unnecessary dependencies.
* Do not implement UI.
* Do not implement FastAPI.
* Do not implement LangChain.
* Do not implement live capture.
* Do not implement scoring.
* Do not implement yaku validation.
* Preserve existing tests.
* Do not modify completed task files.
* Keep engine code isolated under `engines/`.

# Success Criteria

This task is successful when:

```text
TableState
  -> RuleAnalyzer
  -> MockDecisionEngine / MortalClient boundary
  -> structured decision output
```

works through replay and all tests pass.
