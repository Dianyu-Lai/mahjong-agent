# Current Task: M1.5 State Core Enhancement

We have completed the first version of the core state system under `packages/py-core`.

Already implemented:

* `protocol/tiles.py`

  * Tile representation
  * mjai tile string parsing
  * red five support
  * 34-kind normalization
  * terminal / honor / yaochu helpers

* `protocol/mjai.py`

  * Loose `MjaiEvent` parsing
  * Support for common mjai fields
  * Unknown extra fields do not crash parsing

* `state/player_state.py`

  * `PlayerState`
  * `Discard`
  * `Meld`

* `state/table_state.py`

  * `TableState`
  * `TableState.update(event)`
  * Implemented support for:

    * `start_kyoku`
    * `tsumo`
    * `dahai`
    * `reach`
    * `reach_accepted`
    * `dora`

* Tests:

  * tile parsing tests
  * mjai parsing tests
  * table state transition tests

Current verification:

```bash
cd packages/py-core
python -m pytest
```

The previous implementation passed all tests with:

```text
25 passed
```

## Goal of This Task

Enhance the state core from basic unit-test-level support to replay-level support.

The target is:

```text
mjai JSONL event stream
  -> replay runner
  -> TableState.update(event)
  -> state validation after each event
```

Do not implement UI.
Do not implement Mortal integration.
Do not implement LangChain.
Do not implement FastAPI.
Do not implement live platform capture.
Do not implement shanten, ukeire, scoring, or yaku yet.

Focus only on strengthening the state system.

## Required Work

### 1. Add a State Validator

Create:

```text
packages/py-core/mahjong_agent/state/validator.py
```

Implement a lightweight validation system for `TableState`.

It should check basic consistency after each event.

Required checks:

1. There are exactly four players.
2. Each player has a valid seat index.
3. No player hand should contain an impossible tile count.
4. Visible tile counts should not exceed 4 for any 34-kind tile.
5. Dora indicators should not create invalid tile counts.
6. Player scores should be integers.
7. `oya` should be in `[0, 1, 2, 3]` if set.
8. `current_actor` should be `None` or in `[0, 1, 2, 3]`.
9. `wall_remaining` should not be negative if tracked.
10. Discard tiles should be counted as visible tiles.
11. Meld tiles should be structurally valid.

Define a result type such as:

```python
@dataclass
class ValidationIssue:
    code: str
    message: str
    severity: str  # "warning" or "error"
```

and a function such as:

```python
def validate_table_state(table: TableState) -> list[ValidationIssue]:
    ...
```

Do not make validation too strict yet. Some warnings are acceptable because early mjai logs may not provide all information.

### 2. Add Meld Event Support

Extend `TableState.update(event)` to support these mjai events:

```text
chi
pon
daiminkan
ankan
kakan
```

Implementation requirements:

#### chi

When receiving a `chi` event:

* Add a `Meld` to the actor.
* Remove `consumed` tiles from actor hand when possible.
* Mark actor as not menzen.
* Update visible tile counts for exposed meld tiles.
* Set current actor to actor.

#### pon

When receiving a `pon` event:

* Add a `Meld` to the actor.
* Remove `consumed` tiles from actor hand when possible.
* Mark actor as not menzen.
* Update visible tile counts for exposed meld tiles.
* Set current actor to actor.

#### daiminkan

When receiving a `daiminkan` event:

* Add a `Meld` to the actor.
* Remove `consumed` tiles from actor hand when possible.
* Mark actor as not menzen.
* Update visible tile counts.
* Set current actor to actor.

#### ankan

When receiving an `ankan` event:

* Add a concealed kan `Meld` to the actor.
* Remove the four tiles from actor hand when possible.
* Keep `menzen = True`, because closed kan does not break menzen.
* Update visible tile counts only as appropriate for a closed kan.
* Set current actor to actor.

#### kakan

When receiving a `kakan` event:

* Upgrade an existing pon meld if possible.
* Remove the added tile from actor hand when possible.
* Update visible tile counts.
* Set current actor to actor.

If exact behavior is uncertain, implement a safe minimal version and add clear TODO comments.

Unsupported edge cases should not crash.

### 3. Improve Tile Removal Robustness

Currently `dahai` and later meld events need to remove tiles from a player's hand.

Add a helper method on `PlayerState`, for example:

```python
def remove_tile(self, tile: Tile, *, allow_red_equivalent: bool = True) -> Tile | None:
    ...
```

Expected behavior:

1. Prefer exact tile match.
2. If exact match is not found and `allow_red_equivalent=True`, allow normal five and red five to match by 34-kind index.
3. Return the removed tile if found.
4. Return `None` if the tile was not present.
5. Do not crash when the hand is incomplete.

This is important because some event sources may normalize red fives differently.

### 4. Add Replay Runner

Create:

```text
packages/py-core/mahjong_agent/replay/
├── __init__.py
└── runner.py
```

Implement functions:

```python
def load_mjai_jsonl(path: str | Path) -> list[MjaiEvent]:
    ...

def replay_events(events: Iterable[MjaiEvent], *, validate: bool = True) -> TableState:
    ...
```

Behavior:

1. Load JSONL line by line.
2. Parse each line into `MjaiEvent`.
3. Create a `TableState`.
4. Apply events in order.
5. If `validate=True`, run `validate_table_state` after each event.
6. If validation has errors, raise a clear exception showing:

   * event index
   * event type
   * validation issues
7. Warnings should not stop replay.

Add a small CLI entry point if convenient, but do not over-engineer it.

Example command:

```bash
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
```

### 5. Add Example Replay File

Create:

```text
packages/py-core/examples/simple_round.jsonl
```

It should include a small synthetic event stream with:

1. `start_kyoku`
2. `tsumo`
3. `dahai`
4. `reach`
5. `reach_accepted`
6. `dora`
7. at least one `pon` or `chi` event if easy to construct safely

The example does not need to represent a full real game yet, but it should be internally consistent enough to pass replay validation.

### 6. Add Tests

Add tests for:

```text
tests/test_validator.py
tests/test_meld_events.py
tests/test_replay_runner.py
```

Required test coverage:

1. Validator passes for a clean initial table.
2. Validator catches visible tile count greater than 4.
3. `chi` adds a meld and marks player as not menzen.
4. `pon` adds a meld and marks player as not menzen.
5. `ankan` adds a meld but keeps player menzen.
6. `kakan` does not crash.
7. `remove_tile` handles exact tile removal.
8. `remove_tile` handles red-five equivalence.
9. Replay runner loads JSONL.
10. Replay runner applies events in order.
11. Replay runner validates after each event.

### 7. Update README

Update:

```text
packages/py-core/README.md
```

Add:

1. How to run tests.
2. How to run the replay example.
3. Current supported mjai events.
4. Current limitations.

## Expected Final Check

Run:

```bash
cd packages/py-core
python -m pytest
```

All tests should pass.

Also test the replay example:

```bash
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
```

If module execution needs a small `if __name__ == "__main__"` block, add it.

## Important Constraints

* Keep the implementation simple.
* Do not add unnecessary dependencies.
* Do not implement full scoring.
* Do not implement shanten.
* Do not implement Mortal.
* Do not implement UI.
* Do not introduce LangChain.
* Do not couple state logic to Mahjong Soul, Tenhou, or any specific platform.
* Platform-specific adapters belong later under `sources/`.
* Core state must remain mjai-driven and platform-independent.

## Development Principle

This task is successful when the project can replay a small mjai JSONL event stream and validate state consistency after every event.
