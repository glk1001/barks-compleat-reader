"""Trim a panel cut from its page down to its art: no gutter, no border. Kivy-free.

A panel's box is a rectangle, and Barks's borders are drawn by hand: where one leans or
wavers, the box takes in some of the cream gutter beside it, and always the border's own
line. The panels the app shows elsewhere were cropped inside their borders by hand. This
does the same by looking: from each edge of the box, line by line, it finds where the
border's ink ends, fits a straight line through those ends, and cuts along it. A sound
effect that breaks out over the border is kept: on a line where art crosses the border,
only the paper outside it is cut away. What is cut is made transparent, so the panel can
be drawn over a picture, and the box is then trimmed to what is left.

A panel whose traced outline is not a rectangle is cut to the outline, less the border's
width. Pillow only: numpy is not in the built app.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PIL import Image, ImageChops, ImageDraw

if TYPE_CHECKING:
    from collections.abc import Sequence

    from comic_utils.panel_segmentation import RawOutline

# A pixel this light or lighter is paper: the pages are cream, not white, and JPEG speckles
# them. A border's ink is darker than _INK, and black: a dark brown or red is art.
_PAPER = 230
_INK = 128
_INK_GREYISH = 60
# Paper as art may sit on it, or the pale edge of a line: light, and nearly without colour.
# A pale yellow is as light, but coloured, and is kept.
_PALE = 190
_GREYISH = 40

# Lengths are in the pixels of the segments' page (a panel some 900 wide), and scaled to
# the scan's. Measured on the sound effects wall's 666 panels: a border is 3 to 5 pixels
# of ink, with a paler pixel or two each side of it.
_INK_EDGE = 3  # paler pixels the paper may end in before the ink proper
_MOST_BORDER = 10  # ink any thicker is art too: a black sky meeting the border
_BORDER_INK = 5  # a border's ink, where art as dark as it hides how thick it is
_MARGIN = 2  # cut this far past the ink, for the paler pixels inside it
_OFF_LINE = 4  # a border's end this far from the line through the others is art's
_BORDER_WIDTH = 7  # taken off a traced outline, which runs round the outside of the ink
_MIN_BAND = 6

# How far in from the box's edge a border is looked for, as a part of the panel's width or
# height: a sound effect that breaks out over the border can leave the box 4% beyond it.
_BAND = 0.05
# An edge is cut only if this much of it is seen to have a border there.
_MIN_SHARE = 0.25
# Nor any deeper than this part of the panel, nor along a line leaning more than this: a
# hand-drawn border leans a little, and a line that leans more is through art.
_MOST_CUT = 0.15
_MOST_LEAN = 0.02
# Where a border begins is fitted to a line this many times, the lines far from it put
# aside: art, not the border.
_FIT_ROUNDS = 3
# How much of the lines left over may be past the fitted line, for a border that wavers.
_WAVER = 0.95
# How many of the lines on the border must show how thick its ink is, to go by them.
_MIN_WIDTHS = 0.1

# A traced outline with this many corners, and no side that leans more than a border does, is
# a rectangle, and the look at the pixels does better than the trace.
_RECTANGLE_CORNERS = 4

# A bare strip along an edge is no deeper than this, in the segments' pixels, and the art is
# there again this soon after it. Measured on the 69 splashes of On the Wall, whose deepest is
# 21 pixels, and on the 1,448 panels of the other three walls.
_MOST_STRIP = 24
_STRIP_END = 3
# Paper is at least this light in its darkest colour, and no more coloured than this: that of
# the volumes is a cream.
_STRIP_PAPER = 215
_STRIP_CHROMA = 45
# Of 255: a line that is all bare but for a speck, and one that is mostly art again. A line of
# lettering is more paper than ink.
_ALL_BARE = 247
_ART_AGAIN = 115

_LEVELS = 256
_OPAQUE = 255
_CLEAR = 0
# Turns a line of 1s (paper-like) and 0s into a mask's: 1 is cut, 0 is kept.
_CUT_PAPER = bytes([_OPAQUE, _CLEAR, *([_OPAQUE] * 254)])

_FLIP = Image.Transpose.FLIP_LEFT_RIGHT
_TRANSPOSE = Image.Transpose.TRANSPOSE
# How to turn the box so an edge is on the left, and how to turn it back: left, right,
# top, bottom.
_EDGES: tuple[tuple[tuple[Image.Transpose, ...], tuple[Image.Transpose, ...]], ...] = (
    ((), ()),
    ((_FLIP,), (_FLIP,)),
    ((_TRANSPOSE,), (_TRANSPOSE,)),
    ((_TRANSPOSE, _FLIP), (_FLIP, _TRANSPOSE)),
)


def is_rectangle(outline: RawOutline) -> bool:
    """Return whether a panel is better trimmed by its pixels than by its traced outline."""
    if len(outline) != _RECTANGLE_CORNERS:
        return False
    return all(
        min(abs(x2 - x1), abs(y2 - y1)) <= _MOST_LEAN * max(abs(x2 - x1), abs(y2 - y1))
        for (x1, y1), (x2, y2) in zip(outline, (*outline[1:], outline[0]), strict=True)
    )


def art_mask(box: Image.Image, scale: float = 1.0) -> Image.Image:
    """Return what of a panel's box is its art: opaque there, clear for gutter and border.

    Args:
        box: The box cut from the page.
        scale: How many of the scan's pixels there are to one of the segments' page.

    Returns:
        The mask, in "L" mode.

    """
    gray = box.convert("L")
    red, green, blue = box.convert("RGB").split()
    lightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    darkest = ImageChops.darker(ImageChops.darker(red, green), blue)
    chroma = ImageChops.subtract(lightest, darkest)
    flags = (
        gray.point(_below(_PAPER)),
        ImageChops.darker(gray.point(_below(_INK)), chroma.point(_below(_INK_GREYISH))),
        ImageChops.darker(gray.point(_at_least(_PALE)), chroma.point(_below(_GREYISH))),
    )
    mask = Image.new("L", box.size, _OPAQUE)
    for turn, turn_back in _EDGES:
        not_paper, ink, paper_like = (_turned(flag, turn) for flag in flags)
        lines = _Lines(
            length=not_paper.width,
            count=not_paper.height,
            not_paper=not_paper.tobytes(),
            ink=ink.tobytes(),
            paper_like=paper_like.tobytes(),
        )
        edge = _edge_mask(lines, scale)
        if edge is not None:
            cut = Image.frombytes("L", not_paper.size, edge)
            mask = ImageChops.darker(mask, _turned(cut, turn_back))
    return mask


def outline_art_mask(
    outline: RawOutline,
    size: tuple[int, int],
    corner: tuple[int, int],
    scale: tuple[float, float],
) -> Image.Image:
    """Return what of a panel's box is inside its traced outline and its border.

    Args:
        outline: The outline's points, in the pixels of the segments' page. It runs round
            the outside of the border's ink.
        size: The size of the box cut from the page.
        corner: Where the box's top left is on the page it was cut from.
        scale: How many of that page's pixels there are to one of the segments' page.

    Returns:
        The mask, in "L" mode.

    """
    mask = Image.new("L", size, _CLEAR)
    points = [(x * scale[0] - corner[0], y * scale[1] - corner[1]) for x, y in outline]
    draw = ImageDraw.Draw(mask)
    draw.polygon(points, fill=_OPAQUE)
    border = 2 * round(_BORDER_WIDTH * (scale[0] + scale[1]) / 2) + 1
    draw.line([*points, points[0]], fill=_CLEAR, width=border, joint="curve")
    return mask


def trimmed(box: Image.Image, mask: Image.Image) -> Image.Image:
    """Return a panel's box with what the mask clears made transparent, and cut away.

    Args:
        box: The box cut from the page.
        mask: Its art (``art_mask`` or ``outline_art_mask``).

    Returns:
        The panel in RGBA, as small as what is left of it; the box whole if nothing is.

    """
    panel = box.convert("RGBA")
    panel.putalpha(ImageChops.multiply(panel.getchannel("A"), mask))
    left = mask.getbbox()
    return panel if left is None else panel.crop(left)


def without_paper_strips(panel: Image.Image, scale: float = 1.0) -> Image.Image:
    """Return a trimmed panel without the thin strips of bare paper left along its edges.

    A panel with no border drawn has nothing to say where its art begins, and one cut by its
    outline may be a little out. What is left is paper from end to end of the edge, and stops at
    once where the art starts. The paper of a speech balloon does not: only lettering follows.

    Args:
        panel: The panel in RGBA, as ``trimmed`` returns it.
        scale: How many of its pixels there are to one of the segments' page.

    Returns:
        The panel, cut along each edge that has such a strip.

    """
    red, green, blue, alpha = panel.split()
    lightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    darkest = ImageChops.darker(ImageChops.darker(red, green), blue)
    chroma = ImageChops.subtract(lightest, darkest)
    paper = ImageChops.darker(
        darkest.point(_flags(_STRIP_PAPER, _LEVELS)), chroma.point(_flags(0, _STRIP_CHROMA))
    )
    return _without_strips(panel, ImageChops.darker(paper, alpha), scale)


def without_cleared_strips(panel: Image.Image, scale: float = 1.0) -> Image.Image:
    """Return a trimmed panel without the strips along its edges that a few specks hold open.

    They are cleared but for a speck of the border or the little that breaks out over it, so
    over a picture they are not seen. A tile has a plain ground, on which they are a dark edge.

    Args:
        panel: The panel in RGBA, as ``trimmed`` returns it.
        scale: How many of its pixels there are to one of the segments' page.

    Returns:
        The panel, cut along each edge that has such a strip.

    """
    cleared = panel.getchannel("A").point(_flags(0, _OPAQUE // 2))
    return _without_strips(panel, cleared, scale)


def _without_strips(panel: Image.Image, bare: Image.Image, scale: float) -> Image.Image:
    """Return a panel cut along each edge that has a strip of what the mask says is bare."""
    left, right, top, bottom = (
        _strip_depth(_turned(bare, turn), scale) for turn, _turn_back in _EDGES
    )
    return panel.crop((left, top, panel.width - right, panel.height - bottom))


def _flags(start: int, end: int) -> list[int]:
    """Return a table for ``Image.point``: opaque for the levels from one up to another."""
    return [_OPAQUE if start <= level < end else _CLEAR for level in range(_LEVELS)]


def _strip_depth(bare: Image.Image, scale: float) -> int:
    """Return how deep the bare strip along the left edge is; 0 if there is none."""
    step = math.ceil(_STRIP_END * scale)
    depth = min(round(_MOST_STRIP * scale) + step, bare.width)
    # How much of each line is bare: a row of one pixel for each, the mean of its line.
    shares = bare.crop((0, 0, depth, bare.height)).resize((depth, 1), Image.Resampling.BOX)
    levels = shares.tobytes()
    strip = [line for line, level in enumerate(levels[: depth - step]) if level >= _ALL_BARE]
    if not strip or levels[strip[-1] + step] > _ART_AGAIN:
        return 0
    return strip[-1] + 1 + round(scale)


@dataclass(frozen=True, slots=True)
class _Lines:
    """A box seen from one edge, which is on the left: each row a line in from it.

    The bytes hold 1 for a pixel that is what each says, 0 otherwise.
    """

    length: int
    count: int
    not_paper: bytes
    ink: bytes
    paper_like: bytes


@dataclass(frozen=True, slots=True)
class _Mark:
    """Where a line in from an edge crosses paper into ink.

    Attributes:
        line: Which line.
        inked: How far in from the edge the ink begins.
        width: How thick it is, if thin enough to be the border's alone; None where art as
            dark runs on from it.

    """

    line: int
    inked: int
    width: int | None


@dataclass(frozen=True, slots=True)
class _Border:
    """A border along an edge: its ink begins at ``start + slope * line``.

    Attributes:
        start: Where it begins on the first line.
        slope: How far further in it begins on each line after.
        lines: The lines it is seen on.
        waver: How much further in than the fitted line it begins, on most of them.
        width: How thick its ink is.

    """

    start: float
    slope: float
    lines: frozenset[int]
    waver: float
    width: float


def _edge_mask(lines: _Lines, scale: float) -> bytes | None:
    """Return the mask that cuts an edge's gutter and border; None if it has no border."""
    border = _find_border(lines, scale)
    if border is None:
        return None
    deepest = max(border.start, border.start + border.slope * (lines.count - 1))
    cut = math.ceil(deepest + border.waver + border.width) + round(_MARGIN * scale)
    if cut > _MOST_CUT * lines.length:
        return None
    mask = bytearray([_OPAQUE]) * (lines.length * lines.count)
    clear = bytes(cut)
    for line in range(lines.count):
        start = line * lines.length
        if line in border.lines:
            mask[start : start + cut] = clear
        else:
            mask[start : start + cut] = lines.paper_like[start : start + cut].translate(_CUT_PAPER)
    return bytes(mask)


