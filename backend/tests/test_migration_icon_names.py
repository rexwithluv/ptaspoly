"""The migration that renames the icons kept in each game's copy of its board (disco, clover)."""
import importlib.util
from pathlib import Path

PATH = next((Path(__file__).parents[1] / "alembic" / "versions").glob("*_icon_names.py"))
spec = importlib.util.spec_from_file_location("icon_names", PATH)
icon_names = importlib.util.module_from_spec(spec)
spec.loader.exec_module(icon_names)


def test_old_icon_names_become_the_new_ones():
    board = {"squares": [{"id": "s00", "type": "jail", "icon": "disco"}, {"id": "s01", "type": "chance", "icon": "clover"},
                         {"id": "s02", "type": "street"}, {"id": "s03", "type": "free", "icon": "cunca"}]}
    assert icon_names.renamed(board) is True
    assert [s.get("icon") for s in board["squares"]] == ["lamp", "star", None, "cunca"]
    assert icon_names.renamed(board) is False  # nothing left to change


def test_no_board_still_names_them():
    from ptaspoly_engine import list_boards, load_board

    config = Path(__file__).parents[2] / "config"
    for board_id in list_boards(config):
        icons = {s.icon for s in load_board(config, board_id).squares}
        assert not icons & set(icon_names.NEW), board_id
