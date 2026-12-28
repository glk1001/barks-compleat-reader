import json
import math
import statistics
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from loguru import logger
from PIL import Image, ImageChops, ImageDraw
from PIL.Image import Image as PilImage

KUMIKO_LTR_NUMBERING = "ltr"

# A panel starts a new tier when its top is more than this fraction of the page's median
# panel height below the top of the tier being built.
TIER_TOLERANCE_FRACTION = 0.4

# Two panels whose intersection exceeds this percentage of the smaller panel's area are
# reported as overlapping. Kumiko's expanded bounds legitimately touch or overlap a little.
MAX_PANEL_OVERLAP_PERCENT = 10.0

NUM_PANEL_COORDS = 4

# An outline is a closed polygon: its last point joins its first.
MIN_OUTLINE_POINTS = 3
NUM_POINT_COORDS = 2

# How far two outlines overlap is measured by drawing them, and an outline with a point
# a million pixels out is a typing mistake that is reported as outside the page, not a
# drawing worth making.
MAX_OUTLINE_MASK_SIDE = 20_000

# Two boxes are the same panel, before and after a page is segmented again, when the part
# they share is at least this much of the area the two cover between them. The box round a
# slanted panel shares about half of that with the tighter box it replaces.
MIN_PANEL_MATCH_OVERLAP = 0.3

# An old box with no match was part of a panel that is now whole when at least this much of
# it is inside one new box. The pieces a panel was wrongly split into lie inside it, but
# not to the pixel: the new box comes from another drawing of the same border.
MIN_ABSORBED_PANEL_INSIDE = 0.85

# Kumiko pushes every box outwards until its gap is the page's smallest gutter, so one hairline
# gutter, or one box reaching into its neighbour's gutter, closes up every gap on the page. A
# gap of this many pixels or less says that has happened: a drawn gutter is usually 20 or more.
MAX_TIGHT_GAP = 10

# Boxes are side by side when they share more than this much of the shorter one's height, and
# one above the other when they share more than this much of the narrower one's width.
MIN_SHARED_HEIGHT_FRACTION = 0.5
MIN_SHARED_WIDTH_FRACTION = 0.3

# When a box is pushed outwards, another box is in its way if the two overlap by more than
# MIN_IN_THE_WAY pixels along the side being pushed. A box that already reaches this side by up
# to MAX_REACH_PAST_SIDE pixels is still beyond it: a slightly skewed pair of boxes overlaps.
MIN_IN_THE_WAY = 8
MAX_REACH_PAST_SIDE = 12

RawPanel = Sequence[int]
RawOutline = Sequence[Sequence[int]]

# A rectangle with its sides along the axes, by its corners: x0, y0, x1, y1.
Rect = tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class KumikoBound:
    left: int
    top: int
    width: int
    height: int


def get_kumiko_panel_bound(raw_bound: tuple[int, int, int, int]) -> KumikoBound:
    return KumikoBound(raw_bound[0], raw_bound[1], raw_bound[2], raw_bound[3])


def get_min_max_panel_values(segment_info: dict[str, Any]) -> tuple[int, int, int, int]:
    """Return the inclusive bounding box enclosing every kumiko panel.

    Args:
        segment_info: Kumiko output with a ``"panels"`` list of ``[left, top, width, height]``.

    Returns:
        ``(x_min, y_min, x_max, y_max)`` with inclusive pixel coordinates.

    Raises:
        ValueError: If there are no panels, or a panel has a negative origin or a
            non-positive size.

    """
    x_min = y_min = x_max = y_max = -1

    for raw_kumiko_bound in segment_info["panels"]:
        kumiko_bound = get_kumiko_panel_bound(raw_kumiko_bound)

        if kumiko_bound.left < 0 or kumiko_bound.top < 0:
            msg = f"Kumiko panel has a negative origin: {kumiko_bound}."
            raise ValueError(msg)
        if kumiko_bound.width <= 0 or kumiko_bound.height <= 0:
            msg = f"Kumiko panel has a non-positive size: {kumiko_bound}."
            raise ValueError(msg)

        x0 = kumiko_bound.left
        y0 = kumiko_bound.top
        x1 = x0 + (kumiko_bound.width - 1)
        y1 = y0 + (kumiko_bound.height - 1)

        if x_min == -1:
            x_min, y_min, x_max, y_max = x0, y0, x1, y1
        else:
            x_min = min(x_min, x0)
            y_min = min(y_min, y0)
            x_max = max(x_max, x1)
            y_max = max(y_max, y1)

    if x_min == -1:
        msg = "Kumiko returned no panels."
        raise ValueError(msg)

    return x_min, y_min, x_max, y_max


@dataclass(frozen=True, slots=True)
class PanelGaps:
    """The gaps between the neighbouring boxes of a page; negative where two boxes overlap."""

    across: list[int]
    down: list[int]

    def get_smallest(self) -> int | None:
        """Return the page's smallest gap, or None if no box is next to another."""
        return min([*self.across, *self.down], default=None)


def _get_edges(panel: RawPanel) -> list[int]:
    """Return a box's left, top, right and bottom."""
    x, y, w, h = panel
    return [x, y, x + w, y + h]


def _are_in_line(a: Sequence[int], b: Sequence[int], axis: int) -> bool:
    """Say if two boxes, given by their edges, are side by side (axis 0) or stacked (axis 1)."""
    other = 1 - axis
    shared = min(a[other + 2], b[other + 2]) - max(a[other], b[other])
    shorter = min(a[other + 2] - a[other], b[other + 2] - b[other])
    fraction = MIN_SHARED_HEIGHT_FRACTION if axis == 0 else MIN_SHARED_WIDTH_FRACTION
    return shared > fraction * shorter


