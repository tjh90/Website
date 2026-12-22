"""Integration tests for the Blackboard's page and changes (contracts/http.md)."""

import re
from pathlib import Path
from typing import Final

import pytest
from fastapi.testclient import TestClient

from tests.blackboard_helpers import EDITOR, cookie_header
from website.app import create_app
from website.blackboard.auth import SESSION_LIFETIME
from website.blackboard.board import Colour, Item, new_stroke
from website.blackboard.store import BoardStore
from website.config import Settings

_SAME_SITE: Final = {"Sec-Fetch-Site": "same-origin"}
_BOARD: Final = {"board-items", "board-poller"}
_PALETTE: Final = [c.value for c in Colour]


def _stroke(points: str = "10,20 30,40", colour: str = "blue") -> Item:
    """Build an item."""
    return new_stroke(points=points, colour=colour)


def _fragments(html: str) -> set[str]:
    """Ids of the out-of-band fragments in an htmx response."""
    tags = re.findall(r"<[^>]*\bhx-swap-oob=[^>]*>", html)
    return {m for tag in tags for m in re.findall(r'\bid="([^"]+)"', tag)}


def _status(html: str) -> str:
    """The message in the status line."""
    match = re.search(r'<p id="board-status"[^>]*>(.*?)</p>', html, re.DOTALL)
    assert match
    return match[1]


def _controls(html: str) -> list[str]:
    """The names of the toolbar's controls, apart from signing in and out."""
    tools = html[html.index('id="tools"') : html.index('class="toolbar-messages"')]
    return re.findall(r'<(?:input|button|a)\b[^>]*\baria-label="([^"]+)"', tools)


# Viewing


def test_empty_page(client: TestClient) -> None:
    """Anyone can open the board, and visitors get nothing that changes it (FR-001)."""
    response = client.get("/blackboard")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers
    html = response.text
    assert re.search(r"<h1[^>]*>Blackboard</h1>", html)
    assert 'id="board-items"' in html
    assert 'id="board-poller"' in html
    board = html[html.index('class="blackboard"') :]
    for editor_only in ("<form", "pen-layer", "blackboard-pen/start.js", "style="):
        assert editor_only not in board


def test_head(client: TestClient) -> None:
    """HEAD is answered like GET, without a body."""
    response = client.head("/blackboard")
    assert response.status_code == 200
    assert response.text == ""


def test_items_are_shown_to_visitors(client: TestClient, board: BoardStore) -> None:
    """Items appear in order, in their colours, and cannot be erased."""
    first, second = board.add(_stroke()), board.add(_stroke("5,6", "red"))
    html = client.get("/blackboard").text
    assert f'<g id="item-{first.id}" class="item ink-blue">' in html
    assert 'aria-label="Blue drawing" points="10,20 30,40"' in html
    # A dot repeats its point, because a line needs two.
    assert 'aria-label="Red drawing" points="5,6 5,6"' in html
    assert html.index(f"item-{first.id}") < html.index(f"item-{second.id}")
    assert "/erase" not in html[html.index('id="board"') :]


def test_editor_page(editor_client: TestClient, board: BoardStore) -> None:
    """Editors get the drawing module, their address and items they can erase (FR-011)."""
    item = board.add(_stroke())
    html = editor_client.get("/blackboard").text
    assert f"signed in as {EDITOR}" in html
    assert 'id="pen-layer"' in html
    assert "/static/blackboard-pen/start.js" in html
    assert 'aria-label="Erase blue drawing"' in html
    assert f'hx-post="/blackboard/items/{item.id}/erase"' in html
    assert f'<use class="hit" href="#line-{item.id}"/>' in html
    assert "style=" not in html[html.index('class="blackboard"') :]


def test_toolbar_is_the_same_for_everyone(client: TestClient, editor_client: TestClient) -> None:
    """Visitors see every control that editors do, disabled (FR-012)."""
    visitor, editor = (c.get("/blackboard").text for c in (client, editor_client))
    tools = ["Draw", "Erase", "Erase everything", "Import a photo"]
    names = [*tools, *(name.capitalize() for name in _PALETTE)]
    assert _controls(visitor) == _controls(editor) == names
    assert len(re.findall(r"<fieldset[^>]* disabled>", visitor)) == 2
    assert not re.search(r"<fieldset[^>]* disabled>", editor)
    assert 'aria-label="Sign in with Google to edit"' in visitor


def test_colour_choices(editor_client: TestClient) -> None:
    """The palette is offered in order, with white chosen (FR-009)."""
    html = editor_client.get("/blackboard").text
    radios = re.findall(r'name="colour" value="(\w+)"([^>]*)>', html)
    assert [value for value, _ in radios] == _PALETTE
    assert [value for value, rest in radios if "checked" in rest] == ["white"]


def test_unknown_notice_is_ignored(client: TestClient) -> None:
    """Text from the address is never displayed."""
    html = client.get("/blackboard", params={"notice": "pwned"}).text
    assert "pwned" not in html
    assert _status(html) == ""


# Live updates


@pytest.mark.parametrize("version", ["0", "", "x", "99", "-1"])
def test_live_update(client: TestClient, board: BoardStore, version: str) -> None:
    """An out-of-date page gets the board, and any message it shows is left alone."""
    board.add(_stroke())
    response = client.get("/blackboard/board", params={"version": version})
    assert response.status_code == 200
    assert _fragments(response.text) == _BOARD
    assert "version=1" in response.text


