# M23: Real Mortal Output Mapping and Decision Normalization v0

## Goal

Implement a deterministic adapter-side normalization layer that maps Mortal-like raw engine outputs into the stable M21 engine contract:

```text
raw Mortal / Mortal-like response
  -> EngineResult
  -> EngineDecision
  -> EngineCandidate
  -> review / regression / diff / golden QA compatible artifacts
```

M23 builds on M21 and M22. M22 already provides safe subprocess transport. M23 must focus only on raw response parsing and decision normalization.

## Non-goals

Do not implement:

* real Mortal production integration
* Mortal weight loading
* Mortal weight downloading
* direct Mortal import or vendoring
* platform adapters
* Mahjong Soul / Tenhou capture
* browser capture
* scoring
* yaku validation
* frontend work
* training question generation

## Scope

### 1. Add Mortal raw output normalization module

Add a pure, deterministic module, for example:

```text
packages/py-core/mahjong_agent/engines/mortal_normalize.py
```

It should define a stable parser / normalizer for Mortal-like raw output.

Suggested public API:

```python
normalize_mortal_response(
    raw: Mapping[str, Any],
    request: EngineRequest,
    *,
    engine_name: str = "mortal_subprocess",
) -> EngineResult
```

Optional helper APIs:

```python
parse_mortal_candidates(...)
parse_mortal_action(...)
normalize_mortal_score(...)
normalize_mortal_metadata(...)
```

The module must not start subprocesses and must not depend on Mortal code.

### 2. Supported raw response shapes

Support deterministic Mortal-like fixture formats such as:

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

Also support common alias fields:

```text
action / recommended_action / best_action / decision
candidates / actions / action_scores
score / value / q / logit / prob
rank / index
metadata / meta / info
```

Keep the schema explicit and documented. Do not try to support every possible unknown Mortal output format.

### 3. Candidate normalization

Map every valid raw candidate to `EngineCandidate`.

For each candidate:

* normalize action string
* preserve rank when provided
* otherwise assign rank by list order
* normalize finite numeric score
* preserve metadata where available
* reject or warn on malformed candidate entries

Handle:

* missing action
* non-string action
* unsupported action type
* non-finite score: `NaN`, `inf`, `-inf`
* non-numeric score
* duplicate actions
* empty candidates

Diagnostics should explain what happened without crashing.

### 4. Recommended action normalization

The resulting `EngineResult.decision.recommended_action` should be selected as follows:

1. explicit top-level action field if valid
2. first valid candidate action
3. `None` if no valid action exists

The normalized `EngineDecision` should include:

* `request_id`
* `engine_name`
* `recommended_action`
* `diagnostics`
* backward-compatible fields already supported by M21

### 5. Diagnostics

Map parse and normalization issues into `EngineDiagnostics`.

Expected statuses:

```text
ok
warning
invalid_response
```

Use `ok` for clean valid output.

Use `warning` when a result can still be produced but some raw fields or candidates were ignored.

Use `invalid_response` when no usable decision can be produced.

Diagnostics should be stable and deterministic.

### 6. Integrate with subprocess adapter

Update `MortalSubprocessEngine` so that it can consume Mortal-like raw responses in addition to the M22 response formats:

* full `engine_result`
* simplified fixture response
* Mortal-like raw response normalized through the new module

Do not rewrite the subprocess transport layer.

Do not change external gating behavior:

```bash
MAHJONG_AGENT_ALLOW_EXTERNAL_ENGINE=1
```

### 7. Add deterministic fixtures

Extend or add subprocess fixture modes in:

```text
packages/py-core/tests/fixtures/engines/mock_mortal_process.py
```

Suggested modes:

```text
mortal_raw_ok
mortal_raw_aliases
mortal_raw_candidates_only
mortal_raw_missing_action
mortal_raw_bad_candidate
mortal_raw_nonfinite_score
mortal_raw_empty
```

Fixtures must be deterministic and offline.

### 8. Tests

Add tests, for example:

```text
packages/py-core/tests/test_mortal_normalize.py
packages/py-core/tests/test_mortal_subprocess_normalize.py
```

Cover:

* top-level action normalization
* candidate list normalization
* alias field parsing
* candidates-only response
* missing top-level action fallback
* invalid action field
* malformed candidate ignored with warning
* empty / unusable response becomes invalid_response
* non-finite score handling
* duplicate candidate action handling
* rank stability
* metadata preservation
* request_id propagation
* engine_name propagation
* subprocess fixture integration
* review / regression compatibility
* golden QA compatibility

### 9. Documentation

Add or update:

```text
docs/MORTAL_OUTPUT_MAPPING.md
docs/MORTAL_SUBPROCESS.md
docs/ENGINE_ADAPTERS.md
docs/ARCHITECTURE.md
packages/py-core/README.md
```

Document:

* boundary between raw Mortal output and internal engine contract
* supported raw response shapes
* unsupported / intentionally ignored fields
* diagnostic behavior
* why this layer remains deterministic and offline
* why this is not production Mortal integration

## Acceptance criteria

From repository root:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
```

Expected:

```text
all tests pass
qa-golden ok: true
passed_count: 3
failed_count: 0
```

If Windows managed shell hits the known WindowsApps Python login-session issue, rerun in elevated shell and record the result.
