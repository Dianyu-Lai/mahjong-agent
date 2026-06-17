# M22: Mortal Subprocess Adapter Prototype v0

## Goal

Implement a minimal subprocess-based engine adapter prototype for future Mortal integration.

M22 should connect the M21 engine adapter contract to an external process through a deterministic local JSONL protocol.

M22 is not the full production Mortal integration.

The goal is to validate this boundary:

```text
mahjong-agent
  -> EngineRequest
  -> subprocess stdin JSONL
  -> subprocess stdout JSONL
  -> EngineResult
  -> review / regression / QA
```

The implementation should use a mock subprocess fixture for tests, so M22 can be completed without real Mortal weights, real Mortal runtime, network access, or model downloads.

## Background

Completed milestones:

* M18: Recording Review and Regression Report v0
* M19: Recording Review Diff and Baseline Comparison v0
* M20: Golden Recording Test Suite and End-to-End QA Harness v0
* M21: Engine Adapter Contract and Mock Decision Schema v0

M21 introduced the stable engine contract:

* `EngineRequest`
* `EngineResult`
* `EngineDecision`
* `EngineCandidate`
* `EngineDiagnostics`
* `EngineAdapter`
* serialization helpers such as:

  * `engine_request_to_dict(...)`
  * `engine_result_to_dict(...)`

M22 should reuse this contract directly.

Do not bypass the M21 engine models.

## Core Principle

The subprocess adapter should be a transport layer.

It should not know mahjong strategy.

It should not implement Mortal-specific decision logic yet.

It should only:

1. Serialize an `EngineRequest`.
2. Send it to a subprocess.
3. Read one response line.
4. Parse it into `EngineResult`.
5. Map process failures into `EngineDiagnostics`.

## Required Features

### 1. Add Mortal subprocess adapter module

Add a new adapter implementation.

Suggested file:

```text
packages/py-core/mahjong_agent/engines/mortal_subprocess.py
```

Suggested classes:

```python
@dataclass(frozen=True, slots=True)
class MortalSubprocessConfig:
    command: list[str]
    cwd: str | None = None
    env: dict[str, str] | None = None
    timeout_s: float = 5.0
    startup_timeout_s: float = 5.0
    engine_name: str = "mortal-subprocess"
    engine_version: str | None = None
    strict_stderr: bool = False


class MortalSubprocessEngine:
    ...
```

`MortalSubprocessEngine` should implement the M21 `EngineAdapter` protocol.

The adapter should support:

* lazy subprocess startup
* request/response JSONL over stdin/stdout
* per-request timeout
* clean shutdown
* process crash detection
* malformed response handling
* stderr capture or best-effort diagnostic reporting
* deterministic `EngineResult` mapping

Do not require a real Mortal binary.

Do not download weights.

Do not import Mortal code directly.

### 2. JSONL protocol

Use a simple one-request-one-response JSONL protocol.

Request line sent to subprocess:

```json
{"type":"engine_request","request":{...}}
```

The `request` field should be produced by the M21 serialization helper, preferably `engine_request_to_dict(...)`.

Response line read from subprocess should support one of these forms.

Preferred success response:

```json
{
  "type": "engine_result",
  "result": {
    "ok": true,
    "request_id": "req-1",
    "decision": {
      "request_id": "req-1",
      "engine_name": "mock-mortal-process",
      "engine_version": "fixture",
      "actor": 0,
      "recommended_action": {"type": "dahai", "actor": 0, "pai": "1m"},
      "candidates": [],
      "confidence": null,
      "diagnostics": {
        "status": "ok",
        "latency_ms": 1.0,
        "warnings": [],
        "errors": [],
        "raw": null
      }
    },
    "diagnostics": {
      "status": "ok",
      "latency_ms": 1.0,
      "warnings": [],
      "errors": [],
      "raw": null
    }
  }
}
```

Acceptable simplified response for fixture processes:

```json
{
  "ok": true,
  "recommended_action": {"type": "dahai", "actor": 0, "pai": "1m"},
  "candidates": []
}
```

If supporting simplified responses makes the adapter messy, only support the full `engine_result` response and document it.

All subprocess responses must be one JSON object per line.

Do not implement multi-line JSON.

Do not rely on interactive prompts.

### 3. Failure mapping

Map subprocess failures into the M21 diagnostics model.

Required mappings:

```text
subprocess executable not found -> unavailable
subprocess startup failure -> unavailable or engine_error
request timeout -> timeout
process exits before response -> engine_error
malformed JSON response -> engine_error
response missing required fields -> engine_error
stdin broken pipe -> engine_error
unsupported request/response type -> unsupported or engine_error
```

The returned `EngineResult` should follow M21 rules:

* `ok == False`
* `decision == None`
* `diagnostics.status` set to the mapped status
* `diagnostics.errors` contains a clear message
* no unhandled exception for normal engine failure modes

Unexpected programmer errors may still raise, but external process failures should become `EngineResult` diagnostics.

### 4. Lifecycle

Implement explicit lifecycle helpers if clean:

```python
start()
close()
is_running()
```

The adapter should also work when `analyze(...)` is called without manually calling `start()`.

Use lazy startup:

```text
first analyze call -> start process if needed
```

Ensure process cleanup in tests.

If context manager support is simple, add:

