# Local Mortal Runtime Harness

M26 adds a local preflight and smoke harness for a user-provided
Mortal-compatible subprocess wrapper.

This harness sits on top of the M21 engine contract, the M22 JSONL subprocess
transport, and the M23 Mortal-like raw output normalizer. It does not download
weights, load models inside this project, import Mortal, vendor Mortal source,
or provide production Mortal integration.

## Config

Example config:

```json
{
  "kind": "mortal_subprocess",
  "executable": "E:/path/to/mortal-jsonl-wrapper.exe",
  "args": [],
  "cwd": null,
  "env": {
    "MORTAL_MODEL_PATH": "E:/path/to/mortal-model.pt"
  },
  "weights_path": "E:/path/to/mortal-model.pt",
  "require_weights": false,
  "timeout_s": 5.0,
  "startup_timeout_s": 5.0,
  "engine_name": "mortal-subprocess",
  "engine_version": null,
  "strict_stderr": false
}
```

`command` is also accepted for compatibility:

```json
{
  "kind": "mortal_subprocess",
  "command": ["python", "wrapper.py", "--mode", "jsonl"],
  "timeout_s": 5.0
}
```

`weights_path` is used only for preflight and for passing
`MORTAL_MODEL_PATH` into the subprocess environment when that variable is not
already configured. The project does not inspect, load, download, or validate
model contents.

## Preflight

From `packages/py-core`:

```bash
python -m mahjong_agent.review.review_cli mortal-preflight --config ../../configs/mortal.local.json --pretty
```

M27 also supports config fallback from `MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG`,
redacted output, and report saving:

```bash
python -m mahjong_agent.review.review_cli mortal-preflight --redact --output ../../reports/mortal-preflight.json --pretty
```

Preflight checks:

* `MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1`
* executable exists or resolves from `PATH`
* executable is a file
* configured `cwd` exists and is a directory
* timeout values are positive numbers
* configured `weights_path` exists and is a file

Failures are returned as deterministic JSON with structured review issues,
not tracebacks.

## Smoke

From `packages/py-core`:

```bash
python -m mahjong_agent.review.review_cli mortal-smoke --config ../../configs/mortal.local.json --pretty
```

Redacted smoke reports can be saved the same way:

```bash
python -m mahjong_agent.review.review_cli mortal-smoke --redact --output ../../reports/mortal-smoke.json --pretty
```

Smoke first runs preflight. If preflight passes, it sends one stable
`EngineRequest` through `MortalSubprocessEngine` and prints the resulting
`EngineResult`, diagnostics, and structured issues.

The subprocess must emit one JSON object per stdout line using either:

* the full M21 `engine_result` response
* the simplified fixture response
* a documented M23 Mortal-like raw response

## Debug API and Web Panel

M31 exposes the same local diagnostics through the FastAPI debug backend:

```text
POST /runtime/mortal/preflight
POST /runtime/mortal/smoke
```

Request body:

```json
{
  "config_path": "../../configs/mortal.local.json"
}
```

Both endpoints return the same structured harness JSON as the CLI. Config file
read or parse failures return HTTP 400. Preflight failures such as the external
engine gate, missing executable, missing cwd, invalid timeout, or missing
weights are returned as normal structured JSON with `ok: false` and review
issues.

When the backend is running, `apps/web-debug` includes a Local Mortal runtime
panel with a config-path input, Preflight button, Smoke button, compact status
fields, and raw JSON output. The backend process must still opt in to external
subprocess execution:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.api.app
```

This panel is for local setup diagnostics only. It does not edit config files,
accept arbitrary command text from the UI, keep a long-running Mortal process
alive from the UI, download or load weights inside this project, import Mortal,
vendor Mortal, implement live capture, score hands, validate yaku, or provide
production inference.

## Profile

M27 adds a redacted profile command:

```bash
python -m mahjong_agent.review.review_cli mortal-profile --config ../../configs/mortal.local.json --pretty
```

The profile is safe for local debugging reports: full paths, env values,
stderr/stdout, and model paths are redacted. See `MORTAL_WRAPPER_PROFILE.md`.

## Recording Review

M28 can replay a local mjai JSONL file through the configured runtime and
immediately review the generated recording:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-recording-review --config ../../configs/mortal.local.json --replay examples/simple_round.jsonl --recording-root ../../recordings --pretty
```

Use `--redact --output ../../reports/mortal-recording-review.json` to save a
sanitized report. See `MORTAL_RUNTIME_RECORDING_REVIEW.md`.

## Issue Codes

M26 may emit these engine issue codes:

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
engine.smoke_failed
```

## Non-goals

The runtime harness is not live capture, a platform adapter, scoring, yaku
validation, model management, production inference, frontend UI, wrapper
generation, or training question generation.
