# ruff: noqa: SLF001, PLR2004
# cspell:ignore scrollup scrolldown

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, patch

import pytest
from barks_reader.core import log_markers
from barks_reader.core.keys import KEY_DOWN, KEY_ENTER, KEY_ESCAPE, KEY_LEFT, KEY_RIGHT
from barks_reader.core.statistics_series import CHARACTER_ITEMS, CHART_ITEMS, PAY_ITEMS
from barks_reader.ui import reader_keyboard_nav as reader_keyboard_nav_module
from barks_reader.ui import statistics_screen as statistics_screen_module
from barks_reader.ui.statistics_screen import (
    CHARACTERS_MENU,
    CIRCULATION_MENU,
    NEXT_IMAGE_REGION,
    PAY_MENU,
    PREVIOUS_IMAGE_REGION,
    SPEECH_MENU,
    WORD_CLOUDS_MENU,
    ListTab,
    StatisticsScreen,
    StatMenuButton,
    tab_weight,
)
from kivy.uix.floatlayout import FloatLayout

if TYPE_CHECKING:
    from collections.abc import Callable, Generator
    from pathlib import Path


NUM_CHART_TABS = 4
NUM_TABS = NUM_CHART_TABS + 2  # and the two that open a list: Speech and Word Clouds
SPEECH_CHARTS = ("talk_by_year.png", "words_per_page.png")
CLOUD = "cloud_donald.png"
# Every image of the fixture's menu, in its order: the tabs' charts, then each list's rows.
EVERY_IMAGE = [*(filename for _label, filename in CHART_ITEMS), *SPEECH_CHARTS, CLOUD]


@pytest.fixture
def statistics_dir(tmp_path: Path) -> Path:
    """Create a temporary directory for statistics files."""
    stats_dir = tmp_path / "statistics"
    stats_dir.mkdir()
    for filename in ("stories_per_year.png", "pages_per_year.png", *SPEECH_CHARTS, CLOUD):
        (stats_dir / filename).touch()
    return stats_dir


def _a_list(**_kwargs: object) -> MagicMock:
    """Stand in for a ReaderDropDown: a list of two rows, not on screen."""
    dropdown = MagicMock(name="dropdown")
    dropdown.parent = None
    dropdown.container.children = [MagicMock(), MagicMock()]
    return dropdown


@contextmanager
def _without_the_kv_file() -> Generator[MagicMock]:
    """Patch what a StatisticsScreen takes from its kv file; yield the lists' row class."""
    with (
        patch.object(FloatLayout, "__init__", autospec=True) as mock_layout_init,
        patch.object(statistics_screen_module, "ReaderDropDown", side_effect=_a_list),
        patch.object(statistics_screen_module, "Button") as mock_row_cls,
    ):

        def side_effect(instance: StatisticsScreen, **_kwargs: object) -> None:
            instance.ids = {"stat_menu_layout": MagicMock(), "stat_image": MagicMock()}
            instance._dropdown_nav_mode = False  # DropdownNavMixin needs this

        mock_layout_init.side_effect = side_effect
        yield mock_row_cls


@pytest.fixture
def screen(statistics_dir: Path) -> Generator[StatisticsScreen]:
    """Fixture for the StatisticsScreen with mocked Kivy dependencies."""
    with (
        _without_the_kv_file(),
        patch.object(statistics_screen_module, "StatMenuButton", spec=True) as mock_stat_button_cls,
        patch.object(statistics_screen_module, "dp", side_effect=lambda x: x),
    ):
        # This will be used by _build_menu inside __init__
        mock_stat_button_cls.side_effect = [MagicMock(spec=StatMenuButton) for _ in range(NUM_TABS)]

        yield StatisticsScreen(statistics_dir=statistics_dir)


def _speech(screen: StatisticsScreen) -> ListTab:
    return screen._list_tabs[0]


def _clouds(screen: StatisticsScreen) -> ListTab:
    return screen._list_tabs[1]


def _list(tab: ListTab) -> MagicMock:
    """Return a tab's list as the mock it is in these tests."""
    return cast("MagicMock", tab.dropdown)


def _button(tab: ListTab) -> MagicMock:
    """Return a tab's button as the mock it is on the `screen` fixture's screen."""
    return cast("MagicMock", tab.button)


def _bound(widget: object, event: str) -> Callable[..., None]:
    """Return the handler a mocked `widget` was bound to `event` with."""
    binds = cast("MagicMock", widget).bind.call_args_list
    return next(call.kwargs[event] for call in binds if event in call.kwargs)


def _open_on_screen(tab: ListTab) -> None:
    _list(tab).parent = MagicMock(name="window")


