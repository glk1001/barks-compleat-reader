"""Tests for the sound effects' screen widget: its frame, its keys and its log lines.

Kivy internals are patched out (the base screen's ``__init__`` injects a fake
``ids`` dict) so no ``.kv`` needs loading and no window is created.
"""
# ruff: noqa: SLF001

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest
from barks_reader.core import log_markers
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_ESCAPE,
    KEY_LEFT,
    KEY_RIGHT,
    KEY_UP,
)
from barks_reader.core.main_layout import SPREAD_WIDTH_IN_PAGES
from barks_reader.core.reader_consts_and_types import SOUND_EFFECTS_NODE_TEXT
from barks_reader.ui import sound_effects_screen as sound_effects_screen_module
from barks_reader.ui.reader_screens import ReaderScreen
from barks_reader.ui.sound_effects_screen import SoundEffectsScreen, get_sound_effects_screen
from kivy.lang.parser import Parser

if TYPE_CHECKING:
    from collections.abc import Iterator

    from kivy.lang.parser import ParserRule

_KV_FILE = Path(sound_effects_screen_module.__file__).with_suffix(".kv")


@pytest.fixture
def screen() -> Iterator[SoundEffectsScreen]:
    with (
        patch.object(ReaderScreen, "__init__", autospec=True) as mock_screen_init,
        patch.object(SoundEffectsScreen, "_setup_action_bar_nav") as setup_nav,
    ):

        def side_effect(instance: SoundEffectsScreen, **_kwargs: object) -> None:
            instance.ids = {"close_button": MagicMock(), "sound_effects_action_bar": MagicMock()}

        mock_screen_init.side_effect = side_effect
        built = SoundEffectsScreen(font_manager=MagicMock(), on_close_screen=MagicMock())
        setup_nav.assert_called_once_with([built.ids["close_button"]])
        built._menu_mode = False
        yield built


def _open(screen: SoundEffectsScreen) -> MagicMock:
    with (
        patch.object(
            sound_effects_screen_module, "get_action_bar_title", return_value="t"
        ) as title,
        patch.object(sound_effects_screen_module, "Window"),
    ):
        screen.open()
    return title


def _kv_rule(rule_id: str) -> ParserRule:
    """Return the rule of the sound effects' kv file with the given id."""

    def find(rule: ParserRule) -> ParserRule | None:
        if rule.id == rule_id:
            return rule
        return next(filter(None, map(find, rule.children)), None)

    parser = Parser(content=_KV_FILE.read_text(encoding="utf-8"), filename=str(_KV_FILE))
    return next(filter(None, (find(rule) for _, rule in parser.rules)))


class TestTheBar:
    def test_its_title_is_the_tree_nodes_name(self, screen: SoundEffectsScreen) -> None:
        title = _open(screen)
        title.assert_called_once_with(screen._font_manager, SOUND_EFFECTS_NODE_TEXT)
        assert screen.action_bar_title == "t"

    def test_the_bar_is_as_wide_as_the_spread(self) -> None:
        """The kv file widens the bar by the spread's own width in pages, not a copy of it."""
        assert SoundEffectsScreen.SPREAD_WIDTH_IN_PAGES == SPREAD_WIDTH_IN_PAGES

    def test_the_bar_takes_the_window_drag(self, screen: SoundEffectsScreen) -> None:
        assert screen.drag_region is screen.ids["sound_effects_action_bar"].drag_region

    def test_close_acts_on_release_as_the_readers_bar_buttons_do(self) -> None:
        """So the screen does not change under a held press, which can slide off to cancel."""
        button = _kv_rule("close_button")
        assert {handler.name for handler in button.handlers} == {"on_release"}

    def test_the_kv_file_names_the_widgets_the_screen_reads(self) -> None:
        for rule_id in ("sound_effects_page", "sound_effects_action_bar", "close_button"):
            assert _kv_rule(rule_id).id == rule_id


