from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from mahjong_agent.recording.models import RecordedStep, RecordingManifest
from mahjong_agent.recording.store import RecordingError, RecordingStore


class SessionRecorder:
    def __init__(
        self,
        *,
        session_id: str,
        actor: int,
        engine: dict[str, Any],
        directory: str | Path = "recordings",
        recording_id: str | None = None,
    ):
        self.recording_id = recording_id or str(uuid4())
        self.session_id = session_id
        self.actor = actor
        self.engine = _safe_engine_info(engine)
        self.store = RecordingStore(directory)
        self.path = self.store.create_recording_dir(self.recording_id)
        self.manifest_path = self.path / "manifest.json"
        self.events_path = self.path / "events.jsonl"
        self.steps_path = self.path / "steps.jsonl"
        self.created_at = _now()
        self.ended_at: str | None = None
        self.event_count = 0
        self.step_count = 0
        self.last_error: str | None = None
        self.events_path.write_text("", encoding="utf-8")
        self.steps_path.write_text("", encoding="utf-8")
        self._write_manifest()

    def record_step(
        self,
        *,
        event: dict[str, Any],
        result: dict[str, Any],
        view: dict[str, Any] | None = None,
    ) -> None:
        if self.ended_at is not None:
            raise RecordingError("Recording is already finalized.")

        try:
            event_data = dict(event)
            self.store.append_jsonl(self.events_path, event_data)
            self.event_count += 1

            step = RecordedStep(
                sequence=self.step_count + 1,
                event=event_data,
                result=dict(result),
                view=dict(view) if view is not None else None,
                engine_validation=_engine_validation(result),
                created_at=_now(),
            )
            self.store.append_jsonl(self.steps_path, step.to_dict())
            self.step_count += 1
            self._write_manifest()
        except RecordingError as exc:
            self.last_error = str(exc)
            raise

    def finalize(self) -> dict[str, Any]:
        if self.ended_at is None:
            self.ended_at = _now()
            self._write_manifest()
        return self.info()

    def info(self) -> dict[str, Any]:
        data = self._manifest().to_dict()
        data.update(
            {
                "path": str(self.path),
                "manifest_path": str(self.manifest_path),
                "events_path": str(self.events_path),
                "steps_path": str(self.steps_path),
                "active": self.ended_at is None,
                "last_error": self.last_error,
            }
        )
        return data

    def read_events_text(self) -> str:
        return self.store.read_text(self.events_path)

    def read_steps_text(self) -> str:
        return self.store.read_text(self.steps_path)

    def _write_manifest(self) -> None:
        self.store.write_json(self.manifest_path, self._manifest().to_dict())

    def _manifest(self) -> RecordingManifest:
        return RecordingManifest(
            recording_id=self.recording_id,
            session_id=self.session_id,
            actor=self.actor,
            created_at=self.created_at,
            ended_at=self.ended_at,
            event_count=self.event_count,
            step_count=self.step_count,
            engine=self.engine,
        )


def _safe_engine_info(engine: dict[str, Any]) -> dict[str, Any]:
    allowed = {"kind", "configured", "timeout_seconds", "lifecycle", "status"}
    return {
        key: value
        for key, value in engine.items()
        if key in allowed and isinstance(value, (str, int, float, bool, type(None)))
    }


def _engine_validation(result: dict[str, Any]) -> dict[str, Any] | None:
    analysis = result.get("agent_analysis")
    if not isinstance(analysis, dict):
        return None
    validation = analysis.get("engine_validation")
    return validation if isinstance(validation, dict) else None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
