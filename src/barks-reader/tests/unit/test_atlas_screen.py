"""Tests for the atlas screen widget: its frame, its maps, its keys and its log lines.

Kivy internals are patched out (the base screen's ``__init__`` injects a fake
``ids`` dict) so no ``.kv`` needs loading and no window is created.
"""
# ruff: noqa: SLF001

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, call, patch

import pytest
from barks_reader.core.atlas_map import ATLAS_MAPS
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_ESCAPE,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_UP,
)
from barks_reader.core.main_layout import SPREAD_WIDTH_IN_PAGES
from barks_reader.core.reader_consts_and_types import ATLAS_NODE_TEXT
from barks_reader.ui import atlas_screen as atlas_screen_module
from barks_reader.ui.atlas_map_widget import MapShown
from barks_reader.ui.atlas_screen import AtlasScreen, get_atlas_screen
from barks_reader.ui.reader_screens import ReaderScreen
from kivy.lang.parser import Parser

if TYPE_CHECKING:
    from collections.abc import Iterator

    from kivy.lang.parser import ParserRule

_KV_FILE = Path(atlas_screen_module.__file__).with_suffix(".kv")

_OUTLINES = MagicMock(name="outlines")
_PINS = ("a pin", "another")
_SHOWN = MapShown(width=762, height=371, pins=4, dots=88, labels=3, elapsed="53ms")


@pytest.fixture
def screen() -> Iterator[AtlasScreen]:
    with (
        patch.object(ReaderScreen, "__init__", autospec=True) as mock_screen_init,
        patch.object(AtlasScreen, "_setup_action_bar_nav") as setup_nav,
    ):

        def side_effect(instance: AtlasScreen, **_kwargs: object) -> None:
            map_widget = MagicMock(name="atlas_map")
            map_widget.show.return_value = _SHOWN
            instance.ids = {
                "close_button": MagicMock(),
                "atlas_action_bar": MagicMock(),
                "atlas_map": map_widget,
            }

        mock_screen_init.side_effect = side_effect
        built = AtlasScreen(font_manager=MagicMock(), on_close_screen=MagicMock())
        setup_nav.assert_called_once_with([built.ids["close_button"]])
        built._menu_mode = False
        yield built


def _open(screen: AtlasScreen) -> MagicMock:
    with (
        patch.object(atlas_screen_module, "get_action_bar_title", return_value="t") as title,
        patch.object(atlas_screen_module, "Window"),
        patch.object(atlas_screen_module, "load_outlines", return_value=_OUTLINES),
        patch.object(atlas_screen_module, "build_pins", return_value=_PINS),
    ):
        screen.open()
    return title


def _maps_shown(screen: AtlasScreen) -> list[str]:
    return [each.args[0].name for each in screen.ids["atlas_map"].show.call_args_list]


def _kv_rule(rule_id: str) -> ParserRule:
    """Return the rule of the atlas's kv file with the given id."""

    def find(rule: ParserRule) -> ParserRule | None:
        if rule.id == rule_id:
            return rule
        return next(filter(None, map(find, rule.children)), None)

    parser = Parser(content=_KV_FILE.read_text(encoding="utf-8"), filename=str(_KV_FILE))
    return next(filter(None, (find(rule) for _, rule in parser.rules)))


