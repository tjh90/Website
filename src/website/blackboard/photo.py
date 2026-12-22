"""Reads uploaded photos safely. No web or storage imports.

A photo is only ever held in memory while it is read; nothing here writes it anywhere.
"""

import io
import math
from enum import Enum, auto
from typing import Annotated, Final, Self

import numpy as np
import numpy.typing as npt
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, model_validator

from website.blackboard.board import BOARD_HEIGHT, BOARD_WIDTH

# Pixels per board unit in the pictures that are traced. More shows finer detail, but takes longer.
RESOLUTION: Final = 2
MAX_PIXELS: Final = 50_000_000

_FORMATS: Final = ("JPEG", "PNG", "WEBP")
_WIDTH: Final = BOARD_WIDTH * RESOLUTION
_HEIGHT: Final = BOARD_HEIGHT * RESOLUTION
# Everything that Pillow raises for damaged files.
_DAMAGE: Final = (OSError, SyntaxError, ValueError, EOFError, IndexError, TypeError)

# The smallest area that can be cropped to, as a percentage of the photo each way.
_LEAST: Final = 5

type Picture = npt.NDArray[np.uint8]
type _Percentage = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]


class Crop(BaseModel):
    """The part of a photo to use, as percentages of the upright photo.

    Attributes:
        left: Distance of the left edge from the left of the photo.
        top: Distance of the top edge from the top of the photo.
        right: Distance of the right edge from the left of the photo.
        bottom: Distance of the bottom edge from the top of the photo.
    """

    model_config = ConfigDict(frozen=True)

    left: _Percentage = 0
    top: _Percentage = 0
    right: _Percentage = 100
    bottom: _Percentage = 100

    @model_validator(mode="after")
    def _check_size(self) -> Self:
        """Refuse edges that cross or are too close together.

        Returns:
            The area.

        Raises:
            ValueError: If the area is too small.
        """
        if min(self.right - self.left, self.bottom - self.top) < _LEAST:
            msg = f"The area must be at least {_LEAST}% of the photo each way"
            raise ValueError(msg)
        return self


WHOLE_PHOTO: Final = Crop()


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


def _cut(image: Image.Image, crop: Crop) -> Image.Image:
    """Cut out part of an upright image.

    Args:
        image: The image.
        crop: The part to keep.

    Returns:
        That part, at least one pixel each way.
    """
    left = min(round(image.width * crop.left / 100), image.width - 1)
    top = min(round(image.height * crop.top / 100), image.height - 1)
    right = max(round(image.width * crop.right / 100), left + 1)
    bottom = max(round(image.height * crop.bottom / 100), top + 1)
    return image.crop((left, top, right, bottom))


def _upright(image: Image.Image, crop: Crop) -> Image.Image:
    """Decode part of an image the right way up, on white if it is partly transparent.

    Args:
        image: The image.
        crop: The part to use.

    Returns:
        That part in red, green and blue.
    """
    # JPEGs can be decoded at a fraction of their size, which is much quicker. The photo may be
    # stored on its side, so neither side of the part used may become smaller than the longer one
    # needed.
    used = min(crop.right - crop.left, crop.bottom - crop.top) / 100
    side = math.ceil(_WIDTH / used)
    image.draft("RGB", (side, side))
    image = ImageOps.exif_transpose(image)
    if crop != WHOLE_PHOTO:
        image = _cut(image, crop)
    if image.has_transparency_data:
        layer = image.convert("RGBA")
        image = Image.new("RGBA", layer.size, "white")
        image.alpha_composite(layer)
    return image.convert("RGB")


def read_photo(data: bytes, crop: Crop = WHOLE_PHOTO) -> Picture:
    """Read a photo at the size used for tracing.

    Args:
        data: The contents of the uploaded file.
        crop: The part of the photo to use.

    Returns:
        That part of the upright picture (rows, columns, and red, green and blue), scaled without
        stretching to the largest size that fits the board at :data:`RESOLUTION`.

    Raises:
        PhotoError: If the photo cannot be used.
    """
    with _open(data) as opened:
        try:
            image = _upright(opened, crop)
        except _DAMAGE:
            raise PhotoError(PhotoProblem.DAMAGED) from None
    scale = min(_WIDTH / image.width, _HEIGHT / image.height)
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    # Averaging is the quickest way to shrink without losing thin lines.
    how = Image.Resampling.BOX if scale < 1 else Image.Resampling.BICUBIC
    return np.asarray(image.resize(size, how), np.uint8)
