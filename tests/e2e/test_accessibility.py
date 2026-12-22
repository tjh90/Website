"""Automated accessibility checks with axe-core (FR-018, SC-005; feature 002 FR-017, FR-020)."""

from typing import Literal

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Browser, Page, expect

from tests.blackboard_helpers import sign_in
from tests.photo_samples import simple_photo
from website.blackboard.board import Colour, new_stroke
from website.blackboard.store import BoardStore

_AXE = Axe()
_BLOCKING_IMPACTS = {"serious", "critical"}


def _assert_no_blocking_violations(page: Page) -> None:
    """Run axe on the page and fail on serious or critical violations."""
    results = _AXE.run(page)
    blocking = [v for v in results.response["violations"] if v.get("impact") in _BLOCKING_IMPACTS]
    assert not blocking, results.generate_report()


@pytest.mark.parametrize("color_scheme", ["light", "dark"])
@pytest.mark.parametrize("path", ["/", "/about", "/does-not-exist"])
@pytest.mark.parametrize("drawer_open", [False, True], ids=["drawer-closed", "drawer-open"])
def test_no_serious_violations(
    browser: Browser,
    base_url: str,
    path: str,
    color_scheme: Literal["light", "dark"],
    *,
    drawer_open: bool,
) -> None:
    """Pages have no serious or critical axe violations in either theme, drawer open or closed."""
    context = browser.new_context(base_url=base_url, color_scheme=color_scheme)
    page = context.new_page()
    page.goto(path)
    if drawer_open:
        page.get_by_role("button", name="Menu").click()
        page.wait_for_timeout(400)  # Let the slide-in finish so contrast is measured at rest.
    _assert_no_blocking_violations(page)
    context.close()


def test_no_serious_violations_after_manual_switch(browser: Browser, base_url: str) -> None:
    """The manually switched dark theme also has no serious or critical violations."""
    context = browser.new_context(base_url=base_url, color_scheme="light")
    page = context.new_page()
    page.goto("/")
    page.get_by_role("button", name="Menu").click()
    page.get_by_role("switch", name="Dark mode").click()
    page.wait_for_timeout(400)
    _assert_no_blocking_violations(page)
    context.close()


@pytest.mark.parametrize("color_scheme", ["light", "dark"])
@pytest.mark.parametrize("state", ["empty", "scrambled", "dimmed"])
def test_anascramble_no_serious_violations(
    browser: Browser, base_url: str, color_scheme: Literal["light", "dark"], state: str
) -> None:
    """The Anascramble page passes axe before and after scrambling and with dimmed letters.

    The colour-contrast rule stays on: dimmed letters are exempt because they are marked
    inactive with aria-disabled (feature 003 FR-012, FR-020).
    """
    context = browser.new_context(base_url=base_url, color_scheme=color_scheme)
    page = context.new_page()
    page.goto("/anascramble")
    if state != "empty":
        page.locator("#letters").press_sequentially("letter")
        page.wait_for_load_state("networkidle")
        page.get_by_role("button", name="Scramble!").click()
        page.locator("#scramble text").first.wait_for()
    if state == "dimmed":
        page.locator("#solution").press_sequentially("tt")
        page.locator("#scramble text.dimmed").nth(1).wait_for()
    _assert_no_blocking_violations(page)
    context.close()


@pytest.mark.parametrize("color_scheme", ["light", "dark"])
@pytest.mark.parametrize("state", ["empty", "visitor", "editor", "erasing"])
def test_blackboard_no_serious_violations(
    browser: Browser,
    base_url: str,
    live_board: BoardStore,
    color_scheme: Literal["light", "dark"],
    state: str,
) -> None:
    """The Blackboard passes axe and never scrolls sideways (feature 004 SC-007, SC-008)."""
    if state != "empty":
        for row, colour in enumerate(Colour):
            y = 20 + row * 100
            live_board.add(new_stroke(points=f"100,{y} 1200,{y + 60}", colour=colour))
    context = browser.new_context(
        base_url=base_url, color_scheme=color_scheme, viewport={"width": 320, "height": 700}
    )
    if state in {"editor", "erasing"}:
        sign_in(context)
    page = context.new_page()
    page.goto("/blackboard")
    if state in {"editor", "erasing"}:
        page.locator("html[data-pen=ready]").wait_for(state="attached")
    if state == "erasing":
        page.get_by_role("radio", name="Erase", exact=True).check()
        expect(page.get_by_role("link", name="Erase purple drawing")).to_be_visible()
    _assert_no_blocking_violations(page)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    context.close()


@pytest.mark.parametrize("color_scheme", ["light", "dark"])
@pytest.mark.usefixtures("live_board")
def test_import_no_serious_violations(
    browser: Browser, base_url: str, color_scheme: Literal["light", "dark"]
) -> None:
    """Importing passes axe, fits a phone and needs only a keyboard (feature 005 FR-024)."""
    context = browser.new_context(
        base_url=base_url, color_scheme=color_scheme, viewport={"width": 320, "height": 700}
    )
    sign_in(context)
    page = context.new_page()

    def check() -> None:
        _assert_no_blocking_violations(page)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    page.goto("/blackboard/import")
    check()
    for data, heading in (
        (b"not a photo", "Import a photo"),
        (simple_photo(), "Check your import"),
    ):
        photo = page.get_by_label("Choose a photo")
        photo.set_input_files({"name": "a.png", "mimeType": "image/png", "buffer": data})
        photo.focus()
        page.keyboard.press("Tab")
        if heading == "Check your import":
            expect(page.get_by_role("group", name="Crop")).to_be_visible()
            check()
            targets = page.locator(".crop-corner")
            expect(targets).to_have_count(4)
            for target in targets.all():
                box = target.bounding_box()
                assert box
                assert min(box["width"], box["height"]) >= 44
                assert box["x"] >= 0
                assert box["x"] + box["width"] <= 320
            for edge, key in (("Left", "ArrowRight"), ("Top", "ArrowRight")):
                expect(page.get_by_label(f"{edge} edge")).to_be_focused()
                page.keyboard.press(key)
                page.keyboard.press("Tab")
            for edge in ("Right", "Bottom"):
                expect(page.get_by_label(f"{edge} edge")).to_be_focused()
                page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="Preview")).to_be_focused()
        with page.expect_response("**/blackboard/import"):
            page.keyboard.press("Enter")
        if heading == "Import a photo":
            expect(page.get_by_role("alert")).not_to_be_empty()
        expect(page.locator("h1")).to_have_text(heading, timeout=30_000)
        check()
    replace = page.get_by_role("button", name="Replace board")
    replace.focus()
    page.keyboard.press("Tab")
    expect(page.get_by_role("button", name="Cancel")).to_be_focused()
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Enter")
    expect(page.get_by_text("Your photo is on the board.")).to_be_visible()
    context.close()
