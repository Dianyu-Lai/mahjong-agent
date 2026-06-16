from __future__ import annotations

from collections.abc import Iterable

from mahjong_agent.protocol.mjai import MjaiEvent


class ManualEventSource:
    def __init__(self, events: Iterable[MjaiEvent | dict]):
        self._events = tuple(events)

    def events(self) -> Iterable[MjaiEvent]:
        for event in self._events:
            if isinstance(event, MjaiEvent):
                yield event
            else:
                yield MjaiEvent.from_dict(event)
