"""Tests for the Ledger's screen widget: its frame, its keys and its log lines.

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
from barks_reader.core.ledger import ledger_chapters
from barks_reader.core.main_layout import SPREAD_WIDTH_IN_PAGES
from barks_reader.core.reader_consts_and_types import LEDGER_NODE_TEXT
from barks_reader.ui import ledger_screen as ledger_screen_module
from barks_reader.ui.ledger_panels import LedgerChaptersPanel, LedgerSumRow, LedgerSumsPanel
from barks_reader.ui.ledger_screen import LedgerScreen, get_ledger_screen
from barks_reader.ui.reader_keyboard_nav import ActionBarNavMixin
from barks_reader.ui.reader_screens import ReaderScreen
from kivy.lang.parser import Parser

if TYPE_CHECKING:
    from collections.abc import Iterator

    from kivy.lang.parser import ParserRule

_KV_FILE = Path(ledger_screen_module.__file__).with_suffix(".kv")


@pytest.fixture
def screen() -> Iterator[LedgerScreen]:
    with (
        patch.object(ReaderScreen, "__init__", autospec=True) as mock_screen_init,
        patch.object(LedgerScreen, "_setup_action_bar_nav") as setup_nav,
    ):

        def side_effect(instance: LedgerScreen, **_kwargs: object) -> None:
            instance.ids = {
                "close_button": MagicMock(),
                "ledger_action_bar": MagicMock(),
                "ledger_chapters": LedgerChaptersPanel(),
                "ledger_sums": LedgerSumsPanel(),
            }

        mock_screen_init.side_effect = side_effect
        built = LedgerScreen(
            font_manager=MagicMock(), on_close_screen=MagicMock(), on_open_story=MagicMock()
        )
        setup_nav.assert_called_once_with([built.ids["close_button"]])
        built._menu_mode = False
        yield built


def _open(screen: LedgerScreen) -> MagicMock:
    with (
        patch.object(ledger_screen_module, "get_action_bar_title", return_value="t") as title,
        patch.object(ledger_screen_module, "Window"),
    ):
        screen.open()
    return title


def _kv_rule(rule_id: str) -> ParserRule:
    """Return the rule of the Ledger's kv file with the given id."""

    def find(rule: ParserRule) -> ParserRule | None:
        if rule.id == rule_id:
            return rule
        return next(filter(None, map(find, rule.children)), None)

    parser = Parser(content=_KV_FILE.read_text(encoding="utf-8"), filename=str(_KV_FILE))
    return next(filter(None, (find(rule) for _, rule in parser.rules)))


class TestTheBar:
    def test_its_title_is_the_tree_nodes_name(self, screen: LedgerScreen) -> None:
        title = _open(screen)
        title.assert_called_once_with(screen._font_manager, LEDGER_NODE_TEXT)
        assert screen.action_bar_title == "t"

    def test_the_bar_is_as_wide_as_the_spread(self) -> None:
        """The kv file widens the bar by the spread's own width in pages, not a copy of it."""
        assert LedgerScreen.SPREAD_WIDTH_IN_PAGES == SPREAD_WIDTH_IN_PAGES

    def test_the_bar_takes_the_window_drag(self, screen: LedgerScreen) -> None:
        assert screen.drag_region is screen.ids["ledger_action_bar"].drag_region

    def test_close_acts_on_release_as_the_readers_bar_buttons_do(self) -> None:
        """So the screen does not change under a held press, which can slide off to cancel."""
        button = _kv_rule("close_button")
        assert {handler.name for handler in button.handlers} == {"on_release"}

    def test_the_kv_file_names_the_widgets_the_screen_reads(self) -> None:
        for rule_id in (
            "ledger_page",
            "ledger_chapters",
            "ledger_sums",
            "ledger_action_bar",
            "back_button",
            "close_button",
        ):
            assert _kv_rule(rule_id).id == rule_id


