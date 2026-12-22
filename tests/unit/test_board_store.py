"""Unit tests for :mod:`website.blackboard.store`."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from typing import Final

import pytest

from website.blackboard.board import MAX_ITEMS, Item, new_stroke
from website.blackboard.store import BoardStore

# The tables as they were before drawings had a thickness.
_OLD_TABLES: Final = """
CREATE TABLE stroke (
    id INTEGER PRIMARY KEY AUTOINCREMENT, colour TEXT NOT NULL, points TEXT NOT NULL
);
CREATE TABLE board (
    only_row INTEGER PRIMARY KEY CHECK (only_row = 1), version INTEGER NOT NULL
);
INSERT INTO board VALUES (1, 7);
INSERT INTO stroke (colour, points) VALUES ('red', '10,20 30,40'), ('blue', '5,5');
"""


@pytest.fixture
def path(tmp_path: Path) -> Path:
    """Database path inside a directory that does not exist yet."""
    return tmp_path / "nested" / "board.sqlite3"


@pytest.fixture
def store(path: Path) -> BoardStore:
    """An empty store."""
    return BoardStore(path)


def _stroke(points: str = "10,20 30,40", colour: str = "red") -> Item:
    """Build an item that is not stored yet."""
    return new_stroke(points=points, colour=colour)


def test_starts_empty(store: BoardStore) -> None:
    """A new board has no items and is at version 0."""
    board = store.read()
    assert board.version == store.version() == 0
    assert board.items == ()


def test_add_and_read_back(store: BoardStore) -> None:
    """Items get increasing ids and are read back in drawing order, unchanged."""
    first, second = store.add(_stroke()), store.add(_stroke("5,5", "blue"))
    assert first.id < second.id
    board = store.read()
    assert board.items == (first, second)
    assert first == replace(_stroke(), id=first.id)
    assert second == replace(_stroke("5,5", "blue"), id=second.id)
    assert board.version == store.version() == 2


def test_remove(store: BoardStore) -> None:
    """Removing deletes only the given item."""
    first, second = store.add(_stroke()), store.add(_stroke())
    assert store.remove(first.id)
    assert store.read().items == (second,)


def test_missing_items_are_reported(store: BoardStore) -> None:
    """Removing an item that has gone changes nothing."""
    item = store.add(_stroke())
    store.remove(item.id)
    version = store.version()
    for missing in (item.id, 10**30):
        assert not store.remove(missing)
    assert store.version() == version


def test_oldest_items_go_when_full(store: BoardStore) -> None:
    """Adding to a full board removes the oldest item first (FR-016)."""
    store.replace([_stroke()] * MAX_ITEMS)
    items = store.read().items
    assert len(items) == MAX_ITEMS
    newest = store.add(_stroke("1,1"))
    assert store.read().items == (*items[1:], newest)


def test_thickness_is_kept(store: BoardStore) -> None:
    """Items keep their own thickness."""
    items = [store.add(replace(_stroke(), thickness=thickness)) for thickness in (1, 6, 40)]
    assert store.read().items == tuple(items)


def test_replace(store: BoardStore) -> None:
    """Replacing swaps everything as one change, in order, with new ids."""
    last = [store.add(_stroke()) for _ in range(3)][-1]
    new = [replace(_stroke("5,5", "blue"), thickness=20), _stroke("1,1")]
    store.replace(new)
    board = store.read()
    assert [replace(item, id=0) for item in board.items] == new
    assert min(item.id for item in board.items) > last.id
    assert board.version == 4


def test_failed_replace_changes_nothing(store: BoardStore) -> None:
    """If the new items cannot all be stored, the old board remains (FR-018)."""
    store.add(_stroke())
    before = store.read()
    with pytest.raises(ValueError, match="2001"):
        store.replace([_stroke()] * (MAX_ITEMS + 1))
    broken = replace(_stroke(), thickness=None)
    with pytest.raises(sqlite3.IntegrityError):
        store.replace([_stroke(), broken])
    assert store.read() == before


def test_old_boards_are_upgraded(path: Path) -> None:
    """Drawings made before thickness existed are kept and look the same (FR-015)."""
    path.parent.mkdir()
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript(_OLD_TABLES)
    expected = (replace(_stroke(), id=1), replace(_stroke("5,5", "blue"), id=2))
    for _ in range(2):
        board = BoardStore(path).read()
        assert board.items == expected
        assert board.version == 7


def test_clear(store: BoardStore) -> None:
    """Clearing removes everything, counts as a change, and never reuses ids."""
    last = [store.add(_stroke()) for _ in range(3)][-1]
    assert store.clear() == 3
    assert store.read().items == ()
    assert store.version() == 4
    assert store.add(_stroke()).id > last.id


def test_items_survive_a_restart(store: BoardStore, path: Path) -> None:
    """A new store on the same file has the same board (FR-015)."""
    item = store.add(_stroke())
    assert BoardStore(path).read() == store.read()
    assert store.read().items == (item,)


def test_concurrent_changes_are_all_kept(store: BoardStore) -> None:
    """Simultaneous editors never lose each other's items."""
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(lambda n: store.add(_stroke(f"{n},{n}")), range(200)))
    board = store.read()
    assert len(board.items) == 200
    assert board.version == 200
