"""Turns a picture of handwriting into board items. No web or storage imports.

The steps are explained in specs/005-blackboard-photo-import/research.md R4. Lengths in pixels are
at the size given by :func:`website.blackboard.photo.read_photo`, which is two per board unit.
"""

import math
from collections import defaultdict
from dataclasses import dataclass
from enum import Enum, auto
from functools import cached_property
from typing import Final

import cv2
import numpy as np
import numpy.typing as npt

from website.blackboard.board import (
    MAX_ITEMS,
    MAX_POINTS,
    MAX_THICKNESS,
    UNSAVED_ID,
    Colour,
    Item,
    Point,
)
from website.blackboard.photo import RESOLUTION, Picture

type _Mask = npt.NDArray[np.uint8]
type _Integers = npt.NDArray[np.int32]
type _Reals = npt.NDArray[np.float64]
# A line one pixel wide, as indices into the flattened picture.
type _Path = list[int]

# The background is what remains of the picture without anything narrower than half this window.
_BACKGROUND_SHRINK: Final = 8
_BACKGROUND_WINDOW: Final = 61
# How far from the background counts as a mark when telling a blackboard from paper.
_CLEARLY_DIFFERENT: Final = 50
# Contrast, from 0 to 255, that is too faint to consider.
_FAINT: Final = 15
_LEAST_MARKED_PIXELS: Final = 50
_LEAST_AREA: Final = 60
_LEAST_CLEAR_SHARE: Final = 0.35
_CLOSING: Final = 5
_SMOOTHING: Final = 1.5
# Small marks, in multiples of the usual line thickness: their size, and how near writing they are.
_SMALL: Final = 4
_NEAR: Final = 8
_LEAST_SMALL: Final = 0.5
# Marks along the edge of the photo, in multiples of the usual line thickness.
_EDGE_DISTANCE: Final = 1
_EDGE_WIDTH: Final = 4
_EDGE_PROPORTIONS: Final = 4
# Ends this near each other, at a junction, may belong to the same stroke.
_JUNCTION: Final = 6
_DIRECTION_LENGTH: Final = 18
_LEAST_STRAIGHTNESS: Final = 0.5
_PATH_SMOOTHING: Final = 9
# How far a simplified path may stray, in board units.
_TOLERANCE: Final = 0.6
# Beyond these there is certainly too much detail, and going on would be slow.
_MOST_MARKS: Final = MAX_ITEMS * 5
_MOST_LINE_PIXELS: Final = 500_000
# Hues in degrees of the palette in the stylesheet.
_HUES: Final = {
    Colour.RED: 0,
    Colour.ORANGE: 30,
    Colour.YELLOW: 48,
    Colour.GREEN: 131,
    Colour.BLUE: 207,
    Colour.PURPLE: 255,
    Colour.PINK: 339,
}
_LEAST_COLOURFUL: Final = 0.2


class TracingProblem(Enum):
    """Why a picture cannot be traced."""

    NOTHING_FOUND = auto()
    TOO_DETAILED = auto()


class TracingError(ValueError):
    """A picture that cannot be turned into a drawing.

    Attributes:
        problem: What is wrong with it.
    """

    def __init__(self, problem: TracingProblem) -> None:
        """Create the error.

        Args:
            problem: What is wrong with the picture.
        """
        super().__init__(problem.name)
        self.problem = problem


@dataclass(frozen=True, slots=True)
class _Thresholds:
    """How strong marks must be. The first two are shares of the automatic threshold.

    Attributes:
        clear: Contrast of a clear mark.
        joined: Contrast, as a share of a clear mark's, that is enough next to one.
        least: The least contrast of a clear mark, from 0 to 255, whatever the threshold.
    """

    clear: float
    joined: float
    least: int


# Pen strokes fade more than chalk, and paper has no smears that lower thresholds would let in.
# (Chalk measured about 85 or more, and smears about 25.)
_BLACKBOARD: Final = _Thresholds(clear=1.0, joined=0.6, least=45)
_PAPER: Final = _Thresholds(clear=0.8, joined=0.5, least=30)


