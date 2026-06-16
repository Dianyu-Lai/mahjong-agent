# Real Mortal Local Smoke Harness

M16 adds a local smoke harness for user-provided Mortal or mjai-compatible bot
commands. It is a debugging workflow for the existing subprocess boundary, not
production Mortal integration.

The harness reuses:

* `engines/config.py`
* `mjai_process.py`
* `MahjongSession`
* `RealtimeAgent`
* M15 decision guardrails

It does not download models, manage weights, vendor Mortal or Akagi code,
perform live capture, implement platform adapters, scoring, yaku validation, or
provide a production UI.

## Command Protocol

The command must follow the existing mjai bot subprocess protocol:

```text
stdin:  one newline-terminated JSON array of mjai events per request
stdout: one newline-terminated JSON reaction object per response
stderr: diagnostics only
```

`{"type": "none"}` means the engine returned no recommendation.

Command strings are parsed with Python `shlex.split`. The project does not use
`shell=True`.

## Fake Bot Smoke

From `packages/py-core`:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle one-shot \
  --timeout 1.0
```

Persistent mode:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/persistent_discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle persistent \
  --timeout 1.0
```

Invalid-output smoke:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/illegal_discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle one-shot \
  --timeout 1.0
```

## Real Mortal Smoke

Use a command you provide locally:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "<USER_PROVIDED_MORTAL_OR_WRAPPER_COMMAND>" \
  --engine-kind mortal \
  --lifecycle persistent \
  --timeout 3.0
```

The CLI prints structured JSON by default. Use `--summary` for compact text.

## Optional Pytest Gate

Normal tests do not require real Mortal. The optional real smoke test is skipped
unless this variable is set:

```text
MAHJONG_AGENT_MORTAL_SMOKE_COMMAND
```

Optional related variables:

```text
MAHJONG_AGENT_MORTAL_SMOKE_LIFECYCLE
MAHJONG_AGENT_MORTAL_SMOKE_TIMEOUT
MAHJONG_AGENT_MORTAL_SMOKE_REPLAY
```

Run only the optional test:

```bash
MAHJONG_AGENT_MORTAL_SMOKE_COMMAND="<USER_PROVIDED_MORTAL_OR_WRAPPER_COMMAND>" \
python -m pytest -k mortal_smoke_real
```

## Interpreting Output

Important fields:

* `events_applied`: replay events successfully applied to `MahjongSession`
* `predictions_attempted`: times `RealtimeAgent` received engine validation
* `usable_decisions`: valid usable engine decisions
* `invalid_decisions`: illegal, unsupported, unavailable, or malformed outputs
* `validation_status_counts`: counts by M15 validation status
* `latest_engine_validation_status`: latest guardrail status
* `latest_engine_diagnostic`: latest issue or fallback reason
* `latest_stderr`: bounded stderr tail when the engine produced diagnostics
* `engine_status`: process lifecycle/status summary

Validation statuses are structural. They do not imply full legal action
generation, scoring, yaku validation, or agari validation.
