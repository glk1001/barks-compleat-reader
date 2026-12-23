"""The atlas's map: one of its eight maps, drawn like a map in a comic.

Black ink coasts, flat yellow land, a dotted blue sea, red pins and boxed labels, on
the cream of the page. The colours are the picture's own and do not follow the theme.
The eighth is a chart of the night sky, for the stories off the Earth; the map of the
world has a small moon in its corner that stands for it.

The sea, the land and the lines are drawn once, into a texture twice the size of the
map, and the texture is what the window shows: Kivy redraws the whole window whenever
anything in it changes, and drawing some tens of thousands of triangles each time is
slow where there is no graphics card. Twice the size is also what gives the coasts a
smooth edge. The pins and the labels are drawn over the texture, and drawn again
alone when the focus moves: the texture is kept.

The focus is shown in the picture's own way and not by the app's ring, which is the
colour of the land: the pin that has it is larger and ringed, and its label is set
light on dark. A tap on a pin or on a label is handed to whoever asked for it
(`on_mark_pressed`).

A pin says how far the reader has got with its place: red while nothing there is
read, half red and half ink once something is, all ink when everything is. A dot on
the map of the world says the same of its place. With no reading history every pin
is red.

The map is drawn on nothing of its own: whatever is behind its box shows about it, in
the corners the world's oval leaves, and through the sea. The land is solid.

A box the map is to fill has the map in the middle of it (`fills_its_box`): the top
half of a single page, and on the two-page spread the left of the pair, for a region
with its stories beside it. Otherwise the map is at the top of its box, and the place
that has the focus is listed from a margin under it: a wide map across the two-page
spread, the world's or a wide region's.

Everything drawn is worked out by ``core.atlas_map`` and ``core.atlas_sky_drawing``;
this module only hands their numbers to Kivy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

from comic_utils.timing import Timing
from kivy.core.image import Texture
from kivy.core.text import Label as CoreLabel
from kivy.graphics import (
    ClearBuffers,
    ClearColor,
    Color,
    Ellipse,
    Fbo,
    Line,
    Mesh,
    PopMatrix,
    PushMatrix,
    Rectangle,
    Translate,
)
from kivy.metrics import dp
from kivy.properties import (  # ty: ignore[import-not-found]
    BooleanProperty,
    NumericProperty,
)
from kivy.uix.widget import Widget

from barks_reader.core.atlas_map import (
    AtlasMap,
    LabelRoom,
    Mark,
    MarkKind,
    dashes,
    ink_lines,
    label_in_focus,
    land_meshes,
    map_view,
    mark_at,
    marks_on,
    place_labels,
    region_at,
    sea_mesh,
    sea_tile,
    within,
)
from barks_reader.core.atlas_read import NOTHING_READ, count_marks
from barks_reader.core.atlas_sky_drawing import SKY, Fill, captions, moon_shapes, sky_shapes
from barks_reader.core.read_state import ReadState

from .font_manager import FontManager
from .tap_targets import window_rect

if TYPE_CHECKING:
    from collections.abc import Callable

    from kivy.input.motionevent import MotionEvent

    from barks_reader.core.atlas import Pin, Region
    from barks_reader.core.atlas_map import Rect
    from barks_reader.core.atlas_outlines import OutlineSet
    from barks_reader.core.atlas_projection import MapView
    from barks_reader.core.atlas_sky_drawing import Shape
    from barks_reader.core.read_state import ReadStates

type _Colour = tuple[float, float, float, float]


def _colour(red: int, green: int, blue: int) -> _Colour:
    return (red / 255, green / 255, blue / 255, 1.0)


_SEA_RGB = (0x8C, 0xCF, 0xE6)
_SEA_DOT_RGB = (0x6F, 0xBB, 0xD8)
# Nothing, but the sea's colour: the sea is blended into what the texture is cleared to,
# and over black it would come out darker than it is.
_CLEAR_SEA = (*_colour(*_SEA_RGB)[:3], 0.0)
_LAND = _colour(0xF7, 0xD7, 0x74)
_INK = _colour(0x14, 0x14, 0x14)
_PIN = _colour(0xD9, 0x28, 0x1E)
_PIN_SHINE = _colour(0xFF, 0xD9, 0xD2)
# A pin whose stories are read is filled with the ink itself: of the darks tried, the
# one a reader who sees red poorly tells most surely from the red.
_READ_PIN = _INK
_READ_PIN_SHINE = _colour(0x8C, 0x8C, 0x8C)
_LABEL = _colour(0xFF, 0xFB, 0xE6)
_WHITE = (1.0, 1.0, 1.0, 1.0)
# The sea lets some of what is behind the map through. The land, the lines, the pins and
# the labels do not.
_SEA_OPACITY = 0.65
_SEA_TINT = (1.0, 1.0, 1.0, _SEA_OPACITY)

# The texture is drawn at this many times the map's size, and shown at the map's.
_TEXTURE_SCALE = 2

# A repeating texture's sides must be powers of two, or it draws black.
_SEA_TILE_SIDE = 32

# Every size below is for a map box this wide, and grows and shrinks with the box.
_REFERENCE_WIDTH = 780.0
_MARGIN = 10.0
_SEA_TILE_WIDTH = 9.0
_COAST_INK = 0.8
_BORDER_INK = 0.5
_BORDER_DASH = 5.0
_BORDER_GAP = 3.5
# The world's borders are drawn this much lighter and shorter in the dash: at its
# size Europe's would otherwise be a thicket.
_WORLD_BORDERS = 0.7
_FRAME_INK = 2.0
_PIN_RADIUS = 5.0
_DOT_RADIUS = 2.6
_MARK_INK = 1.2
_LABEL_GAP = 3.0
_LABEL_TYPE = 12.5
_REGION_TYPE = 14.5
# The names written on the chart of the sky itself, of what has no pin.
_CAPTION_TYPE = 12.5
_CAPTION_GAP = 4.0
_LABEL_PADDING = (4.0, 1.5)
_LABEL_INK = 1.0
_LEAST_TYPE = 9.0
# The pin that has the focus is this much larger, with a ring this far out from it.
_FOCUS_PIN_GROWTH = 1.4
_FOCUS_RING_RADIUS = 2.1
_FOCUS_RING_INK = 1.4

# A tap this near a pin is on it: a finger is wider than a pin.
_TAP_REACH = 14  # dp

_FONT_NAME = FontManager.main_index_item_font_name


@dataclass(frozen=True, slots=True)
class MapShown:
    """What a map showed when it was drawn, for the log.

    Attributes:
        width: The map's width in pixels.
        height: Its height.
        pins: How many pins it has.
        dots: How many dots.
        labels: How many of the pins have their label on the map.
        all_read: How many of the pins and dots are drawn as all read.
        part_read: How many are drawn as part read.
        elapsed: How long the drawing took, as the log writes a time.

    """

    width: int
    height: int
    pins: int
    dots: int
    labels: int
    all_read: int
    part_read: int
    elapsed: str


@dataclass(frozen=True, slots=True)
class _Laid:
    """A map as it was last laid out for the box: what `show` worked out and keeps.

    Attributes:
        picture: What holds the texture of the sea, the land and the lines.
        view: The map at the size it is drawn: where each position falls on it.
        size: The map's width and height in pixels.
        unit: How much larger than at the reference width everything is drawn.
        left: The map's left edge, across from the box's.
        bottom: Its bottom edge, up from the box's.
        foot: Where what is under the map starts, up from the box's foot.
        marks: What is marked on it.
        labels: Each mark's name as a picture of its text; None for a dot.
        boxes: Where each label is drawn; None for one with no room, and for a dot.
        room: The sizes the labels were placed by.

    """

    picture: Fbo
    view: MapView
    size: tuple[float, float]
    unit: float
    left: int
    bottom: int
    foot: float
    marks: tuple[Mark, ...]
    labels: list[Texture | None]
    boxes: list[Rect | None]
    room: LabelRoom


class AtlasMapWidget(Widget):
    """Draws one map of the atlas at the top of its own box, centred across it.

    The box is the most room the map may take; the map keeps its shape within it, with
    a margin about it. A box the map is to fill has the map in the middle of it.
    """

    # Where what is under the map starts, up from the window's foot: a margin below
    # the map, or the foot of a box the map fills. The box's own foot until a map is
    # drawn.
    map_foot = NumericProperty(0.0)
    # Whether the box is all the map's own, with the map in its middle.
    # Read when a map is drawn (`show`): whoever sets it draws the map again.
    fills_its_box = BooleanProperty(defaultvalue=False)

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self._tile: Texture | None = None
        self._laid: _Laid | None = None
        self._focus: Region | Pin | None = None
        self._origin: Translate | None = None
        # Called with the region or the pin a tap is on.
        self.on_mark_pressed: Callable[[Region | Pin], None] | None = None
        self.bind(pos=self._follow_the_box)

    def show(
        self,
        atlas_map: AtlasMap,
        outlines: OutlineSet,
        pins: tuple[Pin, ...],
        focus: Region | Pin | None = None,
        read_states: ReadStates = NOTHING_READ,
    ) -> MapShown:
        """Draw a map to fit the box as it is now.

        Args:
            atlas_map: The map to draw.
            outlines: The land, coasts and borders at the detail that suits the map.
            pins: Every pin of the atlas; the map marks those it holds.
            focus: The region or the pin that has the focus, if any has.
            read_states: What the reading history says of every story; by default,
                that none is read.

        Returns:
            What was drawn.

        """
        timing = Timing()
        unit = self.width / _REFERENCE_WIDTH
        margin = _MARGIN * unit
        view = map_view(atlas_map, self.width - 2 * margin, self.height - 2 * margin)
        # On whole pixels, as the labels are: text drawn between two is soft.
        left = round((self.width - view.width) / 2)
        if self.fills_its_box:
            bottom = round((self.height - view.height) / 2)
            foot = 0.0
        else:
            bottom = round(self.height - margin - view.height)
            foot = bottom - margin
            # A map narrower than a box it does not fill, as a wide region's may be
            # across the spread: its pins and labels are sized for the map, not for
            # the box, or they crowd one another off it.
            unit *= min(1.0, (view.width + 2 * margin) / self.width)

        marks = marks_on(atlas_map, pins, view, read_states)
        labels = [_label_texture(mark, unit) for mark in marks]
        room = LabelRoom(
            view.width, view.height, _PIN_RADIUS * unit, _DOT_RADIUS * unit, _LABEL_GAP * unit
        )
        boxes = place_labels(marks, [_box_size(texture, unit) for texture in labels], room)
        self._laid = _Laid(
            picture=self._drawn(atlas_map, outlines, view, unit),
            view=view,
            size=(view.width, view.height),
            unit=unit,
            left=left,
            bottom=bottom,
            foot=foot,
            marks=marks,
            labels=labels,
            boxes=boxes,
            room=room,
        )
        self._focus = focus
        self._draw()

        read = count_marks(mark.read for mark in marks if mark.kind is not MarkKind.REGION)
        return MapShown(
            width=round(view.width),
            height=round(view.height),
            pins=sum(mark.kind is MarkKind.PIN for mark in marks),
            dots=sum(mark.kind is MarkKind.DOT for mark in marks),
            labels=sum(
                box is not None and mark.kind is MarkKind.PIN
                for mark, box in zip(marks, boxes, strict=True)
            ),
            all_read=read.finished,
            part_read=read.part_read,
            elapsed=timing.get_elapsed_time_with_unit(),
        )

    def set_focus(self, focus: Region | Pin | None) -> None:
        """Show the focus on another region or pin of the map as it is drawn, or on none.

        The map's picture is kept: only what lies over it is drawn again.

        Args:
            focus: The region or the pin that has the focus now.

        """
        self._focus = focus
        if self._laid is not None:
            self._draw()

    def clear(self) -> None:
        """Draw nothing, and let the map's picture go."""
        canvas = self.canvas
        assert canvas is not None  # Kivy populates this on widget construction.
        canvas.clear()
        self._laid = None
        self._focus = None
        self._origin = None
        self.map_foot = self.y

    def tap_target_regions(self) -> dict[str, Rect]:
        """Return where a tap reaches each region and pin, by name, for a GUI test.

        A pin is tapped on its own spot, a region on its name. A region of the world
        is tapped within it too (`within` names the spot): on the first dot of its
        own that no name is drawn over and no pin is within reach of. The one off the
        Earth has no dots: for that the spot is its moon.
        """
        laid = self._laid
        if laid is None:
            return {}
        regions: dict[str, Rect] = {}
        boxes = self._boxes_drawn(laid)
        for mark, box in zip(laid.marks, laid.boxes, strict=True):
            name = mark.label
            if mark.kind is MarkKind.PIN:
                radius = laid.room.pin_radius
                x, y, width, height = (mark.x - radius, mark.y - radius, 2 * radius, 2 * radius)
            elif mark.kind is MarkKind.REGION:
                if mark.region is not None and mark.region.off_earth:
                    regions[within(mark.region)] = window_rect(
                        self,
                        self.x + laid.left + mark.x - mark.body,
                        self.y + laid.bottom + mark.y - mark.body,
                        2 * mark.body,
                        2 * mark.body,
                    )
                if box is None:
                    continue
                x, y, width, height = box
            else:
                spot, radius = (mark.x, mark.y), laid.room.dot_radius
                at = (
                    region_at(laid.view, laid.marks, boxes, spot)
                    if mark_at(laid.marks, boxes, spot, dp(_TAP_REACH)) is None
                    else None
                )
                region = None if at is None else laid.marks[at].region
                if region is None or within(region) in regions:
                    continue
                name = within(region)
                x, y, width, height = (mark.x - radius, mark.y - radius, 2 * radius, 2 * radius)
            regions[name] = window_rect(
                self, self.x + laid.left + x, self.y + laid.bottom + y, width, height
            )
        return regions

    @override
    def on_touch_down(self, touch: MotionEvent) -> bool:
        """Hand a tap on a pin or on a label to whoever asked for the map's taps.

        On the map of the world a tap on neither, anywhere within a region, is handed
        on as one on the region's name. A turn of the mouse wheel arrives as a touch
        too, and is no tap.
        """
        laid = self._laid
        if (
            laid is None
            or self.on_mark_pressed is None
            or touch.is_mouse_scrolling
            or not self.collide_point(*touch.pos)
        ):
            return bool(super().on_touch_down(touch))
        spot = (touch.x - self.x - laid.left, touch.y - self.y - laid.bottom)
        boxes = self._boxes_drawn(laid)
        at = mark_at(laid.marks, boxes, spot, dp(_TAP_REACH))
        if at is None:
            at = region_at(laid.view, laid.marks, boxes, spot)
        thing = None if at is None else laid.marks[at].thing
        if thing is None:
            return bool(super().on_touch_down(touch))
        self.on_mark_pressed(thing)
        return True

    def _boxes_drawn(self, laid: _Laid) -> list[Rect | None]:
        """Return each label's box as it is drawn now: the focused pin's among them."""
        boxes = list(laid.boxes)
        at = self._focused_mark(laid)
        if at is not None:
            sizes = [_box_size(texture, laid.unit) for texture in laid.labels]
            boxes[at] = label_in_focus(laid.marks, sizes, laid.room, laid.boxes, at)
        return boxes

    def _focused_mark(self, laid: _Laid) -> int | None:
        """Return the place among the marks of the one that has the focus, if it is here."""
        if self._focus is None:
            return None
        return next((at for at, mark in enumerate(laid.marks) if mark.thing == self._focus), None)

    def _draw(self) -> None:
        """Draw the map's picture and, over it, the marks and their labels."""
        laid = self._laid
        assert laid is not None
        width, height = laid.size
        unit = laid.unit
        focused = self._focused_mark(laid)
        boxes = self._boxes_drawn(laid)

        canvas = self.canvas
        assert canvas is not None  # Kivy populates this on widget construction.
        canvas.clear()
        with canvas:
            PushMatrix()
            self._origin = Translate(round(self.x), round(self.y))
            PushMatrix()
            Translate(laid.left, laid.bottom)
            Color(*_WHITE)
            Rectangle(texture=laid.picture.texture, pos=(0, 0), size=(width, height))
            for at, mark in enumerate(laid.marks):
                if at != focused:
                    _draw_mark(mark, unit)
            for at, (mark, texture, box) in enumerate(
                zip(laid.marks, laid.labels, boxes, strict=True)
            ):
                if box is not None and at != focused:
                    _draw_label(mark, texture, box, unit)
            # What has the focus goes on last, over anything its label has to cover.
            if focused is not None:
                _draw_mark(laid.marks[focused], unit, in_focus=True)
                box = boxes[focused]
                assert box is not None  # A pin or a region's name always has one in focus.
                _draw_label(laid.marks[focused], laid.labels[focused], box, unit, in_focus=True)
            PopMatrix()
            PopMatrix()
        self.map_foot = self.y + laid.foot

    def _follow_the_box(self, *_args: object) -> None:
        """Move what is drawn with the box: it is drawn from the box's own corner."""
        if self._origin is not None:
            self._origin.x, self._origin.y = round(self.x), round(self.y)
        laid = self._laid
        self.map_foot = self.y if laid is None else self.y + laid.foot

    def _drawn(self, atlas_map: AtlasMap, outlines: OutlineSet, view: MapView, unit: float) -> Fbo:
        """Draw the sea, the land and the lines into a texture and return what holds it."""
        scale = _TEXTURE_SCALE
        large = map_view(atlas_map, view.width * scale, view.height * scale)
        ink = unit * scale
        if self._tile is None:
            self._tile = _sea_tile_texture()
        tile_width = _SEA_TILE_WIDTH * ink

        picture = Fbo(size=(math.ceil(large.width), math.ceil(large.height)))
        if atlas_map.region is not None and atlas_map.region.off_earth:
            with picture:
                ClearColor(*SKY)
                ClearBuffers()
                _draw_shapes(sky_shapes(large, outlines, ink))
                _write_captions(large, ink)
                Color(*_INK)
                Line(points=large.edge(), close=True, width=_FRAME_INK * ink, joint="round")
            picture.draw()
            return picture
        with picture:
            # Clear, not paper: what is behind the map shows where its shape leaves
            # the texture's corners, as the world's oval does.
            ClearColor(*_CLEAR_SEA)
            ClearBuffers()
            Color(*_SEA_TINT)
            sea = sea_mesh(large, tile_width, 2 * tile_width)
            Mesh(
                vertices=sea.vertices, indices=sea.indices, mode="triangle_fan", texture=self._tile
            )
            Color(*_LAND)
            for mesh in land_meshes(outlines.land, large):
                Mesh(vertices=mesh.vertices, indices=mesh.indices, mode="triangles")
            Color(*_INK)
            border = ink * (_WORLD_BORDERS if atlas_map.region is None else 1.0)
            for dash in dashes(
                outlines.borders, large, _BORDER_DASH * border, _BORDER_GAP * border
            ):
                Line(points=dash, width=_BORDER_INK * border, cap="none", joint="round")
            for line in ink_lines(outlines.coasts, large):
                Line(points=line, width=_COAST_INK * ink, cap="round", joint="round")
            # The map's own frame: half of it falls outside the texture, so it is drawn
            # at twice the weight it shows.
            Line(points=large.edge(), close=True, width=_FRAME_INK * ink, joint="round")
            if atlas_map.region is None:
                _draw_shapes(moon_shapes(large, ink))
        picture.draw()
        return picture


