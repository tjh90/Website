"""Unit tests for :mod:`website.blackboard.tracing`, using photos with known contents."""

from collections.abc import Iterable
from functools import cache
from itertools import pairwise
from typing import Final

import cv2
import numpy as np
import pytest

from tests.photo_samples import Mask, Pixels, Sample, all_marks, blackboard, encode, paper
from website.blackboard import tracing
from website.blackboard.board import (
    BOARD_HEIGHT,
    BOARD_WIDTH,
    MAX_ITEMS,
    MAX_POINTS,
    MAX_THICKNESS,
    Colour,
    Item,
)
from website.blackboard.photo import read_photo
from website.blackboard.tracing import TracingError, TracingProblem, trace

_SAMPLES: Final = {
    "blackboard": blackboard,
    "paper": paper,
    "ruled paper": lambda: paper(ruled=True, dark_edge=True),
}
_EVERY_SAMPLE: Final = pytest.mark.parametrize("name", list(_SAMPLES))


@cache
def _traced(name: str) -> tuple[Sample, tuple[Item, ...]]:
    """Import a sample as a JPEG photo."""
    sample = _SAMPLES[name]()
    return sample, trace(read_photo(encode(sample.picture)))


def _on_board(marks: Mask) -> Mask:
    """Place marks on the board: as large as fits, at the top left."""
    height, width = marks.shape
    scale = min(BOARD_WIDTH / width, BOARD_HEIGHT / height)
    size = (round(width * scale), round(height * scale))
    board = np.zeros((BOARD_HEIGHT, BOARD_WIDTH), np.bool_)
    small = cv2.resize(marks.astype(np.uint8) * 255, size, interpolation=cv2.INTER_AREA)
    board[: size[1], : size[0]] = small > 127
    return board


def _draw(items: Iterable[Item]) -> Mask:
    """Draw items as the board shows them."""
    board = np.zeros((BOARD_HEIGHT, BOARD_WIDTH), np.uint8)
    for item in items:
        points = item.points * 2 if len(item.points) == 1 else item.points
        path = np.array(points, np.int32).reshape(-1, 1, 2)
        cv2.polylines(board, [path], isClosed=False, color=255, thickness=item.thickness)
    return board > 0


def _grow(marks: Mask, by: int) -> Mask:
    """Widen marks by a few units on every side."""
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * by + 1, 2 * by + 1))
    return cv2.dilate(marks.astype(np.uint8), disc) > 0


def _covered(marks: Mask, by: Mask) -> float:
    """Measure what share of some marks others cover."""
    return np.count_nonzero(marks & by) / np.count_nonzero(marks)


def _picture(width: int = 2400, height: int = 1800, shade: int = 30) -> Pixels:
    """Make a plain picture to draw on."""
    return np.full((height, width, 3), shade, np.uint8)


def _line(
    picture: Pixels, *points: tuple[int, int], thick: int = 12, shade: tuple[int, ...] = (230,) * 3
) -> None:
    """Draw a line on a picture."""
    for start, end in pairwise(points):
        cv2.line(picture, start, end, shade, thick)


def _problem(picture: Pixels) -> TracingProblem:
    """Trace a picture that should be refused."""
    with pytest.raises(TracingError) as caught:
        trace(picture)
    return caught.value.problem


# Generated photos


@_EVERY_SAMPLE
def test_writing_is_kept(name: str) -> None:
    """Almost all of every word is on the board, in the right place (FR-007, SC-001)."""
    sample, items = _traced(name)
    drawn = _grow(_draw(items), 2)
    for word in sample.words:
        assert _covered(_on_board(word.marks), drawn) >= 0.9


@_EVERY_SAMPLE
def test_little_is_added(name: str) -> None:
    """Smears, shadows, stains and lines are left out, and few specks remain (FR-011, SC-003)."""
    sample, items = _traced(name)
    writing = _on_board(all_marks(sample.words, sample.picture.shape))
    near = _grow(writing, 4)
    extra = [item for item in items if _covered(_draw([item]), near) < 0.5]
    assert len(extra) <= 0.1 * len(items)
    assert _covered(_draw(items), near) >= 0.97


