# M21: Engine Adapter Contract and Mock Decision Schema v0

## Goal

Define and stabilize the engine adapter contract used by mock engines and future Mortal subprocess integration.

M21 should not integrate real Mortal yet.

The goal is to make the project have a clear, deterministic, testable boundary between:

```text
mahjong-agent state/replay/review pipeline
  -> engine request
  -> engine adapter
  -> engine decision
  -> diagnostics / review / regression / QA
```

After M21, future milestones should be able to plug in a real Mortal subprocess adapter without changing review, regression, QA, or API-facing decision schemas.

## Background

The project already has:

* mjai tile/event parsing
* player/table state tracking
* replay runner
* event source abstraction
* recording artifacts
* recording review report
* regression check
* review diff / baseline comparison
* golden QA suite

Recent completed milestones:

* M18: Recording Review and Regression Report v0
* M19: Recording Review Diff and Baseline Comparison v0
* M20: Golden Recording Test Suite and End-to-End QA Harness v0

The current system can already validate offline recordings through:

```text
mjai events
  -> replay/source
  -> recording artifacts
  -> review report
  -> regression check
  -> review diff
  -> golden QA
```

M21 should prepare the engine layer so later real Mortal integration is isolated and safe.

## Core Design Principle

The engine boundary must be explicit.

The rest of the system should not depend on a particular engine implementation.

Mock engine, unavailable engine, and future Mortal subprocess engine should all produce the same high-level result shape.

## Required Features

### 1. Define EngineRequest

Add a structured request model that represents what the engine needs in order to analyze a decision point.

Suggested shape:

```python
@dataclass(frozen=True, slots=True)
class EngineRequest:
    request_id: str
    session_id: str | None
    actor: int
    event_index: int | None
    step_index: int | None
    table_state: object
    legal_actions: list[object]
    context: dict[str, object]
```

The exact fields may differ based on the current project style.

Important requirements:

* It must include the acting player.
* It must include enough context to trace the decision back to a replay/recording step.
* It must not expose platform-specific details.
* It must be serializable or convertible to a stable dictionary.
* It should not require real Mortal.

If the current state model is not cleanly serializable, provide a stable adapter/helper that extracts only the fields needed by the engine contract.

### 2. Define EngineDecision

Add a structured decision model that represents a successful engine output.

Suggested shape:

```python
@dataclass(frozen=True, slots=True)
class EngineDecision:
    request_id: str
    engine_name: str
    engine_version: str | None
    actor: int
    recommended_action: object | None
    candidates: list[object]
    confidence: float | None
    diagnostics: object
```

The exact shape can follow the current code style.

The decision must support:

* recommended action
* ranked candidate actions if available
* confidence or score if available
* engine metadata
* diagnostics
* deterministic JSON output

Do not design this around only one engine.

### 3. Define EngineCandidate

Add a stable candidate action model.

Suggested shape:

```python
@dataclass(frozen=True, slots=True)
class EngineCandidate:
    action: object
    rank: int
    score: float | None
    reason: str | None
    metadata: dict[str, object]
```

Requirements:

* `rank` should be deterministic.
* `score` may be absent for simple mock engines.
* `metadata` should be reserved for engine-specific information.
* Do not require natural-language reasoning from the engine.

### 4. Define EngineDiagnostics

Add a diagnostics model for latency, status, and error metadata.

Suggested shape:

```python
@dataclass(frozen=True, slots=True)
class EngineDiagnostics:
    status: str
    latency_ms: float | None
    warnings: list[str]
    errors: list[str]
    raw: dict[str, object] | None
```

Allowed statuses should be small and documented.

Suggested statuses:

```text
ok
unavailable
timeout
invalid_request
engine_error
unsupported
```

Requirements:

* Mock engine should return `ok`.
* Unavailable engine should return `unavailable`.
* Future subprocess timeout should map to `timeout`.
* Engine crash or malformed response should map to `engine_error`.
* Invalid request should map to `invalid_request`.
* Unsupported state/action should map to `unsupported`.

### 5. Define EngineResult

Consider introducing one wrapper result type that can represent either success or failure.

Suggested shape:

```python
@dataclass(frozen=True, slots=True)
class EngineResult:
    ok: bool
    request_id: str
    decision: EngineDecision | None
    diagnostics: EngineDiagnostics
```

Requirements:

* `ok` should be true only when a usable decision exists.
* Failure should still produce diagnostics.
* Review/regression/QA should be able to consume both success and failure results.
* Failure should not crash replay unless the caller explicitly wants strict mode.

### 6. Define EngineAdapter Protocol

Add a minimal protocol/interface for engine adapters.

Suggested shape:

```python
class EngineAdapter(Protocol):
    @property
    def name(self) -> str:
        ...

    def analyze(self, request: EngineRequest) -> EngineResult:
        ...
```

