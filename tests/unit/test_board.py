"""Unit tests for :mod:`website.blackboard.board`."""

import re
from pathlib import Path
from typing import Final

import pytest

import website
from website.blackboard.board import (
    MAX_ITEMS,
    MAX_POINTS,
    PEN_THICKNESS,
    UNSAVED_ID,
    BoardError,
    Colour,
    Item,
    format_points,
    new_stroke,
    parse_colour,
    parse_points,
)

_PALETTE: Final = ["white", "red", "orange", "yellow", "green", "blue", "pink", "purple"]


def test_colours() -> None:
    """Palette names are accepted, blank means white, and anything else is refused."""
    assert [c.value for c in Colour] == _PALETTE
    assert parse_colour("") is Colour.WHITE
    assert parse_colour("red") is Colour.RED
    for bad in ("black", "RED", "red;", "#fff"):
        with pytest.raises(BoardError, match="colour"):
            parse_colour(bad)


def test_points_round_trip() -> None:
    """Points are whole-numbered pairs within the board, including its edges."""
    raw = "0,0 1200,900 5,7"
    assert parse_points(raw) == ((0, 0), (1200, 900), (5, 7))
    assert format_points(parse_points(raw)) == raw
    assert len(parse_points(" ".join(["1200,900"] * MAX_POINTS))) == MAX_POINTS


@pytest.mark.parametrize(
    "raw",
    [
        "", " ", "1", "1,", "1,2,3", "1,2  3,4", "1,2\n3,4", "1.5,2", "-1,2", "1201,0", "0,901",
        "a,b", "1,2 ", " ".join(["1,1"] * (MAX_POINTS + 1)), "1,1 " * 1_000_000,
    ],
    ids=lambda raw: raw[:12] or "empty",
)  # fmt: skip
def test_bad_points_are_refused(raw: str) -> None:
    """Malformed, excessive or off-board points are refused."""
    with pytest.raises(BoardError, match="drawing"):
        parse_points(raw)


def test_new_stroke() -> None:
    """A stroke keeps its path and is described by its colour."""
    stroke = new_stroke(points="30,10 10,40", colour="red")
    assert stroke == Item(UNSAVED_ID, Colour.RED, ((30, 10), (10, 40)))
    assert stroke.label == "Red drawing"
    assert stroke.thickness == PEN_THICKNESS == 6


def test_limits() -> None:
    """The board holds 2,000 items, and matches the thickness in the stylesheet and template."""
    assert MAX_ITEMS == 2000
    root = Path(website.__file__).parent
    css = (root / "static/css/site.css").read_text(encoding="utf-8")
    assert re.search(rf"\.board-layer \{{[^}}]*stroke-width: {PEN_THICKNESS};", css)
    items = (root / "templates/blackboard/_items.html").read_text(encoding="utf-8")
    assert f"set PEN_THICKNESS = {PEN_THICKNESS} %" in items


def test_palette_is_readable_on_black() -> None:
    """Every colour in the stylesheet has at least 4.5:1 contrast with the board (FR-010)."""
    css = (Path(website.__file__).parent / "static/css/site.css").read_text(encoding="utf-8")
    palette = dict(re.findall(r"\.ink-(\w+) \{\s*color: #([0-9a-f]{6});", css))
    assert list(palette) == _PALETTE

    def linear(channel: int) -> float:
        value = channel / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    for name, value in palette.items():
        red, green, blue = (linear(part) for part in bytes.fromhex(value))
        luminance = 0.2126 * red + 0.7152 * green + 0.0722 * blue
        assert (luminance + 0.05) / 0.05 >= 4.5, name
