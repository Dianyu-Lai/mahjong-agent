# Engine Adapter Contract

M21 defines the local engine adapter contract used by the mock engine,
unavailable engine, and future Mortal subprocess adapters.

This is interface preparation only. It does not run real Mortal, download
weights, add production inference, implement scoring, validate yaku, capture
live games, or add platform adapters.

## Contract Flow

```text
TableState / replay context
  -> EngineRequest
  -> EngineAdapter.analyze(...)
  -> EngineResult
  -> RealtimeAgent guardrails
  -> review / regression / golden QA
```

## Request

`EngineRequest` contains stable, serializable context:

* `request_id`
* `session_id`
* `actor`
* `event_index`
* `step_index`
* `table_state`
* `legal_actions`
* `context`

`table_state` is an engine-facing table projection. `legal_actions` is
currently a lightweight deterministic discard-action list derived from the
actor hand. It is not full legal action generation.

## Result

`EngineResult` wraps both success and failure:

* `ok`
* `request_id`
* `decision`
* `diagnostics`

Failure still returns diagnostics so replay, review, regression, and QA can
proceed without crashing.

## Decision

`EngineDecision` remains compatible with the earlier guardrail shape:

* `actor`
* `candidates`
* `raw`

M21 adds optional metadata: `request_id`, `engine_name`, `engine_version`,
`recommended_action`, `confidence`, and `diagnostics`.

`DecisionCandidate` remains the candidate shape consumed by existing
guardrails. M21 also adds `EngineCandidate` as a generic future-facing candidate
model with `action`, `rank`, `score`, `reason`, and metadata.

## Diagnostics

`EngineDiagnostics.status` is one of:

```text
ok
warning
unavailable
timeout
invalid_request
invalid_response
engine_error
unsupported
```

Mock engine output returns `ok` when candidates are available. Missing or
disabled external engines should return `unavailable`. Future subprocess
timeouts should map to `timeout`, and malformed responses should map to
`engine_error`. Mortal-like raw output normalization uses `warning` for
partially valid output and `invalid_response` when no usable decision can be
produced.

## Adapters

`MockDecisionEngine` implements the adapter contract with deterministic output.
It ranks unique actor hand tile kinds in ascending kind order and returns
discard (`dahai`) candidates.

`UnavailableDecisionEngine` simulates a missing or disabled external engine. It
returns `EngineResult.ok=false`, `diagnostics.status=unavailable`, and no
decision.

M22 adds `MortalSubprocessEngine`, a generic local JSONL subprocess adapter.
It serializes `EngineRequest` objects to stdin, reads one JSON response line
from stdout, and maps process failures into `EngineDiagnostics`. It is a
transport prototype for future Mortal-style processes, not real Mortal
production integration.

M23 adds `mortal_normalize.py`, a pure deterministic output mapping layer used
by `MortalSubprocessEngine` when a subprocess returns documented Mortal-like
raw aliases. It maps raw action and candidate aliases into `EngineResult`,
preserves normalized `EngineCandidate` entries in `EngineDecision.raw`, and
keeps malformed or partially usable payloads inside diagnostics. It does not
start subprocesses, import Mortal, download weights, or infer unsupported Mortal
formats.

M24 adds engine decision snapshot normalization under the `review/` boundary.
It converts `EngineResult`, `EngineDecision`, candidate, diagnostics, and
engine validation payloads into stable JSON-compatible dictionaries for
regression fixtures. Snapshot normalization rounds finite scores to 6 decimal
places, orders candidates deterministically, normalizes metadata and diagnostics
details, removes timing noise, and replaces process ids. It does not change the
runtime engine contract or production decision ordering.

M26 adds `mortal_runtime.py`, a local runtime harness for user-provided
Mortal-compatible subprocess wrappers. The harness loads a small JSON config,
preflights the external-engine gate, executable, cwd, optional weights path,
and timeout values, then can send one `EngineRequest` through
`MortalSubprocessEngine` for a smoke check. It reuses the M21-M23 contract and
does not add real Mortal production integration, model loading, model download,
or output formats beyond the documented adapter shapes.

M27 adds redacted wrapper profiles and report saving around the same runtime
harness. Profiles expose stable setup facts and contract names while hiding
local paths, env values, raw stderr/stdout, and model paths. They are meant for
manual setup diagnostics and do not change engine runtime behavior.

## Serialization

Stable helpers are available:

* `engine_request_to_dict`
* `engine_result_to_dict`
* `engine_decision_to_dict`
* `engine_candidate_to_dict`
* `engine_diagnostics_to_dict`

Review snapshot helpers are available separately:

* `normalize_engine_result_snapshot`
* `normalize_engine_decision_snapshot`
* `normalize_recording_engine_snapshots`

M25 adds structured issue helpers for diagnostics and review outputs:

* `engine_diagnostics_to_issue`
* `collect_engine_diagnostic_issues`
* `collect_recording_issues`
* `collect_report_issues`

These helpers avoid object memory addresses and keep JSON output deterministic.
M26 runtime preflight and smoke helpers return the same issue model for local
setup failures and subprocess diagnostics.

## Current Limits

M21-M27 do not implement full legal action generation, scoring, yaku
validation, real Mortal production inference, AGPL isolation details, live
capture, platform adapters, polished frontend UI, or training generation. M22
adds a generic process boundary, M23 adds documented raw output normalization,
M26 adds local setup validation, and M27 adds redacted local setup reports, but
the project still does not vendor
Mortal, import Mortal code, download weights, load weights, or provide
production Mortal integration.
