from __future__ import annotations

from dataclasses import dataclass
from typing import Any


SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class RecordingManifest:
    recording_id: str
    session_id: str
    actor: int
    created_at: str
    ended_at: str | None
    event_count: int
    step_count: int
    engine: dict[str, Any]
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "recording_id": self.recording_id,
            "session_id": self.session_id,
            "actor": self.actor,
            "created_at": self.created_at,
            "ended_at": self.ended_at,
            "event_count": self.event_count,
            "step_count": self.step_count,
            "engine": dict(self.engine),
            "schema_version": self.schema_version,
        }


@dataclass(frozen=True, slots=True)
class RecordedStep:
    sequence: int
    event: dict[str, Any]
    result: dict[str, Any]
    view: dict[str, Any] | None
    engine_validation: dict[str, Any] | None
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "event": self.event,
            "result": self.result,
            "view": self.view,
            "engine_validation": self.engine_validation,
            "created_at": self.created_at,
        }
