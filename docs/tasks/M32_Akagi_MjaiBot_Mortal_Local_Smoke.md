# M32 Akagi-MjaiBot-Mortal Local Smoke v0

## Current phase

The project has a working local subprocess engine boundary:

```text
mjai event history
  -> mjai-process subprocess
  -> one JSON reaction line
  -> RealtimeAgent guardrails
  -> recording / decision points / web-debug
```

Mortal's official strong weights are not generally available from the upstream
repository. Akagi v3 documents a practical alternative: install an
mjai-protocol bot package such as `shinkuan/Akagi-MjaiBot-Mortal`, which ships
a JSONL bot adapter and a small placeholder `mortal.pth` suitable for verifying
the local install path.

## Task objective

Make the Akagi Mortal bot path explicit and smoke-testable from this project:

```text
Akagi-MjaiBot-Mortal folder
  -> python bot.py
  -> mahjong-agent mjai-process
  -> replay smoke
  -> optional web-debug session
```

This validates a real external AI subprocess boundary without importing Akagi,
vendoring Mortal, doing live capture, or depending on strong Mortal weights.

## In scope

* Document the Akagi-MjaiBot-Mortal local install path.
* Add an example local engine config for an Akagi-style mjai bot.
* Keep real local bot paths out of git.
* Add `cwd` support to the local smoke CLI so directory-based bots can resolve
  adjacent files such as `mortal.pth`, `libriichi.pyd`, `settings.toml`, or
  `pyproject.toml`.
* Add focused tests for smoke CLI `cwd` behavior.
* Add `cwd` support to the web-debug process engine form.
* Document the web-debug flow for creating a session with `mjai-process`.

## Out of scope

Do not implement:

* Akagi live capture
* MITM proxy
* Chromium/CDP capture
* Mahjong Soul adapter
* Tenhou adapter
* autoplay
* platform adapters
* Akagi UI embedding
* direct Mortal import
* AGPL Mortal vendoring
* Mortal weight downloading
* Mortal weight loading inside this project
* production Mortal inference service
* scoring
* yaku validation
* polished product UI
* Tauri desktop packaging
* training question generation
* gameplay mistake detection
* discard quality judgment

## Expected modified files

```text
.gitignore
configs/akagi-mjai-bot.local.example.json
docs/CURRENT_TASK.md
docs/tasks/M32_Akagi_MjaiBot_Mortal_Local_Smoke.md
docs/AKAGI_MJAI_BOT.md
docs/ARCHITECTURE.md
docs/MORTAL_SUBPROCESS.md
apps/web-debug/README.md
apps/web-debug/src/App.tsx
apps/web-debug/src/api.ts
apps/web-debug/src/styles.css
packages/py-core/README.md
packages/py-core/mahjong_agent/engines/mortal_smoke.py
packages/py-core/mahjong_agent/engines/mortal_smoke_cli.py
packages/py-core/tests/test_mortal_smoke.py
```

## Validation commands

Run from repository root:

```bash
cd packages/py-core
python -m pytest tests/test_mjai_process.py tests/test_mortal_smoke.py
```

Because frontend files are touched, also run:

```bash
cd apps/web-debug
npm run build
npx tsc --noEmit
```

Manual local validation after installing the bot:

```bash
cd packages/py-core
python -m mahjong_agent.engines.mortal_smoke_cli --replay examples/simple_round.jsonl --actor 0 --engine-kind mjai-process --lifecycle one-shot --timeout 10 --cwd E:/mjai-bots/mortal --command "python E:/mjai-bots/mortal/bot.py"
```

If the normal Windows managed shell hits the known WindowsApps Python
login-session issue, rerun QA in an elevated shell and record the result.
