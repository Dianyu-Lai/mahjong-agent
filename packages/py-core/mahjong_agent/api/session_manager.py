from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from mahjong_agent.agent.realtime_agent import RealtimeAgent
from mahjong_agent.engines.config import (
    EngineRuntimeConfig,
    build_decision_engine,
    normalize_engine_config,
)
from mahjong_agent.services.session_service import (
    MahjongSession,
    session_step_result_to_dict,
)
from mahjong_agent.sources.replay_source import ReplayEventSource
from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.view.session_view import session_step_result_to_view
from mahjong_agent.view.table_view import table_state_to_view


@dataclass(frozen=True, slots=True)
class SessionMetadata:
    session_id: str
    actor: int
    engine: str
    engine_info: dict[str, Any]


@dataclass(slots=True)
class ReplayPlayback:
    path: str
    events: list[MjaiEvent]
    current_index: int = 0

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "event_count": len(self.events),
            "current_index": self.current_index,
            "has_next": self.current_index < len(self.events),
        }


class SessionManager:
    def __init__(self):
        self._sessions: dict[str, MahjongSession] = {}
        self._metadata: dict[str, SessionMetadata] = {}
        self._replays: dict[str, ReplayPlayback] = {}

    def create_session(
        self,
        *,
        actor: int = 0,
        engine: str | dict[str, Any] | EngineRuntimeConfig = "mock",
    ) -> str:
        engine_config = normalize_engine_config(engine)
        session_id = str(uuid4())
        session = MahjongSession(
            actor=actor,
            agent=RealtimeAgent(engine=build_decision_engine(engine_config)),
        )
        self._sessions[session_id] = session
        self._metadata[session_id] = SessionMetadata(
            session_id=session_id,
            actor=actor,
            engine=engine_config.kind,
            engine_info=engine_config.summary(),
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
        session = self._sessions.pop(session_id, None)
        existed = session is not None
        if session is not None:
            session.close()
        self._metadata.pop(session_id, None)
        self._replays.pop(session_id, None)
        return existed

    def list_sessions(self) -> list[dict]:
        return [
            self._metadata_to_dict(metadata)
            for metadata in self._metadata.values()
        ]

    def describe_session(self, session_id: str) -> dict:
        return self._snapshot_with_metadata(session_id)

    def load_replay(self, session_id: str, path: str) -> dict:
        self.get_session(session_id)
        events = list(ReplayEventSource(path).events())
        playback = ReplayPlayback(path=path, events=events)
        self._replays[session_id] = playback
        return {"replay": playback.to_dict()}

    def apply_next_replay_event(self, session_id: str) -> dict:
        session = self.get_session(session_id)
        playback = self._get_replay(session_id)
        if playback.current_index >= len(playback.events):
            return {
                "done": True,
                "message": "Replay exhausted.",
                "replay": playback.to_dict(),
            }

        event = playback.events[playback.current_index]
        playback.current_index += 1
        result = session.apply_event(event)
        return {
            **session_step_result_to_dict(result),
            "view": session_step_result_to_view(result, table=session.table),
            "replay": playback.to_dict(),
        }

    def reset_replay(self, session_id: str) -> dict:
        session = self.get_session(session_id)
        playback = self._get_replay(session_id)
        playback.current_index = 0
        session.reset()
        return {
            **self._snapshot_with_metadata(session_id),
            "replay": playback.to_dict(),
        }

    def _snapshot_with_metadata(self, session_id: str) -> dict:
        session = self.get_session(session_id)
        metadata = self._metadata[session_id]
        return {
            **self._metadata_to_dict(metadata),
            "engine_info": self._engine_info(metadata, session),
            "snapshot": session.snapshot(),
            "view": {
                "table": table_state_to_view(session.table, actor=session.actor),
            },
        }

    def _get_replay(self, session_id: str) -> ReplayPlayback:
        try:
            return self._replays[session_id]
        except KeyError as exc:
            raise KeyError(f"No replay loaded for session: {session_id}") from exc

    @staticmethod
    def _metadata_to_dict(metadata: SessionMetadata) -> dict:
        return {
            "session_id": metadata.session_id,
            "actor": metadata.actor,
            "engine": metadata.engine,
        }

    @staticmethod
    def _engine_info(metadata: SessionMetadata, session: MahjongSession) -> dict:
        data = dict(metadata.engine_info)
        data.update(session.engine_status())
        return data
