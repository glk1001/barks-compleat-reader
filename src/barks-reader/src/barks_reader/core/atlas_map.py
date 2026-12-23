"""What one map of the atlas shows, as numbers ready to draw.

The atlas has eight maps: the world, and the seven regions of ``core.atlas``, the last
of them a chart of the sky (``core.atlas_sky_drawing`` draws that). For one of them at a
size in pixels this module works out everything the screen's map widget
(``ui/atlas_map_widget.py``) draws, so that the widget only hands numbers to Kivy:

- the sea, as a fan of triangles over the map's own shape;
- the land, as meshes of triangles small enough for Kivy to draw;
- the coasts, as ink lines cut short enough for Kivy's wide line;
- the borders, as dashes;
- the marks: a pin for each place, a dot where a pin is too small to name, a name for
  each region on the map of the world;
- where each mark's label goes, or that it has no room.

Kivy's limits are met here and named here. A mesh takes at most 65,535 indices. A wide
line is itself cut into triangles with 16-bit indices, so a coast of some thousands of
points overflows them and draws stray lines across the map. Dashes work only on a
one-pixel line, which fades in a texture drawn at twice its size, so each dash is a
short line of its own.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum, auto
from itertools import batched, pairwise
from typing import TYPE_CHECKING

from .atlas import REGIONS, Pin, Region, pins_in, pins_in_no_region
from .atlas_projection import MapView, chart_view, region_shape, region_view, world_view
from .atlas_read import NOTHING_READ, pin_read_state
from .atlas_sky import LONGEST_CHART, SQUAREST_CHART, body_named, chart_measure
from .read_state import ReadState

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from .atlas_outlines import TriangleRun
    from .read_state import ReadStates

# The most indices Kivy draws one mesh from, and so the most triangles.
MAX_MESH_INDICES = 65_535
_MAX_MESH_TRIANGLES = MAX_MESH_INDICES // 3

# The most points of an ink line drawn as one: the wide line's own triangles are
# counted in 16 bits, and a point makes several.
MAX_LINE_POINTS = 1_000

# What one point of a mesh is, in Kivy's own form: across, up, and where in a texture.
_VERTEX_SIZE = 4

WORLD_NAME = "The World"

# x, y, width, height, from the map's bottom left corner.
type Rect = tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class AtlasMap:
    """One of the atlas's maps.

    Attributes:
        name: What the reader is shown.
        region: The region it is the map of; None for the map of the world.

    """

    name: str
    region: Region | None


ATLAS_MAPS: tuple[AtlasMap, ...] = (
    AtlasMap(WORLD_NAME, None),
    *(AtlasMap(region.name, region) for region in REGIONS),
)


# A region's map this many times as wide as tall, or more, is a wide one.
WIDE_MAP_SHAPE = 1.2


def is_wide(atlas_map: AtlasMap) -> bool:
    """Return whether a map is a wide one: the world's, and a region's much wider than tall.

    On the two-page spread a wide map lies across both pages, with the place in focus
    under it; any other has the stories beside it.

    Args:
        atlas_map: The map.

    """
    region = atlas_map.region
    return region is None or region.off_earth or region_shape(region.box) >= WIDE_MAP_SHAPE


def map_view(atlas_map: AtlasMap, width: float, height: float) -> MapView:
    """Return a map as large as fits a space and keeps its shape.

    The chart of the sky has no shape to keep: it fills the space, unless that is very
    square or very long.

    Args:
        atlas_map: The map.
        width: The space's width in pixels.
        height: Its height.

    """
    if atlas_map.region is None:
        return world_view(width, height)
    if atlas_map.region.off_earth:
        return chart_view(
            atlas_map.region.box,
            min(width, height * LONGEST_CHART),
            min(height, width / SQUAREST_CHART),
        )
    return region_view(atlas_map.region.box, width, height)


@dataclass(frozen=True, slots=True)
class TriangleMesh:
    """Triangles in the form Kivy draws a mesh from.

    Attributes:
        vertices: Four numbers a point: across, up, and where in a texture (across,
            up; both zero for a mesh of one flat colour).
        indices: The place of each point to draw, in order.

    """

    vertices: list[float]
    indices: list[int]


def sea_mesh(view: MapView, tile_width: float, tile_height: float) -> TriangleMesh:
    """Return the map's own shape as a fan of triangles, for a sea of repeated tiles.

    The shape is the world's oval or a region's rectangle: both bulge nowhere inwards,
    so a fan about the middle fills them exactly.

    Args:
        view: The map.
        tile_width: The width in pixels one tile of the sea's texture covers.
        tile_height: The height it covers.

    Returns:
        A mesh to draw as a triangle fan, each point saying which part of a tile falls
        on it, so that a repeating texture tiles the sea.

    """
    edge = view.edge()
    points = [view.width / 2, view.height / 2, *edge, edge[0], edge[1]]
    vertices: list[float] = []
    for x, y in _pairs(points):
        vertices += (x, y, x / tile_width, y / tile_height)
    return TriangleMesh(vertices, list(range(len(points) // 2)))


def land_meshes(land: Sequence[TriangleRun], view: MapView) -> list[TriangleMesh]:
    """Return the land on a map, as meshes Kivy can draw.

    A triangle wholly off the map is left out: a region's map draws the same triangles
    as every other region's, and most of the globe is off it. Among them are the few
    that a map across the antimeridian stretches from one side to the other, all of
    them north or south of such a map.

    Args:
        land: The land's triangles, from the outlines.
        view: The map.

    Returns:
        The meshes, each of at most `MAX_MESH_INDICES` indices and holding only the
        points its own triangles use.

    """
    meshes: list[TriangleMesh] = []
    for run in land:
        spots = view.spots(run.points)
        kept = [
            corners
            for corners in batched(run.triangles, 3, strict=True)
            if _on_the_map(spots, corners, view)
        ]
        meshes += (
            _mesh_of(spots, kept[start : start + _MAX_MESH_TRIANGLES])
            for start in range(0, len(kept), _MAX_MESH_TRIANGLES)
        )
    return meshes


def _on_the_map(spots: list[float], corners: tuple[int, int, int], view: MapView) -> bool:
    """Say whether a triangle may show: whether the box about it touches the map."""
    a, b, c = corners
    xs = (spots[2 * a], spots[2 * b], spots[2 * c])
    ys = (spots[2 * a + 1], spots[2 * b + 1], spots[2 * c + 1])
    return max(xs) >= 0 and min(xs) <= view.width and max(ys) >= 0 and min(ys) <= view.height


def _mesh_of(spots: list[float], triangles: list[tuple[int, int, int]]) -> TriangleMesh:
    """Return some triangles as a mesh of their own points alone."""
    places: dict[int, int] = {}
    vertices: list[float] = []
    indices: list[int] = []
    for triangle in triangles:
        for point in triangle:
            place = places.get(point)
            if place is None:
                place = places[point] = len(places)
                vertices += (spots[2 * point], spots[2 * point + 1], 0.0, 0.0)
            indices.append(place)
    return TriangleMesh(vertices, indices)


def ink_lines(lines: Sequence[Sequence[int]], view: MapView) -> list[list[float]]:
    """Return the stretches of some lines that cross a map, short enough to draw wide.

    Args:
        lines: Coasts or borders from the outlines: for each, longitude then latitude
            of each point, in hundredths of a degree.
        view: The map.

    Returns:
        Lines of at most `MAX_LINE_POINTS` points, across then up for each point. Where
        a long line was cut, the next begins on the point the last ended on.

    """
    return [
        stretch[start : start + 2 * MAX_LINE_POINTS]
        for line in lines
        for stretch in _stretches_on_the_map(view.spots(line), view)
        for start in range(0, len(stretch) - 2, 2 * (MAX_LINE_POINTS - 1))
    ]


def _stretches_on_the_map(spots: list[float], view: MapView) -> Iterator[list[float]]:
    """Yield the runs of a line's steps whose boxes touch the map.

    A step is kept by the box about its two ends, which is a little generous at the
    map's corners and never drops a step that shows: a border may cross the whole map
    in one step, with both its ends off it.
    """
    stretch: list[float] = []
    points = list(_pairs(spots))
    for (x0, y0), (x1, y1) in pairwise(points):
        shows = (
            max(x0, x1) >= 0
            and min(x0, x1) <= view.width
            and max(y0, y1) >= 0
            and min(y0, y1) <= view.height
        )
        if shows:
            stretch += (x1, y1) if stretch else (x0, y0, x1, y1)
        elif stretch:
            yield stretch
            stretch = []
    if stretch:
        yield stretch


def dashes(
    lines: Sequence[Sequence[int]], view: MapView, dash: float, gap: float
) -> list[list[float]]:
    """Return some lines' stretches across a map, as dashes.

    Args:
        lines: Borders from the outlines, as for `ink_lines`.
        view: The map.
        dash: The length of a dash in pixels.
        gap: The length of the space between two.

    Returns:
        A short line for each dash, across then up for each point. A dash bends where
        its line does, and the dashes keep their beat along the whole of a stretch.

    """
    return [
        found
        for line in lines
        for stretch in _stretches_on_the_map(view.spots(line), view)
        for found in dashes_along(stretch, dash, gap)
    ]


def dashes_along(points: list[float], dash: float, gap: float) -> Iterator[list[float]]:
    """Yield the dashes along one line, the first starting at its start.

    Args:
        points: The line, across then up for each point.
        dash: The length of a dash in pixels.
        gap: The length of the space between two.

    """
    inking = True
    left = dash
    current = points[:2]
    pairs = list(_pairs(points))
    for (x0, y0), (x1, y1) in pairwise(pairs):
        length = math.hypot(x1 - x0, y1 - y0)
        along = 0.0
        while length - along > left:
            along += left
            at = (x0 + (x1 - x0) * along / length, y0 + (y1 - y0) * along / length)
            if inking:
                yield [*current, *at]
            current = list(at)
            inking = not inking
            left = dash if inking else gap
        left -= length - along
        if inking:
            current += (x1, y1)
    if inking and len(current) > 2:  # noqa: PLR2004
        yield current


def _pairs(values: Sequence[float]) -> Iterator[tuple[float, float]]:
    return zip(values[0::2], values[1::2], strict=True)


class MarkKind(Enum):
    """What a mark on a map is.

    `PIN` is a place with its name beside it. `DOT` is a place too small to name at
    this size: every place in some region, on the map of the world. `REGION` is a
    region's name on the map of the world.
    """

    PIN = auto()
    DOT = auto()
    REGION = auto()


@dataclass(frozen=True, slots=True)
class Mark:
    """Something marked on a map.

    Attributes:
        kind: What it is.
        x: Where it is, across from the map's left edge in pixels.
        y: The same, up from its bottom edge.
        pin: The place, for a pin or a dot.
        region: The region, for a region's name.
        read: How far the reader has got with the place's stories, for a pin or a
            dot; a region's name is not marked, and is left unread.
        body: How far what the mark is on reaches from its spot, in pixels, where that
            is a planet or a moon: its label goes clear of it, and a tap on it is one
            on the mark. Nothing for a mark on the Earth.

    """

    kind: MarkKind
    x: float
    y: float
    pin: Pin | None = None
    region: Region | None = None
    read: ReadState = ReadState.UNREAD
    body: float = 0.0

    @property
    def label(self) -> str:
        """The name to show at the mark: the place's, or the region's."""
        if self.pin is not None:
            return self.pin.label
        return "" if self.region is None else self.region.name

    @property
    def story_count(self) -> int:
        """How many stories are set at the mark's place; none at a region's name."""
        return 0 if self.pin is None else len(self.pin.stories)

    @property
    def thing(self) -> Region | Pin | None:
        """What the focus is on when it is on this mark; None for a dot, which takes none."""
        if self.kind is MarkKind.DOT:
            return None
        return self.pin if self.kind is MarkKind.PIN else self.region


# Where the map of the world has the region off the Earth: a small moon in the corner at
# the top right, which the globe's oval leaves empty. In shares of the map's width.
_CORNER_MOON_FROM_THE_RIGHT = 0.047
_CORNER_MOON_FROM_THE_TOP = 0.021
_CORNER_MOON_RADIUS = 0.017


def corner_moon(view: MapView) -> tuple[float, float, float]:
    """Return where the map of the world has its moon: across, up, and the moon's radius.

    Args:
        view: The map of the world at its size in pixels.

    """
    return (
        view.width * (1 - _CORNER_MOON_FROM_THE_RIGHT),
        view.height - view.width * _CORNER_MOON_FROM_THE_TOP,
        view.width * _CORNER_MOON_RADIUS,
    )


def spot_of(thing: Region | Pin, view: MapView) -> tuple[float, float]:
    """Return where a region or a pin is marked on a map, across and up in pixels.

    Args:
        thing: The region, on the map of the world; or the pin.
        view: The map at its size in pixels.

    """
    if isinstance(thing, Region) and thing.off_earth:
        across, up, _radius = corner_moon(view)
        return across, up
    return view.spot(thing.longitude, thing.latitude)


def marks_on(
    atlas_map: AtlasMap,
    pins: tuple[Pin, ...],
    view: MapView,
    read_states: ReadStates = NOTHING_READ,
) -> tuple[Mark, ...]:
    """Return what is marked on a map.

    A region's map has a pin for each place its box holds. The map of the world has the
    regions' names, a pin for each place in no region, and a dot for every other place
    on the Earth.
    A pin and a dot each say how far the reader has got with the place's stories.

    Args:
        atlas_map: The map.
        pins: Every pin of the atlas.
        view: The map at its size in pixels.
        read_states: What the reading history says of every story; by default, that
            none is read.

    """

    def place(kind: MarkKind, pin: Pin) -> Mark:
        body = (
            body_named(pin.label).radius * chart_measure(view.width, view.height)
            if pin.off_earth
            else 0.0
        )
        return Mark(
            kind, *spot_of(pin, view), pin=pin, read=pin_read_state(pin, read_states), body=body
        )

    if atlas_map.region is not None:
        return tuple(place(MarkKind.PIN, pin) for pin in pins_in(atlas_map.region, pins))

    apart = pins_in_no_region(pins)
    return (
        *(
            Mark(
                MarkKind.REGION,
                *spot_of(region, view),
                region=region,
                body=corner_moon(view)[2] if region.off_earth else 0.0,
            )
            for region in REGIONS
        ),
        *(place(MarkKind.PIN, pin) for pin in apart),
        *(place(MarkKind.DOT, pin) for pin in pins if pin not in apart and not pin.off_earth),
    )


@dataclass(frozen=True, slots=True)
class LabelRoom:
    """The sizes that say where a label may go.

    Attributes:
        width: The map's width in pixels.
        height: Its height.
        pin_radius: How far a pin reaches from its spot.
        dot_radius: How far a dot does.
        gap: The space between a pin and its label.

    """

    width: float
    height: float
    pin_radius: float
    dot_radius: float
    gap: float


def place_labels(
    marks: Sequence[Mark], sizes: Sequence[tuple[float, float]], room: LabelRoom
) -> list[Rect | None]:
    """Find each mark's label a place on the map, or find that it has none.

    A region's name is centred on its mark, or as near as leaves the fewest places
    under it; it is always shown. That of the region off the Earth is under its moon. A
    pin's label takes the first of the places about
    its pin (to the right, to the left, above, below, then the corners) that is on
    the map, clear of every label already placed and clear of every other pin and
    dot. The pins with the most stories choose first. A pin left with no clear place
    then has one that other pins' labels are over, if each of those has another clear
    place to move to. A dot has no label.

    Args:
        marks: The marks on the map.
        sizes: The width and height of each mark's label, in the same order.
        room: The map's size and the sizes of what is drawn at a mark.

    Returns:
        For each mark, in the same order, its label's box or None when it has no label.

    """
    # What is drawn at each place's own spot: no label may lie over another's.
    spots: list[Rect | None] = [_reach(mark, room) for mark in marks]
    placed: list[Rect | None] = [None] * len(marks)

    for at, mark in enumerate(marks):
        if mark.kind is MarkKind.REGION:
            placed[at] = min(
                (
                    _moved_onto_the_map(box, room)
                    for box in _about_the_middle(mark, sizes[at], room)
                ),
                key=lambda box: _in_the_way(box, at, placed, spots),
            )

    by_stories = sorted(
        (at for at, mark in enumerate(marks) if mark.kind is MarkKind.PIN),
        key=lambda at: -marks[at].story_count,
    )
    # The places each pin's label could take were there no other label.
    places = {
        at: [
            box
            for box in _about_a_pin(marks[at], sizes[at], room)
            if _inside(box, room) and not _in_the_way(box, at, (), spots)
        ]
        for at in by_stories
    }
    for at in by_stories:
        placed[at] = _first_clear(places[at], placed)
    for at in by_stories:
        if placed[at] is None:
            _make_room(at, placed, places)
    return placed


def _first_clear(boxes: Sequence[Rect], placed: Sequence[Rect | None]) -> Rect | None:
    """Return the first of some boxes that lies over no label placed; None if all do."""
    return next((box for box in boxes if not _labels_under(box, placed)), None)


def _labels_under(box: Rect, placed: Sequence[Rect | None]) -> list[int]:
    """Return which of the labels placed a box lies over."""
    return [at for at, other in enumerate(placed) if other is not None and _overlap(box, other)]


def _make_room(own: int, placed: list[Rect | None], places: Mapping[int, Sequence[Rect]]) -> None:
    """Place a label where others are, if each of those has another clear place.

    The place that moves the fewest labels is taken. With none to be had, every label
    stays as it was. A region's name has no places here, and so never moves.

    Args:
        own: Which mark's label to place.
        placed: Where every label is; changed only if this one is placed.
        places: For each pin, the places its label could take were there no other.

    """
    for box in sorted(places[own], key=lambda box: len(_labels_under(box, placed))):
        under = _labels_under(box, placed)
        trial = [None if at in under else other for at, other in enumerate(placed)]
        trial[own] = box
        for at in under:
            trial[at] = _first_clear(places.get(at, ()), trial)
        if all(trial[at] is not None for at in under):
            placed[:] = trial
            return


def _in_the_way(
    box: Rect, own: int, placed: Sequence[Rect | None], spots: Sequence[Rect | None]
) -> int:
    """Count the labels placed and the other places' spots that a box lies over."""
    return sum(
        other is not None and _overlap(box, other)
        for others in (placed, spots[:own], spots[own + 1 :])
        for other in others
    )


