"""Browser tests for importing a photo onto the Blackboard."""

import io
import re
from collections.abc import Iterator
from threading import Event
from typing import Final

import numpy as np
import pytest
from PIL import Image
from playwright.sync_api import Browser, BrowserType, FilePayload, Page, Playwright, expect

from tests.blackboard_helpers import sign_in
from tests.photo_samples import encode, paper, simple_photo
from website.blackboard import import_routes
from website.blackboard.board import Item, new_stroke
from website.blackboard.store import BoardStore

_BOARD_URL: Final = re.compile(r"/blackboard(\?notice=imported)?$")
_PREVIEW_URL: Final = re.compile(r"/blackboard/import/[\w-]{40,}$")
_PHOTO: Final[FilePayload] = {
    "name": "photo.png",
    "mimeType": "image/png",
    "buffer": simple_photo(),
}
_TRACING_MS: Final = 30_000  # Generous, for slow test machines.


@pytest.fixture
def before(live_board: BoardStore) -> Item:
    """Something already on the board."""
    return live_board.add(new_stroke(points="100,100 500,100", colour="green"))


@pytest.fixture
def visitor_page(browser: Browser, base_url: str, live_board: BoardStore) -> Iterator[Page]:
    """The board, opened by someone who has not signed in."""
    del live_board  # Requested only so that the board is emptied first.
    context = browser.new_context(base_url=base_url)
    yield context.new_page()
    context.close()


def _choose(page: Page, photo: FilePayload = _PHOTO) -> None:
    """Choose a photo and ask for its preview."""
    page.get_by_label("Choose a photo").set_input_files(photo)
    page.get_by_role("button", name="Preview").click()


def _upload(page: Page, photo: FilePayload = _PHOTO) -> None:
    """Get as far as a photo's preview."""
    page.goto("/blackboard/import")
    _choose(page, photo)
    expect(page.locator("h1")).to_have_text("Check your import", timeout=_TRACING_MS)


@pytest.mark.firefox
def test_replace_the_board(
    editor_page: Page, visitor_page: Page, live_board: BoardStore, before: Item
) -> None:
    """A photo replaces the board for everyone at once, only when accepted (SC-005, SC-006)."""
    visitor_page.goto("/blackboard")
    expect(visitor_page.locator("#board-items .item")).to_have_count(1)
    visitor_page.evaluate(
        """() => {
            window.seen = [];
            new MutationObserver(() => window.seen.push(
                [...document.querySelectorAll("#board-items .item")].map(e => e.id).join()
            )).observe(document.querySelector("#board"), {childList: true, subtree: true});
        }"""
    )
    editor_page.goto("/blackboard")
    editor_page.get_by_role("link", name="Import a photo").click()
    expect(editor_page.locator("h1")).to_have_text("Import a photo")
    _choose(editor_page)
    expect(editor_page).to_have_url(_PREVIEW_URL, timeout=_TRACING_MS)
    expect(editor_page.get_by_role("img", name="Preview of the imported drawing")).to_be_visible()
    assert live_board.read().items == (before,)

    editor_page.get_by_role("button", name="Replace board").click()
    expect(editor_page).to_have_url(_BOARD_URL)
    expect(editor_page.get_by_role("status")).to_have_text("Your photo is on the board.")
    expect(visitor_page.locator("#board-items .item")).to_have_count(2, timeout=3_000)
    imported = live_board.read().items
    assert before not in imported
    old, new = f"item-{before.id}", ",".join(f"item-{item.id}" for item in imported)
    assert set(visitor_page.evaluate("window.seen")) <= {old, new}

    # Imported items are like any others.
    editor_page.locator("html[data-pen=ready]").wait_for(state="attached")
    editor_page.get_by_role("radio", name="Erase", exact=True).check()
    editor_page.locator(".erase").first.focus()
    editor_page.keyboard.press("Enter")
    expect(editor_page.locator("#board-items .item")).to_have_count(1)


@pytest.mark.firefox
def test_progress(editor_page: Page, monkeypatch: pytest.MonkeyPatch) -> None:
    """Progress is shown until the preview appears, and nothing moves (FR-026)."""
    released = Event()
    convert = import_routes._convert

    def wait_first(data: bytes) -> tuple[Item, ...]:
        released.wait(20)
        return convert(data)

    monkeypatch.setattr(import_routes, "_convert", wait_first)
    editor_page.goto("/blackboard/import")
    button = editor_page.get_by_role("button", name="Preview")
    progress = editor_page.get_by_role("progressbar")
    expect(progress).to_be_hidden()
    place = editor_page.get_by_role("link", name="Back to the board").bounding_box()
    _choose(editor_page)
    expect(progress).to_be_visible()
    expect(editor_page.get_by_text("Uploading and tracing your photo.")).to_be_visible()
    expect(button).to_be_disabled()
    assert editor_page.get_by_role("link", name="Back to the board").bounding_box() == place
    released.set()
    expect(editor_page).to_have_url(_PREVIEW_URL, timeout=_TRACING_MS)


def test_cancel(editor_page: Page, live_board: BoardStore, before: Item) -> None:
    """Cancelling goes back to the unchanged board."""
    _upload(editor_page)
    editor_page.get_by_role("button", name="Cancel").click()
    expect(editor_page).to_have_url(_BOARD_URL)
    expect(editor_page.locator("#board-items .item")).to_have_count(1)
    assert live_board.read().items == (before,)


