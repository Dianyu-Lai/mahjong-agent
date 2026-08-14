# mahjong-agent core

Python core for tracking mjai events into deterministic table state.

## Set up a development environment

From this directory, create a local virtualenv and install the package with
test dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

On Linux/macOS, activate with `source .venv/bin/activate` instead.

Add `screen` (Pillow) or `training` (numpy + PyTorch) extras when working on
those areas:

```powershell
pip install -e ".[dev,screen,training]"
```

`training` requires PyTorch, which is large; install it only when needed.

## Run tests

From this directory, with the virtualenv active:

```bash
python -m pytest
```

The full suite runs without the optional `screen` and `training` extras; the
torch-dependent training tests are skipped when PyTorch is absent.

## Train the small discard policy

PyTorch is optional. Follow `../../docs/TRAINING_BASELINE.md`, then build the
committed smoke dataset:

```bash
python -m mahjong_agent.training.dataset examples/training_smoke.mjai.jsonl --output artifacts/training/t1-smoke/examples.jsonl
python -m mahjong_agent.training.train --dataset artifacts/training/t1-smoke/examples.jsonl --output-dir artifacts/training/t1-smoke/run --channels 8 --blocks 1 --epochs 1 --batch-size 2 --gradient-accumulation-steps 1 --device cpu
python -m mahjong_agent.training.predict --checkpoint artifacts/training/t1-smoke/run/model.pth --example artifacts/training/t1-smoke/examples.jsonl --line 1 --device cpu
```

Before importing a permitted human/expert corpus, create a generic source
manifest. Every input must be one complete mjai game per JSONL file:

```bash
python -m mahjong_agent.training.source_manifest \
  artifacts/training/t3-human/raw \
  --output artifacts/training/t3-human/raw/source.manifest.json \
  --source "replace-with-source-name" \
  --revision "replace-with-immutable-snapshot" \
  --selection "replace-with-selection limits" \
  --rights permitted \
  --rights-basis "replace-with-permission basis" \
  --intended-use research_training_and_evaluation
```

The corpus builder accepts this manifest through
`configs/training-corpus-human.example.json` and independently verifies the
rights declaration, file set, hashes, event/round counts, and game boundaries.
No human/expert data is bundled with the repository.

## Run the replay example

From this directory:

```bash
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
```

## Run replay analysis

From this directory:

```bash
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
```

## Run replay analysis with an engine

From this directory:

```bash
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

## Run replay analysis with the realtime agent

From this directory:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
```

## Run the session service CLI

From this directory:

```bash
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

## Run a replay through EventSource

From this directory:

```bash
python -m mahjong_agent.sources.source_cli examples/simple_round.jsonl --actor 0 --engine mock
```

## Run the local FastAPI backend

From this directory:

```bash
python -m mahjong_agent.api.app
```

Then check the local health endpoint:

```bash
curl http://127.0.0.1:8000/health
```

## Screen recognizer prototype

Install the optional Pillow dependency and use a calibrated config/template
directory:

```bash
pip install -e ".[screen]"
python -m mahjong_agent.sources.screen_recognizer_cli --image screenshot.png --config examples/screen_recognizer_config.example.json
```

Template filenames use mjai tile labels such as `1m.png`, `5pr.png`, or
`E.png`. The reserved `empty.png` label represents an unoccupied draw slot and
is omitted from the recognized hand.

Continuous `--watch` mode emits observations only. It intentionally cannot be
combined with `--post-live-url`, because frame-to-frame hand changes are not
yet authoritative mjai draw/discard/call events. One-shot posting also refuses
results below `min_confidence`.

For a passive in-game smoke test, add `--analyze-hand`. High-confidence
closed-hand observations include shanten/waits/ukeire or ranked discard
shapes. Analysis is blocked if any configured hand slot is below
`min_confidence`, and all effective-tile counts are explicitly based on the own
hand only (no opponent discards are recognized yet):

```bash
python -m mahjong_agent.sources.screen_recognizer_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --window-title "麻雀一番街" --watch --analyze-hand --human \
  --top-discard-options 3 \
  --failure-capture-dir artifacts/screen-capture/failures
