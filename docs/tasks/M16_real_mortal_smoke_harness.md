# M16: Real Mortal Local Smoke Test Harness

## Background

The project has completed M15: External Engine Decision Guardrails and Observability.

Current stable chain:

```text
MjaiEvent
  -> MahjongSession.apply_event(event)
  -> TableState.update(event)
  -> Validator
  -> RealtimeAgent
  -> DecisionEngine boundary
  -> decision guardrails
  -> SessionStepResult
  -> HTTP JSON response
  -> WebSocket pushed update
  -> ViewModel / web-debug
```

M12–M15 added:

* Akagi-style mjai subprocess adapter
* one-shot mjai-process engine
* persistent session-scoped mjai-process engine
* centralized engine runtime config
* FastAPI external engine env guard
* fake mjai bot fixtures
* external engine decision validation
* safe fallback when engine output is invalid, unsupported, unavailable, or malformed
* engine validation diagnostics in API/WebSocket/view/web-debug

Current limitation:

* The project can run fake mjai bots.
* The project can configure `mortal` / `mjai-process` commands.
* But there is not yet a clean local smoke-test workflow for a real user-provided Mortal command.
* Real Mortal binary/model/weights are still external and user-provided.
* No test should require real Mortal.

## Goal

Add a local smoke test harness for a user-provided real Mortal-compatible mjai bot command.

This milestone should make it easy to verify:

1. a configured external Mortal/mjai command can be started
2. the command can receive mjai event batches
3. the command can return an mjai reaction
4. the reaction passes through existing mapping and M15 guardrails
5. errors are reported clearly
6. no real Mortal binary/model is required for normal tests

This is still not production Mortal inference.

This is still not live capture.

This is still not platform integration.

## Reference Direction

The implementation may use Akagi as a reference for the mjai bot subprocess boundary:

* host starts an external bot process
* host writes newline-terminated JSON event arrays to stdin
* bot writes newline-terminated JSON reaction objects to stdout
* stderr is diagnostic only
* `{"type": "none"}` means no action

Do not copy Akagi source code.

Do not vendor Akagi.

Do not vendor Mortal.

Use the project’s existing M12–M15 subprocess, lifecycle, engine config, and guardrail layers.

## Design Principles

* Mortal remains an external optional engine.
* `DecisionEngine` remains the abstraction boundary.
* `RealtimeAgent` remains the deterministic coordinator.
* Real Mortal is user-provided, not downloaded by this project.
* Real Mortal is never required for unit tests.
* Smoke tests should be opt-in.
* Fake bot tests remain the normal CI path.
* Do not put Mortal-specific logic into:

  * `state`
  * `rules`
  * `view`
  * `sources`
  * platform adapters
* Preserve existing tests.
* Do not modify completed task files.

## Required Work

### 1. Inspect current external engine code

Review current files:

```text
packages/py-core/mahjong_agent/engines/
packages/py-core/mahjong_agent/agent/
packages/py-core/mahjong_agent/services/
packages/py-core/mahjong_agent/api/
packages/py-core/mahjong_agent/view/
```

Specifically inspect:

* `engines/config.py`
* `engines/mjai_process.py`
* `engines/mortal.py` or current MortalClient module
* `engines/mortal_protocol.py`
* `engines/decision_guard.py`
* CLI entry points that already support `--engine mjai-process` / `--engine mortal`
* existing fake bot tests

Prefer additive changes.

Do not break M15 behavior.

### 2. Add a local Mortal smoke module

Add a small module for local smoke testing.

Suggested location:

```text
packages/py-core/mahjong_agent/engines/mortal_smoke.py
```

Suggested concepts:

```python
MortalSmokeConfig
MortalSmokeResult
MortalSmokeError
run_mortal_smoke(...)
```

The smoke runner should:

* accept a command
* accept actor id
* accept replay path or event JSONL path
* accept lifecycle mode:

  * one-shot
  * persistent
* accept timeout seconds
* build or reuse current engine config
* run the existing session/replay pipeline
* collect:

  * process status
  * number of events applied
  * number of predictions attempted
  * number of usable engine decisions
  * number of invalid/unsupported/unavailable decisions
  * latest engine validation status
  * latest engine diagnostic
  * stderr diagnostic summary if available
* return a structured result object
* be serializable to JSON

Do not create a separate decision pipeline.

The smoke harness must reuse:

```text
ReplayEventSource / replay runner / MahjongSession / RealtimeAgent / DecisionEngine / guardrails
```

where practical.

### 3. Add CLI command for smoke testing

Add a CLI entry point.

Suggested module:

```text
packages/py-core/mahjong_agent/engines/mortal_smoke_cli.py
```

Suggested usage:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle one-shot \
  --timeout 1.0
```

Also support persistent mode:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/persistent_discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle persistent \
  --timeout 1.0
```

For real Mortal, the same CLI should allow:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "<USER_PROVIDED_MORTAL_OR_WRAPPER_COMMAND>" \
  --engine-kind mortal \
  --lifecycle persistent \
  --timeout 3.0