@dataclass(frozen=True)
class _Scene:
    """A picture and its background.

    Attributes:
        picture: The picture.
        background: What it would look like without marks.
        paper: Whether it has dark marks on a light background.
        contrast: How much each pixel differs from the background, from 0 to 255.
    """

    picture: Picture
    background: Picture
    paper: bool
    contrast: _Mask

    @cached_property
    def _flat(self) -> tuple[Picture, Picture]:
        """The picture and background as lists of pixels."""
        return self.picture.reshape(-1, 3), self.background.reshape(-1, 3)

    def colour(self, pixels: npt.NDArray[np.intp]) -> Colour:
        """Match some pixels to the palette.

        Args:
            pixels: Their indices in the flattened picture.

        Returns:
            The colour nearest in hue; white for black, grey and white marks.
        """
        picture, background = self._flat
        ink = np.median(picture[pixels], axis=0)
        if self.paper:  # Ink takes away light, so allow for the light that there was.
            ink = 255 * np.minimum(ink / np.maximum(np.median(background[pixels], axis=0), 1), 1)
        strongest, weakest = float(ink.max()), float(ink.min())
        if strongest - weakest < _LEAST_COLOURFUL * (255 if self.paper else max(strongest, 1)):
            return Colour.WHITE
        hsv = cv2.cvtColor(ink.astype(np.uint8).reshape(1, 1, 3), cv2.COLOR_RGB2HSV_FULL)
        hue = float(hsv[0, 0, 0]) * 360 / 255

        def distance(colour: Colour) -> float:
            apart = abs(hue - _HUES[colour])
            return min(apart, 360 - apart)

        return min(_HUES, key=distance)


def _label(marks: _Mask) -> tuple[int, _Integers, _Integers]:
    """Number the separate marks. Number 0 is everything else.

    Args:
        marks: The marks.

    Returns:
        How many numbers there are, the number of each pixel, and OpenCV's statistics of each.
    """
    count, labels, stats, _ = cv2.connectedComponentsWithStats(marks)
    return count, np.asarray(labels, np.int32), np.asarray(stats, np.int32)


def _extremes(picture: Picture) -> tuple[_Mask, _Mask]:
    """Find the weakest and strongest of red, green and blue at each pixel.

    Args:
        picture: The picture.

    Returns:
        The weakest and the strongest.
    """
    red, green, blue = cv2.split(picture)  # Many times faster than NumPy's min and max.
    weakest = cv2.min(cv2.min(red, green), blue)
    strongest = cv2.max(cv2.max(red, green), blue)
    return np.asarray(weakest, np.uint8), np.asarray(strongest, np.uint8)


