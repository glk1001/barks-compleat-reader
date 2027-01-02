"""Tests for the screen a wall of pictures is on: its wall, its keys and its log lines.

Kivy internals are patched out (the base screen's ``__init__`` injects a fake
``ids`` dict) so no ``.kv`` needs loading and no window is created.
"""
# ruff: noqa: PLR2004, SLF001

from __future__ import annotations

import re
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, call, patch

import pytest
from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import Titles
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
from barks_reader.core.main_layout import SPREAD_WIDTH_IN_PAGES, MainLayoutMode
from barks_reader.core.reader_consts_and_types import SOUND_EFFECTS_NODE_TEXT
from barks_reader.core.sound_effects import SOUND_EFFECTS_WALL, SoundEffectTile
from barks_reader.core.wall_file import WallFileError
from barks_reader.core.wall_panels import LoadedPanel, PageView
from barks_reader.core.wall_shapes import WallShapes
from barks_reader.ui import wall_screen as wall_screen_module
from barks_reader.ui.reader_keyboard_nav import ActionBarNavMixin
from barks_reader.ui.reader_screens import ReaderScreen
from barks_reader.ui.wall_screen import (
    WallChipButton,
    WallScreen,
    WallWordsButton,
    get_wall_screen,
)
from kivy.lang.parser import Parser
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterator

    from barks_reader.core.wall import Wall
    from kivy.lang.parser import ParserRule

_KV_FILE = Path(wall_screen_module.__file__).with_suffix(".kv")
_WALL_FILE = Path("wall.zip")
_TILES = tuple(
    SoundEffectTile(word, count, (), title, page, 1, "010", 1, f"tiles/{word}.jpg", 1.5)
    for word, count, title, page in (
        ("CRASH", 170, Titles.LOST_IN_THE_ANDES, "7"),
        ("ZOW", 169, Titles.TRICK_OR_TREAT, "31"),
        ("BAM", 167, Titles.IF_THE_HAT_FITS, None),
        *((f"W{i}", 1, Titles.TRICK_OR_TREAT, "3") for i in range(9)),
    )
)
# As its file is read.
_WALL = replace(SOUND_EFFECTS_WALL, read=lambda _file: _TILES)
_SHAPE = ((0.1, 0.1), (0.5, 0.1), (0.3, 0.4))
_SHAPED_WALL = replace(
    _WALL, ground="#3c4a56", shapes=WallShapes(lambda _tile: _SHAPE, lambda _tile: None)
)
# Four tiles of these to a row.
_ROOM = 800
_PANEL_ROOM = (600, 500)
_PICTURE = Image.new("RGBA", (600, 400))
_KEY_TAB = 9
_WALLPAPER = ImageInfo(filename=Path("021-3.png"), from_title=Titles.LOST_IN_THE_ANDES)


@contextmanager
def _built(wall: Wall[Any], *buttons: str) -> Generator[WallScreen]:
    """Make the screen of a wall, whose bar is to have the buttons named."""
    neighbors_button = MagicMock()
    with (
        patch.object(ReaderScreen, "__init__", autospec=True) as mock_screen_init,
        patch.object(WallScreen, "_setup_action_bar_nav") as setup_nav,
        patch.object(wall_screen_module, "Clock"),
        patch.object(wall_screen_module, "WallPanelLoader"),
        patch.object(wall_screen_module, "PanelTextureLoader"),
        patch.object(wall_screen_module, "pil_to_texture", side_effect=lambda pil: f"t{pil.size}"),
    ):

        def side_effect(instance: WallScreen, **_kwargs: object) -> None:
            instance.ids = {
                "stories_button": MagicMock(),
                "read_button": MagicMock(),
                "neighbors_button": neighbors_button,
                "order_button": MagicMock(),
                "close_button": MagicMock(),
                "wall_action_bar": MagicMock(),
                "wall": MagicMock(room=_ROOM),
                "wall_panel_room": MagicMock(width=_PANEL_ROOM[0], height=_PANEL_ROOM[1]),
            }

        mock_screen_init.side_effect = side_effect
        built = WallScreen(
            wall,
            font_manager=MagicMock(),
            image_selector=MagicMock(),
            get_wall_file=MagicMock(return_value=_WALL_FILE),
            panels=MagicMock(),
            on_close_screen=MagicMock(),
            on_open_story=MagicMock(),
            on_open_tag=MagicMock(),
            on_read_page=MagicMock(),
        )
        taken_out = neighbors_button.parent.remove_widget.call_args_list
        assert taken_out == ([] if "neighbors_button" in buttons else [call(neighbors_button)])
        on_the_bar = [built.ids[button] for button in buttons]
        last = len(buttons) - 1
        setup_nav.assert_called_once_with(on_the_bar, default_focus_idx=last)
        # What the set-up that is patched out leaves.
        ActionBarNavMixin._setup_action_bar_nav(built, on_the_bar, default_focus_idx=last)
        yield built


@pytest.fixture
def screen() -> Iterator[WallScreen]:
    with _built(_WALL, "order_button", "close_button") as built:
        yield built


@pytest.fixture
def shaped() -> Iterator[WallScreen]:
    """Return the screen of a wall whose tiles have shapes, opened, its wall laid."""
    with _built(_SHAPED_WALL, "neighbors_button", "order_button", "close_button") as built:
        _open(built)
        built._lay_the_wall()
        yield built


@pytest.fixture
def up(screen: WallScreen) -> WallScreen:
    """Return the screen opened, with its wall laid and its first tile's panel up."""
    _open(screen)
    screen._lay_the_wall()
    _rest_and_hand_over(screen)
    return screen


def _lay_out(screen: WallScreen, mode: MainLayoutMode) -> None:
    """Change the layout. Kivy calls the handler itself, but not with its ``__init__`` patched."""
    screen.layout_mode = mode.value
    screen.on_layout_mode(screen, mode.value)


def _rest(screen: WallScreen) -> None:
    """Let the time the focus must rest run out, as the clock would."""
    screen._load_the_panel()


def _hand_over(
    screen: WallScreen, picture: Image.Image | None = _PICTURE, *, is_whole: bool = True
) -> None:
    """Hand the panel last asked for back, as the loader would."""
    screen._panel_loader.load.call_args.args[3](LoadedPanel(picture, is_whole=is_whole))


def _rest_and_hand_over(screen: WallScreen) -> None:
    _rest(screen)
    _hand_over(screen)


def _press(screen: WallScreen, *keys: int) -> None:
    for key in keys:
        assert screen._on_key_down(None, key, 0, "", [])


def _close(screen: WallScreen) -> None:
    with patch.object(wall_screen_module, "Window"):
        screen.close()


def _open(screen: WallScreen) -> MagicMock:
    with (
        patch.object(wall_screen_module, "get_action_bar_title", return_value="t") as title,
        patch.object(wall_screen_module, "Window"),
    ):
        screen.open()
    return title


