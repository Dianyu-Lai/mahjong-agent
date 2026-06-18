# Current Task: M33 Web Debug Akagi Example Bot Smoke Flow v0

Active task file: `docs/tasks/M33_Web_Debug_Akagi_Example_Bot_Smoke_Flow.md`

## Current phase

The project now has a verified local/debug subprocess engine path:

```text
mjai event history
  -> Akagi example bot subprocess
  -> mjai-process adapter
  -> RealtimeAgent guardrails
  -> recording / review / decision points
  -> web-debug inspection
```

M32 added `cwd` support and documented Akagi-style mjai bot smoke testing. The
user's local Akagi example bot was installed at:

```text
E:/Akagi-3/Akagi-3/mjai_bot/example
```

with a local `.venv` containing the `mahjong` dependency. CLI smoke returned
`ok=true`, proving the external bot process can be launched and validated by
the project. M33 moves that proven path into the web-debug manual workflow.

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

This is a local debug workflow improvement only. It is not Akagi live capture,
platform automation, production Mortal inference, scoring, or move judgment.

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