class TestTheBar:
    def test_its_title_is_the_tree_nodes_name(self, screen: AtlasScreen) -> None:
        title = _open(screen)
        title.assert_called_once_with(screen._font_manager, ATLAS_NODE_TEXT)
        assert screen.action_bar_title == "t"

    def test_the_bar_is_as_wide_as_the_spread(self) -> None:
        """The kv file widens the bar by the spread's own width in pages, not a copy of it."""
        assert AtlasScreen.SPREAD_WIDTH_IN_PAGES == SPREAD_WIDTH_IN_PAGES

    def test_the_bar_takes_the_window_drag(self, screen: AtlasScreen) -> None:
        assert screen.drag_region is screen.ids["atlas_action_bar"].drag_region

    def test_close_acts_on_release_as_the_readers_bar_buttons_do(self) -> None:
        """So the screen does not change under a held press, which can slide off to cancel."""
        button = _kv_rule("close_button")
        assert {handler.name for handler in button.handlers} == {"on_release"}

    def test_the_kv_file_names_the_widgets_the_screen_reads(self) -> None:
        for rule_id in ("atlas_page", "atlas_action_bar", "close_button", "atlas_map"):
            assert _kv_rule(rule_id).id == rule_id

    def test_the_maps_box_is_sized_by_the_page_and_not_by_the_layout(self) -> None:
        """So its size is known as soon as the screen's is, before a frame has passed."""
        sized = {each.name: each.value for each in _kv_rule("atlas_map").properties.values()}
        assert sized["size_hint"] == "None, None"
        assert "atlas_page.width" in sized["width"]
        assert "root.MAP_SHARE" in sized["height"]
        assert 0 < AtlasScreen.MAP_SHARE < 1


