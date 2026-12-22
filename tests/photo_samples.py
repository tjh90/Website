"""Generated photos of a blackboard and of paper, whose true contents are known.

No real photo is kept in the repository. These have the faults that real ones do (uneven light,
smears, specks, stains), from a fixed seed, so every run sees the same pictures.
"""

import io
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Final

import cv2
import numpy as np
import numpy.typing as npt
from PIL import Image, ImageDraw, ImageFont

import website
from website.blackboard.board import Colour

type Pixels = npt.NDArray[np.uint8]
type Layer = npt.NDArray[np.float32]
type Mask = npt.NDArray[np.bool_]

_FONT: Final = str(Path(website.__file__).parent / "static/fonts/rock-salt-latin-400-normal.woff2")
_CHALK: Final = {
    Colour.WHITE: (226, 220, 222),
    Colour.YELLOW: (232, 212, 110),
    Colour.BLUE: (150, 196, 232),
}
_INK: Final = {Colour.WHITE: (62, 58, 60), Colour.BLUE: (40, 70, 170), Colour.RED: (185, 45, 55)}
_SPECKS: Final = [(120, 95, 190), (60, 160, 130), (200, 200, 205), (130, 175, 215)]


@dataclass(frozen=True, slots=True)
class Word:
    """Some writing in a sample.

    Attributes:
        marks: Where it is, as pixels of the sample.
        colour: The palette colour it should become.
        thick: Whether it is written with a much thicker line than the rest.
    """

    marks: Mask
    colour: Colour
    thick: bool = False


@dataclass(frozen=True, slots=True)
class Sample:
    """A generated photo.

    Attributes:
        picture: Its pixels (red, green, blue).
        words: Everything written on it.
    """

    picture: Pixels
    words: tuple[Word, ...]


