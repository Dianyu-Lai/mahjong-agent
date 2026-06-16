import pytest

from mahjong_agent.protocol.tiles import Tile, counts34_to_mjai_list, kind_index_to_mjai


def test_parse_normal_suit_tiles() -> None:
    assert Tile.from_mjai("1m") == Tile(suit="m", rank=1)
    assert Tile.from_mjai("9p") == Tile(suit="p", rank=9)
    assert Tile.from_mjai("1s") == Tile(suit="s", rank=1)


def test_parse_honor_tiles() -> None:
    assert Tile.from_mjai("E") == Tile(suit="E")
    assert Tile.from_mjai("C") == Tile(suit="C")


def test_parse_red_five() -> None:
    tile = Tile.from_mjai("0m")

    assert tile.suit == "m"
    assert tile.rank == 5
    assert tile.red is True
    assert tile.kind_index() == Tile.from_mjai("5m").kind_index()


def test_parse_legacy_red_five_suffix() -> None:
    assert Tile.from_mjai("5mr") == Tile.from_mjai("0m")


def test_convert_tile_back_to_mjai_string() -> None:
    assert Tile.from_mjai("0m").to_mjai() == "0m"
    assert Tile.from_mjai("5mr").to_mjai() == "0m"
    assert Tile.from_mjai("9p").to_mjai() == "9p"
    assert Tile.from_mjai("E").to_mjai() == "E"


@pytest.mark.parametrize(
    ("tile_text", "expected_index"),
    [
        ("1m", 0),
        ("9m", 8),
        ("1p", 9),
        ("9p", 17),
        ("1s", 18),
        ("9s", 26),
        ("E", 27),
        ("C", 33),
        ("0m", 4),
        ("5mr", 4),
    ],
)
def test_normalized_34_kind_index(tile_text: str, expected_index: int) -> None:
    assert Tile.from_mjai(tile_text).kind_index() == expected_index


def test_tile_category_helpers() -> None:
    assert Tile.from_mjai("1m").is_terminal()
    assert not Tile.from_mjai("5m").is_terminal()
    assert Tile.from_mjai("E").is_honor()
    assert not Tile.from_mjai("1m").is_honor()
    assert Tile.from_mjai("9s").is_yaochu()
    assert Tile.from_mjai("P").is_yaochu()
    assert not Tile.from_mjai("5p").is_yaochu()


@pytest.mark.parametrize(
    ("kind", "tile_text"),
    [
        (0, "1m"),
        (8, "9m"),
        (9, "1p"),
        (17, "9p"),
        (18, "1s"),
        (26, "9s"),
        (27, "E"),
        (33, "C"),
    ],
)
def test_kind_index_to_mjai(kind: int, tile_text: str) -> None:
    assert kind_index_to_mjai(kind) == tile_text


def test_kind_index_to_mjai_rejects_invalid_kind() -> None:
    with pytest.raises(ValueError):
        kind_index_to_mjai(34)


def test_counts34_to_mjai_list() -> None:
    counts = [0] * 34
    counts[0] = 2
    counts[13] = 1
    counts[33] = 3

    assert counts34_to_mjai_list(counts) == ["1m", "1m", "5p", "C", "C", "C"]


def test_counts34_to_mjai_list_rejects_wrong_length() -> None:
    with pytest.raises(ValueError):
        counts34_to_mjai_list([0] * 33)