def _examine(picture: Picture) -> _Scene:
    """Separate a picture's marks from its background.

    Args:
        picture: The picture.

    Returns:
        The scene. Glare, shadows and uneven light are part of its background.
    """
    height, width = picture.shape[:2]
    soft = cv2.GaussianBlur(picture, (0, 0), 2)
    small = cv2.resize(
        soft,
        (max(1, width // _BACKGROUND_SHRINK), max(1, height // _BACKGROUND_SHRINK)),
        interpolation=cv2.INTER_AREA,
    )
    background = np.asarray(
        cv2.resize(cv2.medianBlur(small, _BACKGROUND_WINDOW), (width, height)), np.uint8
    )
    weakest, strongest = _extremes(np.asarray(soft, np.uint8))
    background_weakest, background_strongest = _extremes(background)
    lighter = strongest.astype(np.float32) - background_strongest
    darker = background_weakest.astype(np.float32) - weakest
    light = int(np.count_nonzero(lighter > _CLEARLY_DIFFERENT))
    dark = int(np.count_nonzero(darker > _CLEARLY_DIFFERENT))
    if min(light, dark) * 3 > max(light, dark):  # Not decisive, so go by the background.
        paper = float(np.median(background_strongest)) > 127
    else:
        paper = dark > light
    # On paper, the share of the light that the ink absorbs is the same in shadow.
    contrast = 255 * darker / np.maximum(background_weakest, 1) if paper else lighter
    return _Scene(picture, background, paper, np.clip(contrast, 0, 255).astype(np.uint8))


def _find_marks(scene: _Scene) -> _Mask:
    """Find the pixels that belong to marks.

    Args:
        scene: The scene.

    Returns:
        The marks, 255 where there is one. Smears and very small specks are left out.

    Raises:
        TracingError: If there are no marks, or far too many.
    """
    contrast = scene.contrast
    thresholds = _PAPER if scene.paper else _BLACKBOARD
    if np.count_nonzero(contrast > thresholds.least) < _LEAST_MARKED_PIXELS:
        raise TracingError(TracingProblem.NOTHING_FOUND)
    considered = contrast[contrast > _FAINT].reshape(-1, 1)
    automatic, _ = cv2.threshold(considered, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    clear = max(automatic * thresholds.clear, thresholds.least)
    joined = (contrast > clear * thresholds.joined).astype(np.uint8)
    count, labels, stats = _label(joined)
    areas = stats[:, cv2.CC_STAT_AREA]
    clear_share = np.bincount(labels[contrast > clear], minlength=count) / areas
    kept = (areas >= _LEAST_AREA) & (clear_share >= _LEAST_CLEAR_SHARE)
    kept[0] = False
    if np.count_nonzero(kept) > _MOST_MARKS:
        raise TracingError(TracingProblem.TOO_DETAILED)
    marks = kept[labels].astype(np.uint8) * 255
    # Fill the gaps in grainy chalk, then smooth the outline so that thinning leaves few spurs.
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (_CLOSING, _CLOSING))
    marks = cv2.morphologyEx(marks, cv2.MORPH_CLOSE, disc)
    return (cv2.GaussianBlur(marks, (0, 0), _SMOOTHING) > 127).astype(np.uint8) * 255


def _along_edge(stats: _Integers, pen: float, height: int, width: int) -> npt.NDArray[np.bool_]:
    """Find marks that run along the edge of the photo, such as a sliver of the frame or table.

    Args:
        stats: OpenCV's statistics of each mark.
        pen: The usual line thickness.
        height: The picture's height.
        width: The picture's width.

    Returns:
        Whether each mark is one of these.
    """
    left, top = stats[:, cv2.CC_STAT_LEFT], stats[:, cv2.CC_STAT_TOP]
    across, down = stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT]
    near = _EDGE_DISTANCE * pen
    beside = (left <= near) | (left + across >= width - near)
    level = (top <= near) | (top + down >= height - near)
    narrow, low = across <= _EDGE_WIDTH * pen, down <= _EDGE_WIDTH * pen
    return (beside & narrow & (down >= _EDGE_PROPORTIONS * across)) | (
        level & low & (across >= _EDGE_PROPORTIONS * down)
    )


def _drop_specks(scene: _Scene, marks: _Mask, lines: _Mask, half_widths: _Reals) -> _Mask:
    """Leave out specks and marks along the edge of the photo, but keep dots that go with writing.

    Args:
        scene: The scene.
        marks: The marks.
        lines: Their centre lines.
        half_widths: The distance of each pixel from the outside of its mark.

    Returns:
        The centre lines of the marks to keep.

    Raises:
        TracingError: If there are more than the board can hold.
    """
    height, width = marks.shape
    _, labels, stats = _label(marks)
    pen = 2 * float(np.median(half_widths[lines > 0]))
    size = np.maximum(stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT])
    edge = _along_edge(stats, pen, height, width)
    large = (size >= _SMALL * pen) & ~edge
    large[0] = False
    if np.count_nonzero(large) > MAX_ITEMS:  # Each becomes at least one item.
        raise TracingError(TracingProblem.TOO_DETAILED)
    kept = large.copy()
    if large.any():
        in_large = large[labels]
        distances, sources = cv2.distanceTransformWithLabels(
            (~in_large).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
        )
        nearest = np.asarray(sources, np.int32)
        mark_at = np.zeros(int(nearest.max()) + 1, np.int32)
        mark_at[nearest[in_large]] = labels[in_large]
        colours: dict[int, Colour] = {}

        def colour(label: int) -> Colour:
            if label not in colours:
                x, y, w, h = stats[label, :4]
                rows, columns = np.nonzero(labels[y : y + h, x : x + w] == label)
                depths = half_widths[rows + y, columns + x]
                core = depths >= min(2.5, depths.max())  # Edges are a blend with the background.
                colours[label] = scene.colour((rows[core] + y) * width + columns[core] + x)
            return colours[label]

        small = ~large & ~edge & (size >= _LEAST_SMALL * pen)
        small[0] = False
        for label in np.flatnonzero(small).tolist():
            x, y, w, h = stats[label, :4]
            area = np.s_[y : y + h, x : x + w]
            away = np.where(labels[area] == label, distances[area], np.inf)
            closest = np.unravel_index(int(away.argmin()), away.shape)
            if away[closest] < _NEAR * pen:
                kept[label] = colour(label) is colour(int(mark_at[nearest[area][closest]]))
    return np.where(kept[labels], lines, 0).astype(np.uint8)


