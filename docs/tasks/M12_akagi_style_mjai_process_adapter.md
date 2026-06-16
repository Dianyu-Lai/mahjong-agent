# M12: Akagi-style mjai Bot Process Adapter

## Background

The project has completed M11: Mortal Protocol Investigation and Adapter Spike.

Current stable chain:

```text
MjaiEvent
  -> MahjongSession.apply_event(event)
  -> TableState.update(event)
  -> Validator
  -> RealtimeAgent
  -> DecisionEngine boundary
  -> SessionStepResult
  -> HTTP JSON response
  -> WebSocket pushed update
  -> ViewModel / web-debug
```

M11 added:

* `mahjong_agent.engines.mortal_protocol`
* `MortalRequest`
* `MortalResponse`
* `MortalAction`
* `MortalProtocolError`
* request construction from `TableState` plus optional mjai `event_history`
* response parsing and mapping into `EngineDecision`
* fixtures under `tests/fixtures/mortal/`
* safer `MortalClient` error handling
* tests proving that real Mortal is still not required

Important current limitation:

* Real external Mortal execution is still not connected.
* `MockDecisionEngine` remains the only fully usable runtime engine.
* `MortalClient` is still a safe boundary, not a production inference adapter.

## Goal

Add an optional Akagi-style mjai bot process adapter.

This adapter should allow the project to communicate with an external mjai-compatible bot process through stdin/stdout JSON lines.

The intended future use is to run a Mortal-compatible bot wrapper out of process.

This task should implement the local subprocess communication boundary only. It must not vendor Mortal code, copy Akagi code, implement platform capture, or make real Mortal mandatory.

## Reference Direction

Use Akagi’s mjai bot protocol as the design reference:

* The host spawns a bot process.
* The host sends a newline-terminated JSON array of mjai events to the bot’s stdin.
* The bot writes exactly one newline-terminated JSON reaction object to stdout.
* stdout is protocol-only.
* stderr is used for logs/diagnostics.
* `{"type": "none"}` means no action.
* The bot seat may be passed through argv/env.
* The process should have a timeout budget.
* Malformed output, no output, timeout, non-zero exit, and broken pipe must be handled cleanly.

Do not copy Akagi code.

Implement only the minimum process adapter needed by `mahjong-agent`.

## Design Principles

* Mortal remains an external decision engine.
* The project’s agent remains `RealtimeAgent`.
* `DecisionEngine` remains the abstraction boundary.
* HTTP remains the write path.
* WebSocket remains a subscription/push layer.
* Do not put subprocess or Mortal-specific logic into:

  * `state`
  * `rules`
  * `agent`
  * `api`
  * `view`
  * `sources`
* Keep mjai event history as the bridge format.
* Do not implement live capture.
* Do not implement Mahjong Soul or Tenhou adapters.
* Do not implement scoring or yaku validation.
* Preserve all existing tests.
* Do not modify completed task files.

## Required Work

### 1. Inspect the current engine boundary

Review:

```text
packages/py-core/mahjong_agent/engines/
```

Understand current:

* `DecisionEngine`
* `DecisionCandidate`
* `EngineDecision`
* `MockDecisionEngine`
* `MortalClient`
* `mortal_protocol.py`
* existing engine tests

Prefer additive changes.

Do not break `MockDecisionEngine`.

### 2. Add an mjai process adapter module

Add a new module such as:

```text
packages/py-core/mahjong_agent/engines/mjai_process.py
```

or another clean name under `engines`.

The module should define:

```python
MjaiProcessConfig
MjaiProcessError
MjaiProcessResult
MjaiBotProcess
```

Exact names may be adjusted to match current code style.

The process adapter should support:

* configurable command
* configurable working directory
* configurable environment variables
* configurable actor/player id
* configurable timeout seconds
* sending one batch of mjai events as a JSON array line
* reading exactly one JSON response line
* capturing stderr for diagnostics
* clean process termination
* explicit unavailable/error states

### 3. Decide persistent vs one-shot mode carefully

Prefer a simple and testable implementation.

Acceptable approaches:

#### Option A: one-shot process per decision

For each decision:

1. start process
2. send one JSON event batch
3. read one JSON reaction
4. terminate process

This is easier to test but less faithful to Akagi/Mortal runtime behavior.

#### Option B: persistent process per engine instance

For each engine instance:

1. start process once
2. send event batches incrementally
3. read one reaction per batch
4. close process on session end or explicit shutdown

This is closer to Akagi and better for real Mortal.

Codex should inspect the current `DecisionEngine` lifecycle and choose the smallest safe implementation. If persistent lifecycle does not fit the existing session/engine structure cleanly, implement one-shot mode first and document the limitation.

Do not redesign the whole session runtime in this task.

### 4. Add an engine wrapper behind `DecisionEngine`

Add a usable `DecisionEngine` implementation that wraps the process adapter.

Suggested name:

```python
MjaiBotDecisionEngine
```

or:

```python
ExternalMjaiDecisionEngine
```

It should:

* accept a process config
* use `MahjongSession` event history if available
* send mjai events to the subprocess
* parse the returned mjai reaction
* map the reaction into `EngineDecision`
* return a safe unavailable/error decision when the subprocess fails, depending on current engine style

If the current `DecisionEngine.analyze(...)` signature does not expose event history, make the smallest compatible change. Prefer passing event history through the engine boundary only if it can be done without affecting state/rules/agent purity.

Do not duplicate rule analysis inside the process engine.

### 5. Integrate with `MortalClient` without making it mandatory

Update `MortalClient` so it can optionally delegate to the mjai process adapter when configured.

Expected behavior:

* default `MortalClient` still does not launch anything
* missing command gives a clear configuration error
* configured command runs through the new process adapter
* real Mortal binary is not required for tests
* no subprocess is launched by default in normal test runs

Keep `MockDecisionEngine` as the default working engine.

### 6. Add test fixture bots

Add small fake bot scripts under tests.

Suggested location:

```text
packages/py-core/tests/fixtures/mjai_bots/
```

Example fake bots:

```text
discard_bot.py
none_bot.py
malformed_stdout_bot.py
stderr_bot.py
slow_bot.py
exit_nonzero_bot.py
```

These should be tiny Python scripts used only by tests.

Examples:

* `discard_bot.py`: reads one JSON array line and returns a discard action.
* `none_bot.py`: returns `{"type": "none"}`.
* `malformed_stdout_bot.py`: prints invalid JSON.
* `stderr_bot.py`: writes diagnostic text to stderr and returns a valid action.
* `slow_bot.py`: sleeps longer than timeout.
* `exit_nonzero_bot.py`: exits with non-zero code.

### 7. Add process adapter tests

Add tests for:

1. successful subprocess reaction
2. `none` reaction
3. malformed stdout
4. timeout
5. non-zero exit
6. stderr capture does not corrupt protocol
7. missing command or binary
8. mapping subprocess reaction to `EngineDecision`
9. `MortalClient` default remains safe and does not launch a process
10. `MockDecisionEngine` behavior remains unchanged

Tests must not require real Mortal.

### 8. Add CLI support if current CLI structure allows it

If the existing CLIs already accept `--engine mock` and `--engine none`, add an optional external mjai process engine mode.

Suggested shape:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mjai-process --engine-command "python tests/fixtures/mjai_bots/discard_bot.py"
```

or a simpler equivalent.

Do this only if it fits cleanly.

Do not make this CLI mandatory for normal usage.

### 9. Update docs

Update current documentation only.

Allowed files:

```text
docs/ARCHITECTURE.md
packages/py-core/README.md
```

Document:

* M12 adds an Akagi-style mjai subprocess adapter
* this adapter is local and optional
* it is not live capture
* it is not a platform adapter
* it does not vendor Mortal or Akagi code
* it keeps Mortal/mjai bot execution behind `DecisionEngine`
* `MockDecisionEngine` remains the default
* real Mortal configuration is still user-provided

Do not modify completed task files.

## Non-goals

Do not implement:

* platform live capture
* Mahjong Soul adapter
* Tenhou adapter
* Akagi HUD
* Akagi frontend
* Tauri
* browser proxy
* Chrome DevTools Protocol capture
* real Mortal model download
* Mortal weight management
* AGPL code vendoring
* scoring
* yaku validation
* polished UI
* authentication
* distributed runtime
* Redis/pubsub
* LangChain or any agent framework

## Acceptance Criteria

The task is complete when:

1. Existing tests still pass.
2. New subprocess adapter tests pass.
3. `python -m pytest` passes.
4. No real Mortal binary is required.
5. No Akagi or Mortal source code is copied into this repository.
6. `MockDecisionEngine` still works.
7. `MortalClient` remains safe by default.
8. A fake mjai bot process can return a valid action and be mapped into `EngineDecision`.
9. malformed output, timeout, non-zero exit, and missing binary produce clear errors.
10. stderr diagnostics do not corrupt stdout protocol parsing.
11. No subprocess logic leaks into `state`, `rules`, `agent`, `api`, `view`, or `sources`.
12. Existing HTTP and WebSocket behavior remains compatible.
13. Completed task files are not modified.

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

If CLI support is added:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mjai-process --engine-command "python tests/fixtures/mjai_bots/discard_bot.py"
```

## Implementation Notes

Preferred architecture:

```text
MahjongSession event_history
  -> External mjai process adapter
  -> stdout mjai reaction
  -> mortal_protocol / reaction mapper
  -> EngineDecision
  -> RealtimeAgent
```

Avoid:

```text
API/WebSocket
  -> knows subprocess details
```

Avoid:

```text
state/rules
  -> knows Mortal or mjai bot process details
```

Avoid:

```text
copy Akagi/Mortal code into this repository
```

The adapter should make an external mjai bot look like any other `DecisionEngine`.

If the existing runtime does not yet support a persistent bot lifecycle cleanly, implement the smallest safe one-shot adapter first, with tests and documentation.
