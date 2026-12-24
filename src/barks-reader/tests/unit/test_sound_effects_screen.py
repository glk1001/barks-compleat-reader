"""Tests for the sound effects' screen widget: its wall, its keys and its log lines.

Kivy internals are patched out (the base screen's ``__init__`` injects a fake
``ids`` dict) so no ``.kv`` needs loading and no window is created.
"""
# ruff: noqa: PLR2004, SLF001

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest
from barks_fantagraphics.barks_titles import Titles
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
from barks_reader.core.sound_effects import SoundEffectsWallError, SoundEffectTile
from barks_reader.ui import sound_effects_screen as sound_effects_screen_module
from barks_reader.ui.reader_keyboard_nav import ActionBarNavMixin
from barks_reader.ui.reader_screens import ReaderScreen
from barks_reader.ui.sound_effects_screen import SoundEffectsScreen, get_sound_effects_screen
from kivy.lang.parser import Parser

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from kivy.lang.parser import ParserRule

_KV_FILE = Path(sound_effects_screen_module.__file__).with_suffix(".kv")
_WALL_FILE = Path("wall.zip")
_TILES = tuple(
    SoundEffectTile(word, 170, (), title, page, 1, "010", 1, f"tiles/{word}.jpg", 1.5)
    for word, title, page in (
        ("CRASH", Titles.LOST_IN_THE_ANDES, "7"),
        ("ZOW", Titles.TRICK_OR_TREAT, "31"),
        ("BAM", Titles.IF_THE_HAT_FITS, None),
        *((f"W{i}", Titles.TRICK_OR_TREAT, "3") for i in range(9)),
    )
)
# Four tiles of these to a row.
_ROOM = 800
_KEY_TAB = 9


@pytest.fixture
def screen() -> Iterator[SoundEffectsScreen]:
    with (
        patch.object(ReaderScreen, "__init__", autospec=True) as mock_screen_init,
        patch.object(SoundEffectsScreen, "_setup_action_bar_nav") as setup_nav,
        patch.object(sound_effects_screen_module, "read_wall", return_value=_TILES),
        patch.object(sound_effects_screen_module, "Clock"),
    ):

        def side_effect(instance: SoundEffectsScreen, **_kwargs: object) -> None:
            instance.ids = {
                "close_button": MagicMock(),
                "sound_effects_action_bar": MagicMock(),
                "sound_effects_wall": MagicMock(room=_ROOM),
            }

        mock_screen_init.side_effect = side_effect
        built = SoundEffectsScreen(
            font_manager=MagicMock(),
            get_wall_file=MagicMock(return_value=_WALL_FILE),
            on_close_screen=MagicMock(),
            on_open_story=MagicMock(),
        )
        setup_nav.assert_called_once_with([built.ids["close_button"]])
        built._menu_mode = False
        yield built


@pytest.fixture
def up(screen: SoundEffectsScreen) -> SoundEffectsScreen:
    """Return the screen opened, with its wall laid."""
    _open(screen)
    screen._lay_the_wall()
    return screen


def _press(screen: SoundEffectsScreen, *keys: int) -> None:
    for key in keys:
        assert screen._on_key_down(None, key, 0, "", [])


def _close(screen: SoundEffectsScreen) -> None:
    with patch.object(sound_effects_screen_module, "Window"):
        screen.close()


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
        for rule_id in (
            "sound_effects_page",
            "sound_effects_action_bar",
            "sound_effects_wall",
            "sound_effects_caption",
            "close_button",
        ):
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

    @pytest.mark.parametrize("key", [KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN])
    def test_no_arrow_closes_or_reaches_the_bar(self, up: SoundEffectsScreen, key: int) -> None:
        """They are the wall's: By the Numbers' Left and Up would take them from it."""
        with patch.object(up, "_enter_menu_mode") as mock_menu:
            assert up._handle_reading_key(key)
        mock_menu.assert_not_called()
        up._on_close_screen.assert_not_called()

    @pytest.mark.parametrize("key", [KEY_DOWN, KEY_ENTER])
    def test_a_key_before_the_wall_is_laid_does_nothing(
        self, screen: SoundEffectsScreen, key: int
    ) -> None:
        _open(screen)
        assert screen._handle_reading_key(key)
        assert screen._index == 0
        screen._on_open_story.assert_not_called()

    def test_a_key_of_no_use_is_left_for_others(self, up: SoundEffectsScreen) -> None:
        assert not up._handle_reading_key(_KEY_TAB)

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


