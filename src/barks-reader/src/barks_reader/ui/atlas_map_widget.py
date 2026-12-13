"""The atlas's map: one of its seven maps, drawn like a map in a comic.

Black ink coasts, flat yellow land, a dotted blue sea, red pins and boxed labels, on
the cream of the page. The colours are the picture's own and do not follow the theme.

The sea, the land and the lines are drawn once, into a texture twice the size of the
map, and the texture is what the window shows: Kivy redraws the whole window whenever
anything in it changes, and drawing some tens of thousands of triangles each time is
slow where there is no graphics card. Twice the size is also what gives the coasts a
smooth edge. The pins and the labels are drawn over the texture, since they will
change as the reader moves about.

Everything drawn is worked out by ``core.atlas_map``; this module only hands its
numbers to Kivy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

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
from kivy.uix.widget import Widget

from barks_reader.core.atlas_map import (
    AtlasMap,
    LabelRoom,
    Mark,
    MarkKind,
    dashes,
    ink_lines,
    land_meshes,
    map_view,
    marks_on,
    place_labels,
    sea_mesh,
    sea_tile,
)

from .font_manager import FontManager

if TYPE_CHECKING:
    from barks_reader.core.atlas import Pin
    from barks_reader.core.atlas_map import Rect
    from barks_reader.core.atlas_outlines import OutlineSet
    from barks_reader.core.atlas_projection import MapView

type _Colour = tuple[float, float, float, float]


def _colour(red: int, green: int, blue: int) -> _Colour:
    return (red / 255, green / 255, blue / 255, 1.0)


_SEA_RGB = (0x8C, 0xCF, 0xE6)
_SEA_DOT_RGB = (0x6F, 0xBB, 0xD8)
_PAPER = _colour(0xFD, 0xF6, 0xE3)
_LAND = _colour(0xF7, 0xD7, 0x74)
_INK = _colour(0x14, 0x14, 0x14)
_PIN = _colour(0xD9, 0x28, 0x1E)
_PIN_SHINE = _colour(0xFF, 0xD9, 0xD2)
_LABEL = _colour(0xFF, 0xFB, 0xE6)
_WHITE = (1.0, 1.0, 1.0, 1.0)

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
_LABEL_PADDING = (4.0, 1.5)
_LABEL_INK = 1.0
_LEAST_TYPE = 9.0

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
        elapsed: How long the drawing took, as the log writes a time.

    """

    width: int
    height: int
    pins: int
    dots: int
    labels: int
    elapsed: str


