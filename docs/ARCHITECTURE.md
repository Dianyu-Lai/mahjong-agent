# Architecture

## Overview

This project is organized around a deterministic core pipeline:

```text
EventSource
  -> MjaiEvent
  -> TableState
  -> Validator
  -> RuleAnalyzer
  -> RealtimeAgent
  -> UI / Replay / Training
```

The core architecture should remain platform-independent.

Platform-specific logic belongs in adapters or sources, not in the state or rule modules.

## Main Layers

```text
protocol/
  mjai events and tile definitions

state/
  PlayerState, TableState, state transitions, validation

rules/
  shanten, ukeire, waits, agari, scoring, danger analysis

replay/
  JSONL loading, event replay, replay analysis

engines/
  external engines such as Mortal and mjai-reviewer

agent/
  realtime decision coordination

services/
  application-level orchestration and API-facing logic

api/
  local FastAPI HTTP and WebSocket transport boundary

sources/
  replay, manual input, live platform adapters

apps/
  debug web UI and future Tauri desktop app
```

## Current Directory Structure

```text
mahjong-agent/
├── AGENTS.md
├── docs/
│   ├── PROJECT_CONTEXT.md
│   ├── ARCHITECTURE.md
│   ├── CURRENT_TASK.md
│   └── tasks/
│       ├── M1_state_core.md
│       ├── M1_5_state_replay.md
│       ├── M2_rule_analysis.md
│       └── M2_5_rule_analysis_integration.md
│
└── packages/
    └── py-core/
        ├── pyproject.toml
        ├── README.md
        ├── examples/
        │   └── simple_round.jsonl
        ├── mahjong_agent/
        │   ├── protocol/
        │   │   ├── tiles.py
        │   │   └── mjai.py
        │   ├── state/
        │   │   ├── player_state.py
        │   │   ├── table_state.py
        │   │   └── validator.py
        │   ├── replay/
        │   │   └── runner.py
        │   └── rules/
        │       ├── shanten.py
        │       ├── ukeire.py
        │       └── analyzer.py
        └── tests/
```

## Data Flow

### Replay Flow

```text
mjai JSONL file
  -> load_mjai_jsonl()
  -> MjaiEvent
  -> TableState.update(event)
  -> validate_table_state(table)
  -> final TableState
```

### Rule Analysis Flow

```text
TableState
  -> player hand
  -> tiles_to_counts34()
  -> calculate_shanten()
  -> find_waits() or calculate_ukeire()
  -> RuleAnalysisResult
```

### Future Mortal Flow

```text
TableState / mjai event history
  -> mortal_protocol request builder
  -> MortalClient
  -> optional mjai_process bot subprocess
  -> mortal_protocol response parser
  -> normalized DecisionCandidate
  -> RealtimeAgent
```

M11 adds a Mortal protocol spike under `engines/`. The current adapter contract
is documented by code and fixtures, maps Mortal-like actions into
`EngineDecision`, and keeps protocol errors isolated behind the engine boundary.
Real Mortal execution is not production-enabled yet, and `MockDecisionEngine`
remains the default working engine.

M12 adds an optional Akagi-style mjai bot subprocess adapter under `engines/`.
The adapter sends mjai event-history batches to a configured local process over
stdin and reads one JSON reaction from stdout. It is a local engine boundary,
not live capture, not a platform adapter, and it does not vendor Akagi or Mortal
source code.

M13 centralizes runtime engine selection under `engines/config.py`. Supported
engine kinds are `none`, `mock`, `mjai-process`, and `mortal`. External
subprocess engines remain local/debug-only; FastAPI requires
`MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1` before accepting them.

M14 adds an optional session-scoped persistent lifecycle for `mjai-process`
style engines. One-shot remains the default. Persistent mode is selected with
`lifecycle="persistent"`, starts the local subprocess lazily on first
prediction, sends one mjai JSON array line per decision, reads one JSON reaction
line, and is closed on session reset/delete. This is still a debug engine
boundary, not production Mortal inference, live capture, scoring, or yaku
validation.

M15 adds structural guardrails around external engine decisions. `RealtimeAgent`
validates `EngineDecision` output before exposing a recommendation, reports
`engine_validation` diagnostics, and ignores invalid, unsupported, malformed,
or unavailable engine output while preserving rule analysis. The validation is
limited to lightweight checks such as actor shape, supported action type, tile
format, red-five-equivalent hand presence, and basic reach state. It is not full
legal action generation, scoring, yaku validation, or production Mortal
inference.

