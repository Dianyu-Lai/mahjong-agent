# Current Task: M2.5 Rule Analysis Integration and Verification

We have completed the following stages:

## M1: Initial State Core

Implemented:

* Tile representation
* mjai tile parsing
* red five support
* 34-kind normalization
* MjaiEvent parsing
* PlayerState
* TableState
* TableState.update(event)

## M1.5: State Core Enhancement

Implemented:

* state validator
* meld events:

  * chi
  * pon
  * daiminkan
  * ankan
  * kakan
* robust tile removal with red-five equivalence
* mjai JSONL replay runner
* example replay file
* replay validation after each event

## M2: Rule Analysis Layer v1

Implemented:

* normal hand shanten
* chiitoitsu shanten
* kokushi shanten
* combined shanten result
* tenpai wait detection
* ukeire calculation
* RuleAnalyzer.analyze_player(table, actor)
* tests for shanten, ukeire, and RuleAnalyzer

# Goal of This Task

Strengthen and integrate the rule analysis layer.

The target chain is now:

```text
mjai JSONL
  -> replay runner
  -> TableState.update(event)
  -> state validator
  -> RuleAnalyzer.analyze_player(table, actor)
  -> structured analysis output
```

This stage should not add new high-level product features.

It should make the current rule system more reliable, easier to debug, and usable during replay.

Do not implement UI.
Do not implement Mortal integration.
Do not implement FastAPI.
Do not implement LangChain.
Do not implement live capture.
Do not implement full scoring.
Do not implement yaku validation.
Do not implement danger tile analysis yet.

# Required Work

## 1. Review Existing Rule Code

Review the current implementations of:

```text
packages/py-core/mahjong_agent/rules/shanten.py
packages/py-core/mahjong_agent/rules/ukeire.py
packages/py-core/mahjong_agent/rules/analyzer.py
```

Check for obvious correctness issues in:

* completed hand shanten = -1
* tenpai shanten = 0
* one-shanten = 1
* red five normalization
* visible tile count handling
* remaining tile calculation
* 13-tile hand behavior
* 14-tile hand behavior

Fix bugs if found.

Do not rewrite everything unless necessary.

## 2. Add Tile Display Helpers for Rule Output

Add a small helper for converting 34-kind indices back to readable tile strings.

Create or update an appropriate module, for example:

```text
packages/py-core/mahjong_agent/protocol/tiles.py
```

Add functions like:

```python
def kind_index_to_mjai(kind: int) -> str:
    ...

def counts34_to_mjai_list(counts34: Sequence[int]) -> list[str]:
    ...
```

Requirements:

1. `0-8` maps to `1m-9m`
2. `9-17` maps to `1p-9p`
3. `18-26` maps to `1s-9s`
4. `27-33` maps to `E S W N P F C`
5. Red fives do not need to be reconstructed from kind index.

Add tests.

## 3. Add Serializable Analysis Output

In `rules/analyzer.py`, add a method or function to convert `RuleAnalysisResult` into a plain JSON-serializable dictionary.

Example:

```python
def rule_analysis_to_dict(result: RuleAnalysisResult) -> dict:
    ...
```

Output should include:

```text
actor
shanten
  normal
  chiitoitsu
  kokushi
  best
  best_types
waits
  tile
  tile_kind
  remaining
ukeire
  tile
  tile_kind
  remaining
  resulting_shanten
total_ukeire
```

Keep this as a pure serialization helper.

Do not add web API code.

## 4. Add Replay Analysis Runner

Extend replay functionality without breaking the existing replay runner.

Create:

```text
packages/py-core/mahjong_agent/replay/analyze.py
```

Implement a simple function:

```python
def analyze_replay_events(
    events: Iterable[MjaiEvent],
    *,
    actor: int = 0,
    validate: bool = True,
) -> list[dict]:
    ...
```

Behavior:

1. Create a new `TableState`.
2. Apply events in order.
3. Validate table state after each event if `validate=True`.
4. After each event, analyze the given actor if the hand is available.
5. Return a list of JSON-serializable records.

Each record should include:

```text
event_index
event_type
actor
analysis
```

If analysis cannot be performed safely yet, skip that event or include an `"analysis_error"` field.

Unsupported events should not crash the analysis runner.

Also add a CLI entry point:

```bash
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
```

The CLI should print readable JSON lines or pretty JSON.

Keep it simple.

## 5. Add More Regression Tests for Shanten and Ukeire

Add additional tests for realistic tricky cases.

Required cases:

1. normal completed hand with sequences and pair
2. normal completed hand with triplets and pair
3. seven pairs complete
4. kokushi complete
5. ryanmen tenpai wait
6. kanchan tenpai wait
7. penchan tenpai wait
8. tanki tenpai wait
9. ukeire respects visible tiles
10. red five does not break shanten or ukeire

The goal is not exhaustive mathematical proof, but enough regression coverage to avoid obvious mistakes.

## 6. Add Tests for Replay Analysis

Create:

```text
packages/py-core/tests/test_replay_analysis.py
```

Tests should verify:

1. `analyze_replay_events` returns records.
2. Records include event index and event type.
3. Records include analysis for actor 0 when possible.
4. CLI module can be imported.
5. Existing replay runner still works.

## 7. Update README

Update:

```text
packages/py-core/README.md
```

Add:

1. How to run replay analysis:

```bash
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
```

2. Current supported core flow:

```text
mjai JSONL
  -> TableState
  -> Validator
  -> RuleAnalyzer
  -> shanten / waits / ukeire
```

3. Current limitations:

* no yaku validation
* no scoring
* no Mortal integration
* no UI
* no live platform adapter
* open-hand shanten support may still be limited if not fully implemented

# Expected Final Check

Run:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
```

All tests must pass.

The replay runner must still work.

The replay analysis command should print useful structured output.

# Important Constraints

* Keep the implementation simple.
* Do not introduce unnecessary dependencies.
* Do not build a web API.
* Do not build UI.
* Do not implement Mortal.
* Do not implement LangChain.
* Do not implement live capture.
* Do not implement scoring.
* Do not implement yaku validation.
* Do not break existing tests.
* Do not rewrite the architecture.
* Only strengthen and integrate the current rules layer.

# Success Criteria

This task is successful when:

```text
mjai JSONL
  -> replay analysis command
  -> per-event shanten / waits / ukeire output
```

works and all tests pass.
