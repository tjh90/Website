"""Unit tests for :mod:`website.blackboard.photo`."""

import io
import struct
import zlib
from typing import Final

import numpy as np
import pytest
from PIL import Image, ImageOps

from tests.photo_samples import Pixels, blackboard, encode
from website.blackboard.photo import PhotoError, PhotoProblem, read_photo

# How each orientation tag says that the stored picture was turned.
_STORED: Final = {
    1: None,
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_90,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_270,
}


def _quarters(width: int = 1200, height: int = 900) -> Pixels:
    """Make a picture whose corners all differ: red, green, blue and white."""
    picture = np.full((height, width, 3), 255, np.uint8)
    picture[: height // 2, : width // 2] = (255, 0, 0)
    picture[: height // 2, width // 2 :] = (0, 255, 0)
    picture[height // 2 :, : width // 2] = (0, 0, 255)
    return picture


def _corners(picture: Pixels) -> list[list[int]]:
    """Get the colours near the corners, rounded to full strength or none."""
    sides = [(0.1, 0.1), (0.1, 0.9), (0.9, 0.1), (0.9, 0.9)]
    height, width = picture.shape[:2]
    return [(picture[int(y * height), int(x * width)] > 127).tolist() for y, x in sides]


def _problem(data: bytes) -> PhotoProblem:
    """Read a photo that should be refused."""
    with pytest.raises(PhotoError) as caught:
        read_photo(data)
    return caught.value.problem


def _huge_png(width: int, height: int) -> bytes:
    """Make a small PNG that claims to be huge."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        check = zlib.crc32(kind + data)
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", check)

    header = chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    return b"\x89PNG\r\n\x1a\n" + header + chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b"")


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
def test_supported_formats(kind: str) -> None:
    """Each supported format is read at the size used for tracing."""
    picture = read_photo(encode(_quarters(), kind))
    assert picture.shape == (1800, 2400, 3)
    assert _corners(picture) == _corners(_quarters())


@pytest.mark.parametrize(
    ("width", "height", "expected"),
    [(3000, 1000, (800, 2400, 3)), (100, 300, (1800, 600, 3)), (5000, 1, (1, 2400, 3))],
)
def test_scaled_without_stretching(width: int, height: int, expected: tuple[int, ...]) -> None:
    """Photos of any shape are fitted to the board, larger or smaller."""
    assert read_photo(encode(_quarters(width, height), "PNG")).shape == expected


@pytest.mark.parametrize("orientation", list(_STORED))
def test_orientation(orientation: int) -> None:
    """Photos are turned the right way up (FR-004)."""
    turn = _STORED[orientation]
    image = Image.fromarray(_quarters())
    stored = image if turn is None else image.transpose(turn)
    data = encode(np.asarray(stored), orientation=orientation)
    # The test's own table must agree with the standard, as Pillow reads it.
    assert ImageOps.exif_transpose(Image.open(io.BytesIO(data))).size == (1200, 900)
    picture = read_photo(data)
    assert picture.shape == (1800, 2400, 3)
    assert _corners(picture) == _corners(_quarters())


def test_transparency_becomes_white() -> None:
    """Transparent areas are treated as paper."""
    image = Image.new("RGBA", (120, 90), (0, 0, 0, 0))
    file = io.BytesIO()
    image.save(file, "PNG")
    assert read_photo(file.getvalue()).min() == 255


def test_unsupported_files() -> None:
    """Other formats, and files that are not pictures, are refused whatever their name says."""
    for kind in ("TIFF", "GIF"):
        assert _problem(encode(_quarters(), kind)) is PhotoProblem.UNSUPPORTED
    for data in (b"", b"This is not a photo.", b"<svg xmlns='http://www.w3.org/2000/svg'/>"):
        assert _problem(data) is PhotoProblem.UNSUPPORTED


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
def test_damaged_files(kind: str) -> None:
    """Files that are cut short are refused."""
    data = encode(blackboard().picture, kind)
    assert _problem(data[: len(data) // 2]) is PhotoProblem.DAMAGED


@pytest.mark.parametrize("size", [(10_000, 5_001), (60_000, 60_000)])
def test_too_many_pixels(monkeypatch: pytest.MonkeyPatch, size: tuple[int, int]) -> None:
    """A small file that would fill the memory is refused without being decoded."""

    def load(image: Image.Image) -> None:
        pytest.fail(f"Decoded {image.size}")

    monkeypatch.setattr(Image.Image, "load", load)
    assert _problem(_huge_png(*size)) is PhotoProblem.TOO_LARGE