class AtlasMapWidget(Widget):
    """Draws one map of the atlas at the top of its own box, centred across it.

    The box is the most room the map may take; the map keeps its shape within it, with
    a margin of paper about it.
    """

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self._tile: Texture | None = None
        self._picture: Fbo | None = None
        self._origin: Translate | None = None
        self.bind(pos=self._follow_the_box)

    def show(self, atlas_map: AtlasMap, outlines: OutlineSet, pins: tuple[Pin, ...]) -> MapShown:
        """Draw a map to fit the box as it is now.

        Args:
            atlas_map: The map to draw.
            outlines: The land, coasts and borders at the detail that suits the map.
            pins: Every pin of the atlas; the map marks those it holds.

        Returns:
            What was drawn.

        """
        timing = Timing()
        unit = self.width / _REFERENCE_WIDTH
        margin = _MARGIN * unit
        view = map_view(atlas_map, self.width - 2 * margin, self.height - 2 * margin)
        # On whole pixels, as the labels are: text drawn between two is soft.
        left = round((self.width - view.width) / 2)
        bottom = round(self.height - margin - view.height)

        self._picture = self._drawn(atlas_map, outlines, view, unit)
        marks = marks_on(atlas_map, pins, view)
        labels = [_label_texture(mark, unit) for mark in marks]
        boxes = place_labels(
            marks,
            [_box_size(texture, unit) for texture in labels],
            LabelRoom(
                view.width, view.height, _PIN_RADIUS * unit, _DOT_RADIUS * unit, _LABEL_GAP * unit
            ),
        )

        canvas = self.canvas
        assert canvas is not None  # Kivy populates this on widget construction.
        canvas.clear()
        with canvas:
            PushMatrix()
            self._origin = Translate(round(self.x), round(self.y))
            # Paper across the box, from the map's foot up: the box's own foot is
            # left to the page, where the world's map does not reach it.
            Color(*_PAPER)
            Rectangle(pos=(0, bottom - margin), size=(self.width, view.height + 2 * margin))
            PushMatrix()
            Translate(left, bottom)
            Color(*_WHITE)
            Rectangle(texture=self._picture.texture, pos=(0, 0), size=(view.width, view.height))
            for mark in marks:
                _draw_mark(mark, unit)
            for mark, texture, box in zip(marks, labels, boxes, strict=True):
                if box is not None:
                    _draw_label(mark, texture, box, unit)
            PopMatrix()
            PopMatrix()

        return MapShown(
            width=round(view.width),
            height=round(view.height),
            pins=sum(mark.kind is MarkKind.PIN for mark in marks),
            dots=sum(mark.kind is MarkKind.DOT for mark in marks),
            labels=sum(
                box is not None and mark.kind is MarkKind.PIN
                for mark, box in zip(marks, boxes, strict=True)
            ),
            elapsed=timing.get_elapsed_time_with_unit(),
        )

    def clear(self) -> None:
        """Draw nothing, and let the map's picture go."""
        canvas = self.canvas
        assert canvas is not None  # Kivy populates this on widget construction.
        canvas.clear()
        self._picture = None
        self._origin = None

    def _follow_the_box(self, *_args: object) -> None:
        """Move what is drawn with the box: it is drawn from the box's own corner."""
        if self._origin is not None:
            self._origin.x, self._origin.y = round(self.x), round(self.y)

    def _drawn(self, atlas_map: AtlasMap, outlines: OutlineSet, view: MapView, unit: float) -> Fbo:
        """Draw the sea, the land and the lines into a texture and return what holds it."""
        scale = _TEXTURE_SCALE
        large = map_view(atlas_map, view.width * scale, view.height * scale)
        ink = unit * scale
        if self._tile is None:
            self._tile = _sea_tile_texture()
        tile_width = _SEA_TILE_WIDTH * ink

        picture = Fbo(size=(math.ceil(large.width), math.ceil(large.height)))
        with picture:
            ClearColor(*_PAPER)
            ClearBuffers()
            Color(*_WHITE)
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
        picture.draw()
        return picture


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


def _draw_mark(mark: Mark, unit: float) -> None:
    """Draw what stands on a mark's own spot: a pin, a dot, or nothing for a region."""
    if mark.kind is MarkKind.REGION:
        return
    radius = (_PIN_RADIUS if mark.kind is MarkKind.PIN else _DOT_RADIUS) * unit
    ink = _MARK_INK * unit if mark.kind is MarkKind.PIN else _MARK_INK * unit / 2
    Color(*_INK)
    _disc(mark.x, mark.y, radius)
    Color(*_PIN)
    _disc(mark.x, mark.y, radius - ink)
    if mark.kind is MarkKind.PIN:
        # The glint a comic gives anything round and red.
        Color(*_PIN_SHINE)
        _disc(mark.x - radius * 0.3, mark.y + radius * 0.3, radius * 0.25)


def _disc(x: float, y: float, radius: float) -> None:
    Ellipse(pos=(x - radius, y - radius), size=(2 * radius, 2 * radius))


def _draw_label(mark: Mark, texture: Texture | None, box: Rect, unit: float) -> None:
    """Draw a mark's name in its box: ink, the label's ground within it, and the text."""
    assert texture is not None  # A mark with a box has a name.
    x, y, width, height = (round(value) for value in box)
    ink = max(round(_LABEL_INK * unit), 1) * (2 if mark.kind is MarkKind.REGION else 1)
    Color(*_INK)
    Rectangle(pos=(x, y), size=(width, height))
    Color(*_LABEL)
    Rectangle(pos=(x + ink, y + ink), size=(width - 2 * ink, height - 2 * ink))
    Color(*_INK)
    Rectangle(
        texture=texture,
        pos=(x + (width - texture.width) // 2, y + (height - texture.height) // 2),
        size=texture.size,
    )
