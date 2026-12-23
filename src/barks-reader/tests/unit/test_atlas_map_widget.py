"""Tests for the atlas's map widget: what it hands Kivy to draw, and where.

Kivy's drawing instructions are patched out, so no window or graphics context is
needed: each test reads what the widget asked for. What the maps look like is checked
on the real app, by the GUI tests and by eye.
"""
# ruff: noqa: SLF001, PLR2004

from __future__ import annotations

import math
from contextlib import ExitStack
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, call, patch

import pytest
from barks_reader.core import atlas_sky_drawing as sky_drawing
from barks_reader.core.atlas import REGIONS, Pin, build_pins, pins_in
from barks_reader.core.atlas_map import (
    ATLAS_MAPS,
    AtlasMap,
    Mark,
    MarkKind,
    TriangleMesh,
    corner_moon,
    map_view,
    sea_tile,
    within,
)
from barks_reader.core.atlas_outlines import load_outlines
from barks_reader.core.atlas_read import NOTHING_READ
from barks_reader.core.atlas_sky_drawing import Fill, Stroke
from barks_reader.core.read_state import ReadStates
from barks_reader.ui import atlas_map_widget as widget_module
from barks_reader.ui.atlas_map_widget import AtlasMapWidget, MapShown

if TYPE_CHECKING:
    from collections.abc import Iterator

    from barks_reader.core.atlas_outlines import AtlasOutlines
    from kivy.input.motionevent import MotionEvent

WORLD = ATLAS_MAPS[0]
SOUTH_AMERICA = ATLAS_MAPS[2]
EUROPE = ATLAS_MAPS[3]
SKY = ATLAS_MAPS[-1]
BOX = (780.0, 590.0)
MARGIN = 10.0
# How much of the sea's own colour is drawn: the rest is what is behind it.
SEA_OPACITY = 0.65

_INSTRUCTIONS = (
    "ClearBuffers",
    "ClearColor",
    "Color",
    "Ellipse",
    "Fbo",
    "Line",
    "Mesh",
    "PopMatrix",
    "PushMatrix",
    "Rectangle",
    "Translate",
)


def _fake_label(mark: Mark, _unit: float) -> SimpleNamespace | None:
    """Stand in for a label's picture: six pixels a letter, fourteen tall."""
    if mark.kind is MarkKind.DOT:
        return None
    width = 6 * len(mark.label)
    return SimpleNamespace(width=width, height=14, size=(width, 14), text=mark.label)


@pytest.fixture(scope="module")
def outlines() -> AtlasOutlines:
    return load_outlines()


@pytest.fixture(scope="module")
def pins() -> tuple[Pin, ...]:
    return build_pins()


@pytest.fixture
def drawn() -> Iterator[SimpleNamespace]:
    """Patch every drawing instruction of the module; yield the mocks by name."""
    with ExitStack() as stack:
        mocks = {
            name: stack.enter_context(patch.object(widget_module, name)) for name in _INSTRUCTIONS
        }
        mocks["tile"] = stack.enter_context(
            patch.object(widget_module, "_sea_tile_texture", return_value="the tile")
        )
        stack.enter_context(patch.object(widget_module, "_label_texture", side_effect=_fake_label))
        yield SimpleNamespace(**mocks)


@pytest.fixture
def widget() -> AtlasMapWidget:
    built = AtlasMapWidget()
    built.size = BOX
    return built


def _show(
    widget: AtlasMapWidget,
    atlas_map: AtlasMap,
    outlines: AtlasOutlines,
    pins: tuple[Pin, ...],
    read: ReadStates = NOTHING_READ,
) -> MapShown:
    which = outlines.world if atlas_map in (WORLD, SKY) else outlines.regions
    return widget.show(atlas_map, which, pins, None, read)


@pytest.fixture
def no_moon() -> Iterator[None]:
    """Leave the small moon out of the map of the world, to look at the globe alone."""
    with patch.object(widget_module, "moon_shapes", return_value=[]):
        yield


def _modes(drawn: SimpleNamespace) -> list[str]:
    return [each.kwargs["mode"] for each in drawn.Mesh.call_args_list]


