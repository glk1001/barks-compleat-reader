"""Tests for the Ledger's screen widget: its frame, its keys and its log lines.

Kivy internals are patched out (the base screen's ``__init__`` injects a fake
``ids`` dict) so no ``.kv`` needs loading and no window is created.
"""
# ruff: noqa: SLF001

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, patch

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.fanta_comics_info import get_fanta_info
from barks_reader.core import log_markers
from barks_reader.core.image_selector import ImageInfo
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
        # The wallpaper's loader starts a thread for each picture: a mock stands in for it.
        patch.object(ledger_screen_module, "PanelTextureLoader"),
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
            font_manager=MagicMock(),
            image_selector=MagicMock(),
            on_close_screen=MagicMock(),
            on_open_story=MagicMock(),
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


def _kv_sums(rule_id: str) -> dict[str, str]:
    """Return what a rule of the kv file sets each name to, as it is written there."""
    return {each.name: each.value for each in _kv_rule(rule_id).properties.values()}


class TestThePages:
    """The kv file's sums, worked out as Kivy would: one page, or the spread's two."""

    BAR = 44.0
    CHAPTERS_HIGH = 250.0
    PAGE_WIDTH = 900.0
    PAGE_HEIGHT = PAGE_WIDTH * LedgerScreen.ASPECT_RATIO

    def _boxes(self, layout: str, width: float, height: float) -> SimpleNamespace:
        def work_out(text: str, **names: object) -> float:
            return eval(text, {"min": min, "max": max}, names)  # noqa: S307

        root = SimpleNamespace(
            layout_mode=layout,
            width=width,
            height=height,
            ASPECT_RATIO=LedgerScreen.ASPECT_RATIO,
            SPREAD_WIDTH_IN_PAGES=LedgerScreen.SPREAD_WIDTH_IN_PAGES,
        )
        bar = SimpleNamespace(height=self.BAR)
        of_the_screen = {
            each.name: each.value
            for _, rule in Parser(content=_KV_FILE.read_text(encoding="utf-8")).rules
            for each in rule.properties.values()
        }
        for name in ("pages_across", "page_width"):
            value = work_out(of_the_screen[name], self=root, ledger_action_bar=bar)
            setattr(root, name, value)

        page = SimpleNamespace(x=0.0, y=0.0)
        names = {"root": root, "ledger_page": page, "ledger_action_bar": bar}
        for name in ("width", "height"):
            setattr(page, name, work_out(_kv_sums("ledger_page")[name], **names))
        page.right, page.top = page.width, page.height

        chapters = SimpleNamespace(height=self.CHAPTERS_HIGH)
        for name in ("width", "x", "top"):
            setattr(chapters, name, work_out(_kv_sums("ledger_chapters")[name], **names))
        chapters.y = chapters.top - chapters.height

        sums = SimpleNamespace()
        names |= {"self": sums, "ledger_chapters": chapters}
        for name in ("width", "height", "x", "y"):
            setattr(sums, name, work_out(_kv_sums("ledger_sums")[name], **names))
        return SimpleNamespace(page=page, chapters=chapters, sums=sums)

    def test_on_one_page_the_sums_are_under_the_chapters(self) -> None:
        boxes = self._boxes("single", 2 * self.PAGE_WIDTH, self.PAGE_HEIGHT + self.BAR)
        assert boxes.page.width == self.PAGE_WIDTH
        assert boxes.chapters.width == boxes.sums.width == self.PAGE_WIDTH
        assert boxes.chapters.x == boxes.sums.x == boxes.page.x
        assert boxes.sums.y == boxes.page.y
        assert boxes.sums.y + boxes.sums.height == boxes.chapters.y

    def test_on_the_spread_the_sums_have_the_right_page_from_top_to_foot(self) -> None:
        boxes = self._boxes("spread", 2 * self.PAGE_WIDTH, self.PAGE_HEIGHT + self.BAR)
        assert boxes.page.width == SPREAD_WIDTH_IN_PAGES * self.PAGE_WIDTH
        assert boxes.chapters.width == boxes.sums.width == self.PAGE_WIDTH
        assert boxes.chapters.x == boxes.page.x
        assert boxes.sums.x + boxes.sums.width == boxes.page.right
        assert boxes.sums.x >= boxes.chapters.x + boxes.chapters.width
        assert boxes.sums.y == boxes.page.y
        assert boxes.sums.height == self.PAGE_HEIGHT

    def test_a_pair_wider_than_the_window_is_made_to_fit_it(self) -> None:
        boxes = self._boxes("spread", self.PAGE_WIDTH, 2 * self.PAGE_HEIGHT)
        assert boxes.page.width == self.PAGE_WIDTH