```

`--human` prints and immediately flushes one concise line per stable hand.
Choose `--compact` instead for bounded JSON, or omit both for the full payload.
Optional `--failure-capture-dir` stores one frame per newly emitted recognition
failure for later targeted calibration. Watch and one-shot capture images are
closed after use so long runs do not retain every Pillow image.

`--fixed-melds auto` is the default and infers 0-4 fixed melds from stable
concealed counts (13/14, 10/11, 7/8, 4/5, or 1/2). Explicit values 0-4 remain
available as overrides. This removes the analysis-side restart after a call,
but the included geometry is only verified for a closed hand; called-hand
layouts may need separate calibration. This mode never clicks the game and
still cannot post watch frames to the live API.

Before editing region coordinates, capture the exact current client geometry:

```bash
python -m mahjong_agent.sources.screen_recognizer_cli \
  --window-title "SakuraCat" --capture-out artifacts/screen-capture/current.png
```

`--capture-out` does not require a recognizer config and reports the captured
pixel dimensions.

For a known missing position variant, use `--region-indices` to avoid rewriting
unrelated slots. Labels map one-to-one to the listed zero-based indices:

```bash
python -m mahjong_agent.sources.screen_template_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --source-image artifacts/screen-capture/calibration.png \
  --labels 5p,N --region-indices 3,11 --slot-variants
```

Add `--variant-tag 20260715-game-check` when a known tile/slot needs another
background or client-date variant. The tagged file remains slot-aware and does
not replace the canonical template or an older variant.

Batch-check a calibrated image directory without reloading templates per file:

```bash
python -m mahjong_agent.sources.screen_recognizer_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --image-dir artifacts/screen-capture/replay_steps_20260625 \
  --require-all-gates
```

Add `--require-all-ready` when every input must also contain a stable concealed
hand. This separates raw confidence from observation usability; empty
non-table regions can match `empty` templates confidently but are not ready
for analysis.

Use `--template-audit` with the same config to list present and missing
canonical tile faces. This is separate from directory pass rate because many
slot variants may still cover only a small subset of the 37 visible faces.

For a labeled, versioned calibration run, use a
`screen_calibration_manifest_v1`. This measures both gate success and actual
per-slot agreement, writes a replayable observation recording, and binds the
manifest, config, templates, screenshots, and outputs by SHA-256:

```bash
python -m mahjong_agent.sources.screen_recognizer_cli \
  --calibration-manifest examples/screen_calibration_manifest.riichi-city-replay-20260625.json \
  --calibration-report artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.report.json \
  --calibration-recording artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.observations.jsonl
```

Rerun recognition and deterministic analysis from the frozen evidence:

```bash
python -m mahjong_agent.sources.screen_recognizer_cli \
  --verify-calibration-report artifacts/screen-calibration/m60-3-riichi-city-replay-20260625.report.json
```

The included real-client manifest references ignored local screenshots and
templates. It remains inspectable and reproducible in this workspace, but is
not a portable image fixture.

Calibration manifests may declare acceptance requirements for all gates,
exact truth, and ready analysis. A hash-valid report is still written for a
failure, but the CLI returns exit code 1 so automation cannot publish a
13/14 match as success.

For the installed 2586x1530 Riichi City client, the repository includes exact
hand-slot coordinates recovered from the existing replay artifacts. Populate
its local template directory from a visible known hand (labels must be the
actual left-to-right tiles; use `empty` for an unoccupied draw slot):

```bash
python -m mahjong_agent.sources.screen_template_cli \
  --config examples/screen_recognizer_config.riichi-city-2586x1530.json \
  --window-title "麻雀一番街" \
  --labels 1m,2m,3m,4m,5m,6m,7m,8m,9m,E,S,W,N,empty \
  --slot-variants --overwrite