def _neighbours(lines: _Mask) -> dict[int, list[int]]:
    """Find which pixels of the centre lines are connected.

    Args:
        lines: The centre lines. No line may touch the edge of the array.

    Returns:
        The neighbours of each pixel. A diagonal step is left out where two straight ones exist.
    """
    width = lines.shape[1]
    pixels = set(np.flatnonzero(lines).tolist())
    found: dict[int, list[int]] = {}
    for pixel in pixels:
        near = [n for n in (pixel - width, pixel + width, pixel - 1, pixel + 1) if n in pixels]
        for row in (-width, width):
            if pixel + row not in pixels:
                near += [
                    pixel + row + side
                    for side in (-1, 1)
                    if pixel + row + side in pixels and pixel + side not in pixels
                ]
        found[pixel] = near
    return found


def _split_at_junctions(neighbours: dict[int, list[int]]) -> list[_Path]:
    """Cut the centre lines into paths that run between ends and junctions.

    Args:
        neighbours: The connected pixels.

    Returns:
        The paths. A closed loop starts and ends at the same pixel.
    """
    nodes = [pixel for pixel, near in neighbours.items() if len(near) != 2]
    is_node = set(nodes)
    walked: set[tuple[int, int]] = set()
    paths: list[_Path] = []
    for start in (*nodes, *neighbours):  # Whatever is left after the nodes is a loop.
        if not neighbours[start]:
            if start in is_node:
                paths.append([start])
                is_node.discard(start)
            continue
        for step in neighbours[start]:
            if (start, step) in walked:
                continue
            path = [start, step]
            walked.update(((start, step), (step, start)))
            while path[-1] not in is_node:
                here = path[-1]
                onward = [n for n in neighbours[here] if (here, n) not in walked]
                if not onward:
                    break
                walked.update(((here, onward[0]), (onward[0], here)))
                path.append(onward[0])
            paths.append(path)
    return paths


def _is_spur(path: _Path, neighbours: dict[int, list[int]], half_widths: _Reals) -> bool:
    """Tell whether a path is only an artefact of thinning a line with a rough outline.

    Args:
        path: The path.
        neighbours: The connected pixels.
        half_widths: Half the line's thickness at each pixel, flattened.

    Returns:
        Whether it is a side branch that barely leaves the line it belongs to.
    """
    free = [len(neighbours[path[end]]) == 1 for end in (0, -1)]
    if free[0] == free[1]:
        return False
    junction = path[-1] if free[0] else path[0]
    return len(path) < 1.3 * half_widths[junction] + 2


