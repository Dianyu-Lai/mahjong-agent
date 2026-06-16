from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.base import DecisionEngine
from mahjong_agent.engines.mock_engine import MockDecisionEngine
from mahjong_agent.services.session_service import MahjongSession
from mahjong_agent.view.table_view import table_state_to_view


@dataclass(frozen=True, slots=True)
class SessionMetadata:
    session_id: str
    actor: int
    engine: str


class SessionManager:
    def __init__(self):
        self._sessions: dict[str, MahjongSession] = {}
        self._metadata: dict[str, SessionMetadata] = {}

    def create_session(self, *, actor: int = 0, engine: str = "mock") -> str:
        session_id = str(uuid4())
        session = MahjongSession(
            actor=actor,
            agent=RealtimeAgent(engine=_engine_from_name(engine)),
        )
        self._sessions[session_id] = session
        self._metadata[session_id] = SessionMetadata(
            session_id=session_id,
            actor=actor,
            engine=engine,
        )
        return session_id

    def get_session(self, session_id: str) -> MahjongSession:
        try:
            return self._sessions[session_id]
        except KeyError as exc:
            raise KeyError(f"Unknown session: {session_id}") from exc

    def reset_session(self, session_id: str) -> dict:
        session = self.get_session(session_id)
        session.reset()
        return self._snapshot_with_metadata(session_id)

    def delete_session(self, session_id: str) -> bool:
        existed = session_id in self._sessions
        self._sessions.pop(session_id, None)
        self._metadata.pop(session_id, None)
        return existed

    def list_sessions(self) -> list[dict]:
        return [
            self._metadata_to_dict(metadata)
            for metadata in self._metadata.values()
        ]

    def describe_session(self, session_id: str) -> dict:
        return self._snapshot_with_metadata(session_id)

    def _snapshot_with_metadata(self, session_id: str) -> dict:
        session = self.get_session(session_id)
        metadata = self._metadata[session_id]
        return {
            **self._metadata_to_dict(metadata),
            "snapshot": session.snapshot(),
            "view": {
                "table": table_state_to_view(session.table, actor=session.actor),
            },
        }

    @staticmethod
    def _metadata_to_dict(metadata: SessionMetadata) -> dict:
        return {
            "session_id": metadata.session_id,
            "actor": metadata.actor,
            "engine": metadata.engine,
        }


def _engine_from_name(name: str) -> DecisionEngine | None:
    if name == "mock":
        return MockDecisionEngine()
    if name == "none":
        return None
    raise ValueError(f"Unsupported engine: {name}")
