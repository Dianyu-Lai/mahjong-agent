# M36 Web Debug Review Workspace v0

## Current phase

M30-M35 made the debug UI useful for local sessions, recording, decision point
inspection, Akagi example bots, Akagi Mortal4p smoke, and future online config
safety. The current page is functional but visually flat: controls, status,
readable state, decision points, and raw JSON are all present, but the workflow
is not organized around how the user actually tests a local Mortal review path.

## Task objective

Turn `apps/web-debug` into a clearer local review workspace for manual debug:

```text
connection/status
  -> engine preset/session setup
  -> replay controls
  -> table/readable state
  -> decision points
  -> raw JSON
```

This is still a debug tool, not a polished production UI.

## In scope

* Reorganize the web-debug layout into clearer functional areas.
* Add compact visual status summaries for backend/session/replay/recording and
  engine guard state.
* Improve the readable state panel so the actor hand, round, recommendation,
  shanten, waits, ukeire, dora, and discards are easier to scan.
* Improve decision point rows with better status chips and selected-point raw
  inspection.
* Keep Akagi example, Akagi Mortal4p, and future online quick-fill controls.
* Keep all existing API behavior and backend contracts.
* Update documentation to describe the revised debug workflow.
* Run frontend validation. Run backend tests only if backend files are touched.

## Out of scope

Do not implement:

* real online Mortal server calls
* Discord API key acquisition or storage
* local 8B model hosting
* model downloaders
* model weight loading inside this project
* live capture
* Akagi live proxy integration
* MITM proxy
* Chromium/CDP capture
* Mahjong Soul adapter
* Tenhou adapter
* autoplay
* platform adapters
* direct Mortal import
* AGPL Mortal vendoring
* production Mortal inference service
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
docs/tasks/M36_Web_Debug_Review_Workspace.md
docs/ARCHITECTURE.md
apps/web-debug/README.md
apps/web-debug/src/App.tsx
apps/web-debug/src/styles.css
```

## Validation commands

Run from repository root:

```bash
cd apps/web-debug
npm run build
npx tsc --noEmit
```

If backend files are touched, also run:

```bash
cd packages/py-core
python -m pytest
```