@contextmanager
def _reading(screen: WallScreen, **read: Any) -> Generator[MagicMock]:  # noqa: ANN401
    """Give the screen a wall whose file is read as a mock made with `read` says."""
    reader = MagicMock(**read)
    with patch.object(screen, "_of", replace(_WALL, read=reader)):
        yield reader


def _kv_rule(rule_id: str) -> ParserRule:
    """Return the rule of the walls' kv file with the given id."""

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
    PAGE_WIDTH = 900.0
    PAGE_HEIGHT = PAGE_WIDTH * WallScreen.ASPECT_RATIO

    def _boxes(self, layout: str, width: float, height: float) -> SimpleNamespace:
        root = SimpleNamespace(
            layout_mode=layout,
            width=width,
            height=height,
            ASPECT_RATIO=WallScreen.ASPECT_RATIO,
            SPREAD_WIDTH_IN_PAGES=WallScreen.SPREAD_WIDTH_IN_PAGES,
            ASIDE_SHARE=WallScreen.ASIDE_SHARE,
        )
        names: dict[str, object] = {
            "root": root,
            "wall_action_bar": SimpleNamespace(height=self.BAR),
        }

        def work_out(box: SimpleNamespace, sums: dict[str, str], *order: str) -> None:
            known = {"min": min, "max": max, "round": round, "dp": float}
            for name in order:
                value = eval(sums[name], known, {**names, "self": box})  # noqa: S307
                setattr(box, name, value)

        of_the_screen = {
            each.name: each.value
            for _, rule in Parser(content=_KV_FILE.read_text(encoding="utf-8")).rules
            for each in rule.properties.values()
        }
        work_out(root, of_the_screen, "pages_across", "page_width")
        work_out(root, of_the_screen, "name_font_size", "words_font_size")
        page = names["wall_page"] = SimpleNamespace(x=0.0, y=0.0)
        work_out(page, _kv_sums("wall_page"), "width", "height")
        page.right, page.top = page.width, page.height
        page.pos = (page.x, page.y)

        def has_edges(box: SimpleNamespace) -> SimpleNamespace:
            box.right, box.top = box.x + box.width, box.y + box.height
            box.center_x, box.center_y = box.x + box.width / 2, box.y + box.height / 2
            return box

        aside = names["wall_aside"] = SimpleNamespace()
        work_out(aside, _kv_sums("wall_aside"), "width", "height", "x", "y")
        has_edges(aside)
        wall = SimpleNamespace()
        work_out(wall, _kv_sums("wall"), "x", "y", "width", "height")
        room = names["wall_panel_room"] = SimpleNamespace()
        work_out(room, _kv_sums("wall_panel_room"), "width", "x", "y", "height")
        has_edges(room)
        words = names["wall_panel_words"] = SimpleNamespace(minimum_height=100.0)
        work_out(words, _kv_sums("wall_panel_words"), "x", "width", "height", "y")
        has_edges(words)
        button = names["read_button"] = SimpleNamespace(width=130.0, height=26.0)
        work_out(button, _kv_sums("read_button"), "x", "y")
        has_edges(button)
        stories = SimpleNamespace(width=90.0, height=26.0)
        work_out(stories, _kv_sums("stories_button"), "x", "y")
        # As wide or as tall as its room lets it be.
        root.panel_texture = "a texture"
        panel = SimpleNamespace(width=room.width, height=room.height)
        work_out(panel, _kv_sums("wall_panel"), "x", "y", "opacity")
        return SimpleNamespace(
            page=page,
            font_sizes=(root.name_font_size, root.words_font_size),
            aside=aside,
            wall=has_edges(wall),
            room=room,
            words=words,
            button=button,
            stories=has_edges(stories),
            panel=has_edges(panel),
        )

    def _on_one_page(self) -> SimpleNamespace:
        return self._boxes("single", 2 * self.PAGE_WIDTH, self.PAGE_HEIGHT + self.BAR)

    def _on_the_spread(self) -> SimpleNamespace:
        return self._boxes("spread", 2 * self.PAGE_WIDTH, self.PAGE_HEIGHT + self.BAR)

    def test_on_one_page_the_wall_has_the_top_two_thirds(self) -> None:
        boxes = self._on_one_page()
        assert boxes.page.width == self.PAGE_WIDTH
        assert boxes.wall.right == boxes.page.right
        assert boxes.wall.top == self.PAGE_HEIGHT
        assert boxes.wall.height == pytest.approx(self.PAGE_HEIGHT * 2 / 3)

    def test_on_one_page_the_panel_is_at_the_foot_with_its_words_beside_it(self) -> None:
        boxes = self._on_one_page()
        assert (boxes.aside.x, boxes.aside.y) == (boxes.page.x, boxes.page.y)
        assert boxes.aside.top == boxes.wall.y
        assert boxes.page.x < boxes.panel.x
        assert boxes.panel.right < boxes.words.x
        assert boxes.words.right < boxes.page.right
        assert boxes.page.y < boxes.panel.y
        assert boxes.panel.top < boxes.wall.y
        # The words and the button under them are in the middle, together.
        assert boxes.button.top < boxes.words.y
        below, above = boxes.button.y - boxes.aside.y, boxes.aside.top - boxes.words.top
        assert below == pytest.approx(above, abs=1)
        assert boxes.button.center_x == pytest.approx(boxes.words.center_x, abs=1)
        # The other is under that one, and not off the page.
        assert boxes.page.y < boxes.stories.y
        assert boxes.stories.top < boxes.button.y
        assert boxes.stories.center_x == pytest.approx(boxes.words.center_x, abs=1)

    def test_on_the_spread_the_wall_has_the_left_page_from_top_to_foot(self) -> None:
        boxes = self._on_the_spread()
        assert boxes.page.width == SPREAD_WIDTH_IN_PAGES * self.PAGE_WIDTH
        assert boxes.wall.right == self.PAGE_WIDTH == boxes.aside.x
        assert (boxes.wall.y, boxes.wall.height) == (boxes.page.y, self.PAGE_HEIGHT)

    def test_on_the_spread_the_panel_has_the_right_page_and_its_words_are_under_it(self) -> None:
        boxes = self._on_the_spread()
        assert boxes.panel.opacity == 1
        assert (boxes.aside.right, boxes.aside.top) == (boxes.page.right, self.PAGE_HEIGHT)
        assert boxes.room.x > self.PAGE_WIDTH
        assert boxes.room.right < boxes.page.right
        assert boxes.room.top < self.PAGE_HEIGHT
        assert boxes.panel.center_x == pytest.approx(boxes.room.center_x, abs=1)
        assert boxes.words.top < boxes.panel.y
        assert boxes.page.y < boxes.button.y
        assert boxes.button.top < boxes.words.y
        assert boxes.stories.top < boxes.button.y
        assert boxes.stories.center_x == pytest.approx(boxes.words.center_x, abs=1)

    @pytest.mark.parametrize("page_height", [600.0, 750.0, PAGE_HEIGHT])
    def test_on_the_spread_both_buttons_are_on_the_page_however_small(
        self, page_height: float
    ) -> None:
        boxes = self._boxes("spread", 4 * self.PAGE_WIDTH, page_height + self.BAR)
        assert boxes.page.y < boxes.stories.y
        assert boxes.words.top < boxes.room.y < boxes.room.top

    def test_on_one_page_the_words_shrink_with_the_page_down_to_what_can_be_read(self) -> None:
        def font_sizes(width: float, layout: str = "single") -> tuple[float, float]:
            return self._boxes(layout, width, 2 * self.PAGE_HEIGHT).font_sizes

        assert font_sizes(900) == (30, 18)
        assert font_sizes(700) == pytest.approx((24.5, 15.4))
        assert font_sizes(300) == (16, 13)
        assert font_sizes(900, "spread") == (34, 18)

    def test_a_pair_wider_than_the_window_is_made_to_fit_it(self) -> None:
        boxes = self._boxes("spread", self.PAGE_WIDTH, 2 * self.PAGE_HEIGHT)
        assert boxes.page.width == self.PAGE_WIDTH


