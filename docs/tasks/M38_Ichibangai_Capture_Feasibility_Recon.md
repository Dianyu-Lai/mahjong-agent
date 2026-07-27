# M38 Ichibangai Capture Feasibility Recon

## Current phase

M37 added a local live mjai source API for already-normalized mjai events. The
next phase is to investigate whether the Windows PC client for Ichibangai /
Riichi City can be observed locally and eventually bridged into that API.

This task is reconnaissance only. It should determine the client shape,
transport clues, and safest next integration path before any platform adapter
or packet decoder is written.

## Task objective

Perform a local, read-only feasibility check for the installed Windows PC
client at:

```text
E:\RiichicityLauncher
```

The output should be a concise finding that answers:

* what kind of application/runtime the client appears to use;
* whether useful network connections can be identified from OS metadata;
* whether Chromium/CDP-style capture, proxy-style capture, or a separate
  platform bridge appears plausible;
* what information or tool access would be needed for the next milestone.

## In scope

* Inspect local installation files and directory structure.
* Inspect running process names, paths, command lines, and loaded metadata.
* Inspect local TCP connection metadata for the client process.
* Compare findings with the existing Akagi capture architecture at a conceptual
  level.
* Produce a written feasibility report in this task file.
* Keep all commands read-only.

## Out of scope

Do not implement:

* live capture code;
* Ichibangai / Riichi City platform adapter code;
* packet payload capture or packet dumps;
* TLS interception, CA installation, or certificate trust changes;
* decryption, anti-cheat bypass, or process injection;
* protocol decoding;
* autoplay or command injection;
* ranked-match assistance;
* copying Akagi source code;
* scoring;
* yaku validation;
* polished production UI;
* training question generation;
* gameplay mistake detection;
* discard quality judgment.

## Expected modified files

```text
docs/CURRENT_TASK.md
docs/tasks/M38_Ichibangai_Capture_Feasibility_Recon.md
```

## Validation commands

No code changes are expected for this task. If code is changed unexpectedly,
run the affected backend or frontend tests before closing the task.

## Findings

### Static installation findings

Installed path inspected:

```text
E:\RiichicityLauncher
```

Observed layout:

```text
E:\RiichicityLauncher\Launcher.exe
E:\RiichicityLauncher\Launcher\ClientLauncher.exe
E:\RiichicityLauncher\Game\Mahjong-JP.exe
E:\RiichicityLauncher\Game\Mahjong-JP_Data\
```

The main game appears to be a Unity native Windows client:

* `Mahjong-JP.exe`
* `UnityPlayer.dll`
* `GameAssembly.dll`
* `Mahjong-JP_Data\il2cpp_data\Metadata\global-metadata.dat`
* Unity version metadata reports `2021.3.38f1`.

The game plugin directory includes networking and embedded-service libraries:

* `libcurl.dll`
* `libssl-3-x64.dll`
* `libcrypto-3-x64.dll`
* `WebView2Loader.dll`
* Firebase and Epic Online Services libraries.

The game config contains a direct production WebSocket endpoint:

```text
GameAddress = wss://aga.mahjong-jp.net/connector/ws
WebAddress = https://aga.mahjong-jp.net
Environment = PROD
Version = 2.2.3
```

`init.txt` references Lua/network/protocol modules, including:

* `lua_network`
* `lua_protobuf`
* `lua_socket`
* `lua_sproto_lua`
* `lua_models_game`
* `lua_models_room`
* `lua_procestates_game`

This suggests a Unity IL2CPP shell with Lua-driven game logic and a custom
network/protocol layer.

### Dynamic process findings

With the client open in the lobby, the active processes were:

```text
PID 22336  ClientLauncher.exe  E:\RiichicityLauncher\Launcher\ClientLauncher.exe
PID 3168   Mahjong-JP.exe      E:\RiichicityLauncher\Game\Mahjong-JP.exe
```

Observed TCP metadata for the main game process:

```text
Mahjong-JP.exe PID 3168
  10.197.159.229:64081 -> 192.169.127.142:443   ESTABLISHED
  127.0.0.1:60629      -> 127.0.0.1:7897        ESTABLISHED
  127.0.0.1:60630      -> 127.0.0.1:7897        ESTABLISHED
```

Observed TCP metadata for the launcher:

```text
ClientLauncher.exe PID 22336
  127.0.0.1:60520 -> 127.0.0.1:7897             CLOSE_WAIT
  127.0.0.1:65475 -> 127.0.0.1:7897             CLOSE_WAIT
```

Port `127.0.0.1:7897` is a local listener owned by process
`com.vortex.helper` PID `8908`, so the current network environment is using a
local proxy or tunnel. A DNS lookup for `aga.mahjong-jp.net` returned
`198.18.0.76` with a very short TTL, which is consistent with proxy fake-IP
behavior. Because of that, IP-to-domain correlation should be treated as
proxy-influenced until tested with a clearly understood proxy mode.

One attempted WMI process command was denied by Windows permissions, but normal
`Get-Process` checks are still enough for the next pass if the game is running.

### Feasibility assessment

Chromium/CDP capture is probably not the primary path for game-state traffic.
The main executable is a Unity IL2CPP game process rather than a browser page.
`WebView2Loader.dll` may be used for login, notices, payments, or embedded web
content, but the configured game endpoint is a native WebSocket URL.

Proxy-style observation may identify the WebSocket connection metadata, but
this task does not install a CA, intercept TLS, dump packets, or decode payloads.

The most likely future architecture is:

```text
Riichi City Unity client
  -> native WebSocket connection
  -> future external read-only bridge / decoder
  -> normalized mjai events
  -> POST /sessions/{session_id}/live/events
```

### Needed next input

For the next diagnostic pass, manually open the PC client and enter a safe
non-ranked context such as the lobby, tutorial, replay, or a friend room. Then
run read-only process and TCP metadata checks to confirm:

* the active process ID and executable path;
* whether the client establishes a connection to the configured WebSocket host;
* whether the connection persists while entering a room or table.

No live capture, TLS interception, packet payload capture, protocol decoding,
or gameplay assistance should be attempted in this task.

After the lobby pass, one more safe dynamic pass should be run while entering a
friend room, tutorial, or replay. The goal is only to see whether a second game
state connection appears or the existing `Mahjong-JP.exe` `443` connection
continues to carry table traffic.

### Replay dynamic pass

With the client inside a replay view, the same processes remained active:

```text
PID 22336  ClientLauncher.exe  E:\RiichicityLauncher\Launcher\ClientLauncher.exe
PID 3168   Mahjong-JP.exe      E:\RiichicityLauncher\Game\Mahjong-JP.exe
```

Filtered TCP metadata for the launcher and main game process:

```text
Mahjong-JP.exe PID 3168
  10.197.159.229:64081 -> 192.169.127.142:443   ESTABLISHED
  127.0.0.1:56480      -> 127.0.0.1:7897        CLOSE_WAIT
  127.0.0.1:56481      -> 127.0.0.1:7897        CLOSE_WAIT
  127.0.0.1:56484      -> 127.0.0.1:7897        CLOSE_WAIT
  127.0.0.1:56490      -> 127.0.0.1:7897        CLOSE_WAIT
  127.0.0.1:64082      -> 127.0.0.1:64083       ESTABLISHED
  127.0.0.1:64083      -> 127.0.0.1:64082       ESTABLISHED

ClientLauncher.exe PID 22336
  127.0.0.1:60520      -> 127.0.0.1:7897        CLOSE_WAIT
  127.0.0.1:65475      -> 127.0.0.1:7897        CLOSE_WAIT
```

The local proxy listener was still:

```text
PID 8908  com.vortex.helper  listens on 127.0.0.1:7897
```

No new remote game-state connection appeared when entering replay. The
evidence still points to the main Unity process reusing the existing `443`
connection for lobby and replay traffic, with proxy-influenced local side
connections around `127.0.0.1:7897`.

### Visual capture pass

A separate screen-observation route was also tested in replay view. The
Windows client exposes a normal top-level window titled `麻雀一番街`; after
enabling DPI awareness, `PrintWindow` with rendered-content flags can capture
the full client surface while the window is mostly offscreen.

Observed window metadata:

```text
HWND 592476
Title 麻雀一番街
Rect x=-2100 y=0 width=2586 height=1530
```

This produced complete 2586x1530 replay screenshots, including the table,
hands, rivers, score display, and replay controls. The first successful replay
capture is stored as a local artifact:

```text
packages/py-core/artifacts/screen-capture/riichi_city_replay_loaded_20260625_122341.png
```

The bottom player hand was cropped successfully from the captured replay image
using fixed boxes for this client size. Additional replay steps were advanced
with the window kept mostly offscreen, and per-tile crops/contact sheets were
saved under:

```text
packages/py-core/artifacts/tile-crops/replay_20260625_bottom_hand/
packages/py-core/artifacts/tile-crops/replay_steps_20260625/
packages/py-core/artifacts/tile-crops/replay_more_20260625/
```

The crop pass confirms that visual recognition is plausible for a later
prototype, but it has several important constraints:

* the window must not be minimized, because minimized windows can collapse to a
  sentinel rectangle and stop rendering useful content;
* DPI awareness is required, otherwise only a scaled top-left portion may be
  captured;
* fixed crop boxes are tied to the observed 2586x1530 client geometry and need
  either geometry normalization or per-resolution calibration;
* the bottom draw slot can be empty in replay, so a recognizer must support an
  explicit empty-slot result;
* replay navigation clicks may briefly require focus even when the window is
  mostly offscreen, but passive screenshot capture itself does not require the
  client to be visibly foregrounded.

This visual path is separate from mjai/network observation. It can support a
future OCR/template-matching prototype for replay or safe local analysis, but
it does not by itself provide an authoritative event stream and should not be
treated as a packet decoder or platform adapter.

### M38 conclusion

M38 confirms a feasible observation boundary but not a decoded event stream.
The client is a Unity IL2CPP game with an explicit `wss://` game endpoint and
Lua/protobuf/sproto clues in its assets. Runtime checks show the main game
process owns the persistent remote `443` connection in both lobby and replay.
The additional visual pass confirms that full-window screenshot observation is
also feasible for a later prototype, provided the client remains rendered and
the capture geometry is calibrated.

The recommended next milestone is a separate, explicitly scoped M39 design
task for a read-only Riichi City bridge strategy. That task should choose one
safe path before implementation:

* proxy-aware metadata probe that still avoids payload capture;
* user-provided external capture artifact importer, if the user captures data
  with their own tool and wants only offline conversion;
* local replay/log/file discovery if the client stores replay data on disk;
* calibrated visual screenshot recognizer for replay/safe local analysis;
* documentation-only protocol research notes.

Do not start M39 by implementing MITM, CA trust changes, packet dumping,
process injection, protocol decoding, autoplay, or ranked-match assistance.
