# Current Task: M2 Rule Analysis Layer v1

We have completed:

## M1: Initial State Core

Implemented under `packages/py-core`:

* `protocol/tiles.py`

  * Tile representation
  * mjai tile string parsing
  * red five support
  * 34-kind normalization
  * terminal / honor / yaochu helpers

* `protocol/mjai.py`

  * Loose `MjaiEvent` parsing
  * Common mjai fields
  * Unknown extra fields do not crash parsing

* `state/player_state.py`

  * `PlayerState`
  * `Discard`
  * `Meld`
  * robust `remove_tile()`

* `state/table_state.py`

  * `TableState`
  * `TableState.update(event)`

Supported events:

* `start_kyoku`
* `tsumo`
* `dahai`
* `reach`
* `reach_accepted`
* `dora`
* `chi`
* `pon`
* `daiminkan`
* `ankan`
* `kakan`

## M1.5: State Core Enhancement

Also implemented:

* `state/validator.py`

  * structured validation issues
  * validation after each event

* `replay/runner.py`

  * JSONL loading
  * mjai event replay
  * validation-after-each-event

* `examples/simple_round.jsonl`

Current verification:

```bash
cd packages/py-core
python -m pytest
```

Expected previous result:

```text
36 passed
```

Replay example:

```bash
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
```

Expected previous result:

```text
Replayed 8 events. Last event: dora.
```

# Goal of This Task

Implement the first version of the rule analysis layer.

The target chain is:

```text
TableState
  -> self hand tiles
  -> ShantenCalculator
  -> UkeireCalculator
  -> RuleAnalysisResult
```

This task should implement:

1. Normal hand shanten
2. Chiitoitsu shanten
3. Kokushi shanten
4. Combined shanten
5. Tenpai wait detection
6. Ukeire calculation
7. A simple RuleAnalyzer service that uses current `TableState`

Do not implement UI.
Do not implement Mortal integration.
Do not implement LangChain.
Do not implement FastAPI.
Do not implement live platform capture.
Do not implement full yaku or scoring yet.
Do not implement danger tile analysis yet.

Focus only on shanten and ukeire.

# Required Work

## 1. Create Rules Package

Create:

```text
packages/py-core/mahjong_agent/rules/
├── __init__.py
├── shanten.py
├── ukeire.py
└── analyzer.py
```

Also create tests:

```text
packages/py-core/tests/test_shanten.py
packages/py-core/tests/test_ukeire.py
packages/py-core/tests/test_rule_analyzer.py
```

## 2. Implement Tile Count Helpers

In `rules/shanten.py` or a small helper module if needed, implement conversion from tiles to 34-count array.

Expected function:

```python
def tiles_to_counts34(tiles: Iterable[Tile]) -> list[int]:
    ...
```

Requirements:

1. Return a list of length 34.
2. Red fives normalize to normal five index.
3. Validate that no count exceeds 4 if strict mode is enabled.
4. Keep it simple and dependency-free.

## 3. Implement Chiitoitsu Shanten

Implement:

```python
def chiitoitsu_shanten(counts34: Sequence[int]) -> int:
    ...
```

Formula:

```text
6 - number_of_pairs + max(0, 7 - number_of_distinct_tile_kinds)
```

Requirements:

1. Return `-1` for completed chiitoitsu.
2. Return `0` for chiitoitsu tenpai.
3. Work on 13-tile and 14-tile hands.
4. Handle extra duplicates safely.

Example expectations:

```text
11223344556677m -> -1
1122334455667m  -> 0
1122334455668m  -> 1 or appropriate according to formula
```

Use actual valid mixed-suit test cases if easier.

## 4. Implement Kokushi Shanten

Implement:

```python
def kokushi_shanten(counts34: Sequence[int]) -> int:
    ...
```

Yaochu tile indices:

```text
1m, 9m, 1p, 9p, 1s, 9s, E, S, W, N, P, F, C
```

Formula:

```text
13 - unique_yaochu_count - has_yaochu_pair
```

Requirements:

1. Return `-1` for completed kokushi.
2. Return `0` for kokushi tenpai.
3. Work on 13-tile and 14-tile hands.

## 5. Implement Normal Hand Shanten

Implement:

```python
def normal_shanten(counts34: Sequence[int]) -> int:
    ...
```

This should calculate shanten for a standard hand:

```text
4 melds + 1 pair
```

Requirements:

1. Support sequences in suits.
2. Support triplets.
3. Support pairs.
4. Support incomplete sequences / taatsu.
5. Return `-1` for a complete standard hand.
6. Return `0` for tenpai.
7. Work on 13-tile and 14-tile hands.
8. Do not consider open melds in this first implementation unless easy to support cleanly.
9. Keep implementation readable and well-tested.

A recursive DFS implementation is acceptable.

Suggested algorithm:

```text
For each possible pair choice:
  remove pair
  recursively extract:
    - triplets
    - sequences
    - taatsu
  compute:
    shanten = 8 - 2 * melds - taatsu - pair
  cap taatsu so melds + taatsu <= 4
Also evaluate no-pair case.
Take minimum.
```

Important:
If the algorithm supports only closed hand counts for now, document the limitation clearly.

## 6. Implement Combined Shanten

Implement:

```python
@dataclass(frozen=True)
class ShantenResult:
    normal: int
    chiitoitsu: int
    kokushi: int
    best: int
    best_types: tuple[str, ...]

def calculate_shanten(tiles: Iterable[Tile]) -> ShantenResult:
    ...
```

