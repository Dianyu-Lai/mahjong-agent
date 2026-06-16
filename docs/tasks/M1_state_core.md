You are working on a new project named `mahjong-agent`.

Read the project context first if these files exist:

* `AGENTS.md`
* `docs/PROJECT_CONTEXT.md`
* `docs/ARCHITECTURE.md`
* `docs/CURRENT_TASK.md`

Your current task is only to implement the first version of the core state system for a real-time Japanese riichi mahjong assistant.

Do not implement UI.
Do not implement Mortal integration.
Do not implement LangChain.
Do not implement live platform capture.
Do not implement scoring or full yaku logic yet.

The goal of this step is:

`mjai event -> TableState.update(event) -> correct internal game state`

Create the following Python package structure:

```text
packages/py-core/
├── pyproject.toml
├── mahjong_agent/
│   ├── __init__.py
│   ├── protocol/
│   │   ├── __init__.py
│   │   ├── tiles.py
│   │   └── mjai.py
│   └── state/
│       ├── __init__.py
│       ├── player_state.py
│       └── table_state.py
└── tests/
    ├── test_tiles.py
    ├── test_mjai.py
    └── test_table_state.py
```

Use Python 3.11+.

Use clean dataclasses or pydantic models where appropriate. Prefer simple, readable code over over-engineering.

Implement `protocol/tiles.py`.

Requirements:

1. Define a `Tile` type.
2. Support manzu, pinzu, souzu, and honor tiles.
3. Support red fives.
4. Parse mjai tile strings such as:

   * `1m`
   * `5m`
   * `5mr`
   * `9p`
   * `1s`
   * `E`
   * `S`
   * `W`
   * `N`
   * `P`
   * `F`
   * `C`
5. Convert internal tile back to mjai string.
6. Provide a 34-kind normalized index:

   * `0-8`: 1m-9m
   * `9-17`: 1p-9p
   * `18-26`: 1s-9s
   * `27-33`: E, S, W, N, P, F, C
7. Red five should normalize to the same kind index as normal five.
8. Add helper methods:

   * `is_honor`
   * `is_terminal`
   * `is_yaochu`
   * `kind_index`
   * `from_mjai`
   * `to_mjai`

Implement `protocol/mjai.py`.

Requirements:

1. Define `MjaiEvent`.
2. It should parse raw JSON dictionaries.
3. Support at least these event types:

   * `start_kyoku`
   * `tsumo`
   * `dahai`
   * `chi`
   * `pon`
   * `daiminkan`
   * `ankan`
   * `kakan`
   * `dora`
   * `reach`
   * `reach_accepted`
   * `hora`
   * `ryukyoku`
   * `end_kyoku`
   * `end_game`
4. Include common fields:

   * `type`
   * `actor`
   * `target`
   * `pai`
   * `consumed`
   * `tehais`
   * `scores`
   * `bakaze`
   * `kyoku`
   * `honba`
   * `kyotaku`
   * `oya`
   * `dora_marker`
5. Do not enforce overly strict validation yet. Unknown extra fields should not crash parsing.

Implement `state/player_state.py`.

Requirements:

1. Define `PlayerState`.
2. It should contain:

   * `seat`
   * `hand`
   * `discards`
   * `melds`
   * `riichi_declared`
   * `riichi_accepted`
   * `menzen`
   * `score`
   * `wind`
3. Define lightweight structures for:

   * `Discard`
   * `Meld`
4. `Discard` should store:

   * tile
   * tsumogiri flag
   * riichi declaration flag if relevant
5. `Meld` should store:

   * type
   * tiles
   * actor
   * target

Implement `state/table_state.py`.

Requirements:

1. Define `TableState`.
2. It should contain:

   * four `PlayerState` objects
   * `bakaze`
   * `kyoku`
   * `honba`
   * `kyotaku`
   * `oya`
   * `turn`
   * `dora_indicators`
   * `visible_tiles`
   * `wall_remaining`
   * `last_event`
   * `current_actor`
3. Implement `TableState.update(event: MjaiEvent)`.
4. For this first version, fully support:

   * `start_kyoku`
   * `tsumo`
   * `dahai`
   * `reach`
   * `reach_accepted`
   * `dora`
5. For `start_kyoku`:

   * reset the table state for a new round
   * initialize four player states
   * initialize scores if present
   * initialize dealer
   * initialize round wind
   * initialize starting hands from `tehais` if present
   * initialize dora indicator if present
6. For `tsumo`:

   * add tile to actor hand
   * set current actor
   * decrease wall remaining if reasonable
7. For `dahai`:

   * remove tile from actor hand
   * append to actor discards
   * update visible tile count
   * detect tsumogiri when possible
8. For `reach`:

   * mark `riichi_declared = True`
9. For `reach_accepted`:

   * mark `riichi_accepted = True`
   * subtract 1000 points from the actor if scores are being tracked
   * increase `kyotaku` by 1
10. For `dora`:

* append dora indicator

11. Unsupported events should not crash. They may be ignored for now with a clear TODO comment.

Add tests.

Test `tiles.py`:

1. Parse normal suit tiles.
2. Parse honor tiles.
3. Parse red five.
4. Convert tile back to mjai string.
5. Check normalized 34-kind index.
6. Check `is_terminal`, `is_honor`, and `is_yaochu`.

Test `mjai.py`:

1. Parse a `start_kyoku` event.
2. Parse a `tsumo` event.
3. Parse a `dahai` event.
4. Unknown extra fields should not crash.

Test `table_state.py`:

1. `start_kyoku` initializes four players.
2. `start_kyoku` loads starting hands.
3. `tsumo` adds a tile to the correct player hand.
4. `dahai` removes the tile and adds it to the discard river.
5. `reach` updates riichi declaration state.
6. `reach_accepted` updates riichi accepted state and kyotaku.
7. `dora` adds a dora indicator.

Also add a minimal `README.md` inside `packages/py-core/` explaining how to run tests.

Use pytest.

After implementing, run:

```bash
cd packages/py-core
python -m pytest
```

Make sure all tests pass.

Keep the code modular. This first step is the foundation for later:

`TableState -> RuleAnalyzer -> MortalClient -> RealtimeAgent -> UI`

But do not implement those later layers yet.
