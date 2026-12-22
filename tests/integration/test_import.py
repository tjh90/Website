"""Integration tests for importing a photo (specs/005-blackboard-photo-import/contracts/http.md)."""

import re
import sqlite3
import tempfile
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from typing import Final

import anyio
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx2 import Response
from starlette.types import Message

from tests.blackboard_helpers import cookie_header, session_cookie
from tests.photo_samples import encode, simple_photo
from website.blackboard import auth, import_routes, tracing
from website.blackboard.auth import SESSION_LIFETIME
from website.blackboard.board import Colour, Item, new_stroke
from website.blackboard.store import BoardStore

_PATH: Final = "/blackboard/import"
_SAME_SITE: Final = {"Sec-Fetch-Site": "same-origin"}
_TOO_LARGE: Final = "That photo is too large. Choose one of up to 20 MB and 50 megapixels."
_DAMAGED: Final = "That photo is damaged and can't be read. Try taking or saving it again."
_UNSUPPORTED: Final = "That file isn't a photo this page can read. Choose a JPEG, PNG or WebP."
_NOTHING: Final = "No writing or drawing was found in that photo. Try a closer or better-lit one."
_TOO_DETAILED: Final = (
    "There's too much detail in that photo for the board. Crop it to a smaller area and try again."
)


@pytest.fixture
def before(board: BoardStore) -> Item:
    """Something already on the board."""
    return board.add(new_stroke(points="10,20 30,40", colour="green"))


def _upload(client: TestClient, data: bytes | None = None, name: str = "photo.png") -> Response:
    """Send a photo."""
    return client.post(_PATH, files={"photo": (name, simple_photo() if data is None else data)})


def _preview(client: TestClient) -> str:
    """Send a photo that is accepted, and get the address of its preview."""
    response = _upload(client)
    assert response.status_code == 303, response.text
    return response.headers["location"]


def _message(html: str) -> str:
    """The message on the upload or preview page."""
    match = re.search(r'<p id="import-status"[^>]* role="alert">(.*?)</p>', html, re.DOTALL)
    assert match
    return match[1].replace("&#39;", "'")


def test_whole_flow(editor_client: TestClient, board: BoardStore, before: Item) -> None:
    """A photo is previewed, and replaces the board only when accepted (FR-016, FR-018)."""
    page = editor_client.get(_PATH)
    assert page.status_code == 200
    assert 'enctype="multipart/form-data"' in page.text
    assert """hx-config='{"timeout":"5m"}'""" in page.text
    assert _message(page.text) == ""

    location = _preview(editor_client)
    assert re.fullmatch(rf"{_PATH}/[\w-]{{40,}}", location)
    preview = editor_client.get(location)
    assert preview.status_code == 200
    assert "Replacing removes everything on the board" in preview.text
    assert 'aria-label="Preview of the imported drawing"' in preview.text
    assert "/erase" not in preview.text
    ids = re.findall(r'\bid="([^"]+)"', preview.text)
    assert len(ids) == len(set(ids))
    assert board.read().items == (before,)

    done = editor_client.post(f"{location}/replace")
    assert (done.status_code, done.headers["location"]) == (303, "/blackboard?notice=imported")
    after = board.read()
    assert after.version == 2
    assert [item.colour for item in after.items] == [Colour.WHITE, Colour.RED]
    assert [item.thickness for item in after.items] == pytest.approx([10, 26], abs=1)
    shown = re.findall(r'points="([^"]+)"', preview.text)
    now = editor_client.get(done.headers["location"]).text
    assert shown == re.findall(r'points="([^"]+)"', now)
    assert "Your photo is on the board." in now
    for response in (page, preview, editor_client.get(_PATH, params={"notice": "preview-gone"})):
        assert response.headers["cache-control"] == "no-store"


def test_cancel(editor_client: TestClient, board: BoardStore, before: Item) -> None:
    """Cancelling discards the preview and keeps the board."""
    location = _preview(editor_client)
    for _ in range(2):
        response = editor_client.post(f"{location}/cancel")
        assert (response.status_code, response.headers["location"]) == (303, "/blackboard")
    assert board.read().items == (before,)
    assert editor_client.get(location).headers["location"] == f"{_PATH}?notice=preview-gone"