M16 adds a local smoke harness for user-provided Mortal/mjai-compatible
commands. The harness lives under `engines/mortal_smoke.py` and
`engines/mortal_smoke_cli.py`, builds engines through `engines/config.py`, runs
replay events through `MahjongSession` and `RealtimeAgent`, and summarizes M15
guardrail results. Normal tests use fake mjai bot fixtures; real Mortal smoke
testing is opt-in through `MAHJONG_AGENT_MORTAL_SMOKE_COMMAND`. The harness does
not download models, manage weights, vendor Mortal/Akagi code, perform live
capture, or provide production inference.

M17 adds optional local session recording under `recording/`. Recording is
disabled by default and is owned by the service/API layer, not `state` or
`rules`. When enabled, a session writes deterministic local artifacts:
`manifest.json`, `events.jsonl`, and `steps.jsonl`. The event JSONL remains
compatible with the replay loader; step JSONL captures serialized
`SessionStepResult`, readable view output, and engine guardrail diagnostics.
This is file-based debug/replay persistence only, not a database, cloud sync,
live capture adapter, scoring, yaku validation, or training system.

M18 adds a `review/` boundary for local recording summaries and replay
regression diagnostics. The review layer consumes `manifest.json`,
`events.jsonl`, and `steps.jsonl`, emits serializable structural reports, and
can replay `events.jsonl` through `MahjongSession` with no real Mortal
requirement. It reports counts, shanten/wait/ukeire progression, engine
guardrail status counts, and artifact/replay compatibility issues. It does not
judge gameplay quality, implement scoring or yaku validation, or generate
training questions.

M19 extends the same `review/` boundary with CLI-first baseline comparison.
Recording diff compares two M18 review reports, or two recording directories by
first generating review reports and regression checks. It only compares stable
summary fields such as event/step counts, actor, shanten/wait/ukeire summaries,
engine validation counts, structural issue counts, and regression pass/fail
status. It does not compare step logs byte-for-byte, expose arbitrary path diff
through the API, implement mistake detection, scoring, yaku validation, live
capture, platform adapters, or training generation.

M20 adds a golden recording QA harness under the review boundary. The harness
discovers curated mjai event fixtures, records them through `SessionManager`,
generates M18 review/regression outputs, and runs an M19 self-diff. Expected
snapshots compare normalized stable fields only. This is a local deterministic
offline regression suite, not live capture, platform integration, scoring,
yaku validation, polished UI, or training generation.

M21 stabilizes the engine adapter contract under `engines/`. Engine adapters
exchange `EngineRequest` and `EngineResult` objects with structured decisions,
ranked candidates, and diagnostics. The mock engine implements this contract
while preserving the existing guardrail-facing decision shape, and an
unavailable engine provides a deterministic missing-engine failure path. This
prepares future Mortal subprocess integration without adding real Mortal
execution, model downloads, scoring, yaku validation, live capture, or platform
adapters.

M22 adds a generic `MortalSubprocessEngine` prototype behind the M21 contract.
It is a JSONL stdin/stdout transport that sends one serialized `EngineRequest`
to a local process and reads one `EngineResult` response line. Timeout,
malformed output, early process exit, and missing executable cases are mapped
into engine diagnostics. This remains local/debug-only and does not vendor
Mortal, import Mortal code, download weights, normalize real Mortal output,
score hands, validate yaku, capture live games, or add platform adapters.

M23 adds a deterministic Mortal-like output normalization layer under
`engines/mortal_normalize.py`. The layer maps documented raw aliases such as
`action`, `best_action`, `candidates`, `actions`, `action_scores`, `score`,
`q`, `rank`, and `metadata` into the M21 `EngineResult`, `EngineDecision`, and
`EngineCandidate` structures. `MortalSubprocessEngine` can now consume full
`engine_result` responses, the existing simplified fixture response, or
documented Mortal-like raw JSON. Invalid or partially valid raw fields become
`EngineDiagnostics` with `warning` or `invalid_response` status instead of
crashing replay, review, regression, diff, or golden QA. This is not production
Mortal integration, weight management, scoring, yaku validation, live capture,
or platform adapter work.

M24 adds engine decision snapshot normalization under
`review/engine_snapshot.py`. It converts existing engine results, decisions,
candidates, diagnostics, and engine validation payloads into stable
JSON-compatible snapshots for regression fixtures. The snapshot layer preserves
semantic engine fields while normalizing score precision, candidate ordering,
metadata key order, warning/error ordering, path separators, process ids, and
timing noise. It does not change runtime engine behavior, call real Mortal, or
add scoring, yaku validation, live capture, platform adapters, UI, or training.

M25 adds a stable structured issue taxonomy under `review/issues.py`. It maps
review, regression, diff, golden QA, engine diagnostics, and engine snapshot QA
messages into deterministic issue records with severity, category, code,
message, details, source, and location fields. This is additive: existing
warning, validation, diagnostics, and report fields remain available. Future UI
or training extraction should depend on issue codes instead of natural-language
messages. M25 does not add gameplay review logic, scoring, yaku validation,
live capture, platform adapters, real Mortal integration, UI, or training
question generation.

