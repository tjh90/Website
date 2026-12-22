"""Browser tests for viewing, erasing and the toolbar of the Blackboard."""

import re
from collections.abc import Callable, Iterator
from dataclasses import replace
from typing import Final

import pytest
from playwright.sync_api import Browser, Dialog, Locator, Page, Route, expect

from tests.blackboard_helpers import EDITOR, sign_in
from tests.e2e.theme_helpers import is_same_document, mark_document, open_drawer
from tests.fake_google import FakeGoogle
from website.blackboard.board import Item, new_stroke
from website.blackboard.store import BoardStore

_PATH: Final = "/blackboard"
_SHARED_WITHIN: Final = 3_000  # SC-003: other people see a change within 3 seconds.
_SIGN_IN: Final = "Sign in with Google to edit"


@pytest.fixture
def visitor_page(browser: Browser, base_url: str, live_board: BoardStore) -> Iterator[Page]:
    """A page opened by someone who has not signed in."""
    del live_board  # Requested only so that the board starts empty.
    context = browser.new_context(base_url=base_url)
    yield context.new_page()
    context.close()


def _add(board: BoardStore, points: str = "100,100 500,100", colour: str = "") -> Item:
    """Put a line on the board."""
    return board.add(new_stroke(points=points, colour=colour))


def _choice(page: Page, name: str) -> Locator:
    """A tool or colour choice."""
    return page.get_by_role("radio", name=name, exact=True)


def _open_editor(page: Page, tool: str = "Erase") -> None:
    """Open the board as an editor, with the drawing module running, and choose a tool."""
    page.goto(_PATH)
    page.locator("html[data-pen=ready]").wait_for(state="attached")
    _choice(page, tool).check()


def _items(page: Page) -> Locator:
    """Everything shown on the board."""
    return page.locator("#board-items .item")


def _at(page: Page, x: float, y: float) -> tuple[float, float]:
    """Turn board units into window coordinates."""
    box = page.locator("#board").bounding_box()
    assert box
    scale = box["width"] / 1200
    return box["x"] + x * scale, box["y"] + y * scale


# Viewing


@pytest.mark.firefox
def test_live_updates_recover(visitor_page: Page, live_board: BoardStore) -> None:
    """The board updates in place, even after the connection or the site fails for a while."""
    visitor_page.goto(_PATH)
    mark_document(visitor_page)
    failures: list[str] = []

    def fail(route: Route) -> None:
        failures.append(route.request.url)
        if len(failures) % 2:
            route.abort()
        else:
            route.fulfill(status=502, body="<h1>Bad gateway</h1>")

    visitor_page.route("**/blackboard/board*", fail)
    visitor_page.wait_for_timeout(4_500)
    assert len(failures) >= 2
    visitor_page.unroute("**/blackboard/board*")
    _add(live_board)
    expect(_items(visitor_page)).to_have_count(1, timeout=_SHARED_WITHIN)
    expect(visitor_page.get_by_text("Bad gateway")).to_have_count(0)
    assert is_same_document(visitor_page)


def test_leaving_stops_updates(visitor_page: Page) -> None:
    """Other pages do not keep asking for the board."""
    visitor_page.goto(_PATH)
    open_drawer(visitor_page)
    visitor_page.get_by_role("link", name="About").click()
    expect(visitor_page.locator("h1")).to_have_text("About")
    requests: list[str] = []
    visitor_page.on("request", lambda request: requests.append(request.url))
    visitor_page.wait_for_timeout(2_500)
    assert requests == []


def test_viewing_works_without_javascript(
    browser: Browser, base_url: str, live_board: BoardStore
) -> None:
    """The board is shown with scripts turned off, and the page says what is missing."""
    _add(live_board)
    context = browser.new_context(base_url=base_url, java_script_enabled=False)
    page = context.new_page()
    page.goto(_PATH)
    expect(_items(page)).to_have_count(1)
    note = page.locator("noscript p")
    expect(note).to_be_visible()
    expect(note).to_have_text("Live updates need JavaScript.")
    sign_in(context)
    page.goto(_PATH)
    expect(note).to_have_text("Drawing, erasing and live updates need JavaScript.")
    expect(page.locator(".pen-note")).to_be_hidden()
    context.close()


@pytest.mark.firefox
def test_thickness(editor_page: Page, live_board: BoardStore) -> None:
    """Lines have their own thickness, and are all equally easy to click (feature 005 FR-013)."""
    _add(live_board)
    live_board.add(replace(new_stroke(points="100,300 500,300", colour=""), thickness=13))
    _open_editor(editor_page)
    widths = "els => els.map(el => getComputedStyle(el).strokeWidth)"
    assert _items(editor_page).locator("polyline").evaluate_all(widths) == ["6px", "13px"]
    assert editor_page.locator(".hit").evaluate_all(widths) == ["40px", "40px"]
    editor_page.mouse.click(*_at(editor_page, 300, 317))
    expect(_items(editor_page)).to_have_count(1)


