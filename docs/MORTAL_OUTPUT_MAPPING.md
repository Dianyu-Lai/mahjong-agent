# Mortal Output Mapping

M23 adds a deterministic normalization layer for Mortal-like raw output.
It lives in:

```text
packages/py-core/mahjong_agent/engines/mortal_normalize.py
```

This layer does not run Mortal, import Mortal code, vendor Mortal source,
download weights, score hands, validate yaku, or capture live games. It only
maps a local subprocess JSON object into the stable M21 engine contract.

## Flow

```text
raw Mortal-like response
  -> normalize_mortal_response(...)
  -> EngineResult
  -> EngineDecision
  -> DecisionCandidate / EngineCandidate
  -> RealtimeAgent guardrails
```

`DecisionCandidate` remains the guardrail-facing shape. Normalized
`EngineCandidate` values are preserved in `EngineDecision.raw["engine_candidates"]`
for structured review and debugging.

## Supported Aliases

The supported schema is explicit and intentionally small:

```text
recommended action: action / recommended_action / best_action / decision
candidate list:     candidates / actions / action_scores
score:              score / value / q / logit / prob
rank:               rank / index
metadata:           metadata / meta / info
```

Example:

```json
{
  "type": "mortal",
  "action": "5m",
  "score": 0.42,
  "candidates": [
    {"action": "5m", "score": 0.42},
    {"action": "2p", "score": 0.31}
  ],
  "metadata": {
    "model": "fixture-mortal"
  }
}
```

The same response can use aliases such as `best_action`, `actions`, `q`,
`index`, and `info`.

## Action Mapping

Recommended action selection is deterministic:

1. Use the first valid top-level action alias.
2. Otherwise use the first valid ranked candidate.
3. Otherwise return `EngineResult.ok=false` with `invalid_response`.

String tile actions such as `"5m"` become discard actions:

```json
{"type": "dahai", "actor": 0, "pai": "5m"}
```

`discard` is normalized to `dahai`, and `riichi` is normalized to `reach`.
Unsupported action types, missing discard tiles, invalid tiles, and non-object
candidate entries are ignored with diagnostics.

## Candidate Mapping

Each valid raw candidate is mapped to `EngineCandidate` with:

* normalized `action`
* finite numeric `score`, when available
* provided `rank` / `index`, otherwise deterministic list order
* metadata from `metadata` / `meta` / `info`

Duplicate candidate actions are ignored after their first occurrence. The
top-level action keeps recommendation priority even when candidates have a
higher raw score.

## Diagnostics

The normalizer uses these statuses:

```text
ok
warning
invalid_response
```

`ok` means a clean response produced a usable decision.

`warning` means a decision was produced, but one or more fields or candidates
were ignored. Examples include malformed candidates, duplicate actions,
non-numeric scores, and `NaN` / `inf` / `-inf` scores.

`invalid_response` means no usable decision could be produced. This is returned
for empty responses, missing actions with no usable candidates, and responses
whose candidate list is fully malformed.

These diagnostics are data, not exceptions, so replay, recording review,
regression checks, diff, and golden QA can continue.

## Snapshot Stability

M24 adds engine decision snapshots for outputs produced by this normalizer.
The snapshot layer preserves normalized actions, candidate scores/ranks,
metadata, diagnostics status, and engine validation while ignoring non-semantic
noise such as raw JSON field order, timing, process ids, warning list order,
and platform path separators.

Finite candidate scores are rounded to 6 decimal places in snapshots. Runtime
`EngineResult` objects are not mutated.

## Subprocess Integration

`MortalSubprocessEngine` still owns only JSONL transport. It now accepts three
response families:

```text
type=engine_result       -> existing M21 EngineResult parser
ok/recommended_action    -> existing M22 simplified fixture parser
Mortal-like raw aliases   -> M23 normalizer
```

This is still local/debug-only. API use of external subprocess engines remains
gated by `MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1`.
