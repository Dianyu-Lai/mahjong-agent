# M14: Session-scoped Persistent mjai Process Lifecycle

## Background

The project has completed M13: Engine Runtime Configuration and Debug Engine Selection.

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

M12 added an Akagi-style mjai bot subprocess adapter in one-shot mode:

```text
decision request
  -> start process
  -> send one JSON array line of mjai events
  -> read one JSON reaction line
  -> terminate process
```

M13 added centralized engine runtime config:

* `none`
* `mock`
* `mjai-process`
* `mortal`

External subprocess engines are local/debug-only and require explicit FastAPI opt-in through:

```text
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1
```

Current limitation:

* `mjai-process` is usable, but only in one-shot mode.
* Real mjai/Mortal-style bots are usually better represented as persistent per-session processes.
* Session reset/delete does not yet own a persistent external engine lifecycle.
* There is no explicit engine shutdown/restart/health behavior for long-running subprocess engines.

## Goal

Add an optional session-scoped persistent mjai process lifecycle.

The goal is to support this mode:

```text
create session
  -> start external mjai bot process once
  -> each decision sends current/incremental mjai events
  -> read one reaction per decision
  -> reset/delete closes or restarts process safely
```

This task should not implement production Mortal inference.

This task should not require a real Mortal binary.

This task should use fake persistent test bots.

## Design Principles

* `DecisionEngine` remains the abstraction boundary.
* `RealtimeAgent` remains the deterministic coordinator.
* HTTP remains the write path.
* WebSocket remains a subscription/push layer.
* Persistent subprocess lifecycle belongs under the engine/session boundary, not in `state`, `rules`, `view`, or `sources`.
* `MockDecisionEngine` must remain default and unchanged.
* One-shot `mjai-process` behavior must remain supported.
* Persistent mode must be explicitly configured.
* FastAPI external subprocess engines must remain guarded by `MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1`.
* Preserve all existing tests.
* Do not modify completed task files.

## Required Work

### 1. Extend mjai process config with lifecycle mode

Extend the engine config to distinguish one-shot and persistent process modes.

Suggested config field:

```python
lifecycle: Literal["one-shot", "persistent"]
```

or:

```python
persistent: bool
```

Prefer a clear explicit enum if consistent with existing style.

Expected behavior:

* default remains current one-shot mode
* persistent mode must be opt-in
* existing CLI/API configs must remain backward compatible

Example API config:

```json
{
  "actor": 0,
  "engine": {
    "kind": "mjai-process",
    "command": ["python", "tests/fixtures/mjai_bots/persistent_discard_bot.py"],
    "timeout_seconds": 1.0,
    "lifecycle": "persistent"
  }
}
```

Example CLI:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl \
  --actor 0 \
  --engine mjai-process \
  --engine-command "python tests/fixtures/mjai_bots/persistent_discard_bot.py" \
  --engine-lifecycle persistent
```

Exact argument names may follow existing CLI style.

### 2. Add persistent process adapter

Extend or add a process adapter class under:

```text
packages/py-core/mahjong_agent/engines/mjai_process.py
```

Possible names:

```python
PersistentMjaiBotProcess
PersistentMjaiBotDecisionEngine
```

or integrate into existing `MjaiBotProcess` / `MjaiBotDecisionEngine` if clean.

Required behavior:

* start subprocess lazily or during engine construction
* send newline-terminated JSON array payload to stdin
* read exactly one newline-terminated JSON reaction from stdout
* keep stdout protocol-only
* capture stderr diagnostics where feasible
* detect broken pipe
* detect process exit
* detect timeout
* support explicit close/shutdown
* support idempotent close
* expose safe health/status summary
* never require real Mortal in tests

Do not overbuild a full supervisor.

Keep restart policy minimal.

### 3. Define restart/reset behavior

Implement simple lifecycle semantics.

Recommended:

* session create with persistent engine: process starts lazily on first prediction or eagerly if simpler
* session reset:

  * close old persistent process
  * create a fresh engine/process for the reset session if the session keeps same engine config
* session delete:

  * close persistent process
  * remove session
* process failure:

  * return clear engine error/unavailable decision
  * mark engine status unhealthy
  * do not crash `MahjongSession`, HTTP API, or WebSocket broadcast

Do not implement automatic infinite restart loops.

If implementing one retry is simple, document it; otherwise avoid retry.

### 4. Add close hook to session/engine boundary

The current `DecisionEngine` protocol may not have lifecycle hooks.

Add the smallest compatible lifecycle hook.

Possible approach:

```python
class ClosableDecisionEngine(Protocol):
    def close(self) -> None: ...
```

or duck-typed cleanup:

```python
close = getattr(engine, "close", None)
if callable(close):
    close()