def _find_border(lines: _Lines, scale: float) -> _Border | None:
    """Return the border along an edge, if enough of the edge is seen to have one."""
    least = _MIN_SHARE * lines.count
    marks = _border_marks(lines, scale)
    for _ in range(_FIT_ROUNDS):
        if len(marks) < least:
            return None
        start, slope = _fit([(mark.line, mark.inked) for mark in marks])
        near = [
            mark
            for mark in marks
            if abs(mark.inked - start - slope * mark.line) <= _OFF_LINE * scale
        ]
        if len(near) == len(marks):
            break
        marks = near
    if len(marks) < least:
        return None
    start, slope = _fit([(mark.line, mark.inked) for mark in marks])
    if abs(slope) > _MOST_LEAN:
        return None
    past = sorted(mark.inked - start - slope * mark.line for mark in marks)
    waver = max(0.0, past[int(_WAVER * (len(past) - 1))])
    widths = sorted(mark.width for mark in marks if mark.width is not None)
    width = (
        widths[len(widths) // 2]
        if len(widths) >= max(1, _MIN_WIDTHS * len(marks))
        else _BORDER_INK * scale
    )
    return _Border(start, slope, frozenset(mark.line for mark in marks), waver, width)


def _border_marks(lines: _Lines, scale: float) -> list[_Mark]:
    """Return, for each line that crosses paper into ink near the edge, where and how."""
    band = min(lines.length, max(round(_MIN_BAND * scale), round(_BAND * lines.length)))
    ink_edge = round(_INK_EDGE * scale)
    most_border = round(_MOST_BORDER * scale)
    marks = []
    for line in range(lines.count):
        start = line * lines.length
        paper_ends = lines.not_paper.find(1, start, start + band)
        if paper_ends < 0:
            continue
        inked = lines.ink.find(1, paper_ends, min(start + band, paper_ends + ink_edge + 1))
        if inked < 0:
            continue
        ink_ends = lines.ink.find(0, inked, min(start + lines.length, inked + most_border + 1))
        marks.append(_Mark(line, inked - start, None if ink_ends < 0 else ink_ends - inked))
    return marks


def _fit(points: Sequence[tuple[int, int]]) -> tuple[float, float]:
    """Return the start and slope of the least-squares line through some points."""
    count = len(points)
    sum_x = sum(x for x, _ in points)
    sum_y = sum(y for _, y in points)
    sum_xx = sum(x * x for x, _ in points)
    sum_xy = sum(x * y for x, y in points)
    spread = count * sum_xx - sum_x * sum_x
    slope = (count * sum_xy - sum_x * sum_y) / spread if spread else 0.0
    return (sum_y - slope * sum_x) / count, slope


def _turned(image: Image.Image, turns: tuple[Image.Transpose, ...]) -> Image.Image:
    for turn in turns:
        image = image.transpose(turn)
    return image


def _below(limit: int) -> list[int]:
    return [int(value < limit) for value in range(256)]


def _at_least(limit: int) -> list[int]:
    return [int(value >= limit) for value in range(256)]
