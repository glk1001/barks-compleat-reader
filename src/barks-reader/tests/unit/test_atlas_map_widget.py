"""Tests for the atlas's map widget: what it hands Kivy to draw, and where.

Kivy's drawing instructions are patched out, so no window or graphics context is
needed: each test reads what the widget asked for. What the maps look like is checked
on the real app, by the GUI tests and by eye.
"""
# ruff: noqa: SLF001, PLR2004

from __future__ import annotations

import math
from contextlib import ExitStack
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, call, patch

import pytest
from barks_reader.core.atlas import REGIONS, Pin, build_pins, pins_in
from barks_reader.core.atlas_map import ATLAS_MAPS, AtlasMap, Mark, MarkKind, map_view
from barks_reader.core.atlas_outlines import load_outlines
from barks_reader.ui import atlas_map_widget as widget_module
from barks_reader.ui.atlas_map_widget import AtlasMapWidget, MapShown

if TYPE_CHECKING:
    from collections.abc import Iterator

    from barks_reader.core.atlas_outlines import AtlasOutlines

WORLD = ATLAS_MAPS[0]
EUROPE = ATLAS_MAPS[3]
BOX = (780.0, 590.0)
MARGIN = 10.0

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
    widget: AtlasMapWidget, atlas_map: AtlasMap, outlines: AtlasOutlines, pins: tuple[Pin, ...]
) -> MapShown:
    which = outlines.world if atlas_map is WORLD else outlines.regions
    return widget.show(atlas_map, which, pins)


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

    def test_paper_runs_the_width_of_the_box_behind_the_map_and_no_lower(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        view = map_view(WORLD, BOX[0] - 2 * MARGIN, BOX[1] - 2 * MARGIN)
        paper = drawn.Rectangle.call_args_list[0].kwargs
        bottom = round(BOX[1] - MARGIN - view.height)
        assert paper["pos"] == (0, bottom - MARGIN)
        assert paper["size"] == (BOX[0], view.height + 2 * MARGIN)
        assert paper["pos"][1] > 100  # the world's map leaves the foot of the box alone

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
        assert (shown.pins, shown.dots) == (4, len(pins) - 4)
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
        # Paper, the map's texture, then three rectangles a label.
        assert drawn.Rectangle.call_count == 2 + 3 * shown.labels
        texts = [
            each.kwargs["texture"].text
            for each in drawn.Rectangle.call_args_list[2:]
            if "texture" in each.kwargs
        ]
        assert len(texts) == shown.labels
        assert set(texts) <= {pin.label for pin in pins_in(REGIONS[2], pins)}

    def test_the_world_names_all_six_regions(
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


class TestClearing:
    def test_it_lets_the_picture_go_and_draws_nothing(
        self,
        widget: AtlasMapWidget,
        drawn: SimpleNamespace,
        outlines: AtlasOutlines,
        pins: tuple[Pin, ...],
    ) -> None:
        _show(widget, WORLD, outlines, pins)
        assert widget._picture is drawn.Fbo.return_value

        widget.clear()

        assert widget._picture is None
        assert widget._origin is None
        canvas = widget.canvas
        assert canvas is not None
        assert canvas.children == []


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