```

Required places to clean up:

* session reset
* session delete
* SessionManager deletion
* tests that construct persistent engines

Do not force all engines to implement close.

`MockDecisionEngine` should remain simple.

### 5. Extend engine info/status

Expose safe engine lifecycle information in session details/view where appropriate.

Example:

```json
{
  "engine": {
    "kind": "mjai-process",
    "lifecycle": "persistent",
    "configured": true,
    "status": "running"
  }
}
```

Allowed statuses can be simple:

```text
not_started
running
closed
failed
unavailable
```

Do not expose secrets or environment variables.

Do not expose full stderr by default in normal session view.

It is acceptable to expose a short redacted diagnostic string in debug output if current style supports it.

### 6. Update CLI support

Update CLIs that currently support engine config:

```text
mahjong_agent.replay.agent_analyze
mahjong_agent.services.session_cli
mahjong_agent.sources.source_cli
```

Add lifecycle option if clean:

```bash
--engine-lifecycle one-shot
--engine-lifecycle persistent
```

Default must preserve existing behavior.

No CLI should require real Mortal.

### 7. Update FastAPI behavior

Update session creation to accept persistent lifecycle in engine config.

Requirements:

* old session create shape remains compatible
* one-shot mjai-process still works
* persistent mjai-process requires `MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1`
* invalid lifecycle gives clear HTTP error
* reset cleans up/reinitializes persistent engine
* delete closes persistent engine
* WebSocket updates remain compatible

### 8. Update web-debug

Update `apps/web-debug` engine section.

Minimum UI:

* lifecycle select for process-style engines:

  * one-shot
  * persistent
* display safe engine info/status from session response
* existing create/session/replay/event/WebSocket flows must continue to work
* no polished UI required

### 9. Add fake persistent bot fixtures

Add fake test bots under:

```text
packages/py-core/tests/fixtures/mjai_bots/
```

Suggested fixtures:

```text
persistent_discard_bot.py
persistent_none_bot.py
persistent_counting_bot.py
persistent_exit_after_one_bot.py
persistent_slow_second_response_bot.py
```

Expected behavior:

* persistent bot reads multiple JSON array lines from stdin
* writes one JSON reaction line per input
* flushes stdout after each reaction
* logs only to stderr
* never depends on Mortal

### 10. Add tests

Add tests covering:

1. one-shot mode remains unchanged
2. persistent process can answer multiple predictions using one process
3. persistent bot receives multiple event batches
4. persistent reaction maps to `EngineDecision`
5. persistent `none` reaction maps safely
6. broken pipe/process exit is handled clearly
7. timeout is handled clearly
8. close is idempotent
9. session reset closes old persistent process and creates/reuses a clean lifecycle
10. session delete closes persistent process
11. API rejects persistent subprocess engine unless env guard is enabled
12. API accepts persistent subprocess engine when env guard is enabled
13. WebSocket compatibility with persistent engine session
14. CLI supports lifecycle option if implemented
15. `MockDecisionEngine` remains unchanged
16. `MortalClient` default remains safe

Use monkeypatch/env isolation where needed.

No test should require real Mortal.

### 11. Documentation update

Update only current docs:

```text
docs/ARCHITECTURE.md
packages/py-core/README.md
apps/web-debug/README.md
```

Document:

* one-shot and persistent mjai-process lifecycle modes
* persistent mode is session-scoped and local/debug-only
* external process execution remains opt-in in FastAPI
* reset/delete cleanup behavior
* this is not production Mortal inference
* this is not live capture or platform adapter
* real Mortal binary/model is still user-provided and not required for tests

Do not modify completed task files.

## Non-goals

Do not implement:

* production Mortal model integration
* Mortal model download
* Mortal weight management
* platform live capture
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* OCR
* Tauri
* scoring
* yaku validation
* polished UI
* authentication
* distributed runtime
* Redis/pubsub
* complex process supervisor
* automatic infinite restart
* LangChain or any agent framework

## Acceptance Criteria

The task is complete when:

1. Existing tests still pass.
2. New persistent process lifecycle tests pass.
3. `python -m pytest` passes.
4. One-shot mjai-process mode still works.
5. Persistent mjai-process mode works with fake persistent bots.
6. Persistent process can serve multiple predictions without restarting each time.
7. Session reset/delete closes persistent processes safely.
8. API external engine env guard remains enforced.
9. WebSocket behavior remains compatible.
10. web-debug can choose one-shot or persistent lifecycle for process-style engines.
11. No real Mortal binary is required.
12. No subprocess lifecycle logic leaks into `state`, `rules`, `view`, or `sources`.
13. Completed task files are not modified.

## Suggested Manual Verification

From `packages/py-core`:

```bash
python -m pytest
```

Existing one-shot CLI behavior:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl \
  --actor 0 \
  --engine mjai-process \
  --engine-command "python tests/fixtures/mjai_bots/discard_bot.py"
```

Persistent CLI behavior if implemented:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl \
  --actor 0 \
  --engine mjai-process \
  --engine-command "python tests/fixtures/mjai_bots/persistent_discard_bot.py" \
  --engine-lifecycle persistent
```

API debug flow:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.api.app
```

Then in web-debug:

1. create session
2. choose engine kind `mjai-process`
3. enter fake persistent bot command
4. choose lifecycle `persistent`
5. apply manual event or replay next
6. confirm readable output and raw output update
7. connect WebSocket
8. replay next again
9. confirm pushed updates still work
10. reset session and confirm no backend crash
11. delete session and confirm connection closes or stops cleanly

## Implementation Notes

Preferred structure:

```text
engines/config.py
  -> parse lifecycle config
  -> build one-shot or persistent engine

engines/mjai_process.py
  -> one-shot process adapter
  -> persistent process adapter
  -> shared reaction parsing/mapping

services/session.py
  -> owns engine instance
  -> calls engine close hook on reset/delete if available

api/app.py / session manager
  -> validates external engine env guard
  -> exposes safe engine info

web-debug
  -> selects lifecycle for process-style engines
```

Avoid this:

```text
state/rules
  -> knows engine lifecycle
```

Avoid this:

```text
api/websocket
  -> knows stdout/stdin protocol details
```

Avoid this:

```text
persistent process
  -> required for normal tests
```

Keep the implementation small, explicit, and heavily tested.