class TestTheBar:
    def test_its_title_is_the_tree_nodes_name(self, screen: WallScreen) -> None:
        title = _open(screen)
        title.assert_called_once_with(screen._font_manager, SOUND_EFFECTS_NODE_TEXT)
        assert screen.action_bar_title == "t"

    def test_the_bar_is_as_wide_as_the_pages_under_it(self) -> None:
        """The kv file widens the page by the spread's own width in pages, not a copy of it."""
        assert _kv_sums("wall_action_bar")["width"] == "wall_page.width"
        assert WallScreen.SPREAD_WIDTH_IN_PAGES == SPREAD_WIDTH_IN_PAGES

    def test_the_bar_takes_the_window_drag(self, screen: WallScreen) -> None:
        assert screen.drag_region is screen.ids["wall_action_bar"].drag_region

    @pytest.mark.parametrize(
        "button_id", ["stories_button", "read_button", "order_button", "close_button"]
    )
    def test_a_button_acts_on_release_as_the_readers_bar_buttons_do(self, button_id: str) -> None:
        """So the screen does not change under a held press, which can slide off to cancel."""
        button = _kv_rule(button_id)
        assert {handler.name for handler in button.handlers} == {"on_release"}

    def test_the_kv_file_names_the_widgets_the_screen_reads(self) -> None:
        for rule_id in (
            "wall_page",
            "wall_action_bar",
            "wall",
            "wall_panel_room",
            "stories_button",
            "read_button",
            "order_button",
            "close_button",
        ):
            assert _kv_rule(rule_id).id == rule_id


class TestKeyboard:
    def test_escape_reaches_the_action_bar_as_in_the_readers(self, screen: WallScreen) -> None:
        """Escape lands on the Close button; Return there closes."""
        with patch.object(screen, "_enter_menu_mode") as mock_menu:
            assert screen._handle_reading_key(KEY_ESCAPE)
        mock_menu.assert_called_once_with()
        screen._on_close_screen.assert_not_called()

    @pytest.mark.parametrize("key", [KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN])
    def test_no_arrow_closes_or_reaches_the_bar(self, up: WallScreen, key: int) -> None:
        """They are the wall's: By the Numbers' Left and Up would take them from it."""
        with patch.object(up, "_enter_menu_mode") as mock_menu:
            assert up._handle_reading_key(key)
        mock_menu.assert_not_called()
        up._on_close_screen.assert_not_called()

    @pytest.mark.parametrize("key", [KEY_DOWN, KEY_ENTER])
    def test_a_key_before_the_wall_is_laid_does_nothing(self, screen: WallScreen, key: int) -> None:
        _open(screen)
        assert screen._handle_reading_key(key)
        assert screen._index == 0
        screen._on_open_story.assert_not_called()

    def test_a_key_of_no_use_is_left_for_others(self, up: WallScreen) -> None:
        assert not up._handle_reading_key(_KEY_TAB)

    def test_a_key_goes_to_the_menu_while_it_is_open(self, screen: WallScreen) -> None:
        screen._menu_mode = True
        with (
            patch.object(screen, "_handle_menu_key", return_value=True) as menu_key,
            patch.object(screen, "_handle_reading_key") as reading_key,
        ):
            assert screen._on_key_down(None, KEY_ENTER, 0, "", [])
        menu_key.assert_called_once_with(KEY_ENTER)
        reading_key.assert_not_called()

    def test_a_key_goes_to_the_page_while_the_menu_is_shut(self, screen: WallScreen) -> None:
        with patch.object(screen, "_handle_reading_key", return_value=False) as reading_key:
            assert not screen._on_key_down(None, KEY_LEFT, 0, "", [])
        reading_key.assert_called_once_with(KEY_LEFT)