@_EVERY_SAMPLE
def test_colours_match(name: str) -> None:
    """At least 95% of items have the colour of the word that they belong to (FR-010, SC-002)."""
    sample, items = _traced(name)
    words = [(word.colour, _on_board(word.marks)) for word in sample.words]
    right = 0
    for item in items:
        drawn = _draw([item])
        right += max(words, key=lambda word: np.count_nonzero(word[1] & drawn))[0] is item.colour
    assert right >= 0.95 * len(items)


def test_thickness_follows_the_photo() -> None:
    """A thick word is drawn thicker than thin ones, in proportion (FR-013)."""
    sample, items = _traced("blackboard")
    widths: dict[bool, list[int]] = {True: [], False: []}
    truth: dict[bool, list[float]] = {True: [], False: []}
    for word in sample.words:
        marks = _on_board(word.marks)
        inside = cv2.distanceTransform(marks.astype(np.uint8), cv2.DIST_L2, 5)
        centre = cv2.ximgproc.thinning(marks.astype(np.uint8) * 255) > 0
        truth[word.thick].append(2 * float(np.median(inside[centre])))
        widths[word.thick] += [i.thickness for i in items if _covered(_draw([i]), marks) > 0.5]
    for thick in (True, False):
        assert np.median(widths[thick]) == pytest.approx(np.mean(truth[thick]), rel=0.2)


@_EVERY_SAMPLE
def test_items_fit_the_board(name: str) -> None:
    """Every item is one that the board accepts, and long ones are underneath."""
    _, items = _traced(name)
    for item in items:
        assert 1 <= len(item.points) <= MAX_POINTS
        assert 1 <= item.thickness <= MAX_THICKNESS
        assert all(0 <= x <= BOARD_WIDTH and 0 <= y <= BOARD_HEIGHT for x, y in item.points)

    def length(item: Item) -> float:
        return float(np.hypot(*np.diff(np.array(item.points), axis=0).T).sum())

    assert length(items[0]) > length(items[-1])


def test_repeatable() -> None:
    """The same photo always gives the same drawing."""
    sample, items = _traced("paper")
    assert trace(read_photo(encode(sample.picture))) == items


def test_blank_board() -> None:
    """A wiped board has nothing to import (FR-021)."""
    picture = read_photo(encode(blackboard(blank=True).picture))
    assert _problem(picture) is TracingProblem.NOTHING_FOUND


# Drawn cases


@pytest.mark.parametrize("shade", [0, 30, 235, 255])
def test_plain_pictures(shade: int) -> None:
    """Empty pictures of any shade have nothing to import."""
    assert _problem(_picture(800, 600, shade)) is TracingProblem.NOTHING_FOUND


@pytest.mark.parametrize(("width", "height"), [(2400, 300), (300, 1800), (2400, 1), (1, 1800)])
def test_unusual_shapes(width: int, height: int) -> None:
    """Very wide, tall or tiny photos do not cause errors."""
    assert _problem(_picture(width, height)) is TracingProblem.NOTHING_FOUND


def test_dark_ink_on_light_paper() -> None:
    """Paper is recognised, black ink becomes white, and thick lines are solid (FR-008)."""
    picture = _picture(shade=235)
    _line(picture, (300, 300), (1500, 300), thick=60, shade=(5, 5, 5))
    (item,) = trace(picture)
    assert item.colour is Colour.WHITE
    assert item.thickness == pytest.approx(30, abs=2)


@pytest.mark.parametrize(
    ("ink", "colour"),
    [
        ((230, 60, 60), Colour.RED),
        ((240, 140, 40), Colour.ORANGE),
        ((235, 215, 60), Colour.YELLOW),
        ((60, 190, 90), Colour.GREEN),
        ((60, 140, 220), Colour.BLUE),
        ((130, 90, 230), Colour.PURPLE),
        ((235, 90, 160), Colour.PINK),
        ((170, 170, 175), Colour.WHITE),
    ],
)
@pytest.mark.parametrize("shade", [30, 240])
def test_every_colour(ink: tuple[int, ...], colour: Colour, shade: int) -> None:
    """Each hue has its place in the palette, on a blackboard and on paper."""
    picture = _picture(800, 600, shade)
    _line(picture, (100, 100), (600, 300), shade=ink)
    assert {item.colour for item in trace(picture)} == {colour}