def label_in_focus(
    marks: Sequence[Mark],
    sizes: Sequence[tuple[float, float]],
    room: LabelRoom,
    placed: Sequence[Rect | None],
    at: int,
) -> Rect | None:
    """Find a place for the label of the mark that has the focus.

    A pin whose label was left off the map for want of room shows it while it has the
    focus: in whichever place about the pin lies over the least, since none is clear.
    It is drawn over what it covers.

    Args:
        marks: The marks on the map.
        sizes: The size of each mark's label.
        room: The map's size and the sizes of what is drawn at a mark.
        placed: Where `place_labels` put each label.
        at: Which mark has the focus.

    Returns:
        The label's own place where it has one, and otherwise the best to be had;
        None for a dot, which has no label.

    """
    if placed[at] is not None or marks[at].kind is not MarkKind.PIN:
        return placed[at]
    spots = [_reach(mark, room) for mark in marks]
    return min(
        (_moved_onto_the_map(box, room) for box in _about_a_pin(marks[at], sizes[at], room)),
        key=lambda box: _in_the_way(box, at, placed, spots),
    )


def mark_at(
    marks: Sequence[Mark], boxes: Sequence[Rect | None], spot: tuple[float, float], reach: float
) -> int | None:
    """Find which mark a tap on the map is on.

    Args:
        marks: The marks on the map.
        boxes: Each mark's label as it is drawn, or None where it has none.
        spot: Where the tap is: across and up from the map's bottom left corner.
        reach: How far from a pin's own spot a tap still counts as on it.

    Returns:
        The place among `marks` of the mark tapped: one whose label holds the tap, and
        failing that the nearest pin within reach, or on whose moon or planet the tap
        is; the moon that stands for the region off the Earth is one. None for a tap on
        nothing, or on a dot, which takes no tap.

    """
    x, y = spot
    for at, box in enumerate(boxes):
        if box is not None and box[0] <= x <= box[0] + box[2] and box[1] <= y <= box[1] + box[3]:
            return at
    near = [
        (math.hypot(mark.x - x, mark.y - y), at)
        for at, mark in enumerate(marks)
        if mark.kind is MarkKind.PIN or mark.body
    ]
    return min(
        ((away, at) for away, at in near if away <= max(reach, marks[at].body)),
        default=(math.inf, None),
    )[1]