def get_panel_gaps(panels: Sequence[RawPanel]) -> PanelGaps:
    """Return the gaps between each box and the next ones to its right and below it.

    Args:
        panels: ``[x, y, w, h]`` panels in any order.

    Returns:
        The gaps in pixels, across and down the page.

    """
    boxes = [_get_edges(p) for p in panels]
    gaps: tuple[list[int], list[int]] = ([], [])
    for axis in (0, 1):
        for a in boxes:
            after = [b for b in boxes if b[axis] > a[axis] and _are_in_line(a, b, axis)]
            for b in after:
                has_box_between = any(
                    c[axis] >= a[axis + 2] - MAX_REACH_PAST_SIDE
                    and c[axis + 2] <= b[axis] + MAX_REACH_PAST_SIDE
                    and (_are_in_line(a, c, axis) or _are_in_line(c, b, axis))
                    for c in boxes
                    if c is not b
                )
                if not has_box_between:
                    gaps[axis].append(b[axis] - a[axis + 2])
    return PanelGaps(*gaps)


def has_tight_gap(panels: Sequence[RawPanel]) -> bool:
    """Say if any two neighbouring boxes are ``MAX_TIGHT_GAP`` pixels apart or less.

    Args:
        panels: ``[x, y, w, h]`` panels in any order.

    Returns:
        True if there is such a gap.

    """
    smallest = get_panel_gaps(panels).get_smallest()
    return smallest is not None and smallest <= MAX_TIGHT_GAP


def expand_panels_to_typical_gutter(panels: Sequence[RawPanel]) -> list[list[int]]:
    """Push each box outwards until it is the page's typical gutter from the next box.

    This is kumiko's panel expansion, which fills out a borderless panel or a title, but
    going by the median gutter and not the smallest. A side with no neighbour goes out to
    the edge of the area the boxes cover. No side is ever moved inwards, so a gap that is
    drawn tight stays as it was found.

    Args:
        panels: ``[x, y, w, h]`` panels found without kumiko's expansion, in any order.

    Returns:
        The expanded panels, in the order given.

    """
    boxes = [_get_edges(p) for p in panels]
    if not boxes:
        return []

    found = get_panel_gaps(panels)
    # The higher middle one: with two gutters across, the mean of a hairline and a normal one
    # is neither.
    gutters = [
        max(0, statistics.median_high(gaps)) if gaps else 0 for gaps in (found.across, found.down)
    ]
    limits = [f(b[side] for b in boxes) for side, f in enumerate((min, min, max, max))]

    for i, box in enumerate(boxes):
        for side in range(NUM_PANEL_COORDS):
            axis = side % 2
            other = 1 - axis
            in_the_way = [
                b
                for j, b in enumerate(boxes)
                if j != i
                and min(box[other + 2], b[other + 2]) - max(box[other], b[other]) > MIN_IN_THE_WAY
            ]
            if side == axis:
                ends = [
                    b[axis + 2]
                    for b in in_the_way
                    if b[axis + 2] <= box[side] + MAX_REACH_PAST_SIDE
                ]
                box[side] = min(box[side], max(ends) + gutters[axis] if ends else limits[side])
            else:
                starts = [b[axis] for b in in_the_way if b[axis] >= box[side] - MAX_REACH_PAST_SIDE]
                box[side] = max(box[side], min(starts) - gutters[axis] if starts else limits[side])

    return [[x0, y0, x1 - x0, y1 - y0] for x0, y0, x1, y1 in boxes]


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_raw_panel(panel: object) -> bool:
    return (
        isinstance(panel, Sequence)
        and not isinstance(panel, str)
        and len(panel) == NUM_PANEL_COORDS
        and all(_is_int(v) for v in panel)
    )


def get_reading_order(panels: Sequence[RawPanel]) -> list[int]:
    """Return where each panel is, in the order a Barks page is read: tier by tier, left to right.

    Panels are grouped into tiers by their top edge: walking the panels by ``(y, x)``, a
    panel starts a new tier when its top is more than ``TIER_TOLERANCE_FRACTION`` of the
    page's median panel height below the first panel of the current tier. A panel that
    spans two tiers is therefore read in the tier its top belongs to. Tiers are emitted
    top to bottom, and each tier left to right (``(x, y)``).

    The positions rather than the panels, so that whatever else is kept per panel can be
    put in the same order. Two panels can have the same box - a slanted gutter cuts a
    rectangle into two triangles - and then the boxes alone cannot say which is which.

    Args:
        panels: Kumiko ``[x, y, w, h]`` panels in any order.

    Returns:
        The 0-based positions in ``panels``, in reading order. Stable for panels that tie.

    """
    if not panels:
        return []

    tolerance = TIER_TOLERANCE_FRACTION * statistics.median(p[3] for p in panels)

    tiers: list[list[int]] = []
    for i in sorted(range(len(panels)), key=lambda i: (panels[i][1], panels[i][0])):
        if tiers and (panels[i][1] - panels[tiers[-1][0]][1]) <= tolerance:
            tiers[-1].append(i)
        else:
            tiers.append([i])

    return [i for tier in tiers for i in sorted(tier, key=lambda i: (panels[i][0], panels[i][1]))]


def sort_panels_in_reading_order(panels: Sequence[RawPanel]) -> list[list[int]]:
    """Order kumiko panels the way a Barks page is read (see ``get_reading_order``).

    Args:
        panels: Kumiko ``[x, y, w, h]`` panels in any order.

    Returns:
        The same panels, as new lists, in reading order. Stable for panels that tie.

    """
    return [list(panels[i]) for i in get_reading_order(panels)]


def _check_panel_order(order: Sequence[int], num_panels: int) -> None:
    """Raise ValueError unless ``order`` is a permutation of ``1..num_panels``."""
    expected = list(range(1, num_panels + 1))
    if not all(_is_int(n) for n in order) or sorted(order) != expected:
        msg = f"Panel order override {list(order)} is not a permutation of {expected}."
        raise ValueError(msg)


