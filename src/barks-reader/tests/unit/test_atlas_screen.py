"""Tests for the atlas screen widget: its frame, its maps, its keys, taps and log lines.

Kivy internals are patched out (the base screen's ``__init__`` injects a fake
``ids`` dict) so no ``.kv`` needs loading and no window is created. The map and the
place panel are mocks; the pins and the cursor that moves over them are the real ones.
"""
# ruff: noqa: SLF001

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, call, patch

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.fanta_comics_info import get_fanta_info
from barks_reader.core.atlas import REGIONS, Pin, build_pins, pins_in, pins_in_no_region
from barks_reader.core.atlas_map import ATLAS_MAPS
from barks_reader.core.atlas_place import place_shown
from barks_reader.core.atlas_read import NOTHING_READ
from barks_reader.core.atlas_wallpaper import wallpaper_titles
from barks_reader.core.image_selector import ImageInfo
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_ESCAPE,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_TAB,
    KEY_UP,
)
from barks_reader.core.main_layout import SPREAD_WIDTH_IN_PAGES
from barks_reader.core.read_state import ReadStates
from barks_reader.core.reader_consts_and_types import ATLAS_NODE_TEXT
from barks_reader.core.reader_palette import SCRIM_TOP_VIEW
from barks_reader.ui import atlas_screen as atlas_screen_module
from barks_reader.ui.atlas_map_widget import MapShown
from barks_reader.ui.atlas_screen import AtlasScreen, get_atlas_screen
from barks_reader.ui.reader_screens import ReaderScreen
from kivy.lang.parser import Parser

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from barks_reader.core.atlas import Region
    from kivy.lang.parser import ParserRule

_KV_FILE = Path(atlas_screen_module.__file__).with_suffix(".kv")

_OUTLINES = MagicMock(name="outlines")
_SHOWN = MapShown(
    width=762, height=371, pins=4, dots=88, labels=3, all_read=7, part_read=2, elapsed="53ms"
)

PINS = build_pins()
WORLD = ATLAS_MAPS[0]
NORTH_AMERICA, EUROPE = REGIONS[0], REGIONS[2]
EUROPE_MAP = ATLAS_MAPS[3]


def _pin(label: str) -> Pin:
    return next(pin for pin in PINS if pin.label == label)


# Europe opens on the pin with the most stories.
ITALY = _pin("Italy")
GREECE = _pin("Greece")


@pytest.fixture
def screen() -> Iterator[AtlasScreen]:
    with (
        patch.object(ReaderScreen, "__init__", autospec=True) as mock_screen_init,
        patch.object(AtlasScreen, "_setup_action_bar_nav") as setup_nav,
        # A wallpaper's loader starts a thread for each picture: a mock stands in for
        # each of the two.
        patch.object(atlas_screen_module, "PanelTextureLoader", side_effect=MagicMock),
    ):

        def side_effect(instance: AtlasScreen, **_kwargs: object) -> None:
            map_widget = MagicMock(name="atlas_map")
            map_widget.show.return_value = _SHOWN
            instance.ids = {
                "close_button": MagicMock(),
                "back_button": MagicMock(),
                "atlas_action_bar": MagicMock(),
                "atlas_map": map_widget,
                "atlas_place": MagicMock(name="atlas_place"),
            }

        mock_screen_init.side_effect = side_effect
        built = AtlasScreen(
            font_manager=MagicMock(),
            image_selector=MagicMock(name="image_selector"),
            read_states=MagicMock(name="read_states", return_value=NOTHING_READ),
            on_close_screen=MagicMock(),
            on_open_story=MagicMock(),
        )
        # Close alone: the keys never reach Back, which Escape does the work of.
        setup_nav.assert_called_once_with([built.ids["close_button"]])
        built._menu_mode = False
        yield built


def _open(screen: AtlasScreen) -> MagicMock:
    with (
        patch.object(atlas_screen_module, "get_action_bar_title", return_value="t") as title,
        patch.object(atlas_screen_module, "Window"),
        patch.object(atlas_screen_module, "load_outlines", return_value=_OUTLINES),
        patch.object(atlas_screen_module, "build_pins", return_value=PINS),
    ):
        screen.open()
    return title


def _close(screen: AtlasScreen) -> None:
    with patch.object(atlas_screen_module, "Window"):
        screen.close()


def _press(screen: AtlasScreen, *keys: int) -> None:
    with patch.object(atlas_screen_module, "Window"):
        for key in keys:
            assert screen._handle_reading_key(key)


def _into_europe(screen: AtlasScreen) -> None:
    """Open the atlas and tap Europe's name: the focus is then on Italy."""
    _open(screen)
    screen._on_mark_pressed(EUROPE)


def _maps_shown(screen: AtlasScreen) -> list[str]:
    return [each.args[0].name for each in screen.ids["atlas_map"].show.call_args_list]


def _focus_shown(screen: AtlasScreen) -> Region | Pin | None:
    """Return what the map was last told has the focus."""
    return screen.ids["atlas_map"].set_focus.call_args.args[0]


def _place_named(screen: AtlasScreen) -> str:
    """Return the name of the place the panel was last told to show."""
    return screen.ids["atlas_place"].show.call_args.args[0].name


def _kv_rule(rule_id: str) -> ParserRule:
    """Return the rule of the atlas's kv file with the given id."""

    def find(rule: ParserRule) -> ParserRule | None:
        if rule.id == rule_id:
            return rule
        return next(filter(None, map(find, rule.children)), None)

    parser = Parser(content=_KV_FILE.read_text(encoding="utf-8"), filename=str(_KV_FILE))
    return next(filter(None, (find(rule) for _, rule in parser.rules)))


def _kv_values(rule_id: str) -> dict[str, str]:
    return {each.name: each.value for each in _kv_rule(rule_id).properties.values()}


class TestTheBar:
    def test_its_title_is_the_tree_nodes_name(self, screen: AtlasScreen) -> None:
        title = _open(screen)
        title.assert_called_once_with(screen._font_manager, ATLAS_NODE_TEXT, "")
        assert screen.action_bar_title == "t"

    def test_in_a_region_the_title_has_the_regions_name_under_it(self, screen: AtlasScreen) -> None:
        _open(screen)
        with patch.object(atlas_screen_module, "get_action_bar_title", return_value="e") as title:
            screen._on_mark_pressed(EUROPE)
            title.assert_called_once_with(screen._font_manager, ATLAS_NODE_TEXT, "Europe")
            assert screen.action_bar_title == "e"
            screen.go_back()
            assert title.call_args == call(screen._font_manager, ATLAS_NODE_TEXT, "")

    def test_the_bar_is_as_wide_as_the_pages_under_it(self) -> None:
        """One page's width, and on the spread the pair's."""
        assert _kv_values("atlas_action_bar")["width"] == "atlas_page.width"

    def test_the_bar_takes_the_window_drag(self, screen: AtlasScreen) -> None:
        assert screen.drag_region is screen.ids["atlas_action_bar"].drag_region

    @pytest.mark.parametrize("button", ["close_button", "back_button"])
    def test_a_bar_button_acts_on_release_as_the_readers_do(self, button: str) -> None:
        """So the screen does not change under a held press, which can slide off to cancel."""
        assert {handler.name for handler in _kv_rule(button).handlers} == {"on_release"}

    def test_back_is_greyed_while_there_is_nothing_to_go_back_out_of(self) -> None:
        """Greyed, not disabled: Kivy's disabled state drops an icon button's icon."""
        values = _kv_values("back_button")
        assert "root.can_go_back" in values["opacity"]
        assert "root.GREYED_BUTTON_OPACITY" in values["opacity"]
        assert "disabled" not in values
        assert 0 < AtlasScreen.GREYED_BUTTON_OPACITY < 1

    def test_the_kv_file_names_the_widgets_the_screen_reads(self) -> None:
        for rule_id in (
            "atlas_page",
            "atlas_action_bar",
            "close_button",
            "back_button",
            "atlas_map",
            "atlas_wallpaper",
            "atlas_place",
        ):
            assert _kv_rule(rule_id).id == rule_id

    def test_the_maps_box_is_sized_by_the_page_and_not_by_the_layout(self) -> None:
        """So its size is known as soon as the screen's is, before a frame has passed."""
        sized = _kv_values("atlas_map")
        assert sized["size_hint"] == "None, None"
        assert sized["width"].startswith("root.page_width * ")
        assert "root.MAP_SHARE" in sized["height"]
        assert 0 < AtlasScreen.MAP_SHARE < 1

    def test_the_place_starts_at_the_foot_of_the_maps_paper(self) -> None:
        """Half way down one page; on the spread, wherever the world's map ends."""
        sized = _kv_values("atlas_place")
        assert sized["size_hint"] == "None, None"
        assert "atlas_map.map_foot" in sized["height"]
        assert sized["y"] == "atlas_page.y"


