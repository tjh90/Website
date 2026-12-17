"""Unit tests for :mod:`website.blackboard.view`."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from website.blackboard.board import new_stroke
from website.blackboard.store import Board, BoardStore
from website.blackboard.view import BoardView


def test_each_version_is_rendered_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Many simultaneous viewers share one rendering, and a change is always shown."""
    store = BoardStore(tmp_path / "board.sqlite3")
    view = BoardView(store)
    reads: list[int] = []
    read = store.read

    def counted_read() -> Board:
        board = read()
        reads.append(board.version)
        return board

    monkeypatch.setattr(store, "read", counted_read)
    for point in ("1,1", "2,2"):
        store.add(new_stroke(points=point, colour=""))
        with ThreadPoolExecutor(10) as pool:
            boards = list(pool.map(lambda _: view.render(editing=False), range(50)))
        assert all(point in board.items and board.version == store.version() for board in boards)
    assert reads == [1, 2]


def test_editors_and_visitors_get_different_items(tmp_path: Path) -> None:
    """Only editors can erase items, whoever looked first."""
    store = BoardStore(tmp_path / "board.sqlite3")
    store.add(new_stroke(points="1,1", colour=""))
    view = BoardView(store)
    for _ in range(2):
        assert "<a " in view.render(editing=True).items
        assert "<a " not in view.render(editing=False).items
