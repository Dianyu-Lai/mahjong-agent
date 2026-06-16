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

## Run replay analysis with the realtime agent

From this directory:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

## Run the session service CLI

From this directory:

```bash
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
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

The realtime agent coordinates rule analysis and a decision engine:

```text
TableState
  -> RuleAnalyzer
  -> DecisionEngine
  -> RealtimeAgent
  -> structured agent output
```

The session service is the event-driven runtime core:

```text
MjaiEvent
  -> MahjongSession
  -> TableState
  -> Validator
  -> RealtimeAgent
  -> SessionStepResult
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

## RealtimeAgent

`RealtimeAgent` is a deterministic backend coordinator. It is not a LangChain
agent and does not call any LLM. It runs `RuleAnalyzer`, optionally runs a
`DecisionEngine`, selects the top-ranked engine candidate as the recommended
action, and returns structured output with a short deterministic explanation.

## Session service

`MahjongSession` owns a `TableState`, applies incoming `MjaiEvent` objects,
keeps event history, validates state after each event, and runs `RealtimeAgent`
when the configured actor's hand is available. It is the reusable runtime core
that future realtime transports, desktop UI, and replay tools can share.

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
not implement UI, FastAPI, real Mortal protocol integration, real model weights,
yaku validation, full scoring, danger analysis, live capture, or
platform-specific adapters.

The current shanten implementation is focused on closed hand tile counts. It
does not yet fully account for open melds when calculating shanten.
