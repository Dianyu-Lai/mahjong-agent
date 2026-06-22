# Web Debug Panel

This is a local development debug panel for manually exercising the FastAPI
session runtime. It is not the final product UI.

## Start backend

From the repository root:

```bash
cd packages/py-core
python -m mahjong_agent.api.app
```

## Start frontend

From the repository root:

```bash
cd apps/web-debug
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

The page can create an in-memory API session, send mjai event JSON, step replay
files, inspect recording decision points, and render the latest
`SessionStepResult` JSON response.

The M36 layout is organized as a simplified local review workspace:

```text
main controls: recommended local Mortal4p path, session setup, replay
main review: table state and decision points
advanced controls: manual events, runtime checks, WebSocket
advanced output: selected decision JSON and raw response JSON
```

The page uses bilingual Chinese/English labels so local manual testing is
easier to follow. Status cards, raw JSON, recording exports, manual events,
runtime checks, and WebSocket controls are hidden or collapsed by default. This
is still a local debug UI, not the final product interface.

Session creation includes debug engine selection for `mock`, `none`,
`mjai-process`, and `mortal`. `mock` is the safe default. Process-style engines
require a local command, may set a working directory, and can choose a
`one-shot` or `persistent` lifecycle.
Persistent mode keeps one local mjai subprocess alive for the session and the
backend closes it on reset/delete. Process-style engines are only accepted by
the backend when it is started with:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.api.app
```

External engines are local/debug-only and do not enable live capture or any
platform adapter. Real Mortal binaries and model files remain user-provided and
are not required for tests.

Akagi-style mjai bots such as `shinkuan/Akagi-MjaiBot-Mortal` should use
`Engine = mjai-process`, `Command = python E:/mjai-bots/mortal/bot.py`, and
`Working dir = E:/mjai-bots/mortal`. The working directory lets the bot resolve
adjacent files such as `mortal.pth` and `libriichi.pyd`. This panel only starts
the bot subprocess; it does not run Akagi live capture, MITM proxy, Chromium
capture, platform adapters, or autoplay.

For Akagi's first-party `mjai_bot/example` rule-based bot, use the Akagi
example quick-fill control above the session form. With the user's local smoke
path it fills:

```text
Engine = mjai-process
Command = E:/Akagi-3/Akagi-3/mjai_bot/example/.venv/Scripts/python.exe E:/Akagi-3/Akagi-3/mjai_bot/example/bot.py 0
Working dir = E:/Akagi-3/Akagi-3/mjai_bot/example
Lifecycle = one-shot
Timeout = 10
Record = enabled
Replay path = examples/simple_round.jsonl
```

Create the session, load the replay, step through events, then fetch Decision
points to inspect the valid recommendation and not-applicable `none` responses.

For the user's Akagi four-player Mortal bot, use the Akagi mortal4p quick-fill.
It fills the local venv command, working directory, a longer timeout, recording,
and the dedicated start-game fixture:

```text
Engine = mjai-process
Command = D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p/.akagi/venv/Scripts/python.exe D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p/bot.py 0
Working dir = D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p
Lifecycle = one-shot
Timeout = 30
Record = enabled
Replay path = examples/akagi_mortal4p_start_game.jsonl
```

The start-game fixture is important because Akagi Mortal initializes from
`start_game`; ordinary project fixtures that begin at `start_kyoku` only verify
that the subprocess starts. The bundled local `mortal.pth` is for smoke-level
offline validation. Stronger play should be configured later through the
Akagi/Mortal online API key path, or separately researched as local lightweight
model hosting.

The `Fill mortal4p online` control is for that future online path. It does not
ask for an API key. Instead it sets the engine env field:

```text
AKAGI_BOT_CONFIG = E:/mahjong-agent/configs/akagi-mortal4p-online-settings.local.json
```

Copy `configs/akagi-mortal4p-online-settings.local.example.json` to the ignored
`.local.json` path and put the real Discord API key only in that local file.
Use an absolute path because the bot resolves the value from its own working
directory. The browser form should contain only the path, never the key itself.

Engine decisions are validated by the backend before the debug panel shows them
as recommendations. Invalid, unsupported, malformed, or unavailable external
engine output is ignored safely, while shanten, waits, ukeire, and other rule
analysis remain visible. The readable panel shows the engine guard status and
first warning, and the raw JSON includes the full `engine_validation`
diagnostics. This validation is structural only; it is not scoring, yaku
validation, full legal action generation, live capture, or production Mortal
inference.

The Local Mortal runtime panel can run the M26/M27 runtime preflight and one
request smoke diagnostics for a backend-side config path such as
`configs/mortal.local.json`. It calls:

```text
POST /runtime/mortal/preflight
POST /runtime/mortal/smoke
```

The backend must still be started with
`MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1` before smoke can launch a local
subprocess. The panel only accepts a config path; it does not edit configs or
accept arbitrary command text. Real Mortal binaries, wrappers, and model files
remain user-provided, and the project does not download weights, load models
inside this repository, import Mortal, manage long-running Mortal lifecycles
from the UI, implement live capture, or add platform integration.

The debug panel can also enable optional local session recording during session
creation. When enabled, the backend writes `manifest.json`, `events.jsonl`, and
`steps.jsonl` under the configured recording directory. The panel can fetch
recording info, finalize the recording, export event or step JSONL, and fetch
the M29 decision point index through the local API. The decision point panel
now shows summary counts, status chips, selectable rows, and a raw detail view
for the selected point. This is a local debug aid only; it is not a database,
cloud sync, live capture, platform adapter, polished product UI, or production
storage UI.

It also shows a readable table state panel for round info, actor hand, dora,
discards, shanten, waits, ukeire, recommendation, engine guard status, and
explanation. The raw JSON output remains available for debugging.

The replay playback section can load a local backend-side mjai JSONL path, step
through events one at a time, and show the same readable view plus raw JSON.
Default path:

```text
examples/simple_round.jsonl
```

This uses the backend replay playback API and is still only a debug aid, not a
final review UI.

The realtime WebSocket section can connect to the selected session at
`/sessions/{session_id}/ws`. It shows connection status, the latest pushed
message type and sequence, and updates the readable view from pushed session
messages. HTTP controls remain the write path; the WebSocket is only a local
subscription layer, not a live-capture adapter.
