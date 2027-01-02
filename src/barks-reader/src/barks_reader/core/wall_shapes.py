"""Tiles that are not rectangles: a panel's shape, and what is drawn by it. Kivy-free.

A tile of the wall of irregular panels is a rectangle as every wall's is, as far as where it goes
and where it is tapped. Its picture is what the page has in that rectangle, and its shape says
which of it is the panel: the rest is its neighbors', which the wall leaves out or shows dimmed.

A shape is a panel's corners in their order, as parts of its page's width and height from the
page's top left. So it fits the page at any size, and the rectangle round it is the tile.

Pillow only: numpy is not in the built app.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from PIL import Image, ImageChops, ImageDraw, ImageFont

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

type Point = tuple[float, float]
type Shape = tuple[Point, ...]

# How much of a neighbor's own color is left when it is dimmed: the rest is the wall's ground.
NEIGHBORS_SHARE: Final = 0.3
# The comics' own yellow, of the frame of the tile in focus and of the panel lit on its page.
FRAME_RGB: Final = (255, 209, 0)
# The line round a panel that is marked out, and the words at it.
MARK_RGB: Final = (240, 230, 204)

# A corner moves no further than this many times the distance its sides do: past a sharp one,
# their lines meet far away.
_MOST_MITER = 3.0
# A mask is drawn this many times its size, and made smaller, for smooth edges.
_FINER = 4
# Between the lines of a note, as a part of the font's size.
_NOTE_LEADING = 0.1

_CLEAR = 0
_OPAQUE = 255


@dataclass(frozen=True, slots=True)
class WallShapes:
    """What a wall whose tiles have shapes has that another has not.

    Attributes:
        shape_of: Returns a tile's shape.
        note_of: Returns what is written at a tile that is marked out, in the corner it leaves
            empty: one line of words or more. None for the rest.

    """

    shape_of: Callable[[Any], Shape]
    note_of: Callable[[Any], str | None]


def box_round(shape: Iterable[Point]) -> tuple[float, float, float, float]:
    """Return the left, top, right and foot of the rectangle round a shape."""
    across, down = zip(*shape, strict=True)
    return min(across), min(down), max(across), max(down)


def placed(shape: Shape, left: float, top: float, width: float, height: float) -> Shape:
    """Return a shape fitted into a rectangle, which it just fills.

    Args:
        shape: The shape.
        left: The rectangle's left edge.
        top: Its top edge: down is more, as on the page.
        width: How wide it is.
        height: How tall it is.

    """
    x0, y0, x1, y1 = box_round(shape)
    return tuple(
        (left + width * (x - x0) / (x1 - x0), top + height * (y - y0) / (y1 - y0)) for x, y in shape
    )


def grown(shape: Shape, by: float) -> Shape:
    """Return a shape with every side moved out, or in when `by` is less than 0.

    Args:
        shape: The shape, in units that are the same across and down: pixels.
        by: How far, in the same units.

    """
    # Two corners in one place have no side between them.
    corners = [p for i, p in enumerate(shape) if p != shape[i - 1]]
    after = [*corners[1:], corners[0]]
    turns = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(corners, after, strict=True))
    way = math.copysign(1.0, turns)

    def outward(start: Point, end: Point) -> Point:
        across, down = end[0] - start[0], end[1] - start[1]
        length = math.hypot(across, down)
        return way * down / length, -way * across / length

    sides = [outward(start, end) for start, end in zip(corners, after, strict=True)]
    moved = []
    for i, (x, y) in enumerate(corners):
        before, past = sides[i - 1], sides[i]
        meet = 1 + before[0] * past[0] + before[1] * past[1]
        step = by / max(meet, 2 / _MOST_MITER**2)
        moved.append((x + step * (before[0] + past[0]), y + step * (before[1] + past[1])))
    return tuple(moved)


def shape_mask(shape: Shape, size: tuple[int, int]) -> Image.Image:
    """Return a picture of a shape: opaque inside it and clear outside, with smooth edges.

    Args:
        shape: The shape, in pixels.
        size: The picture's width and height.

    Returns:
        The mask, in "L" mode.

    """
    return _drawn_fine(size, lambda draw: draw.polygon(_finer(shape), fill=_OPAQUE))


def cut_to_shape(picture: Image.Image, shape: Shape) -> Image.Image:
    """Return a tile's picture with all but the panel transparent.

    What is there is not lost: taking the transparency off shows the neighbors.

    Args:
        picture: The picture, which the shape just fills.
        shape: The panel's shape.

    Returns:
        The picture in RGBA.

    """
    cut = picture.convert("RGBA")
    cut.putalpha(shape_mask(placed(shape, 0, 0, *cut.size), cut.size))
    return cut


def lit_page(page: Image.Image, shape: Shape, ground: str, frame_width: float) -> Image.Image:
    """Return a page dimmed toward the wall's ground, but for one panel, which has a frame.

    Args:
        page: The page, at the size it is to be drawn.
        shape: The panel's shape, as parts of that page.
        ground: The wall's ground, as "#3c4a56".
        frame_width: How wide the frame is, in pixels. It is drawn round the outside.

    Returns:
        The page in RGB.

    """
    whole = page.convert("RGB")
    corners = tuple((x * whole.width, y * whole.height) for x, y in shape)
    lit = Image.blend(Image.new("RGB", whole.size, ground), whole, NEIGHBORS_SHARE)
    panel = shape_mask(corners, whole.size)
    lit.paste(whole, (0, 0), panel)
    # As wide again inside the shape, which the panel then covers.
    line = _finer((*corners, *corners[:2]))
    frame = _drawn_fine(
        whole.size,
        lambda draw: draw.line(
            line, fill=_OPAQUE, width=round(2 * frame_width * _FINER), joint="curve"
        ),
    )
    lit.paste(FRAME_RGB, (0, 0), ImageChops.subtract(frame, panel))
    return lit


def _finer(shape: Iterable[Point]) -> list[Point]:
    return [(x * _FINER, y * _FINER) for x, y in shape]


def _drawn_fine(
    size: tuple[int, int], draw_on: Callable[[ImageDraw.ImageDraw], None]
) -> Image.Image:
    mask = Image.new("L", (size[0] * _FINER, size[1] * _FINER), _CLEAR)
    draw_on(ImageDraw.Draw(mask))
    return mask.reduce(_FINER)


def note_words(text: str, font_file: str, size: float) -> Image.Image:
    """Return a tile's note as a picture, not yet turned, its lines one under the other.

    It is some times the size it is to be drawn, for `turned_words` to make smooth.

    Args:
        text: The note, of one line or more.
        font_file: The font it is in.
        size: How tall the font is, in pixels as drawn.

    Returns:
        The words in "L" mode: opaque where a letter is.

    """
    font = ImageFont.truetype(font_file, size * _FINER)
    spacing = size * _FINER * _NOTE_LEADING
    drawing = ImageDraw.Draw(Image.new("L", (1, 1)))
    left, top, right, foot = drawing.multiline_textbbox((0, 0), text, font, spacing=spacing)
    words = Image.new("L", (math.ceil(right - left), math.ceil(foot - top)), _CLEAR)
    ImageDraw.Draw(words).multiline_text(
        (-left, -top), text, _OPAQUE, font, spacing=spacing, align="right"
    )
    return words


def size_drawn(words: Image.Image) -> tuple[float, float]:
    """Return the width and height that `note_words`' picture is to have when it is drawn."""
    return words.width / _FINER, words.height / _FINER


