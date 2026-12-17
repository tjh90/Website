"""Browser tests for the Blackboard's drawing module (contracts/pen-module.md)."""

from collections.abc import Iterator
from typing import Final

import pytest
from playwright.sync_api import Browser, ConsoleMessage, Locator, Page, expect

from tests.blackboard_helpers import sign_in
from tests.e2e.theme_helpers import open_drawer
from website.blackboard.board import BOARD_WIDTH, MAX_POINTS, Colour, Item, new_stroke
from website.blackboard.store import BoardStore

_PATH: Final = "/blackboard"
_SHARED_WITHIN: Final = 3_000  # SC-002: other people see a change within 3 seconds.
_TOLERANCE: Final = 2  # Board units lost to rounding.


@pytest.fixture
def pen_page(editor_page: Page) -> Iterator[Page]:
    """The board open and ready to draw on. Fails the test if the browser reports any error."""
    errors: list[str] = []

    def record(message: ConsoleMessage) -> None:
        if message.type == "error" and "Failed to load resource" not in message.text:
            errors.append(message.text)

    editor_page.on("console", record)
    editor_page.on("pageerror", lambda error: errors.append(str(error)))
    _open(editor_page)
    yield editor_page
    assert errors == []


def _open(page: Page) -> None:
    """Open the board with the module running. Draw is chosen from the start."""
    page.goto(_PATH)
    page.locator("html[data-pen=ready]").wait_for(state="attached")


def _choose(page: Page, name: str) -> None:
    """Choose a tool or colour."""
    page.get_by_role("radio", name=name, exact=True).check()


def _at(page: Page, x: float, y: float) -> tuple[float, float]:
    """Turn board units into window coordinates."""
    box = page.locator("#board").bounding_box()
    assert box
    scale = box["width"] / BOARD_WIDTH
    return box["x"] + x * scale, box["y"] + y * scale


def _drag(page: Page, *points: tuple[float, float], release: bool = True) -> None:
    """Draw through the given positions in board units."""
    page.mouse.move(*_at(page, *points[0]))
    page.mouse.down()
    for point in points[1:]:
        page.mouse.move(*_at(page, *point), steps=5)
    if release:
        page.mouse.up()


def _pending(page: Page) -> Locator:
    """Lines that are not saved yet."""
    return page.locator("#pen-layer polyline")


def _wait_for_items(page: Page, board: BoardStore, count: int) -> tuple[Item, ...]:
    """Wait until the board holds a number of items, and return them."""
    for _ in range(100):
        items = board.read().items
        if len(items) == count:
            return items
        page.wait_for_timeout(50)
    pytest.fail(f"Expected {count} items, found {len(board.read().items)}")


def _assert_near(actual: tuple[int, int], expected: tuple[float, float]) -> None:
    """Compare positions, allowing for rounding."""
    assert abs(actual[0] - expected[0]) <= _TOLERANCE, (actual, expected)
    assert abs(actual[1] - expected[1]) <= _TOLERANCE, (actual, expected)


@pytest.mark.firefox
def test_stroke_is_drawn_saved_and_shared(
    pen_page: Page, live_board: BoardStore, browser: Browser, base_url: str
) -> None:
    """The line follows the pointer, and a small screen elsewhere shows the same shape."""
    context = browser.new_context(base_url=base_url, viewport={"width": 360, "height": 640})
    other = context.new_page()
    other.goto(_PATH)
    _choose(pen_page, "Green")
    _drag(pen_page, (100, 100), (300, 200), (500, 100), release=False)
    expect(_pending(pen_page)).to_have_count(1)  # Visible before the button is released.
    expect(_pending(pen_page)).to_have_css("stroke", "rgb(105, 219, 124)")
    assert live_board.read().items == ()
    pen_page.mouse.up()
    (item,) = _wait_for_items(pen_page, live_board, 1)
    assert item.colour is Colour.GREEN
    _assert_near(item.points[0], (100, 100))
    _assert_near(item.points[-1], (500, 100))
    assert max(y for _, y in item.points) >= 198
    expect(_pending(pen_page)).to_have_count(0)
    shape = " ".join(f"{x},{y}" for x, y in item.points)
    for page in (pen_page, other):
        line = page.locator("#board-items polyline")
        expect(line).to_have_attribute("points", shape, timeout=_SHARED_WITHIN)
    context.close()


