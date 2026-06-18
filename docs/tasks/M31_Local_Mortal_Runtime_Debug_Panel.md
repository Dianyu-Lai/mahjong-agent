# M31 Local Mortal Runtime Debug Panel v0

## Current phase

The project now has:

```text
local Mortal-compatible config
  -> runtime preflight / smoke harness
  -> optional recording review bridge
  -> decision point API
  -> minimal web-debug inspection panel
```

M31 adds a small local/debug API and web-debug panel so a user can point the
running debug app at a local Mortal-compatible wrapper config and run the same
preflight/smoke checks already available from the review CLI.

This is a connection diagnostic, not production Mortal integration.

## Task objective

Expose local Mortal-compatible runtime diagnostics through the debug API and UI:

```text
config path
  -> POST /runtime/mortal/preflight
  -> POST /runtime/mortal/smoke
  -> apps/web-debug runtime config panel
```

The UI should help a local developer manually confirm whether their wrapper
config is discoverable, passes preflight, and can produce one deterministic
engine response through the existing M26/M27 smoke path.

## In scope

* Add local API request/response schemas for a runtime config path.
* Add debug-only API endpoints:

```bash
POST /runtime/mortal/preflight
POST /runtime/mortal/smoke
```

* Reuse the existing runtime harness code under `engines/`; do not duplicate
  subprocess logic in the API layer.
* Add focused backend tests using deterministic fake wrapper fixtures and
  `tmp_path`.
* Add a compact `apps/web-debug` runtime panel:

```text
config path input
preflight button
smoke button
summary/status output
raw JSON output
```

* Document how the debug API/UI relates to the existing CLI runtime workflow.

## Out of scope

Do not implement:

* real Mortal production integration
* Mortal weight downloading
* Mortal weight loading inside this project
* direct Mortal import
* AGPL Mortal vendoring
* long-running Mortal lifecycle management from the UI
* arbitrary command execution from free-form UI fields
* config editing/writing from the UI
* platform adapters
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* live capture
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
docs/tasks/M31_Local_Mortal_Runtime_Debug_Panel.md
packages/py-core/mahjong_agent/api/app.py
packages/py-core/mahjong_agent/api/schemas.py
packages/py-core/tests/test_mortal_runtime_api.py
apps/web-debug/src/api.ts
apps/web-debug/src/App.tsx
apps/web-debug/src/styles.css
docs/ARCHITECTURE.md
docs/MORTAL_RUNTIME.md
apps/web-debug/README.md
packages/py-core/README.md
```

## Validation commands

Run from repository root:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
```

Because frontend files are touched, also run:

```bash
cd apps/web-debug
npm install
npm run build
npx tsc --noEmit
```

If the normal Windows managed shell hits the known WindowsApps Python
login-session issue, rerun QA in an elevated shell and record the result.
