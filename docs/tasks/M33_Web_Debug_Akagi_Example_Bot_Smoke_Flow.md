# M33 Web Debug Akagi Example Bot Smoke Flow v0

## Current phase

M32 confirmed that Akagi-style mjai bots can be launched through the existing
local `mjai-process` boundary. The user's local Akagi example bot path was
manually smoke-tested successfully:

```text
E:/Akagi-3/Akagi-3/mjai_bot/example
  -> .venv/Scripts/python.exe bot.py 0
  -> mahjong-agent mjai-process
  -> replay smoke ok=true
```

This bot is Akagi's first-party rule-based shanten optimizer. It is useful for
debugging the subprocess and web-debug flow, but it is not Mortal and does not
require model weights.

## Task objective

Make the web-debug session flow easier to exercise with the local Akagi example
bot:

```text
web-debug quick fill
  -> mjai-process session
  -> replay stepping
  -> readable recommendation / engine guard
  -> decision points
```

This is a local debug workflow improvement only. It does not add live capture,
platform adapters, real Mortal inference, scoring, yaku validation, or gameplay
mistake detection.

## In scope

* Add a small web-debug quick-fill control for Akagi example bot settings.
* Fill `Engine = mjai-process`, command, working directory, timeout, lifecycle,
  and recording defaults from that control.
* Keep the local path user-editable and avoid relying on filesystem reads from
  the browser.
* Document the manual web-debug smoke flow for the Akagi example bot.
* Keep real local config files ignored by git.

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
docs/CURRENT_TASK.md
docs/tasks/M33_Web_Debug_Akagi_Example_Bot_Smoke_Flow.md
docs/AKAGI_MJAI_BOT.md
docs/ARCHITECTURE.md
apps/web-debug/README.md
apps/web-debug/src/App.tsx
apps/web-debug/src/styles.css
```

## Validation commands

Because frontend files are touched, run:

```bash
cd apps/web-debug
npm run build
npx tsc --noEmit
```

Run a focused backend smoke regression only if Python files change. This task
should not require real Mortal or Akagi files for normal automated tests.

Manual local validation with the user's installed Akagi example bot:

```text
1. Start backend with MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1.
2. Start web-debug.
3. Use the Akagi example quick-fill control.
4. Create a recorded session.
5. Load examples/simple_round.jsonl.
6. Step through replay events.
7. Fetch Decision points and inspect engine guard / recommendation rows.
```
