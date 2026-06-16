from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Sequence


SUITS = ("m", "p", "s")
HONORS = ("E", "S", "W", "N", "P", "F", "C")


@dataclass(frozen=True, slots=True)
class Tile:
    """A single mjai tile.

    Red fives keep their red flag but normalize to the same 34-kind index as a
    normal five.
    """

    suit: str
    rank: int | None = None
    red: bool = False

    def __post_init__(self) -> None:
        if self.suit in SUITS:
            if self.rank is None or not 1 <= self.rank <= 9:
                raise ValueError(f"Suit tile rank must be 1-9: {self!r}")
            if self.red and self.rank != 5:
                raise ValueError("Only fives can be red tiles")
            return

        if self.suit in HONORS:
            if self.rank is not None:
                raise ValueError("Honor tiles must not have a rank")
            if self.red:
                raise ValueError("Honor tiles cannot be red")
            return

        raise ValueError(f"Unknown tile suit/honor: {self.suit!r}")

    @classmethod
    def from_mjai(cls, value: str) -> Tile:
        if value in HONORS:
            return cls(suit=value)

        red = value.endswith("r")
        base = value[:-1] if red else value
        if len(base) != 2:
            raise ValueError(f"Invalid mjai tile string: {value!r}")

        rank_text, suit = base
        if suit not in SUITS or not rank_text.isdigit():
            raise ValueError(f"Invalid mjai tile string: {value!r}")

        rank = int(rank_text)
        if rank == 0:
            rank = 5
            red = True

        return cls(suit=suit, rank=rank, red=red)

    def to_mjai(self) -> str:
        if self.is_honor():
            return self.suit
        rank = 0 if self.red else self.rank
        return f"{rank}{self.suit}"

    def kind_index(self) -> int:
        if self.suit == "m":
            return self.rank - 1  # type: ignore[operator]
        if self.suit == "p":
            return 9 + self.rank - 1  # type: ignore[operator]
        if self.suit == "s":
            return 18 + self.rank - 1  # type: ignore[operator]
        return 27 + HONORS.index(self.suit)

    def is_honor(self) -> bool:
        return self.suit in HONORS

    def is_terminal(self) -> bool:
        return self.suit in SUITS and self.rank in (1, 9)

    def is_yaochu(self) -> bool:
        return self.is_honor() or self.is_terminal()

    def same_kind(self, other: Tile) -> bool:
        return self.kind_index() == other.kind_index()


def kind_index_to_mjai(kind: int) -> str:
    if 0 <= kind <= 8:
        return f"{kind + 1}m"
    if 9 <= kind <= 17:
        return f"{kind - 8}p"
    if 18 <= kind <= 26:
        return f"{kind - 17}s"
    if 27 <= kind <= 33:
        return HONORS[kind - 27]
    raise ValueError(f"kind must be 0-33, got {kind}.")


def counts34_to_mjai_list(counts34: Sequence[int]) -> list[str]:
    if len(counts34) != 34:
        raise ValueError(f"Expected 34 tile counts, got {len(counts34)}.")

    tiles = []
    for kind, count in enumerate(counts34):
        tiles.extend([kind_index_to_mjai(kind)] * count)
    return tiles