def apply_panel_order_override(panels: Sequence[RawPanel], order: Sequence[int]) -> list[list[int]]:
    """Re-emit panels in a hand-chosen order.

    Args:
        panels: Panels in automatic reading order.
        order: A permutation of the 1-based panel numbers of ``panels``.

    Returns:
        ``[panels[order[0] - 1], panels[order[1] - 1], ...]``.

    Raises:
        ValueError: If ``order`` is not a permutation of ``1..len(panels)``.

    """
    _check_panel_order(order, len(panels))

    return [list(panels[n - 1]) for n in order]


def get_panel_order(
    panels: Sequence[RawPanel], panel_order: Sequence[int] | None = None
) -> list[int]:
    """Return where each panel is, in the order the page's panels are numbered.

    That is reading order, and then the page's hand-chosen order if it has one. The
    positions rather than the panels, so that outlines can be put in the same order.

    Args:
        panels: ``[x, y, w, h]`` panels in any order.
        panel_order: The page's hand-chosen order, if it has one: a permutation of the
            1-based panel numbers reading order gives.

    Returns:
        The 0-based positions in ``panels``, in numbering order.

    Raises:
        ValueError: If ``panel_order`` is not a permutation of the panel numbers.

    """
    order = get_reading_order(panels)
    if panel_order is None:
        return order

    _check_panel_order(panel_order, len(order))
    return [order[n - 1] for n in panel_order]


def read_panel_order_override(order_file: Path) -> list[int]:
    """Read a ``NNN-panel-order.json`` override: a JSON list of 1-based panel numbers.

    Args:
        order_file: The override file.

    Returns:
        The panel numbers in the wanted order.

    Raises:
        ValueError: If the file is not a JSON list of ints.

    """
    with order_file.open() as f:
        order = json.load(f)

    if not isinstance(order, list) or not all(_is_int(n) for n in order):
        msg = f'Panel order override "{order_file}" must be a JSON list of ints, not {order!r}.'
        raise ValueError(msg)

    return order


def _is_outline(outline: object) -> bool:
    return (
        isinstance(outline, Sequence)
        and not isinstance(outline, str)
        and len(outline) >= MIN_OUTLINE_POINTS
        and all(
            isinstance(point, Sequence)
            and not isinstance(point, str)
            and len(point) == NUM_POINT_COORDS
            and all(_is_int(v) for v in point)
            for point in outline
        )
    )


def read_panel_outlines(outlines_file: Path) -> list[list[list[int]]]:
    """Read a ``NNN-outlines.json`` override: a JSON list with one outline per panel.

    Each outline is a list of three or more ``[x, y]`` points, in page pixels. The panels
    may be in any order.

    Args:
        outlines_file: The override file.

    Returns:
        The outlines, as written.

    Raises:
        ValueError: If the file is not a JSON list of at least one such outline.

    """
    with outlines_file.open() as f:
        outlines = json.load(f)

    if not isinstance(outlines, list) or not outlines:
        msg = f'Panel outlines "{outlines_file}" must be a JSON list of outlines, not {outlines!r}.'
        raise ValueError(msg)

    for num, outline in enumerate(outlines, start=1):
        if not _is_outline(outline):
            msg = (
                f'Outline {num} of panel outlines "{outlines_file}" must be'
                f" {MIN_OUTLINE_POINTS} or more [x, y] points, not {outline!r}."
            )
            raise ValueError(msg)

    return [[list(point) for point in outline] for outline in outlines]


def get_panel_outlines(segment_info: Mapping[str, Any]) -> list[RawOutline | None]:
    """Return each panel's outline from a panel segments file, None where there is none.

    For whoever shows or uses a page's panels, not for whoever checks them. Outlines that
    do not pair off with the panels, and an outline that is not one, are left out rather
    than raised: ``validate_panel_segments`` is what reports them.

    Args:
        segment_info: The parsed segments JSON.

    Returns:
        One entry per panel, in the panels' order.

    """
    panels = segment_info["panels"]
    outlines = segment_info.get("outlines")
    if (
        not isinstance(outlines, Sequence)
        or isinstance(outlines, str)
        or len(outlines) != len(panels)
    ):
        return [None] * len(panels)

    return [outline if _is_outline(outline) else None for outline in outlines]


def get_outline_box(outline: RawOutline) -> list[int]:
    """Return the rectangle around an outline, as a panel's ``[x, y, w, h]``.

    Args:
        outline: The outline's ``[x, y]`` points.

    Returns:
        The smallest box holding every point. A point on the right or bottom edge is
        inside it, so the width of an outline from x=10 to x=19 is 10.

    """
    xs = [point[0] for point in outline]
    ys = [point[1] for point in outline]
    return [min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1]


def order_panel_outlines(
    outlines: Sequence[RawOutline], panel_order: Sequence[int] | None = None
) -> tuple[list[list[int]], list[list[list[int]]]]:
    """Return a page's panels and their outlines, numbered the way the page is read.

    Args:
        outlines: One outline per panel, in any order.
        panel_order: The page's hand-chosen order, if it has one: a permutation of the
            1-based panel numbers the automatic order gives.

    Returns:
        ``(panels, outlines)``: each outline's box, and the outlines, in the same order.

    Raises:
        ValueError: If ``panel_order`` is not a permutation of the panel numbers.

    """
    boxes = [get_outline_box(outline) for outline in outlines]
    order = get_panel_order(boxes, panel_order)

    return (
        [boxes[i] for i in order],
        [[list(point) for point in outlines[i]] for i in order],
    )


def _outline_edges(
    outline: RawOutline,
) -> list[tuple[Sequence[int], Sequence[int]]]:
    return list(zip(outline, [*outline[1:], outline[0]], strict=True))


def is_point_in_outline(x: float, y: float, outline: RawOutline) -> bool:
    """Return whether a point is inside an outline or on it.

    Args:
        x: The point's x.
        y: The point's y.
        outline: The outline's points.

    Returns:
        True for a point inside the outline or on one of its edges.

    """
    inside = False
    for (x0, y0), (x1, y1) in _outline_edges(outline):
        on_the_line = (x1 - x0) * (y - y0) == (y1 - y0) * (x - x0)
        if on_the_line and min(x0, x1) <= x <= max(x0, x1) and min(y0, y1) <= y <= max(y0, y1):
            return True
        # Count the edges to the point's right: an odd number of them puts it inside.
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside

    return inside


