# mahjong-agent-core

Experimental Rust rewrite of the deterministic backend core.

This crate intentionally lives beside the existing Python implementation. It
does not replace the FastAPI service, web-debug UI, Mortal subprocess wrappers,
or platform adapters yet.

Current scope:

```text
mjai JSON event
  -> MjaiEvent
  -> TableState::update()
  -> RuleAnalyzer
```

Implemented modules:

* `protocol`: mjai tile and event parsing.
* `state`: `PlayerState`, `TableState`, discards, melds, visible tiles.
* `rules`: shanten, waits, ukeire, fixed-meld support, draw-phase discard
  options, and table-facing analysis.
* `replay`: JSONL loading and replay into table state.

Out of scope for this first Rust pass:

* API server;
* WebSocket transport;
* Mortal/Akagi subprocess engines;
* live platform capture;
* scoring and yaku validation;
* polished UI.

Example:

```rust
use mahjong_agent_core::{MjaiEvent, RuleAnalyzer, TableState};

let raw = serde_json::json!({
    "type": "start_kyoku",
    "bakaze": "E",
    "kyoku": 1,
    "honba": 0,
    "kyotaku": 0,
    "oya": 0,
    "tehais": [
        ["1m","2m","3m","4m","5m","6m","7m","8m","9m","1p","1p","E","E"],
        [], [], []
    ]
});

let event = MjaiEvent::from_value(raw).unwrap();
let mut table = TableState::new();
table.update(&event);

let result = RuleAnalyzer::new().analyze_player(&table, 0).unwrap();
println!("best shanten = {}", result.shanten.best);
```
