"""Unit tests for :mod:`website.blackboard.admin`."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from website.blackboard.admin import main
from website.blackboard.board import new_stroke
from website.blackboard.store import DATABASE_NAME, BoardStore
from website.config import get_settings


@pytest.fixture(autouse=True)
def _data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Point the command at a temporary directory."""
    monkeypatch.setenv("WEBSITE_DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def board(tmp_path: Path) -> BoardStore:
    """A board with two items."""
    store = BoardStore(tmp_path / DATABASE_NAME)
    for _ in range(2):
        store.add(new_stroke(points="1,1", colour=""))
    return store


def test_clear_without_asking(board: BoardStore, capsys: pytest.CaptureFixture[str]) -> None:
    """``--yes`` clears straight away and reports how much was removed (FR-019)."""
    main(["clear", "--yes"])
    assert board.read().items == ()
    assert "Removed 2 items." in capsys.readouterr().out


@pytest.mark.parametrize(("answer", "left"), [("y", 0), ("YES", 0), ("", 2), ("n", 2)])
def test_clear_asks_first(
    board: BoardStore, monkeypatch: pytest.MonkeyPatch, answer: str, left: int
) -> None:
    """Without ``--yes`` the owner must confirm, having seen how much will go."""
    questions: list[str] = []
    monkeypatch.setattr("builtins.input", lambda text: questions.append(text) or answer)
    if left:
        with pytest.raises(SystemExit, match="Nothing was removed"):
            main(["clear"])
    else:
        main(["clear"])
    assert "2 items" in questions[0]
    assert len(board.read().items) == left


def test_missing_board(tmp_path: Path) -> None:
    """A wrong directory is reported rather than filled with a new board."""
    with pytest.raises(SystemExit, match="no board"):
        main(["clear", "--yes"])
    assert list(tmp_path.iterdir()) == []


def test_command_is_required() -> None:
    """Running the tool with nothing to do shows how to use it."""
    with pytest.raises(SystemExit):
        main([])