```

Exact argument names may follow existing CLI style.

Requirements:

* print structured JSON summary by default
* optionally support a human-readable summary flag if easy
* exit with non-zero status for configuration errors
* do not require real Mortal for tests
* do not download models or weights

### 4. Add optional integration test gate

Add an optional real Mortal smoke test that is skipped unless an environment variable is set.

Suggested env var:

```text
MAHJONG_AGENT_MORTAL_SMOKE_COMMAND
```

Optional related env vars:

```text
MAHJONG_AGENT_MORTAL_SMOKE_LIFECYCLE
MAHJONG_AGENT_MORTAL_SMOKE_TIMEOUT
MAHJONG_AGENT_MORTAL_SMOKE_REPLAY
```

Expected behavior:

* by default, real Mortal test is skipped
* when env var is provided, the test runs the smoke harness
* failure output should include enough diagnostic information to debug command/protocol issues
* this test must not run in normal CI unless explicitly configured

Add normal unit tests with fake bots so the harness itself is covered.

### 5. Add fake bot smoke tests

Use existing fake bot fixtures where possible.

Add tests for:

1. smoke CLI/module works with one-shot valid fake bot
2. smoke CLI/module works with persistent valid fake bot
3. smoke result records usable decision count
4. smoke result records invalid decision count for illegal fake bot
5. smoke result records unsupported decision count for unsupported fake bot
6. smoke result handles timeout cleanly
7. smoke result handles missing command cleanly
8. smoke result remains JSON-serializable
9. optional real Mortal test is skipped when env var is absent
10. optional real Mortal test uses env var when present

No normal test should require real Mortal.

### 6. Add command parsing helper if needed

If current command parsing is scattered, add or reuse one central helper for shell-like command strings.

For example:

```python
parse_engine_command(command_text: str) -> list[str]
```

Requirements:

* handle quoted command strings safely using Python standard library tools
* avoid shell=True by default
* preserve existing list-command API behavior
* document command parsing behavior

Do not implement a shell execution mode unless there is already a clear reason.

### 7. Improve diagnostics from process engines if needed

If the current process adapter does not expose enough diagnostics for smoke testing, add small additive fields.

Possible additions:

* last stderr tail
* process return code
* timeout flag
* lifecycle mode
* process status
* last exception summary

Do not expose environment variables.

Do not expose secrets.

Keep diagnostics bounded in size.

### 8. Update docs

Update current docs only:

```text
docs/ARCHITECTURE.md
packages/py-core/README.md
apps/web-debug/README.md
```

Also add a focused doc if useful:

```text
docs/MORTAL_SMOKE.md
```

or:

```text
docs/REAL_MORTAL_SMOKE.md
```

Allowed if it describes current active implementation, not a completed task file.

Document:

* M16 adds a local smoke harness for user-provided Mortal/mjai commands
* real Mortal remains optional and user-provided
* no model download or weight management is implemented
* normal tests use fake bots
* optional real Mortal smoke test is gated by env var
* recommended command examples
* one-shot vs persistent lifecycle usage
* how to interpret validation statuses
* this is not live capture
* this is not platform integration
* this is not production UI

Do not modify completed task files.

## Non-goals

Do not implement:

* Mortal model download
* Mortal weight management
* production Mortal installation workflow
* vendoring Mortal code
* vendoring Akagi code
* live capture
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* OCR
* Tauri
* scoring
* yaku validation
* agari validation
* full legal action generator
* polished UI
* authentication
* distributed runtime
* Redis/pubsub
* LangChain or any agent framework

## Acceptance Criteria

The task is complete when:

1. Existing tests still pass.
2. New smoke harness tests pass.
3. `python -m pytest` passes.
4. Smoke harness works with fake one-shot bot.
5. Smoke harness works with fake persistent bot.
6. Smoke harness reports usable/invalid/unsupported/unavailable decision counts.
7. Missing command, timeout, malformed output, and unsupported action produce clear smoke results.
8. Optional real Mortal smoke test is skipped unless env var is set.
9. No real Mortal binary/model is required for normal tests.
10. No Mortal or Akagi source code is copied into this repository.
11. Existing API/WebSocket/web-debug behavior remains compatible.
12. External engine guardrails from M15 remain active in smoke results.
13. Completed task files are not modified.

## Suggested Manual Verification

From `packages/py-core`:

```bash
python -m pytest
```

Fake one-shot smoke:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle one-shot \
  --timeout 1.0
```

Fake persistent smoke:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/persistent_discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle persistent \
  --timeout 1.0
```

Invalid fake bot smoke:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/illegal_discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle one-shot \
  --timeout 1.0
```

Optional real Mortal smoke:

```bash
MAHJONG_AGENT_MORTAL_SMOKE_COMMAND="<USER_PROVIDED_MORTAL_OR_WRAPPER_COMMAND>" \
python -m pytest -k mortal_smoke_real
```

Direct real command smoke:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "<USER_PROVIDED_MORTAL_OR_WRAPPER_COMMAND>" \
  --engine-kind mortal \
  --lifecycle persistent \
  --timeout 3.0
```

If frontend files are touched:

```bash
cd apps/web-debug
npm install
npm run build
```

## Implementation Notes

Preferred architecture:

```text
mortal_smoke_cli
  -> mortal_smoke.run_mortal_smoke
  -> engines/config.py
  -> MahjongSession / replay runner
  -> RealtimeAgent
  -> DecisionEngine
  -> decision_guard
  -> structured smoke result
```

Avoid this:

```text
mortal_smoke
  -> directly parses Mortal internals
```

Avoid this:

```text
mortal_smoke
  -> bypasses RealtimeAgent / SessionStepResult
```

Avoid this:

```text
tests
  -> require real Mortal by default
```

Avoid this:

```text
repository
  -> vendors Mortal or Akagi code
```

This milestone should make real Mortal debugging possible while keeping normal development deterministic and dependency-free.