@pytest.mark.firefox
def test_refused_photo(editor_page: Page, live_board: BoardStore, before: Item) -> None:
    """A refusal is explained on the page, where another photo can be tried at once (US4)."""
    editor_page.goto("/blackboard/import")
    _choose(editor_page, {"name": "a.jpg", "mimeType": "image/jpeg", "buffer": b"not a photo"})
    alert = editor_page.get_by_role("alert")
    expect(alert).to_contain_text("That file isn't a photo this page can read.")
    assert live_board.read().items == (before,)
    _choose(editor_page)
    expect(editor_page).to_have_url(_PREVIEW_URL, timeout=_TRACING_MS)


def test_photo_of_paper(editor_page: Page) -> None:
    """Dark writing on paper becomes light writing on the black board (FR-008, FR-009)."""
    photo: FilePayload = {
        "name": "note.jpg",
        "mimeType": "image/jpeg",
        "buffer": encode(paper().picture),
    }
    _upload(editor_page, photo)
    expect(editor_page.locator(".board")).to_have_css("background-color", "rgb(0, 0, 0)")
    strokes = editor_page.locator("#import-preview polyline")
    colours = strokes.evaluate_all("els => els.map(el => getComputedStyle(el).stroke)")
    assert set(colours) == {"rgb(255, 255, 255)", "rgb(116, 192, 252)", "rgb(255, 107, 107)"}
    editor_page.get_by_role("button", name="Replace board").click()
    expect(editor_page.locator("#board-items .item")).to_have_count(len(colours))


@pytest.mark.firefox
def test_no_camera_button_on_a_computer(editor_page: Page) -> None:
    """Computers are offered only their files (006 FR-003)."""
    editor_page.goto("/blackboard/import")
    expect(editor_page.get_by_label("Choose a photo")).to_be_visible()
    expect(editor_page.get_by_label("Take a photo")).to_be_hidden()


@pytest.mark.firefox
def test_no_camera_button_without_the_current_styles(editor_page: Page) -> None:
    """A stylesheet from before an update does not reveal the camera button on a computer."""
    editor_page.route("**/site.css", lambda route: route.fulfill(content_type="text/css", body=""))
    editor_page.goto("/blackboard/import")
    expect(editor_page.get_by_label("Choose a photo")).to_be_visible()
    expect(editor_page.get_by_label("Take a photo")).to_be_hidden()


@pytest.mark.firefox
@pytest.mark.only_browser("firefox")
@pytest.mark.usefixtures("live_board")
def test_camera_button_on_a_phone_with_a_stylus(browser_type: BrowserType, base_url: str) -> None:
    """Firefox calls a screen that also takes a stylus "fine", but it still cannot hover."""
    fine_without_hover = 2
    browser = browser_type.launch(
        firefox_user_prefs={"ui.primaryPointerCapabilities": fine_without_hover}
    )
    context = browser.new_context(base_url=base_url)
    sign_in(context)
    page = context.new_page()
    page.goto("/blackboard/import")
    assert page.evaluate("matchMedia('(pointer: fine) and (hover: none)').matches")
    expect(page.get_by_label("Take a photo")).to_be_visible()
    browser.close()


@pytest.mark.parametrize("device", ["iPhone 15", "Pixel 7"])
@pytest.mark.usefixtures("live_board")
def test_take_a_photo(browser: Browser, base_url: str, playwright: Playwright, device: str) -> None:
    """Phones also offer the camera, whose photos are used the right way up (006 US1)."""
    settings = dict(playwright.devices[device])
    del settings["default_browser_type"]
    context = browser.new_context(**settings, base_url=base_url)
    sign_in(context)
    page = context.new_page()
    page.goto("/blackboard/import")
    expect(page.get_by_label("Choose a photo")).to_be_visible()
    camera = page.get_by_label("Take a photo")
    expect(camera).to_be_visible()

    # Phones store upright photos on their side, with a note of which way up they go.
    upright = np.asarray(Image.open(io.BytesIO(simple_photo())))
    sideways = encode(np.rot90(upright), orientation=6)
    camera.set_input_files({"name": "image.jpg", "mimeType": "image/jpeg", "buffer": sideways})
    page.get_by_role("button", name="Preview").click()
    expect(page).to_have_url(_PREVIEW_URL, timeout=_TRACING_MS)
    lines = page.locator("#import-preview polyline")
    points = [line.get_attribute("points") or "" for line in lines.all()]
    assert len(points) == 2
    for line in points:
        xs, ys = zip(*(map(int, point.split(",")) for point in line.split()), strict=True)
        assert max(xs) - min(xs) > 10 * (max(ys) - min(ys))
    context.close()


def test_without_javascript(
    browser: Browser, base_url: str, live_board: BoardStore, before: Item
) -> None:
    """Everything works with scripts turned off (FR-025)."""
    context = browser.new_context(base_url=base_url, java_script_enabled=False)
    sign_in(context)
    page = context.new_page()
    page.goto("/blackboard")
    page.get_by_role("link", name="Import a photo").click()
    _choose(page)
    page.get_by_role("button", name="Replace board").click()
    expect(page.get_by_text("Your photo is on the board.")).to_be_visible()
    items = live_board.read().items
    assert len(items) == 2
    assert before not in items
    context.close()