# Signing in and the toolbar


@pytest.mark.firefox
def test_sign_in_and_out(visitor_page: Page, fake_google: FakeGoogle) -> None:
    """Approved people can edit after signing in, and cannot after signing out (SC-010)."""
    del fake_google
    context = visitor_page.context
    for path in ("/", "/about", _PATH):
        visitor_page.goto(path)
    draw = _choice(visitor_page, "Draw")
    expect(draw).to_be_disabled()
    assert context.cookies() == []

    account = visitor_page.get_by_role("link", name=_SIGN_IN)
    signed_out_colour = account.evaluate("el => getComputedStyle(el).backgroundColor")
    account.click()
    expect(visitor_page).to_have_url(re.compile(r"/blackboard$"))
    expect(draw).to_be_enabled()
    sign_out = visitor_page.get_by_role("button", name=f"Sign out (signed in as {EDITOR})")
    expect(sign_out).not_to_have_css("background-color", signed_out_colour)
    (cookie,) = context.cookies()
    assert (cookie.get("name"), cookie.get("path")) == ("blackboard", _PATH)
    with visitor_page.expect_request("**/about") as request:
        visitor_page.goto("/about")
    assert "cookie" not in request.value.all_headers()

    visitor_page.goto(_PATH)
    sign_out.click()
    expect(account).to_be_visible()
    expect(draw).to_be_disabled()
    assert context.cookies() == []


@pytest.mark.firefox
def test_unapproved_person_can_only_look(visitor_page: Page, fake_google: FakeGoogle) -> None:
    """Someone not on the list is told so and can still see the board."""
    fake_google.email = "other@example.com"
    visitor_page.goto(_PATH)
    visitor_page.get_by_role("link", name=_SIGN_IN).click()
    message = "That Google account isn't approved to edit this board."
    expect(visitor_page.get_by_role("status")).to_have_text(message)
    expect(visitor_page.locator("#board-items")).to_be_visible()
    expect(_choice(visitor_page, "Draw")).to_be_disabled()


@pytest.mark.firefox
@pytest.mark.parametrize("width", [320, 390, 700, 1100, 1300])
def test_toolbar_never_changes_size(
    browser: Browser, base_url: str, live_board: BoardStore, width: int
) -> None:
    """Signing in, choosing a tool and messages leave the toolbar and board where they are."""
    _add(live_board)
    context = browser.new_context(base_url=base_url, viewport={"width": width, "height": 700})
    page = context.new_page()

    def layout() -> list[object]:
        return [page.locator(part).bounding_box() for part in ("#tools", "#board")]

    page.goto(_PATH)
    visitor = layout()
    for notice in ("not-approved", "sign-in-failed"):
        page.goto(f"{_PATH}?notice={notice}")
        assert layout() == visitor
        heights = page.locator(".toolbar-messages").evaluate(
            "el => [el.parentElement.getBoundingClientRect().bottom, "
            "el.querySelector('p').getBoundingClientRect().bottom]"
        )
        assert heights[1] <= heights[0] + 1  # The message fits its space.
    sign_in(context)
    _open_editor(page, "Draw")
    assert layout() == visitor
    _choice(page, "Erase").check()
    assert layout() == visitor
    page.locator(".erase").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("status")).to_have_text("Erased.")
    assert layout() == visitor
    context.close()


def test_choices_survive_live_updates(editor_page: Page, live_board: BoardStore) -> None:
    """The tool and colour last until changed, and can be chosen with the keyboard."""
    editor_page.goto(_PATH)
    expect(_choice(editor_page, "Draw")).to_be_checked()
    expect(_choice(editor_page, "White")).to_be_checked()
    _choice(editor_page, "White").focus()
    editor_page.keyboard.press("ArrowRight")
    _choice(editor_page, "Erase").check()
    _add(live_board)
    expect(_items(editor_page)).to_have_count(1, timeout=_SHARED_WITHIN)
    expect(_choice(editor_page, "Red")).to_be_checked()
    expect(_choice(editor_page, "Erase")).to_be_checked()


# Erasing


@pytest.mark.firefox
def test_erase_by_clicking(editor_page: Page, visitor_page: Page, live_board: BoardStore) -> None:
    """A click on or beside a line erases it for everyone, and only the top one."""
    under = _add(live_board, "100,600 500,600")
    _add(live_board, "300,400 300,800")
    visitor_page.goto(_PATH)
    _open_editor(editor_page)
    editor_page.mouse.click(*_at(editor_page, 800, 300))  # Nothing there.
    editor_page.mouse.click(*_at(editor_page, 300, 612))  # Where they cross.
    expect(editor_page.get_by_role("status")).to_have_text("Erased.")
    for page in (editor_page, visitor_page):
        expect(_items(page)).to_have_count(1, timeout=_SHARED_WITHIN)
    assert live_board.read().items == (under,)
    editor_page.mouse.click(*_at(editor_page, 150, 612))
    expect(_items(editor_page)).to_have_count(0)


