# Akagi Mjai Bot Local Smoke

Akagi v3 documents a practical local bot shape that matches this project's
existing `mjai-process` boundary: a bot runs as a separate OS subprocess and
communicates with JSONL over stdin/stdout.

This is useful because official strong Mortal weights are not generally
available from the upstream Mortal repository. Akagi's Mortal bot package gives
us a realistic external subprocess target for validating the connection path,
even if the public bundled weights are only a weak placeholder model.

## What To Install

Use the Akagi Mortal bot package, not the whole Akagi live-capture app:

```text
shinkuan/Akagi-MjaiBot-Mortal
```

Expected local folder shape:

```text
E:/mjai-bots/mortal/
  bot.py
  model.py
  pyproject.toml
  manifest.toml
  mortal.pth
  libriichi.pyd
  libriichi/
```

`bot.py` is the subprocess entry point. `mortal.pth` is the bundled model
weight file. `libriichi.pyd` or `libriichi.so` must be loadable from the bot's
working directory.

## Local Config

Copy the example and edit the paths:

```powershell
Copy-Item configs/akagi-mjai-bot.local.example.json configs/akagi-mjai-bot.local.json
```

Example:

```json
{
  "kind": "mjai-process",
  "command": ["python", "E:/mjai-bots/mortal/bot.py"],
  "cwd": "E:/mjai-bots/mortal",
  "actor": 0,
  "timeout_seconds": 10.0,
  "lifecycle": "one-shot"
}
```

Real local config files matching `configs/*.local.json` are ignored by git.

## Smoke CLI

From `packages/py-core`:

```powershell
python -m mahjong_agent.engines.mortal_smoke_cli --replay examples/simple_round.jsonl --actor 0 --engine-kind mjai-process --lifecycle one-shot --timeout 10 --cwd E:/mjai-bots/mortal --command "python E:/mjai-bots/mortal/bot.py"
```

`--cwd` matters for Akagi-style bots because they resolve adjacent files such
as `mortal.pth`, `libriichi.pyd`, `settings.toml`, and `pyproject.toml` from
the bot directory.

Expected smoke shape:

```text
ok=true
events_applied > 0
predictions_attempted > 0
usable_decisions > 0
```

If the bot returns an action that is structurally invalid for the current hand,
the smoke command will return JSON with guardrail diagnostics instead of
crashing.

## Web Debug

Start the backend with external engines enabled:

```powershell
cd packages/py-core
$env:MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE="1"
python -m mahjong_agent.api.app
```

In `apps/web-debug`:

```text
Engine: mjai-process
Command: python E:/mjai-bots/mortal/bot.py
Working dir: E:/mjai-bots/mortal
Lifecycle: one-shot
Timeout: 10
```

Create a session, apply mjai events or replay events, and inspect the
recommended action plus engine guard status.

## Akagi Example Bot Web Debug Flow

Akagi's `mjai_bot/example` rule-based shanten bot is useful as the first
web-debug smoke target because it needs no Mortal weights. After installing its
Python dependency in a local venv, the folder can be used with the same
`mjai-process` boundary:

```text
E:/Akagi-3/Akagi-3/mjai_bot/example
  bot.py
  manifest.toml
  pyproject.toml
  README.md
  .venv/Scripts/python.exe
```

The web-debug panel includes an Akagi example quick-fill control. Set the bot
folder, leave Python blank to use `.venv/Scripts/python.exe`, choose player 0,
then fill the session fields. The resulting session should use:

```text
Engine: mjai-process
Command: E:/Akagi-3/Akagi-3/mjai_bot/example/.venv/Scripts/python.exe E:/Akagi-3/Akagi-3/mjai_bot/example/bot.py 0
Working dir: E:/Akagi-3/Akagi-3/mjai_bot/example
Lifecycle: one-shot
Timeout: 10
Record: enabled
Replay path: examples/simple_round.jsonl
```

After creating the session, load the replay, step through events, and fetch
Decision points. A successful local smoke flow should show at least one valid
engine recommendation while `{"type":"none"}` responses appear as
not-applicable guardrail rows.

## Akagi Mortal4p Start-Game Smoke

Akagi Mortal4p requires `start_game` before `start_kyoku`; that event carries
the bot seat assignment and lets the wrapper initialize its model state. The
general `examples/simple_round.jsonl` fixture starts at `start_kyoku`, so it
can check subprocess availability but not the Mortal initialization path.

Use the dedicated fixture for Mortal4p:

```text
packages/py-core/examples/akagi_mortal4p_start_game.jsonl
```

With the user's local Akagi release install, the web-debug Mortal4p quick-fill
uses:

```text
Engine: mjai-process
Command: D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p/.akagi/venv/Scripts/python.exe D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p/bot.py 0
Working dir: D:/Downloads/akagi-3.1.1-windows-x64/mjai_bot/mortal4p
Lifecycle: one-shot
Timeout: 30
Record: enabled
Replay path: examples/akagi_mortal4p_start_game.jsonl
```

The bundled `mortal.pth` should be treated as a local smoke model. Stronger
play is expected to use Akagi/Mortal online inference with `online=true`,
server URL, and a Discord API key, or a future local lightweight-model research
path. This repository does not store API keys, download stronger weights, host
an 8B model, or load model weights internally.

## Online Mortal Settings Safety

For stronger Akagi/Mortal online inference, keep the API key outside committed
files. Copy the examples and edit only the ignored local copies:

```powershell
Copy-Item configs/akagi-mortal4p-online-settings.local.example.json configs/akagi-mortal4p-online-settings.local.json
Copy-Item configs/akagi-mortal4p-online.local.example.json configs/akagi-mortal4p-online.local.json
```

The settings file should look like this after adding a real Discord API key:

```json
{
  "online": true,
  "server": "http://server.akagiot.org/",
  "api_key": "REPLACE_WITH_REAL_DISCORD_API_KEY"
}
```

The engine config passes only the settings path to the subprocess:

```json
{
  "env": {
    "AKAGI_BOT_CONFIG": "E:/mahjong-agent/configs/akagi-mortal4p-online-settings.local.json"
  }
}
```

Web-debug's `Fill mortal4p online` control follows the same pattern: it fills
`Bot config` with the ignored local settings path. Use an absolute path because
the Akagi bot resolves `AKAGI_BOT_CONFIG` from its own working directory. Do
not paste the API key into the web-debug form.

You can validate and redact the settings file from Python without contacting
the online server:

```powershell
cd packages/py-core
python -c "from mahjong_agent.engines.akagi_online import check_akagi_online_settings; import json; print(json.dumps(check_akagi_online_settings('E:/mahjong-agent/configs/akagi-mortal4p-online-settings.local.json').to_dict(), indent=2))"
```

Model path summary:

* Local `mortal.pth`: offline smoke and connectivity validation.
* Online Mortal API key: stronger play path after obtaining a Discord key.
* Local lightweight 8B model: future research only; not hosted or called by
  this project yet.

## Boundary

This project only launches the bot as a local subprocess. It does not import
Akagi, does not import Mortal, does not vendor AGPL code, and does not implement
Akagi live capture, MITM proxy, Chromium/CDP capture, platform adapters,
autoplay, scoring, yaku validation, or gameplay mistake detection.
