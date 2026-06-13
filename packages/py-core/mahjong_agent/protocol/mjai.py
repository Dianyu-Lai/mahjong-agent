from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from mahjong_agent.protocol.tiles import Tile


SUPPORTED_EVENT_TYPES = {
    "start_kyoku",
    "tsumo",
    "dahai",
    "chi",
    "pon",
    "daiminkan",
    "ankan",
    "kakan",
    "dora",
    "reach",
    "reach_accepted",
    "hora",
    "ryukyoku",
    "end_kyoku",
    "end_game",
}


def _parse_tile(value: Any) -> Tile | None:
    if value is None:
        return None
    if isinstance(value, Tile):
        return value
    if isinstance(value, str):
        return Tile.from_mjai(value)
    return None


def _parse_tiles(values: Any) -> list[Tile]:
    if not isinstance(values, list):
        return []
    return [tile for value in values if (tile := _parse_tile(value)) is not None]


@dataclass(slots=True)
class MjaiEvent:
    type: str
    actor: int | None = None
    target: int | None = None
    pai: Tile | None = None
    consumed: list[Tile] = field(default_factory=list)
    tehais: list[list[Tile]] = field(default_factory=list)
    scores: list[int] | None = None
    bakaze: str | None = None
    kyoku: int | None = None
    honba: int | None = None
    kyotaku: int | None = None
    oya: int | None = None
    dora_marker: Tile | None = None
    tsumogiri: bool | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> MjaiEvent:
        tehais = raw.get("tehais")
        parsed_tehais = []
        if isinstance(tehais, list):
            parsed_tehais = [_parse_tiles(hand) for hand in tehais]

        return cls(
            type=str(raw.get("type", "")),
            actor=raw.get("actor"),
            target=raw.get("target"),
            pai=_parse_tile(raw.get("pai")),
            consumed=_parse_tiles(raw.get("consumed")),
            tehais=parsed_tehais,
            scores=raw.get("scores"),
            bakaze=raw.get("bakaze"),
            kyoku=raw.get("kyoku"),
            honba=raw.get("honba"),
            kyotaku=raw.get("kyotaku"),
            oya=raw.get("oya"),
            dora_marker=_parse_tile(raw.get("dora_marker")),
            tsumogiri=raw.get("tsumogiri"),
            raw=dict(raw),
        )

    @property
    def is_supported_type(self) -> bool:
        return self.type in SUPPORTED_EVENT_TYPES
