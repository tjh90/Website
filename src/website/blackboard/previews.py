"""Imported drawings that are waiting to be accepted. No web imports."""

import secrets
from dataclasses import dataclass
from threading import Lock, Timer
from typing import Final

from website.blackboard.board import Item

LIFETIME_SECONDS: Final = 3600.0


@dataclass(frozen=True, slots=True)
class Preview:
    """An imported drawing that is not on the board yet.

    Attributes:
        token: Identifies it in addresses; cannot be guessed.
        email: The editor who imported it. Nobody else may see or use it.
        items: The drawing.
    """

    token: str
    email: str
    items: tuple[Item, ...]


class Previews:
    """The latest preview of each editor, kept in memory for a limited time.

    Can be used from any thread. Restarting the site discards every preview.
    """

    def __init__(self, lifetime: float = LIFETIME_SECONDS) -> None:
        """Start without any previews.

        Args:
            lifetime: How long to keep each one, in seconds.
        """
        self._lifetime = lifetime
        self._lock = Lock()
        self._waiting: dict[str, tuple[Preview, Timer]] = {}

    def add(self, email: str, items: tuple[Item, ...]) -> Preview:
        """Keep a new preview, instead of any that the editor already had.

        Args:
            email: The editor's address.
            items: The drawing.

        Returns:
            The preview.
        """
        preview = Preview(secrets.token_urlsafe(), email, items)
        with self._lock:
            self._remove(email)
            self._keep(preview)
        return preview

    def get(self, token: str, email: str) -> Preview | None:
        """Look at a preview.

        Args:
            token: The preview's token.
            email: The address of the editor asking.

        Returns:
            The preview, or ``None`` if it has gone or belongs to someone else.
        """
        with self._lock:
            return self._find(token, email)

    def take(self, token: str, email: str) -> Preview | None:
        """Take a preview out, so that it can be used only once.

        Args:
            token: The preview's token.
            email: The address of the editor asking.

        Returns:
            The preview, or ``None`` if it has gone or belongs to someone else.
        """
        with self._lock:
            preview = self._find(token, email)
            if preview is not None:
                self._remove(email)
            return preview

    def put_back(self, preview: Preview) -> None:
        """Return a preview that was taken but could not be used.

        Args:
            preview: The preview. It is dropped if the editor has a newer one.
        """
        with self._lock:
            if preview.email not in self._waiting:
                self._keep(preview)

    def _find(self, token: str, email: str) -> Preview | None:
        """Find a preview. The lock must be held.

        Args:
            token: The preview's token.
            email: The address of the editor asking.

        Returns:
            The preview, if that editor has it.
        """
        preview, _ = self._waiting.get(email, (None, None))
        if preview is None or not secrets.compare_digest(preview.token.encode(), token.encode()):
            return None
        return preview

    def _keep(self, preview: Preview) -> None:
        """Store a preview and start its time limit. The lock must be held.

        Args:
            preview: The preview.
        """
        timer = Timer(self._lifetime, self.take, (preview.token, preview.email))
        timer.daemon = True
        timer.start()
        self._waiting[preview.email] = (preview, timer)

    def _remove(self, email: str) -> None:
        """Forget an editor's preview, if there is one. The lock must be held.

        Args:
            email: The editor's address.
        """
        _, timer = self._waiting.pop(email, (None, None))
        if timer is not None:
            timer.cancel()
