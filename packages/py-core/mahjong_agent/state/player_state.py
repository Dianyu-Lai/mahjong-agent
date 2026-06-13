from __future__ import annotations

from dataclasses import dataclass, field

from mahjong_agent.protocol.tiles import Tile


@dataclass(slots=True)
class Discard:
    tile: Tile
    tsumogiri: bool = False
    riichi_declaration: bool = False


@dataclass(slots=True)
class Meld:
    type: str
    tiles: list[Tile]
    actor: int
    target: int | None = None


@dataclass(slots=True)
class PlayerState:
    seat: int
    hand: list[Tile] = field(default_factory=list)
    discards: list[Discard] = field(default_factory=list)
    melds: list[Meld] = field(default_factory=list)
    riichi_declared: bool = False
    riichi_accepted: bool = False
    menzen: bool = True
    score: int | None = None
    wind: str | None = None
    drawn_tile: Tile | None = None

    def remove_tile(
        self, tile: Tile, *, allow_red_equivalent: bool = True
    ) -> Tile | None:
        for index, candidate in enumerate(self.hand):
            if candidate == tile:
                return self.hand.pop(index)

        if allow_red_equivalent:
            for index, candidate in enumerate(self.hand):
                if candidate.same_kind(tile):
                    return self.hand.pop(index)

        return None
