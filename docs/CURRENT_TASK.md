# Current Task: M31 Local Mortal Runtime Debug Panel v0

Active task file: `docs/tasks/M31_Local_Mortal_Runtime_Debug_Panel.md`

## Current phase

The project currently has the following local debug/review chain:

```text
mjai events
  -> state / replay
  -> event source abstraction
  -> recording artifacts
  -> review report
  -> regression check
  -> review diff
  -> golden QA
  -> engine adapter contract
  -> mock / unavailable engine
  -> Mortal subprocess transport
  -> Mortal-like raw output normalization
  -> engine snapshot stability / regression fixtures
  -> structured review issues
  -> local Mortal runtime preflight / smoke
  -> redacted local wrapper profiles
  -> runtime recording review bridge
  -> decision point index
  -> decision points API / web-debug panel
```

M18 introduced recording review and regression reports.

M19 introduced review diff and baseline comparison.

M20 introduced golden QA.

M21 introduced the stable engine adapter contract.

M22 introduced Mortal subprocess transport.

M23 introduced Mortal-like raw output normalization.

M24 introduced engine decision snapshot stability and regression fixtures.

M25 introduced a stable structured issue taxonomy and severity model.

M26 introduced a local runtime preflight and smoke harness for a user-provided
Mortal-compatible subprocess wrapper.

M27 added redacted wrapper profiles, report saving, and optional manual smoke
tooling on top of M26.

M28 bridged a local Mortal-compatible runtime config into recording review by
replaying a local mjai JSONL file, recording artifacts, and generating
review/regression/snapshot/issues/self-diff output.

M29 added a stable decision point index for recordings and M28 reports.

M30 exposed the decision point index through the local API and a minimal
web-debug panel.

M31 adds a local/debug API and web-debug panel for running existing M26/M27
Mortal-compatible runtime preflight and smoke diagnostics from a user-provided
config path.

## Task objective

Expose local Mortal-compatible runtime diagnostics through the debug API and UI:

```text
config path
  -> POST /runtime/mortal/preflight
  -> POST /runtime/mortal/smoke
  -> apps/web-debug runtime config panel
```

This is setup/connectivity diagnostics only, not production Mortal inference.

## In scope

* Add local API request/response schemas for a runtime config path.
* Add `POST /runtime/mortal/preflight`.
* Add `POST /runtime/mortal/smoke`.
* Reuse the existing runtime harness code under `engines/`.
* Add focused backend API tests with deterministic fake wrapper fixtures and
  `tmp_path`.
* Add a compact web-debug runtime panel with config path input, preflight and
  smoke actions, summary/status output, and raw JSON output.
* Update documentation.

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