class TestKeyboard:
    def test_escape_reaches_the_action_bar_as_in_the_readers(
        self, screen: SoundEffectsScreen
    ) -> None:
        """Escape lands on the Close button; Return there closes."""
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            assert screen._handle_reading_key(KEY_ESCAPE)
        mock_menu.assert_called_once_with()
        screen._on_close_screen.assert_not_called()

    @pytest.mark.parametrize("key", [KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN, KEY_ENTER])
    def test_the_arrows_and_return_neither_close_nor_reach_the_bar(
        self, screen: SoundEffectsScreen, key: int
    ) -> None:
        """They are the page's: By the Numbers' Left and Up would take them from it."""
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            assert not screen._handle_reading_key(key)
        mock_menu.assert_not_called()
        screen._on_close_screen.assert_not_called()

    def test_a_key_goes_to_the_menu_while_it_is_open(self, screen: SoundEffectsScreen) -> None:
        screen._menu_mode = True
        with (
            patch.object(screen, "_handle_menu_key", return_value=True) as menu_key,
            patch.object(screen, "_handle_reading_key") as reading_key,
        ):
            assert screen._on_key_down(None, KEY_ENTER, 0, "", [])
        menu_key.assert_called_once_with(KEY_ENTER)
        reading_key.assert_not_called()

    def test_a_key_goes_to_the_page_while_the_menu_is_shut(
        self, screen: SoundEffectsScreen
    ) -> None:
        with patch.object(screen, "_handle_reading_key", return_value=False) as reading_key:
            assert not screen._on_key_down(None, KEY_LEFT, 0, "", [])
        reading_key.assert_called_once_with(KEY_LEFT)


class TestLifecycle:
    def test_opening_takes_the_keys(self, screen: SoundEffectsScreen) -> None:
        with (
            patch.object(sound_effects_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(sound_effects_screen_module, "Window") as mock_window,
        ):
            screen.open()
        mock_window.bind.assert_called_once_with(on_key_down=screen._on_key_down)

    def test_opening_rebinds_rather_than_double_binding(self, screen: SoundEffectsScreen) -> None:
        with (
            patch.object(sound_effects_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(sound_effects_screen_module, "Window") as mock_window,
        ):
            screen.open()
            screen.open()
        assert mock_window.unbind.call_count == mock_window.bind.call_count

    def test_closing_gives_the_keys_up_and_hands_the_window_back(
        self, screen: SoundEffectsScreen
    ) -> None:
        with patch.object(sound_effects_screen_module, "Window") as mock_window:
            screen.close()
        mock_window.unbind.assert_called_once_with(on_key_down=screen._on_key_down)
        screen._on_close_screen.assert_called_once_with()

    @pytest.mark.parametrize("in_the_menu", [True, False])
    def test_closing_from_the_menu_leaves_the_menu_first(
        self, screen: SoundEffectsScreen, in_the_menu: bool
    ) -> None:
        """Left in menu mode, the bar would come back focused the next time it opened."""
        screen._menu_mode = in_the_menu
        with (
            patch.object(sound_effects_screen_module, "Window"),
            patch.object(screen, "_exit_menu_mode") as exit_menu,
        ):
            screen.close()
        assert exit_menu.call_count == in_the_menu
        screen._on_close_screen.assert_called_once_with()


class TestMarkers:
    def test_open_and_close_log(self, screen: SoundEffectsScreen, loguru_sink: list[str]) -> None:
        _open(screen)
        assert log_markers.SOUND_EFFECTS_OPENED in loguru_sink
        assert log_markers.SOUND_EFFECTS_CLOSING not in loguru_sink
        with patch.object(sound_effects_screen_module, "Window"):
            screen.close()
        assert log_markers.SOUND_EFFECTS_CLOSING in loguru_sink


class TestTouch:
    def test_a_touch_closes_an_open_menu_and_reaches_the_page(
        self, screen: SoundEffectsScreen
    ) -> None:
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
            patch.object(sound_effects_screen_module, "Builder") as builder,
            patch.object(sound_effects_screen_module, "SoundEffectsScreen") as screen_class,
        ):
            built = get_sound_effects_screen("sound_effects", font_manager, on_close)
        builder.load_file.assert_called_once_with(str(_KV_FILE))
        screen_class.assert_called_once_with(font_manager, on_close, name="sound_effects")
        assert built is screen_class.return_value
