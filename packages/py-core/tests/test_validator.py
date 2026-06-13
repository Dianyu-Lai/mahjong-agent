from mahjong_agent.protocol.tiles import Tile
from mahjong_agent.state.table_state import TableState
from mahjong_agent.state.validator import validate_table_state


def test_validator_passes_for_clean_initial_table() -> None:
    table = TableState()

    assert validate_table_state(table) == []


def test_validator_catches_visible_tile_count_greater_than_four() -> None:
    table = TableState()
    table.visible_tiles[Tile.from_mjai("1m").kind_index()] = 5

    issues = validate_table_state(table)

    assert any(issue.code == "visible_tile_count_exceeded" for issue in issues)