M26 adds a local Mortal runtime preflight and smoke harness under
`engines/mortal_runtime.py`, exposed through the review CLI. It reads a local
JSON config for a user-provided Mortal-compatible JSONL wrapper, checks the
external-engine gate, executable, cwd, optional weights path, and timeout
values, then can send one `EngineRequest` through `MortalSubprocessEngine`.
Failures become structured JSON and review issues. This is setup validation
only: the project still does not download weights, load models, import or
vendor Mortal, capture live games, score hands, validate yaku, add platform
adapters, or ship production Mortal inference.

M27 extends that local runtime harness with redacted wrapper profiles, config
path fallback through `MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG`, optional redacted
report saving, and a skipped-by-default manual smoke hook. These features are
for local setup diagnostics and sharing sanitized reports only; they still do
not add production Mortal integration or model management.

M28 adds a review-side recording bridge for local Mortal-compatible runtimes.
It replays an mjai JSONL file through `MahjongSession`, records artifacts with
`SessionRecorder`, then generates review, regression, engine snapshot,
structured issue, and self-diff output. This validates that runtime engine
output can pass through the existing offline review pipeline, but it remains
local replay/debug tooling rather than live capture or production Mortal
integration.

M29 adds a stable decision point index under the review boundary. It extracts
per-step event, shanten, ukeire, waits, recommendation, engine status,
validation status, issue codes, and engine snapshot data from recordings or
saved M28 reports. This prepares a clean data model for UI and later training
plumbing, but it does not judge discard quality or detect mistakes.

M30 exposes that decision point index through the local session API and the
`apps/web-debug` panel. The API reads the active session recording directory
and returns the existing M29 index at
`GET /sessions/{session_id}/recording/decision-points`. The web-debug panel
shows compact summary counts and rows for local inspection. This is still debug
UI plumbing, not polished product UI, live capture, scoring, yaku validation,
or gameplay mistake detection.

M31 exposes the existing M26/M27 local Mortal-compatible runtime diagnostics
through debug-only API endpoints and the `apps/web-debug` panel. The API reads
a user-provided local config path and runs the same preflight and one-request
smoke harness as the review CLI:
`POST /runtime/mortal/preflight` and `POST /runtime/mortal/smoke`. It remains
setup/connectivity tooling only; it does not download or load weights inside
this project, import or vendor Mortal, manage a long-running UI lifecycle,
capture live games, score hands, validate yaku, or provide production
inference.

M32 documents and lightly hardens the Akagi-style mjai bot path as a practical
external AI smoke target. `mjai-process` already exchanges one mjai event
history JSON line with a subprocess and reads one reaction JSON line, which
matches Akagi v3 bot documentation. The smoke CLI and web-debug process engine
form now support a working directory so directory-based bots can resolve files
such as `mortal.pth` and `libriichi.pyd`. This remains subprocess-only local
debug integration and does not import Akagi or Mortal, vendor AGPL code, add
live capture, platform adapters, autoplay, scoring, yaku validation, or
gameplay mistake detection.

M33 adds a web-debug quick-fill path for Akagi's first-party example mjai bot.
The quick fill only prepares editable `mjai-process` session fields such as the
command, working directory, timeout, lifecycle, actor, replay path, and
recording toggle. It does not read the local filesystem from the browser and
does not add a new engine type. The backend still owns subprocess launch and
guardrail validation, and external process engines still require the local
debug gate.

M34 adds a dedicated Akagi Mortal4p start-game smoke fixture. The fixture begins
with `start_game` before round events so Akagi Mortal bots can initialize their
seat/model state before the project asks for recommendations. The local
`mortal.pth` bundled with the bot is treated as a smoke-grade offline model:
useful for subprocess validation, not a claim of strong play. Stronger model
paths such as Akagi online inference with a Discord API key, or a future local
lightweight 8B research path, remain outside the runtime implementation until
the deterministic mjai subprocess boundary is stable.

M35 adds a safety layer for future Akagi/Mortal online inference configuration.
Online settings live in an ignored local JSON file and are passed to the Akagi
bot through the existing `AKAGI_BOT_CONFIG` environment variable. The project
can validate and redact that settings file locally without calling the online
server. Web-debug only stores the settings path in the session engine env, not
the API key itself. Local lightweight 8B hosting remains a later research path,
separate from this deterministic subprocess boundary.

M36 reorganizes `apps/web-debug` into a local review workspace. The page now
separates connection/session setup, Akagi quick fills, replay controls, readable
table state, decision point inspection, runtime diagnostics, and raw JSON into
clearer functional areas. This is presentation-layer debug ergonomics only: it
does not change backend contracts, call online inference, add live capture,
score hands, validate yaku, judge discard quality, or become the production UI.