def test_unusable_previews(
    editor_client: TestClient,
    app: FastAPI,
    board: BoardStore,
    before: Item,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unknown, used, replaced and other people's previews are all refused alike (FR-017)."""
    other = "other@example.com"
    settings = app.state.settings
    monkeypatch.setattr(settings, "blackboard_editors", settings.blackboard_editors | {other})
    with TestClient(
        app, base_url="https://testserver", headers=_SAME_SITE, follow_redirects=False
    ) as second:
        second.cookies.set(
            auth.SESSION_COOKIE, session_cookie(other), "testserver.local", auth.SESSION_PATH
        )
        theirs = _preview(second)
        superseded = _preview(editor_client)
        used = _preview(editor_client)
        assert editor_client.post(f"{used}/replace").status_code == 303
        version = board.version()
        for location in (theirs, superseded, used, f"{_PATH}/unknown"):
            for response in (
                editor_client.get(location),
                editor_client.post(f"{location}/replace"),
            ):
                assert response.status_code == 303
                assert response.headers["location"] == f"{_PATH}?notice=preview-gone"
        assert second.get(theirs).status_code == 200
    assert board.version() == version
    page = editor_client.get(f"{_PATH}?notice=preview-gone").text
    expected = "That preview has expired or has already been used. Upload the photo again."
    assert _message(page) == expected
    assert _message(editor_client.get(f"{_PATH}?notice=pwned").text) == ""


def test_failed_replacement(
    editor_client: TestClient, board: BoardStore, before: Item, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If saving fails, nothing changes and the editor can try again (FR-018)."""
    location = _preview(editor_client)

    def fail(items: Sequence[Item]) -> None:
        msg = f"disk full, {len(items)} items"
        raise sqlite3.OperationalError(msg)

    with monkeypatch.context() as patch:
        patch.setattr(board, "replace", fail)
        response = editor_client.post(f"{location}/replace")
    assert response.status_code == 500
    expected = "The board couldn't be replaced. Nothing has changed. Please try again."
    assert _message(response.text) == expected
    assert "Replace board" in response.text
    assert board.read().items == (before,)
    assert editor_client.post(f"{location}/replace").headers["location"].endswith("=imported")


# Refused photos


def _blank() -> bytes:
    """Make a photo of nothing."""
    return encode(np.full((90, 120, 3), 40, np.uint8))


def _huge() -> bytes:
    """Make a photo of too many pixels."""
    return encode(np.zeros((5_001, 10_000), np.uint8), "PNG")


@pytest.mark.parametrize(
    ("make", "status", "message"),
    [
        (lambda: b"\0" * (import_routes.MAX_PHOTO_BYTES + 1), 413, _TOO_LARGE),
        (_huge, 413, _TOO_LARGE),
        (lambda: b"\0" * import_routes.MAX_PHOTO_BYTES, 415, _UNSUPPORTED),
        (lambda: b"hello", 415, _UNSUPPORTED),
        (lambda: simple_photo()[:200], 422, _DAMAGED),
        (_blank, 422, _NOTHING),
    ],
    ids=["too-large", "too-many-pixels", "largest", "not-a-photo", "damaged", "blank"],
)
def test_refused_photos(
    editor_client: TestClient,
    board: BoardStore,
    before: Item,
    make: Callable[[], bytes],
    status: int,
    message: str,
) -> None:
    """Each kind of unusable photo is explained, and the board is unchanged (US4)."""
    response = _upload(editor_client, make(), "photo.jpg")
    assert response.status_code == status
    assert _message(response.text) == message
    assert "Replace board" not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert board.read().items == (before,)


def test_too_much_detail(
    editor_client: TestClient, board: BoardStore, before: Item, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A photo that would overfill the board is refused, not cut short (FR-023)."""
    monkeypatch.setattr(tracing, "MAX_ITEMS", 1)
    response = _upload(editor_client)
    assert response.status_code == 422
    assert _message(response.text) == _TOO_DETAILED
    assert board.read().items == (before,)


def test_no_file_chosen(editor_client: TestClient) -> None:
    """Submitting without a file asks for one."""
    empty = {"photo": ("", b"", "application/octet-stream")}
    text = {"photo": (None, b"words")}
    for files in (empty, text, {"other": ("a.jpg", b"x")}):
        response = editor_client.post(_PATH, files=files)
        assert response.status_code == 422
        assert _message(response.text) == "Choose a photo to import."


# Taking a photo (specs/006-mobile-camera-crop)

_EMPTY: Final = ("", b"", "application/octet-stream")


def test_photo_fields(editor_client: TestClient) -> None:
    """The page can ask for the rear camera, or for an existing photo (006 FR-001, FR-002)."""
    page = editor_client.get(_PATH).text
    fields = {
        name: tag
        for tag in re.findall(r'<input[^>]* type="file"[^>]*>', page)
        for name in re.findall(r' name="([^"]+)"', tag)
    }
    assert set(fields) == {"camera", "photo"}
    assert 'capture="environment"' in fields["camera"]
    assert "capture" not in fields["photo"]
    for tag in fields.values():
        assert 'accept="image/jpeg,image/png,image/webp"' in tag
        assert "required" not in tag


@pytest.mark.parametrize(("used", "unused"), [("camera", "photo"), ("photo", "camera")])
def test_either_field(editor_client: TestClient, used: str, unused: str) -> None:
    """A photo is accepted from either field, while browsers send the other one empty."""
    files = {used: ("a.png", simple_photo()), unused: _EMPTY}
    response = editor_client.post(_PATH, files=files)
    assert response.status_code == 303, response.text


def test_neither_field(editor_client: TestClient) -> None:
    """Submitting both fields empty asks for a photo."""
    # Written out, because the test client leaves out empty file names, which browsers send.
    part = '--x\r\nContent-Disposition: form-data; name="{}"; filename=""\r\n\r\n\r\n'
    response = editor_client.post(
        _PATH,
        content=part.format("camera") + part.format("photo") + "--x--\r\n",
        headers={"Content-Type": "multipart/form-data; boundary=x"},
    )
    assert response.status_code == 422
    assert _message(response.text) == "Choose a photo to import."


def test_both_fields(editor_client: TestClient, board: BoardStore, before: Item) -> None:
    """Two photos are refused, rather than guessing which one was meant."""
    photo = ("a.png", simple_photo())
    response = editor_client.post(_PATH, files={"camera": photo, "photo": photo})
    assert response.status_code == 422
    assert _message(response.text) == "Choose one photo, not two."
    assert board.read().items == (before,)


@pytest.mark.parametrize(
    ("data", "status", "message"),
    [
        (b"\0" * (import_routes.MAX_PHOTO_BYTES + 1), 413, _TOO_LARGE),
        (b"hello", 415, _UNSUPPORTED),
        (simple_photo()[:200], 422, _DAMAGED),
    ],
    ids=["too-large", "not-a-photo", "damaged"],
)
def test_refused_camera_photos(
    editor_client: TestClient, data: bytes, status: int, message: str
) -> None:
    """Photos from the camera are checked like any others (006 FR-004)."""
    files = {"camera": ("a.jpg", data), "photo": _EMPTY}
    response = editor_client.post(_PATH, files=files)
    assert response.status_code == status
    assert _message(response.text) == message


# Cropping (specs/006-mobile-camera-crop)


def _crop(client: TestClient, area: dict[str, str]) -> Response:
    """Send a photo with the area to use."""
    return client.post(_PATH, files={"photo": ("a.png", simple_photo())}, data=area)


def test_crop_controls(editor_client: TestClient) -> None:
    """The sliders that hold the area start with the whole photo (006 FR-007)."""
    tags = re.findall(r'<input[^>]* type="range"[^>]*>', editor_client.get(_PATH).text)
    values = {}
    for tag in tags:
        assert 'min="0" max="100" step="0.5"' in tag
        field = dict(re.findall(r'(\w+)="([^"]*)"', tag))
        values[field["name"]] = field["value"]
    assert values == {"left": "0", "top": "0", "right": "100", "bottom": "100"}


@pytest.mark.parametrize(
    ("area", "colours"),
    [
        ({}, [Colour.WHITE, Colour.RED]),
        ({"left": "0", "top": "0", "right": "100", "bottom": "100"}, [Colour.WHITE, Colour.RED]),
        ({"bottom": "44.5"}, [Colour.WHITE]),
        ({"top": "44.5", "right": "80"}, [Colour.RED]),
    ],
    ids=["no-fields", "whole", "top", "bottom"],
)
def test_crop(
    editor_client: TestClient, board: BoardStore, area: dict[str, str], colours: list[Colour]
) -> None:
    """Only marks inside the area are imported (006 SC-003)."""
    response = _crop(editor_client, area)
    assert response.status_code == 303, response.text
    editor_client.post(f"{response.headers['location']}/replace")
    assert [item.colour for item in board.read().items] == colours


@pytest.mark.parametrize(
    "area",
    [
        {"left": "x"},
        {"left": ""},
        {"top": "nan"},
        {"right": "inf"},
        {"bottom": "101"},
        {"left": "-1"},
        {"left": "60", "right": "40"},
        {"top": "50", "bottom": "54"},
    ],
    ids=str,
)
def test_refused_crops(
    editor_client: TestClient, board: BoardStore, before: Item, area: dict[str, str]
) -> None:
    """The server checks the area itself (006 FR-009)."""
    response = _crop(editor_client, area)
    assert response.status_code == 422
    assert _message(response.text) == "That crop area can't be used. Choose the photo again."
    assert board.read().items == (before,)


def test_only_editors_can_send_camera_photos(client: TestClient) -> None:
    """The camera field is not a way around signing in (006 FR-004)."""
    files = {"camera": ("a.png", simple_photo())}
    assert client.post(_PATH, files=files, headers=_SAME_SITE).status_code == 401


def test_nothing_is_kept(
    editor_client: TestClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Large uploads pass through a temporary file, which is always deleted (FR-006)."""
    files: list[tempfile.SpooledTemporaryFile[bytes]] = []

    def remember(max_size: int) -> tempfile.SpooledTemporaryFile[bytes]:
        files.append(tempfile.SpooledTemporaryFile(max_size=max_size))  # noqa: SIM115 - the site closes it
        return files[-1]

    monkeypatch.setattr("starlette.formparsers.SpooledTemporaryFile", remember)
    stored = set(app.state.settings.data_dir.iterdir())
    padding = b"\0" * 2_000_000
    for data in (simple_photo() + padding, padding, simple_photo()[:200] + padding):
        _upload(editor_client, data)
    assert len(files) == 3
    assert all(file.closed for file in files)
    assert set(app.state.settings.data_dir.iterdir()) == stored


# Who may import


@pytest.mark.parametrize(
    ("headers", "message"),
    [
        ({}, "Sign in to change the board."),
        (cookie_header("other@example.com"), "Sign in to change the board."),
        (cookie_header(age=SESSION_LIFETIME + 60), "Your sign-in has expired."),
    ],
    ids=["visitor", "withdrawn", "expired"],
)
def test_only_editors_can_import(
    editor_client: TestClient,
    client: TestClient,
    board: BoardStore,
    before: Item,
    headers: dict[str, str],
    message: str,
) -> None:
    """Everyone else is refused, even with the address of a real preview (FR-001)."""
    location = _preview(editor_client)
    for path in (_PATH, location):
        response = client.get(path, headers=headers, follow_redirects=False)
        assert (response.status_code, response.headers["location"]) == (303, "/blackboard")
    for path in (_PATH, f"{location}/replace", f"{location}/cancel"):
        response = client.post(
            path, files={"photo": ("a.png", simple_photo())}, headers={**headers, **_SAME_SITE}
        )
        assert response.status_code == 401
        assert message in _message(response.text)
    assert board.read().items == (before,)
    assert editor_client.get(location).status_code == 200


def test_other_sites_cannot_import(
    editor_client: TestClient, board: BoardStore, before: Item
) -> None:
    """Another site cannot use an editor's session."""
    location = _preview(editor_client)
    for path in (_PATH, f"{location}/replace", f"{location}/cancel"):
        response = editor_client.post(path, headers={"Sec-Fetch-Site": "cross-site"})
        assert response.status_code == 403
    assert board.read().items == (before,)


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"sec-fetch-site": "cross-site"}, 403),
        ({"cookie": ""}, 401),
        ({"content-length": None}, 411),
        ({"content-length": "-1"}, 411),
        ({"content-length": "20065537"}, 413),
    ],
    ids=["other-site", "visitor", "no-length", "bad-length", "too-long"],
)
def test_refused_without_reading(app: FastAPI, changes: dict[str, str | None], status: int) -> None:
    """Uploads that cannot be accepted are refused before they are received."""
    headers: dict[str, str | None] = {
        "host": "testserver",
        "content-type": "multipart/form-data; boundary=x",
        "content-length": "1000",
        "sec-fetch-site": "same-origin",
        "cookie": cookie_header()["Cookie"],
        **changes,
    }
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST",
        "scheme": "https", "path": _PATH, "raw_path": _PATH.encode(), "query_string": b"",
        "root_path": "", "server": ("testserver", 443), "client": ("127.0.0.1", 1),
        "headers": [(k.encode(), v.encode()) for k, v in headers.items() if v is not None],
    }  # fmt: skip
    statuses: list[int] = []

    async def receive() -> Message:
        pytest.fail("The body was read")

    async def send(message: Message) -> None:
        if message["type"] == "http.response.start":
            statuses.append(message["status"])

    # In its own thread, because Playwright leaves an event loop running in the main one.
    with ThreadPoolExecutor(1) as pool:
        pool.submit(anyio.run, app, scope, receive, send).result()
    assert statuses == [status]


def test_thickness_on_the_board(client: TestClient, board: BoardStore) -> None:
    """Only items that differ from the usual thickness say so in the page (FR-013, FR-014)."""
    board.add(new_stroke(points="1,1", colour=""))
    board.add(replace(new_stroke(points="2,2", colour=""), thickness=13))
    items = re.findall(r'<g id="item-\d+"[^>]*>', client.get("/blackboard").text)
    assert ["stroke-width" in item for item in items] == [False, True]
    assert 'stroke-width="13"' in items[1]