def within(region: Region) -> str:
    """Name a spot within a region that is not on its name, for a GUI test to tap.

    Args:
        region: The region.

    """
    return f"within {region.name}"


def region_at(
    view: MapView, marks: Sequence[Mark], boxes: Sequence[Rect | None], spot: tuple[float, float]
) -> int | None:
    """Find which region a tap on the map of the world is in.

    A region is the part of the globe its own map shows, land and sea. Those parts
    overlap, as Europe's, Africa's and Asia's do over the Middle East: a tap in more
    than one is in the region whose name is drawn nearest it.

    Args:
        view: The map, at the size it is drawn.
        marks: The marks on the map.
        boxes: Each mark's label as it is drawn, or None where it has none.
        spot: Where the tap is: across and up from the map's bottom left corner.

    Returns:
        The place among `marks` of the region's name; None for a tap in no region, or
        off the map, or on a map that names no region: a region's own.

    """
    names = [(at, mark.region) for at, mark in enumerate(marks) if mark.region is not None]
    position = view.position(*spot) if names else None
    if position is None:
        return None
    x, y = spot
    near: list[tuple[float, int]] = []
    for at, region in names:
        if not region.off_earth and region.box.holds(*position):
            box = boxes[at]
            # A name with no room to be drawn is as near as its region's own spot.
            across, up = (
                (marks[at].x, marks[at].y)
                if box is None
                else (box[0] + box[2] / 2, box[1] + box[3] / 2)
            )
            near.append((math.hypot(across - x, up - y), at))
    return min(near, default=(math.inf, None))[1]