M37 adds a local live mjai source API at
`POST /sessions/{session_id}/live/events`. The endpoint accepts one or more
already-normalized mjai event objects, applies them to the existing
`MahjongSession`, and reuses the current WebSocket broadcast, recording, and
decision-point path. It is an ingress boundary for future external capture or
bridge processes; it does not implement Ichibangai, Mahjong Soul, Tenhou,
MITM, Chromium/CDP, packet decoding, platform adapters, autoplay, scoring,
yaku validation, or gameplay judgment.

### Future Realtime Flow

```text
platform adapter
  -> platform raw event
  -> mjai event
  -> TableState.update(event)
  -> RuleAnalyzer
  -> MortalClient
  -> RealtimeAgent
  -> UI
```

### Local API And WebSocket Flow

```text
HTTP session/replay mutation
  -> FastAPI
  -> MahjongSession
  -> SessionStepResult / snapshot
  -> HTTP JSON response
  -> WebSocket broadcast to session subscribers
```

The WebSocket layer is a local read-only subscription transport. It observes
session changes produced by existing HTTP APIs and does not replace mjai event
ingestion, live capture adapters, or platform-specific sources.

### Local Live Mjai Source Flow

```text
external local producer
  -> POST /sessions/{session_id}/live/events
  -> raw mjai event object(s)
  -> MahjongSession.apply_raw_event()
  -> existing WebSocket session_step broadcasts
  -> optional recording / decision point index
```

The live source API expects mjai events that have already been decoded from any
platform-specific transport. Platform capture and bridge code belong in future
`sources/` adapters and must target this boundary instead of entering state or
rules directly.

## Module Boundaries

### protocol

Responsible for:

* tile representation
* mjai tile string conversion
* mjai event parsing

Must not depend on:

* TableState
* Mortal
* UI
* platform adapters

### state

Responsible for:

* PlayerState
* TableState
* state transitions
* meld handling
* visible tile tracking
* validation

Must not depend on:

* UI
* Mortal
* FastAPI
* platform-specific logic

### rules

Responsible for:

* shanten
* ukeire
* waits
* later agari
* later scoring
* later danger analysis

Must not mutate TableState.

Rules should take structured inputs and return structured outputs.

### replay

Responsible for:

* loading mjai JSONL files
* applying events in order
* validating state after events
* later replay analysis

Replay should use the same TableState and RuleAnalyzer as realtime mode.

### engines

Responsible for:

* Mortal subprocess wrapper
* local Mortal-compatible runtime preflight and smoke checks
* redacted local Mortal-compatible wrapper profiles
* Mortal protocol request/response adapter
* deterministic Mortal-like raw output normalization
* mjai bot one-shot and persistent process lifecycle adapters
* runtime engine configuration
* mjai-reviewer wrapper
* external AI or review tools

External engines must be isolated behind clean interfaces.

### review

Responsible for:

* recording artifact summaries
* replay regression diagnostics
* recording diff and golden QA
* stable engine decision snapshots
* stable structured issue taxonomy
* local runtime recording review bridge
* decision point indexing

Review code must remain offline and structural. It must not become gameplay
mistake detection, scoring, yaku validation, live capture, or production Mortal
integration.

### agent

Responsible for:

* coordinating rule analysis and Mortal output
* deciding when to call Mortal
* merging recommendations
* generating structured explanations

The agent is not a LangChain LLM agent.

It is a deterministic decision coordinator.

### sources

Responsible for:

* replay input
* manual debug input
* future live platform adapters

Platform-specific code belongs here.

### api

Responsible for:

* local HTTP session and replay endpoints
* local WebSocket session subscription transport
* serialized API responses and pushed view-model messages

Must not contain platform-specific live capture logic.

## Core Design Rules

1. `TableState` must be driven by mjai events.
2. `TableState` must not know about UI.
3. `TableState` must not call Mortal.
4. `RuleAnalyzer` must not mutate the table.
5. Mortal must be an external engine.
6. Platform adapters must output mjai events.
7. The UI should consume serialized view models, not internal state objects directly.
8. Each stage must have tests.
9. Existing tests must not be broken by later stages.
10. Keep early implementation simple and readable.

## Future Target Architecture

```text
apps/desktop
  Tauri + React frontend

packages/py-core
  protocol
  state
  rules
  replay
  engines
  agent
  services
  sources

storage
  SQLite game logs
  replay records
  training questions
```

## Current Limitation

The current project is still in the local backend/debug stage.

Not yet implemented:

* production Mortal integration
* realtime platform adapter
* product UI
* Tauri desktop app
* scoring
* yaku validation
* danger tile analysis
* replay review
* training system
