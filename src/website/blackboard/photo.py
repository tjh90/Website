"""Reads uploaded photos safely. No web or storage imports.

A photo is only ever held in memory while it is read; nothing here writes it anywhere.
"""

import io
from enum import Enum, auto
from typing import Final

import numpy as np
import numpy.typing as npt
from PIL import Image, ImageOps, UnidentifiedImageError

from website.blackboard.board import BOARD_HEIGHT, BOARD_WIDTH

# Pixels per board unit in the pictures that are traced. More shows finer detail, but takes longer.
RESOLUTION: Final = 2
MAX_PIXELS: Final = 50_000_000

_FORMATS: Final = ("JPEG", "PNG", "WEBP")
_WIDTH: Final = BOARD_WIDTH * RESOLUTION
_HEIGHT: Final = BOARD_HEIGHT * RESOLUTION
# Everything that Pillow raises for damaged files.
_DAMAGE: Final = (OSError, SyntaxError, ValueError, EOFError, IndexError, TypeError)

type Picture = npt.NDArray[np.uint8]


class PhotoProblem(Enum):
    """Why a photo cannot be used."""

    TOO_LARGE = auto()
    UNSUPPORTED = auto()
    DAMAGED = auto()


class PhotoError(ValueError):
    """A photo that cannot be used.

    Attributes:
        problem: What is wrong with it.
    """

    def __init__(self, problem: PhotoProblem) -> None:
        """Create the error.

        Args:
            problem: What is wrong with the photo.
        """
        super().__init__(problem.name)
        self.problem = problem


def _open(data: bytes) -> Image.Image:
    """Read a photo's header, without decoding its pixels.

    Args:
        data: The contents of the file.

    Returns:
        The image, not loaded yet.

    Raises:
        PhotoError: If it is not a supported photo of an acceptable size.
    """
    try:
        image = Image.open(io.BytesIO(data), formats=_FORMATS)
    except UnidentifiedImageError:
        raise PhotoError(PhotoProblem.UNSUPPORTED) from None
    except Image.DecompressionBombError:
        raise PhotoError(PhotoProblem.TOO_LARGE) from None
    except _DAMAGE:
        raise PhotoError(PhotoProblem.DAMAGED) from None
    if image.width * image.height > MAX_PIXELS:
        raise PhotoError(PhotoProblem.TOO_LARGE)
    return image


def _upright(image: Image.Image) -> Image.Image:
    """Decode an image the right way up, on white if it is partly transparent.

    Args:
        image: The image.

    Returns:
        The image in red, green and blue.
    """
    # JPEGs can be decoded at a fraction of their size, which is much quicker. The photo may be
    # stored on its side, so neither side may become smaller than the longer one needed.
    image.draft("RGB", (_WIDTH, _WIDTH))
    image = ImageOps.exif_transpose(image)
    if image.has_transparency_data:
        layer = image.convert("RGBA")
        image = Image.new("RGBA", layer.size, "white")
        image.alpha_composite(layer)
    return image.convert("RGB")


def read_photo(data: bytes) -> Picture:
    """Read a photo at the size used for tracing.

    Args:
        data: The contents of the uploaded file.

    Returns:
        The upright picture (rows, columns, and red, green and blue), scaled without stretching to
        the largest size that fits the board at :data:`RESOLUTION`.

    Raises:
        PhotoError: If the photo cannot be used.
    """
    with _open(data) as opened:
        try:
            image = _upright(opened)
        except _DAMAGE:
            raise PhotoError(PhotoProblem.DAMAGED) from None
    scale = min(_WIDTH / image.width, _HEIGHT / image.height)
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    # Averaging is the quickest way to shrink without losing thin lines.
    how = Image.Resampling.BOX if scale < 1 else Image.Resampling.BICUBIC
    return np.asarray(image.resize(size, how), np.uint8)
