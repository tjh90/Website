"""Pure domain logic for the Blackboard: drawings and their limits. No web or storage imports.

Positions are whole board units; the board is 1200 units wide and 900 high, with the origin at the
top left. Form values arrive as strings and are refused with a :class:`BoardError` whose message is
shown to the editor.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

BOARD_WIDTH: Final = 1200
BOARD_HEIGHT: Final = 900
MAX_ITEMS: Final = 2000
MAX_POINTS: Final = 500
# Line thickness, in board units, of anything drawn by hand; and the thickest there can be.
PEN_THICKNESS: Final = 6
MAX_THICKNESS: Final = 40
# Id of an item that has not been stored yet.
UNSAVED_ID: Final = 0

# The longest valid point is "1200,900", plus a separator.
_MAX_RAW_POINTS_LENGTH: Final = MAX_POINTS * 9
_POINT: Final = re.compile(r"([0-9]{1,4}),([0-9]{1,4})")

type Point = tuple[int, int]


class BoardError(ValueError):
    """A change that the board refuses.

    Attributes:
        message: Explanation to show to the editor.
    """

    def __init__(self, message: str) -> None:
        """Create the error.

        Args:
            message: Explanation to show to the editor.
        """
        super().__init__(message)
        self.message = message


class Colour(StrEnum):
    """The palette, in display order. The colour values live in the stylesheet."""

    WHITE = "white"
    RED = "red"
    ORANGE = "orange"
    YELLOW = "yellow"
    GREEN = "green"
    BLUE = "blue"
    PINK = "pink"
    PURPLE = "purple"


@dataclass(frozen=True, slots=True)
class Item:
    """Something drawn on the board in one stroke.

    Attributes:
        id: Identity and drawing order, or :data:`UNSAVED_ID`.
        colour: Its palette colour.
        points: Its path; at least one point.
        thickness: Line thickness in board units, 1 to :data:`MAX_THICKNESS`.
    """

    id: int
    colour: Colour
    points: tuple[Point, ...]
    thickness: int = PEN_THICKNESS

    @property
    def label(self) -> str:
        """A short description of the item."""
        return f"{self.colour.value.capitalize()} drawing"


def parse_colour(raw: str) -> Colour:
    """Read a palette colour.

    Args:
        raw: The submitted name; blank means white.

    Returns:
        The colour.

    Raises:
        BoardError: If the name is not in the palette.
    """
    try:
        return Colour(raw or Colour.WHITE)
    except ValueError:
        msg = "Choose a colour from the palette."
        raise BoardError(msg) from None


def parse_points(raw: str) -> tuple[Point, ...]:
    """Read the path of a stroke.

    Args:
        raw: Points as ``x,y`` pairs separated by single spaces.

    Returns:
        The points.

    Raises:
        BoardError: If there are too few or too many, or any is malformed or off the board.
    """
    msg = "That drawing couldn't be read."
    if len(raw) > _MAX_RAW_POINTS_LENGTH:
        raise BoardError(msg)
    points: list[Point] = []
    for pair in raw.split(" "):
        match = _POINT.fullmatch(pair)
        if match is None:
            raise BoardError(msg)
        x, y = int(match[1]), int(match[2])
        if x > BOARD_WIDTH or y > BOARD_HEIGHT:
            raise BoardError(msg)
        points.append((x, y))
    if len(points) > MAX_POINTS:
        raise BoardError(msg)
    return tuple(points)


def format_points(points: tuple[Point, ...]) -> str:
    """Write the path of a stroke in the form :func:`parse_points` reads.

    Args:
        points: The points.

    Returns:
        The points as ``x,y`` pairs separated by spaces.
    """
    return " ".join(f"{x},{y}" for x, y in points)


def new_stroke(*, points: str, colour: str) -> Item:
    """Build a stroke from submitted values.

    Args:
        points: The path, as read by :func:`parse_points`.
        colour: Palette name; blank means white.

    Returns:
        The item, not stored yet.

    Raises:
        BoardError: If any value is not acceptable.
    """
    return Item(UNSAVED_ID, parse_colour(colour), parse_points(points))