class TestKeyboard:
    def test_escape_reaches_the_action_bar_as_in_the_readers(self, screen: LedgerScreen) -> None:
        """Escape lands on the Close button; Return there closes."""
        _open(screen)
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            assert screen._handle_reading_key(KEY_ESCAPE)
        mock_menu.assert_called_once_with()
        screen._on_close_screen.assert_not_called()

    @pytest.mark.parametrize("key", [KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN, KEY_ENTER])
    def test_the_arrows_and_return_neither_close_nor_reach_the_bar(
        self, screen: LedgerScreen, key: int
    ) -> None:
        """They are the page's: By the Numbers' Left and Up would take them from it."""
        _open(screen)
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            assert screen._handle_reading_key(key)
        mock_menu.assert_not_called()
        screen._on_close_screen.assert_not_called()

    def test_a_key_the_page_has_no_use_for_is_left_alone(self, screen: LedgerScreen) -> None:
        _open(screen)
        assert not screen._handle_reading_key(ord("x"))

    def test_a_key_before_the_first_open_is_left_alone(self, screen: LedgerScreen) -> None:
        assert not screen._handle_reading_key(KEY_ENTER)

    def test_a_key_goes_to_the_menu_while_it_is_open(self, screen: LedgerScreen) -> None:
        screen._menu_mode = True
        with (
            patch.object(screen, "_handle_menu_key", return_value=True) as menu_key,
            patch.object(screen, "_handle_reading_key") as reading_key,
        ):
            assert screen._on_key_down(None, KEY_ENTER, 0, "", [])
        menu_key.assert_called_once_with(KEY_ENTER)
        reading_key.assert_not_called()

    def test_a_key_goes_to_the_page_while_the_menu_is_shut(self, screen: LedgerScreen) -> None:
        with patch.object(screen, "_handle_reading_key", return_value=False) as reading_key:
            assert not screen._on_key_down(None, KEY_LEFT, 0, "", [])
        reading_key.assert_called_once_with(KEY_LEFT)


