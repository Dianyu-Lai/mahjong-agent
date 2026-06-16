import pytest

from mahjong_agent.protocol.tiles import Tile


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