def _edge_enters_rect(start: Sequence[int], end: Sequence[int], rect: Rect) -> bool:
    """Return whether any of an edge lies strictly inside a rectangle.

    An edge that only touches the rectangle - along a side, or at a corner - does not.
    """
    x0, y0, x1, y1 = rect
    enters, leaves = 0.0, 1.0
    for at, to, low, high in ((start[0], end[0], x0, x1), (start[1], end[1], y0, y1)):
        delta = to - at
        if delta == 0:
            if not low < at < high:
                return False
            continue
        crossings = ((low - at) / delta, (high - at) / delta)
        enters, leaves = max(enters, min(crossings)), min(leaves, max(crossings))

    return enters < leaves


def is_rect_in_outline(rect: Rect, outline: RawOutline) -> bool:
    """Return whether the whole of a rectangle is inside an outline.

    The rectangle may touch the outline. It is inside when none of the outline's edges
    passes through it and its middle is inside.

    Args:
        rect: The rectangle's corners: x0, y0, x1, y1.
        outline: The outline's points.

    Returns:
        True if no part of the rectangle is outside the outline.

    """
    x0, y0, x1, y1 = rect
    if x0 >= x1 or y0 >= y1:
        # A line or a point: it has no inside for an edge to pass through.
        return all(is_point_in_outline(x, y, outline) for x in (x0, x1) for y in (y0, y1))

    if any(_edge_enters_rect(start, end, rect) for start, end in _outline_edges(outline)):
        return False

    return is_point_in_outline((x0 + x1) / 2, (y0 + y1) / 2, outline)


def get_outline_pixel_area(outline: RawOutline) -> float:
    """Return how many pixels an outline holds, those under its line included.

    A panel's box ``[x, y, w, h]`` holds ``w * h`` pixels, its border among them. This is
    the same count for an outline, so that an outline which is its panel's box has exactly
    the box's area and the two kinds of panel can be compared. It is the area inside the
    line plus half the pixels on it plus one (Pick's theorem), which is exact for points
    at whole pixels, as stored outlines are.

    Args:
        outline: The outline's points.

    Returns:
        The number of pixels, or 0.0 for fewer than three points.

    """
    if len(outline) < MIN_OUTLINE_POINTS:
        return 0.0

    edges = _outline_edges(outline)
    twice_inside = abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in edges))
    on_the_line = sum(
        math.gcd(round(abs(x1 - x0)), round(abs(y1 - y0))) for (x0, y0), (x1, y1) in edges
    )
    return twice_inside / 2 + on_the_line / 2 + 1


def get_rect_area_in_outline(rect: Rect, outline: RawOutline) -> float:
    """Return how much of a rectangle's area is inside an outline.

    Found by cutting the outline down to the rectangle, one side at a time, and measuring
    what is left.

    Args:
        rect: The rectangle's corners: x0, y0, x1, y1.
        outline: The outline's points.

    Returns:
        The area, in square pixels: none of it for a rectangle clear of the outline, all
        of the rectangle's for one wholly inside.

    """
    x0, y0, x1, y1 = rect
    points: list[tuple[float, float]] = [(point[0], point[1]) for point in outline]
    for axis, limit, keep_above in ((0, x0, True), (0, x1, False), (1, y0, True), (1, y1, False)):
        kept: list[tuple[float, float]] = []
        for start, end in zip(points, [*points[1:], *points[:1]], strict=True):
            start_in = start[axis] >= limit if keep_above else start[axis] <= limit
            end_in = end[axis] >= limit if keep_above else end[axis] <= limit
            if start_in != end_in:
                along = (limit - start[axis]) / (end[axis] - start[axis])
                kept.append(
                    (start[0] + along * (end[0] - start[0]), start[1] + along * (end[1] - start[1]))
                )
            if end_in:
                kept.append(end)
        points = kept

    twice_area = sum(
        start[0] * end[1] - end[0] * start[1]
        for start, end in zip(points, [*points[1:], *points[:1]], strict=True)
    )
    return abs(twice_area) / 2


def get_distance_outside_outline(x: float, y: float, outline: RawOutline) -> float:
    """Return how far outside an outline a point is.

    Args:
        x: The point's x.
        y: The point's y.
        outline: The outline's points.

    Returns:
        The distance to the nearest of the outline's edges, in pixels, or 0.0 for a point
        inside the outline or on it.

    """
    if is_point_in_outline(x, y, outline):
        return 0.0

    nearest = float("inf")
    for (x0, y0), (x1, y1) in _outline_edges(outline):
        dx, dy = x1 - x0, y1 - y0
        length_squared = dx * dx + dy * dy
        along = 0.0 if not length_squared else ((x - x0) * dx + (y - y0) * dy) / length_squared
        along = min(1.0, max(0.0, along))
        nearest = min(nearest, ((x - x0 - along * dx) ** 2 + (y - y0 - along * dy) ** 2) ** 0.5)

    return nearest


def get_enclosing_panel(
    panels: Sequence[RawPanel], outlines: Sequence[RawOutline | None], rect: Rect
) -> int:
    """Return which panel a rectangle is wholly inside, by the panel's real shape.

    A panel's shape is its outline where it has one and its box where it does not. The
    boxes of a page with slanted gutters overlap, so a piece of text can be inside two or
    three of them, and "the first box that holds it" is then the lowest-numbered and not
    the right one. Outlines do not overlap.

    Args:
        panels: The page's panel boxes, each ``[x, y, w, h]``.
        outlines: Each panel's outline, or None for a panel that is its box. See
            ``get_panel_outlines``.
        rect: The rectangle's corners: x0, y0, x1, y1.

    Returns:
        The position in ``panels`` of the first panel that holds the whole rectangle, or
        -1 if none does. A rectangle may touch the edge of the panel that holds it.

    """
    x0, y0, x1, y1 = rect
    for position, (panel, outline) in enumerate(zip(panels, outlines, strict=True)):
        if outline is not None:
            held = is_rect_in_outline(rect, outline)
        else:
            x, y, w, h = panel
            held = (
                x <= min(x0, x1)
                and max(x0, x1) <= x + w
                and y <= min(y0, y1)
                and max(y0, y1) <= y + h
            )
        if held:
            return position

    return -1