@pytest.mark.firefox
def test_press_makes_a_dot(pen_page: Page, live_board: BoardStore) -> None:
    """A press without movement leaves a visible dot."""
    pen_page.mouse.click(*_at(pen_page, 200, 300))
    (item,) = _wait_for_items(pen_page, live_board, 1)
    assert len(item.points) == 1
    _assert_near(item.points[0], (200, 300))


def test_only_the_main_button_draws(pen_page: Page, live_board: BoardStore) -> None:
    """The right button opens the browser's menu and draws nothing."""
    pen_page.mouse.click(*_at(pen_page, 200, 300), button="right")
    pen_page.wait_for_timeout(300)
    assert live_board.read().items == ()


@pytest.mark.firefox
def test_stroke_past_the_edge(pen_page: Page, live_board: BoardStore) -> None:
    """A stroke that leaves the board and returns is one stroke within its edges."""
    _drag(pen_page, (60, 400), (-30, 500), (60, 600))
    (item,) = _wait_for_items(pen_page, live_board, 1)
    assert min(x for x, _ in item.points) == 0
    _assert_near(item.points[-1], (60, 600))


@pytest.mark.firefox
def test_release_outside_the_window(pen_page: Page, live_board: BoardStore) -> None:
    """Letting go where the browser cannot see it does not join the next stroke on."""
    _drag(pen_page, (100, 100), (300, 100), release=False)
    pen_page.mouse.move(-50, -50)
    pen_page.mouse.up()
    pen_page.mouse.move(*_at(pen_page, 600, 600), steps=5)
    _drag(pen_page, (600, 600), (700, 600))
    first, second = _wait_for_items(pen_page, live_board, 2)
    assert max(y for _, y in first.points) < 300
    _assert_near(second.points[0], (600, 600))


@pytest.mark.firefox
def test_quick_strokes_keep_their_order(pen_page: Page, live_board: BoardStore) -> None:
    """Strokes drawn faster than they are sent are all saved, in order."""
    for n in range(5):
        _drag(pen_page, (100, 100 + n * 100), (200, 100 + n * 100))
    items = _wait_for_items(pen_page, live_board, 5)
    for n, item in enumerate(items):
        _assert_near(item.points[0], (100, 100 + n * 100))


@pytest.mark.firefox
def test_very_long_stroke(pen_page: Page, live_board: BoardStore) -> None:
    """Drawing beyond the limit keeps what was drawn up to it."""
    pen_page.mouse.move(*_at(pen_page, 10, 10))
    pen_page.mouse.down()
    for row in range(6):
        ends = (1190, 10) if row % 2 == 0 else (10, 1190)
        pen_page.mouse.move(*_at(pen_page, ends[1], 10 + row * 20))
        pen_page.mouse.move(*_at(pen_page, ends[0], 10 + row * 20), steps=110)
    pen_page.mouse.up()
    (item,) = _wait_for_items(pen_page, live_board, 1)
    assert len(item.points) == MAX_POINTS


@pytest.mark.firefox
def test_live_update_does_not_disturb_drawing(pen_page: Page, live_board: BoardStore) -> None:
    """Someone else's item can arrive in the middle of a stroke."""
    _drag(pen_page, (100, 100), (300, 100), release=False)
    live_board.add(new_stroke(points="500,500 600,600", colour=""))
    expect(pen_page.locator("#board-items .item")).to_have_count(1, timeout=_SHARED_WITHIN)
    pen_page.mouse.move(*_at(pen_page, 300, 300), steps=5)
    pen_page.mouse.up()
    _, stroke = _wait_for_items(pen_page, live_board, 2)
    _assert_near(stroke.points[0], (100, 100))
    _assert_near(stroke.points[-1], (300, 300))


