# Current Task: M32 Real Mortal Local Wrapper Connection Guide v0

Active task file: `docs/tasks/M32_Real_Mortal_Local_Wrapper_Connection_Guide.md`

## Current phase

The project now has local/debug Mortal-compatible runtime plumbing:

```text
local config path
  -> preflight
  -> smoke
  -> optional recording review bridge
  -> decision point API
  -> web-debug runtime panel
```

M26 introduced local runtime preflight and smoke.
M27 added redacted profiles and report saving.
M28 added runtime recording review.
M29 added decision point indexing.
M30 exposed decision points through the API and web-debug.
M31 exposed local runtime preflight/smoke through the API and web-debug.

The repository currently only contains `configs/mortal.local.example.json` with
placeholder paths. A real local Mortal run still requires a user-provided
Mortal-compatible wrapper executable/script and model path outside this
project.

## Task objective

Prepare the manual path from placeholder config to a real local
Mortal-compatible smoke run:

```text
local wrapper + model path
  -> configs/mortal.local.json
  -> preflight ok
  -> smoke ok
  -> optional recording review
```

This is a connection guide and local validation task, not production Mortal
integration.

## In scope

* Add a focused real-local connection guide.
* Document how to create `configs/mortal.local.json` from the example.
* Document the config fields and wrapper JSONL protocol contract.
* Document CLI validation commands.
* Document the equivalent web-debug panel flow.
* Document troubleshooting for common runtime issue codes.
* Keep real local paths out of git.
* Update documentation only unless a small config/docs helper is clearly needed.

## Out of scope

Do not implement:

* Mortal weight downloading
* Mortal weight loading inside this project
* direct Mortal import
* AGPL Mortal vendoring
* wrapper generation from Mortal internals
* production Mortal inference service
* long-running Mortal lifecycle management from the UI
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
docs/tasks/M32_Real_Mortal_Local_Wrapper_Connection_Guide.md
docs/MORTAL_RUNTIME.md
docs/MORTAL_SUBPROCESS.md
apps/web-debug/README.md
packages/py-core/README.md
```

Optional if useful:

```text
docs/REAL_MORTAL_CONNECTION.md
```

## Validation commands

For documentation-only changes:

```bash
cd packages/py-core
python -m pytest tests/test_mortal_runtime.py tests/test_mortal_runtime_cli.py tests/test_mortal_runtime_api.py
```

If frontend docs or UI text changes are made:

```bash
cd apps/web-debug
npm run build
npx tsc --noEmit
```

Manual real-local validation, only after the user provides real local paths:

```bash
cd packages/py-core
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-preflight --config ../../configs/mortal.local.json --pretty
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-smoke --config ../../configs/mortal.local.json --pretty
```

If the normal Windows managed shell hits the known WindowsApps Python
login-session issue, rerun QA in an elevated shell and record the result.
