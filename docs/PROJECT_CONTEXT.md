# Project Context

## Project Name

`mahjong-agent`

## Project Goal

This project is a real-time Japanese riichi mahjong assistant.

The final goal is to build a local real-time table analysis tool that can observe a mahjong game state, reconstruct the current table state, analyze the hand, and provide real-time decision assistance.

The project is not focused on competitive data analytics. It is focused on real-time assistance, replay review, and player training.

## Product Direction

The system should eventually support:

1. Real-time hand analysis

   * shanten
   * ukeire
   * waits
   * rough hand value estimation

2. Real-time decision assistance

   * discard recommendation
   * riichi decision
   * call decision
   * attack/defense suggestion
   * dangerous tile analysis

3. Replay review

   * compare actual actions with AI recommendations
   * identify possible mistakes
   * review decision points

4. Player training system

   * generate training questions from replay data
   * identify recurring weaknesses
   * classify mistakes by type

## Core Idea

The project should use `mjai` events as the central protocol.

The main flow is:

```text
mjai event stream
  -> TableState.update(event)
  -> state validation
  -> rule analysis
  -> Mortal decision engine
  -> realtime assistant output
```

## Mortal

Mortal is an external riichi mahjong AI engine.

In this project, Mortal should be treated as an external decision engine, not as the application itself.

Mortal should be called through a clear process boundary, such as JSONL stdin/stdout.

Do not copy Mortal source code into this project.

## mjai-reviewer

`mjai-reviewer` may be used later for replay review.

It should also be treated as an external tool.

## Current Technical Direction

Backend core first:

* Python 3.11+
* pytest
* dataclasses or pydantic
* mjai event format
* SQLite later
* FastAPI later

Frontend later:

* React
* TypeScript
* Tauri desktop app

## Completed Stages

### Current progress snapshot

The implementation has advanced beyond the early M1-M2 outline below. M1-M37
are present on the local main line, covering the deterministic core, local API
and WebSocket transport, subprocess engine boundaries and guardrails,
recording/review/regression tooling, debug UI, decision-point indexing, and an
API for already-normalized live mjai events. M38 capture reconnaissance is
complete, M39 hardened the screen-recognizer prototype, M40 completed
fixed-meld rule correctness, and M41 completed draw-phase discard analysis.
M42 carried those results into recording review and decision points, M43-M45
completed engine/shape/actual linkage and golden coverage, and M46-M49 built a
passive real-table hand-analysis loop with stable observations, slot-aware
matching, and automatic meld-count inference. See `docs/CURRENT_TASK.md` for
the exact active scope.

The sections below remain useful as historical foundation, but
`docs/ARCHITECTURE.md` and `docs/CURRENT_TASK.md` are authoritative for the
current implementation.

### M1: Initial State Core

Implemented:

* tile representation
* mjai tile parsing
* red five support
* 34-kind normalization
* MjaiEvent parsing
* PlayerState
* TableState
* TableState.update(event)

Supported events:

* start_kyoku
* tsumo
* dahai
* reach
* reach_accepted
* dora

### M1.5: State Core Enhancement

Implemented:

* state validator
* chi / pon / kan support
* robust tile removal with red-five equivalence
* mjai JSONL replay runner
* example replay file
* validation after each event

Supported additional events:

* chi
* pon
* daiminkan
* ankan
* kakan

### M2: Rule Analysis Layer v1

Implemented or planned depending on current branch:

* normal hand shanten
* chiitoitsu shanten
* kokushi shanten
* combined shanten result
* wait detection
* ukeire calculation
* RuleAnalyzer.analyze_player(table, actor)

## Development Priorities

Current priority order:

1. Stable state reconstruction
2. Rule analysis
3. Replay analysis integration
4. Mortal subprocess integration
5. Realtime agent coordination
6. UI
7. Live platform adapters
8. Replay review
9. Training system

## Non-Goals for Early Stages

Do not implement these too early:

* full UI
* live platform capture
* Mortal integration before state and rules are stable
* scoring before shanten and ukeire are reliable
* LangChain-style LLM agent
* platform-specific logic inside core state modules
