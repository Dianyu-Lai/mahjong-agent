from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from mahjong_agent.state.table_state import TableState


VALID_MELD_TYPES = {"chi", "pon", "daiminkan", "ankan", "kakan"}
VALID_SEATS = set(range(4))


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    code: str
    message: str
    severity: str


def validate_table_state(table: TableState) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    if len(table.players) != 4:
        issues.append(
            ValidationIssue(
                code="player_count",
                message=f"Expected exactly four players, got {len(table.players)}.",
                severity="error",
            )
        )

    for player in table.players:
        if player.seat not in VALID_SEATS:
            issues.append(
                ValidationIssue(
                    code="invalid_player_seat",
                    message=f"Player has invalid seat index {player.seat!r}.",
                    severity="error",
                )
            )

        if len(player.hand) > 14:
            issues.append(
                ValidationIssue(
                    code="hand_too_large",
                    message=f"Player {player.seat} has {len(player.hand)} tiles in hand.",
                    severity="error",
                )
            )

        hand_counts = Counter(tile.kind_index() for tile in player.hand)
        for kind_index, count in hand_counts.items():
            if count > 4:
                issues.append(
                    ValidationIssue(
                        code="impossible_hand_tile_count",
                        message=(
                            f"Player {player.seat} has {count} copies of tile kind "
                            f"{kind_index} in hand."
                        ),
                        severity="error",
                    )
                )

        if player.score is not None and not isinstance(player.score, int):
            issues.append(
                ValidationIssue(
                    code="invalid_score",
                    message=f"Player {player.seat} score is not an integer.",
                    severity="error",
                )
            )

        _validate_discards_counted(table, player.seat, issues)
        _validate_melds(player.seat, player.melds, issues)

    for kind_index, count in table.visible_tiles.items():
        if count > 4:
            issues.append(
                ValidationIssue(
                    code="visible_tile_count_exceeded",
                    message=f"Visible tile kind {kind_index} has count {count}.",
                    severity="error",
                )
            )

    dora_counts = Counter(tile.kind_index() for tile in table.dora_indicators)
    for kind_index, count in dora_counts.items():
        if count > 4:
            issues.append(
                ValidationIssue(
                    code="dora_indicator_count_exceeded",
                    message=f"Dora indicator kind {kind_index} has count {count}.",
                    severity="error",
                )
            )

    if table.oya is not None and table.oya not in VALID_SEATS:
        issues.append(
            ValidationIssue(
                code="invalid_oya",
                message=f"oya must be 0-3 when set, got {table.oya!r}.",
                severity="error",
            )
        )

    if table.current_actor is not None and table.current_actor not in VALID_SEATS:
        issues.append(
            ValidationIssue(
                code="invalid_current_actor",
                message=(
                    "current_actor must be None or 0-3, "
                    f"got {table.current_actor!r}."
                ),
                severity="error",
            )
        )

    if table.wall_remaining < 0:
        issues.append(
            ValidationIssue(
                code="negative_wall_remaining",
                message=f"wall_remaining is negative: {table.wall_remaining}.",
                severity="error",
            )
        )

    return issues


def _validate_discards_counted(
    table: TableState, seat: int, issues: list[ValidationIssue]
) -> None:
    if not 0 <= seat < len(table.players):
        return

    discard_counts = Counter(
        discard.tile.kind_index() for discard in table.players[seat].discards
    )
    for kind_index, count in discard_counts.items():
        visible_count = table.visible_tiles.get(kind_index, 0)
        if visible_count < count:
            issues.append(
                ValidationIssue(
                    code="discard_not_visible",
                    message=(
                        f"Player {seat} has {count} discards of tile kind "
                        f"{kind_index}, but visible count is {visible_count}."
                    ),
                    severity="error",
                )
            )


def _validate_melds(seat: int, melds: object, issues: list[ValidationIssue]) -> None:
    if not isinstance(melds, list):
        issues.append(
            ValidationIssue(
                code="invalid_meld_container",
                message=f"Player {seat} melds are not stored in a list.",
                severity="error",
            )
        )
        return

    for meld_index, meld in enumerate(melds):
        if meld.type not in VALID_MELD_TYPES:
            issues.append(
                ValidationIssue(
                    code="invalid_meld_type",
                    message=(
                        f"Player {seat} meld {meld_index} has invalid type "
                        f"{meld.type!r}."
                    ),
                    severity="error",
                )
            )
        if meld.actor not in VALID_SEATS:
            issues.append(
                ValidationIssue(
                    code="invalid_meld_actor",
                    message=f"Player {seat} meld {meld_index} has invalid actor.",
                    severity="error",
                )
            )
        if meld.target is not None and meld.target not in VALID_SEATS:
            issues.append(
                ValidationIssue(
                    code="invalid_meld_target",
                    message=f"Player {seat} meld {meld_index} has invalid target.",
                    severity="error",
                )
            )
        if not meld.tiles:
            issues.append(
                ValidationIssue(
                    code="empty_meld",
                    message=f"Player {seat} meld {meld_index} has no tiles.",
                    severity="warning",
                )
            )

        meld_counts = Counter(tile.kind_index() for tile in meld.tiles)
        for kind_index, count in meld_counts.items():
            if count > 4:
                issues.append(
                    ValidationIssue(
                        code="impossible_meld_tile_count",
                        message=(
                            f"Player {seat} meld {meld_index} has {count} "
                            f"copies of tile kind {kind_index}."
                        ),
                        severity="error",
                    )
                )
