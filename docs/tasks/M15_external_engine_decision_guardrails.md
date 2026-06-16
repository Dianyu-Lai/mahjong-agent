# M15: External Engine Decision Guardrails and Observability

## Background

The project has completed M14: Session-scoped Persistent mjai Process Lifecycle.

Current stable chain:

```text
MjaiEvent
  -> MahjongSession.apply_event(event)
  -> TableState.update(event)
  -> Validator
  -> RealtimeAgent
  -> DecisionEngine boundary
  -> SessionStepResult
  -> HTTP JSON response
  -> WebSocket pushed update
  -> ViewModel / web-debug
```

M14 added:

* `mjai-process` lifecycle config

  * `one-shot`
  * `persistent`
* persistent mjai subprocess adapter
* lazy process startup
* one JSON event batch line per decision
* one JSON reaction line per response
* stderr capture
* timeout/exit/broken-pipe/unavailable handling
* idempotent `close()`
* session reset/delete cleanup hooks
* API/CLI/web-debug lifecycle config
* fake persistent bot fixtures and tests

Current limitation:

* External engines can now run, but their returned decisions are still trusted too directly.
* Real Mortal or Mortal-like bots may return:

  * malformed actions
  * unsupported actions
  * illegal discards
  * actions for the wrong turn
  * `none`
  * timeout/unavailable errors
* The UI/debug output should make engine validity and fallback behavior visible.
* The project needs a clear safety contract before real Mortal smoke testing.

## Goal

Add guardrails and observability around external engine decisions.

The goal is to ensure that `RealtimeAgent` can safely consume decisions from any `DecisionEngine`, including external mjai/Mortal-like subprocess engines.

This milestone should add:

1. decision validation
2. unsupported/illegal action handling
3. safe fallback behavior
4. structured engine diagnostics
5. readable debug output for decision validity

This task does not implement real Mortal production inference.

This task does not implement scoring, yaku validation, live capture, or platform adapters.

## Design Principles

* `DecisionEngine` remains the abstraction boundary.
* `RealtimeAgent` remains the deterministic coordinator.
* External engine output must never mutate `TableState`.
* Invalid external decisions must not crash:

  * session runtime
  * HTTP API
  * WebSocket broadcast
  * web-debug
* Guardrails should be deterministic and testable.
* Keep validation lightweight and structural.
* Do not implement full scoring or yaku validation.
* Do not implement full legal action generation for all Japanese mahjong calls.
* Preserve existing tests.
* Do not modify completed task files.

## Required Work

### 1. Inspect current decision model

Review current engine and agent types:

```text
packages/py-core/mahjong_agent/engines/
packages/py-core/mahjong_agent/agent/
packages/py-core/mahjong_agent/services/
packages/py-core/mahjong_agent/view/
```

Identify current fields in:

* `DecisionCandidate`
* `EngineDecision`
* `AgentAnalysisResult`
* `SessionStepResult`
* engine serialization helpers
* view serializers

Prefer additive changes.

Do not break existing JSON shape unless absolutely necessary.

### 2. Add decision validation result model

Add a small model for validating engine decisions.

Suggested location:

```text
packages/py-core/mahjong_agent/engines/decision_guard.py
```

or another clean engine-boundary module.

Suggested concepts:

```python
DecisionValidationStatus
DecisionValidationIssue
DecisionValidationResult
```

Suggested statuses:

```text
valid
not_applicable
unsupported
illegal
engine_error
unavailable
```

A result should be serializable and include:

* `status`
* `is_usable`
* `issues`
* optional `selected_action`
* optional `fallback_reason`

Keep the structure simple.

### 3. Validate external engine decisions structurally

Implement lightweight validation for current supported action types.

At minimum support:

#### `none`

Valid when engine returns no recommendation.

Expected status:

```text
not_applicable
```

or equivalent.

#### discard / dahai action

Validate:

* actor is valid
* selected tile is present in actor hand
* red-five equivalence is handled consistently with existing tile logic
* if engine returns a candidate list, candidate tiles should also be checked if possible
* invalid tile format is rejected clearly

This does not need to check every possible mahjong rule.

#### reach / riichi-like action

Validate structurally only:

* actor is valid
* actor is not already declared reach if current state tracks it
* if the action includes a discard tile, the tile is present in hand
* do not implement point requirement or scoring requirement
* do not implement full yaku validation

#### unsupported action

For actions such as chi/pon/kan/agari/ryukyoku if not currently supported by engine decision output:

* mark as `unsupported`
* do not crash
* do not show as a normal recommendation
* include a readable diagnostic

### 4. Add fallback behavior in RealtimeAgent

Update `RealtimeAgent` so that engine decisions go through the guard before being exposed as the final recommendation.

Expected behavior:

* rule analysis always still runs
* if engine is missing, result remains rules-only
* if engine returns a valid usable decision, expose it normally
* if engine returns `none`, expose no engine recommendation but keep rule analysis
* if engine returns invalid/unsupported/unavailable decision:

  * do not crash
  * include structured validation info
  * include explanation that engine output was ignored or unavailable
  * preserve rule analysis output
  * keep deterministic behavior

Do not mutate `TableState`.

Do not attempt to auto-correct an illegal engine action unless there is an existing explicit candidate fallback.

### 5. Extend serialization

Update relevant serializers so responses include safe validation/diagnostic information.

Possible JSON shape:

```json
{
  "engine_decision": {
    "engine": "mjai-process",
    "recommendation": null,
    "validation": {
      "status": "illegal",
      "is_usable": false,
      "issues": [
        {
          "code": "tile_not_in_hand",
          "message": "Engine recommended discarding 5m, but actor 0 does not have 5m."
        }
      ]
    }
  }
}
```

Exact naming may follow existing code style.

Requirements:

* existing fields remain compatible
* new fields are additive
* raw JSON remains useful for debugging
* invalid decisions are visible in API responses and WebSocket messages

### 6. Update ViewModel layer

Update readable view output to expose minimal engine validity information.

Suggested visible fields:

* engine kind
* engine lifecycle if available
* engine status
* decision validation status
* warning text if engine decision was ignored
* recommendation if valid

Do not clutter the view.

Do not build polished UI.

### 7. Update web-debug

Update `apps/web-debug` to show engine decision guardrail info.

Minimum UI:

* show validation status
* show warning/issue message when invalid/unsupported/unavailable
* keep existing raw JSON
* keep existing readable output
* preserve engine kind/lifecycle selection
* preserve WebSocket update behavior

### 8. Add fake bot fixtures for invalid actions

Add fake mjai bot scripts under:

```text
packages/py-core/tests/fixtures/mjai_bots/
```

Suggested fixtures:

```text
illegal_discard_bot.py
unsupported_action_bot.py
invalid_tile_bot.py
reach_discard_bot.py
persistent_illegal_discard_bot.py
```

These should be tiny Python scripts used only by tests.

They must not require Mortal.

### 9. Add tests

Add tests covering:

1. valid discard decision remains usable
2. `none` decision does not crash and remains non-usable/not-applicable
3. illegal discard tile is rejected
4. red-five equivalence is respected
5. invalid tile format is rejected
6. unsupported action is rejected without crashing
7. reach-like action with discard tile is structurally validated
8. engine unavailable/error decision is represented safely
9. RealtimeAgent falls back to rule-only output when engine decision is invalid
10. API response includes validation info
11. WebSocket pushed message includes validation info
12. web-debug build still passes
13. one-shot mjai-process still works
14. persistent mjai-process still works
15. persistent invalid bot does not crash session
16. `MockDecisionEngine` behavior remains compatible
17. `MortalClient` default remains safe

Use fake bots and fixtures only.

No test should require real Mortal.

### 10. Documentation update

Update current docs only:

```text
docs/ARCHITECTURE.md
packages/py-core/README.md
apps/web-debug/README.md
```

Document:

* external engine decisions are validated before being exposed
* invalid/unsupported/unavailable engine outputs are ignored safely
* rule analysis remains available even when engine output is unusable
* validation is structural, not full scoring/yaku validation
* this is not production Mortal inference
* real Mortal binary/model is still user-provided and not required for tests

Do not modify completed task files.

## Non-goals

Do not implement:

* production Mortal model integration
* Mortal model download
* Mortal weight management
* full legal action generator
* scoring
* yaku validation
* agari validation
* full riichi point validation
* live capture
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* OCR
* Tauri
* polished UI
* authentication
* distributed runtime
* Redis/pubsub
* LangChain or any agent framework

## Acceptance Criteria

The task is complete when:

1. Existing tests still pass.
2. New decision guardrail tests pass.
3. `python -m pytest` passes.
4. Valid engine discard decisions remain usable.
5. Illegal discard decisions are rejected safely.
6. Unsupported actions are rejected safely.
7. Engine unavailable/error states are represented safely.
8. RealtimeAgent falls back to rule-only output when engine decision is unusable.
9. API responses include additive validation diagnostics.
10. WebSocket pushed messages include the same diagnostics.
11. web-debug shows validation status/warnings.
12. one-shot and persistent mjai-process modes remain compatible.
13. No real Mortal binary is required.
14. No guardrail logic leaks into platform adapters or sources.
15. Completed task files are not modified.

## Suggested Manual Verification

From `packages/py-core`:

```bash
python -m pytest
```

Existing smoke checks:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine none
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mjai-process --engine-command "python tests/fixtures/mjai_bots/discard_bot.py"
```

Invalid fake bot check:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl \
  --actor 0 \
  --engine mjai-process \
  --engine-command "python tests/fixtures/mjai_bots/illegal_discard_bot.py"
```

Persistent invalid fake bot check if fixture is added:

```bash
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl \
  --actor 0 \
  --engine mjai-process \
  --engine-command "python tests/fixtures/mjai_bots/persistent_illegal_discard_bot.py" \
  --engine-lifecycle persistent
```

Web debug:

```bash
cd apps/web-debug
npm install
npm run build
npm run dev
```

Then:

1. create a mock session
2. create a none-engine session
3. create an mjai-process session with a valid fake bot
4. create an mjai-process session with an invalid fake bot when external engine env guard is enabled
5. confirm readable output shows validation status
6. confirm raw JSON includes validation details
7. confirm WebSocket updates carry the same validation details

## Implementation Notes

Preferred structure:

```text
engines/decision_guard.py
  -> validate EngineDecision against TableState/actor
  -> return DecisionValidationResult

agent/realtime_agent.py
  -> calls decision guard before exposing engine output
  -> keeps rule analysis regardless of engine validity

view/
  -> adds readable validation summary

api/websocket
  -> no special decision logic
  -> only serializes existing SessionStepResult/ViewModel
```

Avoid this:

```text
state/rules
  -> knows external engine details
```

Avoid this:

```text
web-debug
  -> implements decision validation itself
```

Avoid this:

```text
decision guard
  -> tries to implement full Japanese mahjong rules/scoring
```

Keep this task focused on structural safety and observability.