@dataclass(frozen=True, slots=True)
class PanelMatch:
    """How a page's panels pair off before and after the page is segmented again.

    Attributes:
        old_for_new: For each new panel, in the new order, the position of the old panel
            it was, or None for a panel the page did not have before.
        unmatched_old: The positions of the old panels that are none of the new ones.

    """

    old_for_new: tuple[int | None, ...]
    unmatched_old: tuple[int, ...]

    @property
    def is_unchanged(self) -> bool:
        """Return whether every panel is still there and still has its place."""
        return not self.unmatched_old and all(
            old == new for new, old in enumerate(self.old_for_new)
        )


def _shared_fraction(a: RawPanel, b: RawPanel) -> float:
    """Return the part two boxes share, as a fraction of what they cover between them."""
    shared_w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    shared_h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if shared_w <= 0 or shared_h <= 0:
        return 0.0

    shared = shared_w * shared_h
    return shared / (a[2] * a[3] + b[2] * b[3] - shared)


def match_panels(old_panels: Sequence[RawPanel], new_panels: Sequence[RawPanel]) -> PanelMatch:
    """Pair a page's old panel boxes with its new ones, by how much they share.

    For whatever keeps something against a panel - a tag, a number in a caption - and has
    to follow the panel when the page is segmented again and its boxes move, or a panel is
    found or lost and the ones after it are renumbered.

    The pair that shares most is made first, then the next of what is left, and so on. A
    pair has to share ``MIN_PANEL_MATCH_OVERLAP`` to be made at all.

    Args:
        old_panels: The page's boxes as they were, each ``[x, y, w, h]``.
        new_panels: The page's boxes as they are.

    Returns:
        The pairing.

    """
    candidates = sorted(
        (
            (-_shared_fraction(old, new), old_at, new_at)
            for old_at, old in enumerate(old_panels)
            for new_at, new in enumerate(new_panels)
        ),
    )

    old_for_new: list[int | None] = [None] * len(new_panels)
    matched_old: set[int] = set()
    for neg_shared, old_at, new_at in candidates:
        if -neg_shared < MIN_PANEL_MATCH_OVERLAP:
            break
        if old_at in matched_old or old_for_new[new_at] is not None:
            continue
        old_for_new[new_at] = old_at
        matched_old.add(old_at)

    return PanelMatch(
        tuple(old_for_new),
        tuple(at for at in range(len(old_panels)) if at not in matched_old),
    )


def find_absorbing_panels(
    old_panels: Sequence[RawPanel], new_panels: Sequence[RawPanel], match: PanelMatch
) -> dict[int, int]:
    """Find the new panel that each unmatched old panel is now a part of.

    A panel that was wrongly split in two is, once its page is segmented properly, one
    panel: the larger piece is matched with it and the other is left over, or neither
    piece is enough of it to be matched and both are. A leftover piece is not a panel the
    page lost. It lies inside the panel it was a piece of.

    Args:
        old_panels: The page's boxes as they were, each ``[x, y, w, h]``.
        new_panels: The page's boxes as they are.
        match: How the two pair off, from ``match_panels``.

    Returns:
        For each unmatched old panel that has one, by position: the position of the new
        panel that holds ``MIN_ABSORBED_PANEL_INSIDE`` of it. An old panel that no new
        panel holds that much of is not in the result: it is gone.

    """
    absorbed_by: dict[int, int] = {}
    for old_at in match.unmatched_old:
        old = old_panels[old_at]
        inside, new_at = max(
            (
                (
                    max(0, min(old[0] + old[2], new[0] + new[2]) - max(old[0], new[0]))
                    * max(0, min(old[1] + old[3], new[1] + new[3]) - max(old[1], new[1])),
                    -at,
                )
                for at, new in enumerate(new_panels)
            ),
            default=(0, 0),
        )
        if inside >= MIN_ABSORBED_PANEL_INSIDE * old[2] * old[3] and inside > 0:
            absorbed_by[old_at] = -new_at

    return absorbed_by


class PanelSegmentsFault(StrEnum):
    MISSING_KEY = "missing_key"
    BAD_PAGE_SIZE = "bad_page_size"
    NUMBERING_NOT_LTR = "numbering_not_ltr"
    NO_PANELS = "no_panels"
    BAD_PANEL_SHAPE = "bad_panel_shape"
    NON_POSITIVE_PANEL_SIZE = "non_positive_panel_size"
    PANEL_OUTSIDE_PAGE = "panel_outside_page"
    NOT_IN_READING_ORDER = "not_in_reading_order"
    BAD_ORDER_OVERRIDE = "bad_order_override"
    PANEL_OVERLAP = "panel_overlap"
    OUTLINES_DO_NOT_MATCH_PANELS = "outlines_do_not_match_panels"
    BAD_OUTLINE_SHAPE = "bad_outline_shape"
    OUTLINE_OUTSIDE_PAGE = "outline_outside_page"
    OUTLINE_BOX_MISMATCH = "outline_box_mismatch"
    BAD_OVERALL_BOUNDS = "bad_overall_bounds"
    OVERALL_BOUNDS_MISMATCH = "overall_bounds_mismatch"
    PAGE_SIZE_MISMATCH = "page_size_mismatch"


@dataclass(frozen=True, slots=True)
class PanelSegmentsFinding:
    fault: PanelSegmentsFault
    panel_nums: tuple[int, ...] = ()  # 1-based: the public panel numbers.
    detail: str = ""