def _is_leftover(stroke: _Path, neighbours: dict[int, list[int]]) -> bool:
    """Tell whether a stroke is only a scrap from inside a junction.

    Args:
        stroke: The stroke.
        neighbours: The connected pixels.

    Returns:
        Whether it is tiny and both of its ends are part of other lines.
    """
    ends = (stroke[0], stroke[-1])
    return len(stroke) <= _JUNCTION and all(len(neighbours[end]) > 1 for end in ends)


@dataclass(frozen=True, slots=True)
class _End:
    """One end of a path.

    Attributes:
        path: The number of the path.
        last: Whether it is the last pixel and not the first.
        row: Its row.
        column: Its column.
        direction: The direction of the path as it arrives there, as a unit of rows and columns.
    """

    path: int
    last: bool
    row: int
    column: int
    direction: tuple[float, float]


def _end(number: int, path: _Path, width: int, *, last: bool) -> _End:
    """Describe one end of a path.

    Args:
        number: The number of the path.
        path: The path.
        width: The picture's width.
        last: Whether to describe its last pixel and not its first.

    Returns:
        The end.
    """
    back = min(len(path) - 1, _DIRECTION_LENGTH)
    row, column = divmod(path[-1] if last else path[0], width)
    from_row, from_column = divmod(path[-1 - back] if last else path[back], width)
    length = math.dist((row, column), (from_row, from_column)) or 1
    direction = ((row - from_row) / length, (column - from_column) / length)
    return _End(number, last, row, column, direction)