def turned_words(words: Image.Image, angle: float) -> Image.Image:
    """Return a note's words turned, at the size they are drawn, in RGBA.

    Args:
        words: The words, as `note_words`.
        angle: How far to turn them, in degrees, against the clock.

    """
    mask = words.rotate(angle, Image.Resampling.BICUBIC, expand=True).reduce(_FINER)
    turned = Image.new("RGBA", mask.size, MARK_RGB)
    turned.putalpha(mask)
    return turned


@dataclass(frozen=True, slots=True)
class NotePlace:
    """Where a tile's note goes.

    Attributes:
        center: The middle of its words, in pixels from the tile's top left.
        angle: How far the words are turned, in degrees, against the clock.

    """

    center: Point
    angle: float


def place_of_note(
    corners: Shape, room: tuple[float, float], size: tuple[float, float], clear: float
) -> NotePlace | None:
    """Find a place for a tile's note in the lower right corner that its panel leaves empty.

    The words run along the panel's own edge there: the longest it has that faces down and to
    the right.

    Args:
        corners: The panel's shape, in pixels from the tile's top left.
        room: The tile's width and height.
        size: The width and height of the words, before they are turned.
        clear: How far they are to be from the edge.

    Returns:
        The place, as near the middle of the edge as the tile has room for it; None when it has
        none.

    """
    after = (*corners[1:], corners[0])
    turns = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(corners, after, strict=True))
    # Each side from its lower left end, as the one that faces that way has it: with the corners
    # taken clockwise as they are seen, it is gone along the other way.
    ends = zip(after, corners, strict=True) if turns > 0 else zip(corners, after, strict=True)
    facing = [(low, high) for low, high in ends if high[0] > low[0] and high[1] < low[1]]
    if not facing:
        return None
    low, right = max(facing, key=lambda side: math.dist(*side))
    length = math.dist(low, right)
    along = ((right[0] - low[0]) / length, (right[1] - low[1]) / length)
    away = (-along[1], along[0])  # square to the edge, down and to the right
    half_width, half_height = size[0] / 2, size[1] / 2
    # How far from its middle the words reach, once turned.
    reach = (
        half_width * abs(along[0]) + half_height * abs(away[0]),
        half_width * abs(along[1]) + half_height * abs(away[1]),
    )
    off = clear + half_height
    steps = 200
    for step in sorted(range(steps + 1), key=lambda s: abs(s - steps / 2)):
        part = length * step / steps
        center = (
            low[0] + along[0] * part + away[0] * off,
            low[1] + along[1] * part + away[1] * off,
        )
        if all(
            reach[way] <= center[way] and center[way] + reach[way] <= room[way] for way in (0, 1)
        ):
            return NotePlace(center, math.degrees(math.atan2(-along[1], along[0])))
    return None