If the current code already has an engine interface, update it carefully instead of creating a duplicate abstraction.

Requirements:

* Mock engine must implement this contract.
* Future Mortal subprocess adapter should be able to implement this contract.
* The protocol should not import platform adapter logic.
* The protocol should not require network access.
* The protocol should not require model weights.

### 7. Update Mock Engine

Update the existing mock engine to produce the new contract output.

The mock engine should be deterministic.

Suggested behavior:

* Return `EngineResult(ok=True, ...)`.
* Return at least one candidate if legal actions are available.
* Use stable ranking.
* Include `engine_name="mock"` or equivalent.
* Include diagnostics with `status="ok"`.

If no legal actions are available, return a clear failure or an empty-decision result according to the chosen contract.

Document the behavior.

### 8. Add Unavailable Engine

Add a simple unavailable engine adapter.

Purpose:

* Test engine failure path.
* Simulate missing Mortal / disabled engine.
* Allow review/regression to proceed without crashing.

Suggested behavior:

```text
EngineResult.ok = False
diagnostics.status = "unavailable"
diagnostics.errors includes a clear message
decision = None
```

This is important for future real Mortal integration because the system must degrade gracefully when the engine cannot run.

### 9. Review / Regression Integration

Update review/regression code so it consumes the new engine result shape.

Requirements:

* Existing review reports should continue to work.
* Engine validation counts should be based on the new diagnostics/status model.
* Engine unavailable should be represented clearly.
* Engine invalid/error/timeout statuses should be counted deterministically.
* M18/M19/M20 behavior should remain compatible.
* Golden QA should still pass.

Do not rewrite the whole review system.

Make the smallest clean integration required.

### 10. Serialization Helpers

Provide stable serialization helpers for the new engine models.

Suggested helpers:

```python
engine_request_to_dict(...)
engine_result_to_dict(...)
engine_decision_to_dict(...)
engine_diagnostics_to_dict(...)
```

or use the existing project-wide serialization style.

Requirements:

* JSON output must be deterministic.
* Tests should not depend on object memory addresses.
* Avoid unserializable raw state objects in public JSON.
* Keep unstable fields out of snapshots unless normalized.

### 11. CLI Behavior

If there is already a CLI command that invokes mock analysis, update it to use the new engine contract.

If clean, add a small debug command such as:

```bash
python -m mahjong_agent.review.review_cli engine-smoke <recording_dir> --pretty
```

This command is optional.

Do not overbuild CLI support in M21.

M21’s main value is the stable engine contract, not a new user-facing command.

### 12. API Behavior

Do not add new production API endpoints unless the existing debug API already has a clean engine analysis path.

If existing endpoints consume mock engine output, update them to the new contract.

Avoid introducing arbitrary path-based API behavior.

Avoid frontend changes unless required by existing tests.

## Tests

Add focused tests for the engine contract.

Suggested test file:

```text
packages/py-core/tests/test_engine_contract.py
```

Required test cases:

1. Mock engine returns `EngineResult.ok == True`.
2. Mock engine returns diagnostics status `ok`.
3. Mock engine output is deterministic for the same request.
4. Mock engine candidates are ranked deterministically.
5. Unavailable engine returns `EngineResult.ok == False`.
6. Unavailable engine returns diagnostics status `unavailable`.
7. Engine result serialization returns valid JSON-compatible data.
8. Invalid or empty legal actions are handled clearly.
9. Review/regression can consume successful engine results.
10. Review/regression can consume unavailable engine results without crashing.
11. Golden QA still passes.
12. Existing review diff tests still pass.

If current fixtures make some tests awkward, prefer small synthetic requests.

Do not require real Mortal.

Do not require model weights.

Do not require network.

Do not require frontend.

## Documentation

Update relevant docs:

```text
docs/ARCHITECTURE.md
docs/RECORDING_REVIEW.md
docs/GOLDEN_QA.md
packages/py-core/README.md
```

If useful, add a new doc:

```text
docs/ENGINE_ADAPTERS.md
```

Document:

* engine contract purpose
* EngineRequest
* EngineResult
* EngineDecision
* EngineCandidate
* EngineDiagnostics
* supported diagnostics statuses
* mock engine behavior
* unavailable engine behavior
* how this prepares for future Mortal subprocess integration
* what M21 intentionally does not implement

## Non-goals

Do not implement:

* real Mortal subprocess integration
* Mortal weight loading
* Mortal model download
* AGPL process isolation details beyond interface preparation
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

Do not rewrite M18, M19, or M20 unnecessarily.

Do not introduce external services.

Do not require network access.

## Compatibility Requirements

All existing tests must continue to pass.

M18 review behavior must remain stable.

M19 diff behavior must remain stable.

M20 golden QA must remain stable.

If public JSON shape changes are unavoidable, update docs and tests clearly.

Prefer additive compatibility over breaking changes.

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
