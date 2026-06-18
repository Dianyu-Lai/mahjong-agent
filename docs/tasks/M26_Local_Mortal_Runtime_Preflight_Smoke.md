# M26 Local Mortal Runtime Preflight and Smoke v0

## Current phase

The project now has a stable offline backend chain:

```text
mjai events
  -> state / replay
  -> recording artifacts
  -> review / regression / diff / golden QA
  -> engine adapter contract
  -> Mortal subprocess JSONL transport
  -> Mortal-like raw output normalization
  -> stable engine snapshots
  -> structured review issues
```

M26 adds a local runtime harness for a user-provided Mortal-compatible wrapper.

## Task objective

Add a deterministic configuration, preflight, and smoke-test layer for a local
subprocess engine that speaks the M21/M22 JSONL contract or the M23
Mortal-like raw response shape.

This is a local harness only. It must not download weights, load weights inside
this project, vendor Mortal, import Mortal, or claim production Mortal
integration.

## In scope

* Add a JSON config shape for a local Mortal-compatible subprocess wrapper.
* Add config loading and stable summaries.
* Add preflight checks for the external-engine gate, executable, cwd, optional
  weights path, and timeout values.
* Add a one-request smoke test that sends an `EngineRequest` through
  `MortalSubprocessEngine`.
* Map failures to structured review issues where useful.
* Add CLI commands for preflight and smoke.
* Add deterministic tests using local mock subprocess fixtures.
* Add documentation and an example config.

## Out of scope

Do not implement:

* real Mortal production integration
* Mortal weight downloading
* Mortal weight loading inside this project
* direct Mortal import
* AGPL Mortal vendoring
* platform adapters
* Mahjong Soul adapter
* Tenhou adapter
* browser capture
* live capture
* scoring
* yaku validation
* frontend UI
* training question generation

## Expected new files

```text
packages/py-core/mahjong_agent/engines/mortal_runtime.py
packages/py-core/tests/test_mortal_runtime.py
packages/py-core/tests/test_mortal_runtime_cli.py
configs/mortal.local.example.json
docs/MORTAL_RUNTIME.md
```

## Expected modified files

```text
docs/CURRENT_TASK.md
packages/py-core/mahjong_agent/engines/__init__.py
packages/py-core/mahjong_agent/review/review_cli.py
packages/py-core/mahjong_agent/review/issues.py
docs/ARCHITECTURE.md
docs/ENGINE_ADAPTERS.md
docs/MORTAL_SUBPROCESS.md
docs/REVIEW_ISSUES.md
packages/py-core/README.md
```

## CLI targets

```bash
python -m mahjong_agent.review.review_cli mortal-preflight --config configs/mortal.local.json --pretty
python -m mahjong_agent.review.review_cli mortal-smoke --config configs/mortal.local.json --pretty
```

Both commands should emit deterministic JSON and should not crash on malformed
config or failed subprocess startup.

## Validation commands

Run from repository root:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
```

If the normal Windows managed shell hits the known WindowsApps Python
login-session issue, rerun in an elevated shell and record the result.