_FINDING_MSG_TEMPLATES: dict[PanelSegmentsFault, str] = {
    PanelSegmentsFault.MISSING_KEY: 'Missing key "{detail}".',
    PanelSegmentsFault.BAD_PAGE_SIZE: "Page size must be two positive ints, not {detail}.",
    PanelSegmentsFault.NUMBERING_NOT_LTR: (
        f'Numbering must be "{KUMIKO_LTR_NUMBERING}", not "{{detail}}".'
    ),
    PanelSegmentsFault.NO_PANELS: "There are no panels.",
    PanelSegmentsFault.BAD_PANEL_SHAPE: (
        "Panel {panels} must be four ints [x, y, w, h], not {detail}."
    ),
    PanelSegmentsFault.NON_POSITIVE_PANEL_SIZE: (
        "Panel {panels} has a non-positive width or height: {detail}."
    ),
    PanelSegmentsFault.PANEL_OUTSIDE_PAGE: "Panel {panels} lies outside the page: {detail}.",
    PanelSegmentsFault.NOT_IN_READING_ORDER: (
        "Panels are not in reading order - by their current numbers the reading order is"
        " {detail}. Re-running barks-batch-panel-bounds --force sorts them automatically;"
        " a NNN-panel-order.json is only for when that automatic order is wrong, and its"
        " numbers refer to the automatic order, not to these."
    ),
    PanelSegmentsFault.BAD_ORDER_OVERRIDE: "Bad panel order override: {detail}",
    PanelSegmentsFault.PANEL_OVERLAP: ("Panels {panels} overlap by {detail} of the smaller panel."),
    PanelSegmentsFault.OUTLINES_DO_NOT_MATCH_PANELS: (
        "The outlines do not match the panels: {detail}."
    ),
    PanelSegmentsFault.BAD_OUTLINE_SHAPE: (
        f"The outline of panel {{panels}} must be {MIN_OUTLINE_POINTS} or more [x, y] points,"
        " not {detail}."
    ),
    PanelSegmentsFault.OUTLINE_OUTSIDE_PAGE: (
        "The outline of panel {panels} lies outside the page: {detail}."
    ),
    PanelSegmentsFault.OUTLINE_BOX_MISMATCH: (
        "Panel {panels} is not the box round its outline: {detail}."
    ),
    PanelSegmentsFault.BAD_OVERALL_BOUNDS: (
        "Overall bounds are malformed or outside the page: {detail}."
    ),
    PanelSegmentsFault.OVERALL_BOUNDS_MISMATCH: (
        "Overall bounds do not enclose the panels: {detail}."
    ),
    PanelSegmentsFault.PAGE_SIZE_MISMATCH: "Page size does not match the image: {detail}.",
}


def get_panel_segments_finding_msg(finding: PanelSegmentsFinding) -> str:
    """Format one validation finding as a sentence.

    Args:
        finding: The finding.

    Returns:
        A one-line description naming the panels involved.

    """
    panels = " and ".join(str(n) for n in finding.panel_nums)
    return _FINDING_MSG_TEMPLATES[finding.fault].format(panels=panels, detail=finding.detail)


def _page_size(size: object) -> tuple[int, int] | None:
    if (
        isinstance(size, Sequence)
        and not isinstance(size, str)
        and len(size) == 2  # noqa: PLR2004
        and all(_is_int(v) and v > 0 for v in size)
    ):
        return size[0], size[1]
    return None


def _overlap_percent(a: RawPanel, b: RawPanel) -> float:
    ix = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    iy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if ix <= 0 or iy <= 0:
        return 0.0
    smaller_area = min(a[2] * a[3], b[2] * b[3])
    return 100.0 * (ix * iy) / smaller_area


def _outline_mask(outline: RawOutline, box: RawPanel) -> PilImage:
    """Return the part of an outline's inside that lies in a box, as that box's mask."""
    x, y, w, h = box
    mask = Image.new("1", (w, h), 0)
    ImageDraw.Draw(mask).polygon([(point[0] - x, point[1] - y) for point in outline], fill=1)
    return mask


def _mask_area(mask: PilImage) -> int:
    # Everything that is not background: a drawn mask and one made by `logical_and` do
    # not agree on what value a set pixel has.
    return mask.width * mask.height - mask.histogram()[0]