```

Repeat calibration with different known hands to cover more tile faces. The
example labels are not inferred from the screen and must be replaced with what
is visibly present. Slot calibration also writes one canonical `tile.png`
fallback per distinct label; `tile__slotN.png` variants are only compared at
their matching position to keep live matching fast as coverage grows.

Extract provisional four-seat river/meld evidence from a saved 2586x1530
Riichi City frame without inferring events:

```bash
python -m mahjong_agent.sources.screen_table_layout_cli \
  --config examples/screen_table_layout.riichi-city-2586x1530.v0.json \
  --image artifacts/screen-capture/m60-5-late-rivers-riichi-melds-20260801-03.png \
  --output-dir artifacts/screen-table-evidence/m60-5-rows0-1
```

The report binds every orientation-normalized crop to the source image and
layout by SHA-256. The current v0 layout covers rows 0-1 of all four rivers
with six perspective-calibrated slots per row, plus two visibly confirmed meld
zones. Slot crops and their hashes are included in the report. This is
evidence extraction, not tile/event recognition. River row 2, riichi
orientation, and top/left meld zones still require separate real frames.

Audit the visually transcribed truth for the accepted frame:

```bash
python -m mahjong_agent.sources.screen_river_truth_cli \
  --manifest examples/screen_river_truth.riichi-city-20260801-03.json
```

The manifest uses `empty` for unoccupied slots and `occluded` when a visible
tile cannot be read safely. Occluded slots are excluded from recognition-ready
counts rather than guessed.

The replay analysis flow is:

```text
mjai JSONL
  -> TableState
  -> Validator
  -> RuleAnalyzer
  -> shanten / waits / ukeire
```

The replay engine analysis flow adds the external engine boundary:

```text
TableState
  -> RuleAnalyzer
  -> MockDecisionEngine / MortalClient boundary
  -> structured decision output
```

The realtime agent coordinates rule analysis and a decision engine:

```text
TableState
  -> RuleAnalyzer
  -> DecisionEngine
  -> decision guardrails
  -> RealtimeAgent
  -> structured agent output
```

The session service is the event-driven runtime core:

```text
MjaiEvent
  -> MahjongSession
  -> TableState
  -> Validator
  -> RealtimeAgent
  -> SessionStepResult
```

The local backend exposes that runtime over HTTP:

```text
HTTP event
  -> FastAPI
  -> MahjongSession
  -> RealtimeAgent
  -> JSON result