@pytest.mark.firefox
def test_leaving_and_returning(pen_page: Page, live_board: BoardStore) -> None:
    """After in-place navigation, drawing still works and each gesture makes one stroke."""
    for name in ("About", "Blackboard"):
        open_drawer(pen_page)
        pen_page.locator("#nav-drawer").get_by_role("link", name=name).click()
        expect(pen_page.locator("h1")).to_have_text(name)
    expect(pen_page.locator(".pen-note")).to_be_hidden()
    pen_page.wait_for_timeout(400)  # Let the drawer finish closing.
    _drag(pen_page, (100, 100), (300, 100))
    _wait_for_items(pen_page, live_board, 1)
    pen_page.wait_for_timeout(500)
    assert len(live_board.read().items) == 1


@pytest.mark.firefox
def test_lost_connection_keeps_drawing(pen_page: Page, live_board: BoardStore) -> None:
    """A stroke that cannot be sent stays, is reported, and goes with the next one."""
    pen_page.route("**/blackboard/strokes", lambda route: route.abort())
    _drag(pen_page, (100, 100), (300, 200))
    status = pen_page.get_by_role("status")
    expect(status).to_have_text("Couldn't reach the site. Your drawing isn't saved.")
    expect(_pending(pen_page)).to_have_class("not-saved ink-white")
    _choose(pen_page, "Erase")
    expect(_pending(pen_page)).to_be_visible()
    _choose(pen_page, "Draw")
    pen_page.unroute("**/blackboard/strokes")
    _drag(pen_page, (100, 300), (300, 300))
    first, second = _wait_for_items(pen_page, live_board, 2)
    _assert_near(first.points[0], (100, 100))
    _assert_near(second.points[0], (100, 300))
    expect(_pending(pen_page)).to_have_count(0)
    expect(status).to_have_text("Your drawing is saved.")


def test_signed_out_while_drawing(pen_page: Page, live_board: BoardStore) -> None:
    """A stroke refused because the sign-in has ended is explained and stays on the page."""
    pen_page.context.clear_cookies()
    _drag(pen_page, (100, 100), (300, 100))
    expect(pen_page.get_by_role("status")).to_have_text("Sign in to change the board.")
    expect(_pending(pen_page)).to_have_class("not-saved ink-white")
    assert live_board.read().items == ()


def test_without_the_module(browser: Browser, base_url: str, live_board: BoardStore) -> None:
    """If the module cannot load, the page says so and everything else works."""
    context = browser.new_context(base_url=base_url, viewport={"width": 1300, "height": 1700})
    sign_in(context)
    live_board.add(new_stroke(points="100,100 300,300", colour=""))
    page = context.new_page()
    page.route("**/blackboard-pen/pen.js", lambda route: route.abort())
    page.goto(_PATH)
    expect(page.get_by_text("Drawing isn't available in this browser.")).to_be_visible()
    _choose(page, "Erase")
    page.locator(".erase").focus()
    page.keyboard.press("Enter")
    _wait_for_items(page, live_board, 0)
    context.close()


def test_touch(browser: Browser, base_url: str, live_board: BoardStore) -> None:
    """A finger draws on the board without scrolling, and scrolls beside it."""
    context = browser.new_context(
        base_url=base_url, viewport={"width": 390, "height": 400}, has_touch=True, is_mobile=True
    )
    sign_in(context)
    page = context.new_page()
    _open(page)
    page.evaluate("scrollTo(0, 60)")
    session = context.new_cdp_session(page)

    def swipe(start: tuple[float, float], end: tuple[float, float]) -> None:
        def send(kind: str, *points: tuple[float, float]) -> None:
            touches = [{"x": x, "y": y} for x, y in points]
            session.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": touches})

        send("touchStart", start)
        for step in range(1, 11):
            x, y = (a + (b - a) * step / 10 for a, b in zip(start, end, strict=True))
            send("touchMove", (x, y))
            page.wait_for_timeout(16)
        send("touchEnd")

    before = page.evaluate("scrollY")
    assert before == 60
    swipe(_at(page, 200, 100), _at(page, 900, 800))
    (item,) = _wait_for_items(page, live_board, 1)
    assert item.points[0][1] < 110
    assert item.points[-1][1] > 780
    assert page.evaluate("scrollY") == before
    tools = page.locator("#tools").bounding_box()
    assert tools
    start = (200.0, max(tools["y"] + 40, 60.0))
    swipe(start, (200.0, start[1] + 150))
    page.wait_for_timeout(300)
    assert page.evaluate("scrollY") < before
    context.close()
