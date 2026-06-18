# M30 Decision Points API and Web Debug Panel v0

## Current phase

The project now has a stable offline decision point index:

```text
recording / M28 report
  -> review steps
  -> engine snapshots
  -> structured issues
  -> decision_points[]
```

M30 exposes that index through the local API and adds a small web-debug panel
so decision points can be inspected before the project moves into fuller UI
design or real local Mortal model testing.

## Task objective

Make recorded decision points visible from a running local session:

```text
recorded session
  -> GET /sessions/{session_id}/recording/decision-points
  -> apps/web-debug decision point list
```

This is display and API plumbing only. It must not judge decision quality.

## In scope

* Add a session manager method that builds an M29 decision point index from the
  active session recording directory.
* Add a local API endpoint:

```bash
GET /sessions/{session_id}/recording/decision-points
```

* Preserve existing recording review/regression endpoints.
* Add focused backend API tests for:

```text
recording enabled -> decision point index returned
recording disabled -> clear 404
```

* Add a minimal `apps/web-debug` action to fetch decision points for the
  current session.
* Add a compact web-debug decision point panel with summary counts and a row
  list.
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
* polished product UI
* Tauri desktop packaging
* training question generation
* gameplay mistake detection
* discard quality judgment

## Expected modified files

```text
docs/CURRENT_TASK.md
packages/py-core/mahjong_agent/api/session_manager.py
packages/py-core/mahjong_agent/api/app.py
packages/py-core/tests/test_recording.py
apps/web-debug/src/api.ts
apps/web-debug/src/App.tsx
apps/web-debug/src/styles.css
docs/ARCHITECTURE.md
docs/DECISION_POINTS.md
docs/RECORDING_REVIEW.md
apps/web-debug/README.md
packages/py-core/README.md
```

## Validation commands

Run from repository root:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.review.review_cli qa-golden --pretty
python -m mahjong_agent.review.review_cli qa-engine-snapshots --pretty
```

Because frontend files are touched, also run:

```bash
cd apps/web-debug
npm install
npm run build
```

If the normal Windows managed shell hits the known WindowsApps Python
login-session issue, rerun in an elevated shell and record the result.