def _noise(random: np.random.Generator, shape: tuple[int, int], size: float) -> Layer:
    """Make smooth random variation of about the given size, with mean 0 and deviation 1."""
    height, width = shape
    step = max(1, int(size / 2))
    coarse = random.normal(0, 1, (height // step + 2, width // step + 2)).astype(np.float32)
    noise = cv2.GaussianBlur(
        cv2.resize(coarse, (width, height), interpolation=cv2.INTER_CUBIC), (0, 0), size / 2
    )
    return np.asarray((noise - noise.mean()) / noise.std(), np.float32)


def _grid(shape: tuple[int, int]) -> tuple[Layer, Layer]:
    """Get the row and column of every pixel."""
    rows, columns = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float32)
    return rows, columns


def _write(
    random: np.random.Generator,
    shape: tuple[int, int],
    text: str,
    at: tuple[int, int],
    size: int,
    bold: int,
) -> Layer:
    """Write a word in the site's handwriting font, slightly warped so that no two match."""
    image = Image.new("L", (shape[1], shape[0]))
    font = ImageFont.truetype(_FONT, size)
    ImageDraw.Draw(image).text(at, text, 255, font, stroke_width=bold)
    rows, columns = _grid(shape)
    warped = cv2.remap(
        np.asarray(image, np.float32) / 255,
        columns + _noise(random, shape, 60) * 4,
        rows + _noise(random, shape, 60) * 4,
        cv2.INTER_LINEAR,
    )
    return np.asarray(warped, np.float32)


def _finish(random: np.random.Generator, picture: Layer) -> Pixels:
    """Add the softness and sensor noise of a camera."""
    soft = cv2.GaussianBlur(picture, (0, 0), 1.2) + random.normal(0, 3, picture.shape)
    return np.clip(soft, 0, 255).astype(np.uint8)


@cache
def blackboard(*, blank: bool = False) -> Sample:
    """Photograph a blackboard with glare, wiped smears and specks of coloured chalk.

    Args:
        blank: Whether to leave out the writing and the specks.

    Returns:
        The sample: two thin words, one with the dot of an exclamation mark, and a thick one.
    """
    random = np.random.default_rng(3)
    shape = (2000, 1900)
    rows, columns = _grid(shape)
    picture = np.full((*shape, 3), (42, 42, 44), np.float32)
    picture += _noise(random, shape, 3)[..., None] * 3
    glare = np.exp(-(((columns - 1900) / 900) ** 2 + ((rows - 900) / 900) ** 2))
    picture += glare[..., None] * np.array([75, 68, 60], np.float32)
    haze = np.zeros(shape, np.float32)
    for _ in range(12):
        smear = np.zeros(shape, np.float32)
        start = random.integers(0, (1900, 2000))
        end = start + random.integers(-700, 700, 2)
        cv2.line(smear, start.tolist(), end.tolist(), 1, int(random.integers(30, 140)))
        haze += smear * random.uniform(12, 38)
    grain = np.clip(0.5 + 0.5 * _noise(random, shape, 8), 0, 1)
    picture += (cv2.GaussianBlur(haze, (0, 0), 18) * grain)[..., None]
    if blank:
        return Sample(_finish(random, picture), ())
    words: list[Word] = []
    for text, at, size, colour, bold, rough in (
        ("Tidy!", (80, 20), 300, Colour.WHITE, 4, 0.34),
        ("Mow it", (100, 560), 250, Colour.YELLOW, 4, 0.34),
        ("Bake", (200, 1150), 320, Colour.BLUE, 16, 0.05),
    ):
        marks = _write(random, shape, text, at, size, bold)
        words.append(Word(marks > 0.5, colour, thick=bold > 10))
        chalk = np.clip(0.86 + rough * _noise(random, shape, 3), 0, 1)
        cover = (marks * chalk)[..., None]
        picture = picture * (1 - cover) + cover * np.array(_CHALK[colour], np.float32)
    for _ in range(26):
        speck = np.zeros((80, 80), np.float32)
        x, y = random.integers(0, (1820, 1920)).tolist()
        axes = (int(random.integers(3, 16)), int(random.integers(2, 8)))
        cv2.ellipse(speck, (40, 40), axes, float(random.integers(180)), 0, 360, 1, -1)
        cover = cv2.GaussianBlur(speck, (0, 0), 1.5)[..., None] * random.uniform(0.5, 1)
        speck_colour = np.array(_SPECKS[random.integers(len(_SPECKS))], np.float32)
        area = picture[y : y + 80, x : x + 80]
        area[:] = area * (1 - cover) + cover * speck_colour
    return Sample(_finish(random, picture), tuple(words))


@cache
def paper(*, ruled: bool = False, dark_edge: bool = False) -> Sample:
    """Photograph a note on paper, with uneven ink, stains and a soft shadow across it.

    Args:
        ruled: Whether the paper has pale blue lines.
        dark_edge: Whether a sliver of a dark table shows along the left edge.

    Returns:
        The sample: lines in black, blue and red ink.
    """
    random = np.random.default_rng(4)
    shape = (2000, 1440)
    rows, columns = _grid(shape)
    picture = np.ones((*shape, 3), np.float32) * (1 + _noise(random, shape, 4) * 0.012)[..., None]
    if ruled:
        for row in range(180, shape[0], 165):
            picture[row : row + 3] *= np.array([0.74, 0.84, 0.94], np.float32)
    words: list[Word] = []
    for number, (text, colour) in enumerate(
        (
            ("Sow seeds", Colour.WHITE),
            ("Fix: gate", Colour.BLUE),
            ("Oil hinge", Colour.WHITE),
            ("Call Sam!", Colour.RED),
            ("Post it", Colour.WHITE),
        )
    ):
        at = (90 + int(random.integers(80)), 100 + number * 370)
        marks = _write(random, shape, text, at, 118, 2)
        words.append(Word(marks > 0.5, colour))
        flow = 0.78 + 0.2 * _noise(random, shape, 45) + 0.08 * _noise(random, shape, 3)
        cover = (marks * np.clip(flow, 0.35, 1))[..., None]
        picture = picture * (1 - cover) + cover * np.array(_INK[colour], np.float32) / 235
    for _ in range(4):
        stain = np.zeros(shape, np.float32)
        centre = random.integers(100, (1440, 2000)).tolist()
        cv2.circle(stain, centre, int(random.integers(8, 24)), 1, -1)
        tint = np.array([0.02, 0.08, 0.2], np.float32)
        picture *= 1 - cv2.GaussianBlur(stain, (0, 0), 5)[..., None] * tint
    light = 222 * (1 - 0.18 * rows / shape[0])
    light *= 1 - 0.35 / (1 + np.exp(-(columns + 0.5 * rows - 1500) / 70))
    picture *= light[..., None] * np.array([0.93, 0.94, 1], np.float32)
    if dark_edge:
        table = np.clip((22 + rows / 200 - columns) / 6, 0, 1)[..., None]
        picture = picture * (1 - table) + table * 35
    return Sample(_finish(random, picture), tuple(words))


def encode(picture: Pixels, kind: str = "JPEG", *, orientation: int = 1) -> bytes:
    """Save pixels as a photo file.

    Args:
        picture: The pixels to store.
        kind: The format, as named by Pillow.
        orientation: The orientation tag, from 1 (upright) to 8.

    Returns:
        The contents of the file.
    """
    tags = Image.Exif()
    tags[0x0112] = orientation
    file = io.BytesIO()
    Image.fromarray(picture).save(file, kind, quality=88, exif=tags)
    return file.getvalue()


def all_marks(words: Iterable[Word], shape: tuple[int, ...]) -> Mask:
    """Combine the marks of several words.

    Args:
        words: The words.
        shape: The shape of the sample they are from.

    Returns:
        Every pixel that is part of any of them.
    """
    marks = np.zeros(shape[:2], np.bool_)
    for word in words:
        marks |= word.marks
    return marks


@cache
def simple_photo() -> bytes:
    """Make a small photo that is quick to trace.

    Returns:
        A PNG file with a white line above a thicker red one, on black.
    """
    picture = np.zeros((450, 600, 3), np.uint8)
    cv2.line(picture, (100, 100), (500, 100), (240, 240, 240), 4)
    cv2.line(picture, (100, 300), (400, 300), (230, 60, 60), 12)
    return encode(picture, "PNG")
