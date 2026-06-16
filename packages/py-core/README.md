# mahjong-agent core

Python core for tracking mjai events into deterministic table state.

## Run tests

From this directory:

```bash
python -m pytest
```

## Run the replay example

From this directory:

```bash
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
```

## Run replay analysis

From this directory:

```bash
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
```

## Run replay analysis with an engine

From this directory:

```bash
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

The replay analysis flow is:

```text
mjai JSONL
  -> TableState
  -> Validator
  -> RuleAnalyzer
  -> shanten / waits / ukeire
```

The replay engine analysis flow adds the external engine boundary:

```text
TableState
  -> RuleAnalyzer
  -> MockDecisionEngine / MortalClient boundary
  -> structured decision output
```

## Rule analysis features

The first rule-analysis layer supports:

* normal hand shanten
* chiitoitsu shanten
* kokushi shanten
* combined best shanten result
* tenpai wait detection
* ukeire calculation
* one-player `RuleAnalyzer` over `TableState`

## Engine boundary

The `engines/` package defines common decision engine structures:

* `DecisionCandidate`
* `EngineDecision`
* `DecisionEngine`

`MockDecisionEngine` returns deterministic discard candidates from the current
hand and is intended for tests and replay plumbing.

`MortalClient` is a subprocess-boundary skeleton only. It can build a generic
JSON-serializable input payload and parse a simple generic candidate output, but
the real Mortal wire protocol is not implemented yet.

## Supported mjai events

`TableState.update(event)` currently handles:

* `start_kyoku`
* `tsumo`
* `dahai`
* `chi`
* `pon`
* `daiminkan`
* `ankan`
* `kakan`
* `reach`
* `reach_accepted`
* `dora`

Other parsed mjai events are ignored for now and should not crash state updates.

## Current limitations

This package tracks core state and performs basic shape analysis only. It does
not implement UI, real Mortal protocol integration, real model weights, yaku
validation, full scoring, danger analysis, live capture, or platform-specific
adapters.

The current shanten implementation is focused on closed hand tile counts. It
does not yet fully account for open melds when calculating shanten.
