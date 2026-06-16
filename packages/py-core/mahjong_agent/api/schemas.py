from __future__ import annotations

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    actor: int = 0
    engine: str = "mock"


class ApplyEventRequest(BaseModel):
    event: dict = Field(default_factory=dict)


class ResetSessionRequest(BaseModel):
    pass


class ReplayLoadRequest(BaseModel):
    path: str