def test_dots() -> None:
    """A dot is kept beside writing of its colour, but not alone or in another colour (FR-011)."""
    picture = _picture()
    _line(picture, (400, 400), (400, 800))
    cv2.circle(picture, (400, 350), 8, (230, 230, 230), -1)
    cv2.circle(picture, (440, 600), 8, (120, 60, 230), -1)
    cv2.circle(picture, (1500, 1500), 8, (230, 230, 230), -1)
    line, dot = trace(picture)
    assert len(line.points) > 1
    x, y = dot.points[0]
    assert (x, y) == pytest.approx((200, 175), abs=2)


def test_edge_of_the_photo() -> None:
    """Marks along the edge are left out, but not writing that runs off it (FR-011)."""
    picture = _picture()
    _line(picture, (0, 0), (0, 1799), thick=20)
    _line(picture, (0, 1799), (2399, 1799), thick=16)
    _line(picture, (1200, 900), (2399, 900))
    (item,) = trace(picture)
    assert item.points[0][1] == item.points[-1][1] == 450


def test_crossing_lines() -> None:
    """Lines that cross are followed straight on, as they were drawn."""
    picture = _picture()
    _line(picture, (400, 400), (1200, 1200))
    _line(picture, (1200, 400), (400, 1200))
    items = trace(picture)
    assert len(items) == 2
    for item in items:
        (left, _), (right, _) = min(item.points), max(item.points)
        assert (left, right) == pytest.approx((200, 600), abs=6)


def test_loop() -> None:
    """A ring is one closed item."""
    picture = _picture()
    cv2.circle(picture, (900, 900), 300, (230, 230, 230), 12)
    (item,) = trace(picture)
    assert item.points[0] == pytest.approx(item.points[-1], abs=8)


@pytest.mark.parametrize(("width", "height"), [(2400, 900), (900, 1800)])
def test_placed_at_the_top_left(width: int, height: int) -> None:
    """The photo starts at the board's top left corner and is not stretched (FR-012)."""
    picture = _picture(width, height)
    cv2.rectangle(picture, (100, 100), (500, 500), (230, 230, 230), 12)
    drawn = np.nonzero(_draw(trace(picture)))
    assert [int(axis.min()) for axis in drawn] == pytest.approx([47, 47], abs=3)
    assert [int(axis.max()) for axis in drawn] == pytest.approx([253, 253], abs=3)


def test_very_long_lines_are_shared_out(monkeypatch: pytest.MonkeyPatch) -> None:
    """A line of too many points becomes several items without a gap."""
    monkeypatch.setattr(tracing, "MAX_POINTS", 4)
    picture = _picture()
    wave = [(x, int(900 + 300 * np.sin(x / 150))) for x in range(200, 2200, 10)]
    _line(picture, *wave)
    items = trace(picture)
    assert len(items) >= 3
    assert all(2 <= len(item.points) <= 4 for item in items)
    for before, after in pairwise(items):
        assert before.points[-1] == after.points[0]


def test_too_much_detail() -> None:
    """More than the board can hold is refused, not cut short (FR-023)."""
    picture = _picture()
    for x in range(30, 2300, 60):
        for y in range(30, 1770, 24):
            _line(picture, (x, y), (x + 40, y), thick=5)
    assert _problem(picture) is TracingProblem.TOO_DETAILED
    noise = np.random.default_rng(1).integers(0, 256, (1800, 2400), np.uint8)
    rough = cv2.resize(noise[::8, ::8], (2400, 1800), interpolation=cv2.INTER_NEAREST)
    assert _problem(np.asarray(cv2.merge([rough] * 3), np.uint8)) is TracingProblem.TOO_DETAILED


def test_exactly_full(monkeypatch: pytest.MonkeyPatch) -> None:
    """A drawing that just fits is accepted."""
    picture = _picture()
    for y in range(200, 1000, 200):
        _line(picture, (200, y), (1000, y))
    monkeypatch.setattr(tracing, "MAX_ITEMS", 4)
    assert len(trace(picture)) == 4
    monkeypatch.setattr(tracing, "MAX_ITEMS", 3)
    assert _problem(picture) is TracingProblem.TOO_DETAILED
    assert MAX_ITEMS == 2000