```

It also exposes a local WebSocket subscription endpoint for pushed session
updates:

```text
GET /sessions/{session_id}/ws
```

HTTP remains the canonical write path. The WebSocket endpoint is read-only for
session subscribers and broadcasts structured messages with `type`,
`session_id`, `sequence`, and `data` after successful HTTP event, reset, delete,
and replay playback mutations. This is a local realtime transport layer only,
not a live-capture or platform adapter.

The minimal web debug panel in `../../apps/web-debug` can be used to manually
create sessions and send mjai event JSON to this local backend. It is a
development aid only, not the final UI.

The same local backend also exposes setup diagnostics for a user-provided
Mortal-compatible runtime config:

```text
POST /runtime/mortal/preflight
POST /runtime/mortal/smoke
```

These endpoints reuse the `engines/mortal_runtime.py` harness and return the
same structured JSON as the review CLI. They are local diagnostics only, not
production Mortal inference.

The `view/` package converts `TableState` and `SessionStepResult` objects into
UI-friendly JSON view models. API event responses keep the raw structured
fields and add a `view` field for readable debug displays. The web debug panel
shows both the readable view and the raw JSON.

The `sources/` package defines the first synchronous `EventSource` abstraction.
`ManualEventSource` accepts already parsed mjai events or raw dicts, and
`ReplayEventSource` streams events from an mjai JSONL file. `source_cli.py`
runs a replay source through `MahjongSession` and emits raw result fields plus
the readable view model.

The local FastAPI backend also supports local replay playback per in-memory
session:

```text
POST /sessions/{session_id}/replay/load
POST /sessions/{session_id}/replay/next
POST /sessions/{session_id}/replay/reset
```

These endpoints load a local JSONL path, step one event at a time through the
session runtime, and reset the replay cursor plus session state. They are local
development helpers only; there is no file upload or database storage.

Sessions can also be observed over the local WebSocket endpoint. On connection,
the server sends a `session_snapshot` message. Later HTTP writes broadcast
messages such as `session_step`, `session_reset`, `session_deleted`,
`replay_loaded`, and `replay_reset` to subscribers for the same session.

## Rule analysis features

The first rule-analysis layer supports:

* normal hand shanten
* chiitoitsu shanten
* kokushi shanten
* combined best shanten result
* tenpai wait detection
* ukeire calculation
* one-player `RuleAnalyzer` over `TableState`
* fixed chi / pon / kan support in standard shanten, waits, and ukeire
* draw-phase discard shape candidates with post-discard waits / ukeire

For a 13-tile effective hand, `RuleAnalyzer` returns waits or ukeire. For a
14-tile effective hand after a draw, it returns `discard_options` instead of
adding an invalid fifteenth tile. Options are ordered by shape only: lower
resulting shanten, then more effective tiles, then deterministic tile order.
Mortal/Akagi remains the decision engine for strategy beyond this rule metric.

## Engine boundary

The `engines/` package defines common decision engine structures:

* `DecisionCandidate`
* `EngineDecision`
* `DecisionEngine`

`MockDecisionEngine` returns deterministic discard candidates from the current
hand and is intended for tests and replay plumbing.

`engines/config.py` centralizes runtime engine selection. Supported engine
kinds are `none`, `mock`, `mjai-process`, and `mortal`. `mock` remains the safe
default for API sessions and debug CLIs; `none` disables engine decisions.

`MortalClient` remains behind the same `DecisionEngine` boundary. The M11
protocol spike adds `mortal_protocol.py`, which defines the current assumed
adapter contract, builds a request from `TableState` plus optional mjai event
history, parses Mortal-like response payloads, maps actions into
`EngineDecision`, and reports invalid protocol data through
`MortalProtocolError`. Fixture examples live under
`tests/fixtures/mortal/`.

M12 adds `mjai_process.py`, an optional Akagi-style mjai bot subprocess adapter.
It sends a newline-terminated JSON array of mjai events to a configured bot
process, reads one newline-terminated JSON reaction from stdout, keeps stderr as
diagnostics, and maps the reaction into `EngineDecision`.

M14 adds an explicit process lifecycle mode:

* `one-shot` starts a subprocess for each decision and remains the default.
* `persistent` keeps one local subprocess alive per session, sends one mjai
  event-history batch per decision, and closes the process on session
  reset/delete.

CLI tools accept `--engine-lifecycle one-shot|persistent`. API session creation
accepts `"lifecycle": "one-shot"` or `"persistent"` in process-style engine
config. Persistent mode is still local/debug-only and remains behind the same
`DecisionEngine` boundary.

Real Mortal execution is still user-configured and not production-enabled.
`MockDecisionEngine` remains the default working engine. The subprocess adapter
does not vendor Akagi or Mortal code and does not introduce live capture,
platform adapters, scoring, or yaku validation.

External subprocess engines are local/debug-only. CLI entry points can run them
when the user passes an explicit `--engine-command`. FastAPI session creation
rejects `mjai-process` and `mortal` unless the backend process is started with:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.api.app
```

Real Mortal binaries, wrappers, and model files remain user-provided and are
not required by tests.

External engine decisions are validated before they are exposed as
recommendations. `RealtimeAgent` adds `engine_validation` diagnostics to agent
results and only sets `recommended_action` when the selected engine action is
structurally usable. Invalid discards, invalid tile strings, unsupported action
types, malformed protocol output, unavailable subprocesses, and timeouts are
ignored safely so rule analysis remains available in session, API, WebSocket,
and debug output.

These guardrails are intentionally lightweight. They check structural details
such as actor consistency, supported action type, tile format, hand presence
with red-five equivalence, and basic reach state. They do not implement full
legal action generation, scoring, yaku validation, agari validation, live
capture, or production Mortal inference.

## Real Mortal smoke harness

