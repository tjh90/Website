"""Unit tests for :mod:`website.blackboard.store`."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest

from website.blackboard.board import MAX_ITEMS, Item, new_stroke
from website.blackboard.store import BoardStore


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
    items = [store.add(_stroke()) for _ in range(MAX_ITEMS)]
    assert len(store.read().items) == MAX_ITEMS
    newest = store.add(_stroke("1,1"))
    assert store.read().items == (*items[1:], newest)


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