@pytest.mark.firefox
def test_erase_straight_after_drawing(editor_page: Page, live_board: BoardStore) -> None:
    """A new line can be erased at once, without waiting for the next live update."""
    _open_editor(editor_page, "Draw")
    editor_page.mouse.move(*_at(editor_page, 100, 100))
    editor_page.mouse.down()
    editor_page.mouse.move(*_at(editor_page, 400, 100), steps=5)
    editor_page.mouse.up()
    _choice(editor_page, "Erase").check()
    expect(editor_page.locator(".erase")).to_have_count(1, timeout=1_000)
    editor_page.mouse.click(*_at(editor_page, 200, 100))
    expect(_items(editor_page)).to_have_count(0)
    assert live_board.read().items == ()


def test_draw_tool_never_erases(editor_page: Page, live_board: BoardStore) -> None:
    """While drawing, existing items cannot be clicked or reached with the keyboard."""
    item = _add(live_board)
    _open_editor(editor_page, "Draw")
    expect(editor_page.locator(".erase")).to_be_hidden()
    editor_page.mouse.click(*_at(editor_page, 300, 100))
    expect(_items(editor_page)).to_have_count(2)
    assert live_board.read().items[0] == item


@pytest.mark.firefox
def test_erasing_something_already_erased(editor_page: Page, live_board: BoardStore) -> None:
    """If someone else erased the item first, the page says so and catches up."""
    item = _add(live_board)
    _open_editor(editor_page)
    editor_page.route("**/blackboard/board*", lambda route: route.abort())  # No live updates.
    live_board.remove(item.id)
    editor_page.mouse.click(*_at(editor_page, 300, 100))
    expect(editor_page.get_by_role("status")).to_have_text("That drawing has already been erased.")
    expect(_items(editor_page)).to_have_count(0)


@pytest.mark.firefox
def test_erase_everything_asks_first(
    editor_page: Page, visitor_page: Page, live_board: BoardStore
) -> None:
    """Everything goes only if the editor confirms, and then for everyone."""
    _add(live_board)
    _add(live_board, "1,1")
    visitor_page.goto(_PATH)
    _open_editor(editor_page, "Draw")
    button = editor_page.get_by_role("button", name="Erase everything")
    questions: list[str] = []

    def answer(dialog: Dialog) -> None:
        questions.append(dialog.message)
        if len(questions) == 1:
            dialog.dismiss()
        else:
            dialog.accept()

    editor_page.on("dialog", answer)
    button.click()
    editor_page.wait_for_timeout(300)
    assert len(live_board.read().items) == 2
    button.click()
    for page in (editor_page, visitor_page):
        expect(_items(page)).to_have_count(0, timeout=_SHARED_WITHIN)
    expect(editor_page.get_by_role("status")).to_have_text("Erased everything.")
    assert questions == ["Erase everything on the board, for everyone? This can't be undone."] * 2


def _tab_to(page: Page, reached: Callable[[], bool]) -> None:
    """Press Tab until something is reached."""
    for _ in range(60):
        page.keyboard.press("Tab")
        if reached():
            return
    pytest.fail("Not reachable with the keyboard")


@pytest.mark.firefox
def test_erase_by_keyboard(editor_page: Page, live_board: BoardStore) -> None:
    """Items can be erased without a pointer, keeping focus across live updates."""
    first = _add(live_board, colour="blue")
    _add(live_board, "10,10 90,90", "pink")
    _open_editor(editor_page)
    link = editor_page.get_by_role("link", name="Erase pink drawing")
    _tab_to(editor_page, lambda: bool(link.evaluate("el => el === document.activeElement")))
    third = _add(live_board, "500,500")
    expect(_items(editor_page)).to_have_count(3, timeout=_SHARED_WITHIN)
    expect(link).to_be_focused()
    editor_page.keyboard.press("Enter")
    expect(editor_page.get_by_role("status")).to_have_text("Erased.")
    assert live_board.read().items == (first, third)


def test_skip_past_the_board(editor_page: Page, live_board: BoardStore) -> None:
    """A full board can be passed with one key press, without moving it."""
    _add(live_board)
    _open_editor(editor_page)
    before = editor_page.locator("#board").bounding_box()
    skip = editor_page.get_by_role("link", name="Skip past the board")
    skip.focus()
    expect(skip).to_be_in_viewport()
    assert editor_page.locator("#board").bounding_box() == before
    editor_page.keyboard.press("Enter")
    expect(editor_page.locator("#board-end")).to_be_focused()