def _draw_shapes(shapes: list[Shape]) -> None:
    """Draw the shapes of the sky, in their order."""
    for shape in shapes:
        Color(*shape.colour)
        if isinstance(shape, Fill):
            mesh = shape.mesh
            Mesh(vertices=mesh.vertices, indices=mesh.indices, mode="triangles")
        else:
            Line(points=shape.points, width=shape.width, close=shape.closed, joint="round")


def _write_captions(view: MapView, ink: float) -> None:
    """Write the names of the planets that have no pin on the chart of the sky."""
    # Kivy picks its text provider at import: a checker sees a name that may be None.
    assert CoreLabel is not None
    Color(*_WHITE)
    for caption in captions(view, _CAPTION_GAP * ink):
        label = CoreLabel(
            text=caption.text, font_name=_FONT_NAME, font_size=_CAPTION_TYPE * ink, italic=True
        )
        label.refresh()
        texture = label.texture
        Rectangle(
            texture=texture,
            pos=(round(caption.x - texture.width / 2), round(caption.top - texture.height)),
            size=texture.size,
        )


def _sea_tile_texture() -> Texture:
    """Return the dotted sea's one tile, as a texture that repeats."""
    size = (_SEA_TILE_SIDE, 2 * _SEA_TILE_SIDE)
    pixels = sea_tile(_SEA_TILE_SIDE, _SEA_RGB, _SEA_DOT_RGB)
    texture = Texture.create(size=size, colorfmt="rgba")

    def fill(tile: Texture) -> None:
        tile.blit_buffer(pixels, colorfmt="rgba", bufferfmt="ubyte")

    fill(texture)
    # A texture made here is empty again after the graphics context is rebuilt.
    texture.add_reload_observer(fill)
    texture.wrap = "repeat"
    return texture