M16 adds a local smoke harness for user-provided Mortal/mjai-compatible
commands. It reuses the existing engine config, mjai subprocess adapter,
`MahjongSession`, `RealtimeAgent`, and M15 guardrails. It prints a JSON summary
with event counts, prediction counts, usable/invalid/unsupported/unavailable
decision counts, latest validation status, latest diagnostic, process status,
and bounded stderr when available.

Fake one-shot smoke:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle one-shot \
  --timeout 1.0
```

Akagi-style mjai bot smoke with an explicit working directory:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python E:/mjai-bots/mortal/bot.py" \
  --cwd E:/mjai-bots/mortal \
  --engine-kind mjai-process \
  --lifecycle one-shot \
  --timeout 10.0
```

Use this path for `shinkuan/Akagi-MjaiBot-Mortal` style bot folders. The
working directory is important because the bot may resolve adjacent files such
as `mortal.pth`, `libriichi.pyd`, `settings.toml`, and `pyproject.toml`. See
`../../docs/AKAGI_MJAI_BOT.md`.

Fake persistent smoke:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "python tests/fixtures/mjai_bots/persistent_discard_bot.py" \
  --engine-kind mjai-process \
  --lifecycle persistent \
  --timeout 1.0
```

Real Mortal or wrapper smoke uses the same CLI with a user-provided command:

```bash
python -m mahjong_agent.engines.mortal_smoke_cli \
  --replay examples/simple_round.jsonl \
  --actor 0 \
  --command "<USER_PROVIDED_MORTAL_OR_WRAPPER_COMMAND>" \
  --engine-kind mortal \
  --lifecycle persistent \
  --timeout 3.0
```

The optional real smoke test is skipped unless
`MAHJONG_AGENT_MORTAL_SMOKE_COMMAND` is set. Related optional variables are
`MAHJONG_AGENT_MORTAL_SMOKE_LIFECYCLE`,
`MAHJONG_AGENT_MORTAL_SMOKE_TIMEOUT`, and
`MAHJONG_AGENT_MORTAL_SMOKE_REPLAY`.

This harness does not download models, manage weights, vendor Mortal or Akagi
code, implement live capture, implement platform adapters, or provide a
production UI. Normal tests use fake bots only.

## Session recording

M17 adds optional local recording artifacts for debug sessions and replay
review groundwork. Recording is disabled by default. When enabled, a session
writes:

```text
recordings/
  <recording_id>/
    manifest.json
    events.jsonl
    steps.jsonl
