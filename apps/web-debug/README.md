# Web Debug Panel

This is a local development debug panel for manually exercising the FastAPI
session runtime. It is not the final product UI.

## Start backend

From the repository root:

```bash
cd packages/py-core
python -m mahjong_agent.api.app
```

## Start frontend

From the repository root:

```bash
cd apps/web-debug
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:5173
```

The page can create an in-memory API session, send mjai event JSON, and render
the latest `SessionStepResult` JSON response.

It also shows a small readable view model panel for round info, hands, dora,
discards, shanten, waits, ukeire, recommendation, and explanation. The raw JSON
output remains available for debugging.
