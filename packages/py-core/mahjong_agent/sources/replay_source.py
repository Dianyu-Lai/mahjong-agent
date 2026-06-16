from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from mahjong_agent.protocol.mjai import MjaiEvent
from mahjong_agent.replay.runner import load_mjai_jsonl


class ReplayEventSource:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def events(self) -> Iterable[MjaiEvent]:
        yield from load_mjai_jsonl(self.path)