```

`events.jsonl` contains raw mjai event objects and can be replayed with existing
replay tools. `steps.jsonl` contains one structured record per applied event:
the event, serialized `SessionStepResult`, readable view output, and
`engine_validation` diagnostics when present. `manifest.json` contains safe
metadata such as recording id, session id, actor, engine kind, timestamps, and
event/step counts.

API session creation can enable recording:

```json
{
  "actor": 0,
  "engine": {"kind": "mock"},
  "recording": {"enabled": true, "directory": "recordings"}
}
```

Recording API endpoints:

```text
GET  /sessions/{session_id}/recording
GET  /sessions/{session_id}/recording/events
GET  /sessions/{session_id}/recording/steps
GET  /sessions/{session_id}/recording/review
GET  /sessions/{session_id}/recording/regression
GET  /sessions/{session_id}/recording/decision-points
POST /sessions/{session_id}/recording/finalize
```

Artifact CLI:

```bash
python -m mahjong_agent.recording.recording_cli inspect recordings/<recording_id>
python -m mahjong_agent.recording.recording_cli export-events recordings/<recording_id>
python -m mahjong_agent.recording.recording_cli export-steps recordings/<recording_id>
```

Recording review CLI:

```bash
python -m mahjong_agent.review.review_cli summarize recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli regression recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli report recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli diff recordings/<baseline_id> recordings/<candidate_id> --pretty
python -m mahjong_agent.review.review_cli diff-reports baseline-report.json candidate-report.json --pretty
python -m mahjong_agent.review.review_cli engine-snapshot recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
python -m mahjong_agent.review.review_cli issues recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli issues-report report.json --pretty
python -m mahjong_agent.review.review_cli mortal-preflight --config ../../configs/mortal.local.json --pretty
python -m mahjong_agent.review.review_cli mortal-smoke --config ../../configs/mortal.local.json --pretty
python -m mahjong_agent.review.review_cli mortal-profile --config ../../configs/mortal.local.json --pretty
python -m mahjong_agent.review.review_cli mortal-recording-review --config ../../configs/mortal.local.json --replay examples/simple_round.jsonl --recording-root ../../recordings --pretty
python -m mahjong_agent.review.review_cli decision-points recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli decision-points-report report.json --pretty
python -m mahjong_agent.review.review_cli qa-golden --pretty
```

Replay exported events:

```bash
python -m mahjong_agent.replay.agent_analyze recordings/<recording_id>/events.jsonl --actor 0 --engine mock
```

Recording is local and file-based. It does not implement a database, cloud
sync, live capture, platform adapters, scoring, yaku validation, training
question generation, or production storage management.

The `review/` package reads existing recording artifacts and produces
structural summaries plus replay regression diagnostics. Review reports include
event/step counts, shanten/wait/ukeire progression when recorded, engine
guardrail status counts, and artifact issues such as malformed JSONL or
manifest count mismatches. Session-scoped local API endpoints are available at:

```text
GET /sessions/{session_id}/recording/review
GET /sessions/{session_id}/recording/regression
```

This review layer is not mistake detection, discard quality judgment, scoring,
yaku validation, live capture, or training question generation.

Review diff is CLI-first in M19. It compares stable summary fields from two
recording reviews and classifies changes as `breaking`, `warning`, or `info`.
Breaking changes include event/step count changes, actor changes, increased
structural issues, increased invalid/unavailable/error engine output, and
regression pass changing to fail. Warning changes cover shanten, waits, ukeire,
recommendation, and other analysis-summary changes. Info changes cover
non-critical metadata or improved diagnostic counts. The diff intentionally does
not compare `steps.jsonl` byte-for-byte or expose arbitrary path comparison via
the API.

M20 adds a golden recording QA harness:

```bash
python -m mahjong_agent.review.review_cli qa-golden --pretty
python -m mahjong_agent.review.review_cli qa-golden --fixtures tests/fixtures/golden_recordings --pretty
```

The harness discovers curated mjai fixture cases, records them through the
session manager, generates review/regression reports, and verifies an M19
self-diff. Optional expected snapshots compare stable normalized fields only,
ignoring generated ids, timestamps, paths, temporary directories, and full step
log bytes.

## Engine adapter contract

M21 defines a stable engine adapter contract for mock engines and future Mortal
subprocess integration:

```text
TableState / replay context
  -> EngineRequest
  -> EngineAdapter
  -> EngineResult
  -> RealtimeAgent guardrails
```

The contract includes `EngineRequest`, `EngineResult`, `EngineDecision`,
`EngineCandidate`, and `EngineDiagnostics`. Supported diagnostics statuses are
`ok`, `warning`, `unavailable`, `timeout`, `invalid_request`,
`invalid_response`, `engine_error`, and `unsupported`.

`MockDecisionEngine` implements the contract deterministically. It ranks unique
actor hand tile kinds and returns discard candidates. `UnavailableDecisionEngine`
simulates a missing external engine and returns unavailable diagnostics without
crashing replay, review, regression, or QA.

This is not real Mortal production integration. It does not download weights,
manage models, implement scoring or yaku validation, capture live games, or add
platform adapters. See `../../docs/ENGINE_ADAPTERS.md` for the contract details.

M22 adds a generic subprocess adapter prototype:

```json
{
  "kind": "mortal_subprocess",
  "command": ["python", "tests/fixtures/engines/mock_mortal_process.py", "--mode", "ok"],
  "timeout_s": 1.0
}
```

The adapter sends one `EngineRequest` JSONL line to stdin and reads one
`EngineResult` JSONL line from stdout. Missing binaries, timeouts, malformed
JSON, early process exits, and broken pipes are returned as structured
diagnostics instead of normal replay crashes. The test fixture is deterministic
and local-only. See `../../docs/MORTAL_SUBPROCESS.md`.

M23 adds deterministic Mortal-like raw output normalization:

```text
raw action / candidates aliases
  -> mortal_normalize.py
  -> EngineResult / EngineDecision / EngineCandidate
