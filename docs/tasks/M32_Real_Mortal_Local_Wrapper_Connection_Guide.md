# M32 Real Mortal Local Wrapper Connection Guide v0

## Current phase

The project now has local/debug infrastructure for Mortal-compatible runtime
diagnostics:

```text
Mortal-compatible config path
  -> preflight
  -> one-request smoke
  -> optional recording review bridge
  -> decision point API and web-debug panel
```

M31 proved the application-side connection path, but the repository only
contains `configs/mortal.local.example.json` with placeholder paths. A real
local Mortal run still requires a user-provided wrapper executable/script and
model path outside this project.

## Task objective

Document and prepare the manual path from placeholder config to a real local
Mortal-compatible smoke run:

```text
local wrapper + model path
  -> configs/mortal.local.json
  -> preflight ok
  -> smoke ok
  -> optional recording review
```

The goal is to make the first real local connection reproducible without
turning this project into a Mortal model manager.

## In scope

* Add a focused real-local connection guide.
* Document how to copy `configs/mortal.local.example.json` to
  `configs/mortal.local.json`.
* Document every config field needed for a local wrapper:

```text
executable
args
cwd
env
weights_path
require_weights
timeout_s
startup_timeout_s
engine_name
strict_stderr
```

* Document the wrapper protocol contract:

```text
stdin: one EngineRequest JSON object per line
stdout: one EngineResult, simplified fixture response, or Mortal-like raw JSON object per line
```

* Document CLI validation:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-preflight --config ../../configs/mortal.local.json --pretty
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-smoke --config ../../configs/mortal.local.json --pretty
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-recording-review --config ../../configs/mortal.local.json --replay examples/simple_round.jsonl --recording-root ../../recordings --pretty
```

* Document the equivalent web-debug panel flow.
* Add a troubleshooting section for common issue codes:

```text
engine.external_not_enabled
engine.executable_missing
engine.executable_not_file
engine.cwd_missing
engine.weights_missing
engine.invalid_timeout
engine.timeout
engine.process_exit
engine.malformed_json
engine.invalid_response
```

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
