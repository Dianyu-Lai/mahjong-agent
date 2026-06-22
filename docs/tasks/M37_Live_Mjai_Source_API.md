# M37 Live Mjai Source API v0

## Current phase

M34-M36 proved that local Akagi Mortal4p can produce recommendations from
replay-style mjai event streams, and the debug UI can inspect those decision
points. The next useful step toward real-time use is not platform capture yet;
it is a clean local ingress boundary for already-normalized mjai events.

Akagi's architecture is a useful reference:

```text
capture transport
  -> platform bridge
  -> mjai event bus
  -> bot / analysis / UI
```

M37 implements only the `mjai event bus` ingress shape for this project. Future
platform-specific capture or bridge code can target this boundary.

## Task objective

Add a local debug-only live mjai source API:

```text
external local producer
  -> already-normalized mjai event JSON
  -> live source API
  -> existing MahjongSession
  -> existing WebSocket broadcast / recording / decision point path
```

This validates the real-time pipeline without implementing any platform
capture.

## In scope

* Add an API endpoint for pushing one or more raw mjai event objects into an
  existing session as a live source.
* Preserve the existing `/sessions/{session_id}/events` and replay APIs.
* Reuse `SessionManager.apply_raw_event()` and existing WebSocket broadcasts.
* Return per-event results for batch pushes.
* Add deterministic tests using mock/default engines; normal tests must not
  require real Akagi, Mortal, network access, browser capture, or API keys.
* Document how a future external capture process should use the endpoint.
* Document that platform-specific capture and bridge code remain later work.

## Out of scope

Do not implement:

* Ichibangai / Riichi City capture
* Mahjong Soul capture
* Tenhou capture
* MITM proxy
* CA installation or trust management
* Chromium/CDP capture
* packet decoding
* protobuf decoding
* platform bridge state machines
* automatic browser launching
* autoplay
* platform adapters
* direct integration with Akagi capture code
* copying Akagi source code
* scoring
* yaku validation
* polished production UI
* Tauri desktop packaging
* training question generation
* gameplay mistake detection
* discard quality judgment

## Expected modified files

```text
docs/CURRENT_TASK.md
docs/tasks/M37_Live_Mjai_Source_API.md
docs/ARCHITECTURE.md
packages/py-core/mahjong_agent/api/app.py
packages/py-core/mahjong_agent/api/schemas.py
packages/py-core/tests/test_api_live_source.py
```

## Validation commands

Run from repository root:

```bash
cd packages/py-core
python -m pytest tests/test_api_live_source.py
```

If frontend files are touched, also run:

```bash
cd apps/web-debug
npm run build
npx tsc --noEmit
```