```

The supported raw aliases include `action`, `recommended_action`,
`best_action`, `decision`, `candidates`, `actions`, `action_scores`, `score`,
`value`, `q`, `logit`, `prob`, `rank`, `index`, `metadata`, `meta`, and
`info`. Partially valid raw output returns `warning` diagnostics; unusable raw
output returns `invalid_response`. This remains deterministic adapter-side
mapping only, not real Mortal production integration, model weight management,
scoring, yaku validation, live capture, or platform adapter work. See
`../../docs/MORTAL_OUTPUT_MAPPING.md`.

M24 adds stable engine decision snapshots:

```text
EngineResult / EngineDecision
  -> review.engine_snapshot
  -> stable JSON regression fixture
```

The snapshot layer preserves semantic decision fields and normalizes
non-semantic noise such as score precision, candidate ordering, metadata order,
diagnostic detail order, path separators, pids, and timing fields. It is used
by `engine-snapshot` and `qa-engine-snapshots`, and it does not mutate runtime
engine output. See `../../docs/ENGINE_SNAPSHOTS.md`.

M25 adds stable structured review issues:

```text
review / regression / diff / engine diagnostics
  -> review.issues
  -> severity / category / code / details / source / location
```

The old warning, validation, diagnostics, and report fields remain available.
New issue helpers and CLI commands expose stable machine-readable codes such as
`engine.invalid_response`, `recording.manifest_count_mismatch`, and
`snapshot.changed`. See `../../docs/REVIEW_ISSUES.md`.

M26 adds a local Mortal-compatible runtime harness:

```text
local JSON config
  -> preflight checks
  -> MortalSubprocessEngine
  -> one EngineRequest smoke
  -> structured JSON + ReviewIssue output
```

Use `../../configs/mortal.local.example.json` as a template, then run:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-preflight --config ../../configs/mortal.local.json --pretty
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-smoke --config ../../configs/mortal.local.json --pretty
```

M27 adds redacted profiles and report saving:

```bash
python -m mahjong_agent.review.review_cli mortal-profile --config ../../configs/mortal.local.json --pretty
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-smoke --config ../../configs/mortal.local.json --redact --output ../../reports/mortal-smoke.json --pretty
```

`MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG` can be used instead of repeating
`--config`. Redacted reports avoid full local paths, env values, stdout/stderr,
and model paths. See `../../docs/MORTAL_WRAPPER_PROFILE.md`.

The configured wrapper must speak the M22 JSONL protocol or emit a documented
M23 Mortal-like raw response. The harness does not download weights, load
models inside this project, import Mortal, vendor Mortal, add platform
adapters, score hands, validate yaku, or provide production inference. See
`../../docs/MORTAL_RUNTIME.md`.

