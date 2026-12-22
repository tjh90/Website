"""Browser tests for importing a photo onto the Blackboard."""

import io
import re
from collections.abc import Iterator
from threading import Event
from typing import Final

import numpy as np
import pytest
from PIL import Image
from playwright.sync_api import Browser, BrowserType, FilePayload, Page, Playwright, Route, expect

from tests.blackboard_helpers import sign_in
from tests.photo_samples import encode, paper, simple_photo
from website.blackboard import import_routes
from website.blackboard.board import Item, new_stroke
from website.blackboard.photo import Crop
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

    def wait_first(data: bytes, crop: Crop) -> tuple[Item, ...]:
        released.wait(20)
        return convert(data, crop)

    monkeypatch.setattr(import_routes, "_convert", wait_first)
    editor_page.goto("/blackboard/import")
    button = editor_page.get_by_role("button", name="Preview")
    progress = editor_page.get_by_role("progressbar")
    expect(progress).to_be_hidden()
    editor_page.locator("html[data-pen=ready]").wait_for(state="attached")
    _choose_to_crop(editor_page)
    place = editor_page.get_by_role("link", name="Back to the board").bounding_box()
    button.click()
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


@pytest.mark.usefixtures("live_board")
def test_drag_a_corner_by_touch(browser: Browser, base_url: str, playwright: Playwright) -> None:
    """A finger moves a corner without scrolling the page, and scrolls it elsewhere (006 US2)."""
    settings = dict(playwright.devices["Pixel 7"])
    del settings["default_browser_type"]
    context = browser.new_context(**settings, base_url=base_url)
    sign_in(context)
    page = context.new_page()
    _open_import(page)
    page.get_by_label("Take a photo").set_input_files(_PHOTO)
    expect(page.get_by_role("group", name="Crop")).to_be_visible()
    page.locator(".crop-edges").scroll_into_view_if_needed()
    touch = context.new_cdp_session(page)

    def swipe(x: float, y: float, across: float, down: float) -> float:
        """Move a finger, and measure how far the page scrolled."""
        before = page.evaluate("scrollY")
        send = "Input.dispatchTouchEvent"
        touch.send(send, {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        for step in range(1, 11):
            point = {"x": x + across * step / 10, "y": y + down * step / 10}
            touch.send(send, {"type": "touchMove", "touchPoints": [point]})
        touch.send(send, {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(200)
        return page.evaluate("scrollY") - before

    photo = page.locator("#crop-photo").bounding_box()
    corner = page.locator('[data-corner="top-left"]').bounding_box()
    assert photo
    assert corner
    x, y = corner["x"] + 22, corner["y"] + 22
    assert swipe(x, y, photo["width"] * 0.3, photo["height"] * 0.4) == 0
    assert _area(page) == pytest.approx([30, 40, 100, 100], abs=0.5)
    middle = photo["x"] + photo["width"] / 2, photo["y"] + photo["height"] / 2
    assert swipe(*middle, 0, 100) < 0
    assert _area(page) == pytest.approx([30, 40, 100, 100], abs=0.5)
    context.close()


# Cropping (specs/006-mobile-camera-crop)

_EDGES: Final = ("Left", "Top", "Right", "Bottom")


def _open_import(page: Page) -> None:
    """Open the import page, ready to crop."""
    page.goto("/blackboard/import")
    page.locator("html[data-pen=ready]").wait_for(state="attached")


def _choose_to_crop(page: Page, photo: FilePayload = _PHOTO) -> None:
    """Choose a photo and wait until it can be cropped."""
    page.get_by_label("Choose a photo").set_input_files(photo)
    expect(page.get_by_role("group", name="Crop")).to_be_visible()


def _wait_for_animations(page: Page) -> None:
    """Wait until in-place navigation has finished moving, as it ignores the mouse until then."""
    page.evaluate(
        """async () => {
            for (let i = 0; i < 2; i++) await new Promise(requestAnimationFrame);
            await Promise.allSettled(document.getAnimations().map(a => a.finished));
        }"""
    )


def _area(page: Page) -> list[float]:
    """The area that the sliders hold: left, top, right and bottom."""
    return [float(page.get_by_label(f"{edge} edge").input_value()) for edge in _EDGES]


def _shown_area(page: Page) -> list[float]:
    """The area drawn over the photo, measured on the screen as percentages of the photo."""
    return page.evaluate(
        """() => {
            const photo = document.querySelector("#crop-photo").getBoundingClientRect();
            const middle = corner => {
                const target = document.querySelector(`#crop-${corner}`).getBoundingClientRect();
                const x = target.x + (corner.endsWith("left") ? 32 : 12);
                const y = target.y + (corner.startsWith("top") ? 32 : 12);
                return [100 * (x - photo.x) / photo.width, 100 * (y - photo.y) / photo.height];
            };
            const [topLeft, topRight, bottomLeft, bottomRight] =
                ["top-left", "top-right", "bottom-left", "bottom-right"].map(middle);
            if (Math.abs(topLeft[0] - bottomLeft[0]) + Math.abs(topRight[0] - bottomRight[0])
                + Math.abs(topLeft[1] - topRight[1]) + Math.abs(bottomLeft[1] - bottomRight[1]) > 1)
                throw new Error("Not a rectangle");
            return [...topLeft, ...bottomRight];
        }"""
    )


def _drag(page: Page, corner: str, across: float, down: float) -> None:
    """Drag a corner by a percentage of the photo each way."""
    photo = page.locator("#crop-photo").bounding_box()
    handle = page.locator(f'[data-corner="{corner}"]').bounding_box()
    assert photo
    assert handle
    x, y = handle["x"] + handle["width"] / 2, handle["y"] + handle["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + photo["width"] * across / 100, y + photo["height"] * down / 100, steps=4)
    page.mouse.up()


@pytest.mark.firefox
def test_photo_is_shown_to_crop(editor_page: Page) -> None:
    """A chosen photo is shown the right way up, with all of it selected (006 FR-005, FR-007)."""
    _open_import(editor_page)
    crop = editor_page.get_by_role("group", name="Crop")
    expect(crop).to_be_hidden()
    expect(editor_page.get_by_text("Crop it to the area you want.")).to_be_hidden()
    upright = np.asarray(Image.open(io.BytesIO(simple_photo())))
    sideways = encode(np.rot90(upright), orientation=6)
    _choose_to_crop(
        editor_page, {"name": "image.jpg", "mimeType": "image/jpeg", "buffer": sideways}
    )
    box = editor_page.get_by_role("img", name="The photo to import").bounding_box()
    assert box
    assert box["width"] / box["height"] == pytest.approx(600 / 450, abs=0.01)
    assert _area(editor_page) == [0, 0, 100, 100]
    assert _shown_area(editor_page) == pytest.approx([0, 0, 100, 100], abs=0.5)


@pytest.mark.firefox
@pytest.mark.parametrize(
    ("corner", "across", "down", "expected"),
    [
        ("top-left", 20, 30, [20, 30, 100, 100]),
        ("top-right", -20, 30, [0, 30, 80, 100]),
        ("bottom-left", 20, -30, [20, 0, 100, 70]),
        ("bottom-right", -20, -30, [0, 0, 80, 70]),
    ],
)
def test_drag_a_corner(
    editor_page: Page, corner: str, across: int, down: int, expected: list[float]
) -> None:
    """A corner moves its two edges, and the opposite corner stays still (006 FR-006)."""
    _open_import(editor_page)
    _choose_to_crop(editor_page)
    editor_page.locator("#crop").scroll_into_view_if_needed()
    _drag(editor_page, corner, across, down)
    assert _area(editor_page) == pytest.approx(expected, abs=0.5)
    assert _shown_area(editor_page) == pytest.approx(_area(editor_page), abs=0.5)


@pytest.mark.firefox
def test_crop_limits(editor_page: Page) -> None:
    """Corners stop before the opposite one and at the edge of the photo (006 FR-006)."""
    _open_import(editor_page)
    _choose_to_crop(editor_page)
    _drag(editor_page, "bottom-right", -40, -40)
    _drag(editor_page, "top-left", 90, 90)
    left, top, right, bottom = _area(editor_page)
    assert (right - left, bottom - top) == (5, 5)
    _drag(editor_page, "top-left", -60, -60)
    _drag(editor_page, "bottom-right", 60, 60)
    assert _area(editor_page) == [0, 0, 100, 100]

    # Pressing a corner off its middle does not move it.
    handle = editor_page.locator('[data-corner="top-left"]').bounding_box()
    assert handle
    editor_page.mouse.click(handle["x"] + 35, handle["y"] + 35)
    assert _area(editor_page) == [0, 0, 100, 100]


@pytest.mark.firefox
def test_crop_by_keyboard(editor_page: Page) -> None:
    """Sliders move the corners, within the same limits (006 FR-012)."""
    _open_import(editor_page)
    _choose_to_crop(editor_page)
    editor_page.get_by_label("Left edge").focus()
    editor_page.keyboard.press("ArrowRight")
    editor_page.keyboard.press("ArrowRight")
    editor_page.keyboard.press("Tab")
    expect(editor_page.get_by_label("Top edge")).to_be_focused()
    editor_page.keyboard.press("End")
    editor_page.keyboard.press("Tab")
    editor_page.keyboard.press("Home")
    assert _area(editor_page) == [1, 95, 6, 100]
    assert _shown_area(editor_page) == pytest.approx([1, 95, 6, 100], abs=0.5)


@pytest.mark.firefox
def test_import_a_crop(editor_page: Page) -> None:
    """Only what is inside the area reaches the preview (006 SC-003)."""
    _open_import(editor_page)
    _choose_to_crop(editor_page)
    # Between the two lines of the photo.
    _drag(editor_page, "bottom-left", 0, -55)
    editor_page.get_by_role("button", name="Preview").click()
    expect(editor_page).to_have_url(_PREVIEW_URL, timeout=_TRACING_MS)
    lines = editor_page.locator("#import-preview polyline")
    expect(lines).to_have_count(1)
    expect(lines).to_have_css("stroke", "rgb(255, 255, 255)")


@pytest.mark.firefox
def test_change_the_photo(editor_page: Page) -> None:
    """Another photo starts afresh, and there is never more than one or a crop without one."""
    _open_import(editor_page)
    _choose_to_crop(editor_page)
    _drag(editor_page, "top-left", 20, 20)
    area = _area(editor_page)
    editor_page.set_viewport_size({"width": 500, "height": 900})
    assert _area(editor_page) == area
    assert _shown_area(editor_page) == pytest.approx(area, abs=0.5)

    # The camera's field is hidden on computers, but works the same way.
    editor_page.locator("#camera").set_input_files(_PHOTO)
    expect(editor_page.get_by_label("Choose a photo")).to_have_value("")
    expect(editor_page.get_by_role("group", name="Crop")).to_be_visible()
    assert _area(editor_page) == [0, 0, 100, 100]

    broken: FilePayload = {"name": "a.jpg", "mimeType": "image/jpeg", "buffer": b"not a photo"}
    editor_page.get_by_label("Choose a photo").set_input_files(broken)
    problem = editor_page.get_by_text("This photo can't be shown here")
    expect(problem).to_be_visible()
    expect(editor_page.get_by_role("group", name="Crop")).to_be_hidden()
    editor_page.get_by_role("button", name="Preview").click()
    expect(editor_page.locator("#import-status")).to_contain_text("That file isn't a photo")
    expect(problem).to_be_hidden()

    _choose_to_crop(editor_page)
    _drag(editor_page, "top-left", 20, 20)
    editor_page.reload()
    editor_page.locator("html[data-pen=ready]").wait_for(state="attached")
    expect(editor_page.get_by_role("group", name="Crop")).to_be_hidden()
    assert _area(editor_page) == [0, 0, 100, 100]
    expect(editor_page.get_by_label("Choose a photo")).to_have_value("")


@pytest.mark.firefox
def test_photo_chosen_before_the_module_is_ready(editor_page: Page) -> None:
    """A photo chosen while the page is still loading can be cropped too."""
    waiting: list[Route] = []
    editor_page.route("**/blackboard-pen/pen.js", lambda route: waiting.append(route))
    editor_page.goto("/blackboard/import", wait_until="commit")
    editor_page.get_by_label("Choose a photo").set_input_files(_PHOTO)
    expect(editor_page.get_by_role("group", name="Crop")).to_be_hidden()
    expect(editor_page.get_by_text("Crop it to the area you want.")).to_be_visible()
    waiting[0].continue_()
    expect(editor_page.get_by_role("group", name="Crop")).to_be_visible()


@pytest.mark.firefox
@pytest.mark.parametrize("first", ["/blackboard", "/blackboard/import"])
def test_draw_and_crop_after_following_links(
    editor_page: Page, live_board: BoardStore, first: str
) -> None:
    """Drawing and cropping both work, whichever page was loaded first."""
    editor_page.goto(first)
    editor_page.locator("html[data-pen=ready]").wait_for(state="attached")
    if first == "/blackboard":
        editor_page.get_by_role("link", name="Import a photo").click()
        expect(editor_page.locator("h1")).to_have_text("Import a photo")
        _wait_for_animations(editor_page)
    _choose_to_crop(editor_page)
    _drag(editor_page, "top-left", 20, 20)
    assert _area(editor_page) == pytest.approx([20, 20, 100, 100], abs=0.5)

    editor_page.get_by_role("link", name="Back to the board").click()
    expect(editor_page.locator("h1")).to_have_text("Blackboard")
    _wait_for_animations(editor_page)
    editor_page.get_by_role("radio", name="White").check()
    board = editor_page.locator("#board").bounding_box()
    assert board
    editor_page.mouse.move(board["x"] + 100, board["y"] + 100)
    editor_page.mouse.down()
    editor_page.mouse.move(board["x"] + 300, board["y"] + 100, steps=4)
    editor_page.mouse.up()
    expect(editor_page.locator("#board-items .item")).to_have_count(1)
    assert len(live_board.read().items) == 1


def test_without_javascript(
    browser: Browser, base_url: str, live_board: BoardStore, before: Item
) -> None:
    """Everything works with scripts turned off (FR-025)."""
    context = browser.new_context(base_url=base_url, java_script_enabled=False)
    sign_in(context)
    page = context.new_page()
    page.goto("/blackboard")
    page.get_by_role("link", name="Import a photo").click()
    expect(page.get_by_text("Crop it to the area you want.")).to_be_visible()
    expect(page.locator("#crop")).to_be_hidden()
    _choose(page)
    page.get_by_role("button", name="Replace board").click()
    expect(page.get_by_text("Your photo is on the board.")).to_be_visible()
    items = live_board.read().items
    assert len(items) == 2
    assert before not in items
    context.close()