```python
with MortalSubprocessEngine(config) as engine:
    result = engine.analyze(request)
```

This is optional but useful.

### 5. Engine config integration

Extend existing engine config/factory support if present.

Current M21 supports at least:

```python
{"kind": "unavailable"}
```

Add support for something like:

```python
{
  "kind": "mortal_subprocess",
  "command": ["python", "path/to/mock_mortal_process.py"],
  "timeout_s": 5.0
}
```

Use the project’s existing engine factory style.

Do not introduce a heavy dependency injection framework.

### 6. Mock subprocess fixture

Add a local test fixture script.

Suggested path:

```text
packages/py-core/tests/fixtures/engines/mock_mortal_process.py
```

The script should:

1. Read JSONL lines from stdin.
2. Parse each request.
3. Emit one JSON response line to stdout.
4. Flush stdout after each response.
5. Support deterministic success response.
6. Support test modes for timeout, malformed output, and process crash if easy.

Suggested modes:

```bash
python mock_mortal_process.py --mode ok
python mock_mortal_process.py --mode malformed
python mock_mortal_process.py --mode sleep
python mock_mortal_process.py --mode exit
```

Keep it small.

Do not use network.

Do not import project internals unless necessary.

### 7. Optional CLI smoke command

If clean, add a small CLI smoke command.

Suggested command:

```bash
python -m mahjong_agent.review.review_cli engine-subprocess-smoke \
  <recording_dir> \
  --command "python path/to/mock_mortal_process.py --mode ok" \
  --pretty
```

However, this is optional.

Do not overbuild the CLI.

M22’s main value is the subprocess adapter and tests.

If command parsing for subprocess commands is awkward or risky, skip this CLI and document direct Python usage instead.

### 8. Review / regression compatibility

The existing review/regression/QA pipeline should continue to work with:

* mock engine
* unavailable engine
* subprocess engine

Do not make real Mortal required.

Do not change public review report fields unless necessary.

If engine diagnostics are added to review output, preserve backward compatibility as much as possible.

M20 golden QA must still pass with the default mock engine.

### 9. AGPL boundary documentation

Add documentation explaining the intended process boundary.

Mortal is AGPL-licensed, so mahjong-agent should treat it as an external process.

Document that M22:

* does not vendor Mortal
* does not import Mortal code
* does not distribute Mortal weights
* communicates through stdin/stdout JSONL
* keeps the adapter generic enough for future subprocess engines

Do not give legal advice.

Keep the wording engineering-focused.

## Tests

Add focused tests.

Suggested file:

```text
packages/py-core/tests/test_mortal_subprocess_engine.py
```

Required test cases:

1. Subprocess adapter implements the M21 `EngineAdapter` contract.
2. `analyze(...)` with mock subprocess `--mode ok` returns `EngineResult.ok == True`.
3. Successful subprocess result has diagnostics status `ok`.
4. Successful subprocess result includes stable `request_id`.
5. Candidate / recommended action output is parsed deterministically.
6. Missing executable maps to `unavailable` or `engine_error` consistently.
7. Malformed subprocess output maps to `engine_error`.
8. Timeout maps to `timeout`.
9. Process exits before response maps to `engine_error`.
10. Adapter can handle at least two sequential requests to the same subprocess.
11. Adapter cleanup terminates the subprocess.
12. Engine factory can construct the subprocess engine from config if factory support is added.
13. Review/regression can consume subprocess engine result if integrated.
14. Existing golden QA still passes.

Do not require real Mortal.

Do not require model weights.

Do not require network.

Do not require frontend.

Tests must be local and deterministic.

Use short timeout values in tests.

Avoid flaky sleeps where possible.

## Documentation

Update:

```text
docs/ENGINE_ADAPTERS.md
docs/ARCHITECTURE.md
packages/py-core/README.md
```

If useful, add:

```text
docs/MORTAL_SUBPROCESS.md
```

Document:

* purpose of the subprocess adapter
* JSONL request/response protocol
* diagnostics status mapping
* mock subprocess fixture usage
* how this prepares for future real Mortal integration
* what M22 intentionally does not implement

## Non-goals

Do not implement:

* real Mortal production integration
* real Mortal output normalization
* Mortal weight loading
* Mortal weight download
* Mortal installation automation
* platform adapter
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* screen recognition
* live event capture
* scoring
* yaku validation
* polished frontend UI
* training question generation
* LangChain behavior

Do not move platform logic into state/rules/agent.

Do not rewrite M18, M19, M20, or M21 unnecessarily.

Do not introduce external services.

Do not require network access.

## Compatibility Requirements

All existing tests must continue to pass.

M18 review behavior must remain stable.

M19 diff behavior must remain stable.

M20 golden QA must remain stable.

M21 engine contract must remain stable.

Prefer additive changes.

Avoid breaking public JSON unless unavoidable.

## Validation

Run:

```bash
cd packages/py-core
python -m pytest
```

Also run:

```bash
python -m mahjong_agent.review.review_cli qa-golden --pretty
```

If the normal managed shell hits the known WindowsApps Python login-session issue, rerun in the elevated shell and document that the elevated shell passes.

If frontend was not touched, do not run web-debug build.

If frontend is touched unexpectedly, explain why and run:

```bash
cd apps/web-debug
npm run build
```

Expected result:

```text
all tests pass
golden QA passes
```