class TestTheBar:
    def test_its_title_is_the_tree_nodes_name(self, screen: LedgerScreen) -> None:
        title = _open(screen)
        title.assert_called_once_with(screen._font_manager, LEDGER_NODE_TEXT)
        assert screen.action_bar_title == "t"

    def test_the_bar_is_as_wide_as_the_pages_under_it(self) -> None:
        """One page's width, and on the spread the pair's."""
        assert _kv_sums("ledger_action_bar")["width"] == "ledger_page.width"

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


PICTURE = ImageInfo(Path("panels/Frozen Gold/021-3.png"), Titles.FROZEN_GOLD)


class TestTheWallpaper:
    """The picture behind both pages of the two-page spread."""

    @pytest.fixture
    def hung(self, screen: LedgerScreen) -> LedgerScreen:
        """Return a screen on the spread whose selector picks the one picture always."""
        self._picks(screen).return_value = PICTURE
        screen.pages_across = SPREAD_WIDTH_IN_PAGES
        return screen

    @staticmethod
    def _picks(screen: LedgerScreen) -> MagicMock:
        return cast("MagicMock", screen._image_selector).get_random_image

    @staticmethod
    def _loader(screen: LedgerScreen) -> MagicMock:
        return cast("MagicMock", screen._wallpaper_loader)

    def _put_up(self, screen: LedgerScreen, texture: object, error: Exception | None) -> None:
        self._loader(screen).load_texture.call_args.args[1](texture, error)

    def _stories_picked_from(self, screen: LedgerScreen) -> set[Titles]:
        (stories,) = self._picks(screen).call_args.args
        return {story.comic_book_info.title for story in stories}

    def test_the_kv_file_hangs_it_under_both_pages_on_the_spread_alone(self) -> None:
        ids = [child.id for child in _kv_rule("ledger_page").children]
        assert ids.index("ledger_wallpaper") < ids.index("ledger_chapters")
        assert ids.index("ledger_wallpaper") < ids.index("ledger_sums")
        sums = _kv_sums("ledger_wallpaper")
        assert sums["pos"] == "ledger_page.pos"
        assert sums["size"].startswith("ledger_page.width, ")
        for texture, pages, shown in ((object(), 2, 0.5), (None, 2, 0), (object(), 1, 0)):
            root = SimpleNamespace(
                wallpaper_texture=texture,
                pages_across=pages,
                WALLPAPER_OPACITY=LedgerScreen.WALLPAPER_OPACITY,
            )
            assert eval(sums["opacity"], {"root": root}) == shown  # noqa: S307

    def test_a_veil_over_it_on_the_sums_page_lets_a_little_through(self) -> None:
        ids = [child.id for child in _kv_rule("ledger_page").children]
        assert ids.index("ledger_wallpaper") < ids.index("ledger_veil") < ids.index("ledger_sums")
        veil = _kv_sums("ledger_veil")
        names = {
            "root": SimpleNamespace(
                page_width=900.0, SUMS_VEIL_OPACITY=LedgerScreen.SUMS_VEIL_OPACITY
            ),
            "ledger_page": SimpleNamespace(x=10.0, y=20.0),
        }
        for wallpaper_opacity, veiled in ((0.5, LedgerScreen.SUMS_VEIL_OPACITY), (0, 0)):
            wallpaper = SimpleNamespace(height=1300.0, opacity=wallpaper_opacity)
            names["ledger_wallpaper"] = wallpaper
            assert eval(veil["opacity"], names) == veiled  # noqa: S307
            # The right page, and none of the left.
            assert eval(veil["pos"], names) == (910.0, 20.0)  # noqa: S307
            assert eval(veil["size"], names) == (900.0, 1300.0)  # noqa: S307
        assert 0.5 < LedgerScreen.SUMS_VEIL_OPACITY < 1  # noqa: PLR2004

    def test_a_chapters_is_from_one_of_its_stories(
        self, hung: LedgerScreen, loguru_sink: list[str]
    ) -> None:
        _open(hung)
        chapter = ledger_chapters()[0]
        assert self._stories_picked_from(hung) == {
            row.title for row in chapter.rows if get_fanta_info(row.title) is not None
        }
        assert (
            f'Ledger: the wallpaper for "{chapter.name}" is "021-3.png" from "FROZEN_GOLD".'
            in loguru_sink
        )
        assert hung.wallpaper_texture is None  # nothing is up until it has been loaded
        texture = MagicMock(name="texture")
        self._put_up(hung, texture, None)
        assert hung.wallpaper_texture is texture
        up = f'Ledger: the wallpaper for "{chapter.name}" is up: "021-3.png", loaded in '
        assert any(line.startswith(up) for line in loguru_sink)

    def test_a_sums_is_from_its_own_story(self, hung: LedgerScreen) -> None:
        _open(hung)
        hung._handle_reading_key(KEY_ENTER)
        assert self._stories_picked_from(hung) == {ledger_chapters()[0].rows[0].title}
        assert self._picks(hung).call_count == 1 + 1

    def test_the_next_sum_of_the_same_story_keeps_the_one_that_is_up(
        self, hung: LedgerScreen
    ) -> None:
        chapters = ledger_chapters()
        chapter, at = next(
            (c, i)
            for c, chapter in enumerate(chapters)
            for i in range(len(chapter.rows) - 1)
            if chapter.rows[i].title == chapter.rows[i + 1].title
        )
        _open(hung)
        assert hung._cursor is not None
        hung._cursor.choose_chapter(chapter)
        hung._cursor.choose_sum(at)
        hung._show_the_focus()
        picked = self._picks(hung).call_count
        hung._handle_reading_key(KEY_DOWN)
        assert hung._cursor.sum_index == at + 1
        assert self._picks(hung).call_count == picked

    def test_out_of_the_sums_it_stays_and_the_next_chapter_has_another(
        self, hung: LedgerScreen
    ) -> None:
        _open(hung)
        hung._handle_reading_key(KEY_ENTER)
        picked = self._picks(hung).call_count
        hung._handle_reading_key(KEY_ESCAPE)
        assert self._picks(hung).call_count == picked
        hung._handle_reading_key(KEY_DOWN)
        assert self._picks(hung).call_count == picked + 1

    def test_one_page_has_none(self, screen: LedgerScreen) -> None:
        _open(screen)
        screen._handle_reading_key(KEY_ENTER)
        self._picks(screen).assert_not_called()
        self._loader(screen).load_texture.assert_not_called()

    def test_a_change_of_layout_hangs_it_or_takes_it_down(self, hung: LedgerScreen) -> None:
        _open(hung)
        self._put_up(hung, MagicMock(name="texture"), None)
        hung.pages_across = 1
        assert hung.wallpaper_texture is None
        picked = self._picks(hung).call_count
        hung.pages_across = SPREAD_WIDTH_IN_PAGES
        assert self._picks(hung).call_count == picked + 1

    def test_a_picture_that_cannot_be_loaded_is_logged_and_the_one_up_stays(
        self, hung: LedgerScreen, loguru_sink: list[str]
    ) -> None:
        _open(hung)
        up = MagicMock(name="the one up")
        self._put_up(hung, up, None)
        hung._handle_reading_key(KEY_DOWN)
        self._put_up(hung, None, OSError("gone"))
        assert hung.wallpaper_texture is up
        assert f'Could not load image "{PICTURE.filename}": gone' in loguru_sink

    def test_closing_drops_a_load_on_its_way_and_leaving_lets_the_picture_go(
        self, hung: LedgerScreen
    ) -> None:
        hung.name = "ledger"
        _open(hung)
        self._put_up(hung, MagicMock(name="texture"), None)
        with patch.object(ledger_screen_module, "Window"):
            hung.close()
        self._loader(hung).cancel.assert_called_once_with()
        assert hung.wallpaper_texture is not None  # still drawn while the screens change
        hung.on_leave()
        assert hung.wallpaper_texture is None


class TestTheFactory:
    def test_it_loads_the_kv_file_and_builds_the_screen_under_its_name(self) -> None:
        font_manager, selector, on_close, on_story = (MagicMock() for _ in range(4))
        with (
            patch.object(ledger_screen_module, "Builder") as builder,
            patch.object(ledger_screen_module, "LedgerScreen") as screen_class,
        ):
            built = get_ledger_screen("ledger", font_manager, selector, on_close, on_story)
        builder.load_file.assert_called_once_with(str(_KV_FILE))
        screen_class.assert_called_once_with(
            font_manager, selector, on_close, on_story, name="ledger"
        )
        assert built is screen_class.return_value