def _outline_overlap_percent(a: RawOutline, b: RawOutline) -> float:
    """Return how much of the smaller outline's inside is also inside the other.

    Measured by drawing the two, which is the measure that suits any shape. Only where
    their boxes meet is drawn, as that is the only place they can.
    """
    box_a, box_b = get_outline_box(a), get_outline_box(b)
    x0, y0 = max(box_a[0], box_b[0]), max(box_a[1], box_b[1])
    x1 = min(box_a[0] + box_a[2], box_b[0] + box_b[2])
    y1 = min(box_a[1] + box_a[3], box_b[1] + box_b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0

    meeting = [x0, y0, x1 - x0, y1 - y0]
    overlap = _mask_area(
        ImageChops.logical_and(_outline_mask(a, meeting), _outline_mask(b, meeting))
    )
    if not overlap:
        return 0.0

    smaller_area = min(_mask_area(_outline_mask(a, box_a)), _mask_area(_outline_mask(b, box_b)))
    return 100.0 * overlap / smaller_area


def _is_drawable(outline: RawOutline) -> bool:
    _x, _y, w, h = get_outline_box(outline)
    return w <= MAX_OUTLINE_MASK_SIDE and h <= MAX_OUTLINE_MASK_SIDE


def _check_outlines(
    outlines: object, panels: Sequence[object], page_size: tuple[int, int] | None
) -> tuple[list[PanelSegmentsFinding], list[tuple[int, RawOutline]]]:
    """Return the outlines' findings, and the outlines that can be compared with each other."""
    if not isinstance(outlines, Sequence) or isinstance(outlines, str):
        return [
            PanelSegmentsFinding(
                PanelSegmentsFault.OUTLINES_DO_NOT_MATCH_PANELS, (), f"not a list, {outlines!r}"
            )
        ], []
    if len(outlines) != len(panels):
        # Which outline is whose cannot be told, so nothing more can be said of them.
        return [
            PanelSegmentsFinding(
                PanelSegmentsFault.OUTLINES_DO_NOT_MATCH_PANELS,
                (),
                f"{len(outlines)} outlines for {len(panels)} panels",
            )
        ], []

    findings: list[PanelSegmentsFinding] = []
    usable: list[tuple[int, RawOutline]] = []
    for num, (outline, panel) in enumerate(zip(outlines, panels, strict=True), start=1):
        if not _is_outline(outline):
            findings.append(
                PanelSegmentsFinding(PanelSegmentsFault.BAD_OUTLINE_SHAPE, (num,), repr(outline))
            )
            continue
        assert isinstance(outline, Sequence)

        box = get_outline_box(outline)
        # A panel that is not four ints has been reported as that already.
        if _is_raw_panel(panel):
            assert isinstance(panel, Sequence)
            if list(panel) != box:
                findings.append(
                    PanelSegmentsFinding(
                        PanelSegmentsFault.OUTLINE_BOX_MISMATCH,
                        (num,),
                        f"the panel is {list(panel)} and the box is {box}",
                    )
                )

        x, y, w, h = box
        if x < 0 or y < 0 or (page_size and (x + w > page_size[0] or y + h > page_size[1])):
            where = f" on a {page_size[0]}x{page_size[1]} page" if page_size else ""
            findings.append(
                PanelSegmentsFinding(
                    PanelSegmentsFault.OUTLINE_OUTSIDE_PAGE, (num,), f"its box is {box}{where}"
                )
            )
        elif _is_drawable(outline):
            usable.append((num, outline))

    return findings, usable


def _check_overlaps(
    usable_panels: Sequence[tuple[int, RawPanel]],
    usable_outlines: Sequence[tuple[int, RawOutline]] | None,
    max_overlap_percent: float,
) -> list[PanelSegmentsFinding]:
    """Return the pairs of panels that overlap too much: by outline where there are outlines.

    The boxes of a page with outlines overlap by design - the box round an L-shaped panel
    holds the panel in its corner - so there it is the outlines that must keep apart.
    """
    if usable_outlines is None:
        overlaps = [
            (num_a, num_b, _overlap_percent(a, b))
            for i, (num_a, a) in enumerate(usable_panels)
            for num_b, b in usable_panels[i + 1 :]
        ]
    else:
        overlaps = [
            (num_a, num_b, _outline_overlap_percent(a, b))
            for i, (num_a, a) in enumerate(usable_outlines)
            for num_b, b in usable_outlines[i + 1 :]
        ]

    return [
        PanelSegmentsFinding(PanelSegmentsFault.PANEL_OVERLAP, (num_a, num_b), f"{pct:.1f}%")
        for num_a, num_b, pct in overlaps
        if pct > max_overlap_percent
    ]


def _check_panels(
    panels: Sequence[object], page_size: tuple[int, int] | None
) -> tuple[list[PanelSegmentsFinding], list[tuple[int, RawPanel]], bool]:
    """Return per-panel findings, the geometrically usable panels, and whether all were valid."""
    findings: list[PanelSegmentsFinding] = []
    usable: list[tuple[int, RawPanel]] = []
    all_valid = True

    for num, panel in enumerate(panels, start=1):
        if not _is_raw_panel(panel):
            findings.append(
                PanelSegmentsFinding(PanelSegmentsFault.BAD_PANEL_SHAPE, (num,), repr(panel))
            )
            all_valid = False
            continue
        assert isinstance(panel, Sequence)
        x, y, w, h = panel
        if w <= 0 or h <= 0:
            findings.append(
                PanelSegmentsFinding(
                    PanelSegmentsFault.NON_POSITIVE_PANEL_SIZE, (num,), f"{list(panel)}"
                )
            )
            all_valid = False
            continue
        if x < 0 or y < 0 or (page_size and (x + w > page_size[0] or y + h > page_size[1])):
            where = f" on a {page_size[0]}x{page_size[1]} page" if page_size else ""
            findings.append(
                PanelSegmentsFinding(
                    PanelSegmentsFault.PANEL_OUTSIDE_PAGE, (num,), f"{list(panel)}{where}"
                )
            )
            all_valid = False
        usable.append((num, panel))

    return findings, usable, all_valid


def _check_reading_order(
    panels: Sequence[RawPanel], panel_order_override: Sequence[int] | None
) -> PanelSegmentsFinding | None:
    expected = sort_panels_in_reading_order(panels)
    if panel_order_override is not None:
        try:
            expected = apply_panel_order_override(expected, panel_order_override)
        except ValueError as e:
            return PanelSegmentsFinding(PanelSegmentsFault.BAD_ORDER_OVERRIDE, (), str(e))

    actual = [list(p) for p in panels]
    if actual == expected:
        return None

    expected_nums = [actual.index(p) + 1 for p in expected]
    return PanelSegmentsFinding(PanelSegmentsFault.NOT_IN_READING_ORDER, (), str(expected_nums))


def _check_overall_bounds(
    bounds: object,
    panels: Sequence[RawPanel],
    page_size: tuple[int, int] | None,
    *,
    all_panels_valid: bool,
    has_overall_bounds_override: bool,
) -> PanelSegmentsFinding | None:
    well_formed = _is_raw_panel(bounds)
    if well_formed:
        assert isinstance(bounds, Sequence)
        x0, y0, x1, y1 = bounds
        well_formed = x0 >= 0 and y0 >= 0 and x0 <= x1 and y0 <= y1
        if well_formed and page_size:
            well_formed = x1 < page_size[0] and y1 < page_size[1]
    if not well_formed:
        return PanelSegmentsFinding(PanelSegmentsFault.BAD_OVERALL_BOUNDS, (), repr(bounds))
    assert isinstance(bounds, Sequence)

    if has_overall_bounds_override or not all_panels_valid:
        return None

    expected = get_min_max_panel_values({"panels": panels})
    if tuple(bounds) != expected:
        return PanelSegmentsFinding(
            PanelSegmentsFault.OVERALL_BOUNDS_MISMATCH,
            (),
            f"expected {list(expected)}, got {list(bounds)}",
        )
    return None


def _check_header(
    segment_info: Mapping[str, Any], actual_page_size: tuple[int, int] | None
) -> tuple[list[PanelSegmentsFinding], tuple[int, int] | None]:
    """Check the keys, numbering and page size; return findings and the usable page size."""
    findings = [
        PanelSegmentsFinding(PanelSegmentsFault.MISSING_KEY, (), key)
        for key in ("panels", "size", "overall_bounds", "numbering")
        if key not in segment_info
    ]

    if "numbering" in segment_info and segment_info["numbering"] != KUMIKO_LTR_NUMBERING:
        findings.append(
            PanelSegmentsFinding(
                PanelSegmentsFault.NUMBERING_NOT_LTR, (), str(segment_info["numbering"])
            )
        )

    if "size" not in segment_info:
        return findings, None

    page_size = _page_size(segment_info["size"])
    if page_size is None:
        findings.append(
            PanelSegmentsFinding(PanelSegmentsFault.BAD_PAGE_SIZE, (), repr(segment_info["size"]))
        )
    elif actual_page_size is not None and page_size != tuple(actual_page_size):
        findings.append(
            PanelSegmentsFinding(
                PanelSegmentsFault.PAGE_SIZE_MISMATCH,
                (),
                f"image {actual_page_size[0]}x{actual_page_size[1]},"
                f" size {page_size[0]}x{page_size[1]}",
            )
        )

    return findings, page_size


def validate_panel_segments(
    segment_info: Mapping[str, Any],
    *,
    has_overall_bounds_override: bool,
    panel_order_override: Sequence[int] | None = None,
    actual_page_size: tuple[int, int] | None = None,
    max_overlap_percent: float = MAX_PANEL_OVERLAP_PERCENT,
) -> list[PanelSegmentsFinding]:
    """Check a panel segments file's content. Never raises; returns findings.

    A page with an ``outlines`` key has one outline per panel, each panel being the box
    round its outline. Its boxes may overlap, and it is its outlines that may not.

    Args:
        segment_info: The parsed segments JSON.
        has_overall_bounds_override: A ``NNN-overall-bounds-only.jpg`` fix exists, so
            ``overall_bounds`` legitimately need not enclose exactly the panels.
        panel_order_override: The ``NNN-panel-order.json`` fix for this page, if any.
        actual_page_size: When given, ``size`` must equal it.
        max_overlap_percent: Overlap tolerance, as a percentage of the smaller panel.

    Returns:
        The findings, empty when the file is good.

    """
    findings, page_size = _check_header(segment_info, actual_page_size)
    if "panels" not in segment_info:
        return findings

    panels = segment_info["panels"]
    if not panels:
        findings.append(PanelSegmentsFinding(PanelSegmentsFault.NO_PANELS))
        return findings

    panel_findings, usable, all_valid = _check_panels(panels, page_size)
    findings.extend(panel_findings)
    usable_panels = [p for _, p in usable]

    if all_valid:
        order_finding = _check_reading_order(usable_panels, panel_order_override)
        if order_finding:
            findings.append(order_finding)

    usable_outlines = None
    if "outlines" in segment_info:
        outline_findings, usable_outlines = _check_outlines(
            segment_info["outlines"], panels, page_size
        )
        findings.extend(outline_findings)

    findings.extend(_check_overlaps(usable, usable_outlines, max_overlap_percent))

    if "overall_bounds" in segment_info:
        bounds_finding = _check_overall_bounds(
            segment_info["overall_bounds"],
            usable_panels,
            page_size,
            all_panels_valid=all_valid,
            has_overall_bounds_override=has_overall_bounds_override,
        )
        if bounds_finding:
            findings.append(bounds_finding)

    return findings


class KumikoPanelSegmentation:
    def __init__(
        self, work_dir: Path, comic_building_dir: Path, no_panel_expansion: bool = False
    ) -> None:
        self._work_dir = work_dir
        self._comic_building_dir = comic_building_dir
        self._no_panel_expansion = no_panel_expansion

    def get_panels_segment_info(self, srce_image: PilImage, srce_filename: Path) -> dict[str, Any]:
        logger.debug(f'Getting panel bounding box for "{srce_filename}" using kumiko.')

        work_filename = str(self._work_dir / (srce_filename.stem + "_orig.jpg"))
        srce_image.save(work_filename, optimize=True, compress_level=9)
        logger.debug(f'Saved srce image to work file "{work_filename}".')

        logger.debug(f'Getting segment info for "{work_filename}".')
        return self._run_kumiko(work_filename)

    def _run_kumiko(self, page_filename: str) -> dict[str, Any]:
        uv_cmd = "uv"
        kumiko_home_dir = Path.home() / "Prj/github/kumiko"
        kumiko_script_path = str(kumiko_home_dir / "kumiko")
        run_args = [
            uv_cmd,
            "run",
            "--directory",
            str(self._comic_building_dir),
            kumiko_script_path,
            "-i",
            page_filename,
        ]
        if self._no_panel_expansion:
            run_args.append("--no-panel-expansion")
        logger.debug(f"Running kumiko: {' '.join(run_args)}.")
        try:
            result = subprocess.run(  # noqa: S603
                run_args,
                capture_output=True,
                text=True,
                check=True,
            )
        except subprocess.CalledProcessError as e:
            logger.error(f"Kumiko failed with return code {e.returncode}")
            logger.error(f"STDOUT: {e.stdout}")
            logger.error(f"STDERR: {e.stderr}")
            raise

        segment_info = json.loads(result.stdout)
        assert len(segment_info) == 1

        return segment_info[0]
