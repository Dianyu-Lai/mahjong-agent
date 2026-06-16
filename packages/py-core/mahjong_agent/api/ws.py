from __future__ import annotations

from typing import Any

from fastapi import WebSocket


class WebSocketManager:
    def __init__(self):
        self._connections: dict[str, set[WebSocket]] = {}
        self._sequences: dict[str, int] = {}

    async def connect(self, session_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(session_id, set()).add(websocket)
        self._sequences.setdefault(session_id, 0)

    def disconnect(self, session_id: str, websocket: WebSocket) -> None:
        connections = self._connections.get(session_id)
        if not connections:
            return
        connections.discard(websocket)
        if not connections:
            self._connections.pop(session_id, None)

    def snapshot_message(self, session_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._message(
            session_id=session_id,
            message_type="session_snapshot",
            sequence=self._sequences.get(session_id, 0),
            data=data,
        )

    def error_message(self, session_id: str, detail: str) -> dict[str, Any]:
        return self._message(
            session_id=session_id,
            message_type="error",
            sequence=self._sequences.get(session_id, 0),
            data={"detail": detail},
        )

    def keepalive_message(self, session_id: str) -> dict[str, Any]:
        return self._message(
            session_id=session_id,
            message_type="pong",
            sequence=self._sequences.get(session_id, 0),
            data={},
        )

    async def broadcast_update(
        self,
        session_id: str,
        message_type: str,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        sequence = self._sequences.get(session_id, 0) + 1
        self._sequences[session_id] = sequence
        message = self._message(
            session_id=session_id,
            message_type=message_type,
            sequence=sequence,
            data=data,
        )
        await self.broadcast(session_id, message)
        return message

    async def broadcast(self, session_id: str, message: dict[str, Any]) -> None:
        connections = list(self._connections.get(session_id, set()))
        stale: list[WebSocket] = []
        for websocket in connections:
            try:
                await websocket.send_json(message)
            except RuntimeError:
                stale.append(websocket)

        for websocket in stale:
            self.disconnect(session_id, websocket)

    async def close_session(self, session_id: str, *, code: int = 1000) -> None:
        connections = list(self._connections.get(session_id, set()))
        self._connections.pop(session_id, None)
        self._sequences.pop(session_id, None)
        for websocket in connections:
            try:
                await websocket.close(code=code)
            except RuntimeError:
                pass

    @staticmethod
    def _message(
        *,
        session_id: str,
        message_type: str,
        sequence: int,
        data: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "type": message_type,
            "session_id": session_id,
            "sequence": sequence,
            "data": data,
        }