def test_live_update_when_current(client: TestClient, board: BoardStore) -> None:
    """An up-to-date page gets an empty answer."""
    board.add(_stroke())
    response = client.get("/blackboard/board?version=1")
    assert response.status_code == 204
    assert response.content == b""
    assert response.headers["cache-control"] == "no-store"


# Drawing


@pytest.mark.parametrize("colour", _PALETTE)
def test_add_stroke(editor_client: TestClient, board: BoardStore, colour: str) -> None:
    """The drawing module gets the new item's id, and the item keeps its colour."""
    form = {"points": "1,2 3,4", "colour": colour}
    response = editor_client.post("/blackboard/strokes", data=form)
    assert response.status_code == 201
    assert response.headers["content-type"].startswith("text/plain")
    (item,) = board.read().items
    assert response.text == str(item.id)
    assert (item.colour, item.points) == (colour, ((1, 2), (3, 4)))
    assert f'class="item ink-{colour}"' in editor_client.get("/blackboard").text


@pytest.mark.parametrize("form", [{}, {"points": "1"}, {"points": "1,1", "colour": "x"}])
def test_refused_stroke(editor_client: TestClient, board: BoardStore, form: dict[str, str]) -> None:
    """Unacceptable strokes are refused with a plain message."""
    response = editor_client.post("/blackboard/strokes", data=form)
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("text/plain")
    assert response.text
    assert board.version() == 0


# Erasing


def test_erase(editor_client: TestClient, board: BoardStore) -> None:
    """Erasing removes only the chosen item."""
    item, other = board.add(_stroke()), board.add(_stroke())
    response = editor_client.post(f"/blackboard/items/{item.id}/erase")
    assert response.status_code == 200
    assert _fragments(response.text) == _BOARD | {"board-status"}
    assert _status(response.text) == "Erased."
    assert f'"item-{item.id}"' not in response.text
    assert board.read().items == (other,)


def test_erasing_twice(editor_client: TestClient, board: BoardStore) -> None:
    """Erasing something that has gone says so and changes nothing (FR-013)."""
    item = board.add(_stroke())
    board.remove(item.id)
    version = board.version()
    for missing in (item.id, 10**30):
        response = editor_client.post(f"/blackboard/items/{missing}/erase")
        assert response.status_code == 404
        assert _fragments(response.text) == _BOARD | {"board-status"}
        assert "already been erased" in _status(response.text)
    assert board.version() == version


def test_erase_all(editor_client: TestClient, board: BoardStore) -> None:
    """Everything can be erased at once, even if nothing is there."""
    board.add(_stroke())
    board.add(_stroke())
    for _ in range(2):
        response = editor_client.post("/blackboard/erase-all")
        assert response.status_code == 200
        assert _status(response.text) == "Erased everything."
        assert "<polyline" not in response.text
    assert board.read().items == ()


# Who may change the board


def _change_requests(item: Item) -> list[tuple[str, dict[str, str]]]:
    """Every kind of change, all valid."""
    return [
        ("/blackboard/strokes", {"points": "1,1"}),
        (f"/blackboard/items/{item.id}/erase", {}),
        ("/blackboard/erase-all", {}),
    ]


@pytest.mark.parametrize(
    ("headers", "message"),
    [
        ({}, "Sign in to change the board."),
        (cookie_header("other@example.com"), "Sign in to change the board."),
        (cookie_header(age=SESSION_LIFETIME + 60), "Your sign-in has expired."),
        ({"Cookie": "blackboard=forged"}, "Sign in to change the board."),
    ],
    ids=["visitor", "withdrawn", "expired", "forged"],
)
def test_only_editors_can_change_the_board(
    client: TestClient, board: BoardStore, headers: dict[str, str], message: str
) -> None:
    """Changes sent straight to the server by anyone else are refused (SC-009)."""
    before = board.add(_stroke())
    for url, form in _change_requests(before):
        response = client.post(url, data=form, headers={**headers, **_SAME_SITE})
        assert response.status_code == 401, url
        assert message in response.text, url
    assert board.read().items == (before,)


def test_changes_from_other_sites_are_refused(editor_client: TestClient, board: BoardStore) -> None:
    """Another site cannot use an editor's session (FR-021)."""
    before = board.add(_stroke())
    for url, form in [*_change_requests(before), ("/blackboard/sign-out", {})]:
        response = editor_client.post(url, data=form, headers={"Sec-Fetch-Site": "cross-site"})
        assert response.status_code == 403, url
    assert board.read().items == (before,)


def test_without_sign_in_configured_nobody_can_edit(tmp_path: Path) -> None:
    """A site without sign-in settings shows the same toolbar with everything disabled."""
    with TestClient(create_app(Settings(revision=None, data_dir=tmp_path))) as client:
        html = client.get("/blackboard", headers=cookie_header()).text
        assert "/blackboard/sign-in" not in html
        assert re.search(r"<button[^>]* disabled aria-label=\"Sign-in isn't set up\"", html)
        assert 'id="pen-layer"' not in html
        assert client.get("/blackboard/sign-in").status_code == 404
        assert client.get("/blackboard/sign-in/callback").status_code == 404
        assert client.post("/blackboard/sign-out", headers=_SAME_SITE).status_code == 404
        assert client.post("/blackboard/erase-all", headers=_SAME_SITE).status_code == 401
