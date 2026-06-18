# M27 Local Mortal Wrapper Profile and Manual Smoke v0

## Current phase

The project now has:

```text
M21 EngineRequest / EngineResult contract
  -> M22 MortalSubprocessEngine JSONL transport
  -> M23 Mortal-like raw output normalization
  -> M24 stable engine snapshots
  -> M25 structured review issues
  -> M26 local runtime preflight and one-request smoke
```

M27 makes the local Mortal-compatible wrapper setup safer to use manually by
adding redacted profiles, report saving, and an opt-in real smoke path.

## Task objective

Add CLI-first tooling around M26 so a user can inspect and smoke-test a local
Mortal-compatible wrapper config without leaking local paths, model names, env
values, stderr, or other machine-specific details into reports.

This is still not production Mortal integration.

## In scope

* Add a redacted runtime profile for a local wrapper config.
* Add config-path fallback through `MAHJONG_AGENT_MORTAL_RUNTIME_CONFIG`.
* Add redacted output support for runtime preflight and smoke reports.
* Add optional report saving with deterministic JSON.
* Add CLI command:

```bash
python -m mahjong_agent.review.review_cli mortal-profile --config configs/mortal.local.json --pretty
```

* Extend existing M26 CLI commands with optional:

```bash
--redact
--output <report.json>
```

* Add deterministic tests with fixture subprocesses.
* Add an optional manual smoke test hook that skips unless the env config is
  present.
* Update documentation.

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
* automatic wrapper generation

## Expected new files

```text
packages/py-core/tests/test_mortal_runtime_profile.py
docs/MORTAL_WRAPPER_PROFILE.md
```

## Expected modified files

```text
docs/CURRENT_TASK.md
packages/py-core/mahjong_agent/engines/mortal_runtime.py
packages/py-core/mahjong_agent/review/review_cli.py
packages/py-core/pyproject.toml
docs/ARCHITECTURE.md
docs/ENGINE_ADAPTERS.md
docs/MORTAL_RUNTIME.md
docs/MORTAL_SUBPROCESS.md
packages/py-core/README.md
```

## Redaction rules

Runtime profile and redacted reports must not expose full local paths, usernames,
env values, raw stderr/stdout, or model file paths.

They may preserve stable non-sensitive facts such as:

* whether a path is configured
* path suffix
* command argument count
* env key names
* timeout values
* engine name/version
* response contract names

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