def _label_texture(mark: Mark, unit: float) -> Texture | None:
    """Return a mark's name as a picture of its text; None for a dot, which has none."""
    if mark.kind is MarkKind.DOT:
        return None
    # Kivy picks its text provider at import: a checker sees a name that may be None.
    assert CoreLabel is not None
    size = _REGION_TYPE if mark.kind is MarkKind.REGION else _LABEL_TYPE
    label = CoreLabel(
        text=mark.label, font_name=_FONT_NAME, font_size=max(size * unit, _LEAST_TYPE), bold=True
    )
    label.refresh()
    return label.texture


def _box_size(texture: Texture | None, unit: float) -> tuple[float, float]:
    """Return the size of the box about a label's text; nothing for no label."""
    if texture is None:
        return (0.0, 0.0)
    across, up = _LABEL_PADDING
    return (texture.width + 2 * across * unit, texture.height + 2 * up * unit)


def _draw_mark(mark: Mark, unit: float, *, in_focus: bool = False) -> None:
    """Draw what stands on a mark's own spot: a pin, a dot, or nothing for a region.

    The pin that has the focus is drawn larger, in a ring. A place all read is ink
    throughout; one part read has its left half in ink, as the tree's mark for a
    part-read story is the left half of a disc.
    """
    if mark.kind is MarkKind.REGION:
        return
    radius = (_PIN_RADIUS if mark.kind is MarkKind.PIN else _DOT_RADIUS) * unit
    ink = _MARK_INK * unit if mark.kind is MarkKind.PIN else _MARK_INK * unit / 2
    if in_focus:
        Color(*_INK)
        Line(
            circle=(mark.x, mark.y, radius * _FOCUS_RING_RADIUS),
            width=_FOCUS_RING_INK * unit,
        )
        radius *= _FOCUS_PIN_GROWTH
    Color(*_INK)
    _disc(mark.x, mark.y, radius)
    within = radius - ink
    Color(*(_READ_PIN if mark.read is ReadState.FINISHED else _PIN))
    _disc(mark.x, mark.y, within)
    if mark.read is ReadState.PART_READ:
        Color(*_READ_PIN)
        _disc(mark.x, mark.y, within, left_half=True)
    if mark.kind is MarkKind.PIN:
        # The glint a comic gives anything round and shiny: it falls on the left,
        # which is ink once anything of the place is read.
        Color(*(_PIN_SHINE if mark.read is ReadState.UNREAD else _READ_PIN_SHINE))
        _disc(mark.x - radius * 0.3, mark.y + radius * 0.3, radius * 0.25)


