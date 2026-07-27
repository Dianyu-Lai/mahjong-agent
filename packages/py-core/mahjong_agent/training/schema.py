from __future__ import annotations

from collections.abc import Sequence

from mahjong_agent.protocol.tiles import HONORS, Tile
from mahjong_agent.state.table_state import TableState


POLICY_SCHEMA = "mahjong_discard_policy_v0"
ACTION_SIZE = 37
RED_ACTION_OFFSET = 34
RED_FIVE_KINDS = (4, 13, 22)

FEATURE_CHANNEL_NAMES = (
    *(f"hand_copy_{copy}" for copy in range(1, 5)),
    "hand_red_five",
    *(f"visible_copy_{copy}" for copy in range(1, 5)),
    "dora_indicator_count",
    *(
        f"relative_{seat}_discard_copy_{copy}"
        for seat in range(4)
        for copy in range(1, 5)
    ),
    *(
        f"relative_{seat}_meld_copy_{copy}"
        for seat in range(4)
        for copy in range(1, 5)
    ),
    *(f"relative_{seat}_score" for seat in range(4)),
    *(f"relative_{seat}_riichi" for seat in range(4)),
    *(f"relative_{seat}_open" for seat in range(4)),
    *(f"dealer_relative_{seat}" for seat in range(4)),
    *(f"round_wind_{wind}" for wind in HONORS[:4]),
    "honba",
    "kyotaku",
    "wall_remaining",
    "turn",
)
FEATURE_CHANNELS = len(FEATURE_CHANNEL_NAMES)


def tile_to_action_index(tile: Tile) -> int:
    if tile.red:
        return RED_ACTION_OFFSET + RED_FIVE_KINDS.index(tile.kind_index())
    return tile.kind_index()


def action_index_to_tile(action: int) -> Tile:
    if not 0 <= action < ACTION_SIZE:
        raise ValueError(f"Action must be in [0, {ACTION_SIZE}), got {action}.")
    if action >= RED_ACTION_OFFSET:
        kind = RED_FIVE_KINDS[action - RED_ACTION_OFFSET]
        return _tile_from_kind(kind, red=True)
    return _tile_from_kind(action, red=False)


def legal_discard_actions(hand: Sequence[Tile]) -> list[int]:
    return sorted({tile_to_action_index(tile) for tile in hand})


def table_to_policy_features(table: TableState, actor: int) -> dict:
    if not 0 <= actor < len(table.players):
        raise ValueError(f"actor must be a valid player seat, got {actor}.")

    relative_players = [
        table.players[(actor + offset) % 4] for offset in range(4)
    ]
    return {
        "hand_counts34": _tile_counts(table.players[actor].hand),
        "hand_red_fives": [
            sum(
                tile.red and tile.kind_index() == kind
                for tile in table.players[actor].hand
            )
            for kind in RED_FIVE_KINDS
        ],
        "visible_counts34": [
            table.visible_tiles.get(kind, 0) for kind in range(34)
        ],
        "dora_indicator_counts34": _tile_counts(table.dora_indicators),
        "discard_counts34": [
            _tile_counts(discard.tile for discard in player.discards)
            for player in relative_players
        ],
        "meld_counts34": [
            _tile_counts(
                tile
                for meld in player.melds
                for tile in meld.tiles
            )
            for player in relative_players
        ],
        "scores": [player.score for player in relative_players],
        "riichi": [
            player.riichi_declared or player.riichi_accepted
            for player in relative_players
        ],
        "open": [
            any(meld.type != "ankan" for meld in player.melds)
            for player in relative_players
        ],
        "dealer_relative": (
            (table.oya - actor) % 4 if table.oya is not None else None
        ),
        "round_wind": table.bakaze,
        "honba": table.honba,
        "kyotaku": table.kyotaku,
        "wall_remaining": table.wall_remaining,
        "turn": table.turn,
    }


