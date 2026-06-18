# Current Task: M34 Akagi Mortal4p Start Game Smoke Fixture v0

Active task file: `docs/tasks/M34_Akagi_Mortal4p_Start_Game_Smoke_Fixture.md`

## Current phase

The project now has two verified local/debug Akagi-style bot paths:

```text
Akagi example rule bot
  -> mjai-process
  -> web-debug quick fill

Akagi Mortal4p bot
  -> local Python 3.12 venv
  -> local mortal.pth smoke model
  -> mjai-process subprocess starts successfully
```

The four-player Mortal bot requires a `start_game` mjai event before ordinary
round events. `examples/simple_round.jsonl` starts at `start_kyoku`, so it can
prove subprocess availability but cannot prove the Mortal model initialization
path. M34 adds a deterministic start-game smoke fixture and web-debug quick-fill
path for the user's local `mortal4p` install.

## Model strategy

M34 treats local `mortal.pth` as a smoke-grade local model. It is enough for
offline connection validation, but it should not be presented as a strong model.

Stronger model paths are deferred:

* Online Akagi/Mortal server using `online=true`, server URL, and a Discord API
  key.
* Possible local lightweight 8B model research after the deterministic
  subprocess boundary is stable.

M34 must not add API keys, secrets, model downloads, LLM inference, or local 8B
model hosting.

## Task objective

Add a deterministic Akagi Mortal4p smoke fixture and web-debug quick-fill path
that include the required `start_game` bootstrap:

```text
start_game
  -> start_kyoku
  -> tsumo/dahai
  -> mjai-process subprocess
  -> RealtimeAgent guardrails
  -> web-debug decision points
```

This is a local debug workflow improvement only. It is not Akagi live capture,
platform automation, online Mortal inference, scoring, or move judgment.

## In scope

* Add a committed fixture that begins with `start_game` and then exercises a
  minimal four-player round path.
* Ensure normal automated tests do not require real Akagi, real Mortal, local
  model files, Discord API keys, or external network calls.
* Add web-debug quick-fill for the user's local Akagi `mortal4p` path.
* Default the Mortal4p quick-fill replay path to the new start-game fixture.
* Document local `mortal.pth` as smoke-grade and online API key / local 8B as
  future model strategy.
* Keep local command/path config files ignored by git.

## Out of scope

Do not implement:

* Discord API key management
* online Mortal server calls
* local 8B model hosting
* LLM inference
* model downloaders
* model weight loading inside this project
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
docs/CURRENT_TASK.md
docs/tasks/M34_Akagi_Mortal4p_Start_Game_Smoke_Fixture.md
docs/AKAGI_MJAI_BOT.md
docs/ARCHITECTURE.md
apps/web-debug/README.md
apps/web-debug/src/App.tsx
apps/web-debug/src/styles.css
packages/py-core/examples/akagi_mortal4p_start_game.jsonl
packages/py-core/tests/test_mortal_smoke.py
```

## Validation commands

Run from repository root:

```bash
cd packages/py-core
python -m pytest tests/test_mortal_smoke.py
```

Because frontend files are touched, also run:

```bash
cd apps/web-debug
npm run build
npx tsc --noEmit
```

Optional manual local validation with the user's installed Akagi Mortal4p bot:

```bash
cd packages/py-core
python -m mahjong_agent.engines.mortal_smoke_cli --replay examples/akagi_mortal4p_start_game.jsonl --actor 0 --engine-kind mjai-process --lifecycle one-shot --timeout 30 --cwd D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p --command "D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p/.akagi/venv/Scripts/python.exe D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p/bot.py 0"
```