class TestTheMaps:
    def test_it_opens_on_the_world_drawn_from_the_coarse_outlines(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        screen.ids["atlas_map"].show.assert_called_once_with(ATLAS_MAPS[0], _OUTLINES.world, _PINS)

    def test_the_outlines_are_read_and_the_pins_built_at_the_first_open_only(
        self, screen: AtlasScreen
    ) -> None:
        with (
            patch.object(atlas_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(atlas_screen_module, "Window"),
            patch.object(atlas_screen_module, "load_outlines", return_value=_OUTLINES) as load,
            patch.object(atlas_screen_module, "build_pins", return_value=_PINS) as build,
        ):
            load.assert_not_called()
            screen.open()
            screen.open()
        load.assert_called_once_with()
        build.assert_called_once_with()

    def test_right_steps_through_the_regions_and_back_round_to_the_world(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        for _ in ATLAS_MAPS:
            assert screen._handle_reading_key(KEY_RIGHT)
        names = [each.name for each in ATLAS_MAPS]
        assert _maps_shown(screen) == [*names, names[0]]

    def test_left_from_the_world_goes_round_to_the_last_region(self, screen: AtlasScreen) -> None:
        _open(screen)
        assert screen._handle_reading_key(KEY_LEFT)
        assert _maps_shown(screen) == [ATLAS_MAPS[0].name, ATLAS_MAPS[-1].name]

    def test_a_region_is_drawn_from_the_finer_outlines(self, screen: AtlasScreen) -> None:
        _open(screen)
        screen._handle_reading_key(KEY_RIGHT)
        assert screen.ids["atlas_map"].show.call_args == call(
            ATLAS_MAPS[1], _OUTLINES.regions, _PINS
        )

    def test_it_opens_on_the_world_again_whatever_map_it_was_left_on(
        self, screen: AtlasScreen
    ) -> None:
        _open(screen)
        screen._handle_reading_key(KEY_RIGHT)
        with patch.object(atlas_screen_module, "Window"):
            screen.close()
        _open(screen)
        assert _maps_shown(screen)[-1] == ATLAS_MAPS[0].name

    def test_each_map_drawn_is_logged_with_what_it_shows(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        _open(screen)
        assert (
            'Atlas: showing "The World" at 762x371: 4 pins, 3 with their label, '
            "88 dots, drawn in 53ms."
        ) in loguru_sink
        screen._handle_reading_key(KEY_RIGHT)
        assert any(line.startswith('Atlas: showing "North America" at') for line in loguru_sink)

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
        screen.ids["atlas_map"].show.assert_not_called()


class TestResizing:
    def test_the_screen_watches_the_size_of_the_maps_box(self, screen: AtlasScreen) -> None:
        screen.ids["atlas_map"].bind.assert_called_once_with(size=screen._redraw_after_a_pause)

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
            screen._handle_reading_key(KEY_RIGHT)
        assert waiting.mock_calls == [call.cancel(), call.cancel()]

    def test_the_trigger_draws_the_map_now_shown(self, screen: AtlasScreen) -> None:
        _open(screen)
        screen._handle_reading_key(KEY_RIGHT)
        # Kivy holds a trigger's callback weakly, behind `get_callback`.
        screen._redraw_trigger.get_callback()(0.1)
        assert _maps_shown(screen)[-2:] == [ATLAS_MAPS[1].name, ATLAS_MAPS[1].name]
        screen._redraw_trigger.cancel()


class TestKeyboard:
    def test_escape_reaches_the_action_bar_as_in_the_readers(self, screen: AtlasScreen) -> None:
        """Escape lands on the Close button; Return there closes."""
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            assert screen._handle_reading_key(KEY_ESCAPE)
        mock_menu.assert_called_once_with()
        screen._on_close_screen.assert_not_called()

    @pytest.mark.parametrize("key", [KEY_UP, KEY_DOWN, KEY_ENTER])
    def test_up_down_and_return_do_nothing_yet(self, screen: AtlasScreen, key: int) -> None:
        """They are the map's: By the Numbers' Up would take one from it."""
        _open(screen)
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            assert not screen._handle_reading_key(key)
        mock_menu.assert_not_called()
        screen._on_close_screen.assert_not_called()
        assert _maps_shown(screen) == [ATLAS_MAPS[0].name]

    @pytest.mark.parametrize("key", [KEY_LEFT, KEY_RIGHT])
    def test_left_and_right_neither_close_nor_reach_the_bar(
        self, screen: AtlasScreen, key: int
    ) -> None:
        """By the Numbers closes on Left: here it is the map's."""
        _open(screen)
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            assert screen._handle_reading_key(key)
        mock_menu.assert_not_called()
        screen._on_close_screen.assert_not_called()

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


class TestLifecycle:
    def test_opening_takes_the_keys(self, screen: AtlasScreen) -> None:
        with (
            patch.object(atlas_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(atlas_screen_module, "Window") as mock_window,
            patch.object(atlas_screen_module, "load_outlines", return_value=_OUTLINES),
            patch.object(atlas_screen_module, "build_pins", return_value=_PINS),
        ):
            screen.open()
        mock_window.bind.assert_called_once_with(on_key_down=screen._on_key_down)

    def test_opening_rebinds_rather_than_double_binding(self, screen: AtlasScreen) -> None:
        with (
            patch.object(atlas_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(atlas_screen_module, "Window") as mock_window,
            patch.object(atlas_screen_module, "load_outlines", return_value=_OUTLINES),
            patch.object(atlas_screen_module, "build_pins", return_value=_PINS),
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

    def test_the_maps_picture_is_let_go_once_the_screen_has_left_the_window(
        self, screen: AtlasScreen, loguru_sink: list[str]
    ) -> None:
        """Not at the close: the screen is still drawn while the switch back runs."""
        screen.name = "atlas"
        _open(screen)
        with patch.object(atlas_screen_module, "Window"):
            screen.close()
        screen.ids["atlas_map"].clear.assert_not_called()

        screen.on_leave()

        screen.ids["atlas_map"].clear.assert_called_once_with()
        assert "Screen 'atlas' left." in loguru_sink

    def test_a_screen_opened_again_before_it_had_left_keeps_its_picture(
        self, screen: AtlasScreen
    ) -> None:
        screen.name = "atlas"
        _open(screen)
        with patch.object(atlas_screen_module, "Window"):
            screen.close()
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
        with patch.object(atlas_screen_module, "Window"):
            screen.close()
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


class TestTheFactory:
    def test_it_loads_the_kv_file_and_builds_the_screen_under_its_name(self) -> None:
        font_manager, on_close = MagicMock(), MagicMock()
        with (
            patch.object(atlas_screen_module, "Builder") as builder,
            patch.object(atlas_screen_module, "AtlasScreen") as screen_class,
        ):
            built = get_atlas_screen("atlas", font_manager, on_close)
        builder.load_file.assert_called_once_with(str(_KV_FILE))
        screen_class.assert_called_once_with(font_manager, on_close, name="atlas")
        assert built is screen_class.return_value