class TestLifecycle:
    def test_opening_takes_the_keys(self, screen: WallScreen) -> None:
        with (
            patch.object(wall_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(wall_screen_module, "Window") as mock_window,
        ):
            screen.open()
        mock_window.bind.assert_called_once_with(on_key_down=screen._on_key_down)

    def test_opening_rebinds_rather_than_double_binding(self, screen: WallScreen) -> None:
        with (
            patch.object(wall_screen_module, "get_action_bar_title", return_value="t"),
            patch.object(wall_screen_module, "Window") as mock_window,
        ):
            screen.open()
            screen.open()
        assert mock_window.unbind.call_count == mock_window.bind.call_count

    def test_closing_gives_the_keys_up_and_hands_the_window_back(self, screen: WallScreen) -> None:
        with patch.object(wall_screen_module, "Window") as mock_window:
            screen.close()
        mock_window.unbind.assert_called_once_with(on_key_down=screen._on_key_down)
        screen._on_close_screen.assert_called_once_with()

    @pytest.mark.parametrize("in_the_menu", [True, False])
    def test_closing_from_the_menu_leaves_the_menu_first(
        self, screen: WallScreen, in_the_menu: bool
    ) -> None:
        """Left in menu mode, the bar would come back focused the next time it opened."""
        screen._menu_mode = in_the_menu
        with (
            patch.object(wall_screen_module, "Window"),
            patch.object(screen, "_exit_menu_mode") as exit_menu,
        ):
            screen.close()
        assert exit_menu.call_count == in_the_menu
        screen._on_close_screen.assert_called_once_with()


class TestAWallWithShapes:
    """It has one button more, its own ground, and the page with the panel lit beside it."""

    def _page_view(self, screen: WallScreen) -> PageView | None:
        _rest(screen)
        return screen._panel_loader.load.call_args.args[4]

    def test_another_wall_has_none_of_it(self, up: WallScreen) -> None:
        # Nor a name that is left behind for a button that is gone.
        assert "neighbors_button" not in up.ids
        assert up.ids["wall"].hang.call_args.args[5] is None
        assert [round(part * 255) for part in up.ground[:3]] == [0x14] * 3
        assert self._page_view(up) is None

    def test_its_tiles_are_hung_with_their_shapes_on_its_ground(self, shaped: WallScreen) -> None:
        assert shaped._bar_buttons[0] is shaped.ids["neighbors_button"]
        assert shaped.ids["wall"].hang.call_args.args[5] is _SHAPED_WALL.shapes
        assert [round(part * 255) for part in shaped.ground[:3]] == [0x3C, 0x4A, 0x56]

    def test_the_button_shows_the_neighbors_and_hides_them(
        self, shaped: WallScreen, loguru_sink: list[str]
    ) -> None:
        assert shaped.neighbors_button_text == "Show neighbors"
        shaped.on_neighbors_pressed()
        show = shaped.ids["wall"].show_neighbors
        show.assert_called_once_with(is_on=True, at_once=False)
        assert shaped.neighbors_button_text == "Hide neighbors"
        assert "Sound effects: the neighbors are shown." in loguru_sink

        shaped.on_neighbors_pressed()
        show.assert_called_with(is_on=False, at_once=False)
        assert shaped.neighbors_button_text == "Show neighbors"
        assert "Sound effects: the neighbors are hidden." in loguru_sink

    def test_nothing_is_laid_again_for_them(self, shaped: WallScreen) -> None:
        _press(shaped, KEY_RIGHT)
        shaped.ids["wall"].hang.reset_mock()
        shaped.on_neighbors_pressed()
        shaped.ids["wall"].hang.assert_not_called()
        assert shaped._cursor is not None
        assert shaped._cursor.index == 1

    def test_before_the_wall_is_laid_it_does_nothing(self) -> None:
        with _built(_SHAPED_WALL, "neighbors_button", "order_button", "close_button") as built:
            built.on_neighbors_pressed()
            _open(built)
            built.on_neighbors_pressed()
            built.ids["wall"].show_neighbors.assert_not_called()

    def test_opened_after_a_story_they_are_as_they_were_left(self, shaped: WallScreen) -> None:
        shaped.on_neighbors_pressed()
        _rest_and_hand_over(shaped)
        with patch.object(wall_screen_module, "Window"):
            _press(shaped, KEY_ENTER)
        _open(shaped)
        assert shaped.neighbors_button_text == "Hide neighbors"
        shaped.ids["wall"].show_neighbors.assert_called_once()

    def test_opened_after_close_they_are_hidden_at_once(self, shaped: WallScreen) -> None:
        shaped.on_neighbors_pressed()
        _close(shaped)
        _open(shaped)
        assert shaped.neighbors_button_text == "Show neighbors"
        shaped.ids["wall"].show_neighbors.assert_called_with(is_on=False, at_once=True)

    def test_its_panel_is_shown_on_its_page(
        self, shaped: WallScreen, loguru_sink: list[str]
    ) -> None:
        _lay_out(shaped, MainLayoutMode.SPREAD)
        assert self._page_view(shaped) == PageView(_SHAPE, "#3c4a56", with_panel=False)
        _hand_over(shaped)
        assert any("the whole page, 600 x 400 pixels" in line for line in loguru_sink)

    def test_on_one_page_the_panel_is_beside_it(self, shaped: WallScreen) -> None:
        _lay_out(shaped, MainLayoutMode.SINGLE)
        assert self._page_view(shaped) == PageView(_SHAPE, "#3c4a56", with_panel=True)

    def test_its_button_stays_when_the_words_bring_theirs(self, shaped: WallScreen) -> None:
        _rest_and_hand_over(shaped)
        assert shaped._menu_buttons == [
            shaped.ids[name]
            for name in ("read_button", "neighbors_button", "order_button", "close_button")
        ]


class TestTheOrder:
    """The bar's button hangs the tiles by the alphabet, and by use again."""

    def _words_hung(self, screen: WallScreen) -> list[str]:
        return [tile.word for tile in screen.ids["wall"].hang.call_args.args[1]]

    def test_the_button_is_named_by_the_order_it_gives(self, up: WallScreen) -> None:
        assert up.order_button_text == "A to Z"
        up.on_order_pressed()
        assert up.order_button_text == "Most used"
        up.on_order_pressed()
        assert up.order_button_text == "A to Z"

    def test_it_hangs_the_tiles_in_the_other_order(self, up: WallScreen) -> None:
        up.on_order_pressed()
        assert self._words_hung(up)[:3] == ["BAM", "CRASH", "W0"]
        up.on_order_pressed()
        assert self._words_hung(up) == [tile.word for tile in _TILES]

    def test_it_says_so_in_the_log(self, up: WallScreen, loguru_sink: list[str]) -> None:
        up.on_order_pressed()
        assert any(
            log_markers.WALL_ORDER_CHANGED.format(wall="Sound effects", order="A to Z") in line
            for line in loguru_sink
        )

    def test_the_focus_goes_to_the_first_tile(self, up: WallScreen) -> None:
        _press(up, KEY_RIGHT, KEY_RIGHT, KEY_RIGHT)
        up.on_order_pressed()
        up.ids["wall"].bring_into_view.assert_called_with(0, at_once=True)
        _rest_and_hand_over(up)
        assert up.name_text == "BAM"
        _press(up, KEY_RIGHT)
        _rest_and_hand_over(up)
        assert up.name_text == "CRASH"

    def test_the_first_tiles_panel_is_loaded(self, up: WallScreen) -> None:
        """Though it is wanted at the place the one now up was."""
        up.on_order_pressed()
        up._panel_loader.cancel.assert_called()
        _rest(up)
        assert up._panel_loader.load.call_args.args[1].word == "BAM"
        _hand_over(up)
        assert up.name_text == "BAM"

    def test_a_tap_before_that_panel_comes_opens_the_story_still_on_the_page(
        self, up: WallScreen
    ) -> None:
        up.on_order_pressed()
        assert up.name_text == "CRASH"
        with patch.object(wall_screen_module, "Window"):
            up.on_story_pressed()
        assert up._on_open_story.call_args.args[0] == Titles.LOST_IN_THE_ANDES

    def test_opened_after_a_story_it_is_in_the_order_it_was_left_in(self, up: WallScreen) -> None:
        up.on_order_pressed()
        _press(up, KEY_RIGHT)
        with patch.object(wall_screen_module, "Window"):
            _press(up, KEY_ENTER)
        _open(up)
        up._lay_the_wall()
        assert up.order_button_text == "Most used"
        assert up.name_text == "CRASH"
        assert self._words_hung(up)[1] == "CRASH"

    def test_opened_after_close_the_most_used_are_first_again(self, up: WallScreen) -> None:
        up.on_order_pressed()
        _close(up)
        _open(up)
        up._lay_the_wall()
        assert up.order_button_text == "A to Z"
        assert self._words_hung(up)[0] == "CRASH"

    def test_with_no_wall_it_does_nothing(self, screen: WallScreen) -> None:
        _open(screen)
        screen.on_order_pressed()
        screen.ids["wall"].hang.assert_not_called()
        assert screen.order_button_text == "A to Z"


class TestTheWall:
    def test_it_is_hung_with_every_tile_at_the_width_there_is(self, up: WallScreen) -> None:
        wall = up.ids["wall"]
        file, tiles, layout, *_ = wall.hang.call_args.args
        assert (file, tiles, layout.width) == (_WALL_FILE, _TILES, _ROOM)
        assert len(layout.boxes) == len(_TILES)

    def test_it_is_laid_again_when_its_width_changes(self, screen: WallScreen) -> None:
        screen.ids["wall"].bind.assert_called_once_with(width=screen._lay_soon)

    def test_laid_again_it_keeps_the_tile_in_focus(self, up: WallScreen) -> None:
        wall = up.ids["wall"]
        _press(up, KEY_RIGHT)
        wall.room = 500
        up._lay_the_wall()
        assert wall.hang.call_args.args[2].width == 500
        wall.bring_into_view.assert_called_with(1, at_once=True)
        wall.focus_tile.assert_called_with(1)
        _press(up, KEY_RIGHT)
        assert up._index == 2

    def test_with_no_width_yet_or_shut_it_is_not_laid(self, screen: WallScreen) -> None:
        wall = screen.ids["wall"]
        screen._lay_the_wall()
        _open(screen)
        wall.room = 0
        screen._lay_the_wall()
        wall.hang.assert_not_called()

    def test_its_table_is_read_once(self, screen: WallScreen) -> None:
        with _reading(screen, return_value=_TILES) as read:
            _open(screen)
            _close(screen)
            _open(screen)
        read.assert_called_once_with(_WALL_FILE)

    def test_a_file_that_cannot_be_read_is_said_and_the_screen_still_closes(
        self, screen: WallScreen, loguru_sink: list[str]
    ) -> None:
        with _reading(screen, side_effect=WallFileError("torn")):
            _open(screen)
        screen._lay_the_wall()
        assert screen.count_text == "Sound Effects could not be read."
        assert log_markers.NO_WALL.format(wall="Sound effects", reason="torn") in loguru_sink
        screen.ids["wall"].hang.assert_not_called()
        _press(screen, KEY_DOWN, KEY_ENTER)
        _close(screen)
        screen._on_close_screen.assert_called_once_with()

    def test_when_it_is_up_it_says_so(self, up: WallScreen, loguru_sink: list[str]) -> None:
        up.ids["wall"].hang.call_args.args[4]()
        line = log_markers.pattern(
            log_markers.WALL_UP, wall="Sound effects", tiles="12", rows="3", width=str(_ROOM)
        )
        assert any(re.search(line, each) for each in loguru_sink)

    def test_off_the_window_it_is_taken_down_and_not_before(self, up: WallScreen) -> None:
        wall = up.ids["wall"]
        with patch.object(ReaderScreen, "on_leave", create=True):
            up.on_leave()
            wall.clear.assert_not_called()
            _close(up)
            wall.clear.assert_not_called()
            up.on_leave()
        wall.clear.assert_called_once_with()


class TestTheFocus:
    def test_the_words_say_what_the_focus_rests_on(self, up: WallScreen) -> None:
        assert (up.name_text, up.count_text) == ("CRASH", "lettered 170 times")
        assert up.story_text == "Lost in the Andes!, 1948"
        _press(up, KEY_RIGHT)
        _rest_and_hand_over(up)
        assert up.name_text == "ZOW"

    def test_a_step_brings_the_tile_into_view_and_frames_it(self, up: WallScreen) -> None:
        wall = up.ids["wall"]
        _press(up, KEY_DOWN)
        wall.bring_into_view.assert_called_with(4)
        wall.focus_tile.assert_called_with(4)

    def test_a_step_that_goes_nowhere_leaves_the_view_alone(self, up: WallScreen) -> None:
        wall = up.ids["wall"]
        wall.bring_into_view.reset_mock()
        _press(up, KEY_UP)
        wall.bring_into_view.assert_not_called()

    def test_the_frame_is_off_while_the_keys_are_on_the_bar(self, up: WallScreen) -> None:
        wall = up.ids["wall"]

        def go(*, to_the_bar: bool) -> Callable[[WallScreen], None]:
            return lambda screen: setattr(screen, "_menu_mode", to_the_bar)

        with (
            patch.object(ActionBarNavMixin, "_enter_menu_mode", go(to_the_bar=True)),
            patch.object(ActionBarNavMixin, "_exit_menu_mode", go(to_the_bar=False)),
        ):
            up._enter_menu_mode()
            wall.focus_tile.assert_called_with(None)
            assert up.name_text == "CRASH"
            up._exit_menu_mode()
        wall.focus_tile.assert_called_with(0)


class TestThePanel:
    """The panel of the tile in focus, at the foot of one page and on the spread's right."""

    def test_it_is_the_panel_of_the_tile_in_focus_in_the_room_there_is(
        self, up: WallScreen
    ) -> None:
        file, tile, room, *_ = up._panel_loader.load.call_args.args
        assert (file, tile, room) == (_WALL_FILE, _TILES[0], _PANEL_ROOM)
        assert up.panel_texture == "t(600, 400)"
        assert up.name_text == "CRASH"

    def test_when_it_is_up_it_says_so(self, up: WallScreen, loguru_sink: list[str]) -> None:
        _press(up, KEY_RIGHT)
        _rest(up)
        _hand_over(up)
        line = log_markers.pattern(
            log_markers.WALL_PANEL_UP,
            wall="Sound effects",
            name="ZOW",
            source="the whole panel",
            width="600",
            height="400",
        )
        assert any(re.search(line, each) for each in loguru_sink)

    def test_the_last_one_and_its_words_stay_until_the_next_is_there(self, up: WallScreen) -> None:
        _press(up, KEY_RIGHT)
        _rest(up)
        assert (up.name_text, up.panel_texture) == ("CRASH", "t(600, 400)")
        _hand_over(up, Image.new("RGBA", (300, 200)))
        assert (up.name_text, up.panel_texture) == ("ZOW", "t(300, 200)")

    def test_each_step_waits_anew_and_calls_off_the_one_before(self, up: WallScreen) -> None:
        soon = MagicMock()
        up._load_the_panel_soon = soon
        up._panel_loader.reset_mock()
        _press(up, KEY_RIGHT, KEY_RIGHT)
        assert [call[0] for call in soon.mock_calls] == ["cancel", "", "cancel", ""]
        assert up._panel_loader.cancel.call_count == 2
        up._panel_loader.load.assert_not_called()
        _rest(up)
        assert up._panel_loader.load.call_args.args[1] is _TILES[2]

    def test_it_is_not_loaded_again_for_a_trip_to_the_bar(self, up: WallScreen) -> None:
        soon = MagicMock()
        up._load_the_panel_soon = soon
        up._show_the_focus()
        soon.assert_not_called()

    def test_it_is_loaded_again_for_another_room(self, up: WallScreen) -> None:
        up.ids["wall_panel_room"].width = 900.4
        up._lay_the_wall()
        _rest(up)
        assert up._panel_loader.load.call_args.args[2] == (900, 500)

    def test_with_no_room_nothing_is_loaded(self, up: WallScreen) -> None:
        up._panel_loader.load.reset_mock()
        up.ids["wall_panel_room"].height = 0
        up._lay_the_wall()
        _rest(up)
        up._panel_loader.load.assert_not_called()

    def test_the_tile_in_its_stead_is_said_to_be_that(
        self, up: WallScreen, loguru_sink: list[str]
    ) -> None:
        _press(up, KEY_RIGHT)
        _rest(up)
        _hand_over(up, is_whole=False)
        line = log_markers.pattern(
            log_markers.WALL_PANEL_UP, wall="Sound effects", name="ZOW", source="its tile"
        )
        assert any(re.search(line, each) for each in loguru_sink)

    def test_with_no_picture_at_all_there_are_still_the_words(
        self, up: WallScreen, loguru_sink: list[str]
    ) -> None:
        _press(up, KEY_RIGHT)
        _rest(up)
        _hand_over(up, None, is_whole=False)
        assert (up.name_text, up.panel_texture) == ("ZOW", None)
        assert not any('panel of "ZOW" is up' in line for line in loguru_sink)

    def test_a_change_of_layout_loads_it_anew_for_the_room_there_is_then(
        self, up: WallScreen
    ) -> None:
        room = up.ids["wall_panel_room"]
        room.bind.assert_called_once_with(size=up._fit_the_panel_soon)
        _press(up, KEY_RIGHT)
        _rest_and_hand_over(up)
        _lay_out(up, MainLayoutMode.SPREAD)
        assert (up.name_text, up.panel_texture) == ("ZOW", None)
        room.width, room.height = 850, 900  # Kivy sizes it after the screen has heard
        up._fit_the_panel()
        _rest(up)
        assert up._panel_loader.load.call_args.args[1:3] == (_TILES[1], (850, 900))

    def test_a_room_sized_before_there_is_a_wall_loads_none(self, screen: WallScreen) -> None:
        screen._fit_the_panel()
        _rest(screen)
        screen._panel_loader.load.assert_not_called()

    def test_it_is_taken_down_with_the_wall(self, up: WallScreen) -> None:
        _press(up, KEY_RIGHT)
        _close(up)
        assert up.panel_texture is not None  # still drawn while the screens change over
        up._panel_loader.reset_mock()
        with patch.object(ReaderScreen, "on_leave", create=True):
            up.on_leave()
        up._panel_loader.cancel.assert_called_once_with()
        assert (up.name_text, up.story_text, up.panel_texture) == ("", "", None)
        _rest(up)
        up._panel_loader.load.assert_not_called()


class TestTheWallpaper:
    """The picture behind the panel and its words."""

    @pytest.fixture
    def hung(self, screen: WallScreen) -> WallScreen:
        """Return the screen opened, its first panel up and that one's picture asked for."""
        self._picks(screen).return_value = _WALLPAPER
        _open(screen)
        screen._lay_the_wall()
        _rest_and_hand_over(screen)
        return screen

    @staticmethod
    def _picks(screen: WallScreen) -> MagicMock:
        return cast("MagicMock", screen._image_selector).get_random_image

    @staticmethod
    def _put_up(screen: WallScreen, texture: object, error: Exception | None = None) -> None:
        loader = cast("MagicMock", screen._wallpaper_loader)
        loader.load_texture.call_args.args[1](texture, error)

    def _step(self, screen: WallScreen) -> None:
        _press(screen, KEY_RIGHT)
        _rest(screen)
        _hand_over(screen)

    def test_the_kv_file_hangs_it_under_all_else_where_the_panel_is(self) -> None:
        ids = [rule.id for rule in _kv_rule("wall_page").children]
        assert ids[:2] == ["wall_aside", "wall_wallpaper"]  # the first is only a place
        sums = _kv_sums("wall_wallpaper")
        assert (sums["pos"], sums["size"]) == ("wall_aside.pos", "wall_aside.size")
        faint = WallScreen.WALLPAPER_OPACITY
        for texture, shown in ((object(), faint), (None, 0)):
            root = SimpleNamespace(wallpaper_texture=texture, WALLPAPER_OPACITY=faint)
            assert eval(sums["opacity"], {"root": root}) == shown  # noqa: S307

    def test_it_is_from_the_story_of_the_panel_and_comes_with_it(
        self, hung: WallScreen, loguru_sink: list[str]
    ) -> None:
        (stories,) = self._picks(hung).call_args.args
        assert [story.comic_book_info.title for story in stories] == [Titles.LOST_IN_THE_ANDES]
        assert hung.wallpaper_texture is None  # nothing is up until it has been loaded
        self._put_up(hung, "first")
        assert hung.wallpaper_texture == "first"
        up = 'Sound effects: the wallpaper for "CRASH" is up: "021-3.png", loaded in '
        assert any(line.startswith(up) for line in loguru_sink)

        _press(hung, KEY_RIGHT)
        _rest(hung)
        assert self._picks(hung).call_count == 1
        _hand_over(hung)
        assert self._picks(hung).call_count == 2
        assert hung.wallpaper_texture == "first"
        self._put_up(hung, "second")
        assert hung.wallpaper_texture == "second"

    def test_the_next_tile_of_the_same_story_keeps_the_one_that_is_up(
        self, hung: WallScreen
    ) -> None:
        for _ in range(3):  # to the first of the nine
            self._step(hung)
        picked = self._picks(hung).call_count
        self._step(hung)
        assert self._picks(hung).call_count == picked

    def test_a_change_of_layout_picks_another(self, hung: WallScreen) -> None:
        self._put_up(hung, "first")
        _lay_out(hung, MainLayoutMode.SPREAD)
        assert hung.wallpaper_texture is None
        _rest_and_hand_over(hung)
        assert self._picks(hung).call_count == 2

    def test_a_picture_that_cannot_be_loaded_leaves_the_one_that_is_up(
        self, hung: WallScreen, loguru_sink: list[str]
    ) -> None:
        self._put_up(hung, "first")
        self._step(hung)
        self._put_up(hung, None, OSError("gone"))
        assert hung.wallpaper_texture == "first"
        assert 'Could not load image "021-3.png": gone' in loguru_sink

    def test_it_goes_with_the_wall_once_that_is_off_the_window(self, hung: WallScreen) -> None:
        self._put_up(hung, "first")
        _close(hung)
        assert hung.wallpaper_texture == "first"
        with patch.object(ReaderScreen, "on_leave", create=True):
            hung.on_leave()
        assert hung.wallpaper_texture is None
        cast("MagicMock", hung._wallpaper_loader).cancel.assert_called_once_with()


class TestOpeningAStory:
    def test_return_closes_the_wall_and_hands_the_story_and_its_page_on(
        self, up: WallScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(wall_screen_module, "Window"):
            _press(up, KEY_RIGHT, KEY_ENTER)
        up._on_close_screen.assert_called_once_with()
        up._on_open_story.assert_called_once_with(
            Titles.TRICK_OR_TREAT, ("31",), keyboard_initiated=True
        )
        line = log_markers.WALL_STORY_OPENING
        assert (
            line.format(wall="Sound effects", title="TRICK_OR_TREAT", page="31", name="ZOW")
            in loguru_sink
        )

    def test_a_one_pager_has_no_page_to_offer(self, up: WallScreen) -> None:
        with patch.object(wall_screen_module, "Window"):
            _press(up, KEY_RIGHT, KEY_RIGHT, KEY_ENTER)
        up._on_open_story.assert_called_once_with(
            Titles.IF_THE_HAT_FITS, (), keyboard_initiated=True
        )

    def test_a_tap_is_the_focus_and_the_next_the_story(self, up: WallScreen) -> None:
        on_tile = up.ids["wall"].hang.call_args.args[3]
        on_tile(1)
        _rest_and_hand_over(up)
        assert up.name_text == "ZOW"
        up._on_open_story.assert_not_called()
        with patch.object(wall_screen_module, "Window"):
            on_tile(1)
        up._on_open_story.assert_called_once_with(
            Titles.TRICK_OR_TREAT, ("31",), keyboard_initiated=False
        )
        on_tile(1)  # on its way off the window
        up._on_open_story.assert_called_once()

    def test_a_tap_on_the_words_opens_their_story(self, up: WallScreen) -> None:
        _press(up, KEY_RIGHT)
        _rest_and_hand_over(up)
        with patch.object(wall_screen_module, "Window"):
            up.on_story_pressed()
        up._on_open_story.assert_called_once_with(
            Titles.TRICK_OR_TREAT, ("31",), keyboard_initiated=False
        )
        up.on_story_pressed()  # on its way off the window
        up._on_open_story.assert_called_once()

    def test_a_tap_on_the_panel_opens_its_story_though_the_focus_has_moved_on(
        self, up: WallScreen
    ) -> None:
        _press(up, KEY_RIGHT)
        with patch.object(wall_screen_module, "Window"):
            up.on_story_pressed()
        up._on_open_story.assert_called_once_with(
            Titles.LOST_IN_THE_ANDES, ("7",), keyboard_initiated=False
        )
        _open(up)
        up._lay_the_wall()
        up.ids["wall"].focus_tile.assert_called_with(0)

    @pytest.mark.parametrize("rule_id", ["wall_panel", "wall_panel_words"])
    def test_the_panel_and_the_words_are_wired_to_open_it(self, rule_id: str) -> None:
        (handler,) = _kv_rule(rule_id).handlers
        assert (handler.name, handler.value) == ("on_release", "root.on_story_pressed()")

    def test_hidden_words_take_no_tap_from_the_wall_under_them(self) -> None:
        button = WallWordsButton(size=(100, 30))
        assert button.collide_point(50, 10)
        assert not button.collide_point(150, 10)
        button.opacity = 0
        assert not button.collide_point(50, 10)

    @pytest.mark.parametrize(
        ("name", "count", "shown"),
        [
            ("CRASH", "170 times", 1),
            ("Zippo", "", 1),
            ("", "It could not be read.", 1),
            ("", "", 0),
        ],
        ids=["of a tile", "with no count", "no wall", "blank"],
    )
    def test_the_kv_file_hides_the_words_while_there_are_none(
        self, name: str, count: str, shown: int
    ) -> None:
        root = SimpleNamespace(name_text=name, count_text=count)
        assert eval(_kv_sums("wall_panel_words")["opacity"], {"root": root}) == shown  # noqa: S307

    def test_opened_again_a_tap_before_the_first_panel_is_not_for_the_last_tile(
        self, up: WallScreen
    ) -> None:
        _press(up, KEY_RIGHT)
        _rest_and_hand_over(up)
        _close(up)
        _open(up)
        up._lay_the_wall()
        with patch.object(wall_screen_module, "Window"):
            up.on_story_pressed()
        assert up._on_open_story.call_args.args[0] == _TILES[0].title

    def test_opened_next_it_is_on_the_same_tile_and_says_so(
        self, up: WallScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(wall_screen_module, "Window"):
            _press(up, KEY_RIGHT, KEY_ENTER)
        _open(up)
        up._lay_the_wall()
        _rest_and_hand_over(up)
        assert up.name_text == "ZOW"
        assert log_markers.WALL_RESUMED.format(wall="Sound effects", name="ZOW") in loguru_sink
        up.ids["wall"].bring_into_view.assert_called_with(1, at_once=True)

    def test_closed_by_the_bar_it_opens_on_its_first_tile(
        self, up: WallScreen, loguru_sink: list[str]
    ) -> None:
        _press(up, KEY_RIGHT)
        _close(up)
        _open(up)
        up._lay_the_wall()
        assert up.name_text == "CRASH"
        assert not any("back on" in line for line in loguru_sink)


class TestTheStoriesButton:
    """A wall of tags has a button for a tile's stories, there while the tile has a list."""

    @pytest.fixture
    def listed(self, up: WallScreen) -> WallScreen:
        """Return the wall up, of which only the second tile has a list."""
        up._of = replace(_WALL, tag_of=lambda tile: Tags.BLACK_PETE if tile.name == "ZOW" else None)
        return up

    @staticmethod
    def _bar(screen: WallScreen) -> list[str]:
        """Return the buttons the keys go through from the bar, first to last."""
        every = ("stories", "read", "order", "close")
        names = {id(screen.ids[f"{name}_button"]): name for name in every}
        reached = [names[id(button)] for button in screen._menu_buttons]
        assert screen.has_stories is ("stories" in reached)
        assert bool(screen.name_text) is ("read" in reached)
        return reached

    @staticmethod
    def _step(screen: WallScreen) -> None:
        _press(screen, KEY_RIGHT)
        _rest_and_hand_over(screen)

    def test_a_wall_with_no_lists_never_has_it(self, up: WallScreen) -> None:
        assert self._bar(up) == ["read", "order", "close"]
        self._step(up)
        assert self._bar(up) == ["read", "order", "close"]

    def test_it_comes_with_a_tile_that_has_a_list_and_goes_with_it(
        self, listed: WallScreen
    ) -> None:
        self._step(listed)
        assert self._bar(listed) == ["stories", "read", "order", "close"]
        self._step(listed)
        assert self._bar(listed) == ["read", "order", "close"]

    def test_the_keys_still_land_on_close(self, listed: WallScreen) -> None:
        self._step(listed)
        with patch.object(listed, "_update_menu_focus"):
            _press(listed, KEY_ESCAPE)
        assert listed._menu_buttons[listed._focused_btn_idx] is listed.ids["close_button"]

    def test_it_closes_the_wall_and_goes_to_the_list(
        self, listed: WallScreen, loguru_sink: list[str]
    ) -> None:
        self._step(listed)
        with patch.object(wall_screen_module, "Window"):
            listed.on_stories_pressed()
        listed._on_close_screen.assert_called_once_with()
        listed._on_open_tag.assert_called_once_with(Tags.BLACK_PETE)
        listed._on_open_story.assert_not_called()
        marker = log_markers.WALL_STORIES_OPENING
        assert marker.format(wall="Sound effects", name="ZOW") in loguru_sink
        listed.on_stories_pressed()  # on its way off the window
        listed._on_open_tag.assert_called_once()

    def test_it_goes_with_the_words_and_is_for_their_tile(self, listed: WallScreen) -> None:
        _press(listed, KEY_RIGHT)
        assert self._bar(listed) == ["read", "order", "close"]
        _rest(listed)
        _hand_over(listed)
        assert self._bar(listed) == ["stories", "read", "order", "close"]

        _press(listed, KEY_RIGHT)  # the page still has the tile before
        assert self._bar(listed) == ["stories", "read", "order", "close"]
        with patch.object(wall_screen_module, "Window"):
            listed.on_stories_pressed()
        listed._on_open_tag.assert_called_once_with(Tags.BLACK_PETE)
        assert listed._index == 1

    def test_it_goes_with_the_wall_once_that_is_off_the_window(self, listed: WallScreen) -> None:
        self._step(listed)
        _close(listed)
        assert self._bar(listed) == ["stories", "read", "order", "close"]
        with patch.object(ReaderScreen, "on_leave"):
            listed.on_leave()
        assert self._bar(listed) == ["order", "close"]

    def test_hidden_it_takes_no_tap_from_the_words_it_lies_over(self) -> None:
        button = WallChipButton(size=(100, 30))
        assert button.collide_point(50, 10)
        assert not button.collide_point(150, 10)
        button.opacity = 0
        assert not button.collide_point(50, 10)

    def test_a_press_that_comes_after_the_focus_has_left_the_tile_does_nothing(
        self, listed: WallScreen
    ) -> None:
        listed.on_stories_pressed()
        listed._on_open_tag.assert_not_called()
        listed._on_close_screen.assert_not_called()

    def test_opened_next_it_is_on_the_same_tile_and_the_keys_land_on_close(
        self, listed: WallScreen
    ) -> None:
        self._step(listed)
        listed._last_used_btn_idx = 0  # as the keys leave it on the button they pressed
        with patch.object(wall_screen_module, "Window"):
            listed.on_stories_pressed()
        _open(listed)
        listed._lay_the_wall()
        assert listed.name_text == "ZOW"
        assert self._bar(listed) == ["stories", "read", "order", "close"]
        assert listed._menu_buttons[listed._last_used_btn_idx] is listed.ids["close_button"]


class TestReadThisPage:
    """The button that opens the comic itself, at the page of the tile the words are of."""

    def test_it_comes_with_the_words(self, screen: WallScreen) -> None:
        _open(screen)
        screen._lay_the_wall()
        assert screen.ids["read_button"] not in screen._menu_buttons
        _rest_and_hand_over(screen)
        assert screen._menu_buttons[0] is screen.ids["read_button"]

    def test_it_closes_the_wall_and_opens_the_comic_there(
        self, up: WallScreen, loguru_sink: list[str]
    ) -> None:
        _press(up, KEY_RIGHT)
        _rest_and_hand_over(up)
        _press(up, KEY_RIGHT)  # the page still has the words of the tile before
        tile = up._tiles[1]
        with patch.object(wall_screen_module, "Window"):
            up.on_read_pressed()
        up._on_close_screen.assert_called_once_with()
        up._on_read_page.assert_called_once_with(tile.title, tile.page)
        up._on_open_story.assert_not_called()
        said = log_markers.WALL_PAGE_READING.format(
            wall="Sound effects", title=tile.title.name, page=tile.page, name=tile.name
        )
        assert said in loguru_sink
        up.on_read_pressed()  # on its way off the window
        up._on_read_page.assert_called_once()

        _open(up)
        up._lay_the_wall()
        assert up._index == 1

    def test_a_one_pager_has_no_page_to_give(self, up: WallScreen) -> None:
        up._tiles = (replace(up._tiles[0], page=None), *up._tiles[1:])
        with patch.object(wall_screen_module, "Window"):
            up.on_read_pressed()
        up._on_read_page.assert_called_once_with(up._tiles[0].title, None)

    def test_before_the_wall_is_laid_it_does_nothing(self, screen: WallScreen) -> None:
        _open(screen)
        screen.on_read_pressed()
        screen._on_read_page.assert_not_called()


class TestMarkers:
    def test_open_and_close_log(self, screen: WallScreen, loguru_sink: list[str]) -> None:
        _open(screen)
        assert log_markers.WALL_OPENED.format(wall="Sound effects") in loguru_sink
        assert log_markers.WALL_CLOSING.format(wall="Sound effects") not in loguru_sink
        with patch.object(wall_screen_module, "Window"):
            screen.close()
        assert log_markers.WALL_CLOSING.format(wall="Sound effects") in loguru_sink


class TestTouch:
    def test_a_touch_closes_an_open_menu_and_reaches_the_page(self, screen: WallScreen) -> None:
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
        font_manager, selector, get_file, panels, on_close, on_story, on_tag, on_read = (
            MagicMock() for _ in range(8)
        )
        with (
            patch.object(wall_screen_module, "Builder") as builder,
            patch.object(wall_screen_module, "WallScreen") as screen_class,
        ):
            builder.files = []
            built = get_wall_screen(
                "sound_effects",
                _WALL,
                font_manager,
                selector,
                get_file,
                panels,
                on_close,
                on_story,
                on_tag,
                on_read,
            )
        builder.load_file.assert_called_once_with(str(_KV_FILE))
        screen_class.assert_called_once_with(
            _WALL,
            font_manager,
            selector,
            get_file,
            panels,
            on_close,
            on_story,
            on_tag,
            on_read,
            name="sound_effects",
        )
        assert built is screen_class.return_value

    def test_a_second_wall_does_not_load_the_kv_file_again(self) -> None:
        """Its rules would apply twice, and every widget of the page be there twice."""
        with (
            patch.object(wall_screen_module, "Builder", files=[str(_KV_FILE)]) as builder,
            patch.object(wall_screen_module, "WallScreen"),
        ):
            get_wall_screen("characters", _WALL, *(MagicMock() for _ in range(8)))
        builder.load_file.assert_not_called()
