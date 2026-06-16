# M11: Real Mortal Protocol Investigation and Adapter Spike

## Background

The project has completed M10: Realtime Transport Layer with WebSocket.

Current stable chain:

```text
MjaiEvent
  -> MahjongSession.apply_event(event)
  -> TableState.update(event)
  -> Validator
  -> RealtimeAgent
  -> SessionStepResult
  -> HTTP JSON response
  -> WebSocket pushed update
  -> ViewModel / web-debug
```

Current engine boundary already exists:

```text
engines/
  DecisionCandidate
  EngineDecision
  DecisionEngine protocol
  MockDecisionEngine
  MortalClient skeleton
```

Important current limitation:

* `MortalClient` is only a boundary skeleton.
* Real Mortal input/output protocol is not implemented.
* `MockDecisionEngine` is still the only working decision engine.
* The project must keep Mortal as an external decision engine, not as the agent itself.

## Goal

Investigate and formalize the real Mortal adapter boundary without destabilizing the existing runtime.

This milestone should produce a clean, testable adapter spike that defines how this project will talk to a real Mortal process or library later.

The goal is not to complete production Mortal inference.

The goal is to answer and encode:

1. What input payload shape should our adapter send to Mortal?
2. What output shape should our adapter expect from Mortal?
3. How should Mortal-specific decisions map into `EngineDecision` and `DecisionCandidate`?
4. How should adapter errors, timeouts, missing binaries, invalid output, and unsupported states be represented?
5. Where should protocol fixtures live?
6. How can future real Mortal integration be enabled without modifying `state`, `rules`, `agent`, `services`, or WebSocket transport logic?

## Design Principles

* Mortal remains an external decision engine.
* Do not treat Mortal as the project’s agent.
* `RealtimeAgent` remains the deterministic coordinator.
* `DecisionEngine` remains the abstraction boundary.
* Do not put Mortal-specific protocol logic into:

  * `state`
  * `rules`
  * `agent`
  * `services/session.py`
  * `api`
  * `view`
  * `sources`
* Keep mjai event history as the canonical bridge format where possible.
* Do not implement platform adapters in this task.
* Do not implement live capture in this task.
* Do not implement scoring/yaku validation in this task.
* Preserve existing tests.
* Do not modify completed task files.

## Required Work

### 1. Inspect current Mortal boundary

Review current files under:

```text
packages/py-core/mahjong_agent/engines/
```

Identify what already exists:

* `DecisionEngine`
* `DecisionCandidate`
* `EngineDecision`
* `MockDecisionEngine`
* `MortalClient`
* serialization helpers
* existing tests

Do not rewrite the engine boundary unless necessary.

Prefer additive changes.

### 2. Add Mortal protocol module

Add a Mortal-specific protocol module.

Suggested location:

```text
packages/py-core/mahjong_agent/engines/mortal_protocol.py
```

This module should define internal protocol dataclasses or typed dictionaries for the adapter spike.

Suggested concepts:

```python
MortalRequest
MortalResponse
MortalAction
MortalProtocolError
MortalProtocolResult
```

Exact names may be adjusted if the existing code style suggests better names.

The protocol layer should be responsible for:

* converting internal table/session state or mjai event history into a Mortal request payload
* parsing a Mortal response payload
* validating required fields
* mapping Mortal action/candidate output into `EngineDecision`
* raising or returning structured protocol errors

Keep this module independent from FastAPI and WebSocket.

### 3. Decide the adapter input source

For this milestone, prefer using one of the following as the adapter input source:

1. mjai event history accumulated by the session, or
2. a minimal table-state snapshot plus actor

Do not invent a platform-specific input.

If the current `MahjongSession` does not retain enough event history, do not redesign the whole session layer. Instead:

* add the smallest necessary event-history storage to `MahjongSession`, or
* add a TODO and create protocol fixtures using replay files.

Only modify `MahjongSession` if the change is small and clearly needed.

### 4. Add protocol fixture files

Add fixture examples under a test-oriented directory.

Suggested location:

```text
packages/py-core/tests/fixtures/mortal/
```

Include small JSON examples such as:

```text
request_simple_round_actor0.json
response_discard_5m.json
response_reach.json
response_invalid_missing_action.json
```

These fixtures do not need to match final Mortal production format if the real format is still uncertain.

However, they must clearly document the currently assumed adapter contract.

Each fixture should be small, readable, and used by tests.

### 5. Implement parser and mapper tests

Add tests for:

1. building a Mortal request from a simple replay/session state
2. parsing a valid Mortal response
3. mapping parsed Mortal candidates to `EngineDecision`
4. invalid response with missing action
5. invalid response with malformed candidate score
6. unsupported action type
7. protocol error does not crash `RealtimeAgent`
8. `MockDecisionEngine` behavior remains unchanged

Tests should not require a real Mortal binary.

### 6. Extend MortalClient skeleton safely

Update `MortalClient` so it can support a future real backend without requiring that backend now.

Expected behavior for this milestone:

* default `MortalClient` should remain safe when no real Mortal backend is configured
* it may raise a clear `NotImplementedError`, return a structured unavailable decision, or expose an explicit configuration error depending on current code style
* no test should depend on a real Mortal executable
* no subprocess should be launched unless explicitly configured in the test

If adding subprocess-related code, keep it isolated and do not make it active by default.

### 7. Add optional dry-run CLI if useful

If it fits the current project style, add a small CLI for protocol inspection.

Suggested module:

```text
packages/py-core/mahjong_agent/engines/mortal_cli.py
```

Possible usage:

```bash
python -m mahjong_agent.engines.mortal_cli build-request examples/simple_round.jsonl --actor 0
python -m mahjong_agent.engines.mortal_cli parse-response tests/fixtures/mortal/response_discard_5m.json
```

This CLI is optional. Add it only if it can be implemented cleanly and tested lightly.

Do not overbuild it.

### 8. Documentation update

Update current architecture or README documentation to state:

* Mortal integration is still behind `DecisionEngine`
* M11 adds a protocol spike and fixtures
* real Mortal execution is not yet production-enabled
* no platform adapter or live capture is introduced
* `MockDecisionEngine` remains the default working engine

Allowed docs:

```text
docs/ARCHITECTURE.md
packages/py-core/README.md
```

Do not modify completed task files.

## Non-goals

Do not implement:

* production real Mortal inference
* full subprocess lifecycle manager
* live capture
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* OCR
* Tauri
* scoring
* yaku validation
* polished UI
* authentication
* distributed session runtime
* Redis/pubsub
* LangChain or any agent framework

## Acceptance Criteria

The task is complete when:

1. Existing tests still pass.
2. New Mortal protocol tests pass.
3. `python -m pytest` passes.
4. No real Mortal binary is required for tests.
5. `MockDecisionEngine` still works.
6. `MortalClient` remains behind the `DecisionEngine` boundary.
7. Mortal-specific protocol code is isolated under `engines`.
8. No Mortal-specific logic leaks into `state`, `rules`, `agent`, `api`, `view`, or `sources`.
9. Protocol fixtures are added and used by tests.
10. Invalid Mortal responses produce clear structured errors or exceptions.
11. Existing HTTP and WebSocket behavior remains compatible.
12. Completed task files are not modified.

## Suggested Manual Verification

From `packages/py-core`:

```bash
python -m pytest
```

Existing replay checks should still work:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

If an optional Mortal protocol CLI is added:

```bash
python -m mahjong_agent.engines.mortal_cli build-request examples/simple_round.jsonl --actor 0
python -m mahjong_agent.engines.mortal_cli parse-response tests/fixtures/mortal/response_discard_5m.json
```

## Implementation Notes

Prefer this direction:

```text
TableState / event history
  -> Mortal protocol request builder
  -> MortalClient boundary
  -> Mortal protocol response parser
  -> EngineDecision
  -> RealtimeAgent
```

Do not do this:

```text
Mortal protocol
  -> modifies TableState directly
```

Do not do this:

```text
API/WebSocket layer
  -> knows Mortal response details
```

The adapter should make Mortal look like any other `DecisionEngine`.

If the real Mortal protocol is not fully known yet, encode the current assumption clearly in fixtures, tests, and documentation. Prefer a small explicit spike over a large speculative integration.
