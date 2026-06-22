from __future__ import annotations

from pydantic import BaseModel, Field


class EngineConfigRequest(BaseModel):
    kind: str = "mock"
    command: list[str] | str | None = None
    cwd: str | None = None
    env: dict[str, str] | None = None
    actor: int | None = None
    timeout_seconds: float = 5.0
    lifecycle: str = "one-shot"


class RecordingConfigRequest(BaseModel):
    enabled: bool = False
    directory: str | None = None


class CreateSessionRequest(BaseModel):
    actor: int = 0
    engine: str | EngineConfigRequest = "mock"
    recording: RecordingConfigRequest | None = None

    def engine_config(self) -> str | dict:
        if isinstance(self.engine, str):
            return self.engine
        dump = getattr(self.engine, "model_dump", None)
        if callable(dump):
            return dump(exclude_none=True)
        return self.engine.dict(exclude_none=True)

    def recording_config(self) -> dict | None:
        if self.recording is None:
            return None
        dump = getattr(self.recording, "model_dump", None)
        if callable(dump):
            return dump(exclude_none=True)
        return self.recording.dict(exclude_none=True)


class ApplyEventRequest(BaseModel):
    event: dict = Field(default_factory=dict)


class LiveEventsRequest(BaseModel):
    event: dict | None = None
    events: list[dict] | None = None

    def event_list(self) -> list[dict]:
        if self.events is not None:
            return self.events
        if self.event is not None:
            return [self.event]
        return []


class ResetSessionRequest(BaseModel):
    pass


class ReplayLoadRequest(BaseModel):
    path: str


class MortalRuntimeConfigPathRequest(BaseModel):
    config_path: str
