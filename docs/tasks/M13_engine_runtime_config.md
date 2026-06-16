# M13: Engine Runtime Configuration and Debug Engine Selection

## Background

The project has completed M12: Akagi-style mjai Bot Process Adapter.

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

M12 added:

* `mahjong_agent.engines.mjai_process`
* `MjaiProcessConfig`
* `MjaiProcessError`
* `MjaiProcessResult`
* `MjaiBotProcess`
* `MjaiBotDecisionEngine`
* `mjai_reaction_to_engine_decision`
* fake mjai bot fixtures
* one-shot subprocess mode
* optional `MortalClient` delegation to an mjai process command
* `predict_with_events` support for engines that need mjai event history

Current limitation:

* External engine support exists but is not yet exposed through a clean runtime configuration surface.
* Engine construction may still be scattered across CLI/API/session entry points.
* Web debug does not yet provide a clean way to choose `none`, `mock`, or an external mjai process engine.
* External subprocess execution should remain opt-in and local/debug-only.

## Goal

Add a centralized engine runtime configuration layer.

The goal is to make engine selection explicit, testable, and reusable across:

* CLI
* FastAPI session creation
* web-debug
* future real Mortal smoke tests

This task does not implement live capture, platform adapters, persistent Mortal lifecycle, scoring, yaku validation, or polished UI.

## Design Principles

* `DecisionEngine` remains the engine abstraction boundary.
* `RealtimeAgent` remains the deterministic coordinator.
* Mortal and mjai bot subprocesses remain external optional engines.
* `MockDecisionEngine` remains the default safe working engine.
* Engine construction should be centralized.
* Do not put engine-selection logic into `state`, `rules`, `view`, or `sources`.
* Do not expose arbitrary subprocess execution unless explicitly enabled for local/debug usage.
* Preserve existing HTTP and WebSocket behavior.
* Preserve all existing tests.
* Do not modify completed task files.

## Required Work

### 1. Add centralized engine configuration module

Add a module such as:

```text
packages/py-core/mahjong_agent/engines/config.py
```

or another clean name under `engines`.

It should define a typed config for engine selection.

Suggested concepts:

```python
EngineKind
EngineRuntimeConfig
ExternalProcessEngineConfig
MortalEngineConfig
build_decision_engine(config: EngineRuntimeConfig) -> DecisionEngine | None
```

The exact names may be adjusted to match existing code style.

Required supported engine kinds:

```text
none
mock
mjai-process
mortal
```

Behavior:

* `none` returns no decision engine.
* `mock` returns `MockDecisionEngine`.
* `mjai-process` returns `MjaiBotDecisionEngine`.
* `mortal` returns `MortalClient`, configured safely.

Default should remain equivalent to current working behavior, preferably `mock` where existing flows expect engine output and `none` where current code explicitly uses no engine.

Do not break existing `--engine mock` / `--engine none` behavior.

### 2. Keep subprocess engines explicitly opt-in

External process execution is powerful and should not be accidentally exposed.

Implement a simple guard for API-created external engines.

Suggested environment variable:

```text
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1
```

Expected behavior:

* CLI may allow explicit external process command because the user is running it locally.
* FastAPI should reject `mjai-process` or `mortal` process commands unless this env var is enabled.
* Error message should be clear and local-debug oriented.
* Mock and none must not require this env var.

Do not add authentication in this task.

Do not build a complex permission system.

### 3. Reuse engine config in CLIs

Find existing CLIs that accept engine selection, likely including:

```text
mahjong_agent.replay.agent_analyze
mahjong_agent.services.session_cli
```

Update them to use the centralized engine config/factory.

Preserve existing options:

```bash
--engine mock
--engine none
```

Add optional external process options if clean:

```bash
--engine mjai-process
--engine-command "python tests/fixtures/mjai_bots/discard_bot.py"
--engine-timeout 1.0
```

If current argparse style prefers explicit names, use that style.

Do not require a real Mortal binary.

### 4. Add FastAPI session engine configuration

Extend session creation request schema so a session can be created with an engine config.

Suggested request shape:

```json
{
  "actor": 0,
  "engine": {
    "kind": "mock"
  }
}
```

For external process debug mode:

```json
{
  "actor": 0,
  "engine": {
    "kind": "mjai-process",
    "command": ["python", "tests/fixtures/mjai_bots/discard_bot.py"],
    "timeout_seconds": 1.0
  }
}
```

Exact field names can follow existing API schema style.

Requirements:

* Existing session creation requests must remain compatible.
* If no engine is provided, preserve current default behavior.
* `mock` and `none` must work.
* `mjai-process` must require the external-engine env var.
* invalid engine kind returns a clear HTTP error.
* missing command for process engine returns a clear HTTP error.
* external engine runtime errors should be represented through existing engine/session result behavior where possible.

### 5. Add engine info to session/debug output

Expose a safe, redacted engine summary in session state or session view.

For example:

```json
{
  "engine": {
    "kind": "mock"
  }
}
```

For process engine:

```json
{
  "engine": {
    "kind": "mjai-process",
    "configured": true
  }
}
```

Do not expose sensitive environment variables.

Do not expose full secrets.

It is acceptable to expose a local command string in debug-only contexts if the current project already treats web-debug as local-only, but prefer redaction in API view.

### 6. Update web-debug engine selection

Update `apps/web-debug` so the debug panel can choose engine mode when creating a session.

Minimum UI:

* select engine kind:

  * mock
  * none
  * mjai-process
  * mortal
* actor input should remain if currently present
* command input shown only for process-style engines
* timeout input for process-style engines
* clear error display if backend rejects external process engine
* existing session/replay/event/WebSocket controls must continue to work

Keep this as a debug panel feature.

Do not polish product UI.

### 7. Add tests

Add backend tests for:

1. engine config factory creates mock engine
2. engine config factory returns none for none engine
3. mjai-process config creates process engine with fake bot
4. missing command gives clear config error
5. invalid engine kind gives clear config error
6. existing session create request remains compatible
7. API create session with mock works
8. API create session with none works
9. API rejects mjai-process when external engine env var is not enabled
10. API accepts mjai-process when external engine env var is enabled and fake bot command is provided
11. applying an event to an external-process session calls the fake bot path and returns a mapped decision
12. WebSocket behavior remains compatible for sessions using configured engines
13. Mock engine behavior remains unchanged
14. MortalClient default remains safe and does not launch a process

If tests need env vars, use test isolation/monkeypatch.

No test should require real Mortal.

### 8. Documentation update

Update current docs only:

```text
docs/ARCHITECTURE.md
packages/py-core/README.md
apps/web-debug/README.md
```

Document:

* engine runtime config exists
* supported engine kinds: `none`, `mock`, `mjai-process`, `mortal`
* `mock` remains the safe default
* external subprocess engines are local/debug-only and opt-in
* API external process engine requires `MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1`
* real Mortal binary/model is still user-provided and not required for tests
* this is not live capture or platform integration

Do not modify completed task files.

## Non-goals

Do not implement:

* persistent mjai process lifecycle
* production Mortal model integration
* Mortal model download
* Mortal weight management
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
* distributed runtime
* Redis/pubsub
* LangChain or any agent framework

## Acceptance Criteria

The task is complete when:

1. Existing tests still pass.
2. New engine config tests pass.
3. `python -m pytest` passes.
4. Existing CLI engine options still work.
5. Session creation remains backward compatible.
6. API can create sessions with `mock` and `none`.
7. API rejects external process engines unless explicitly enabled.
8. API can create an mjai-process session with a fake bot when enabled.
9. web-debug can choose engine mode during session creation.
10. Existing replay, HTTP event, and WebSocket flows remain compatible.
11. No real Mortal binary is required.
12. No subprocess logic leaks into `state`, `rules`, `api`, `view`, or `sources` beyond configuration wiring at the API boundary.
13. Completed task files are not modified.

## Suggested Manual Verification

From `packages/py-core`:

```bash
python -m pytest
```

Existing CLI behavior:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine none
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

If external process CLI support is added:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mjai-process --engine-command "python tests/fixtures/mjai_bots/discard_bot.py"
```

API external engine debug flow:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.api.app
```

Then create a session from web-debug using:

```text
engine kind: mjai-process
command: python tests/fixtures/mjai_bots/discard_bot.py
timeout: 1.0
```

Then:

1. apply a manual event
2. load replay
3. step replay
4. confirm readable output, raw output, and WebSocket push still work

## Implementation Notes

Preferred structure:

```text
engines/config.py
  -> parse/validate engine runtime config
  -> build DecisionEngine

api/schemas.py
  -> accept optional engine config

api/app.py
  -> pass engine config to SessionManager/session creation

services/session.py
  -> keep using DecisionEngine abstraction

web-debug
  -> create session with chosen engine config
```

Avoid this:

```text
state/rules
  -> knows engine kind
```

Avoid this:

```text
web-debug
  -> assumes Mortal protocol details
```

Avoid this:

```text
api
  -> launches arbitrary subprocess without explicit debug opt-in
```

Keep the implementation small, explicit, and heavily tested.