def _kv_number(rule_id: str, name: str, **names: object) -> float:
    """Work out one of the kv file's own sums, with the names it reads given values."""
    return eval(_kv_values(rule_id)[name], {"min": min, "max": max}, names)  # noqa: S307


def _screen_values() -> dict[str, str]:
    """Return what the kv file sets each name to, as it is written there."""
    return {
        each.name: each.value
        for _, rule in Parser(content=_KV_FILE.read_text(encoding="utf-8")).rules
        for each in rule.properties.values()
    }


def _root(layout: str, width: float, height: float, bar: float, *, wide: bool) -> SimpleNamespace:
    """Stand in for the screen in the kv file's sums: what it works out of its own, done.

    With `wide`, the map shown is a wide one: the world's, or a wide region's.
    """
    root = SimpleNamespace(
        layout_mode=layout,
        map_lies_across=wide,
        width=width,
        height=height,
        ASPECT_RATIO=AtlasScreen.ASPECT_RATIO,
        MAP_SHARE=AtlasScreen.MAP_SHARE,
        WORLD_SHARE_OF_THE_SPREAD=AtlasScreen.WORLD_SHARE_OF_THE_SPREAD,
        MAP_SHARE_BESIDE_THE_STORIES=AtlasScreen.MAP_SHARE_BESIDE_THE_STORIES,
        SPREAD_WIDTH_IN_PAGES=SPREAD_WIDTH_IN_PAGES,
    )
    values = _screen_values()
    names = {"self": root, "atlas_action_bar": SimpleNamespace(height=bar), "min": min}
    root.pages_across = eval(values["pages_across"], names)  # noqa: S307
    root.page_width = eval(values["page_width"], names)  # noqa: S307
    root.stories_beside = eval(values["stories_beside"], names)  # noqa: S307
    return root


class TestThePages:
    """The kv file's sums, worked out as Kivy would: one page, or the spread's two.

    On a map that is not a wide one, as Europe's is not, unless a test says a wide one,
    as the world's is and North America's: only the spread tells them apart.
    """

    BAR = 44.0
    PAGE = (900.0, 900.0 * AtlasScreen.ASPECT_RATIO)
    # Where the map widget says its paper ends when the paper does not fill its box:
    # up from the window's foot.
    PAPER_FOOT = 300.0
    # Of the height under the bar, where the place is under the map: a quarter at
    # least is the place's.
    MOST_A_MAP_MAY_TAKE = 0.75

    def _boxes(
        self, layout: str, width: float, height: float, *, wide: bool = False
    ) -> SimpleNamespace:
        root = _root(layout, width, height, self.BAR, wide=wide)
        bar = SimpleNamespace(height=self.BAR)
        page = SimpleNamespace(x=0.0, y=0.0)
        page.width = _kv_number("atlas_page", "width", root=root)
        page.height = _kv_number("atlas_page", "height", root=root, atlas_action_bar=bar)
        page.top = page.y + page.height
        the_map = SimpleNamespace()
        names = {"root": root, "atlas_page": page, "atlas_action_bar": bar, "self": the_map}
        the_map.fills_its_box = _kv_number("atlas_map", "fills_its_box", **names)
        the_map.width = _kv_number("atlas_map", "width", **names)
        the_map.height = _kv_number("atlas_map", "height", **names)
        the_map.x = _kv_number("atlas_map", "x", **names)
        the_map.y = _kv_number("atlas_map", "y", **names)
        # As the map widget has it: paper that fills the box ends at the box's foot.
        the_map.map_foot = the_map.y if the_map.fills_its_box else self.PAPER_FOOT
        names |= {"atlas_map": the_map}
        place = SimpleNamespace(
            **{
                name: _kv_number("atlas_place", name, **names)
                for name in ("width", "height", "x", "y")
            }
        )
        return SimpleNamespace(root=root, page=page, map=the_map, place=place)

    @pytest.mark.parametrize(
        ("layout", "wide", "all_its_own"),
        [
            ("single", True, True),
            ("single", False, True),
            ("spread", True, False),
            ("spread", False, True),
        ],
    )
    def test_the_maps_box_is_all_its_own_but_for_a_wide_map_across_the_spread(
        self, layout: str, wide: bool, all_its_own: bool
    ) -> None:
        width, height = self.PAGE
        boxes = self._boxes(layout, 2 * width, height + self.BAR, wide=wide)
        assert boxes.map.fills_its_box is all_its_own

    @pytest.mark.parametrize(
        ("layout", "wide", "beside"),
        [
            ("single", True, False),
            ("single", False, False),
            ("spread", True, False),
            ("spread", False, True),
        ],
    )
    def test_the_stories_are_beside_a_map_that_is_not_wide_on_the_spread_only(
        self, layout: str, wide: bool, beside: bool
    ) -> None:
        width, height = self.PAGE
        assert _root(layout, width, height, self.BAR, wide=wide).stories_beside is beside
        assert AtlasScreen.stories_beside.defaultvalue is False

    def test_the_kv_file_reads_which_map_is_shown_from_a_property_it_can_watch(self) -> None:
        """Kivy takes a name that starts "on_" for an event: a rule reading it never runs again."""
        assert "self.map_lies_across" in _screen_values()["stories_beside"]
        assert "root.stories_beside" in _kv_values("atlas_map")["fills_its_box"]
        assert AtlasScreen.map_lies_across.defaultvalue is True

    @pytest.mark.parametrize("wide", [True, False])
    def test_on_one_page_a_wide_map_is_laid_out_as_any_other_is(self, wide: bool) -> None:
        """Its half ends half way down whichever it is, as the tree does on the main screen."""
        width, height = self.PAGE
        boxes = self._boxes("single", width, height + self.BAR, wide=wide)
        assert (boxes.map.width, boxes.map.height) == pytest.approx((width, height / 2))
        assert (boxes.place.x, boxes.place.width) == pytest.approx((0.0, width))
        assert boxes.place.height == pytest.approx(height / 2)

    def test_on_the_spread_a_wide_map_lies_across_both_pages_with_the_place_under_it(
        self,
    ) -> None:
        """The world's, and a wide region's as North America's is."""
        width, height = self.PAGE
        boxes = self._boxes("spread", 2 * width, height + self.BAR, wide=True)
        assert (boxes.root.pages_across, boxes.root.page_width) == (2, pytest.approx(width))
        # The map: both pages' width, down from the bar for its share of their height.
        assert (boxes.map.x, boxes.map.width) == pytest.approx((0.0, 2 * width))
        assert boxes.map.height == pytest.approx(height * AtlasScreen.WORLD_SHARE_OF_THE_SPREAD)
        assert boxes.map.y + boxes.map.height == pytest.approx(height)
        # The place: both pages' width too, from the page's foot up to the foot of the
        # map's paper.
        assert (boxes.place.x, boxes.place.y) == (0.0, 0.0)
        assert (boxes.place.width, boxes.place.height) == pytest.approx(
            (2 * width, self.PAPER_FOOT)
        )

    def test_the_world_across_the_spread_leaves_the_place_room_under_it(self) -> None:
        """Twice as wide as tall, at two pages' width it wants two thirds of their height."""
        wanted = SPREAD_WIDTH_IN_PAGES / 2 / AtlasScreen.ASPECT_RATIO
        assert wanted < AtlasScreen.WORLD_SHARE_OF_THE_SPREAD < self.MOST_A_MAP_MAY_TAKE

    def test_a_screen_starts_on_one_page(self) -> None:
        assert (AtlasScreen.pages_across.defaultvalue, AtlasScreen.page_width.defaultvalue) == (
            1,
            0.0,
        )

    def test_on_one_page_the_map_has_the_top_half_under_the_bar_and_the_place_the_bottom(
        self,
    ) -> None:
        width, height = self.PAGE
        boxes = self._boxes("single", width, height + self.BAR)
        assert (boxes.root.pages_across, boxes.root.page_width) == (1, pytest.approx(width))
        assert (boxes.page.width, boxes.page.height) == pytest.approx((width, height + self.BAR))
        assert pytest.approx(0.5) == AtlasScreen.MAP_SHARE
        assert (boxes.map.width, boxes.map.height) == pytest.approx((width, height / 2))
        assert boxes.map.y + boxes.map.height == pytest.approx(height)
        # All paper, so the place starts where the map's box ends: half each.
        assert boxes.map.fills_its_box is True
        assert (boxes.place.x, boxes.place.y) == (0.0, 0.0)
        assert (boxes.place.width, boxes.place.height) == pytest.approx((width, height / 2))
        assert boxes.place.y + boxes.place.height == pytest.approx(boxes.map.y)

    def test_on_the_spread_a_map_that_is_not_wide_has_the_stories_beside_it(self) -> None:
        width, height = self.PAGE
        share = AtlasScreen.MAP_SHARE_BESIDE_THE_STORIES
        boxes = self._boxes("spread", 2 * width, height + self.BAR)
        assert (boxes.root.pages_across, boxes.root.page_width) == (2, pytest.approx(width))
        assert (boxes.page.width, boxes.page.height) == pytest.approx(
            (2 * width, height + self.BAR)
        )
        # Side by side, each the whole height under the bar: the map has its share of
        # the pair's width, and the place the rest of it.
        assert (boxes.map.x, boxes.map.y) == pytest.approx((0.0, 0.0))
        assert (boxes.map.width, boxes.map.height) == pytest.approx((2 * width * share, height))
        assert (boxes.place.x, boxes.place.y) == pytest.approx((2 * width * share, 0.0))
        assert (boxes.place.width, boxes.place.height) == pytest.approx(
            (2 * width * (1 - share), height)
        )
        assert boxes.map.width + boxes.place.width == pytest.approx(boxes.page.width)

    def test_beside_the_stories_the_map_has_more_than_a_page_and_the_stories_a_third(
        self,
    ) -> None:
        share = AtlasScreen.MAP_SHARE_BESIDE_THE_STORIES
        assert pytest.approx(0.65) == share
        assert 1 / SPREAD_WIDTH_IN_PAGES < share <= 1 - 1 / 3

    def test_a_window_too_narrow_for_two_pages_makes_both_narrower(self) -> None:
        width, height = self.PAGE
        boxes = self._boxes("spread", width, height + self.BAR)
        assert boxes.root.page_width == pytest.approx(width / 2)
        assert boxes.page.width == pytest.approx(width)
        assert boxes.page.height == pytest.approx(height / 2 + self.BAR)
        assert boxes.place.x == pytest.approx(boxes.map.width)
        assert boxes.map.width == pytest.approx(width * AtlasScreen.MAP_SHARE_BESIDE_THE_STORIES)

    def test_a_window_too_narrow_for_one_page_makes_it_narrower(self) -> None:
        width, height = self.PAGE
        boxes = self._boxes("single", width / 2, height + self.BAR)
        assert boxes.root.page_width == pytest.approx(width / 2)
        assert boxes.page.height == pytest.approx(height / 2 + self.BAR)


