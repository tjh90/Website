"""Unit tests for :mod:`website.blackboard.previews`."""

import time

import pytest

from website.blackboard.board import new_stroke
from website.blackboard.previews import LIFETIME_SECONDS, Preview, Previews

_ITEMS = (new_stroke(points="1,1 2,2", colour=""),)
_ME, _OTHER = "a@example.com", "b@example.com"


@pytest.fixture
def previews() -> Previews:
    """Previews that last as long as on the site."""
    return Previews()


def _wait_until_gone(previews: Previews, preview: Preview) -> None:
    """Wait for a preview to expire."""
    deadline = time.monotonic() + 5
    while previews.get(preview.token, preview.email):
        assert time.monotonic() < deadline
        time.sleep(0.01)


def test_only_its_editor_can_use_it(previews: Previews) -> None:
    """A preview needs both the right token and the right person (FR-017)."""
    mine, other = previews.add(_ME, _ITEMS), previews.add(_OTHER, _ITEMS)
    assert mine.token != other.token
    assert len(mine.token) >= 40
    assert previews.get(mine.token, _ME) == mine
    for token, email in ((mine.token, _OTHER), (other.token, _ME), ("", _ME), ("é", _ME)):
        assert previews.get(token, email) is None
        assert previews.take(token, email) is None
    assert previews.get(mine.token, _ME) == mine


def test_used_once(previews: Previews) -> None:
    """Taking a preview removes it, unless it is put back."""
    preview = previews.add(_ME, _ITEMS)
    assert previews.take(preview.token, _ME) == preview
    assert previews.take(preview.token, _ME) is None
    previews.put_back(preview)
    assert previews.take(preview.token, _ME) == preview


def test_newer_one_wins(previews: Previews) -> None:
    """An editor has only their latest preview."""
    old = previews.add(_ME, _ITEMS)
    new = previews.add(_ME, _ITEMS)
    assert previews.get(old.token, _ME) is None
    previews.put_back(old)
    assert previews.get(new.token, _ME) == new


def test_expiry() -> None:
    """Previews are discarded after an hour, also if put back."""
    assert LIFETIME_SECONDS == 3600
    previews = Previews(lifetime=0.05)
    preview = previews.add(_ME, _ITEMS)
    _wait_until_gone(previews, preview)
    previews.put_back(preview)
    _wait_until_gone(previews, preview)
