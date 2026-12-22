"""SQLite storage for the Blackboard."""

import sqlite3
from collections.abc import Generator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final

from website.blackboard.board import (
    MAX_ITEMS,
    PEN_THICKNESS,
    Colour,
    Item,
    format_points,
    parse_points,
)

DATABASE_NAME: Final = "board.sqlite3"

_BUSY_TIMEOUT_SECONDS: Final = 5.0
_MAX_ID: Final = 2**63 - 1
# AUTOINCREMENT: ids of removed items must never be reused, because pages may still refer to them.
_SCHEMA: Final = """
CREATE TABLE IF NOT EXISTS stroke (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    colour TEXT NOT NULL,
    points TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS board (
    only_row INTEGER PRIMARY KEY CHECK (only_row = 1),
    version INTEGER NOT NULL
);
INSERT OR IGNORE INTO board VALUES (1, 0);
"""
# Boards made before drawings had a thickness lack this column, so it is always added separately.
_ADD_THICKNESS: Final = (
    f"ALTER TABLE stroke ADD COLUMN thickness INTEGER NOT NULL DEFAULT {PEN_THICKNESS}"
)
_INSERT: Final = "INSERT INTO stroke (colour, points, thickness) VALUES (?, ?, ?)"

type _Row = tuple[int, str, str, int]


@dataclass(frozen=True, slots=True)
class Board:
    """The board at one moment.

    Attributes:
        version: Number of changes made so far.
        items: Every item, oldest (bottom) first.
    """

    version: int
    items: tuple[Item, ...]


def _to_item(row: _Row) -> Item:
    """Build an item from a database row.

    Args:
        row: The id, colour, points and thickness.

    Returns:
        The item.
    """
    item_id, colour, points, thickness = row
    return Item(item_id, Colour(colour), parse_points(points), thickness)


def _to_values(item: Item) -> tuple[str, str, int]:
    """Get the values to store for an item.

    Args:
        item: The item.

    Returns:
        The parameters of the insert statement.
    """
    return item.colour.value, format_points(item.points), item.thickness


class BoardStore:
    """The shared board, kept in one SQLite file.

    Every operation uses its own connection, so a store can be used from any thread.
    """

    def __init__(self, path: Path) -> None:
        """Open the board, creating it if needed.

        Args:
            path: The database file. Missing directories are created.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        self._path = path
        with closing(self._connect()) as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(_SCHEMA)
        with self._transaction("BEGIN IMMEDIATE") as connection:
            columns = connection.execute("SELECT name FROM pragma_table_info('stroke')")
            if ("thickness",) not in columns.fetchall():
                connection.execute(_ADD_THICKNESS)

    def _connect(self) -> sqlite3.Connection:
        """Open a connection that leaves transactions to the caller.

        Returns:
            The connection, which the caller must close.
        """
        return sqlite3.connect(self._path, timeout=_BUSY_TIMEOUT_SECONDS, isolation_level=None)

    @contextmanager
    def _transaction(self, begin: str) -> Generator[sqlite3.Connection]:
        """Run statements in one transaction, undone if an error occurs.

        Args:
            begin: The statement that starts the transaction.

        Yields:
            The connection to use.
        """
        with closing(self._connect()) as connection:
            connection.execute(begin)
            try:
                yield connection
            except BaseException:
                connection.execute("ROLLBACK")
                raise
            connection.execute("COMMIT")

    @contextmanager
    def _change(self) -> Generator[sqlite3.Connection]:
        """Run a change to the board, counting it in the version if it had any effect.

        Yields:
            The connection to use.
        """
        with self._transaction("BEGIN IMMEDIATE") as connection:
            yield connection
            if connection.total_changes:
                connection.execute("UPDATE board SET version = version + 1")

    def read(self) -> Board:
        """Read the whole board.

        Returns:
            The version and items, from the same moment.
        """
        with self._transaction("BEGIN") as connection:
            (version,) = connection.execute("SELECT version FROM board").fetchone()
            rows = connection.execute(
                "SELECT id, colour, points, thickness FROM stroke ORDER BY id"
            )
            return Board(version, tuple(map(_to_item, rows)))

    def version(self) -> int:
        """Read only the version, to find out cheaply whether the board has changed.

        Returns:
            The number of changes made so far.
        """
        with closing(self._connect()) as connection:
            (version,) = connection.execute("SELECT version FROM board").fetchone()
            return version

    def add(self, item: Item) -> Item:
        """Add an item on top, removing the oldest if the board is full.

        Args:
            item: The item; its id is ignored.

        Returns:
            The item with its new id.
        """
        with self._change() as connection:
            (item_id,) = connection.execute(f"{_INSERT} RETURNING id", _to_values(item)).fetchone()
            connection.execute(
                "DELETE FROM stroke WHERE id <= "
                "(SELECT id FROM stroke ORDER BY id DESC LIMIT 1 OFFSET ?)",
                (MAX_ITEMS,),
            )
        return replace(item, id=item_id)

    def remove(self, item_id: int) -> bool:
        """Remove an item.

        Args:
            item_id: The item's id.

        Returns:
            Whether the item was still on the board.
        """
        if abs(item_id) > _MAX_ID:  # Larger than SQLite can store.
            return False
        with self._change() as connection:
            cursor = connection.execute("DELETE FROM stroke WHERE id = ?", (item_id,))
            return cursor.rowcount > 0

    def replace(self, items: Sequence[Item]) -> None:
        """Replace everything on the board in one step.

        Args:
            items: The new items, bottom first; their ids are ignored.

        Raises:
            ValueError: If there are more than the board can hold. Nothing is changed.
        """
        if len(items) > MAX_ITEMS:
            msg = f"The board can't hold {len(items)} items"
            raise ValueError(msg)
        with self._change() as connection:
            connection.execute("DELETE FROM stroke")
            connection.executemany(_INSERT, map(_to_values, items))

    def clear(self) -> int:
        """Remove every item.

        Returns:
            How many items were removed.
        """
        with self._change() as connection:
            return connection.execute("DELETE FROM stroke").rowcount
