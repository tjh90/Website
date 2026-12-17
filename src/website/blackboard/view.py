"""Shared rendering of the Blackboard."""

from dataclasses import dataclass
from threading import Lock
from typing import Final

from markupsafe import Markup

from website.blackboard.store import BoardStore
from website.templating import templates

_NOT_RENDERED: Final = -1


@dataclass(frozen=True, slots=True)
class RenderedBoard:
    """The board's items as markup.

    Attributes:
        version: The version of the board shown.
        items: The contents of ``#board-items``.
    """

    version: int
    items: Markup


class BoardView:
    """Renders each version of the board once, however many people are watching.

    Everyone with the page open asks for the board soon after each change. Rendering a full board
    for each of them would delay the change for everyone.
    """

    def __init__(self, store: BoardStore) -> None:
        """Create the view.

        Args:
            store: The board to show.
        """
        self._store = store
        self._lock = Lock()
        empty = RenderedBoard(_NOT_RENDERED, Markup())
        self._latest = {False: empty, True: empty}

    def render(self, *, editing: bool) -> RenderedBoard:
        """Get the current board.

        Args:
            editing: Whether the items can be erased.

        Returns:
            The board, rendered if it has changed since the last call.
        """
        with self._lock:  # Others wait for the same result instead of repeating the work.
            if self._latest[editing].version != self._store.version():
                board = self._store.read()
                markup = templates.get_template("blackboard/_items.html").render(
                    items=board.items, editing=editing
                )
                self._latest[editing] = RenderedBoard(
                    board.version,
                    Markup(markup),  # noqa: S704 - the template escapes its values
                )
            return self._latest[editing]
