# M34 Akagi Mortal4p Start Game Smoke Fixture v0

## Current phase

The user manually installed Akagi v3.1.1 and downloaded the four-player Mortal
bot package:

```text
D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p
  bot.py
  model.py
  mortal.pth
  libriichi/
  .akagi/venv/Scripts/python.exe
```

The bot can start, and direct `start_game` smoke confirms that the local Python
3.12 venv can import the bot and initialize the Mortal wrapper. A normal
project smoke against `examples/simple_round.jsonl` currently returns only
`none` responses because that fixture starts at `start_kyoku`; Akagi Mortal
bots expect a `start_game` event before ordinary round events so they can load
their model and seat assignment.

## Model strategy

M34 treats local `mortal.pth` as a local smoke model only. It is useful for
offline subprocess validation but should not be documented as a strong playing
model.

Future stronger model paths are intentionally deferred:

* Online Akagi/Mortal server path through `online=true`, server URL, and API
  key from Discord.
* Possible local lightweight 8B model research path, only after the deterministic
  mjai/Mortal subprocess boundary is stable.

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

This validates the protocol shape this project needs before online API key
configuration or any future stronger-model work.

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