# Half the side of the largest square that fits in a disc, as a share of its radius: what
# lies within the square is certainly on the disc.
_BOX_IN_A_DISC = math.sqrt(0.5)


def _reach(mark: Mark, room: LabelRoom) -> Rect | None:
    """Return the box about what is drawn at a mark's own spot; None for a region's name."""
    if mark.kind is MarkKind.REGION:
        return None
    radius = room.pin_radius if mark.kind is MarkKind.PIN else room.dot_radius
    radius = max(radius, mark.body * _BOX_IN_A_DISC)
    return (mark.x - radius, mark.y - radius, 2 * radius, 2 * radius)


def _about_a_pin(mark: Mark, size: tuple[float, float], room: LabelRoom) -> Iterator[Rect]:
    """Yield the places a pin's label may take, best first."""
    width, height = size
    beside = max(room.pin_radius, mark.body) + room.gap
    # At a corner the label tucks in closer: its nearest corner is a pin's width away.
    corner = max(room.pin_radius, mark.body * _BOX_IN_A_DISC)
    yield (mark.x + beside, mark.y - height / 2, width, height)
    yield (mark.x - beside - width, mark.y - height / 2, width, height)
    yield (mark.x - width / 2, mark.y + beside, width, height)
    yield (mark.x - width / 2, mark.y - beside - height, width, height)
    yield (mark.x + corner, mark.y + corner, width, height)
    yield (mark.x - corner - width, mark.y + corner, width, height)
    yield (mark.x + corner, mark.y - corner - height, width, height)
    yield (mark.x - corner - width, mark.y - corner - height, width, height)


