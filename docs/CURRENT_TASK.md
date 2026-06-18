# Current Task: M35 Akagi Mortal Online Config Safety v0

Active task file: `docs/tasks/M35_Akagi_Mortal_Online_Config_Safety.md`

## Current phase

M34 proved that the local Akagi Mortal4p subprocess path works with a
`start_game` smoke fixture:

```text
Akagi Mortal4p bot
  -> local smoke-grade mortal.pth
  -> start_game fixture
  -> mjai-process
  -> usable recommendations
```

The bundled `mortal.pth` is useful for offline connection testing, but stronger
Mortal play is expected to use Akagi/Mortal online inference with `online=true`,
a server URL, and a Discord API key. That key must never be committed or shown
in normal logs.

## Task objective

Add a safe local configuration path for future online Mortal inference:

```text
ignored local online settings JSON
  -> AKAGI_BOT_CONFIG env var
  -> Akagi Mortal subprocess
  -> existing mjai-process boundary
```

M35 prepares and validates configuration only. It must not call the online
server or require a real API key for normal tests.

## Model strategy

* Local `mortal.pth`: smoke-grade offline validation.
* Online Mortal API key: future stronger play path once the user has a Discord
  API key.
* Local lightweight 8B model: future research path only; do not host or call it
  in M35.

## In scope

* Add example online settings and engine config files with placeholders only.
* Add a small backend helper that validates and redacts Akagi online settings.
* Add tests using `tmp_path`; normal tests must not require real Akagi, Mortal,
  network access, or API keys.
* Add web-debug fields/quick-fill support for passing an ignored
  `AKAGI_BOT_CONFIG` path through engine env.
* Document online API key handling and compare it with the local smoke model
  and future local lightweight 8B research path.
* Keep real local config files ignored by git.

## Out of scope

Do not implement:

* Discord API key acquisition
* real online Mortal server calls
* API key storage in committed files
* API key display in web-debug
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
configs/akagi-mortal4p-online.local.example.json
configs/akagi-mortal4p-online-settings.local.example.json
docs/CURRENT_TASK.md
docs/tasks/M35_Akagi_Mortal_Online_Config_Safety.md
docs/AKAGI_MJAI_BOT.md
docs/ARCHITECTURE.md
apps/web-debug/README.md
apps/web-debug/src/App.tsx
apps/web-debug/src/api.ts
packages/py-core/mahjong_agent/engines/akagi_online.py
packages/py-core/tests/test_akagi_online.py
```

## Validation commands

Run from repository root:

```bash
cd packages/py-core
python -m pytest tests/test_akagi_online.py tests/test_mortal_smoke.py
```

Because frontend files are touched, also run:

```bash
cd apps/web-debug
npm run build
npx tsc --noEmit
```

Optional manual use after obtaining a real API key:

```text
1. Copy configs/akagi-mortal4p-online-settings.local.example.json to
   configs/akagi-mortal4p-online-settings.local.json.
2. Put the real key only in the ignored local copy.
3. Use web-debug Fill Akagi mortal4p online, or set AKAGI_BOT_CONFIG in an
   engine config env object with an absolute settings path.
```