class TestLifecycle:
    def test_opening_takes_the_keys(self, screen: LedgerScreen) -> None:
        with (
            patch.object(ledger_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(ledger_screen_module, "Window") as mock_window,
        ):
            screen.open()
        mock_window.bind.assert_called_once_with(on_key_down=screen._on_key_down)

    def test_opening_rebinds_rather_than_double_binding(self, screen: LedgerScreen) -> None:
        with (
            patch.object(ledger_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(ledger_screen_module, "Window") as mock_window,
        ):
            screen.open()
            screen.open()
        assert mock_window.unbind.call_count == mock_window.bind.call_count

    def test_closing_gives_the_keys_up_and_hands_the_window_back(
        self, screen: LedgerScreen
    ) -> None:
        with patch.object(ledger_screen_module, "Window") as mock_window:
            screen.close()
        mock_window.unbind.assert_called_once_with(on_key_down=screen._on_key_down)
        screen._on_close_screen.assert_called_once_with()

    @pytest.mark.parametrize("in_the_menu", [True, False])
    def test_closing_from_the_menu_leaves_the_menu_first(
        self, screen: LedgerScreen, in_the_menu: bool
    ) -> None:
        """Left in menu mode, the bar would come back focused the next time it opened."""
        screen._menu_mode = in_the_menu
        with (
            patch.object(ledger_screen_module, "Window"),
            patch.object(screen, "_exit_menu_mode") as exit_menu,
        ):
            screen.close()
        assert exit_menu.call_count == in_the_menu
        screen._on_close_screen.assert_called_once_with()


class TestMarkers:
    def test_open_and_close_log(self, screen: LedgerScreen, loguru_sink: list[str]) -> None:
        _open(screen)
        assert log_markers.LEDGER_OPENED in loguru_sink
        assert log_markers.LEDGER_CLOSING not in loguru_sink
        with patch.object(ledger_screen_module, "Window"):
            screen.close()
        assert log_markers.LEDGER_CLOSING in loguru_sink


CHAPTERS = ledger_chapters()


def _keys(screen: LedgerScreen, *keys: int) -> None:
    for key in keys:
        assert screen._handle_reading_key(key)


def _sums(screen: LedgerScreen) -> list[LedgerSumRow]:
    return screen.ids["ledger_sums"].rows


class TestThePage:
    def test_it_opens_on_the_first_chapter(
        self, screen: LedgerScreen, loguru_sink: list[str]
    ) -> None:
        _open(screen)
        assert [row.text for row in screen.ids["ledger_chapters"].rows] == [
            chapter.name for chapter in CHAPTERS
        ]
        assert [row.text for row in _sums(screen)] == [row.thing for row in CHAPTERS[0].rows]
        assert any('Ledger: showing "Scrooge\'s Fortune", 38 sums' in m for m in loguru_sink)
        assert not screen.can_go_back

    def test_the_sums_shown_follow_the_chapters(self, screen: LedgerScreen) -> None:
        _open(screen)
        _keys(screen, KEY_DOWN)
        assert [row.text for row in _sums(screen)] == [row.thing for row in CHAPTERS[1].rows]

    def test_a_chapter_come_back_to_is_not_made_again(self, screen: LedgerScreen) -> None:
        _open(screen)
        first = _sums(screen)
        _keys(screen, KEY_DOWN, KEY_UP)
        assert _sums(screen) is first

    def test_back_is_lit_only_in_the_sums(
        self, screen: LedgerScreen, loguru_sink: list[str]
    ) -> None:
        _open(screen)
        screen.go_back()  # greyed: nothing to go back out of
        assert not any("out of the sums" in m for m in loguru_sink)
        _keys(screen, KEY_ENTER)
        assert screen.can_go_back
        assert 'Ledger: into the sums of "Scrooge\'s Fortune".' in loguru_sink
        screen.go_back()
        assert not screen.can_go_back
        assert 'Ledger: out of the sums of "Scrooge\'s Fortune".' in loguru_sink

    @pytest.mark.parametrize("menu", ["_enter_menu_mode", "_exit_menu_mode"])
    def test_the_chapters_have_the_ring_just_while_the_bar_has_not(
        self, screen: LedgerScreen, menu: str
    ) -> None:
        _open(screen)
        entering = menu == "_enter_menu_mode"

        def mixins(instance: LedgerScreen) -> None:
            instance._menu_mode = entering

        with (
            patch.object(ActionBarNavMixin, menu, autospec=True, side_effect=mixins),
            patch.object(screen.ids["ledger_chapters"], "light") as light,
        ):
            getattr(screen, menu)()
        light.assert_called_once_with(0, has_the_keys=not entering)

    def test_the_rows_go_once_the_screen_is_off_the_window(self, screen: LedgerScreen) -> None:
        _open(screen)
        with patch.object(ReaderScreen, "on_leave"):
            screen.on_leave()
            assert _sums(screen)  # still open: another screen's switch, not a close
            with patch.object(ledger_screen_module, "Window"):
                screen.close()
            assert _sums(screen)
            screen.on_leave()
        assert _sums(screen) == []


class TestOpeningAStory:
    def test_return_on_a_sum_closes_and_offers_its_page(
        self, screen: LedgerScreen, loguru_sink: list[str]
    ) -> None:
        _open(screen)
        _keys(screen, KEY_DOWN, KEY_ENTER, KEY_DOWN)
        row = CHAPTERS[1].rows[1]
        with patch.object(ledger_screen_module, "Window"):
            _keys(screen, KEY_ENTER)
        screen._on_close_screen.assert_called_once_with()
        screen._on_open_story.assert_called_once_with(
            row.title, (row.page,), keyboard_initiated=True
        )
        said = f'Ledger: opening "{row.title.name}" at page "{row.page}" from "Wages".'
        assert said in loguru_sink

    def test_a_one_pager_is_opened_with_no_page(self, screen: LedgerScreen) -> None:
        _open(screen)
        prices = next(i for i, chapter in enumerate(CHAPTERS) if chapter.name == "Prices")
        index = next(i for i, row in enumerate(CHAPTERS[prices].rows) if row.page is None)
        with patch.object(ledger_screen_module, "Window"):
            screen._on_chapter_pressed(prices)
            screen._on_sum_pressed(index)
        screen._on_open_story.assert_called_once_with(
            CHAPTERS[prices].rows[index].title, (), keyboard_initiated=False
        )

    @pytest.mark.parametrize("by_keyboard", [True, False])
    def test_it_opens_next_on_that_sum(
        self, screen: LedgerScreen, loguru_sink: list[str], by_keyboard: bool
    ) -> None:
        """With the ring on it when the keys chose it; a tap's row is only in view."""
        _open(screen)
        with patch.object(ledger_screen_module, "Window"):
            if by_keyboard:
                _keys(screen, KEY_ENTER, KEY_DOWN, KEY_DOWN, KEY_ENTER)
            else:
                screen._on_sum_pressed(2)
        with patch.object(screen.ids["ledger_sums"], "bring_into_view") as into_view:
            _open(screen)
        into_view.assert_called_once_with(2)
        assert screen._cursor is not None
        assert screen._cursor.sum_index == (2 if by_keyboard else None)
        assert 'Ledger: back on sum 3 of "Scrooge\'s Fortune".' in loguru_sink

    def test_closed_by_the_bar_it_opens_next_on_the_first_chapter(
        self, screen: LedgerScreen
    ) -> None:
        _open(screen)
        _keys(screen, KEY_DOWN, KEY_ENTER)
        with patch.object(ledger_screen_module, "Window"):
            screen.close()
        _open(screen)
        assert screen._cursor is not None
        assert (screen._cursor.chapter_index, screen._cursor.sum_index) == (0, None)


class TestTouch:
    def test_a_touch_closes_an_open_menu_and_reaches_the_page(self, screen: LedgerScreen) -> None:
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
        font_manager, on_close, on_story = MagicMock(), MagicMock(), MagicMock()
        with (
            patch.object(ledger_screen_module, "Builder") as builder,
            patch.object(ledger_screen_module, "LedgerScreen") as screen_class,
        ):
            built = get_ledger_screen("ledger", font_manager, on_close, on_story)
        builder.load_file.assert_called_once_with(str(_KV_FILE))
        screen_class.assert_called_once_with(font_manager, on_close, on_story, name="ledger")
        assert built is screen_class.return_value