def _about_the_middle(mark: Mark, size: tuple[float, float], room: LabelRoom) -> Iterator[Rect]:
    """Yield the places a region's name may take: on its mark, then a step each way.

    Under its moon, and nowhere else, for the region off the Earth.
    """
    width, height = size
    if mark.body:
        yield (mark.x - width / 2, mark.y - mark.body - room.gap - height, width, height)
        return
    for up in (0.0, height, -height, 2 * height, -2 * height):
        for across in (0.0, width / 2, -width / 2):
            yield (mark.x - width / 2 + across, mark.y - height / 2 + up, width, height)


def _moved_onto_the_map(box: Rect, room: LabelRoom) -> Rect:
    """Return a box moved, as little as need be, to lie on the map."""
    x, y, width, height = box
    return (
        min(max(x, 0.0), max(room.width - width, 0.0)),
        min(max(y, 0.0), max(room.height - height, 0.0)),
        width,
        height,
    )


def _inside(box: Rect, room: LabelRoom) -> bool:
    x, y, width, height = box
    return x >= 0 and y >= 0 and x + width <= room.width and y + height <= room.height


def _overlap(a: Rect, b: Rect) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def sea_tile(side: int, sea: tuple[int, int, int], dot: tuple[int, int, int]) -> bytes:
    """Return one tile of the dotted sea, as the bytes of a picture.

    The tile is `side` wide and twice as tall, with a dot in the middle of each half,
    the upper one moved half a tile across: repeated, the dots fall in the slanted
    rows of a comic's printed colour. A repeating texture's sides must be powers of
    two, so `side` must be one.

    Args:
        side: The tile's width in pixels; its height is twice that.
        sea: The sea's colour: red, green and blue, each 0 to 255.
        dot: The dots' colour.

    Returns:
        Red, green, blue and opacity for each pixel, row by row.

    """
    radius = side * 0.2
    centres = ((side / 2, side / 2), (0.0, 3 * side / 2), (float(side), 3 * side / 2))
    pixels = bytearray()
    for row in range(2 * side):
        for column in range(side):
            away = min(math.hypot(column + 0.5 - x, row + 0.5 - y) for x, y in centres)
            # A pixel's width of blend at the rim, so the dot's edge is not jagged.
            cover = min(max(radius + 0.5 - away, 0.0), 1.0)
            pixels += bytes(round(s + (d - s) * cover) for s, d in zip(sea, dot, strict=True))
            pixels.append(255)
    return bytes(pixels)