M28 adds a local runtime recording review bridge:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-recording-review --config ../../configs/mortal.local.json --replay examples/simple_round.jsonl --recording-root ../../recordings --pretty
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1 python -m mahjong_agent.review.review_cli mortal-recording-review --config ../../configs/mortal.local.json --replay examples/simple_round.jsonl --recording-root ../../recordings --redact --output ../../reports/mortal-recording-review.json --pretty
```

This command creates normal recording artifacts, then emits review,
regression, engine snapshot, structured issue, and self-diff output. It remains
local replay/debug tooling only. See `../../docs/MORTAL_RUNTIME_RECORDING_REVIEW.md`.

M29 adds stable decision point indexes:

```bash
python -m mahjong_agent.review.review_cli decision-points ../../recordings/<recording_id> --pretty
python -m mahjong_agent.review.review_cli decision-points-report ../../reports/mortal-recording-review.json --pretty
```

The index exposes per-step engine availability, validation status,
recommendation summaries, issue codes, shanten/waits/ukeire, and engine
snapshot data for UI and future training plumbing. It does not score moves or
detect mistakes. See `../../docs/DECISION_POINTS.md`.

M42 upgrades the decision point index to `decision_point_index_v1`. Draw-phase
points additionally expose a bounded list of shape-only discard summaries and
the total candidate count. Recording review reports include the latest bounded
summary, and review diff reports candidate-summary changes as warnings.

M43 adds `recommendation_shape_match` to review steps and decision points.
Discard recommendations are matched by normalized exact tile first, then by
34-kind for red-five equivalence. Reports count exact, kind, unmatched,
unavailable, and non-discard statuses; review diff treats summary changes as
warnings. This is a debugging cross-reference, not discard-quality judgment.

M44 upgrades the index to `decision_point_index_v2`. Draw/call decision points
can link to a subsequent same-actor `dahai` inside a strict action window and
expose `actual_action`, `actual_shape_match`, and `engine_actual_match`.
Recording review retains compact normalized discard actions, and review diff
treats actual-action summary changes as warnings. Links describe what happened;
they do not label it good or bad.

M30 exposes the same decision point index for active recorded API sessions:

```text
GET /sessions/{session_id}/recording/decision-points
```

The `../../apps/web-debug` panel can fetch this endpoint and show compact local
decision point rows. This is debug UI plumbing only, not polished product UI or
gameplay quality judgment.

M31 exposes local Mortal-compatible runtime diagnostics through the debug API
and web panel:

```text
POST /runtime/mortal/preflight
POST /runtime/mortal/smoke
```

The request body is `{"config_path": "../../configs/mortal.local.json"}`.
Config read/parse problems return HTTP 400; harness failures return structured
JSON with `ok: false` and review issues. The backend still requires
`MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1` to launch external subprocess engines.
This remains setup/connectivity tooling only and does not download weights,
load models inside this project, import or vendor Mortal, manage a long-running
UI engine lifecycle, capture live games, score hands, validate yaku, or provide
production inference. See `../../docs/MORTAL_RUNTIME.md`.

## RealtimeAgent

`RealtimeAgent` is a deterministic backend coordinator. It is not a LangChain
agent and does not call any LLM. It runs `RuleAnalyzer`, optionally runs a
`DecisionEngine`, validates the engine output structurally, selects the
top-ranked usable engine candidate as the recommended action, and returns
structured output with a short deterministic explanation.

## Session service

`MahjongSession` owns a `TableState`, applies incoming `MjaiEvent` objects,
keeps event history, validates state after each event, and runs `RealtimeAgent`
when the configured actor's hand is available. It is the reusable runtime core
that future realtime transports, desktop UI, and replay tools can share.
Session reset/delete calls the optional engine `close()` hook so persistent
debug subprocesses are shut down before a clean lifecycle starts again.

## FastAPI backend

The `api/` package provides a local development backend around
`MahjongSession`. Sessions are stored in memory, can use the mock decision
engine or no engine, and expose event application through JSON HTTP routes.
This is a backend boundary for future UI work, not a frontend implementation.

## Supported mjai events

`TableState.update(event)` currently handles:

* `start_kyoku`
* `tsumo`
* `dahai`
* `chi`
* `pon`
* `daiminkan`
* `ankan`
* `kakan`
* `reach`
* `reach_accepted`
* `dora`

Other parsed mjai events are ignored for now and should not crash state updates.

## Current limitations

This package tracks core state and performs basic shape analysis only. It does
not implement UI, Tauri, real Mortal protocol integration, real model weights,
yaku validation, full scoring, danger analysis, live capture, authentication,
database-backed sessions, file upload, or platform-specific adapters.

Standard-hand shanten, waits, and ukeire account for fixed chi, pon, daiminkan,
ankan, and kakan melds. The rule layer still evaluates tile shape only: it does
not validate yaku, calculate scoring, or prove that every reported completed
shape is legally winnable.