class TestWhichMapTheLayoutIsFor:
    """The kv file lays the spread out by `map_lies_across`: the screen keeps it true."""

    def test_the_worlds_lies_across_a_region_not_wide_does_not_and_the_world_does_again(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        assert screen.map_lies_across is True
        screen._on_mark_pressed(EUROPE)
        assert screen.map_lies_across is False
        _press(screen, KEY_ESCAPE)
        assert screen.map_lies_across is True

    def test_a_wide_regions_map_lies_across_as_the_worlds_does(self, screen: AtlasScreen) -> None:
        _into_europe(screen)
        _press(screen, KEY_ESCAPE)
        screen._on_mark_pressed(NORTH_AMERICA)
        assert _maps_shown(screen)[-1] == "North America"
        assert screen.map_lies_across is True

    def test_it_is_set_before_the_map_is_drawn_for_its_new_box(self, screen: AtlasScreen) -> None:
        was: list[bool] = []
        show = screen.ids["atlas_map"].show
        show.side_effect = lambda *_args: was.append(screen.map_lies_across) or _SHOWN
        _open(screen)
        screen._on_mark_pressed(EUROPE)
        _press(screen, KEY_ESCAPE)
        assert was == [True, False, True]

    def test_an_atlas_opened_again_within_a_region_is_laid_out_for_the_region(
        self, screen: AtlasScreen
    ) -> None:
        _into_europe(screen)
        _press(screen, KEY_ENTER)
        with patch.object(atlas_screen_module, "Window"):
            screen._handle_reading_key(KEY_ENTER)  # opens the story: the atlas closes
        screen.map_lies_across = True
        _open(screen)
        assert screen.map_lies_across is False


class TestTheMaps:
    def test_it_opens_on_the_world_with_the_focus_on_its_first_region(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        screen.ids["atlas_map"].show.assert_called_once_with(
            WORLD, _OUTLINES.world, PINS, NORTH_AMERICA, NOTHING_READ
        )
        assert _focus_shown(screen) == NORTH_AMERICA
        assert _place_named(screen) == "North America"
        assert screen.can_go_back is False

    def test_the_outlines_are_read_and_the_pins_built_at_the_first_open_only(
        self, screen: AtlasScreen
    ) -> None:
        with (
            patch.object(atlas_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(atlas_screen_module, "Window"),
            patch.object(atlas_screen_module, "load_outlines", return_value=_OUTLINES) as load,
            patch.object(atlas_screen_module, "build_pins", return_value=PINS) as build,
        ):
            load.assert_not_called()
            screen.open()
            screen.open()
        load.assert_called_once_with()
        build.assert_called_once_with()

    def test_a_region_is_drawn_from_the_finer_outlines_with_its_first_pin_in_focus(
        self, screen: AtlasScreen
    ) -> None:
        _into_europe(screen)
        assert screen.ids["atlas_map"].show.call_args == call(
            EUROPE_MAP, _OUTLINES.regions, PINS, ITALY, NOTHING_READ
        )

    def test_the_chart_of_the_sky_has_the_earth_from_the_worlds_outlines(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        screen._on_mark_pressed(REGIONS[-1])
        atlas_map, outlines, *_ = screen.ids["atlas_map"].show.call_args.args
        assert atlas_map == ATLAS_MAPS[-1]
        assert outlines is _OUTLINES.world
        assert screen.map_lies_across is True

    def test_it_opens_on_the_world_again_after_a_close_from_a_region(
        self, screen: AtlasScreen
    ) -> None:
        _into_europe(screen)
        _close(screen)
        _open(screen)
        assert _maps_shown(screen)[-1] == WORLD.name
        assert screen.ids["atlas_map"].show.call_args.args[3] == NORTH_AMERICA

    def test_each_map_drawn_is_logged_with_what_it_shows(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(screen)
        assert (
            'Atlas: showing "The World" at 762x371: 4 pins, 3 with their label, '
            "88 dots, 7 all read, 2 part read, drawn in 53ms."
        ) in loguru_sink
        screen._on_mark_pressed(EUROPE)
        assert any(line.startswith('Atlas: showing "Europe" at') for line in loguru_sink)

    def test_it_takes_the_size_it_will_be_shown_at_before_the_map_is_drawn(
        self, screen: AtlasScreen
    ) -> None:
        """A screen is sized a frame after it opens: the map would be drawn for the old one."""
        screen.manager = MagicMock(size=(900, 1300))
        sizes: list[object] = []
        screen.ids["atlas_map"].show.side_effect = lambda *_args: (
            sizes.append(screen.size) or _SHOWN
        )
        with patch.object(AtlasScreen, "size", create=True, new=(100, 100)):
            _open(screen)
            assert sizes == [(900, 1300)]

    def test_a_screen_in_no_manager_keeps_its_size(self, screen: AtlasScreen) -> None:
        screen.manager = None
        with patch.object(AtlasScreen, "size", create=True, new=(100, 100)):
            screen._take_the_managers_size()
            assert screen.size == (100, 100)

    def test_nothing_is_drawn_before_the_first_open(self, screen: AtlasScreen) -> None:
        """The resize trigger can fire before open() has read the outlines."""
        screen._draw_the_map()
        screen._show_the_focus()
        screen.ids["atlas_map"].show.assert_not_called()
        screen.ids["atlas_map"].set_focus.assert_not_called()

    def test_a_map_with_nothing_on_it_shows_no_place(self, screen: AtlasScreen) -> None:
        """No region is empty today; one that was would have nothing to list."""
        _open(screen)
        screen.ids["atlas_place"].reset_mock()
        with patch.object(atlas_screen_module.AtlasCursor, "focus", new=None, create=True):
            screen._show_the_focus()
        screen.ids["atlas_place"].clear.assert_called_once_with()
        screen.ids["atlas_place"].show.assert_not_called()
        screen.ids["atlas_map"].set_focus.assert_called_with(None)


class TestResizing:
    def test_the_screen_watches_the_size_of_the_maps_box(self, screen: AtlasScreen) -> None:
        # And whether the box is a page of the map's own, which the layout changes.
        screen.ids["atlas_map"].bind.assert_called_once_with(
            size=screen._redraw_after_a_pause, fills_its_box=screen._redraw_after_a_pause
        )

    def test_a_resize_drag_waits_for_a_pause_before_the_map_is_drawn_again(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        with patch.object(screen, "_redraw_trigger") as waiting:
            screen._redraw_after_a_pause()
        # Cancelled first: a trigger already waiting would not start its wait again.
        assert waiting.mock_calls == [call.cancel(), call()]

    def test_a_resize_while_the_atlas_is_shut_draws_nothing(self, screen: AtlasScreen) -> None:
        with patch.object(screen, "_redraw_trigger") as waiting:
            screen._redraw_after_a_pause()
        assert waiting.mock_calls == []

    def test_the_map_just_drawn_is_not_drawn_again_for_the_size_it_took(
        self, screen: AtlasScreen
    ) -> None:
        with patch.object(screen, "_redraw_trigger") as waiting:
            _open(screen)
            assert waiting.mock_calls == [call.cancel()]
            screen._on_mark_pressed(EUROPE)
        assert waiting.mock_calls == [call.cancel(), call.cancel()]

    def test_the_trigger_draws_the_map_now_shown_with_its_focus(self, screen: AtlasScreen) -> None:
        _into_europe(screen)
        _press(screen, KEY_DOWN)
        moved_to = _focus_shown(screen)
        assert moved_to != ITALY
        # Kivy holds a trigger's callback weakly, behind `get_callback`.
        screen._redraw_trigger.get_callback()(0.1)
        assert _maps_shown(screen)[-2:] == ["Europe", "Europe"]
        assert screen.ids["atlas_map"].show.call_args.args[3] == moved_to
        screen._redraw_trigger.cancel()


class TestMovingAbout:
    def test_an_arrow_moves_the_focus_on_the_map_and_lists_the_place(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(screen)
        _press(screen, KEY_RIGHT)
        atlantis = _pin("Atlantis")
        assert atlantis in pins_in_no_region(PINS)
        assert _focus_shown(screen) == atlantis
        screen.ids["atlas_place"].show.assert_called_with(
            place_shown(atlantis, PINS), screen._on_story_pressed
        )
        assert 'Atlas: the focus is on the pin "Atlantis" (1 story).' in loguru_sink
        # One map, drawn once: the focus alone is drawn again.
        assert _maps_shown(screen) == [WORLD.name]

    def test_the_focus_on_a_region_is_logged_with_what_it_holds(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(screen)
        held = len(pins_in(NORTH_AMERICA, PINS))
        stories = len(
            {story.title for pin in pins_in(NORTH_AMERICA, PINS) for story in pin.stories}
        )
        assert (
            f'Atlas: the focus is on the region "North America" ({held} places, {stories} stories).'
            in loguru_sink
        )

    def test_a_move_takes_the_ring_off_the_list(self, screen: AtlasScreen) -> None:
        _open(screen)
        screen.ids["atlas_place"].reset_mock()
        _press(screen, KEY_RIGHT)
        screen.ids["atlas_place"].focus_story.assert_called_once_with(None)

    def test_return_on_a_region_goes_into_it(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(screen)
        _press(screen, KEY_ENTER)
        assert _maps_shown(screen) == [WORLD.name, "North America"]
        assert 'Atlas: entered the region "North America".' in loguru_sink
        assert _place_named(screen) == "Alaska"
        assert screen.can_go_back is True

    def test_escape_in_a_region_goes_back_to_the_world_with_the_region_in_focus(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _into_europe(screen)
        with patch.object(screen, "_enter_menu_mode") as menu:
            _press(screen, KEY_ESCAPE)
        menu.assert_not_called()
        assert _maps_shown(screen) == [WORLD.name, "Europe", WORLD.name]
        assert screen.ids["atlas_map"].show.call_args.args[3] == EUROPE
        assert 'Atlas: left the region "Europe" for the world.' in loguru_sink
        assert screen.can_go_back is False

    def test_return_on_a_pin_goes_into_its_stories_and_escape_comes_out(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _into_europe(screen)
        panel = screen.ids["atlas_place"]
        panel.reset_mock()

        _press(screen, KEY_ENTER, KEY_DOWN, KEY_DOWN, KEY_UP)
        assert panel.focus_story.call_args_list == [call(0), call(1), call(2), call(1)]
        assert 'Atlas: into the stories of "Italy".' in loguru_sink

        _press(screen, KEY_ESCAPE)
        assert panel.focus_story.call_args == call(None)
        assert 'Atlas: out of the stories of "Italy".' in loguru_sink
        # Still in the region: there is the region to go back out of.
        assert screen.can_go_back is True
        assert _maps_shown(screen) == [WORLD.name, "Europe"]

    def test_return_on_a_lone_pin_of_the_world_goes_into_its_stories(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        _press(screen, KEY_RIGHT, KEY_ENTER)
        screen.ids["atlas_place"].focus_story.assert_called_with(0)
        assert _maps_shown(screen) == [WORLD.name]
        assert screen.can_go_back is True

    def test_out_of_a_lone_pins_stories_there_is_nothing_left_to_go_back_out_of(
        self, screen: AtlasScreen
    ) -> None:
        """On the world again, with no list: the Back button is greyed."""
        _open(screen)
        _press(screen, KEY_RIGHT, KEY_ENTER, KEY_ESCAPE)
        screen.ids["atlas_place"].focus_story.assert_called_with(None)
        assert screen.can_go_back is False

    def test_escape_on_the_world_reaches_the_action_bar_as_in_the_readers(
        self, screen: AtlasScreen
    ) -> None:
        """Escape lands on the Close button; Return there closes."""
        _open(screen)
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            _press(screen, KEY_ESCAPE)
        mock_menu.assert_called_once_with()
        screen._on_close_screen.assert_not_called()

    @pytest.mark.parametrize("key", [KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN, KEY_ENTER])
    def test_no_arrow_and_no_return_closes_or_reaches_the_bar(
        self, screen: AtlasScreen, key: int
    ) -> None:
        """By the Numbers closes on Left and reaches its bar by Up: here they are the map's."""
        _open(screen)
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            _press(screen, key)
        mock_menu.assert_not_called()
        screen._on_close_screen.assert_not_called()

    def test_a_key_with_nothing_to_do_is_still_the_atlas_s(self, screen: AtlasScreen) -> None:
        """Left in a list does nothing, and is not handed on to anything else."""
        _into_europe(screen)
        _press(screen, KEY_ENTER)
        panel = screen.ids["atlas_place"]
        panel.reset_mock()
        _press(screen, KEY_LEFT)
        assert panel.mock_calls == []

    def test_any_other_key_is_not_the_atlas_s(self, screen: AtlasScreen) -> None:
        _open(screen)
        assert not screen._handle_reading_key(KEY_TAB)

    def test_a_key_before_the_first_open_is_not_handled(self, screen: AtlasScreen) -> None:
        assert not screen._handle_reading_key(KEY_ENTER)

    def test_a_key_goes_to_the_menu_while_it_is_open(self, screen: AtlasScreen) -> None:
        screen._menu_mode = True
        with (
            patch.object(screen, "_handle_menu_key", return_value=True) as menu_key,
            patch.object(screen, "_handle_reading_key") as reading_key,
        ):
            assert screen._on_key_down(None, KEY_ENTER, 0, "", [])
        menu_key.assert_called_once_with(KEY_ENTER)
        reading_key.assert_not_called()

    def test_a_key_goes_to_the_map_while_the_menu_is_shut(self, screen: AtlasScreen) -> None:
        with patch.object(screen, "_handle_reading_key", return_value=False) as reading_key:
            assert not screen._on_key_down(None, KEY_LEFT, 0, "", [])
        reading_key.assert_called_once_with(KEY_LEFT)


class TestTaps:
    def test_the_map_hands_its_taps_to_the_screen(self, screen: AtlasScreen) -> None:
        assert screen.ids["atlas_map"].on_mark_pressed == screen._on_mark_pressed

    def test_a_tap_on_a_regions_name_goes_into_it(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _into_europe(screen)
        assert _maps_shown(screen) == [WORLD.name, "Europe"]
        assert 'Atlas: entered the region "Europe".' in loguru_sink

    def test_a_tap_on_a_pin_gives_it_the_focus_and_lists_its_stories(
        self, screen: AtlasScreen
    ) -> None:
        _into_europe(screen)
        screen._on_mark_pressed(GREECE)
        assert _focus_shown(screen) == GREECE
        assert _place_named(screen) == "Greece"
        screen.ids["atlas_place"].focus_story.assert_called_with(None)

    def test_a_tap_on_a_pin_takes_the_focus_out_of_another_pins_stories(
        self, screen: AtlasScreen
    ) -> None:
        _into_europe(screen)
        _press(screen, KEY_ENTER, KEY_DOWN)
        screen._on_mark_pressed(GREECE)
        screen.ids["atlas_place"].focus_story.assert_called_with(None)
        assert screen._cursor is not None
        assert screen._cursor.story_index is None

    def test_a_tap_on_something_not_on_this_map_does_nothing(self, screen: AtlasScreen) -> None:
        _open(screen)
        screen.ids["atlas_map"].reset_mock()
        screen._on_mark_pressed(GREECE)  # a dot on the world: it takes no tap
        assert screen.ids["atlas_map"].mock_calls == []

    @pytest.mark.parametrize("tap", ["_on_mark_pressed", "_on_story_pressed"])
    def test_a_tap_before_the_first_open_does_nothing(self, screen: AtlasScreen, tap: str) -> None:
        getattr(screen, tap)(GREECE if tap == "_on_mark_pressed" else 0)
        screen.go_back()
        assert screen.ids["atlas_map"].show.call_count == 0
        screen._on_open_story.assert_not_called()

    def test_back_leaves_the_stories_and_then_the_region(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _into_europe(screen)
        _press(screen, KEY_ENTER)

        screen.go_back()
        assert 'Atlas: out of the stories of "Italy".' in loguru_sink
        assert _maps_shown(screen)[-1] == "Europe"

        screen.go_back()
        assert 'Atlas: left the region "Europe" for the world.' in loguru_sink
        assert _maps_shown(screen)[-1] == WORLD.name

    def test_back_on_the_world_does_nothing_and_does_not_reach_the_bar(
        self, screen: AtlasScreen
    ) -> None:
        """Greyed there. Escape is what lands the keys on the bar, not a press on Back."""
        _open(screen)
        screen.ids["atlas_map"].reset_mock()
        with patch.object(screen, "_enter_menu_mode") as menu:
            screen.go_back()
        menu.assert_not_called()
        assert screen.ids["atlas_map"].mock_calls == []


class TestOpeningAStory:
    def test_return_on_a_story_closes_the_atlas_and_then_hands_the_story_on(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _into_europe(screen)
        order = MagicMock()
        order.attach_mock(screen._on_close_screen, "close")
        order.attach_mock(screen._on_open_story, "open_story")

        _press(screen, KEY_ENTER, KEY_DOWN, KEY_ENTER)

        story = place_shown(ITALY, PINS).stories[1]
        assert order.mock_calls == [
            call.close(),
            call.open_story(story.title, story.pages, keyboard_initiated=True),
        ]
        assert f'Atlas: opening "{story.title.name}" from "Italy".' in loguru_sink
        assert loguru_sink.index("Atlas: closing.") > loguru_sink.index(
            f'Atlas: opening "{story.title.name}" from "Italy".'
        )

    def test_a_tap_on_a_story_opens_it_as_a_pick_by_mouse(self, screen: AtlasScreen) -> None:
        _into_europe(screen)
        with patch.object(atlas_screen_module, "Window"):
            screen._on_story_pressed(2)
        story = place_shown(ITALY, PINS).stories[2]
        screen._on_open_story.assert_called_once_with(
            story.title, story.pages, keyboard_initiated=False
        )

    def test_a_story_is_handed_on_with_the_pages_marked_for_the_place(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        screen._on_mark_pressed(REGIONS[3])  # Africa
        screen._on_mark_pressed(_pin("Timbuktu"))
        with patch.object(atlas_screen_module, "Window"):
            screen._on_story_pressed(1)
        screen._on_open_story.assert_called_once_with(
            Titles.CANDY_KID_THE, ("10",), keyboard_initiated=False
        )

    def test_a_tap_on_a_row_that_is_not_there_opens_nothing(self, screen: AtlasScreen) -> None:
        _into_europe(screen)
        screen._on_story_pressed(len(ITALY.stories))
        screen._on_open_story.assert_not_called()
        screen._on_close_screen.assert_not_called()

    def test_the_atlas_opens_next_where_it_was_left_for_the_story(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _into_europe(screen)
        screen._on_mark_pressed(GREECE)
        _press(screen, KEY_ENTER, KEY_DOWN, KEY_ENTER)
        screen.ids["atlas_map"].reset_mock()
        screen.ids["atlas_place"].reset_mock()

        title = _open(screen)

        screen.ids["atlas_map"].show.assert_called_once_with(
            EUROPE_MAP, _OUTLINES.regions, PINS, GREECE, NOTHING_READ
        )
        assert _place_named(screen) == "Greece"
        screen.ids["atlas_place"].focus_story.assert_called_with(1)
        assert screen.can_go_back is True
        title.assert_called_once_with(screen._font_manager, ATLAS_NODE_TEXT, "Europe")
        assert 'Atlas: back on "Europe" at "Greece".' in loguru_sink

    def test_left_by_a_tap_on_a_story_it_opens_next_on_the_pin_with_no_story_ringed(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        """A ring says where the keys are, and a tap put no key on the row."""
        _into_europe(screen)
        screen._on_mark_pressed(GREECE)
        with patch.object(atlas_screen_module, "Window"):
            screen._on_story_pressed(1)
        screen.ids["atlas_map"].reset_mock()
        screen.ids["atlas_place"].reset_mock()

        _open(screen)

        screen.ids["atlas_map"].show.assert_called_once_with(
            EUROPE_MAP, _OUTLINES.regions, PINS, GREECE, NOTHING_READ
        )
        assert _focus_shown(screen) == GREECE
        assert _place_named(screen) == "Greece"
        screen.ids["atlas_place"].focus_story.assert_called_with(None)
        assert screen.can_go_back is True  # out of the region still
        assert 'Atlas: back on "Europe" at "Greece".' in loguru_sink
        # The keys are on the pin: Return goes into its stories at the first.
        _press(screen, KEY_ENTER)
        screen.ids["atlas_place"].focus_story.assert_called_with(0)

    def test_a_tap_on_a_story_while_the_keys_are_on_another_leaves_none_ringed_either(
        self, screen: AtlasScreen
    ) -> None:
        _into_europe(screen)
        _press(screen, KEY_ENTER, KEY_DOWN)
        screen.ids["atlas_place"].focus_story.assert_called_with(1)
        with patch.object(atlas_screen_module, "Window"):
            screen._on_story_pressed(3)
        story = place_shown(ITALY, PINS).stories[3]
        screen._on_open_story.assert_called_once_with(
            story.title, story.pages, keyboard_initiated=False
        )

        _open(screen)

        assert _focus_shown(screen) == ITALY
        screen.ids["atlas_place"].focus_story.assert_called_with(None)

    def test_it_is_there_once_only_a_close_by_close_starts_over(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _into_europe(screen)
        _press(screen, KEY_ENTER, KEY_ENTER)
        _open(screen)
        _close(screen)

        _open(screen)

        assert _maps_shown(screen)[-1] == WORLD.name
        assert sum(line.startswith("Atlas: back on") for line in loguru_sink) == 1

    def test_a_first_open_is_not_logged_as_a_return(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(screen)
        assert not any(line.startswith("Atlas: back on") for line in loguru_sink)


class TestNames:
    def test_the_log_names_a_pin_by_its_label_and_a_region_by_its_name(self) -> None:
        assert atlas_screen_module._name_of(GREECE) == "Greece"
        assert atlas_screen_module._name_of(EUROPE) == "Europe"
        assert atlas_screen_module._name_of(None) == ""


class TestLifecycle:
    def test_opening_takes_the_keys(self, screen: AtlasScreen) -> None:
        with (
            patch.object(atlas_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(atlas_screen_module, "Window") as mock_window,
            patch.object(atlas_screen_module, "load_outlines", return_value=_OUTLINES),
            patch.object(atlas_screen_module, "build_pins", return_value=PINS),
        ):
            screen.open()
        mock_window.bind.assert_called_once_with(on_key_down=screen._on_key_down)

    def test_opening_rebinds_rather_than_double_binding(self, screen: AtlasScreen) -> None:
        with (
            patch.object(atlas_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(atlas_screen_module, "Window") as mock_window,
            patch.object(atlas_screen_module, "load_outlines", return_value=_OUTLINES),
            patch.object(atlas_screen_module, "build_pins", return_value=PINS),
        ):
            screen.open()
            screen.open()
        assert mock_window.unbind.call_count == mock_window.bind.call_count

    def test_closing_stops_a_drawing_that_was_waiting_on_a_resize(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        with (
            patch.object(atlas_screen_module, "Window"),
            patch.object(screen, "_redraw_trigger") as waiting,
        ):
            screen.close()
            screen._redraw_after_a_pause()
        assert waiting.mock_calls == [call.cancel()]

    def test_the_map_and_the_place_are_let_go_once_the_screen_has_left_the_window(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        """Not at the close: the screen is still drawn while the switch back runs."""
        screen.name = "atlas"
        _open(screen)
        _close(screen)
        screen.ids["atlas_map"].clear.assert_not_called()
        screen.ids["atlas_place"].clear.assert_not_called()

        screen.on_leave()

        screen.ids["atlas_map"].clear.assert_called_once_with()
        screen.ids["atlas_place"].clear.assert_called_once_with()
        assert "Screen 'atlas' left." in loguru_sink

    def test_a_screen_opened_again_before_it_had_left_keeps_its_picture(
        self, screen: AtlasScreen
    ) -> None:
        screen.name = "atlas"
        _open(screen)
        _close(screen)
        _open(screen)

        screen.on_leave()

        screen.ids["atlas_map"].clear.assert_not_called()

    def test_closing_gives_the_keys_up_and_hands_the_window_back(self, screen: AtlasScreen) -> None:
        with patch.object(atlas_screen_module, "Window") as mock_window:
            screen.close()
        mock_window.unbind.assert_called_once_with(on_key_down=screen._on_key_down)
        screen._on_close_screen.assert_called_once_with()

    @pytest.mark.parametrize("in_the_menu", [True, False])
    def test_closing_from_the_menu_leaves_the_menu_first(
        self, screen: AtlasScreen, in_the_menu: bool
    ) -> None:
        """Left in menu mode, the bar would come back focused the next time it opened."""
        screen._menu_mode = in_the_menu
        with (
            patch.object(atlas_screen_module, "Window"),
            patch.object(screen, "_exit_menu_mode") as exit_menu,
        ):
            screen.close()
        assert exit_menu.call_count == in_the_menu
        screen._on_close_screen.assert_called_once_with()


class TestMarkers:
    def test_open_and_close_log(self, screen: AtlasScreen, loguru_sink: list[str]) -> None:
        _open(screen)
        assert "Atlas: opened." in loguru_sink
        assert "Atlas: closing." not in loguru_sink
        _close(screen)
        assert "Atlas: closing." in loguru_sink


class TestTouch:
    def test_a_touch_closes_an_open_menu_and_reaches_the_page(self, screen: AtlasScreen) -> None:
        touch = MagicMock()
        with (
            patch.object(screen, "_clear_menu_on_touch") as clear_menu,
            patch.object(ReaderScreen, "on_touch_down", return_value=True) as page_touch,
        ):
            assert screen.on_touch_down(touch) is True
        clear_menu.assert_called_once_with()
        page_touch.assert_called_once_with(touch)


# As the reading history names them. Italy holds The Midas Touch among its seven.
MIDAS = "The Midas Touch"
READ = ReadStates(finished=frozenset({MIDAS}), left_mid_way=("The Unsafe Safe",))


def _reads(screen: AtlasScreen) -> MagicMock:
    """Return the call the screen asks the reading history's states of."""
    return cast("MagicMock", screen._read_states)


class TestWhatIsRead:
    def test_the_reading_history_is_asked_at_each_open_and_not_before(
        self, screen: AtlasScreen
    ) -> None:
        _reads(screen).assert_not_called()
        _open(screen)
        _reads(screen).assert_called_once_with()
        _press(screen, KEY_RIGHT, KEY_RIGHT)
        screen._on_mark_pressed(EUROPE)
        _reads(screen).assert_called_once_with()
        _close(screen)
        _open(screen)
        assert _reads(screen).call_count == 1 + 1

    def test_each_map_is_drawn_with_what_is_read(self, screen: AtlasScreen) -> None:
        _reads(screen).return_value = READ
        _into_europe(screen)
        shows = screen.ids["atlas_map"].show.call_args_list
        assert [each.args[0].name for each in shows] == [WORLD.name, "Europe"]
        assert all(each.args[4] is READ for each in shows)

    def test_the_place_under_the_map_is_shown_with_what_is_read(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _reads(screen).return_value = READ
        _into_europe(screen)
        shown = place_shown(ITALY, PINS, READ)
        assert shown != place_shown(ITALY, PINS)
        screen.ids["atlas_place"].show.assert_called_with(shown, screen._on_story_pressed)
        stories = len(ITALY.stories)
        assert f'Atlas: the focus is on the pin "Italy" ({stories} stories, 1 read).' in loguru_sink

    def test_a_pins_rows_are_logged_with_their_marks(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _reads(screen).return_value = READ
        _into_europe(screen)
        unread = len(ITALY.stories) - 2
        assert (
            'Atlas: the stories of "Italy" are marked 1 finished, 1 part read, '
            f"{unread} unread." in loguru_sink
        )

    def test_a_region_has_no_rows_and_logs_no_marks(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _reads(screen).return_value = READ
        _open(screen)
        assert any(line.startswith("Atlas: the focus is on the region") for line in loguru_sink)
        assert not any(line.startswith("Atlas: the stories of") for line in loguru_sink)

    def test_a_story_read_from_the_atlas_is_marked_when_the_atlas_is_come_back_to(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _into_europe(screen)
        assert all(
            each.args[4] is NOTHING_READ for each in screen.ids["atlas_map"].show.call_args_list
        )
        _press(screen, KEY_ENTER)
        with patch.object(atlas_screen_module, "Window"):
            screen._handle_reading_key(KEY_ENTER)
        screen.ids["atlas_map"].show.reset_mock()

        # Read while the atlas was away.
        since = ReadStates(finished=frozenset({MIDAS}))
        _reads(screen).return_value = since
        _open(screen)

        (again,) = screen.ids["atlas_map"].show.call_args_list
        assert (again.args[0].name, again.args[3], again.args[4]) == ("Europe", ITALY, since)
        shown = screen.ids["atlas_place"].show.call_args.args[0]
        assert shown == place_shown(ITALY, PINS, since)
        assert shown.counts.endswith(", 1 read")
        assert 'Atlas: back on "Europe" at "Italy".' in loguru_sink

    def test_the_story_opened_is_the_one_in_focus_whatever_is_read(
        self, screen: AtlasScreen
    ) -> None:
        _reads(screen).return_value = READ
        _into_europe(screen)
        _press(screen, KEY_ENTER)
        with patch.object(atlas_screen_module, "Window"):
            screen._handle_reading_key(KEY_ENTER)
        first = place_shown(ITALY, PINS).stories[0]
        cast("MagicMock", screen._on_open_story).assert_called_once_with(
            first.title, first.pages, keyboard_initiated=True
        )


PICTURE = ImageInfo(Path("panels/Lost in the Andes!/077-3.png"), Titles.LOST_IN_THE_ANDES)


def _picks(screen: AtlasScreen) -> MagicMock:
    """Return the selector's call that picks a picture: one call for each picked."""
    return cast("MagicMock", screen._image_selector).get_random_image


def _loads(screen: AtlasScreen) -> MagicMock:
    """Return the loader's call that loads a picture: one call for each load begun."""
    return cast("MagicMock", screen._wallpaper_loader).load_texture


def _map_loads(screen: AtlasScreen) -> MagicMock:
    """Return the same of the loader of the picture behind the map."""
    return cast("MagicMock", screen._map_wallpaper_loader).load_texture


def _in_the_volumes(titles: Iterable[Titles]) -> list[Titles]:
    """Return the stories that are in a volume: a picture can come from no other."""
    return [title for title in titles if get_fanta_info(title) is not None]


def _stories_picked_from(screen: AtlasScreen) -> list[Titles]:
    """Return the stories the last picture was picked from."""
    (stories,) = _picks(screen).call_args.args
    return [story.comic_book_info.title for story in stories]


class TestTheWallpaper:
    """The one picture behind the place: all there is on the two-page spread."""

    @pytest.fixture
    def hung(self, screen: AtlasScreen) -> AtlasScreen:
        """Return a screen on the spread whose selector picks the one picture always."""
        _picks(screen).return_value = PICTURE
        screen.pages_across = SPREAD_WIDTH_IN_PAGES
        return screen

    def test_it_is_dimmed_as_the_trees_wallpaper_is(self) -> None:
        assert AtlasScreen.WALLPAPER_COLOR is SCRIM_TOP_VIEW
        assert pytest.approx(0.5) == AtlasScreen.WALLPAPER_OPACITY

    def test_the_kv_file_hangs_it_under_the_map_and_the_place(self) -> None:
        hung = _kv_values("atlas_wallpaper")
        assert hung["texture"] == "root.wallpaper_texture"
        assert hung["color"] == "root.WALLPAPER_COLOR"
        assert hung["fit_mode"] == '"cover"'
        # Drawn before the map and the place, so under both; not at all with no picture.
        ids = [child.id for child in _kv_rule("atlas_page").children]
        assert ids.index("atlas_wallpaper") < ids.index("atlas_map") < ids.index("atlas_place")
        shown = {"WALLPAPER_OPACITY": 0.5}
        with_one = SimpleNamespace(wallpaper_texture=object(), **shown)
        with_none = SimpleNamespace(wallpaper_texture=None, **shown)
        assert _kv_number("atlas_wallpaper", "opacity", root=with_one) == pytest.approx(0.5)
        assert _kv_number("atlas_wallpaper", "opacity", root=with_none) == 0

    @pytest.mark.parametrize("pages", [1, SPREAD_WIDTH_IN_PAGES])
    def test_it_is_behind_the_places_half_of_one_page_and_both_pages_of_the_spread(
        self, pages: int
    ) -> None:
        bar = SimpleNamespace(height=44.0)
        page = SimpleNamespace(pos=(10.0, 20.0), width=1800.0, height=1400.0)
        place = SimpleNamespace(pos=(10.0, 20.0), size=(900.0, 678.0))
        names = {
            "root": SimpleNamespace(pages_across=pages),
            "atlas_page": page,
            "atlas_place": place,
            "atlas_action_bar": bar,
        }
        pos = _kv_number("atlas_wallpaper", "pos", **names)
        size = _kv_number("atlas_wallpaper", "size", **names)
        if pages == 1:
            assert (pos, size) == (place.pos, place.size)
        else:
            # The whole of both pages under the bar.
            assert (pos, size) == (page.pos, (page.width, page.height - bar.height))

    def test_at_the_open_one_is_picked_from_the_stories_of_the_region_in_focus(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        assert hung.wallpaper_texture is None
        _open(hung)
        _picks(hung).assert_called_once()
        assert _stories_picked_from(hung) == _in_the_volumes(wallpaper_titles(NORTH_AMERICA, PINS))
        _loads(hung).assert_called_once()
        assert _loads(hung).call_args.args[0] == PICTURE.filename
        assert (
            'Atlas: the wallpaper behind "North America" is "077-3.png" '
            'from "LOST_IN_THE_ANDES".' in loguru_sink
        )
        # Nothing is up until the picture has been loaded.
        assert hung.wallpaper_texture is None

    def test_it_goes_up_once_its_picture_is_loaded(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(hung)
        put_up = _loads(hung).call_args.args[1]
        texture = MagicMock(name="texture")
        put_up(texture, None)
        assert hung.wallpaper_texture is texture
        assert any(
            line.startswith(
                'Atlas: the wallpaper behind "North America" is up: "077-3.png", loaded in '
            )
            for line in loguru_sink
        )

    def test_a_move_of_the_focus_picks_another_from_the_new_places_stories(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(hung)
        _press(hung, KEY_RIGHT)
        assert _picks(hung).call_count == 1 + 1
        assert _stories_picked_from(hung) == _in_the_volumes(
            story.title for story in _pin("Atlantis").stories
        )
        assert _loads(hung).call_count == 1 + 1
        assert any(
            line.startswith('Atlas: the wallpaper behind "Atlantis" is ') for line in loguru_sink
        )

    def test_going_into_a_region_picks_one_from_the_pin_the_focus_lands_on(
        self, hung: AtlasScreen
    ) -> None:
        _into_europe(hung)
        assert _picks(hung).call_count == 1 + 1
        assert _stories_picked_from(hung) == _in_the_volumes(story.title for story in ITALY.stories)

    def test_into_a_pins_stories_and_out_again_keeps_the_one_that_is_up(
        self, hung: AtlasScreen
    ) -> None:
        _into_europe(hung)
        picked = _picks(hung).call_count
        _press(hung, KEY_ENTER, KEY_DOWN, KEY_UP, KEY_ESCAPE)
        assert _picks(hung).call_count == picked
        assert _loads(hung).call_count == picked

    def test_the_same_place_shown_again_keeps_the_one_that_is_up(self, hung: AtlasScreen) -> None:
        """As when the window is resized, or a tap lands on the pin that has the focus."""
        _into_europe(hung)
        picked = _picks(hung).call_count
        hung._show_the_focus()
        hung._redraw_trigger.cancel()
        hung._draw_the_map()
        assert _picks(hung).call_count == picked

    def test_a_picture_that_cannot_be_loaded_is_logged_and_the_one_up_stays(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(hung)
        up = MagicMock(name="the one up")
        _loads(hung).call_args.args[1](up, None)
        _press(hung, KEY_RIGHT)
        _loads(hung).call_args.args[1](None, OSError("gone"))
        assert hung.wallpaper_texture is up
        assert f'Could not load image "{PICTURE.filename}": gone' in loguru_sink
        assert not any('behind "Atlantis" is up' in line for line in loguru_sink)

    def test_with_no_picture_to_be_had_nothing_is_loaded(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _picks(hung).return_value = ImageInfo()
        _open(hung)
        _picks(hung).assert_called_once()
        _loads(hung).assert_not_called()
        assert not any("the wallpaper behind" in line for line in loguru_sink)

    def test_a_picture_from_no_story_is_logged_with_no_title(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _picks(hung).return_value = ImageInfo(Path("panels/odd.png"))
        _open(hung)
        assert 'Atlas: the wallpaper behind "North America" is "odd.png" from "".' in loguru_sink

    def test_closing_drops_a_load_on_its_way(self, hung: AtlasScreen) -> None:
        _open(hung)
        loader = cast("MagicMock", hung._wallpaper_loader)
        loader.cancel.assert_not_called()
        _close(hung)
        loader.cancel.assert_called_once_with()

    def test_the_picture_is_let_go_once_the_screen_is_off_the_window(
        self, hung: AtlasScreen
    ) -> None:
        hung.name = "atlas"
        _open(hung)
        _loads(hung).call_args.args[1](MagicMock(name="texture"), None)
        _close(hung)
        assert hung.wallpaper_texture is not None  # still drawn while the screens change
        hung.on_leave()
        assert hung.wallpaper_texture is None

    def test_the_atlas_opened_again_has_a_fresh_one_for_the_place_it_was_left_on(
        self, hung: AtlasScreen
    ) -> None:
        _into_europe(hung)
        _press(hung, KEY_ENTER)
        with patch.object(atlas_screen_module, "Window"):
            hung._handle_reading_key(KEY_ENTER)  # opens the story: the atlas closes
        picked = _picks(hung).call_count
        _open(hung)
        assert _picks(hung).call_count == picked + 1
        assert _stories_picked_from(hung) == _in_the_volumes(story.title for story in ITALY.stories)


PICTURES = tuple(
    ImageInfo(Path(f"panels/Lost in the Andes!/{at}.png"), Titles.LOST_IN_THE_ANDES)
    for at in range(40)
)


class TestTheWallpaperBehindTheMap:
    """On one page the map's half has a picture of its own, another of the same place's."""

    @pytest.fixture
    def hung(self, screen: AtlasScreen) -> AtlasScreen:
        """Return a screen on one page whose selector picks a new picture every time."""
        _picks(screen).side_effect = PICTURES
        assert screen.pages_across == 1
        return screen

    def test_the_kv_file_hangs_it_in_the_maps_box_under_the_map(self) -> None:
        hung = _kv_values("atlas_map_wallpaper")
        assert (hung["pos"], hung["size"]) == ("atlas_map.pos", "atlas_map.size")
        assert hung["texture"] == "root.map_wallpaper_texture"
        assert hung["color"] == "root.WALLPAPER_COLOR"
        assert hung["fit_mode"] == '"cover"'
        ids = [child.id for child in _kv_rule("atlas_page").children]
        assert ids.index("atlas_map_wallpaper") < ids.index("atlas_map")

    @pytest.mark.parametrize(
        ("has_one", "pages", "shown"),
        [(True, 1, True), (False, 1, False), (True, SPREAD_WIDTH_IN_PAGES, False)],
    )
    def test_it_is_drawn_on_one_page_only_and_only_with_a_picture(
        self, has_one: bool, pages: int, shown: bool
    ) -> None:
        root = SimpleNamespace(
            map_wallpaper_texture=object() if has_one else None,
            pages_across=pages,
            WALLPAPER_OPACITY=0.5,
        )
        opacity = _kv_number("atlas_map_wallpaper", "opacity", root=root)
        assert opacity == (pytest.approx(0.5) if shown else 0)

    def test_at_the_open_two_are_picked_from_the_same_stories_and_each_is_loaded(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(hung)
        assert _picks(hung).call_count == 1 + 1
        for picked in _picks(hung).call_args_list:
            (stories,) = picked.args
            assert [story.comic_book_info.title for story in stories] == _in_the_volumes(
                wallpaper_titles(NORTH_AMERICA, PINS)
            )
        _loads(hung).assert_called_once()
        _map_loads(hung).assert_called_once()
        assert _loads(hung).call_args.args[0] == PICTURES[0].filename
        assert _map_loads(hung).call_args.args[0] == PICTURES[1].filename
        assert (
            'Atlas: the wallpaper behind "North America" is "0.png" from "LOST_IN_THE_ANDES".'
            in loguru_sink
        )
        assert (
            'Atlas: the wallpaper behind the map, at "North America", is "1.png" '
            'from "LOST_IN_THE_ANDES".' in loguru_sink
        )

    def test_each_goes_up_in_its_own_place_once_loaded(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(hung)
        behind_the_place, behind_the_map = MagicMock(name="place"), MagicMock(name="map")
        _map_loads(hung).call_args.args[1](behind_the_map, None)
        assert (hung.wallpaper_texture, hung.map_wallpaper_texture) == (None, behind_the_map)
        _loads(hung).call_args.args[1](behind_the_place, None)
        assert hung.wallpaper_texture is behind_the_place
        assert hung.map_wallpaper_texture is behind_the_map
        up = 'Atlas: the wallpaper behind the map, at "North America", is up: "1.png", loaded in '
        assert any(line.startswith(up) for line in loguru_sink)

    def test_a_move_of_the_focus_picks_two_more(self, hung: AtlasScreen) -> None:
        _open(hung)
        _press(hung, KEY_RIGHT)
        assert _picks(hung).call_count == 2 + 2
        assert _map_loads(hung).call_count == 1 + 1
        assert _map_loads(hung).call_args.args[0] == PICTURES[3].filename

    def test_into_a_pins_stories_and_out_again_keeps_both(self, hung: AtlasScreen) -> None:
        _into_europe(hung)
        picked = _picks(hung).call_count
        _press(hung, KEY_ENTER, KEY_DOWN, KEY_ESCAPE)
        assert _picks(hung).call_count == picked
        assert _map_loads(hung).call_count == picked // 2

    def test_a_place_with_one_picture_to_its_stories_has_it_behind_both(
        self, hung: AtlasScreen
    ) -> None:
        _picks(hung).side_effect = None
        _picks(hung).return_value = PICTURE
        _open(hung)
        assert _loads(hung).call_args.args[0] == PICTURE.filename
        assert _map_loads(hung).call_args.args[0] == PICTURE.filename

    def test_with_no_picture_to_be_had_neither_is_loaded(self, hung: AtlasScreen) -> None:
        _picks(hung).side_effect = None
        _picks(hung).return_value = ImageInfo()
        _open(hung)
        _loads(hung).assert_not_called()
        _map_loads(hung).assert_not_called()

    def test_a_picture_that_cannot_be_loaded_leaves_the_one_up(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(hung)
        up = MagicMock(name="the one up")
        _map_loads(hung).call_args.args[1](up, None)
        _press(hung, KEY_RIGHT)
        _map_loads(hung).call_args.args[1](None, OSError("gone"))
        assert hung.map_wallpaper_texture is up
        assert f'Could not load image "{PICTURES[3].filename}": gone' in loguru_sink

    def test_closing_drops_its_load_too_and_leaving_lets_its_picture_go(
        self, hung: AtlasScreen
    ) -> None:
        hung.name = "atlas"
        _open(hung)
        _map_loads(hung).call_args.args[1](MagicMock(name="texture"), None)
        loader = cast("MagicMock", hung._map_wallpaper_loader)
        loader.cancel.assert_not_called()
        _close(hung)
        loader.cancel.assert_called_once_with()
        assert hung.map_wallpaper_texture is not None  # still drawn while the screens change
        hung.on_leave()
        assert hung.map_wallpaper_texture is None

    def test_on_the_spread_there_is_none_and_one_on_its_way_is_dropped(
        self, hung: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        hung.pages_across = SPREAD_WIDTH_IN_PAGES
        hung.map_wallpaper_texture = MagicMock(name="left from one page")
        _open(hung)
        _picks(hung).assert_called_once()
        _loads(hung).assert_called_once()
        _map_loads(hung).assert_not_called()
        cast("MagicMock", hung._map_wallpaper_loader).cancel.assert_called_once_with()
        assert hung.map_wallpaper_texture is None
        assert not any("the wallpaper behind the map" in line for line in loguru_sink)

    def test_a_layout_changed_with_the_atlas_open_picks_again_for_the_new_one(
        self, hung: AtlasScreen
    ) -> None:
        _into_europe(hung)
        picked, loaded = _picks(hung).call_count, _map_loads(hung).call_count
        hung.pages_across = SPREAD_WIDTH_IN_PAGES
        assert _picks(hung).call_count == picked + 1
        assert _map_loads(hung).call_count == loaded
        assert _stories_picked_from(hung) == _in_the_volumes(story.title for story in ITALY.stories)
        hung.pages_across = 1
        assert _picks(hung).call_count == picked + 1 + 2
        assert _map_loads(hung).call_count == loaded + 1

    def test_a_layout_changed_while_the_atlas_is_shut_picks_nothing(
        self, hung: AtlasScreen
    ) -> None:
        hung.pages_across = SPREAD_WIDTH_IN_PAGES
        _picks(hung).assert_not_called()
        _open(hung)
        _close(hung)
        picked = _picks(hung).call_count
        hung.pages_across = 1
        assert _picks(hung).call_count == picked


class TestTheFactory:
    def test_it_loads_the_kv_file_and_builds_the_screen_under_its_name(self) -> None:
        font_manager, on_close, on_open_story = MagicMock(), MagicMock(), MagicMock()
        image_selector, read_states = MagicMock(), MagicMock()
        with (
            patch.object(atlas_screen_module, "Builder") as builder,
            patch.object(atlas_screen_module, "AtlasScreen") as screen_class,
        ):
            built = get_atlas_screen(
                "atlas", font_manager, image_selector, read_states, on_close, on_open_story
            )
        builder.load_file.assert_called_once_with(str(_KV_FILE))
        screen_class.assert_called_once_with(
            font_manager, image_selector, read_states, on_close, on_open_story, name="atlas"
        )
        assert built is screen_class.return_value
