from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.rules.ukeire import calculate_ukeire, find_waits, total_ukeire_tiles


def tiles(tile_texts: list[str]) -> list[Tile]:
    return [Tile.from_mjai(tile_text) for tile_text in tile_texts]


def test_tenpai_wait_detection_on_simple_ryanmen() -> None:
    hand = tiles(
        ["4m", "5m", "1p", "2p", "3p", "5p", "5p", "1s", "2s", "3s", "E", "E", "E"]
    )

    waits = find_waits(hand)

    assert [(wait.tile_kind, wait.remaining) for wait in waits] == [(2, 4), (5, 4)]


def test_tenpai_wait_detection_on_tanki() -> None:
    hand = tiles(["1m", "2m", "3m", "1p", "2p", "3p", "1s", "2s", "3s", "E", "E", "E", "5m"])

    waits = find_waits(hand)

    assert [(wait.tile_kind, wait.remaining) for wait in waits] == [(4, 3)]


def test_ukeire_improves_shanten() -> None:
    hand = tiles(
        ["4m", "5m", "1p", "2p", "3p", "5p", "7p", "1s", "2s", "3s", "E", "E", "E"]
    )

    ukeire = calculate_ukeire(hand)

    assert ukeire
    assert all(item.resulting_shanten == 0 for item in ukeire)


def test_ukeire_remaining_count_respects_visible_tiles() -> None:
    hand = tiles(
        ["4m", "5m", "1p", "2p", "3p", "5p", "7p", "1s", "2s", "3s", "E", "E", "E"]
    )
    visible_counts = [0] * 34
    visible_counts[2] = 3

    ukeire = calculate_ukeire(hand, visible_counts)
    by_kind = {item.tile_kind: item.remaining for item in ukeire}

    assert by_kind[2] == 1


def test_total_ukeire_tiles_sums_remaining_counts() -> None:
    hand = tiles(
        ["4m", "5m", "1p", "2p", "3p", "5p", "7p", "1s", "2s", "3s", "E", "E", "E"]
    )
    ukeire = calculate_ukeire(hand)

    assert total_ukeire_tiles(ukeire) == sum(item.remaining for item in ukeire)
