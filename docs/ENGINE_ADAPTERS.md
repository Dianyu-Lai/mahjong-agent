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
unavailable
timeout
invalid_request
engine_error
unsupported
```

Mock engine output returns `ok` when candidates are available. Missing or
disabled external engines should return `unavailable`. Future subprocess
timeouts should map to `timeout`, and malformed responses should map to
`engine_error`.

## Adapters

`MockDecisionEngine` implements the adapter contract with deterministic output.
It ranks unique actor hand tile kinds in ascending kind order and returns
discard (`dahai`) candidates.

`UnavailableDecisionEngine` simulates a missing or disabled external engine. It
returns `EngineResult.ok=false`, `diagnostics.status=unavailable`, and no
decision.

## Serialization

Stable helpers are available:

* `engine_request_to_dict`
* `engine_result_to_dict`
* `engine_decision_to_dict`
* `engine_candidate_to_dict`
* `engine_diagnostics_to_dict`

These helpers avoid object memory addresses and keep JSON output deterministic.

## Current Limits

M21 does not implement full legal action generation, scoring, yaku validation,
real Mortal subprocess management, AGPL isolation details, live capture,
platform adapters, polished frontend UI, or training generation.
