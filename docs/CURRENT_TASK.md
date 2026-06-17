# Current Task: M23 Real Mortal Output Mapping and Decision Normalization v0

## Current phase

The project currently has a stable offline chain:

```text
mjai events
  -> state / replay
  -> event source abstraction
  -> recording artifacts
  -> review report
  -> regression check
  -> review diff
  -> golden QA
  -> engine adapter contract
  -> mock / unavailable engine
  -> subprocess engine adapter prototype
```

M21 introduced the stable engine contract.

M22 introduced the Mortal subprocess adapter prototype.

M23 now adds the missing normalization layer between Mortal-like raw output and the internal engine decision schema.

## Task objective

Implement deterministic raw-output mapping:

```text
Mortal-like raw engine response
  -> EngineResult
  -> EngineDecision
  -> EngineCandidate
```

The output must remain compatible with:

* recording artifacts
* review report
* regression check
* review diff
* golden QA
* existing engine contract tests

## In scope

* Add a pure Mortal output normalization module.
* Support explicit raw response aliases.
* Normalize recommended action.
* Normalize candidate actions.
* Normalize numeric scores.
* Preserve stable metadata.
* Produce stable diagnostics for invalid or partially valid responses.
* Integrate the normalizer into `MortalSubprocessEngine`.
* Add deterministic subprocess fixture modes.
* Add unit and integration tests.
* Update engine and Mortal subprocess documentation.

## Out of scope

Do not implement:

* real Mortal production deployment
* Mortal model weight loading
* Mortal weight download
* direct Mortal Python import
* direct AGPL Mortal vendoring
* platform adapters
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* live capture
* scoring
* yaku validation
* frontend UI
* training question generation

## Expected files

Likely new files:

```text
packages/py-core/mahjong_agent/engines/mortal_normalize.py
packages/py-core/tests/test_mortal_normalize.py
packages/py-core/tests/test_mortal_subprocess_normalize.py
docs/MORTAL_OUTPUT_MAPPING.md
```

Likely modified files:

```text
packages/py-core/mahjong_agent/engines/mortal_subprocess.py
packages/py-core/tests/fixtures/engines/mock_mortal_process.py
docs/MORTAL_SUBPROCESS.md
docs/ENGINE_ADAPTERS.md
docs/ARCHITECTURE.md
packages/py-core/README.md
```

## Validation commands

Run from repository root:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
```

Expected QA result:

```json
{
  "ok": true,
  "passed_count": 3,
  "failed_count": 0
}
```

If the normal Windows managed shell hits the known WindowsApps Python login-session issue, rerun in elevated shell and record the elevated-shell result.