class TestTheWall:
    def test_it_is_hung_with_every_tile_at_the_width_there_is(self, up: SoundEffectsScreen) -> None:
        wall = up.ids["sound_effects_wall"]
        file, tiles, layout, *_ = wall.hang.call_args.args
        assert (file, tiles, layout.width) == (_WALL_FILE, _TILES, _ROOM)
        assert len(layout.boxes) == len(_TILES)

    def test_it_is_laid_again_when_its_width_changes(self, screen: SoundEffectsScreen) -> None:
        screen.ids["sound_effects_wall"].bind.assert_called_once_with(width=screen._lay_soon)

    def test_laid_again_it_keeps_the_tile_in_focus(self, up: SoundEffectsScreen) -> None:
        wall = up.ids["sound_effects_wall"]
        _press(up, KEY_RIGHT)
        wall.room = 500
        up._lay_the_wall()
        assert wall.hang.call_args.args[2].width == 500
        wall.bring_into_view.assert_called_with(1, at_once=True)
        wall.focus_tile.assert_called_with(1)
        _press(up, KEY_RIGHT)
        assert up._index == 2

    def test_with_no_width_yet_or_shut_it_is_not_laid(self, screen: SoundEffectsScreen) -> None:
        wall = screen.ids["sound_effects_wall"]
        screen._lay_the_wall()
        _open(screen)
        wall.room = 0
        screen._lay_the_wall()
        wall.hang.assert_not_called()

    def test_its_table_is_read_once(self, screen: SoundEffectsScreen) -> None:
        with patch.object(sound_effects_screen_module, "read_wall", return_value=_TILES) as read:
            _open(screen)
            _close(screen)
            _open(screen)
        read.assert_called_once_with(_WALL_FILE)

    def test_a_file_that_cannot_be_read_is_said_and_the_screen_still_closes(
        self, screen: SoundEffectsScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(
            sound_effects_screen_module, "read_wall", side_effect=SoundEffectsWallError("torn")
        ):
            _open(screen)
        screen._lay_the_wall()
        assert screen.count_text == "The sound effects could not be read."
        assert log_markers.SOUND_EFFECTS_NO_WALL.format(reason="torn") in loguru_sink
        screen.ids["sound_effects_wall"].hang.assert_not_called()
        _press(screen, KEY_DOWN, KEY_ENTER)
        _close(screen)
        screen._on_close_screen.assert_called_once_with()

    def test_when_it_is_up_it_says_so(self, up: SoundEffectsScreen, loguru_sink: list[str]) -> None:
        up.ids["sound_effects_wall"].hang.call_args.args[4]()
        line = log_markers.pattern(
            log_markers.SOUND_EFFECTS_WALL_UP, tiles="12", rows="3", width=str(_ROOM)
        )
        assert any(re.search(line, each) for each in loguru_sink)

    def test_off_the_window_it_is_taken_down_and_not_before(self, up: SoundEffectsScreen) -> None:
        wall = up.ids["sound_effects_wall"]
        with patch.object(ReaderScreen, "on_leave", create=True):
            up.on_leave()
            wall.clear.assert_not_called()
            _close(up)
            wall.clear.assert_not_called()
            up.on_leave()
        wall.clear.assert_called_once_with()


class TestTheFocus:
    def test_the_line_under_the_wall_says_what_is_in_focus(self, up: SoundEffectsScreen) -> None:
        assert (up.word_text, up.count_text) == ("CRASH", "lettered 170 times")
        assert up.story_text == "Lost in the Andes!, 1948"
        _press(up, KEY_RIGHT)
        assert up.word_text == "ZOW"

    def test_a_step_brings_the_tile_into_view_and_frames_it(self, up: SoundEffectsScreen) -> None:
        wall = up.ids["sound_effects_wall"]
        _press(up, KEY_DOWN)
        wall.bring_into_view.assert_called_with(4)
        wall.focus_tile.assert_called_with(4)

    def test_a_step_that_goes_nowhere_leaves_the_view_alone(self, up: SoundEffectsScreen) -> None:
        wall = up.ids["sound_effects_wall"]
        wall.bring_into_view.reset_mock()
        _press(up, KEY_UP)
        wall.bring_into_view.assert_not_called()

    def test_the_frame_is_off_while_the_keys_are_on_the_bar(self, up: SoundEffectsScreen) -> None:
        wall = up.ids["sound_effects_wall"]

        def go(*, to_the_bar: bool) -> Callable[[SoundEffectsScreen], None]:
            return lambda screen: setattr(screen, "_menu_mode", to_the_bar)

        with (
            patch.object(ActionBarNavMixin, "_enter_menu_mode", go(to_the_bar=True)),
            patch.object(ActionBarNavMixin, "_exit_menu_mode", go(to_the_bar=False)),
        ):
            up._enter_menu_mode()
            wall.focus_tile.assert_called_with(None)
            assert up.word_text == "CRASH"
            up._exit_menu_mode()
        wall.focus_tile.assert_called_with(0)


class TestOpeningAStory:
    def test_return_closes_the_wall_and_hands_the_story_and_its_page_on(
        self, up: SoundEffectsScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(sound_effects_screen_module, "Window"):
            _press(up, KEY_RIGHT, KEY_ENTER)
        up._on_close_screen.assert_called_once_with()
        up._on_open_story.assert_called_once_with(
            Titles.TRICK_OR_TREAT, ("31",), keyboard_initiated=True
        )
        line = log_markers.SOUND_EFFECTS_STORY_OPENING
        assert line.format(title="TRICK_OR_TREAT", page="31", word="ZOW") in loguru_sink

    def test_a_one_pager_has_no_page_to_offer(self, up: SoundEffectsScreen) -> None:
        with patch.object(sound_effects_screen_module, "Window"):
            _press(up, KEY_RIGHT, KEY_RIGHT, KEY_ENTER)
        up._on_open_story.assert_called_once_with(
            Titles.IF_THE_HAT_FITS, (), keyboard_initiated=True
        )

    def test_a_tap_is_the_focus_and_the_next_the_story(self, up: SoundEffectsScreen) -> None:
        on_tile = up.ids["sound_effects_wall"].hang.call_args.args[3]
        on_tile(1)
        assert up.word_text == "ZOW"
        up._on_open_story.assert_not_called()
        with patch.object(sound_effects_screen_module, "Window"):
            on_tile(1)
        up._on_open_story.assert_called_once_with(
            Titles.TRICK_OR_TREAT, ("31",), keyboard_initiated=False
        )
        on_tile(1)  # on its way off the window
        up._on_open_story.assert_called_once()

    def test_opened_next_it_is_on_the_same_tile_and_says_so(
        self, up: SoundEffectsScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(sound_effects_screen_module, "Window"):
            _press(up, KEY_RIGHT, KEY_ENTER)
        _open(up)
        up._lay_the_wall()
        assert up.word_text == "ZOW"
        assert log_markers.SOUND_EFFECTS_RESUMED.format(word="ZOW") in loguru_sink
        up.ids["sound_effects_wall"].bring_into_view.assert_called_with(1, at_once=True)

    def test_closed_by_the_bar_it_opens_on_its_first_tile(
        self, up: SoundEffectsScreen, loguru_sink: list[str]
    ) -> None:
        _press(up, KEY_RIGHT)
        _close(up)
        _open(up)
        up._lay_the_wall()
        assert up.word_text == "CRASH"
        assert not any("back on" in line for line in loguru_sink)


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
        font_manager, get_file, on_close, on_story = (MagicMock() for _ in range(4))
        with (
            patch.object(sound_effects_screen_module, "Builder") as builder,
            patch.object(sound_effects_screen_module, "SoundEffectsScreen") as screen_class,
        ):
            built = get_sound_effects_screen(
                "sound_effects", font_manager, get_file, on_close, on_story
            )
        builder.load_file.assert_called_once_with(str(_KV_FILE))
        screen_class.assert_called_once_with(
            font_manager, get_file, on_close, on_story, name="sound_effects"
        )
        assert built is screen_class.return_value