def encode_feature_planes(features: dict) -> list[list[float]]:
    hand = _counts34(features.get("hand_counts34"), "hand_counts34")
    visible = _counts34(
        features.get("visible_counts34"),
        "visible_counts34",
    )
    dora = _counts34(
        features.get("dora_indicator_counts34"),
        "dora_indicator_counts34",
    )
    discards = _seat_counts34(
        features.get("discard_counts34"),
        "discard_counts34",
    )
    melds = _seat_counts34(
        features.get("meld_counts34"),
        "meld_counts34",
    )
    planes: list[list[float]] = []
    _append_cumulative_count_planes(planes, hand)

    red_plane = [0.0] * 34
    red_values = features.get("hand_red_fives")
    if not isinstance(red_values, list) or len(red_values) != 3:
        raise ValueError("hand_red_fives must contain three counts.")
    for kind, count in zip(RED_FIVE_KINDS, red_values, strict=True):
        red_plane[kind] = float(
            _non_negative_int(count, "hand_red_fives")
        )
    planes.append(red_plane)

    _append_cumulative_count_planes(planes, visible)
    planes.append([min(float(count), 4.0) / 4.0 for count in dora])
    for counts in discards:
        _append_cumulative_count_planes(planes, counts)
    for counts in melds:
        _append_cumulative_count_planes(planes, counts)

    scores = features.get("scores")
    if not isinstance(scores, list) or len(scores) != 4:
        raise ValueError("scores must contain four values.")
    for score in scores:
        normalized = (
            0.0
            if score is None
            else max(-1.0, min(2.0, float(score) / 50000.0))
        )
        planes.append([normalized] * 34)

    for key in ("riichi", "open"):
        values = features.get(key)
        if not isinstance(values, list) or len(values) != 4:
            raise ValueError(f"{key} must contain four booleans.")
        for value in values:
            planes.append([1.0 if bool(value) else 0.0] * 34)

    dealer_relative = features.get("dealer_relative")
    for seat in range(4):
        planes.append(
            [1.0 if dealer_relative == seat else 0.0] * 34
        )

    round_wind = features.get("round_wind")
    for wind in HONORS[:4]:
        planes.append([1.0 if round_wind == wind else 0.0] * 34)

    planes.extend(
        [
            [_bounded_ratio(features.get("honba"), 10)] * 34,
            [_bounded_ratio(features.get("kyotaku"), 4)] * 34,
            [_bounded_ratio(features.get("wall_remaining"), 70)] * 34,
            [_bounded_ratio(features.get("turn"), 70)] * 34,
        ]
    )
    if len(planes) != FEATURE_CHANNELS:
        raise AssertionError(
            f"Encoder emitted {len(planes)} channels, expected "
            f"{FEATURE_CHANNELS}."
        )
    return planes


def feature_schema_to_dict() -> dict:
    return {
        "name": POLICY_SCHEMA,
        "feature_channels": FEATURE_CHANNELS,
        "feature_channel_names": list(FEATURE_CHANNEL_NAMES),
        "tile_axis": 34,
        "action_size": ACTION_SIZE,
        "actions": [
            action_index_to_tile(index).to_mjai()
            for index in range(ACTION_SIZE)
        ],
        "relative_seat_order": [
            "actor",
            "actor_plus_1",
            "actor_plus_2",
            "actor_plus_3",
        ],
    }


def _tile_counts(tiles) -> list[int]:
    counts = [0] * 34
    for tile in tiles:
        counts[tile.kind_index()] += 1
    return counts


def _tile_from_kind(kind: int, *, red: bool) -> Tile:
    if not 0 <= kind < 34:
        raise ValueError(f"Tile kind must be in [0, 34), got {kind}.")
    if kind < 27:
        suit = ("m", "p", "s")[kind // 9]
        rank = kind % 9 + 1
        return Tile(suit=suit, rank=rank, red=red)
    if red:
        raise ValueError("Honor tiles cannot be red.")
    return Tile(suit=HONORS[kind - 27])


def _append_cumulative_count_planes(
    planes: list[list[float]],
    counts: list[int],
) -> None:
    for copy in range(1, 5):
        planes.append(
            [1.0 if count >= copy else 0.0 for count in counts]
        )


def _counts34(value, name: str) -> list[int]:
    if not isinstance(value, list) or len(value) != 34:
        raise ValueError(f"{name} must contain 34 counts.")
    return [_non_negative_int(count, name) for count in value]


def _seat_counts34(value, name: str) -> list[list[int]]:
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{name} must contain four seat arrays.")
    return [_counts34(counts, name) for counts in value]


def _non_negative_int(value, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} values must be non-negative integers.")
    return value


def _bounded_ratio(value, denominator: int) -> float:
    if value is None:
        return 0.0
    numeric = float(value)
    return max(0.0, min(1.0, numeric / denominator))