class TestThePicture:
    def test_it_is_drawn_into_a_texture_twice_the_maps_size(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        shown = _show(widget, WORLD, outlines, pins)
        view = map_view(WORLD, BOX[0] - 2 * MARGIN, BOX[1] - 2 * MARGIN)
        drawn.Fbo.assert_called_once_with(
            size=(math.ceil(2 * view.width), math.ceil(2 * view.height))
        )
        drawn.Fbo.return_value.draw.assert_called_once_with()
        assert (shown.width, shown.height) == (round(view.width), round(view.height))

    @pytest.mark.usefixtures("no_moon")
    def test_the_sea_is_one_fan_of_the_dotted_tile_and_the_land_is_triangles(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        modes = _modes(drawn)
        assert modes[0] == "triangle_fan"
        assert drawn.Mesh.call_args_list[0].kwargs["texture"] == "the tile"
        assert modes[1:] == ["triangles"] * (len(modes) - 1)
        assert len(modes) > 1
        land = sum(len(each.kwargs["indices"]) for each in drawn.Mesh.call_args_list[1:])
        assert land == sum(len(run.triangles) for run in outlines.world.land)

    @pytest.mark.usefixtures("no_moon")
    def test_the_sea_goes_down_before_the_land_and_the_land_before_the_ink(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        order = MagicMock()
        order.attach_mock(drawn.Mesh, "Mesh")
        order.attach_mock(drawn.Line, "Line")
        _show(widget, WORLD, outlines, pins)
        names = [each[0] for each in order.mock_calls if each[0] in ("Mesh", "Line")]
        assert names == sorted(names, key=("Mesh", "Line").index)

    def test_the_last_line_is_the_maps_own_frame_drawn_closed(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, EUROPE, outlines, pins)
        frame = drawn.Line.call_args_list[-1].kwargs
        assert frame["close"] is True
        assert len(frame["points"]) == 8  # a region's four corners

    def test_no_line_is_longer_than_kivy_draws_wide(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, EUROPE, outlines, pins)
        assert max(len(each.kwargs["points"]) for each in drawn.Line.call_args_list) <= 2000

    def test_the_worlds_borders_are_lighter_than_a_regions(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        def border_width() -> float:
            return min(each.kwargs["width"] for each in drawn.Line.call_args_list)

        # In a box each fills, so that both are drawn for the box's width.
        widget.fills_its_box = True
        _show(widget, EUROPE, outlines, pins)
        in_a_region = border_width()
        drawn.Line.reset_mock()
        _show(widget, WORLD, outlines, pins)
        assert border_width() == pytest.approx(0.7 * in_a_region)

    def test_the_tile_is_made_once_for_all_the_maps(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        _show(widget, EUROPE, outlines, pins)
        drawn.tile.assert_called_once_with()


class TestTheSky:
    """The chart of the sky, and the small moon on the map of the world."""

    @pytest.fixture
    def label(self) -> Iterator[MagicMock]:
        with patch.object(widget_module, "CoreLabel") as label:
            label.return_value.texture = SimpleNamespace(width=40, height=20, size=(40, 20))
            yield label

    def test_the_chart_is_shapes_on_a_sky_that_lets_some_of_what_is_behind_through(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
        label: MagicMock,
    ) -> None:
        shapes = [
            Fill((1, 0, 0, 1), TriangleMesh([0.0] * 12, [0, 1, 2])),
            Stroke((0, 1, 0, 1), [1, 2, 3, 4], 0.5),
            Stroke((0, 0, 1, 1), [5, 6, 7, 8], 0.7, closed=True),
        ]
        with patch.object(widget_module, "sky_shapes", return_value=shapes) as asked:
            shown = _show(widget, SKY, outlines, pins)
        drawn.ClearColor.assert_called_once_with(*sky_drawing.SKY)
        assert 0.5 < sky_drawing.SKY[3] < 1
        drawn.Mesh.assert_called_once_with(vertices=[0.0] * 12, indices=[0, 1, 2], mode="triangles")
        one, other, frame = drawn.Line.call_args_list
        assert one == call(points=[1, 2, 3, 4], width=0.5, close=False, joint="round")
        assert other == call(points=[5, 6, 7, 8], width=0.7, close=True, joint="round")
        # The chart's own frame goes on last, as every map's does.
        assert (frame.kwargs["close"], len(frame.kwargs["points"])) == (True, 8)
        # Drawn at twice the size it is shown, for the Earth as the world's map has it.
        view, given, ink = asked.call_args.args
        assert (view.width, view.height) == pytest.approx((2 * shown.width, 2 * shown.height))
        assert given is outlines.world
        assert ink == pytest.approx(2)
        drawn.Fbo.return_value.draw.assert_called_once_with()
        assert shown.pins == shown.labels == 6
        assert [each.kwargs["text"] for each in label.call_args_list] == ["Earth", "Mars", "Pluto"]

    def test_a_planet_with_no_pin_has_its_name_under_it(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
        label: MagicMock,
    ) -> None:
        name = sky_drawing.Caption("Mars", 500.2, 300.4)
        with patch.object(widget_module, "captions", return_value=[name]):
            _show(widget, SKY, outlines, pins)
        assert label.call_args.kwargs["italic"] is True
        texture = label.return_value.texture
        assert drawn.Rectangle.call_args_list[0] == call(
            texture=texture, pos=(480, 280), size=(40, 20)
        )

    def test_the_moon_goes_over_the_map_of_the_world_and_over_no_other(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        moon = [Stroke((0, 0, 0, 1), [1, 2, 3, 4], 9.0)]
        with patch.object(widget_module, "moon_shapes", return_value=moon) as asked:
            _show(widget, EUROPE, outlines, pins)
            asked.assert_not_called()
            _show(widget, WORLD, outlines, pins)
        assert drawn.Line.call_args_list[-1].kwargs["width"] == 9.0
        asked.assert_called_once()


class TestWhereTheMapGoes:
    def test_the_texture_is_shown_at_the_maps_own_size(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, EUROPE, outlines, pins)
        view = map_view(EUROPE, BOX[0] - 2 * MARGIN, BOX[1] - 2 * MARGIN)
        assert (
            call(texture=drawn.Fbo.return_value.texture, pos=(0, 0), size=(view.width, view.height))
            in drawn.Rectangle.call_args_list
        )

    def test_the_map_is_at_the_top_of_its_box_and_centred_across_it(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        widget.pos = (40, 300)
        _show(widget, WORLD, outlines, pins)
        view = map_view(WORLD, BOX[0] - 2 * MARGIN, BOX[1] - 2 * MARGIN)
        box_corner, map_corner = drawn.Translate.call_args_list
        assert box_corner == call(40, 300)
        assert map_corner == call(
            round((BOX[0] - view.width) / 2), round(BOX[1] - MARGIN - view.height)
        )

    def test_nothing_of_the_maps_own_is_drawn_behind_it(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        """What is behind the box shows about the map, and in the corners its oval leaves."""
        _show(widget, WORLD, outlines, pins)
        first = drawn.Rectangle.call_args_list[0].kwargs
        assert first["texture"] is drawn.Fbo.return_value.texture
        # The texture is cleared to nothing, before the map is drawn in it.
        drawn.ClearColor.assert_called_once()
        assert drawn.ClearColor.call_args.args[3] == 0.0

    @pytest.mark.usefixtures("no_moon")
    @pytest.mark.parametrize("each", [WORLD, EUROPE], ids=lambda each: each.name)
    def test_what_is_behind_shows_through_the_sea_and_through_nothing_else(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
        each: AtlasMap,
    ) -> None:
        order = MagicMock()
        order.attach_mock(drawn.Color, "Color")
        order.attach_mock(drawn.Mesh, "Mesh")
        _show(widget, each, outlines, pins)
        calls = order.mock_calls
        sea = next(
            at
            for at, made in enumerate(calls)
            if made[0] == "Mesh" and made.kwargs["mode"] == "triangle_fan"
        )
        assert calls[sea - 1] == call.Color(1.0, 1.0, 1.0, SEA_OPACITY)
        # The land, the lines, the map's picture as a whole and every mark after the sea
        # are drawn in a colour that lets nothing through.
        after = [made.args for made in calls[sea + 1 :] if made[0] == "Color"]
        assert after
        assert {colour[3] for colour in after} == {1.0}

    def test_the_sea_is_blended_into_its_own_colour(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        """Over a texture cleared to black, a sea that lets things through would be dark."""
        _show(widget, WORLD, outlines, pins)
        tile = sea_tile(32, widget_module._SEA_RGB, widget_module._SEA_DOT_RGB)
        assert drawn.ClearColor.call_args.args[:3] == tuple(value / 255 for value in tile[:3])

    def test_what_is_drawn_moves_with_the_box(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        widget.pos = (12.4, 99.6)
        origin = drawn.Translate.return_value
        assert (origin.x, origin.y) == (12, 100)

    def test_a_box_moved_before_anything_is_drawn_moves_nothing(
        self, widget: AtlasMapWidget
    ) -> None:
        widget.pos = (5, 5)
        assert widget._origin is None

    def test_everything_grows_with_the_box(
        self, drawn: SimpleNamespace, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        def pin_width(size: tuple[float, float]) -> float:
            drawn.Ellipse.reset_mock()
            built = AtlasMapWidget()
            built.size = size
            _show(built, EUROPE, outlines, pins)
            return max(each.kwargs["size"][0] for each in drawn.Ellipse.call_args_list)

        assert pin_width((1560.0, 1180.0)) == pytest.approx(2 * pin_width(BOX))


class TestTheMarks:
    @pytest.mark.usefixtures("drawn")
    def test_a_regions_map_counts_its_pins_and_has_no_dots(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        shown = _show(widget, EUROPE, outlines, pins)
        assert isinstance(shown, MapShown)
        assert shown.pins == len(pins_in(REGIONS[2], pins))
        assert shown.dots == 0
        assert 0 < shown.labels <= shown.pins
        assert shown.elapsed.endswith(("ms", "s"))

    @pytest.mark.usefixtures("drawn")
    def test_the_world_counts_its_four_pins_and_a_dot_for_every_other_place(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        shown = _show(widget, WORLD, outlines, pins)
        off_earth = pins_in(REGIONS[-1], pins)
        assert (shown.pins, shown.dots) == (4, len(pins) - 4 - len(off_earth))
        # The regions' names are drawn too, and are not counted among the pins' labels.
        assert shown.labels <= 4

    def test_a_pin_is_ink_then_red_then_a_glint_and_a_dot_is_ink_then_red(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        shown = _show(widget, WORLD, outlines, pins)
        assert drawn.Ellipse.call_count == 3 * shown.pins + 2 * shown.dots

    def test_a_label_is_an_ink_box_a_ground_within_it_and_the_text(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        shown = _show(widget, EUROPE, outlines, pins)
        # The map's texture, then three rectangles a label.
        assert drawn.Rectangle.call_count == 1 + 3 * shown.labels
        texts = [
            each.kwargs["texture"].text
            for each in drawn.Rectangle.call_args_list[1:]
            if "texture" in each.kwargs
        ]
        assert len(texts) == shown.labels
        assert set(texts) <= {pin.label for pin in pins_in(REGIONS[2], pins)}

    def test_the_world_names_all_its_regions(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        texts = {
            each.kwargs["texture"].text
            for each in drawn.Rectangle.call_args_list[2:]
            if "texture" in each.kwargs
        }
        assert {region.name for region in REGIONS} <= texts

    def test_labels_are_on_whole_pixels(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        """Text drawn between two pixels is soft."""
        _show(widget, EUROPE, outlines, pins)
        for each in drawn.Rectangle.call_args_list[2:]:
            assert all(float(value).is_integer() for value in each.kwargs["pos"])


# As the reading history names them: Peru has both, the Andes the second alone, Plain
# Awful the first alone.
LOST = "Lost in the Andes!"
PIZARRO = "The Prize of Pizarro"


def _colours(drawn: SimpleNamespace) -> list[tuple[float, ...]]:
    return [each.args for each in drawn.Color.call_args_list]


def _halves(drawn: SimpleNamespace) -> list[dict]:
    return [each.kwargs for each in drawn.Ellipse.call_args_list if "angle_start" in each.kwargs]


class TestWhatIsRead:
    def test_with_no_reading_history_every_pin_is_red_and_none_is_counted_read(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        shown = _show(widget, SOUTH_AMERICA, outlines, pins)
        assert (shown.all_read, shown.part_read) == (0, 0)
        colours = _colours(drawn)
        assert colours.count(widget_module._PIN) == shown.pins
        assert colours.count(widget_module._PIN_SHINE) == shown.pins
        assert widget_module._READ_PIN_SHINE not in colours
        assert _halves(drawn) == []
        assert drawn.Ellipse.call_count == 3 * shown.pins

    def test_a_place_all_read_is_ink_throughout_with_a_grey_glint(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        read = ReadStates(finished=frozenset({PIZARRO}))
        shown = _show(widget, SOUTH_AMERICA, outlines, pins, read)
        # The Andes are all read; Peru, with a second story, is part read.
        assert (shown.all_read, shown.part_read) == (1, 1)
        colours = _colours(drawn)
        # Every pin but the one all read has red in it.
        assert colours.count(widget_module._PIN) == shown.pins - 1
        assert colours.count(widget_module._PIN_SHINE) == shown.pins - 2
        assert colours.count(widget_module._READ_PIN_SHINE) == 2

    def test_a_place_part_read_has_its_left_half_in_ink_over_the_red(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        read = ReadStates(left_mid_way=(LOST,))
        shown = _show(widget, SOUTH_AMERICA, outlines, pins, read)
        # Peru and Plain Awful each hold the story left mid-way.
        assert (shown.all_read, shown.part_read) == (0, 2)
        halves = _halves(drawn)
        assert len(halves) == 2
        assert drawn.Ellipse.call_count == 3 * shown.pins + 2
        whole = [each.kwargs for each in drawn.Ellipse.call_args_list]
        for half in halves:
            # Kivy turns the angles clockwise from the top: these are the left half.
            assert (half["angle_start"], half["angle_end"]) == (180, 360)
            # It lies exactly over the red disc drawn before it.
            under = whole[whole.index(half) - 1]
            assert (under["pos"], under["size"]) == (half["pos"], half["size"])
        colours = _colours(drawn)
        assert colours.count(widget_module._PIN) == shown.pins
        assert colours.count(widget_module._READ_PIN_SHINE) == 2

    def test_the_worlds_dots_are_marked_as_the_pins_are(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        read = ReadStates(finished=frozenset({PIZARRO}), left_mid_way=(LOST,))
        shown = _show(widget, WORLD, outlines, pins, read)
        # The Andes all read; Peru and Plain Awful part read: all three are dots here.
        assert (shown.all_read, shown.part_read) == (1, 2)
        assert len(_halves(drawn)) == 2
        assert drawn.Ellipse.call_count == 3 * shown.pins + 2 * shown.dots + 2
        colours = _colours(drawn)
        assert colours.count(widget_module._PIN) == shown.pins + shown.dots - 1
        # A dot has no glint, read or not.
        assert widget_module._READ_PIN_SHINE not in colours

    def test_the_pin_in_focus_keeps_its_mark(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        read = ReadStates(left_mid_way=(LOST,))
        _show(widget, SOUTH_AMERICA, outlines, pins, read)
        usual = max(half["size"][0] for half in _halves(drawn))
        drawn.Ellipse.reset_mock()
        widget.set_focus(_pin_named(pins, "Peru"))
        sizes = sorted(half["size"][0] for half in _halves(drawn))
        assert sizes == pytest.approx([usual, sizes[1]])
        assert sizes[1] > usual


class TestClearing:
    def test_it_lets_the_picture_go_and_draws_nothing(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        widget.pos = (40, 300)
        _show(widget, WORLD, outlines, pins)
        assert widget._laid is not None
        assert widget._laid.picture is drawn.Fbo.return_value

        widget.clear()

        assert widget._laid is None
        assert widget._origin is None
        canvas = widget.canvas
        assert canvas is not None
        assert canvas.children == []
        assert widget.map_foot == 300
        assert widget.tap_target_regions() == {}


def _pin_named(pins: tuple[Pin, ...], label: str) -> Pin:
    return next(pin for pin in pins if pin.label == label)


def _texts_drawn(drawn: SimpleNamespace) -> list[str]:
    return [
        each.kwargs["texture"].text
        for each in drawn.Rectangle.call_args_list
        if hasattr(each.kwargs.get("texture"), "text")
    ]


@pytest.mark.usefixtures("drawn")
class TestTheFocus:
    def test_the_pin_in_focus_is_ringed_and_larger(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, EUROPE, outlines, pins)
        usual = max(each.kwargs["size"][0] for each in drawn.Ellipse.call_args_list)
        assert not any("circle" in each.kwargs for each in drawn.Line.call_args_list)

        drawn.Ellipse.reset_mock()
        widget.set_focus(_pin_named(pins, "Greece"))

        rings = [each for each in drawn.Line.call_args_list if "circle" in each.kwargs]
        assert len(rings) == 1
        ring_x, ring_y, ring_radius = rings[0].kwargs["circle"]
        largest = max(drawn.Ellipse.call_args_list, key=lambda each: each.kwargs["size"][0])
        assert largest.kwargs["size"][0] == pytest.approx(1.4 * usual)
        # The ring is about the pin, and outside it.
        assert largest.kwargs["pos"][0] + largest.kwargs["size"][0] / 2 == pytest.approx(ring_x)
        assert largest.kwargs["pos"][1] + largest.kwargs["size"][1] / 2 == pytest.approx(ring_y)
        assert ring_radius > largest.kwargs["size"][0] / 2

    def test_its_label_is_set_light_on_dark_and_the_others_dark_on_light(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        order = MagicMock()
        order.attach_mock(drawn.Color, "Color")
        order.attach_mock(drawn.Rectangle, "Rectangle")
        widget.show(EUROPE, outlines.regions, pins, _pin_named(pins, "Greece"))

        def colour_of(text: str) -> tuple[float, ...]:
            calls = order.mock_calls
            at = next(
                at
                for at, each in enumerate(calls)
                if each[0] == "Rectangle"
                and getattr(each.kwargs.get("texture"), "text", "") == text
            )
            return next(each.args for each in reversed(calls[:at]) if each[0] == "Color")

        assert colour_of("Greece") == widget_module._LABEL
        assert colour_of("Italy") == widget_module._INK

    def test_what_has_the_focus_is_drawn_last_over_all_else(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        widget.show(EUROPE, outlines.regions, pins, _pin_named(pins, "Greece"))
        texts = _texts_drawn(drawn)
        assert texts[-1] == "Greece"
        assert texts.count("Greece") == 1

    def test_moving_the_focus_draws_the_marks_again_and_keeps_the_picture(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        shown = widget.show(EUROPE, outlines.regions, pins, _pin_named(pins, "Italy"))
        drawn.Mesh.reset_mock()
        drawn.Ellipse.reset_mock()

        widget.set_focus(_pin_named(pins, "Greece"))

        drawn.Fbo.assert_called_once()
        drawn.Mesh.assert_not_called()
        assert drawn.Ellipse.call_count == 3 * shown.pins
        assert _texts_drawn(drawn)[-1] == "Greece"

    def test_a_region_in_focus_on_the_world_has_its_name_light_on_dark_and_no_ring(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        widget.show(WORLD, outlines.world, pins, REGIONS[2])
        assert _texts_drawn(drawn)[-1] == "Europe"
        assert not any("circle" in each.kwargs for each in drawn.Line.call_args_list)

    def test_no_focus_and_a_focus_that_is_not_on_this_map_show_nothing(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        before = _texts_drawn(drawn)
        drawn.Rectangle.reset_mock()
        # A dot on the world: too small to hold the focus.
        widget.set_focus(_pin_named(pins, "Greece"))
        assert _texts_drawn(drawn) == before
        assert not any("circle" in each.kwargs for each in drawn.Line.call_args_list)

    def test_a_focus_given_before_any_map_is_shown_draws_nothing(
        self, widget: AtlasMapWidget, drawn: SimpleNamespace, pins: tuple[Pin, ...]
    ) -> None:
        widget.set_focus(pins[0])
        drawn.Rectangle.assert_not_called()

    def test_a_label_left_off_the_map_shows_while_its_pin_has_the_focus(
        self, drawn: SimpleNamespace, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        small = AtlasMapWidget()
        small.size = (300.0, 230.0)
        north_america = ATLAS_MAPS[1]
        shown = small.show(north_america, outlines.regions, pins)
        assert shown.labels < shown.pins
        laid = small._laid
        assert laid is not None
        left_off = next(
            mark
            for mark, box in zip(laid.marks, laid.boxes, strict=True)
            if box is None and mark.pin is not None
        )
        assert left_off.label not in _texts_drawn(drawn)

        drawn.Rectangle.reset_mock()
        small.set_focus(left_off.pin)
        assert _texts_drawn(drawn)[-1] == left_off.label

        drawn.Rectangle.reset_mock()
        small.set_focus(None)
        assert left_off.label not in _texts_drawn(drawn)


@pytest.mark.usefixtures("drawn")
class TestWhereTheMapEnds:
    def test_what_is_under_the_map_starts_a_margin_below_it(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        widget.pos = (40, 300)
        assert widget.map_foot == 300  # the box's own foot, until a map is drawn
        _show(widget, EUROPE, outlines, pins)
        view = map_view(EUROPE, BOX[0] - 2 * MARGIN, BOX[1] - 2 * MARGIN)
        assert widget.map_foot == 300 + round(BOX[1] - MARGIN - view.height) - MARGIN

    def test_the_worlds_wide_map_ends_higher_than_a_regions(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        _show(widget, EUROPE, outlines, pins)
        under_a_region = widget.map_foot
        _show(widget, WORLD, outlines, pins)
        assert widget.map_foot > under_a_region + 100

    def test_it_moves_with_the_box(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        foot = widget.map_foot
        widget.y = 250
        assert widget.map_foot == foot + 250


@pytest.mark.usefixtures("drawn")
class TestHowLargeThePinsAndLabelsAre:
    """Sized for the box's width, or for the map's where the map does not fill its box."""

    def test_a_map_as_wide_as_its_box_has_them_at_the_size_for_the_box(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        assert widget._laid is not None
        assert widget._laid.size[0] == pytest.approx(BOX[0] - 2 * MARGIN)
        assert widget._laid.unit == pytest.approx(1.0)

    def test_a_map_narrower_than_a_box_it_does_not_fill_has_them_smaller_as_the_map_is(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        """As a wide region's is across the spread: at the box's size they crowd."""
        _show(widget, EUROPE, outlines, pins)
        assert widget._laid is not None
        width = widget._laid.size[0]
        assert width < BOX[0] - 2 * MARGIN - 1
        assert widget._laid.unit == pytest.approx((width + 2 * MARGIN) / BOX[0])

    def test_in_a_box_the_map_is_to_fill_they_are_at_the_size_for_the_box_always(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        widget.fills_its_box = True
        _show(widget, EUROPE, outlines, pins)
        assert widget._laid is not None
        assert widget._laid.size[0] < BOX[0] - 2 * MARGIN - 1
        assert widget._laid.unit == pytest.approx(1.0)


class TestABoxThatIsAPageOfTheMapsOwn:
    """The half of one page, or the left page of the spread: the map in the middle of it."""

    PAGE = (780.0, 1180.0)

    @pytest.fixture
    def page(self) -> AtlasMapWidget:
        built = AtlasMapWidget()
        built.size = self.PAGE
        built.fills_its_box = True
        return built

    def test_a_box_is_not_one_unless_it_is_said_to_be(self, widget: AtlasMapWidget) -> None:
        assert widget.fills_its_box is False

    @pytest.mark.parametrize("each", [WORLD, EUROPE, SOUTH_AMERICA], ids=lambda each: each.name)
    def test_the_map_is_in_the_middle_of_the_page_both_ways(
        self,
        page: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
        each: AtlasMap,
    ) -> None:
        shown = _show(page, each, outlines, pins)
        width, height = self.PAGE
        view = map_view(each, width - 2 * MARGIN, height - 2 * MARGIN)
        assert (shown.width, shown.height) == (round(view.width), round(view.height))
        _, map_corner = drawn.Translate.call_args_list
        assert map_corner == call(
            round((width - view.width) / 2), round((height - view.height) / 2)
        )

    def test_nothing_of_the_maps_own_is_drawn_behind_it_there_either(
        self,
        page: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(page, WORLD, outlines, pins)
        assert all("texture" in each.kwargs for each in drawn.Rectangle.call_args_list[:1])
        assert drawn.Rectangle.call_args_list[0].kwargs["texture"] is (
            drawn.Fbo.return_value.texture
        )

    def test_nothing_is_under_the_map_so_its_foot_is_the_pages(
        self, page: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        page.pos = (40, 300)
        for each in (WORLD, EUROPE):
            _show(page, each, outlines, pins)
            assert page.map_foot == 300
        page.y = 250
        assert page.map_foot == 250

    def test_a_tall_region_has_the_height_of_the_page_to_grow_into(
        self,
        widget: AtlasMapWidget,
        page: AtlasMapWidget,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        under_the_bar = _show(widget, SOUTH_AMERICA, outlines, pins)
        on_its_page = _show(page, SOUTH_AMERICA, outlines, pins)
        assert on_its_page.height > under_the_bar.height
        assert on_its_page.width > under_the_bar.width

    def test_a_tap_lands_on_a_pin_where_the_pin_now_is(
        self, page: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        page.pos = (40, 300)
        _show(page, EUROPE, outlines, pins)
        pressed = MagicMock()
        page.on_mark_pressed = pressed
        laid = page._laid
        assert laid is not None
        mark = next(mark for mark in laid.marks if mark.label == "Greece")
        assert page.on_touch_down(_touch(40 + laid.left + mark.x, 300 + laid.bottom + mark.y))
        pressed.assert_called_once_with(_pin_named(pins, "Greece"))

    def test_a_page_made_one_draws_its_map_in_the_middle_at_the_next_showing(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        at_the_top = drawn.Translate.call_args_list[-1]
        widget.fills_its_box = True
        # Nothing is drawn again until the map is shown again: whoever sets it does that.
        assert drawn.Translate.call_args_list[-1] == at_the_top
        _show(widget, WORLD, outlines, pins)
        in_the_middle = drawn.Translate.call_args_list[-1]
        assert in_the_middle.args[0] == at_the_top.args[0]
        assert in_the_middle.args[1] < at_the_top.args[1]


def _touch(x: float, y: float, *, wheel: bool = False) -> MotionEvent:
    return cast("MotionEvent", SimpleNamespace(x=x, y=y, pos=(x, y), is_mouse_scrolling=wheel))


@pytest.mark.usefixtures("drawn")
class TestTaps:
    @pytest.fixture
    def tapped(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> MagicMock:
        """Show Europe in a box away from the window's corner; return who hears its taps."""
        widget.pos = (40, 300)
        _show(widget, EUROPE, outlines, pins)
        widget.on_mark_pressed = MagicMock()
        return widget.on_mark_pressed

    def _spot(self, widget: AtlasMapWidget, label: str) -> tuple[float, float]:
        """Return where a mark is in the window."""
        laid = widget._laid
        assert laid is not None
        mark = next(mark for mark in laid.marks if mark.label == label)
        return (widget.x + laid.left + mark.x, widget.y + laid.bottom + mark.y)

    def _label(self, widget: AtlasMapWidget, label: str) -> tuple[float, float]:
        """Return the middle of a mark's label in the window."""
        laid = widget._laid
        assert laid is not None
        box = next(
            box for mark, box in zip(laid.marks, laid.boxes, strict=True) if mark.label == label
        )
        assert box is not None
        return (
            widget.x + laid.left + box[0] + box[2] / 2,
            widget.y + laid.bottom + box[1] + box[3] / 2,
        )

    def test_a_tap_on_a_pin_is_handed_on_with_the_pin(
        self, widget: AtlasMapWidget, tapped: MagicMock, pins: tuple[Pin, ...]
    ) -> None:
        assert widget.on_touch_down(_touch(*self._spot(widget, "Greece"))) is True
        tapped.assert_called_once_with(_pin_named(pins, "Greece"))

    def test_a_tap_on_a_label_is_handed_on_with_its_pin(
        self, widget: AtlasMapWidget, tapped: MagicMock, pins: tuple[Pin, ...]
    ) -> None:
        assert widget.on_touch_down(_touch(*self._label(widget, "Norway"))) is True
        tapped.assert_called_once_with(_pin_named(pins, "Norway"))

    def test_a_tap_on_a_regions_name_is_handed_on_with_the_region(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        widget.on_mark_pressed = MagicMock()
        assert widget.on_touch_down(_touch(*self._label(widget, "Asia"))) is True
        widget.on_mark_pressed.assert_called_once_with(REGIONS[4])

    def _in_the_window(
        self, widget: AtlasMapWidget, longitude: float, latitude: float
    ) -> tuple[float, float]:
        """Return where a position on the map now shown is in the window."""
        laid = widget._laid
        assert laid is not None
        x, y = laid.view.spot(longitude, latitude)
        return (widget.x + laid.left + x, widget.y + laid.bottom + y)

    def test_a_tap_anywhere_within_a_region_of_the_world_is_handed_on_with_the_region(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        widget.pos = (40, 300)
        _show(widget, WORLD, outlines, pins)
        widget.on_mark_pressed = MagicMock()
        brazil, siberia, north_of_hawaii = (-55.0, -10.0), (90.0, 55.0), (-155.0, 32.0)
        for place, region in (
            (brazil, REGIONS[1]),
            (siberia, REGIONS[4]),
            (north_of_hawaii, REGIONS[0]),
        ):
            assert widget.on_touch_down(_touch(*self._in_the_window(widget, *place))) is True
            widget.on_mark_pressed.assert_called_with(region)
        assert widget.on_mark_pressed.call_count == 1 + 1 + 1

    def test_a_tap_on_a_dot_is_one_within_its_region(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        widget.on_mark_pressed = MagicMock()
        laid = widget._laid
        assert laid is not None
        dot = next(mark for mark in laid.marks if mark.kind is MarkKind.DOT)
        assert dot.pin is not None
        on_the_dot = (widget.x + laid.left + dot.x, widget.y + laid.bottom + dot.y)
        assert widget.on_touch_down(_touch(*on_the_dot)) is True
        (region,) = widget.on_mark_pressed.call_args.args
        assert region in REGIONS
        assert region.holds(dot.pin)

    def test_a_pin_or_a_name_within_a_region_still_takes_its_own_tap(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        """Africa's name is drawn within Africa; a pin of the world may stand in a region."""
        _show(widget, WORLD, outlines, pins)
        widget.on_mark_pressed = MagicMock()
        assert widget.on_touch_down(_touch(*self._label(widget, "Africa"))) is True
        widget.on_mark_pressed.assert_called_once_with(REGIONS[3])
        assert widget.on_touch_down(_touch(*self._spot(widget, "Atlantis"))) is True
        widget.on_mark_pressed.assert_called_with(_pin_named(pins, "Atlantis"))

    def test_a_tap_on_sea_in_no_region_or_off_the_map_is_taken_by_nothing(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        widget.on_mark_pressed = MagicMock()
        laid = widget._laid
        assert laid is not None
        south_atlantic = self._in_the_window(widget, -15.0, -50.0)
        assert widget.on_touch_down(_touch(*south_atlantic)) is False
        # The corner of the map's box, outside the globe's curved side.
        assert (
            widget.on_touch_down(_touch(widget.x + laid.left + 2, widget.y + laid.bottom + 2))
            is False
        )
        widget.on_mark_pressed.assert_not_called()

    def test_in_a_regions_own_map_a_tap_on_open_sea_is_taken_by_nothing(
        self, widget: AtlasMapWidget, tapped: MagicMock
    ) -> None:
        north_sea = self._in_the_window(widget, 3.0, 56.0)
        assert widget.on_touch_down(_touch(*north_sea)) is False
        tapped.assert_not_called()

    def test_a_turn_of_the_mouse_wheel_over_a_pin_is_no_tap(
        self, widget: AtlasMapWidget, tapped: MagicMock
    ) -> None:
        """Kivy sends the wheel as a touch: scrolling over the map would move the focus."""
        assert widget.on_touch_down(_touch(*self._spot(widget, "Greece"), wheel=True)) is False
        tapped.assert_not_called()

    def test_a_tap_outside_the_box_is_not_looked_at(
        self, widget: AtlasMapWidget, tapped: MagicMock
    ) -> None:
        x, y = self._spot(widget, "Greece")
        assert widget.on_touch_down(_touch(x, y - 1000)) is False
        tapped.assert_not_called()

    def test_with_nobody_asking_a_tap_does_nothing(
        self, widget: AtlasMapWidget, tapped: MagicMock
    ) -> None:
        spot = self._spot(widget, "Greece")
        widget.on_mark_pressed = None
        assert widget.on_touch_down(_touch(*spot)) is False
        tapped.assert_not_called()

    def test_before_a_map_is_shown_a_tap_does_nothing(self) -> None:
        bare = AtlasMapWidget()
        bare.on_mark_pressed = MagicMock()
        assert bare.on_touch_down(_touch(10, 10)) is False
        bare.on_mark_pressed.assert_not_called()


@pytest.mark.usefixtures("drawn")
class TestTapTargets:
    def test_a_regions_map_names_each_pin_where_it_stands_in_the_window(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        widget.pos = (40, 300)
        _show(widget, EUROPE, outlines, pins)
        regions = widget.tap_target_regions()
        assert set(regions) == {pin.label for pin in pins_in(REGIONS[2], pins)}
        laid = widget._laid
        assert laid is not None
        greece = next(mark for mark in laid.marks if mark.label == "Greece")
        x, y, width, height = regions["Greece"]
        assert (x + width / 2, y + height / 2) == pytest.approx(
            (40 + laid.left + greece.x, 300 + laid.bottom + greece.y)
        )
        assert width == height == pytest.approx(2 * laid.room.pin_radius)

    def test_the_world_names_its_regions_by_their_labels_and_within_and_its_four_pins(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        regions = widget.tap_target_regions()
        assert set(regions) == {region.name for region in REGIONS} | {
            within(region) for region in REGIONS
        } | {"Antarctica", "Arctic Ocean", "Atlantis", "Indian Ocean"}
        laid = widget._laid
        assert laid is not None
        at = next(at for at, mark in enumerate(laid.marks) if mark.label == "Asia")
        box = laid.boxes[at]
        assert box is not None
        assert regions["Asia"] == pytest.approx(
            (laid.left + box[0], laid.bottom + box[1], box[2], box[3])
        )

    def test_a_tap_on_the_middle_of_each_target_reaches_what_it_names(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        """What a GUI test is told to tap is what the map takes the tap for."""
        for each in (WORLD, EUROPE):
            _show(widget, each, outlines, pins)
            widget.on_mark_pressed = MagicMock()
            for name, (x, y, width, height) in widget.tap_target_regions().items():
                widget.on_mark_pressed.reset_mock()
                assert widget.on_touch_down(_touch(x + width / 2, y + height / 2)) is True
                (thing,), _ = widget.on_mark_pressed.call_args
                names = (thing.label,) if isinstance(thing, Pin) else (thing.name, within(thing))
                assert name in names

    def test_a_spot_within_a_region_is_on_a_dot_of_its_own_clear_of_every_name_and_pin(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        widget.pos = (40, 300)
        _show(widget, WORLD, outlines, pins)
        regions = widget.tap_target_regions()
        laid = widget._laid
        assert laid is not None
        dots = [mark for mark in laid.marks if mark.kind is MarkKind.DOT]
        for region in REGIONS[:-1]:
            x, y, width, height = regions[within(region)]
            assert width == height == pytest.approx(2 * laid.room.dot_radius)
            middle = (x + width / 2 - 40 - laid.left, y + height / 2 - 300 - laid.bottom)
            (dot,) = [mark for mark in dots if (mark.x, mark.y) == pytest.approx(middle)]
            assert dot.pin is not None
            assert region.holds(dot.pin)
            # Not where the region's name is drawn: that is the other way in.
            name_x, name_y, name_width, name_height = regions[region.name]
            assert not (
                name_x <= x + width / 2 <= name_x + name_width
                and name_y <= y + height / 2 <= name_y + name_height
            )

    def test_the_region_off_the_earth_is_tapped_on_its_moon(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        widget.pos = (40, 300)
        _show(widget, WORLD, outlines, pins)
        x, y, width, height = widget.tap_target_regions()["within Off Earth"]
        laid = widget._laid
        assert laid is not None
        across, up, radius = corner_moon(laid.view)
        assert width == height == pytest.approx(2 * radius)
        assert (x + radius, y + radius) == pytest.approx(
            (40 + laid.left + across, 300 + laid.bottom + up)
        )

    def test_a_region_whose_name_had_no_room_is_tapped_within_it_only(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        laid = widget._laid
        assert laid is not None
        widget._laid = replace(laid, boxes=[None] * len(laid.boxes))
        regions = widget.tap_target_regions()
        assert not {region.name for region in REGIONS} & set(regions)
        assert {within(region) for region in REGIONS} <= set(regions)

    def test_a_dot_a_name_is_drawn_over_or_a_pin_is_near_is_no_spot_within(
        self, widget: AtlasMapWidget, outlines: AtlasOutlines, pins: tuple[Pin, ...]
    ) -> None:
        """With every dot counted as under a name, no region has a spot within it."""
        _show(widget, WORLD, outlines, pins)
        with patch.object(widget_module, "mark_at", return_value=0):
            regions = widget.tap_target_regions()
        # But for the one off the Earth, which is tapped on its moon.
        assert [name for name in regions if name.startswith("within ")] == ["within Off Earth"]
        # And with every dot counted as in no region, the same.
        with patch.object(widget_module, "region_at", return_value=None):
            regions = widget.tap_target_regions()
        # But for the one off the Earth, which is tapped on its moon.
        assert [name for name in regions if name.startswith("within ")] == ["within Off Earth"]


class TestTheSeaTile:
    def test_it_is_a_repeating_texture_filled_with_the_dotted_tile(self) -> None:
        with patch.object(widget_module, "Texture") as texture_class:
            tile = widget_module._sea_tile_texture()
        texture_class.create.assert_called_once_with(size=(32, 64), colorfmt="rgba")
        assert tile is texture_class.create.return_value
        assert tile.wrap == "repeat"
        (pixels,), kwargs = tile.blit_buffer.call_args
        assert len(pixels) == 32 * 64 * 4
        assert kwargs == {"colorfmt": "rgba", "bufferfmt": "ubyte"}

    def test_it_is_filled_again_when_the_graphics_context_is_rebuilt(self) -> None:
        with patch.object(widget_module, "Texture"):
            tile = widget_module._sea_tile_texture()
        (refill,) = tile.add_reload_observer.call_args.args
        rebuilt = MagicMock()
        refill(rebuilt)
        assert rebuilt.blit_buffer.call_args == tile.blit_buffer.call_args


class TestLabelText:
    def test_a_dot_has_no_text(self) -> None:
        with patch.object(widget_module, "CoreLabel") as label_class:
            assert widget_module._label_texture(Mark(MarkKind.DOT, 0, 0), 1.0) is None
        label_class.assert_not_called()

    def test_a_pins_name_is_set_bold_at_a_size_that_grows_with_the_map(
        self, pins: tuple[Pin, ...]
    ) -> None:
        mark = Mark(MarkKind.PIN, 0, 0, pin=pins[0])
        with patch.object(widget_module, "CoreLabel") as label_class:
            texture = widget_module._label_texture(mark, 2.0)
        label_class.assert_called_once_with(
            text=pins[0].label, font_name=widget_module._FONT_NAME, font_size=25.0, bold=True
        )
        label_class.return_value.refresh.assert_called_once_with()
        assert texture is label_class.return_value.texture

    def test_a_regions_name_is_set_larger(self) -> None:
        mark = Mark(MarkKind.REGION, 0, 0, region=REGIONS[0])
        with patch.object(widget_module, "CoreLabel") as label_class:
            widget_module._label_texture(mark, 2.0)
        assert label_class.call_args.kwargs["font_size"] == 29.0
        assert label_class.call_args.kwargs["text"] == REGIONS[0].name

    def test_type_never_shrinks_past_reading(self, pins: tuple[Pin, ...]) -> None:
        mark = Mark(MarkKind.PIN, 0, 0, pin=pins[0])
        with patch.object(widget_module, "CoreLabel") as label_class:
            widget_module._label_texture(mark, 0.1)
        assert label_class.call_args.kwargs["font_size"] == 9.0

    def test_a_labels_box_is_its_text_and_a_little_about_it(self) -> None:
        text = SimpleNamespace(width=60, height=14)
        assert widget_module._box_size(text, 1.0) == (68.0, 17.0)
        assert widget_module._box_size(text, 2.0) == (76.0, 20.0)
        assert widget_module._box_size(None, 1.0) == (0.0, 0.0)
