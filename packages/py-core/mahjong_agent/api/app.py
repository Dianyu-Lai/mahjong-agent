from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from mahjong_agent.api.schemas import (
    ApplyEventRequest,
    CreateSessionRequest,
    ResetSessionRequest,
)
from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.services.session_service import session_step_result_to_dict
from mahjong_agent.view.session_view import session_step_result_to_view


def create_app() -> FastAPI:
    app = FastAPI(title="mahjong-agent local API")
    app.add_middleware(
        CORSMiddleware,
        # Local dev origins for apps/web-debug.
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    manager = SessionManager()

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/sessions")
    def create_session(request: CreateSessionRequest) -> dict:
        try:
            session_id = manager.create_session(
                actor=request.actor,
                engine=request.engine,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "session_id": session_id,
            "actor": request.actor,
            "engine": request.engine,
        }

    @app.get("/sessions")
    def list_sessions() -> list[dict]:
        return manager.list_sessions()

    @app.get("/sessions/{session_id}")
    def get_session(session_id: str) -> dict:
        try:
            return manager.describe_session(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/sessions/{session_id}/events")
    def apply_event(session_id: str, request: ApplyEventRequest) -> dict:
        try:
            session = manager.get_session(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        try:
            result = session.apply_raw_event(request.event)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            **session_step_result_to_dict(result),
            "view": session_step_result_to_view(result, table=session.table),
        }

    @app.post("/sessions/{session_id}/reset")
    def reset_session(session_id: str, request: ResetSessionRequest) -> dict:
        _ = request
        try:
            return manager.reset_session(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.delete("/sessions/{session_id}")
    def delete_session(session_id: str) -> dict:
        deleted = manager.delete_session(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}")
        return {"deleted": True}

    return app


app = create_app()


def main() -> int:
    import uvicorn

    uvicorn.run("mahjong_agent.api.app:app", host="127.0.0.1", port=8000)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
