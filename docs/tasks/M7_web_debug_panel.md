# Current Task: M7 Web Debug Panel

We have completed:

## M1: Initial State Core

* Tile representation
* mjai tile parsing
* red five support
* 34-kind normalization
* MjaiEvent parsing
* PlayerState
* TableState
* TableState.update(event)

## M1.5: State Core Enhancement

* state validator
* chi / pon / kan support
* robust tile removal with red-five equivalence
* mjai JSONL replay runner
* example replay file
* validation after each event

## M2: Rule Analysis Layer v1

* normal hand shanten
* chiitoitsu shanten
* kokushi shanten
* combined shanten result
* wait detection
* ukeire calculation
* RuleAnalyzer.analyze_player(table, actor)

## M2.5: Rule Analysis Integration

* tile kind display helpers
* rule_analysis_to_dict()
* replay analysis runner
* structured per-event replay analysis output

## M3: Mortal Engine Boundary

* engines package
* DecisionCandidate
* EngineDecision
* DecisionEngine protocol
* serialization helpers
* MockDecisionEngine
* MortalClient skeleton
* replay engine analysis with mock engine

## M4: RealtimeAgent Decision Coordinator

* agent package
* AgentAnalysisResult
* RealtimeAgent
* deterministic build_explanation()
* agent_analysis_to_dict()
* replay agent analysis

## M5: Session Service and Event-driven Runtime

* services package
* MahjongSession
* SessionStepResult
* session_step_result_to_dict()
* run_session_events()
* session_cli.py
* replay.agent_analyze uses session service

## M6: FastAPI Local Backend Boundary

* FastAPI app
* in-memory SessionManager
* session create/list/get/apply_event/reset/delete
* `/health`
* API TestClient tests
* `python -m mahjong_agent.api.app` starts local server at `127.0.0.1:8000`

Current verification:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

Expected current result:

```text
139 passed
all replay/session/api tests work
```

# Goal of This Task

Implement the first minimal Web debug panel.

This is not the final product UI.

The goal is only to create a simple local development frontend that can talk to the FastAPI backend and verify the session runtime manually.

Target flow:

```text
Browser
  -> create session
  -> send mjai event JSON
  -> FastAPI
  -> MahjongSession
  -> SessionStepResult JSON
  -> render result in browser
```

Do not implement Tauri.
Do not implement live capture.
Do not implement real Mortal protocol.
Do not implement LangChain.
Do not implement scoring.
Do not implement yaku validation.
Do not implement polished product UI.

# Required Work

## 1. Create Web App Directory

Create:

```text
apps/web-debug/
├── package.json
├── index.html
├── src/
│   ├── main.tsx
│   ├── App.tsx
│   ├── api.ts
│   └── styles.css
└── README.md
```

Use:

* React
* TypeScript
* Vite

Keep the app minimal and dependency-light.

## 2. Implement API Client

In `src/api.ts`, implement simple functions:

```ts
export type CreateSessionResponse = {
  session_id: string
  actor: number
  engine: string
}

export async function healthCheck(baseUrl: string): Promise<any> {}

export async function createSession(
  baseUrl: string,
  actor: number,
  engine: "mock" | "none",
): Promise<CreateSessionResponse> {}

export async function listSessions(baseUrl: string): Promise<any> {}

export async function getSession(baseUrl: string, sessionId: string): Promise<any> {}

export async function applyEvent(
  baseUrl: string,
  sessionId: string,
  event: unknown,
): Promise<any> {}

export async function resetSession(baseUrl: string, sessionId: string): Promise<any> {}

export async function deleteSession(baseUrl: string, sessionId: string): Promise<any> {}
```

Use native `fetch`.

No complex state library.

## 3. Implement Debug UI

In `App.tsx`, create a simple page with:

1. Backend base URL input

   * default: `http://127.0.0.1:8000`

2. Health check button

3. Create session controls:

   * actor input, default `0`
   * engine select: `mock` / `none`
   * create session button

4. Current session display:

   * session id
   * actor
   * engine

5. Event JSON textarea

Default textarea content should be a valid `start_kyoku` event, for example:

```json
{
  "type": "start_kyoku",
  "bakaze": "E",
  "kyoku": 1,
  "honba": 0,
  "kyotaku": 0,
  "oya": 0,
  "scores": [25000, 25000, 25000, 25000],
  "tehais": [
    ["1m", "2m", "3m", "4p", "5p", "6p", "7s", "8s", "9s", "E", "E", "P", "P"],
    [],
    [],
    []
  ],
  "dora_marker": "4m"
}
```

6. Apply event button

7. Quick event buttons:

   * `tsumo 5m`
   * `dahai 1m`
   * `reach actor 0`
   * `reach_accepted actor 0`
   * `dora 9p`

8. Output panel:

   * show latest JSON response formatted with `JSON.stringify(result, null, 2)`

9. Error panel:

   * show errors if JSON parsing or request fails

Keep the layout simple.

## 4. Add CORS Support to FastAPI Backend

The Web debug panel runs on a different local port from the API.

Update:

```text
packages/py-core/mahjong_agent/api/app.py
```

Add CORS middleware for local development.

Allowed origins should include:

```text
http://127.0.0.1:5173
http://localhost:5173
```

Keep it local-only.

Add a short comment that this is for local dev.

## 5. Add API CORS Test

Update or add tests in:

```text
packages/py-core/tests/test_api.py
```

Test that an OPTIONS preflight or a request with local origin does not fail.

Keep the test simple.

## 6. Add README for Web Debug

Create:

```text
apps/web-debug/README.md
```

Include:

1. Start backend:

```bash
cd packages/py-core
python -m mahjong_agent.api.app
```

2. Start frontend:

```bash
cd apps/web-debug
npm install
npm run dev
```

3. Open:

```text
http://127.0.0.1:5173
```

4. Explain that this is only a debug panel, not final UI.

## 7. Update Root or py-core README

Update relevant README files to mention the web debug panel.

If there is no root README yet, do not over-engineer it. A short note in `apps/web-debug/README.md` and `packages/py-core/README.md` is enough.

## 8. Keep Tests Passing

Backend tests must pass.

Run:

```bash
cd packages/py-core
python -m pytest
```

Optional manual frontend check:

```bash
cd apps/web-debug
npm install
npm run dev
```

Do not require a complex frontend test suite in this stage.

# Expected Final Check

Run:

```bash
cd packages/py-core
python -m pytest
python -m mahjong_agent.replay.runner examples/simple_round.jsonl
python -m mahjong_agent.replay.analyze examples/simple_round.jsonl --actor 0
python -m mahjong_agent.replay.engine_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.replay.agent_analyze examples/simple_round.jsonl --actor 0 --engine mock
python -m mahjong_agent.services.session_cli examples/simple_round.jsonl --actor 0 --engine mock
```

If Node is available, also run:

```bash
cd apps/web-debug
npm install
npm run build
```

# Important Constraints

* Keep web UI simple.
* Do not build final product UI.
* Do not implement Tauri.
* Do not implement live capture.
* Do not implement real Mortal protocol.
* Do not implement LangChain.
* Do not implement scoring.
* Do not implement yaku validation.
* Do not add heavy frontend dependencies.
* Preserve all existing Python tests.
* Do not modify completed task files.
* Keep web debug code under `apps/web-debug/`.

# Success Criteria

This task is successful when:

```text
FastAPI backend
  -> web debug panel
  -> create session
  -> apply mjai event
  -> show SessionStepResult JSON
```

works locally, and all Python tests pass.