def _match_ends(paths: list[_Path], width: int) -> dict[tuple[int, bool], tuple[int, bool]]:
    """Pair the ends that meet at junctions, straightest first, as a hand would have drawn them.

    Args:
        paths: The paths.
        width: The picture's width.

    Returns:
        For each matched end (path number, and whether it is the last pixel), the other one.
    """
    ends = [
        _end(number, path, width, last=last)
        for number, path in enumerate(paths)
        if len(path) > 1
        for last in (False, True)
    ]
    cells: defaultdict[tuple[int, int], list[_End]] = defaultdict(list)
    for end in ends:
        cells[end.row // _JUNCTION, end.column // _JUNCTION].append(end)
    candidates: list[tuple[float, int, bool, int, bool]] = []
    for one in ends:
        row, column = one.row // _JUNCTION, one.column // _JUNCTION
        for cell in ((row + down, column + across) for down in (-1, 0, 1) for across in (-1, 0, 1)):
            for other in cells.get(cell, ()):
                if one.path >= other.path:
                    continue
                if math.dist((one.row, one.column), (other.row, other.column)) > _JUNCTION:
                    continue
                bend = math.sumprod(one.direction, other.direction)
                if bend < -_LEAST_STRAIGHTNESS:
                    candidates.append((bend, one.path, one.last, other.path, other.last))
    matches: dict[tuple[int, bool], tuple[int, bool]] = {}
    for _, path, last, other_path, other_last in sorted(candidates):
        one_end, other_end = (path, last), (other_path, other_last)
        if one_end not in matches and other_end not in matches:
            matches[one_end] = other_end
            matches[other_end] = one_end
    return matches


def _join(paths: list[_Path], width: int) -> list[_Path]:
    """Join paths that continue each other across junctions.

    Args:
        paths: The paths.
        width: The picture's width.

    Returns:
        The strokes.
    """
    matches = _match_ends(paths, width)
    starts = [
        (number, last)
        for number in range(len(paths))
        for last in (False, True)
        if (number, last) not in matches
    ]
    starts += [(number, False) for number in range(len(paths))]  # Rings of joined paths.
    used: set[int] = set()
    strokes: list[_Path] = []
    for start in starts:
        stroke: _Path = []
        following: tuple[int, bool] | None = start
        while following is not None and following[0] not in used:
            number, from_last = following
            used.add(number)
            stroke += reversed(paths[number]) if from_last else paths[number]
            following = matches.get((number, not from_last))
        if stroke:
            strokes.append(stroke)
    return strokes


def _simplify(rows: npt.NDArray[np.intp], columns: npt.NDArray[np.intp]) -> list[Point]:
    """Smooth a path and reduce it to the points that matter.

    Args:
        rows: The row of each of its pixels.
        columns: The column of each of its pixels.

    Returns:
        The points in board units.
    """
    path = np.stack([columns, rows], axis=1).astype(np.float64)
    if len(path) > _PATH_SMOOTHING:
        margin = _PATH_SMOOTHING // 2
        padded = np.pad(path, ((margin, margin), (0, 0)), "edge")
        even = np.full(_PATH_SMOOTHING, 1 / _PATH_SMOOTHING)
        path = np.stack([np.convolve(padded[:, i], even, "valid") for i in (0, 1)], axis=1)
    curve = (path / RESOLUTION).astype(np.float32).reshape(-1, 1, 2)
    simple = np.rint(cv2.approxPolyDP(curve, _TOLERANCE, closed=False)).astype(int)
    points = [(int(x), int(y)) for x, y in simple.reshape(-1, 2)]
    return [p for i, p in enumerate(points) if i == 0 or p != points[i - 1]]


def trace(picture: Picture) -> tuple[Item, ...]:
    """Trace the writing and drawings in a picture.

    Args:
        picture: The picture, as read by :func:`website.blackboard.photo.read_photo`.

    Returns:
        The items, not stored yet. Longer ones come first (underneath), so that small ones can
        still be reached to erase them.

    Raises:
        TracingError: If there is nothing to trace, or more than the board can hold.
    """
    # A margin saves checking for the edge of the picture at every step along a line.
    picture = np.asarray(cv2.copyMakeBorder(picture, 1, 1, 1, 1, cv2.BORDER_REPLICATE), np.uint8)
    width = picture.shape[1]
    scene = _examine(picture)
    marks = _find_marks(scene)
    marks[[0, -1]] = 0
    marks[:, [0, -1]] = 0
    half_widths = np.asarray(cv2.distanceTransform(marks, cv2.DIST_L2, 5), np.float64)
    lines = np.asarray(cv2.ximgproc.thinning(marks), np.uint8)
    if not lines.any():
        raise TracingError(TracingProblem.NOTHING_FOUND)
    lines = _drop_specks(scene, marks, lines, half_widths)
    if np.count_nonzero(lines) > _MOST_LINE_PIXELS:
        raise TracingError(TracingProblem.TOO_DETAILED)

    half_widths = half_widths.reshape(-1)
    neighbours = _neighbours(lines)
    paths = [p for p in _split_at_junctions(neighbours) if not _is_spur(p, neighbours, half_widths)]
    strokes = [s for s in _join(paths, width) if not _is_leftover(s, neighbours)]
    items: list[Item] = []
    for stroke in sorted(strokes, key=len, reverse=True):
        pixels = np.array(stroke)
        thickness = round(2 * float(np.median(half_widths[pixels])) / RESOLUTION)
        thickness = min(max(thickness, 1), MAX_THICKNESS)
        colour = scene.colour(pixels)
        points = _simplify(pixels // width - 1, pixels % width - 1)
        # Pieces of a very long stroke share a point, so that there is no gap.
        for start in range(0, max(len(points) - 1, 1), MAX_POINTS - 1):
            piece = tuple(points[start : start + MAX_POINTS])
            items.append(Item(UNSAVED_ID, colour, piece, thickness))
    if not items:
        raise TracingError(TracingProblem.NOTHING_FOUND)
    if len(items) > MAX_ITEMS:
        raise TracingError(TracingProblem.TOO_DETAILED)
    return tuple(items)
