from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from mahjong_agent.protocol.mjai import MjaiEvent


class EventSource(Protocol):
    def events(self) -> Iterable[MjaiEvent]:
        ...


@dataclass(frozen=True, slots=True)
class SourceInfo:
    name: str
    kind: str
    event_count: int | None = None