def _disc(x: float, y: float, radius: float, *, left_half: bool = False) -> None:
    pos, size = (x - radius, y - radius), (2 * radius, 2 * radius)
    if left_half:
        # Kivy turns an ellipse's angles clockwise from the top.
        Ellipse(pos=pos, size=size, angle_start=180, angle_end=360)
    else:
        Ellipse(pos=pos, size=size)


def _draw_label(
    mark: Mark, texture: Texture | None, box: Rect, unit: float, *, in_focus: bool = False
) -> None:
    """Draw a mark's name in its box: ink, the label's ground within it, and the text.

    The label that has the focus is set the other way about: light text on ink, in a
    light edge that keeps it apart from the coasts.
    """
    assert texture is not None  # A mark with a box has a name.
    x, y, width, height = (round(value) for value in box)
    ink = max(round(_LABEL_INK * unit), 1) * (2 if mark.kind is MarkKind.REGION else 1)
    edge, ground, text = (_LABEL, _INK, _LABEL) if in_focus else (_INK, _LABEL, _INK)
    Color(*edge)
    Rectangle(pos=(x, y), size=(width, height))
    Color(*ground)
    Rectangle(pos=(x + ink, y + ink), size=(width - 2 * ink, height - 2 * ink))
    Color(*text)
    Rectangle(
        texture=texture,
        pos=(x + (width - texture.width) // 2, y + (height - texture.height) // 2),
        size=texture.size,
    )