class TestStatisticsScreen:
    def test_init_builds_menu(self, screen: StatisticsScreen, statistics_dir: Path) -> None:
        """Test that the constructor correctly builds the menu."""
        assert screen._statistics_dir == statistics_dir

        menu_layout = screen.ids.stat_menu_layout
        assert menu_layout.add_widget.call_count == NUM_TABS
        assert len(screen._stat_buttons) == NUM_TABS

        speech, clouds = screen._list_tabs
        assert [speech.button, clouds.button] == screen._stat_buttons[NUM_CHART_TABS:]
        assert speech.dropdown is not clouds.dropdown
        for tab in (speech, clouds):
            _list(tab).bind.assert_any_call(on_dismiss=screen._on_dropdown_dismissed)

    def test_a_list_has_a_row_for_each_of_its_images_in_the_folder(
        self, screen: StatisticsScreen
    ) -> None:
        # A list is of the images the folder has, and not of all there can be: two and one.
        assert _list(_speech(screen)).add_widget.call_count == len(SPEECH_CHARTS)
        assert _list(_clouds(screen)).add_widget.call_count == 1
        rows = [call.kwargs["text"] for call in statistics_screen_module.Button.call_args_list]
        assert rows == ["Who Talks, by Year", "Words per Page", "Donald"]

    def test_a_pressed_row_selects_its_own_file_in_its_own_list(
        self, screen: StatisticsScreen
    ) -> None:
        # Every row is the one mock here, so its three handlers are in list order.
        handlers = [
            call.kwargs["on_release"]
            for call in statistics_screen_module.Button.return_value.bind.call_args_list
        ]
        for handler in handlers:
            handler(MagicMock(name="row"))

        selected = [call.args[0] for call in _list(_speech(screen)).select.call_args_list]
        assert selected == list(SPEECH_CHARTS)
        _list(_clouds(screen)).select.assert_called_once_with(CLOUD)

    def test_a_list_tab_pressed_opens_its_own_list(self, screen: StatisticsScreen) -> None:
        for tab, other in ((_speech(screen), _clouds(screen)), (_clouds(screen), _speech(screen))):
            _bound(tab.button, "on_press")(tab.button)

            _list(tab).open_if_shown.assert_called_once_with(tab.button)
            assert screen._pressed_list_tab is tab
            _list(other).open_if_shown.reset_mock()

    def test_a_row_chosen_shows_its_image_and_marks_its_lists_tab(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        clouds = _clouds(screen)
        with patch.object(screen, "show_stat") as mock_show_stat:
            _bound(clouds.dropdown, "on_select")(clouds.dropdown, CLOUD)

        assert clouds.button.state == "down"
        assert _speech(screen).button.state == "normal"
        mock_show_stat.assert_called_once_with(statistics_dir / CLOUD)

    def test_on_is_visible_true_activates_screen(self, screen: StatisticsScreen) -> None:
        """Test that the screen is activated when it becomes visible."""
        with patch.object(screen, "_on_screen_activated") as mock_activate:
            screen.on_is_visible(screen, value=True)
            mock_activate.assert_called_once()

    def test_on_screen_activated(self, screen: StatisticsScreen, statistics_dir: Path) -> None:
        """Test that activating the screen shows the first statistic."""
        first_button = screen._stat_buttons[0]

        with patch.object(screen, "show_stat") as mock_show_stat:
            screen._on_screen_activated()

            assert first_button.state == "down"
            expected_path = statistics_dir / "stories_per_year.png"
            mock_show_stat.assert_called_with(expected_path)

    def test_show_stat_file_exists(self, screen: StatisticsScreen, statistics_dir: Path) -> None:
        """Test showing a statistic when the image file exists."""
        png_path = statistics_dir / "stories_per_year.png"
        screen.show_stat(png_path)

        assert screen.ids.stat_image.source == str(png_path)
        # Setting the source loads the chart: a reload decoded it a second time.
        screen.ids.stat_image.reload.assert_not_called()

    def test_show_stat_file_does_not_exist(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        """Test showing a statistic when the image file is missing."""
        png_path = statistics_dir / "non_existent.png"
        screen.show_stat(png_path)

        assert screen.ids.stat_image.source == ""
        screen.ids.stat_image.reload.assert_not_called()

    def test_no_dropdown_nav_when_the_dropdown_does_not_open(
        self, screen: StatisticsScreen
    ) -> None:
        """Off screen (mid-fade) the dropdown stays shut, so keys stay on the tabs."""
        speech = _speech(screen)
        _list(speech).open_if_shown.return_value = False
        _button(speech).trigger_action.side_effect = lambda: screen._on_list_tab_pressed(speech)
        screen._nav_focused_idx = screen._stat_buttons.index(speech.button)
        with patch.object(statistics_screen_module, "Clock") as clock:
            screen._activate_focused_tab()
        clock.schedule_once.assert_not_called()

    def test_a_chart_tab_after_a_list_tab_does_not_take_the_keys_into_a_list(
        self, screen: StatisticsScreen
    ) -> None:
        # What the list tab's press said of its list must not outlast that press.
        screen._on_list_tab_pressed(_speech(screen))
        screen._nav_focused_idx = 0
        with patch.object(statistics_screen_module, "Clock") as clock:
            screen._activate_focused_tab()
        clock.schedule_once.assert_not_called()

    def test_enter_and_exit_nav_focus(self, screen: StatisticsScreen) -> None:
        """Test entering and exiting keyboard navigation mode."""
        on_exit = MagicMock()

        with (
            patch.object(statistics_screen_module, "update_focus_in_list") as mock_update,
            patch.object(statistics_screen_module, "clear_focus_in_list") as mock_clear,
        ):
            screen.enter_nav_focus(on_exit)
            assert screen._nav_active is True
            assert screen._nav_focused_idx == 0
            mock_update.assert_called_once()
            assert screen._nav_on_exit_request is on_exit

            screen.exit_nav_focus()
            assert screen._nav_active is False
            mock_clear.assert_called_once()

    def test_handle_tab_key_enter(self, screen: StatisticsScreen) -> None:
        """Test activating a tab with the Enter key."""
        with patch.object(statistics_screen_module, "update_focus_in_list"):
            screen.enter_nav_focus(MagicMock())

        focused_button = screen._stat_buttons[0]

        screen.handle_key(statistics_screen_module.KEY_ENTER)
        focused_button.trigger_action.assert_called_once()

    @pytest.mark.parametrize("which", [0, 1])
    def test_handle_tab_key_enter_on_a_list_tab(self, screen: StatisticsScreen, which: int) -> None:
        """Test activating a list tab, which should open its list and take the keys to it."""
        with patch.object(statistics_screen_module, "update_focus_in_list"):
            screen.enter_nav_focus(MagicMock())

        tab = screen._list_tabs[which]
        screen._nav_focused_idx = screen._stat_buttons.index(tab.button)
        # As a real button's does, trigger_action presses it (opening the dropdown).
        _button(tab).trigger_action.side_effect = lambda: screen._on_list_tab_pressed(tab)
        with (
            patch.object(statistics_screen_module.Clock, "schedule_once") as mock_schedule,
            patch.object(screen, "_enter_dropdown_nav") as mock_enter_dropdown,
        ):
            screen.handle_key(statistics_screen_module.KEY_ENTER)
            _button(tab).trigger_action.assert_called_once()

            mock_schedule.assert_called_once()
            lambda_func = mock_schedule.call_args[0][0]
            lambda_func(0)
            # No row of the list is on show: the ring starts on its first.
            mock_enter_dropdown.assert_called_once_with(0)

    def test_handle_tab_key_escape(self, screen: StatisticsScreen) -> None:
        """Test that Escape key calls the on_exit_request callback."""
        on_exit = MagicMock()
        with patch.object(statistics_screen_module, "update_focus_in_list"):
            screen.enter_nav_focus(on_exit)

        screen.handle_key(KEY_ESCAPE)
        on_exit.assert_called_once()

    def test_dropdown_nav(self, screen: StatisticsScreen) -> None:
        """Test entering, navigating, and exiting dropdown navigation mode."""
        screen._on_list_tab_pressed(_clouds(screen))
        # We must patch the graphics functions in the mixin's module to prevent segfaults!
        with (
            patch.object(reader_keyboard_nav_module, attribute="update_focus_in_list"),
            patch.object(reader_keyboard_nav_module, attribute="clear_focus_in_list"),
        ):
            # 1. Enter dropdown nav and verify the mixin's state is updated
            screen._enter_dropdown_nav()
            assert screen._dropdown_nav_mode is True
            assert screen._dropdown_focused_idx == 0

            # 2. Verify that keystrokes route correctly to the mixin's logic
            # Sending KEY_DOWN should advance the index to 1
            screen._handle_dropdown_key(KEY_DOWN)
            assert screen._dropdown_focused_idx == 1

            # 3. Verify that dismissing the Kivy dropdown exits the navigation mode
            screen._on_dropdown_dismissed(None)
            assert screen._dropdown_nav_mode is False

    def test_the_keys_walk_the_rows_of_the_list_that_was_pressed(
        self, screen: StatisticsScreen
    ) -> None:
        for tab in screen._list_tabs:
            screen._on_list_tab_pressed(tab)
            # Kivy holds a list's rows last first.
            assert screen._get_dropdown_buttons() == _list(tab).container.children[::-1]

    def test_before_any_list_is_pressed_there_are_no_rows_to_walk(
        self, screen: StatisticsScreen
    ) -> None:
        assert screen._get_dropdown_buttons() == []
        screen._scroll_to_dropdown_button(MagicMock())  # and nothing to scroll
        for tab in screen._list_tabs:
            _list(tab).scroll_into_view.assert_not_called()

    def test_the_ring_is_scrolled_into_view_in_its_own_list(self, screen: StatisticsScreen) -> None:
        # Sixteen clouds are more rows than a short window shows.
        clouds = _clouds(screen)
        screen._on_list_tab_pressed(clouds)
        row = MagicMock(name="row")

        screen._scroll_to_dropdown_button(row)

        _list(clouds).scroll_into_view.assert_called_once_with(row)
        _list(_speech(screen)).scroll_into_view.assert_not_called()


class TestListsOfNoRows:
    """A statistics folder from before the speech charts and the clouds has no tab for them."""

    def test_a_folder_of_the_charts_alone_has_the_chart_tabs_alone(self, tmp_path: Path) -> None:
        with _without_the_kv_file():
            screen = StatisticsScreen(statistics_dir=tmp_path)

        assert len(screen._stat_buttons) == NUM_CHART_TABS
        assert screen._list_tabs == []
        assert screen.has_list_open_without_the_keys() is False
        screen.close_open_list()  # nothing to close, and no error

    def test_a_folder_with_clouds_alone_has_the_word_clouds_tab_alone(self, tmp_path: Path) -> None:
        (tmp_path / CLOUD).touch()
        with _without_the_kv_file():
            screen = StatisticsScreen(statistics_dir=tmp_path)

        assert [tab.button.text for tab in screen._list_tabs] == [WORD_CLOUDS_MENU]
        assert screen._stat_buttons[-1].text == WORD_CLOUDS_MENU

    def test_a_folder_with_every_kind_has_circulation_then_speech_then_word_clouds(
        self, statistics_dir: Path
    ) -> None:
        (statistics_dir / "copies_after_the_price_rise.png").touch()
        with _without_the_kv_file() as row_cls:
            screen = StatisticsScreen(statistics_dir=statistics_dir)

        assert [tab.button.text for tab in screen._list_tabs] == [
            CIRCULATION_MENU,
            SPEECH_MENU,
            WORD_CLOUDS_MENU,
        ]
        assert [tab.text for tab in screen._stat_buttons[NUM_CHART_TABS:]] == [
            CIRCULATION_MENU,
            SPEECH_MENU,
            WORD_CLOUDS_MENU,
        ]
        # The one circulation chart in the folder is the list's one row.
        rows = [call.kwargs["text"] for call in row_cls.call_args_list]
        assert rows[0] == "After the Price Rise"
        assert "Copies an Issue" not in rows

    def test_the_pay_and_the_characters_lists_come_before_the_others(
        self, statistics_dir: Path
    ) -> None:
        for _label, filename in (*PAY_ITEMS, *CHARACTER_ITEMS):
            (statistics_dir / filename).touch()
        with _without_the_kv_file() as row_cls:
            screen = StatisticsScreen(statistics_dir=statistics_dir)

        assert [tab.button.text for tab in screen._list_tabs] == [
            PAY_MENU,
            CHARACTERS_MENU,
            SPEECH_MENU,
            WORD_CLOUDS_MENU,
        ]
        rows = [call.kwargs["text"] for call in row_cls.call_args_list]
        assert rows[:5] == [label for label, _filename in (*PAY_ITEMS, *CHARACTER_ITEMS)]

    def test_a_circulation_row_shows_its_chart_and_marks_its_tab(
        self, statistics_dir: Path
    ) -> None:
        (statistics_dir / "copies_an_issue.png").touch()
        with _without_the_kv_file():
            screen = StatisticsScreen(statistics_dir=statistics_dir)
        circulation = screen._list_tabs[0]

        with patch.object(screen, "show_stat") as show_stat:
            screen._on_list_item_selected(circulation, "copies_an_issue.png")

        show_stat.assert_called_once_with(statistics_dir / "copies_an_issue.png")
        assert [tab.text for tab in screen._stat_buttons if tab.state == "down"] == [
            CIRCULATION_MENU
        ]


class TestTheChartsShape:
    """On the two-page spread a chart is shown in its page-shaped drawing."""

    @staticmethod
    def _with_page_charts(statistics_dir: Path) -> Path:
        (statistics_dir / "stories_per_year-page.png").touch()
        (statistics_dir / "pages_per_year-page.png").touch()
        return statistics_dir

    def test_on_a_single_page_the_wide_chart_is_shown(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        self._with_page_charts(statistics_dir)

        screen.show_stat(statistics_dir / "pages_per_year.png")

        assert screen.ids.stat_image.source == str(statistics_dir / "pages_per_year.png")

    def test_on_the_spread_the_page_shaped_chart_is_shown(
        self, screen: StatisticsScreen, statistics_dir: Path, loguru_sink: list[str]
    ) -> None:
        self._with_page_charts(statistics_dir)
        screen.layout_mode = "spread"

        screen.show_stat(statistics_dir / "pages_per_year.png")

        page_shaped = statistics_dir / "pages_per_year-page.png"
        assert screen.ids.stat_image.source == str(page_shaped)
        # The log names the file shown: the GUI tests read the chart's shape from it.
        assert log_markers.STATISTICS_LOADING_IMAGE.format(path=page_shaped) in "".join(loguru_sink)

    def test_with_no_page_shaped_chart_the_wide_one_is_shown_on_the_spread(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        # An older data pack has the wide charts only.
        screen.layout_mode = "spread"

        screen.show_stat(statistics_dir / "pages_per_year.png")

        assert screen.ids.stat_image.source == str(statistics_dir / "pages_per_year.png")

    def test_a_word_cloud_is_drawn_page_shaped_too(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        # The clouds were once of one shape, and filled two fifths of the page.
        (statistics_dir / "cloud_donald-page.png").touch()
        screen.layout_mode = "spread"

        screen.show_stat(statistics_dir / CLOUD)

        assert screen.ids.stat_image.source == str(statistics_dir / "cloud_donald-page.png")

    @staticmethod
    def _lay_out(screen: StatisticsScreen, mode: str) -> None:
        """Set the layout as the main screen does; the fixture's screen binds no handler."""
        screen.layout_mode = mode
        screen.on_layout_mode(screen, mode)

    def test_a_change_of_layout_changes_the_chart_on_show(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        self._with_page_charts(statistics_dir)
        screen.is_visible = True
        screen.show_stat(statistics_dir / "pages_per_year.png")

        self._lay_out(screen, "spread")
        assert screen.ids.stat_image.source == str(statistics_dir / "pages_per_year-page.png")

        self._lay_out(screen, "single")
        assert screen.ids.stat_image.source == str(statistics_dir / "pages_per_year.png")

    def test_a_change_of_layout_loads_nothing_when_the_file_is_the_same(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        screen.is_visible = True
        screen.show_stat(statistics_dir / CLOUD)  # the folder has no page-shaped one of it

        with patch.object(screen, "show_stat") as show_stat:
            self._lay_out(screen, "spread")

        show_stat.assert_not_called()

    def test_a_hidden_screen_loads_nothing_on_a_change_of_layout(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        self._with_page_charts(statistics_dir)
        screen.show_stat(statistics_dir / "pages_per_year.png")
        assert not screen.is_visible

        with patch.object(screen, "show_stat") as show_stat:
            self._lay_out(screen, "spread")

        show_stat.assert_not_called()

    def test_a_screen_that_has_shown_nothing_loads_nothing(self, screen: StatisticsScreen) -> None:
        screen.is_visible = True

        with patch.object(screen, "show_stat") as show_stat:
            self._lay_out(screen, "spread")

        show_stat.assert_not_called()


class TestListOpenedByMouse:
    """The keys take over a list the mouse opened."""

    def test_an_open_list_not_the_keys_says_so(self, screen: StatisticsScreen) -> None:
        assert screen.has_list_open_without_the_keys() is False
        for tab in screen._list_tabs:
            _open_on_screen(tab)
            screen._dropdown_nav_mode = False
            assert screen.has_list_open_without_the_keys() is True
            screen._dropdown_nav_mode = True
            assert screen.has_list_open_without_the_keys() is False
            screen._dropdown_nav_mode = False
            _list(tab).parent = None
            assert screen.has_list_open_without_the_keys() is False

    def test_closing_it_dismisses_the_list_that_is_open(self, screen: StatisticsScreen) -> None:
        _open_on_screen(_clouds(screen))

        screen.close_open_list()

        _list(_clouds(screen)).dismiss.assert_called_once_with()
        _list(_speech(screen)).dismiss.assert_not_called()

    def test_the_keys_land_on_its_first_row_with_the_ring_on_its_tab(
        self, screen: StatisticsScreen, loguru_sink: list[str]
    ) -> None:
        # The keys opened Speech before; the mouse has since opened Word Clouds.
        screen._on_list_tab_pressed(_speech(screen))
        clouds = _clouds(screen)
        _open_on_screen(clouds)
        on_exit = MagicMock()
        with (
            patch.object(statistics_screen_module, "update_focus_in_list") as focus_tab,
            patch.object(screen, "_enter_dropdown_nav") as enter_list,
        ):
            screen.take_keys_onto_open_list(on_exit)
        assert screen._nav_active is True
        assert screen._nav_on_exit_request is on_exit
        assert screen._stat_buttons[screen._nav_focused_idx] is clouds.button
        assert screen._get_dropdown_buttons() == _list(clouds).container.children[::-1]
        focus_tab.assert_called_once()
        enter_list.assert_called_once_with()
        assert "StatisticsScreen: entered nav focus." in loguru_sink


def _shown(screen: StatisticsScreen) -> str | None:
    return screen._shown_stat.name if screen._shown_stat is not None else None


def _focused_tab(screen: StatisticsScreen) -> object:
    return screen._stat_buttons[screen._nav_focused_idx]


@pytest.fixture
def keyed_screen(screen: StatisticsScreen) -> Generator[StatisticsScreen]:
    """Yield the screen on its first chart with the keys on its tabs, the ring not drawn."""
    with (
        patch.object(statistics_screen_module, "update_focus_in_list"),
        patch.object(statistics_screen_module, "clear_focus_in_list"),
    ):
        screen.on_is_visible(screen, value=True)
        screen.enter_nav_focus(MagicMock())
        yield screen


class TestSteppingThroughTheImages:
    """Left and Right show the image before and after, through the tabs and the lists' rows."""

    def test_the_order_is_each_tabs_chart_then_each_lists_rows(
        self, screen: StatisticsScreen
    ) -> None:
        assert [filename for _tab, filename in screen._sequence] == EVERY_IMAGE
        tabs = [tab for tab, _filename in screen._sequence]
        assert tabs[:NUM_CHART_TABS] == screen._stat_buttons[:NUM_CHART_TABS]
        assert tabs[NUM_CHART_TABS:] == [_speech(screen).button] * 2 + [_clouds(screen).button]
        assert _speech(screen).files == SPEECH_CHARTS
        assert _clouds(screen).files == (CLOUD,)

    def test_right_shows_the_next_chart_with_the_ring_on_its_tab(
        self, keyed_screen: StatisticsScreen, statistics_dir: Path, loguru_sink: list[str]
    ) -> None:
        screen = keyed_screen
        with patch.object(statistics_screen_module, "update_focus_in_list") as ring:
            assert screen.handle_key(KEY_RIGHT) is True

        assert screen._shown_stat == statistics_dir / EVERY_IMAGE[1]
        assert screen._nav_focused_idx == 1
        assert screen._stat_buttons[1].state == "down"
        ring.assert_called_once_with(
            screen._stat_buttons, 1, statistics_screen_module.MENU_FOCUS_HIGHLIGHT_GROUP
        )
        assert f'Statistics: stepped on to "{EVERY_IMAGE[1]}".' in loguru_sink

    def test_left_goes_back_to_the_chart_before(self, keyed_screen: StatisticsScreen) -> None:
        screen = keyed_screen
        screen.handle_key(KEY_RIGHT)
        screen.handle_key(KEY_RIGHT)

        assert screen.handle_key(KEY_LEFT) is True

        assert _shown(screen) == EVERY_IMAGE[1]
        assert screen._nav_focused_idx == 1

    def test_left_from_the_first_goes_round_to_the_last_lists_last_row(
        self, keyed_screen: StatisticsScreen, loguru_sink: list[str]
    ) -> None:
        screen = keyed_screen

        screen.handle_key(KEY_LEFT)

        assert _shown(screen) == CLOUD
        assert _focused_tab(screen) is _clouds(screen).button
        assert _button(_clouds(screen)).state == "down"
        assert f'Statistics: stepped back to "{CLOUD}".' in loguru_sink

    def test_right_from_the_last_goes_round_to_the_first(
        self, keyed_screen: StatisticsScreen
    ) -> None:
        screen = keyed_screen
        screen.handle_key(KEY_LEFT)

        screen.handle_key(KEY_RIGHT)

        assert _shown(screen) == EVERY_IMAGE[0]
        assert screen._nav_focused_idx == 0

    def test_the_ring_stays_on_a_lists_tab_through_its_rows(
        self, keyed_screen: StatisticsScreen
    ) -> None:
        screen = keyed_screen
        shown = []
        for _step in EVERY_IMAGE[1:]:
            screen.handle_key(KEY_RIGHT)
            shown.append((_shown(screen), _focused_tab(screen)))

        speech, clouds = _speech(screen).button, _clouds(screen).button
        assert shown[NUM_CHART_TABS - 1 :] == [
            (SPEECH_CHARTS[0], speech),
            (SPEECH_CHARTS[1], speech),
            (CLOUD, clouds),
        ]
        assert [name for name, _tab in shown] == EVERY_IMAGE[1:]

    def test_a_step_closes_a_list_that_is_open(self, keyed_screen: StatisticsScreen) -> None:
        screen = keyed_screen
        _open_on_screen(_clouds(screen))

        screen.step_stat(1)

        _list(_clouds(screen)).dismiss.assert_called_once_with()
        _list(_speech(screen)).dismiss.assert_not_called()

    def test_a_step_without_the_keys_draws_no_ring(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        screen.on_is_visible(screen, value=True)
        with patch.object(statistics_screen_module, "update_focus_in_list") as ring:
            screen.step_stat(1)

        assert screen._shown_stat == statistics_dir / EVERY_IMAGE[1]
        assert screen._stat_buttons[1].state == "down"
        ring.assert_not_called()
        assert screen._nav_focused_idx == 0

    @pytest.mark.parametrize("delta", [1, -1])
    def test_with_nothing_on_show_a_step_shows_the_first(
        self, screen: StatisticsScreen, delta: int
    ) -> None:
        screen.step_stat(delta)

        assert _shown(screen) == EVERY_IMAGE[0]

    def test_with_an_image_of_no_tab_on_show_a_step_shows_the_first(
        self, screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        screen.show_stat(statistics_dir / "of_no_tab.png")

        screen.step_stat(1)

        assert _shown(screen) == EVERY_IMAGE[0]

    def test_with_no_tabs_a_step_shows_nothing(
        self, screen: StatisticsScreen, loguru_sink: list[str]
    ) -> None:
        screen._sequence.clear()

        screen.step_stat(1)

        assert screen._shown_stat is None
        assert not [line for line in loguru_sink if "stepped" in line]

    def test_the_keys_start_on_the_tab_of_the_image_on_show(self, screen: StatisticsScreen) -> None:
        screen.on_is_visible(screen, value=True)
        clouds = _clouds(screen)
        screen._on_list_item_selected(clouds, CLOUD)  # a tap chose a cloud

        with patch.object(statistics_screen_module, "update_focus_in_list") as ring:
            screen.enter_nav_focus(MagicMock())

        assert _focused_tab(screen) is clouds.button
        ring.assert_called_once_with(
            screen._stat_buttons,
            NUM_TABS - 1,
            statistics_screen_module.MENU_FOCUS_HIGHLIGHT_GROUP,
        )

    def test_return_on_a_list_tab_opens_the_list_at_the_row_on_show(
        self, keyed_screen: StatisticsScreen
    ) -> None:
        screen = keyed_screen
        speech = _speech(screen)
        for _step in range(NUM_CHART_TABS + 1):
            screen.handle_key(KEY_RIGHT)
        assert _shown(screen) == SPEECH_CHARTS[1]
        _button(speech).trigger_action.side_effect = lambda: screen._on_list_tab_pressed(speech)

        with (
            patch.object(statistics_screen_module.Clock, "schedule_once") as schedule,
            patch.object(screen, "_enter_dropdown_nav") as enter_list,
        ):
            screen.handle_key(KEY_ENTER)
            schedule.call_args[0][0](0)

        enter_list.assert_called_once_with(1)

    def test_the_row_on_show_is_a_lists_own(self, screen: StatisticsScreen) -> None:
        screen._on_list_item_selected(_speech(screen), SPEECH_CHARTS[1])

        assert screen._row_on_show(_speech(screen)) == 1
        assert screen._row_on_show(_clouds(screen)) == 0
        assert screen._row_on_show(None) == 0


def test_a_list_the_mouse_closes_leaves_no_list_navigation(
    screen: StatisticsScreen, loguru_sink: list[str]
) -> None:
    """A list the keys were never on is dismissed, and that is all that is said."""
    screen._on_dropdown_dismissed(None)

    assert reader_keyboard_nav_module.DROPDOWN_DISMISSED_LOG in loguru_sink
    assert log_markers.STATISTICS_EXITED_DROPDOWN not in loguru_sink


class TestATapOnTheImage:
    """A tap on the image's right half shows the next image, on its left the one before."""

    @staticmethod
    def _image(screen: StatisticsScreen, *, hit: bool = True) -> MagicMock:
        """Place the image at (100, 0), 800 wide and 600 high: its middle is at x = 500."""
        image = screen.ids.stat_image
        image.collide_point.return_value = hit
        image.x, image.y, image.width, image.height = 100, 0, 800, 600
        return image

    @pytest.mark.parametrize(("x", "delta"), [(700, 1), (500, 1), (499, -1), (10, -1)])
    def test_the_half_tapped_says_which_way(
        self, screen: StatisticsScreen, x: int, delta: int
    ) -> None:
        image = self._image(screen)
        screen.is_visible = True
        with (
            patch.object(screen, "step_stat") as step,
            patch.object(FloatLayout, "on_touch_down") as to_the_children,
        ):
            assert screen.on_touch_down(MagicMock(button="left", x=x, y=300)) is True

        image.collide_point.assert_called_once_with(x, 300)
        step.assert_called_once_with(delta)
        to_the_children.assert_not_called()

    def test_a_finger_on_a_touchscreen_is_a_tap(self, screen: StatisticsScreen) -> None:
        self._image(screen)
        screen.is_visible = True
        with patch.object(screen, "step_stat") as step:
            assert screen.on_touch_down(MagicMock(button=None, x=700, y=300)) is True

        step.assert_called_once_with(1)

    @pytest.mark.parametrize("taken", [True, False])
    def test_a_tap_off_the_image_is_the_tab_rows(
        self, screen: StatisticsScreen, *, taken: bool
    ) -> None:
        self._image(screen, hit=False)
        screen.is_visible = True
        touch = MagicMock(button="left", x=700, y=990)
        with (
            patch.object(screen, "step_stat") as step,
            patch.object(FloatLayout, "on_touch_down", return_value=taken) as to_the_children,
        ):
            assert screen.on_touch_down(touch) is taken

        step.assert_not_called()
        to_the_children.assert_called_once_with(touch)

    @pytest.mark.parametrize("button", ["scrollup", "scrolldown", "right", "middle"])
    def test_a_wheel_tick_or_another_button_steps_nothing(
        self, screen: StatisticsScreen, button: str
    ) -> None:
        self._image(screen)
        screen.is_visible = True
        with (
            patch.object(screen, "step_stat") as step,
            patch.object(FloatLayout, "on_touch_down", return_value=False),
        ):
            assert screen.on_touch_down(MagicMock(button=button, x=700, y=300)) is False

        step.assert_not_called()

    def test_a_gui_test_is_told_the_two_halves(self, screen: StatisticsScreen) -> None:
        self._image(screen)
        screen.is_visible = True
        with patch.object(screen, "to_window", side_effect=lambda x, y: (x + 7, y + 3)):
            regions = screen.tap_target_regions()

        # Window pixels; the halves meet where a tap changes its way.
        assert regions == {
            PREVIOUS_IMAGE_REGION: (107, 3, 400, 600),
            NEXT_IMAGE_REGION: (507, 3, 400, 600),
        }

    def test_a_hidden_screen_has_no_halves_to_tap(self, screen: StatisticsScreen) -> None:
        self._image(screen)
        screen.is_visible = False

        assert screen.tap_target_regions() == {}

    def test_a_hidden_screen_takes_no_tap(self, screen: StatisticsScreen) -> None:
        # Hidden, the screen keeps its place under the one on show.
        self._image(screen)
        screen.is_visible = False
        with (
            patch.object(screen, "step_stat") as step,
            patch.object(FloatLayout, "on_touch_down", return_value=False),
        ):
            assert screen.on_touch_down(MagicMock(button="left", x=700, y=300)) is False

        step.assert_not_called()

    def test_a_tap_steps_from_the_image_on_show(
        self, screen: StatisticsScreen, loguru_sink: list[str]
    ) -> None:
        self._image(screen)
        screen.is_visible = True
        screen.on_is_visible(screen, value=True)  # shows the first chart
        assert _shown(screen) == EVERY_IMAGE[0]

        screen.on_touch_down(MagicMock(button="left", x=700, y=300))
        screen.on_touch_down(MagicMock(button="left", x=700, y=300))
        screen.on_touch_down(MagicMock(button="left", x=10, y=300))

        assert _shown(screen) == EVERY_IMAGE[1]
        assert [line for line in loguru_sink if "stepped" in line] == [
            f'Statistics: stepped on to "{EVERY_IMAGE[1]}".',
            f'Statistics: stepped on to "{EVERY_IMAGE[2]}".',
            f'Statistics: stepped back to "{EVERY_IMAGE[1]}".',
        ]


@pytest.fixture
def real_tabs_screen(statistics_dir: Path) -> Generator[StatisticsScreen]:
    """Build the screen with real tabs in their real toggle group; the rest mocked.

    Mock tabs take any state they are given, so two tabs marked at once, and a tab
    marked for a list nothing was chosen from, passed every test (2026-11-13).
    """
    with _without_the_kv_file():
        yield StatisticsScreen(statistics_dir=statistics_dir)


class TestATabsShareOfTheRow:
    """A tab is as wide as its longest word asks: with ten tabs of one width a word was cut."""

    @pytest.mark.parametrize(
        ("label", "letters"),
        [("Speech", 6), ("Top Characters", 10), ("Payment Rate ($/page)", 8), ("Circulation", 11)],
    )
    def test_a_tabs_weight_is_its_longest_word_and_a_margin(self, label: str, letters: int) -> None:
        assert tab_weight(label) == letters + 2

    def test_a_tab_with_no_label_has_the_margin_alone(self) -> None:
        assert tab_weight("") == 2

    def test_each_tab_has_its_weight_of_the_rows_width(
        self, real_tabs_screen: StatisticsScreen
    ) -> None:
        for tab in real_tabs_screen._stat_buttons:
            assert tab.size_hint_x == tab_weight(tab.text), tab.text
        widest = max(real_tabs_screen._stat_buttons, key=lambda tab: tab.size_hint_x)
        assert widest.text == "Top Locations"


def _marked(screen: StatisticsScreen) -> list[str]:
    return [tab.text for tab in screen._stat_buttons if tab.state == "down"]


class TestTheOneMarkedTab:
    """Exactly one tab is marked: the one whose chart is on show."""

    def test_the_tabs_are_real_toggle_buttons_in_one_group(
        self, real_tabs_screen: StatisticsScreen
    ) -> None:
        assert all(type(tab) is StatMenuButton for tab in real_tabs_screen._stat_buttons)
        assert [tab.text for tab in real_tabs_screen._stat_buttons[NUM_CHART_TABS:]] == [
            SPEECH_MENU,
            WORD_CLOUDS_MENU,
        ]
        assert {tab.group for tab in real_tabs_screen._stat_buttons} == {"stats"}
        assert _marked(real_tabs_screen) == []

    def test_coming_back_to_the_screen_marks_only_the_first_tab(
        self, real_tabs_screen: StatisticsScreen
    ) -> None:
        """The first tab was set down beside the one pressed before leaving."""
        screen = real_tabs_screen
        first, third = screen._stat_buttons[0], screen._stat_buttons[2]
        screen.on_is_visible(screen, value=True)
        third.trigger_action(duration=0)
        assert _marked(screen) == [third.text]

        screen.on_is_visible(screen, value=False)
        screen.on_is_visible(screen, value=True)

        assert _marked(screen) == [first.text]

    @pytest.mark.parametrize("which", [0, 1])
    def test_a_list_closed_with_nothing_chosen_leaves_the_shown_tab_marked(
        self, real_tabs_screen: StatisticsScreen, which: int
    ) -> None:
        screen = real_tabs_screen
        second, list_tab = screen._stat_buttons[1], screen._list_tabs[which]
        second.trigger_action(duration=0)

        list_tab.button.trigger_action(duration=0)  # opens the list; nothing is chosen

        assert _marked(screen) == [second.text]
        _list(list_tab).open_if_shown.assert_called_once_with(list_tab.button)

    @pytest.mark.parametrize("which", [0, 1])
    def test_choosing_from_a_list_marks_that_lists_tab(
        self, real_tabs_screen: StatisticsScreen, which: int
    ) -> None:
        screen = real_tabs_screen
        second, list_tab = screen._stat_buttons[1], screen._list_tabs[which]
        second.trigger_action(duration=0)
        list_tab.button.trigger_action(duration=0)

        screen._on_list_item_selected(list_tab, CLOUD)

        assert _marked(screen) == [list_tab.button.text]

    def test_opening_the_list_again_keeps_its_tab_marked(
        self, real_tabs_screen: StatisticsScreen
    ) -> None:
        screen = real_tabs_screen
        speech = _speech(screen)
        speech.button.trigger_action(duration=0)
        screen._on_list_item_selected(speech, SPEECH_CHARTS[0])

        speech.button.trigger_action(duration=0)

        assert _marked(screen) == [SPEECH_MENU]
        assert _list(speech).open_if_shown.call_count == 2

    def test_opening_the_other_list_keeps_the_shown_lists_tab_marked(
        self, real_tabs_screen: StatisticsScreen
    ) -> None:
        screen = real_tabs_screen
        speech, clouds = screen._list_tabs
        speech.button.trigger_action(duration=0)
        screen._on_list_item_selected(speech, SPEECH_CHARTS[0])

        clouds.button.trigger_action(duration=0)  # opens Word Clouds; nothing is chosen

        assert _marked(screen) == [SPEECH_MENU]

    def test_a_pressed_tab_shows_its_own_chart(
        self, real_tabs_screen: StatisticsScreen, statistics_dir: Path
    ) -> None:
        screen = real_tabs_screen
        with patch.object(screen, "show_stat") as show_stat:
            screen._stat_buttons[1].trigger_action(duration=0)
        _label, filename = statistics_screen_module.CHART_ITEMS[1]
        show_stat.assert_called_once_with(statistics_dir / filename)


def test_with_the_list_open_the_keys_go_to_it(screen: StatisticsScreen) -> None:
    screen._nav_active = True
    screen._dropdown_nav_mode = True
    with (
        patch.object(screen, "_handle_dropdown_key", return_value=True) as list_key,
        patch.object(screen, "_handle_tab_key") as tab_key,
    ):
        assert screen.handle_key(KEY_DOWN) is True
    list_key.assert_called_once_with(KEY_DOWN)
    tab_key.assert_not_called()


class TestStatMenuButton:
    def test_the_selected_tab_cannot_be_pressed_off(self) -> None:
        button = StatMenuButton(group="stats-test")
        button.state = "down"

        button._do_press()

        assert button.state == "down"

    def test_a_press_selects_a_tab_and_releases_the_one_that_was(self) -> None:
        was, pressed = StatMenuButton(group="stats-test-2"), StatMenuButton(group="stats-test-2")
        was.state = "down"

        pressed._do_press()

        assert (was.state, pressed.state) == ("normal", "down")


class TestStatisticsScreenEdges:
    def test_becoming_hidden_selects_nothing(self, screen: StatisticsScreen) -> None:
        with patch.object(screen, "_on_screen_activated") as mock_activate:
            screen.on_is_visible(screen, value=False)
        mock_activate.assert_not_called()

    def test_with_no_tabs_activating_shows_nothing(self, screen: StatisticsScreen) -> None:
        screen._stat_buttons = []
        with patch.object(screen, "show_stat") as mock_show_stat:
            screen._on_screen_activated()
        mock_show_stat.assert_not_called()

    def test_dismissing_the_dropdown_dismisses_the_list_on_screen(
        self, screen: StatisticsScreen
    ) -> None:
        _open_on_screen(_speech(screen))

        screen._dismiss_dropdown()

        _list(_speech(screen)).dismiss.assert_called_once_with()
        _list(_clouds(screen)).dismiss.assert_not_called()

    def test_leaving_from_the_dropdown_leaves_its_navigation_too(
        self, screen: StatisticsScreen
    ) -> None:
        _open_on_screen(_clouds(screen))
        screen._dropdown_nav_mode = True
        with (
            patch.object(statistics_screen_module, "clear_focus_in_list"),
            patch.object(screen, "_exit_dropdown_nav") as exit_dropdown_nav,
        ):
            screen.exit_nav_focus()
        exit_dropdown_nav.assert_called_once_with()
        _list(_clouds(screen)).dismiss.assert_called_once_with()

    def test_leaving_with_the_lists_shut_dismisses_nothing(self, screen: StatisticsScreen) -> None:
        """Kivy's dismiss tells of a dismissal even of a list not open.

        Each leaving of the tabs then logged "Dropdown dismissed." for a list never
        opened: a line the GUI tests wait on.
        """
        with patch.object(statistics_screen_module, "clear_focus_in_list"):
            screen.exit_nav_focus()
        for tab in screen._list_tabs:
            _list(tab).dismiss.assert_not_called()
        assert screen._nav_active is False

    def test_leaving_with_no_list_built_still_leaves(self, screen: StatisticsScreen) -> None:
        screen._nav_active = True
        screen._list_tabs = []
        with patch.object(statistics_screen_module, "clear_focus_in_list"):
            screen.exit_nav_focus()
        assert screen._nav_active is False

    def test_without_focus_no_key_is_taken(self, screen: StatisticsScreen) -> None:
        assert screen.handle_key(statistics_screen_module.KEY_RIGHT) is False

    def test_escape_with_no_one_to_hand_focus_back_to_is_still_taken(
        self, screen: StatisticsScreen
    ) -> None:
        with patch.object(statistics_screen_module, "update_focus_in_list"):
            screen.enter_nav_focus(MagicMock())
        screen._nav_on_exit_request = None
        assert screen.handle_key(KEY_ESCAPE) is True

    def test_an_unused_key_on_the_tabs_is_handed_back(self, screen: StatisticsScreen) -> None:
        with patch.object(statistics_screen_module, "update_focus_in_list"):
            screen.enter_nav_focus(MagicMock())
        assert screen.handle_key(KEY_DOWN) is False
