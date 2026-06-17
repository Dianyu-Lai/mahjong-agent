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

These helpers avoid object memory addresses and keep JSON output deterministic.

## Current Limits

M21 does not implement full legal action generation, scoring, yaku validation,
real Mortal production inference, AGPL isolation details, live capture,
platform adapters, polished frontend UI, or training generation. M22 adds a
generic process boundary. M23 adds documented raw output normalization, but
still does not vendor Mortal, import Mortal code, download weights, or provide
production Mortal integration.
