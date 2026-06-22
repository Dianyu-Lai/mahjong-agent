from __future__ import annotations

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from mahjong_agent.api.schemas import (
    ApplyEventRequest,
    CreateSessionRequest,
    LiveEventsRequest,
    MortalRuntimeConfigPathRequest,
    ReplayLoadRequest,
    ResetSessionRequest,
)
from mahjong_agent.api.session_manager import SessionManager
from mahjong_agent.api.ws import WebSocketManager
from mahjong_agent.engines.mortal_runtime import (
    load_mortal_runtime_config,
    run_mortal_runtime_preflight,
    run_mortal_runtime_smoke,
)
from mahjong_agent.review.models import ReviewError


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
    ws_manager = WebSocketManager()

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/runtime/mortal/preflight")
    def mortal_runtime_preflight(request: MortalRuntimeConfigPathRequest) -> dict:
        try:
            config = load_mortal_runtime_config(request.config_path)
            return run_mortal_runtime_preflight(config).to_dict()
        except ReviewError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/runtime/mortal/smoke")
    def mortal_runtime_smoke(request: MortalRuntimeConfigPathRequest) -> dict:
        try:
            config = load_mortal_runtime_config(request.config_path)
            return run_mortal_runtime_smoke(config).to_dict()
        except ReviewError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/sessions")
    def create_session(request: CreateSessionRequest) -> dict:
        try:
            session_id = manager.create_session(
                actor=request.actor,
                engine=request.engine_config(),
                recording=request.recording_config(),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        session_data = manager.describe_session(session_id)
        return {
            "session_id": session_id,
            "actor": request.actor,
            "engine": session_data["engine"],
            "engine_info": session_data["engine_info"],
            "recording": session_data["recording"],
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
    async def apply_event(session_id: str, request: ApplyEventRequest) -> dict:
        try:
            response = manager.apply_raw_event(session_id, request.event)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await ws_manager.broadcast_update(session_id, "session_step", response)
        return response

    @app.post("/sessions/{session_id}/live/events")
    async def apply_live_events(session_id: str, request: LiveEventsRequest) -> dict:
        events = request.event_list()
        if not events:
            raise HTTPException(status_code=400, detail="No live mjai events provided.")

        results = []
        for event in events:
            try:
                response = manager.apply_raw_event(session_id, event)
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            await ws_manager.broadcast_update(session_id, "session_step", response)
            results.append(response)

        return {
            "source": "live",
            "event_count": len(results),
            "results": results,
            "last_result": results[-1],
        }

    @app.get("/sessions/{session_id}/recording")
    def get_recording(session_id: str) -> dict:
        try:
            return manager.recording_info(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/sessions/{session_id}/recording/events")
    def get_recording_events(session_id: str) -> PlainTextResponse:
        try:
            return PlainTextResponse(
                manager.recording_events_text(session_id),
                media_type="application/x-ndjson",
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/sessions/{session_id}/recording/steps")
    def get_recording_steps(session_id: str) -> PlainTextResponse:
        try:
            return PlainTextResponse(
                manager.recording_steps_text(session_id),
                media_type="application/x-ndjson",
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/sessions/{session_id}/recording/review")
    def get_recording_review(session_id: str) -> dict:
        try:
            return manager.recording_review(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/sessions/{session_id}/recording/regression")
    def get_recording_regression(session_id: str) -> dict:
        try:
            return manager.recording_regression(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/sessions/{session_id}/recording/decision-points")
    def get_recording_decision_points(session_id: str) -> dict:
        try:
            return manager.recording_decision_points(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/sessions/{session_id}/recording/finalize")
    def finalize_recording(session_id: str) -> dict:
        try:
            return manager.finalize_recording(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/sessions/{session_id}/reset")
    async def reset_session(session_id: str, request: ResetSessionRequest) -> dict:
        _ = request
        try:
            response = manager.reset_session(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        await ws_manager.broadcast_update(session_id, "session_reset", response)
        return response

    @app.post("/sessions/{session_id}/replay/load")
    async def load_replay(session_id: str, request: ReplayLoadRequest) -> dict:
        try:
            response = manager.load_replay(session_id, request.path)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except OSError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        await ws_manager.broadcast_update(session_id, "replay_loaded", response)
        return response

    @app.post("/sessions/{session_id}/replay/next")
    async def next_replay_event(session_id: str) -> dict:
        try:
            response = manager.apply_next_replay_event(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        message_type = "session_step" if "event_index" in response else "replay_status"
        await ws_manager.broadcast_update(session_id, message_type, response)
        return response

    @app.post("/sessions/{session_id}/replay/reset")
    async def reset_replay(session_id: str) -> dict:
        try:
            response = manager.reset_replay(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        await ws_manager.broadcast_update(session_id, "replay_reset", response)
        return response

    @app.delete("/sessions/{session_id}")
    async def delete_session(session_id: str) -> dict:
        deleted = manager.delete_session(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}")
        response = {"deleted": True}
        await ws_manager.broadcast_update(session_id, "session_deleted", response)
        await ws_manager.close_session(session_id)
        return response

    @app.websocket("/sessions/{session_id}/ws")
    async def session_websocket(websocket: WebSocket, session_id: str) -> None:
        try:
            snapshot = manager.describe_session(session_id)
        except KeyError:
            await websocket.accept()
            await websocket.send_json(
                ws_manager.error_message(
                    session_id,
                    f"Unknown session: {session_id}",
                )
            )
            await websocket.close(code=1008)
            return

        await ws_manager.connect(session_id, websocket)
        await websocket.send_json(ws_manager.snapshot_message(session_id, snapshot))
        try:
            while True:
                message = await websocket.receive_json()
                if isinstance(message, dict) and message.get("type") == "ping":
                    await websocket.send_json(ws_manager.keepalive_message(session_id))
        except WebSocketDisconnect:
            ws_manager.disconnect(session_id, websocket)

    return app


app = create_app()


def main() -> int:
    import uvicorn

    uvicorn.run("mahjong_agent.api.app:app", host="127.0.0.1", port=8000)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
