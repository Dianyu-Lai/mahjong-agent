# Mortal Wrapper Profile

M27 adds a redacted profile and manual smoke workflow for a user-provided
Mortal-compatible JSONL wrapper.

This is local setup tooling only. It does not download weights, load weights
inside this project, import Mortal, vendor Mortal, implement live capture, or
provide production inference.

## Profile

From `packages/py-core`:

```bash
python -m mahjong_agent.review.review_cli mortal-profile --config ../../configs/mortal.local.json --pretty
```

Or set:

```bash
MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG=../../configs/mortal.local.json
python -m mahjong_agent.review.review_cli mortal-profile --pretty
```

The profile is redacted by design. It preserves stable facts such as timeout
values, engine name/version, argument count, env key names, and supported
request/response contract names. It does not expose full local paths, env
values, raw stderr/stdout, usernames, or model file paths.

## Redacted Reports

Preflight and smoke can emit redacted reports:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 \
python -m mahjong_agent.review.review_cli mortal-preflight \
  --config ../../configs/mortal.local.json \
  --redact \
  --output ../../reports/mortal-preflight.json \
  --pretty

MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 \
python -m mahjong_agent.review.review_cli mortal-smoke \
  --config ../../configs/mortal.local.json \
  --redact \
  --output ../../reports/mortal-smoke.json \
  --pretty
```

`--output` writes the same deterministic JSON that is printed to stdout.

M28 extends the same redaction and report-saving behavior to recording review:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 \
python -m mahjong_agent.review.review_cli mortal-recording-review \
  --config ../../configs/mortal.local.json \
  --replay examples/simple_round.jsonl \
  --recording-root ../../recordings \
  --redact \
  --output ../../reports/mortal-recording-review.json \
  --pretty
```

## Wrapper Contract

The configured process must read one JSON object per stdin line:

```json
{
  "type": "engine_request",
  "request": {}
}
```

The request object is the M21 `EngineRequest` serialized by
`engine_request_to_dict`.

The process may return one of:

* a full M21 `engine_result` response
* the simplified fixture response
* a documented M23 Mortal-like raw response

## Optional Manual Smoke

The test suite includes an optional manual smoke hook marked
`mortal_runtime_manual`. It skips unless both environment variables are set:

```bash
MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG=../../configs/mortal.local.json
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1
```

Normal CI and local tests do not require real Mortal or any real model files.
M28 also adds `mortal_runtime_recording_manual` for the replay-to-recording
bridge.

## Redaction Scope

Redaction is intended for local reports and debugging. It hides:

* full paths
* env values
* sensitive env-like values such as tokens and passwords
* raw stdout/stderr fields that may contain local paths

It may retain:

* whether paths are configured
* path suffixes
* env key names
* timeout values
* engine name/version
* issue codes and diagnostics statuses