Requirements:

1. Convert tiles to counts34.
2. Compute all three shanten types.
3. `best = min(normal, chiitoitsu, kokushi)`.
4. `best_types` includes all hand types tied for best.
5. Use type names:

   * `"normal"`
   * `"chiitoitsu"`
   * `"kokushi"`

## 7. Implement Tenpai Wait Detection

In `rules/ukeire.py`, implement:

```python
@dataclass(frozen=True)
class Wait:
    tile_kind: int
    remaining: int

def find_waits(tiles: Iterable[Tile], visible_counts34: Sequence[int] | None = None) -> list[Wait]:
    ...
```

Behavior:

1. Assume the input hand is 13 tiles and currently tenpai.
2. For each tile kind 0-33:

   * If remaining count is positive
   * Add that tile to the hand
   * If combined shanten becomes `-1`, it is a winning wait.
3. `remaining = 4 - visible_counts34[kind] - own_count[kind]`
4. If `visible_counts34` is `None`, treat all visible counts as zero except own hand.
5. Return sorted waits by tile kind.

Do not implement yaku validation yet. This is pure agari-shape wait detection.

## 8. Implement Ukeire Calculation

In `rules/ukeire.py`, implement:

```python
@dataclass(frozen=True)
class Ukeire:
    tile_kind: int
    remaining: int
    resulting_shanten: int

def calculate_ukeire(
    tiles: Iterable[Tile],
    visible_counts34: Sequence[int] | None = None,
) -> list[Ukeire]:
    ...
```

Behavior:

1. Compute current combined shanten.
2. For each tile kind 0-33:

   * If remaining count is positive
   * Add that tile to the hand
   * Compute new combined shanten
   * If new shanten is smaller than current shanten:

     * include it as ukeire
3. `remaining = 4 - visible_counts34[kind] - own_count[kind]`
4. If `visible_counts34` is `None`, treat all visible counts as zero except own hand.
5. Return sorted ukeire by:

   * lower resulting shanten first
   * then tile kind

Also implement:

```python
def total_ukeire_tiles(ukeire: Sequence[Ukeire]) -> int:
    ...
```

## 9. Implement RuleAnalyzer

In `rules/analyzer.py`, implement:

```python
@dataclass(frozen=True)
class RuleAnalysisResult:
    actor: int
    shanten: ShantenResult
    waits: list[Wait]
    ukeire: list[Ukeire]
    total_ukeire: int

class RuleAnalyzer:
    def analyze_player(self, table: TableState, actor: int) -> RuleAnalysisResult:
        ...
```

Behavior:

1. Read player hand from `table.players[actor].hand`.
2. Use `table.visible_tiles` if available.
3. Compute shanten.
4. If best shanten is 0, compute waits.
5. If best shanten is greater than or equal to 1, compute ukeire.
6. If best shanten is -1, waits and ukeire can be empty.
7. Return structured `RuleAnalysisResult`.

Do not analyze all four players yet. Only analyze one actor.

## 10. Add Tests

### `test_shanten.py`

Include tests for:

1. Completed normal hand returns `-1`.
2. Normal tenpai returns `0`.
3. Normal one-shanten returns `1`.
4. Completed chiitoitsu returns `-1`.
5. Chiitoitsu tenpai returns `0`.
6. Completed kokushi returns `-1`.
7. Kokushi tenpai returns `0`.
8. Red five normalizes correctly in shanten.
9. `calculate_shanten` returns the minimum among hand types.
10. `best_types` works when tied.

### `test_ukeire.py`

Include tests for:

1. Tenpai wait detection on a simple ryanmen wait.
2. Tenpai wait detection on tanki wait.
3. Ukeire improves shanten.
4. Ukeire remaining count respects visible tiles.
5. `total_ukeire_tiles` sums remaining counts.

### `test_rule_analyzer.py`

Include tests for:

1. Analyze player from a `TableState`.
2. Tenpai hand returns waits.
3. Non-tenpai hand returns ukeire.
4. Completed hand returns empty waits and ukeire.
5. Uses table visible tile counts.

## 11. Update README

Update:

```text
packages/py-core/README.md
```

Add:

1. Current rule-analysis features:

   * normal shanten
   * chiitoitsu shanten
   * kokushi shanten
   * waits
   * ukeire
2. Current limitations:

   * no yaku validation
   * no scoring
   * no full open-hand shanten support if not implemented
   * no Mortal integration yet
3. How to run tests.

# Expected Final Check

Run:

```bash
cd packages/py-core
python -m pytest
```

All tests should pass.

Also make sure the previous replay command still works:

```bash
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
```

# Important Constraints

* Keep the implementation simple and readable.
* Do not add unnecessary dependencies.
* Do not implement UI.
* Do not implement Mortal.
* Do not implement FastAPI.
* Do not implement LangChain.
* Do not implement live capture.
* Do not implement full scoring.
* Do not implement yaku validation.
* Do not couple rules to Mahjong Soul, Tenhou, or any platform.
* Preserve all existing tests.
* Do not break the existing replay runner.
* Do not over-engineer performance yet.

# Success Criteria

This task is successful when:

```text
TableState
  -> RuleAnalyzer.analyze_player(table, actor)
  -> shanten / waits / ukeire
```

works and all tests pass.
