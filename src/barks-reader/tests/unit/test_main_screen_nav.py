# ruff: noqa: SLF001

from __future__ import annotations

from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, patch

import pytest
from barks_reader.core import log_markers
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_ESCAPE,
    KEY_LEFT,
    KEY_NUMPAD_ENTER,
    KEY_RIGHT,
    KEY_TAB,
    KEY_UP,
)
from barks_reader.core.navigation import (
    Destination,
    HistoryDestination,
    IndexDestination,
    LocationsIndexDestination,
    MainIndexDestination,
    NamesIndexDestination,
    SpeechIndexDestination,
    SpeechWordsDestination,
    StatisticsDestination,
    TitleDestination,
)
from barks_reader.core.testing import fake_fanta_info
from barks_reader.ui import main_screen_nav as nav_module
from barks_reader.ui.main_screen_nav import MainScreenNavigation
from barks_reader.ui.tree_view_nodes import ButtonTreeViewNode, TitleTreeViewNode

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

    from barks_reader.ui.screen_bundle import ScreenBundle


_BOTTOM_SCREEN_ATTRS = (
    "_main_index_screen",
    "_speech_index_screen",
    "_names_index_screen",
    "_locations_index_screen",
    "_statistics_screen",
    "_history_screen",
)


def _title_node() -> MagicMock:
    """Return a title row as the tree builds it: with its story's destination."""
    return MagicMock(
        spec=TitleTreeViewNode, destination=TitleDestination(fanta_info=fake_fanta_info())
    )


class FakeTrigger:
    """A restartable one-shot timer that tests fire manually."""

    def __init__(self) -> None:
        self._callback: Callable[[float], None] | None = None
        self.scheduled = False
        self.cancel_count = 0

    def set_callback(self, callback: Callable[[float], None]) -> None:
        self._callback = callback

    def __call__(self) -> None:
        self.scheduled = True

    def cancel(self) -> None:
        self.scheduled = False
        self.cancel_count += 1

    def fire(self) -> None:
        assert self._callback is not None
        self.scheduled = False
        self._callback(0.0)


@pytest.fixture
def fake_trigger() -> FakeTrigger:
    return FakeTrigger()


@pytest.fixture
def fake_time() -> list[float]:
    return [0.0]


@pytest.fixture
def nav(
    screens: ScreenBundle, fake_trigger: FakeTrigger, fake_time: list[float]
) -> Generator[MainScreenNavigation]:
    enter_menu_mode = MagicMock()
    handle_menu_key = MagicMock(return_value=True)
    is_in_menu_mode = MagicMock(return_value=False)

    def trigger_factory(callback: Callable[[float], None], _timeout: float) -> FakeTrigger:
        fake_trigger.set_callback(callback)
        return fake_trigger

    with (
        patch.object(nav_module, "draw_focus_highlight"),
        patch.object(nav_module, "clear_focus_highlight"),
    ):
        n = MainScreenNavigation(
            screens=screens,
            tree_view_manager=MagicMock(),
            bottom_base_view_screen=MagicMock(),
            enter_menu_mode=enter_menu_mode,
            handle_menu_key=handle_menu_key,
            is_in_menu_mode=is_in_menu_mode,
            trigger_factory=trigger_factory,
            now_fn=lambda: fake_time[0],
        )
        yield n


class TestHandleKey:
    def test_delegates_to_menu_when_in_menu_mode(self, nav: MainScreenNavigation) -> None:
        nav._is_in_menu_mode.return_value = True  # ty: ignore[missing-attribute]
        nav._handle_menu_key.return_value = True  # ty: ignore[missing-attribute]

        assert nav.handle_key(KEY_ENTER) is True
        nav._handle_menu_key.assert_called_once_with(KEY_ENTER)  # ty: ignore[missing-attribute]

    def test_delegates_to_tree_key_by_default(self, nav: MainScreenNavigation) -> None:
        result = nav.handle_key(KEY_ESCAPE)

        assert result is True
        nav._enter_menu_mode.assert_called_once()  # ty: ignore[missing-attribute]

    def test_delegates_to_bottom_key_when_in_bottom_focus(self, nav: MainScreenNavigation) -> None:
        # Set up: no visible screens so bottom key falls through to fun/title checks
        nav._focus_region = nav._focus_region.__class__(2)  # BOTTOM
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        # Escape should exit bottom focus
        result = nav.handle_key(KEY_ESCAPE)
        assert result is True
        assert nav._focus_region.name == "TREE"


class TestHandleTreeKey:
    def test_escape_enters_menu_mode(self, nav: MainScreenNavigation) -> None:
        assert nav._handle_tree_key(KEY_ESCAPE) is True
        nav._enter_menu_mode.assert_called_once()  # ty: ignore[missing-attribute]

    def test_alt_escape_enters_menu_mode(self, nav: MainScreenNavigation) -> None:
        from barks_reader.core.keys import set_alt_escape_key  # noqa: PLC0415

        backspace = 8
        set_alt_escape_key(backspace)
        try:
            assert nav._handle_tree_key(backspace) is True
            nav._enter_menu_mode.assert_called_once()  # ty: ignore[missing-attribute]
        finally:
            set_alt_escape_key(0)

    def test_tab_is_unhandled(self, nav: MainScreenNavigation) -> None:
        # Tab handling was removed; Enter enters the bottom zone instead.
        assert nav._handle_tree_key(KEY_TAB) is False

    def test_up_moves_tree(self, nav: MainScreenNavigation) -> None:
        nav._tree_view_screen.get_visible_nodes.return_value = [MagicMock(), MagicMock()]  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        assert nav._handle_tree_key(KEY_UP) is True
        nav._tree_view_screen.select_node.assert_called_once()  # ty: ignore[missing-attribute]

    def test_down_moves_tree(self, nav: MainScreenNavigation) -> None:
        nav._tree_view_screen.get_visible_nodes.return_value = [MagicMock(), MagicMock()]  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        assert nav._handle_tree_key(KEY_DOWN) is True
        nav._tree_view_screen.select_node.assert_called_once()  # ty: ignore[missing-attribute]

    def test_left_collapses(self, nav: MainScreenNavigation) -> None:
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        assert nav._handle_tree_key(KEY_LEFT) is True

    def test_enter_activates(self, nav: MainScreenNavigation) -> None:
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        assert nav._handle_tree_key(KEY_ENTER) is True

    def test_numpad_enter_activates(self, nav: MainScreenNavigation) -> None:
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        assert nav._handle_tree_key(KEY_NUMPAD_ENTER) is True

    def test_right_enters_bottom_focus_when_title_visible(self, nav: MainScreenNavigation) -> None:
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        assert nav._handle_tree_key(KEY_RIGHT) is True

        assert nav.is_in_bottom_focus
        nav._bottom_title_view_screen.enter_nav_focus.assert_called_once()  # ty: ignore[missing-attribute]

    def test_right_with_no_bottom_screen_stays_in_tree(self, nav: MainScreenNavigation) -> None:
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        assert nav._handle_tree_key(KEY_RIGHT) is True

        assert not nav.is_in_bottom_focus

    def test_unhandled_key_returns_false(self, nav: MainScreenNavigation) -> None:
        assert nav._handle_tree_key(999) is False


class TestHandleBottomKey:
    def test_tab_no_longer_exits_bottom_focus(self, nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(2)  # BOTTOM
        # No active nav screen
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False

        # Tab is inert now; only Escape backs out of the bottom zone.
        assert nav._handle_bottom_key(KEY_TAB) is False
        assert nav.is_in_bottom_focus

    def test_escape_exits_bottom_focus(self, nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(2)
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False

        assert nav._handle_bottom_key(KEY_ESCAPE) is True
        assert not nav.is_in_bottom_focus

    def test_delegates_to_nav_screen(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = True
        nav._main_index_screen.handle_key.return_value = True  # ty: ignore[missing-attribute]
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        assert nav._handle_bottom_key(KEY_DOWN) is True
        nav._main_index_screen.handle_key.assert_called_once_with(KEY_DOWN)  # ty: ignore[missing-attribute]

    def test_tab_on_nav_screen_is_delegated(self, nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(2)
        nav._main_index_screen.is_visible = True
        nav._main_index_screen.handle_key.return_value = False  # ty: ignore[missing-attribute]
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        # Tab is passed to the active screen like any other key, not intercepted.
        assert nav._handle_bottom_key(KEY_TAB) is False
        nav._main_index_screen.handle_key.assert_called_once_with(KEY_TAB)  # ty: ignore[missing-attribute]
        nav._main_index_screen.exit_nav_focus.assert_not_called()  # ty: ignore[missing-attribute]

    def test_fun_view_keys_delegate_to_screen(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = False
        nav._fun_image_view_screen.handle_key.return_value = True  # ty: ignore[missing-attribute]

        assert nav._handle_bottom_key(KEY_LEFT) is True
        nav._fun_image_view_screen.handle_key.assert_called_once_with(KEY_LEFT)  # ty: ignore[missing-attribute]

    def test_title_view_keys_delegate_to_screen(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.handle_key.return_value = True  # ty: ignore[missing-attribute]

        assert nav._handle_bottom_key(KEY_ENTER) is True
        nav._bottom_title_view_screen.handle_key.assert_called_once_with(KEY_ENTER)  # ty: ignore[missing-attribute]

    def test_title_view_escape_is_delegated_not_intercepted(
        self, nav: MainScreenNavigation
    ) -> None:
        """Escape goes to the title screen (which exits via its exit-request callback)."""
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.handle_key.return_value = True  # ty: ignore[missing-attribute]

        assert nav._handle_bottom_key(KEY_ESCAPE) is True
        nav._bottom_title_view_screen.handle_key.assert_called_once_with(KEY_ESCAPE)  # ty: ignore[missing-attribute]

    def test_title_view_lazily_enters_nav_focus(self, nav: MainScreenNavigation) -> None:
        """The fun view's goto-title lands here with BOTTOM focus but no nav entry yet."""
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_nav_active = False  # ty: ignore[invalid-assignment]
        nav._bottom_title_view_screen.handle_key.return_value = True  # ty: ignore[missing-attribute]

        assert nav._handle_bottom_key(KEY_DOWN) is True
        nav._bottom_title_view_screen.enter_nav_focus.assert_called_once_with(  # ty: ignore[missing-attribute]
            nav.exit_bottom_focus
        )
        nav._bottom_title_view_screen.handle_key.assert_called_once_with(KEY_DOWN)  # ty: ignore[missing-attribute]

    def test_title_view_not_reentered_when_nav_active(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_nav_active = True  # ty: ignore[invalid-assignment]

        nav._handle_bottom_key(KEY_DOWN)

        nav._bottom_title_view_screen.enter_nav_focus.assert_not_called()  # ty: ignore[missing-attribute]

    def test_fun_view_takes_precedence_over_title_view(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = True
        nav._fun_image_view_screen.handle_key.return_value = True  # ty: ignore[missing-attribute]

        assert nav._handle_bottom_key(KEY_LEFT) is True
        nav._fun_image_view_screen.handle_key.assert_called_once_with(KEY_LEFT)  # ty: ignore[missing-attribute]
        nav._bottom_title_view_screen.handle_key.assert_not_called()  # ty: ignore[missing-attribute]


class TestTreeNavMove:
    def test_no_visible_nodes(self, nav: MainScreenNavigation) -> None:
        nav._tree_view_screen.get_visible_nodes.return_value = []  # ty: ignore[missing-attribute]

        nav._tree_nav_move(1)

        nav._tree_view_screen.select_node.assert_not_called()  # ty: ignore[missing-attribute]

    def test_no_selection_delta_positive(self, nav: MainScreenNavigation) -> None:
        nodes = [MagicMock(), MagicMock(), MagicMock()]
        nav._tree_view_screen.get_visible_nodes.return_value = nodes  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        nav._tree_nav_move(1)

        nav._tree_view_screen.select_node.assert_called_with(nodes[0])  # ty: ignore[missing-attribute]

    def test_no_selection_delta_negative(self, nav: MainScreenNavigation) -> None:
        nodes = [MagicMock(), MagicMock(), MagicMock()]
        nav._tree_view_screen.get_visible_nodes.return_value = nodes  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        nav._tree_nav_move(-1)

        nav._tree_view_screen.select_node.assert_called_with(nodes[2])  # ty: ignore[missing-attribute]

    def test_move_down_from_middle(self, nav: MainScreenNavigation) -> None:
        nodes = [MagicMock(), MagicMock(), MagicMock()]
        nav._tree_view_screen.get_visible_nodes.return_value = nodes  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = nodes[1]  # ty: ignore[missing-attribute]

        nav._tree_nav_move(1)

        nav._tree_view_screen.select_node.assert_called_with(nodes[2])  # ty: ignore[missing-attribute]
        # Through the manager: a scroll to a node lets go of any pin under way.
        nav._tree_view_manager.scroll_to_node.assert_called_with(nodes[2])  # ty: ignore[missing-attribute]

    def test_clamps_at_end(self, nav: MainScreenNavigation) -> None:
        nodes = [MagicMock(), MagicMock()]
        nav._tree_view_screen.get_visible_nodes.return_value = nodes  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = nodes[1]  # ty: ignore[missing-attribute]

        nav._tree_nav_move(1)

        nav._tree_view_screen.select_node.assert_called_with(nodes[1])  # ty: ignore[missing-attribute]

    def test_renders_title_node_immediately_on_discrete_press(
        self, nav: MainScreenNavigation, fake_trigger: FakeTrigger
    ) -> None:
        title_node = _title_node()
        nav._tree_view_screen.get_visible_nodes.return_value = [title_node]  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        nav._tree_nav_move(1)

        nav._tree_view_screen.select_node.assert_called_with(title_node)  # ty: ignore[missing-attribute]
        nav._tree_view_manager.scroll_to_node.assert_called_with(title_node)  # ty: ignore[missing-attribute]
        nav._tree_view_manager.render_title_node.assert_called_once_with(title_node)  # ty: ignore[missing-attribute]
        assert not fake_trigger.scheduled


class TestTitleRenderDebounce:
    @staticmethod
    def _setup_title_nodes(nav: MainScreenNavigation, count: int) -> list[MagicMock]:
        """Set up title nodes with selection tracked through select_node calls."""
        nodes = [_title_node() for _ in range(count)]
        nav._tree_view_screen.get_visible_nodes.return_value = nodes  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        def track_selection(node: MagicMock) -> None:
            nav._tree_view_screen.get_selected_node.return_value = node  # ty: ignore[missing-attribute]

        nav._tree_view_screen.select_node.side_effect = track_selection  # ty: ignore[missing-attribute]
        return nodes

    def test_rapid_press_defers_render(
        self, nav: MainScreenNavigation, fake_trigger: FakeTrigger, fake_time: list[float]
    ) -> None:
        nodes = self._setup_title_nodes(nav, 3)

        nav._tree_nav_move(1)  # Leading edge: renders nodes[0] immediately.
        fake_time[0] = 0.05
        nav._tree_nav_move(1)  # Rapid: render deferred.

        nav._tree_view_manager.render_title_node.assert_called_once_with(nodes[0])  # ty: ignore[missing-attribute]
        assert fake_trigger.scheduled
        assert nav._pending_view_node is nodes[1]

    def test_each_rapid_press_restarts_trigger(
        self, nav: MainScreenNavigation, fake_trigger: FakeTrigger, fake_time: list[float]
    ) -> None:
        self._setup_title_nodes(nav, 4)

        nav._tree_nav_move(1)
        for i in range(3):
            fake_time[0] += 0.05
            nav._tree_nav_move(1)
            assert fake_trigger.cancel_count == i + 1
            assert fake_trigger.scheduled

    def test_trigger_fire_renders_pending_node(
        self, nav: MainScreenNavigation, fake_trigger: FakeTrigger, fake_time: list[float]
    ) -> None:
        nodes = self._setup_title_nodes(nav, 3)

        nav._tree_nav_move(1)
        fake_time[0] = 0.05
        nav._tree_nav_move(1)
        fake_trigger.fire()

        nav._tree_view_manager.render_title_node.assert_called_with(nodes[1])  # ty: ignore[missing-attribute]
        assert nav._pending_view_node is None

    def test_trigger_fire_skips_stale_selection(
        self, nav: MainScreenNavigation, fake_trigger: FakeTrigger, fake_time: list[float]
    ) -> None:
        nodes = self._setup_title_nodes(nav, 3)

        nav._tree_nav_move(1)
        fake_time[0] = 0.05
        nav._tree_nav_move(1)
        # Selection moved elsewhere (e.g. mouse click) before the trigger fired.
        nav._tree_view_screen.get_selected_node.return_value = MagicMock()  # ty: ignore[missing-attribute]
        fake_trigger.fire()

        nav._tree_view_manager.render_title_node.assert_called_once_with(nodes[0])  # ty: ignore[missing-attribute]
        assert nav._pending_view_node is None

    def test_right_shows_the_title_still_waiting_before_the_keys_go_to_its_view(
        self, nav: MainScreenNavigation, fake_trigger: FakeTrigger, fake_time: list[float]
    ) -> None:
        """Right inside the wait put the keys on the title before: Enter opened that one."""
        nodes = self._setup_title_nodes(nav, 3)
        nav._tree_nav_move(1)
        fake_time[0] = 0.05
        nav._tree_nav_move(1)
        assert nav._pending_view_node is nodes[1]

        with patch.object(nav, "enter_bottom_focus") as enter:
            nav._tree_view_manager.render_title_node.side_effect = (  # ty: ignore[missing-attribute]
                lambda *_a, **_k: enter.assert_not_called()
            )
            assert nav._handle_tree_key(KEY_RIGHT) is True

        nav._tree_view_manager.render_title_node.assert_called_with(nodes[1])  # ty: ignore[missing-attribute]
        assert nav._pending_view_node is None
        assert not fake_trigger.scheduled
        enter.assert_called_once_with()

    def test_enter_cancels_pending_render(
        self, nav: MainScreenNavigation, fake_trigger: FakeTrigger, fake_time: list[float]
    ) -> None:
        nodes = self._setup_title_nodes(nav, 3)

        nav._tree_nav_move(1)
        fake_time[0] = 0.05
        nav._tree_nav_move(1)
        nav._tree_nav_activate()

        assert nav._pending_view_node is None
        assert not fake_trigger.scheduled
        # The bottom view was behind (a debounced render was pending), so Enter
        # renders the pending node synchronously rather than leaving it stale.
        nav._tree_view_manager.render_title_node.assert_called_with(nodes[1], scroll_to=True)  # ty: ignore[missing-attribute]
        nav._tree_view_manager.activate_node.assert_not_called()  # ty: ignore[missing-attribute]


class TestTreeNavActivate:
    def test_no_selection_does_nothing(self, nav: MainScreenNavigation) -> None:
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        nav._tree_nav_activate()

        nav._tree_view_manager.activate_node.assert_not_called()  # ty: ignore[missing-attribute]

    def test_title_node_enters_panel_focus_at_portal(self, nav: MainScreenNavigation) -> None:
        selected = _title_node()
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]
        nav._bottom_title_view_screen.is_visible = True

        with patch.object(nav_module, "Clock") as mock_clock:
            nav._tree_nav_activate()
            # Focus entry is deferred a frame; run the scheduled callback.
            mock_clock.schedule_once.call_args[0][0](0)

        # The bottom title view already shows this title (no pending render), so Enter
        # does not re-render it — that avoided the jarring top-view re-roll flash.
        nav._tree_view_manager.render_title_node.assert_not_called()  # ty: ignore[missing-attribute]
        nav._tree_view_manager.activate_node.assert_not_called()  # ty: ignore[missing-attribute]
        # Enter lands on the portal (read action) rather than launching the reader.
        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_called_once()  # ty: ignore[missing-attribute]
        assert nav.is_in_bottom_focus

    @pytest.mark.parametrize(
        ("destination", "screen_attr"),
        [
            (MainIndexDestination(), "_main_index_screen"),
            (SpeechIndexDestination(), "_speech_index_screen"),
            # Words, under the Speech Bubble Index, shows the speech index's screen.
            (SpeechWordsDestination(), "_speech_index_screen"),
            (NamesIndexDestination(), "_names_index_screen"),
            (LocationsIndexDestination(), "_locations_index_screen"),
            (StatisticsDestination(), "_statistics_screen"),
            (HistoryDestination(), "_history_screen"),
        ],
    )
    def test_a_node_with_a_bottom_screen_of_its_own_enters_it_when_visible(
        self, nav: MainScreenNavigation, destination: Destination, screen_attr: str
    ) -> None:
        """The screen is the destination's, whichever node object carries it."""
        selected = MagicMock(spec=ButtonTreeViewNode, destination=destination)
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]
        for hidden in set(_BOTTOM_SCREEN_ATTRS) - {screen_attr}:
            getattr(nav, hidden).is_visible = False
        screen = getattr(nav, screen_attr)
        screen.is_visible = True

        with patch.object(nav_module, "Clock"):
            nav._tree_nav_activate()

        assert nav.is_in_bottom_focus
        screen.enter_nav_focus.assert_called_once_with(nav.exit_bottom_focus)
        nav._tree_view_manager.activate_node.assert_not_called()  # ty: ignore[missing-attribute]

    @pytest.mark.parametrize(
        ("destination", "screen_attr"),
        [
            (MainIndexDestination(), "_main_index_screen"),
            (StatisticsDestination(), "_statistics_screen"),
            (HistoryDestination(), "_history_screen"),
        ],
    )
    def test_a_hidden_bottom_screen_is_shown_by_a_press_and_then_entered(
        self, nav: MainScreenNavigation, destination: Destination, screen_attr: str
    ) -> None:
        selected = MagicMock(spec=ButtonTreeViewNode, destination=destination)
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]
        getattr(nav, screen_attr).is_visible = False

        with patch.object(nav_module, "Clock") as mock_clock:
            nav._tree_nav_activate()

        nav._tree_view_manager.activate_node.assert_called_once_with(selected, by_enter=True)  # ty: ignore[missing-attribute]
        mock_clock.schedule_once.assert_called_once()
        assert not nav.is_in_bottom_focus

    def test_button_node_toggles_in_place(self, nav: MainScreenNavigation) -> None:
        """Enter on a closed parent opens it but keeps selection on it (mouse parity)."""
        selected = MagicMock(spec=ButtonTreeViewNode, destination=IndexDestination())
        selected.is_open = False
        selected.nodes = [MagicMock()]
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]
        nav._search_screen.is_visible = False

        with patch.object(nav_module, "Clock") as mock_clock:
            nav._tree_nav_activate()

        nav._tree_view_manager.activate_node.assert_called_with(selected, by_enter=True)  # ty: ignore[missing-attribute]
        nav._tree_view_screen.select_node.assert_not_called()  # ty: ignore[missing-attribute]
        mock_clock.schedule_once.assert_not_called()

    def test_a_node_with_no_destination_is_pressed(self, nav: MainScreenNavigation) -> None:
        selected = MagicMock(spec=ButtonTreeViewNode, destination=None)
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]
        nav._search_screen.is_visible = False

        with patch.object(nav_module, "Clock"):
            nav._tree_nav_activate()

        nav._tree_view_manager.activate_node.assert_called_once_with(selected, by_enter=True)  # ty: ignore[missing-attribute]


class TestTreeNavStepsAreNotGoneBackTo:
    """The arrows walk the tree in steps, which the back history does not remember."""

    @staticmethod
    def _order_of(nav: MainScreenNavigation) -> MagicMock:
        calls = MagicMock()
        tree_screen = cast("MagicMock", nav._tree_view_screen)
        stepping = tree_screen.stepping.return_value
        calls.attach_mock(stepping.__enter__, "enter")
        calls.attach_mock(stepping.__exit__, "exit")
        calls.attach_mock(tree_screen.select_node, "select")
        calls.attach_mock(cast("MagicMock", nav._tree_view_manager).activate_node, "activate")
        return calls

    def test_a_move_along_the_tree_selects_inside_stepping(self, nav: MainScreenNavigation) -> None:
        nodes = [MagicMock(), MagicMock()]
        nav._tree_view_screen.get_visible_nodes.return_value = nodes  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]
        calls = self._order_of(nav)

        nav._tree_nav_move(1)

        assert [c[0] for c in calls.mock_calls] == ["enter", "select", "exit"]

    def test_left_onto_a_closed_parent_selects_inside_stepping(
        self, nav: MainScreenNavigation
    ) -> None:
        parent = MagicMock(spec=ButtonTreeViewNode)
        parent.is_open = False
        selected = MagicMock()
        selected.parent_node = parent
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]
        calls = self._order_of(nav)

        nav._tree_nav_collapse_to_parent()

        assert [c[0] for c in calls.mock_calls] == ["enter", "select", "exit"]

    def test_left_collapsing_an_open_parent_selects_it_inside_stepping(
        self, nav: MainScreenNavigation
    ) -> None:
        parent = MagicMock(spec=ButtonTreeViewNode)
        parent.is_open = True
        selected = MagicMock()
        selected.parent_node = parent
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]
        nav._tree_view_screen.is_node_shown.return_value = True  # ty: ignore[missing-attribute]
        calls = self._order_of(nav)

        nav._tree_nav_collapse_to_parent()

        assert [c[0] for c in calls.mock_calls] == ["enter", "activate", "exit"]
        # Left is a step up, not Enter: the title rested on is still within reach.
        nav._tree_view_manager.activate_node.assert_called_once_with(parent)  # ty: ignore[missing-attribute]


class TestTreeNavCollapseToParent:
    def test_no_selection(self, nav: MainScreenNavigation) -> None:
        nav._tree_view_screen.get_selected_node.return_value = None  # ty: ignore[missing-attribute]

        nav._tree_nav_collapse_to_parent()

        nav._tree_view_manager.activate_node.assert_not_called()  # ty: ignore[missing-attribute]

    def test_open_button_node_collapses(self, nav: MainScreenNavigation) -> None:
        selected = MagicMock(spec=ButtonTreeViewNode)
        selected.is_open = True
        selected.nodes = [MagicMock()]
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]

        nav._tree_nav_collapse_to_parent()

        nav._tree_view_manager.activate_node.assert_called_with(selected)  # ty: ignore[missing-attribute]

    def test_child_node_collapses_a_shown_parent_where_it_is(
        self, nav: MainScreenNavigation
    ) -> None:
        """The collapse is pinned: a scroll to the parent would only let the pin go."""
        parent = MagicMock(spec=ButtonTreeViewNode)
        parent.is_open = True
        selected = MagicMock()
        selected.parent_node = parent
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]
        nav._tree_view_screen.is_node_shown.return_value = True  # ty: ignore[missing-attribute]

        nav._tree_nav_collapse_to_parent()

        nav._tree_view_manager.activate_node.assert_called_with(parent)  # ty: ignore[missing-attribute]
        nav._tree_view_manager.scroll_to_node.assert_not_called()  # ty: ignore[missing-attribute]
        nav._tree_view_screen.scroll_to_node.assert_not_called()  # ty: ignore[missing-attribute]

    def test_child_node_collapses_a_parent_off_the_screen_and_scrolls_to_it(
        self, nav: MainScreenNavigation
    ) -> None:
        parent = MagicMock(spec=ButtonTreeViewNode)
        parent.is_open = True
        selected = MagicMock()
        selected.parent_node = parent
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]
        nav._tree_view_screen.is_node_shown.return_value = False  # ty: ignore[missing-attribute]

        nav._tree_nav_collapse_to_parent()

        nav._tree_view_manager.activate_node.assert_called_with(parent)  # ty: ignore[missing-attribute]
        nav._tree_view_manager.scroll_to_node.assert_called_with(parent)  # ty: ignore[missing-attribute]

    def test_child_with_closed_parent_selects_without_activating(
        self, nav: MainScreenNavigation
    ) -> None:
        parent = MagicMock(spec=ButtonTreeViewNode)
        parent.is_open = False
        selected = MagicMock()
        selected.parent_node = parent
        nav._tree_view_screen.get_selected_node.return_value = selected  # ty: ignore[missing-attribute]

        nav._tree_nav_collapse_to_parent()

        nav._tree_view_screen.select_node.assert_called_with(parent)  # ty: ignore[missing-attribute]
        nav._tree_view_manager.scroll_to_node.assert_called_with(parent)  # ty: ignore[missing-attribute]


class TestFocusSaveRestore:
    def test_save_and_restore_tree(self, nav: MainScreenNavigation) -> None:
        nav.save_focus_before_reader()
        nav.restore_focus_after_reader()

        assert not nav.is_in_bottom_focus
        assert nav._focus_region_before_reader is None

    def test_save_and_restore_bottom(self, nav: MainScreenNavigation) -> None:
        # Enter bottom focus
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = False
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav.enter_bottom_focus()

        nav.save_focus_before_reader()
        # Simulate leaving bottom during comic
        nav.exit_bottom_focus()

        nav.restore_focus_after_reader()
        assert nav.is_in_bottom_focus

    def test_a_focus_forgotten_is_not_put_back_after_a_later_reader(
        self, nav: MainScreenNavigation
    ) -> None:
        """Saved for a comic that did not open, it came back on the close of the wiki."""
        nav._fun_image_view_screen.is_visible = True
        nav.enter_bottom_focus()
        nav.save_focus_before_reader()
        nav.forget_focus_before_reader()
        nav.exit_bottom_focus()

        nav.restore_focus_after_reader()

        assert not nav.is_in_bottom_focus

    def test_a_reader_opened_from_a_search_row_gives_the_keys_back_to_it(
        self, nav: MainScreenNavigation
    ) -> None:
        """The All search's wiki row: closed, the wiki puts the keys on that row, not the box."""
        nav._search_screen.is_visible = True
        nav.enter_bottom_focus()
        nav.save_focus_before_reader(back_to_last_result=True)
        nav.exit_bottom_focus()
        search = cast("MagicMock", nav._search_screen)
        search.reset_mock()

        nav.restore_focus_after_reader()

        assert nav.is_in_bottom_focus
        search.enter_nav_focus_at_last_result.assert_called_once_with(nav.exit_bottom_focus)
        search.enter_nav_focus.assert_not_called()

    def test_back_to_the_row_is_for_that_reader_alone(self, nav: MainScreenNavigation) -> None:
        nav._search_screen.is_visible = True
        nav.enter_bottom_focus()
        nav.save_focus_before_reader(back_to_last_result=True)
        nav.restore_focus_after_reader()
        nav.save_focus_before_reader()  # the next reader, from the box
        search = cast("MagicMock", nav._search_screen)
        search.reset_mock()

        nav.restore_focus_after_reader()

        search.enter_nav_focus_at_last_result.assert_not_called()
        assert nav.is_in_bottom_focus

    def test_a_forgotten_save_forgets_back_to_the_row_too(self, nav: MainScreenNavigation) -> None:
        nav.save_focus_before_reader(back_to_last_result=True)
        nav.forget_focus_before_reader()
        assert nav._back_to_last_result is False


class TestEnterBottomFocus:
    def test_nothing_visible_stays_in_tree(self, nav: MainScreenNavigation) -> None:
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        nav.enter_bottom_focus()

        assert not nav.is_in_bottom_focus

    def test_nav_screen_gets_enter_nav_focus(self, nav: MainScreenNavigation) -> None:
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False
        nav._main_index_screen.is_visible = True
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        nav.enter_bottom_focus()

        nav._main_index_screen.enter_nav_focus.assert_called_once()  # ty: ignore[missing-attribute]

    def test_title_view_gets_enter_nav_focus(self, nav: MainScreenNavigation) -> None:
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        nav.enter_bottom_focus()

        nav._bottom_title_view_screen.enter_nav_focus.assert_called_once_with(  # ty: ignore[missing-attribute]
            nav.exit_bottom_focus
        )

    def test_title_view_not_focused_when_fun_view_visible(self, nav: MainScreenNavigation) -> None:
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = True
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        nav.enter_bottom_focus()

        nav._bottom_title_view_screen.enter_nav_focus.assert_not_called()  # ty: ignore[missing-attribute]


class TestClaimBottomFocusForSearch:
    """The search screen asks for the focus region when Enter lands with nav inactive."""

    def test_visible_search_screen_claims_bottom_focus(
        self, nav: MainScreenNavigation, loguru_sink: list[str]
    ) -> None:
        nav._search_screen.is_visible = True
        nav._search_screen.on_request_nav_focus()

        assert nav.is_in_bottom_focus
        nav._search_screen.adopt_nav_focus.assert_called_once_with(nav.exit_bottom_focus)  # ty: ignore[missing-attribute]
        # Adopting, not entering: the search screen's own focus state is left alone.
        nav._search_screen.enter_nav_focus.assert_not_called()  # ty: ignore[missing-attribute]
        assert "Entered bottom focus region at search screen's request." in loguru_sink

    def test_hidden_search_screen_claims_nothing(self, nav: MainScreenNavigation) -> None:
        nav._search_screen.is_visible = False

        nav._search_screen.on_request_nav_focus()

        assert not nav.is_in_bottom_focus
        nav._search_screen.adopt_nav_focus.assert_not_called()  # ty: ignore[missing-attribute]

    def test_a_key_leaving_a_pressed_search_box_goes_to_the_search_screen(
        self, nav: MainScreenNavigation
    ) -> None:
        """Down in a box a mouse pressed moved the tree: the keys were still on it."""
        for screen in (
            nav._main_index_screen,
            nav._speech_index_screen,
            nav._names_index_screen,
            nav._locations_index_screen,
            nav._statistics_screen,
            nav._history_screen,
        ):
            screen.is_visible = False
        nav._search_screen.is_visible = True
        nav._search_screen.has_list_open_without_the_keys.return_value = False  # ty: ignore[missing-attribute]
        assert not nav.is_in_bottom_focus

        nav.take_keys_to_a_pressed_search_box()
        nav.handle_key(KEY_DOWN)

        assert nav.is_in_bottom_focus
        nav._search_screen.adopt_nav_focus.assert_called_once_with(nav.exit_bottom_focus)  # ty: ignore[missing-attribute]
        nav._search_screen.handle_key.assert_called_once_with(KEY_DOWN)  # ty: ignore[missing-attribute]

    def test_the_keys_already_on_the_search_screen_are_not_claimed_again(
        self, nav: MainScreenNavigation
    ) -> None:
        nav._search_screen.is_visible = True
        nav._search_screen.on_request_nav_focus()
        nav._search_screen.adopt_nav_focus.reset_mock()  # ty: ignore[missing-attribute]

        nav.take_keys_to_a_pressed_search_box()

        nav._search_screen.adopt_nav_focus.assert_not_called()  # ty: ignore[missing-attribute]


class TestExitBottomFocus:
    def test_exits_title_view_nav_focus(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        nav.exit_bottom_focus()

        nav._bottom_title_view_screen.exit_nav_focus.assert_called_once()  # ty: ignore[missing-attribute]


class TestGetActiveNavScreen:
    def test_returns_none_when_nothing_visible(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        assert nav._get_active_nav_screen() is None

    def test_returns_first_visible(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = True
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        assert nav._get_active_nav_screen() is nav._speech_index_screen


class TestEnterBottomFocusIfIndexVisible:
    def test_search_screen_visible(self, nav: MainScreenNavigation) -> None:
        nav._search_screen.is_visible = True
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False

        nav.enter_bottom_focus_if_index_visible()

        assert nav.is_in_bottom_focus
        nav._search_screen.enter_nav_focus_at_last_result.assert_called_once()  # ty: ignore[missing-attribute]

    def test_index_screen_visible(self, nav: MainScreenNavigation) -> None:
        nav._search_screen.is_visible = False
        nav._main_index_screen.is_visible = True
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False
        nav._statistics_screen.is_visible = False

        nav.enter_bottom_focus_if_index_visible()

        assert nav.is_in_bottom_focus

    def test_nothing_visible_does_nothing(self, nav: MainScreenNavigation) -> None:
        nav._search_screen.is_visible = False
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False

        nav.enter_bottom_focus_if_index_visible()

        assert not nav.is_in_bottom_focus

    def test_enters_focus_when_index_visible_regardless_of_prior_focus(
        self, nav: MainScreenNavigation
    ) -> None:
        """Keyboard Go Back always restores bottom focus when an index screen is visible."""
        nav._main_index_screen.is_visible = True
        nav._search_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False

        assert not nav.is_in_bottom_focus

        nav.enter_bottom_focus_if_index_visible()

        assert nav.is_in_bottom_focus

    def test_mouse_initiated_does_not_restore_search_focus(self, nav: MainScreenNavigation) -> None:
        """A mouse-driven Go Back reveals the search screen without a keyboard focus ring."""
        nav._search_screen.is_visible = True
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False

        nav.enter_bottom_focus_if_index_visible(keyboard_initiated=False)

        assert not nav.is_in_bottom_focus
        nav._search_screen.enter_nav_focus_at_last_result.assert_not_called()  # ty: ignore[missing-attribute]

    def test_mouse_initiated_does_not_restore_index_focus(self, nav: MainScreenNavigation) -> None:
        """A mouse-driven Go Back reveals an index screen without a keyboard focus ring."""
        nav._search_screen.is_visible = False
        nav._main_index_screen.is_visible = True
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False
        nav._statistics_screen.is_visible = False

        nav.enter_bottom_focus_if_index_visible(keyboard_initiated=False)

        assert not nav.is_in_bottom_focus


class TestOnBottomScreenVisibilityChanged:
    def test_exits_bottom_focus_when_no_screen_visible(self, nav: MainScreenNavigation) -> None:
        # Enter bottom focus with a visible screen.
        nav._main_index_screen.is_visible = True
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav.enter_bottom_focus()
        assert nav.is_in_bottom_focus

        # Hide all screens, then notify.
        nav._main_index_screen.is_visible = False
        nav.on_bottom_screen_visibility_changed()

        assert not nav.is_in_bottom_focus

    def test_noop_when_in_tree_focus(self, nav: MainScreenNavigation) -> None:
        assert not nav.is_in_bottom_focus

        nav.on_bottom_screen_visibility_changed()

        assert not nav.is_in_bottom_focus

    def test_noop_when_screen_still_visible(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = True
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False
        nav.enter_bottom_focus()

        nav.on_bottom_screen_visibility_changed()

        assert nav.is_in_bottom_focus


class TestTitleViewFocusHandoff:
    """Hand keyboard focus to the title portal after a nav screen goes to a title.

    Covers the index/history/search result activation and fun-view goto paths: once
    the title view replaces the nav screen, focus lands on the portal (read action).
    """

    @staticmethod
    def _in_bottom_focus(nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(2)  # BOTTOM

    def test_hands_off_to_portal_when_title_view_replaces_nav_screen(
        self, nav: MainScreenNavigation
    ) -> None:
        self._in_bottom_focus(nav)
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_nav_active = False  # ty: ignore[invalid-assignment]
        prev = MagicMock()

        nav._handoff_focus_to_title_view(prev)

        # The old nav screen's ring is cleared; focus lands on the portal.
        prev.exit_nav_focus.assert_called_once_with()
        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_called_once()  # ty: ignore[missing-attribute]
        assert nav.is_in_bottom_focus

    def test_no_handoff_when_title_view_not_visible(self, nav: MainScreenNavigation) -> None:
        # Ordinary in-screen navigation: no goto happened, title view stays hidden.
        self._in_bottom_focus(nav)
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = False
        prev = MagicMock()

        nav._handoff_focus_to_title_view(prev)

        prev.exit_nav_focus.assert_not_called()
        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_not_called()  # ty: ignore[missing-attribute]

    def test_no_handoff_while_fun_view_co_visible(self, nav: MainScreenNavigation) -> None:
        # The fun view keeps key precedence while co-visible with the title view.
        self._in_bottom_focus(nav)
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_nav_active = False  # ty: ignore[invalid-assignment]

        nav._handoff_focus_to_title_view(None)

        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_not_called()  # ty: ignore[missing-attribute]

    def test_no_double_handoff_when_already_nav_active(self, nav: MainScreenNavigation) -> None:
        # A burst of keys can schedule several hand-offs; only the first takes effect.
        self._in_bottom_focus(nav)
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_nav_active = True  # ty: ignore[invalid-assignment]

        nav._handoff_focus_to_title_view(MagicMock())

        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_not_called()  # ty: ignore[missing-attribute]

    def test_no_handoff_outside_bottom_focus(self, nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(1)  # TREE
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_nav_active = False  # ty: ignore[invalid-assignment]

        nav._handoff_focus_to_title_view(MagicMock())

        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_not_called()  # ty: ignore[missing-attribute]

    def test_fun_view_path_hands_off_without_clearing_a_nav_screen(
        self, nav: MainScreenNavigation
    ) -> None:
        # The fun view has no nav-screen ring to clear, so prev is None.
        self._in_bottom_focus(nav)
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_nav_active = False  # ty: ignore[invalid-assignment]

        nav._handoff_focus_to_title_view(None)

        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_called_once()  # ty: ignore[missing-attribute]

    def test_nav_screen_key_schedules_handoff(self, nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = True
        nav._main_index_screen.handle_key.return_value = True  # ty: ignore[missing-attribute]
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

        with patch.object(nav_module, "Clock") as mock_clock:
            assert nav._handle_bottom_key(KEY_ENTER) is True
            # Run the deferred hand-off as if a title goto swapped the index out.
            nav._main_index_screen.is_visible = False
            nav._bottom_title_view_screen.is_visible = True
            nav._bottom_title_view_screen.is_nav_active = False  # ty: ignore[invalid-assignment]
            nav._fun_image_view_screen.is_visible = False
            self._in_bottom_focus(nav)
            mock_clock.schedule_once.call_args[0][0](0)

        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_called_once()  # ty: ignore[missing-attribute]

    def test_popup_goto_hands_off_to_portal_and_clears_the_index_ring(
        self, nav: MainScreenNavigation
    ) -> None:
        # A speech-bubble popup's goto bypasses _handle_bottom_key, so it asks for
        # the same deferred hand-off directly.
        self._in_bottom_focus(nav)
        nav._fun_image_view_screen.is_visible = False
        nav._bottom_title_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_nav_active = False  # ty: ignore[invalid-assignment]
        index_screen = MagicMock()

        with patch.object(nav_module, "Clock") as mock_clock:
            nav.focus_title_portal_after_popup_goto(index_screen, keyboard_initiated=True)
            index_screen.exit_nav_focus.assert_not_called()
            mock_clock.schedule_once.call_args[0][0](0)

        index_screen.exit_nav_focus.assert_called_once_with()
        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_called_once()  # ty: ignore[missing-attribute]

    def test_a_bubble_pressed_by_mouse_drops_the_focus_the_search_box_took(
        self, nav: MainScreenNavigation
    ) -> None:
        """Opening the search puts the keys in its box; the comic's close then drew a ring."""
        self._in_bottom_focus(nav)
        search = cast("MagicMock", nav._search_screen)
        search.is_visible = False  # the title view has taken its place
        nav._bottom_title_view_screen.is_visible = True

        with patch.object(nav_module, "Clock") as mock_clock:
            nav.focus_title_portal_after_popup_goto(search, keyboard_initiated=False)

        mock_clock.schedule_once.assert_not_called()
        search.exit_nav_focus.assert_called_once_with()  # hidden, it is not the region's to clear
        assert nav.is_in_bottom_focus is False

        nav.save_focus_before_reader()
        nav.restore_focus_after_reader()
        assert nav.is_in_bottom_focus is False
        nav._bottom_title_view_screen.enter_nav_focus.assert_not_called()  # ty: ignore[missing-attribute]

    def test_a_bubble_pressed_by_mouse_with_the_keys_on_the_tree_leaves_them(
        self, nav: MainScreenNavigation, loguru_sink: list[str]
    ) -> None:
        screen = MagicMock()
        nav.focus_title_portal_after_popup_goto(screen, keyboard_initiated=False)
        screen.exit_nav_focus.assert_not_called()
        assert log_markers.EXITED_BOTTOM_FOCUS not in loguru_sink


class TestWikiGotoTitleFocus:
    """The wiki's "Goto Title" button lands focus on the portal, when in bottom focus.

    A plain wiki close restores bottom focus onto the "Goto wiki page" button before
    this runs; choosing a comic overrides that to the portal, but only in a keyboard
    (bottom-focus) context.
    """

    def test_forces_portal_when_in_bottom_focus(self, nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(2)  # BOTTOM (restored by close)
        nav._bottom_title_view_screen.is_visible = True

        with patch.object(nav_module, "Clock") as mock_clock:
            nav.focus_title_view_portal_after_wiki_goto()
            # The portal focus is deferred a frame so the title render settles first.
            mock_clock.schedule_once.call_args[0][0](0)

        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_called_once()  # ty: ignore[missing-attribute]

    def test_no_op_outside_bottom_focus(self, nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(1)  # TREE (mouse/tree context)

        with patch.object(nav_module, "Clock") as mock_clock:
            nav.focus_title_view_portal_after_wiki_goto()

        mock_clock.schedule_once.assert_not_called()
        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_not_called()  # ty: ignore[missing-attribute]
        nav._search_screen.exit_nav_focus.assert_not_called()  # ty: ignore[missing-attribute]

    def test_a_search_row_given_the_keys_by_the_wiki_s_close_gives_them_up(
        self, nav: MainScreenNavigation
    ) -> None:
        """A wiki opened from an All row: left holding the keys, the hidden search drew a ring."""
        nav._search_screen.is_visible = True
        nav.enter_bottom_focus()
        nav.save_focus_before_reader(back_to_last_result=True)
        nav.restore_focus_after_reader()  # the wiki's close: the keys back on its row
        search = cast("MagicMock", nav._search_screen)
        search.is_nav_active = True
        search.reset_mock()

        with patch.object(nav_module, "Clock"):
            nav.focus_title_view_portal_after_wiki_goto()

        search.exit_nav_focus.assert_called_once_with()

    def test_a_search_screen_without_the_keys_is_left_alone(
        self, nav: MainScreenNavigation
    ) -> None:
        """A wiki opened from the title view: the search screen logs no exit it did not make."""
        nav._focus_region = nav._focus_region.__class__(2)  # BOTTOM (restored by close)
        search = cast("MagicMock", nav._search_screen)
        search.is_nav_active = False

        with patch.object(nav_module, "Clock"):
            nav.focus_title_view_portal_after_wiki_goto()

        search.exit_nav_focus.assert_not_called()


class TestDeliberateGotoTitleFocus:
    """A deliberate goto (app icon, top-view arrow, fun-view arrow) splits by input mode.

    Fired from the keyboard it forces focus onto the portal whatever the previous focus
    region — unlike the passive wiki/popup hand-offs, which are gated on prior bottom
    focus. Fired by the mouse it must leave the app in mouse mode: no focus ring at all.
    """

    def test_forces_portal_from_tree_focus(self, nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(1)  # TREE (mouse context)
        nav._bottom_title_view_screen.is_visible = True

        with patch.object(nav_module, "Clock") as mock_clock:
            nav.focus_title_portal_after_goto(keyboard_initiated=True)
            # The portal focus is deferred a frame so the title render settles first.
            mock_clock.schedule_once.call_args[0][0](0)

        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_called_once()  # ty: ignore[missing-attribute]

    def test_no_op_when_title_view_not_visible(self, nav: MainScreenNavigation) -> None:
        nav._bottom_title_view_screen.is_visible = False

        with patch.object(nav_module, "Clock") as mock_clock:
            nav.focus_title_portal_after_goto(keyboard_initiated=True)
            mock_clock.schedule_once.call_args[0][0](0)

        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_not_called()  # ty: ignore[missing-attribute]

    def test_mouse_goto_never_focuses_the_portal(self, nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(1)  # TREE (mouse context)
        nav._bottom_title_view_screen.is_visible = True

        with patch.object(nav_module, "Clock") as mock_clock:
            nav.focus_title_portal_after_goto(keyboard_initiated=False)

        mock_clock.schedule_once.assert_not_called()
        nav._bottom_title_view_screen.enter_nav_focus_at_portal.assert_not_called()  # ty: ignore[missing-attribute]

    def test_mouse_goto_drops_bottom_focus(self, nav: MainScreenNavigation) -> None:
        """A click on the fun view's arrow lands inside the bottom panel.

        MainScreen's on_touch_down only exits bottom focus for touches *outside* the
        panel, so the mouse branch has to drop the keyboard ring itself.
        """
        nav.enter_bottom_focus()
        assert nav.is_in_bottom_focus is True

        nav.focus_title_portal_after_goto(keyboard_initiated=False)

        assert nav.is_in_bottom_focus is False
        nav._fun_image_view_screen.exit_nav_focus.assert_called()  # ty: ignore[missing-attribute]

    def test_mouse_goto_drops_the_top_goto_ring(self, nav: MainScreenNavigation) -> None:
        nav._top_goto_focused = True

        nav.focus_title_portal_after_goto(keyboard_initiated=False)

        assert nav._top_goto_focused is False
        nav._tree_view_screen.exit_top_goto_focus.assert_called_once()  # ty: ignore[missing-attribute]


class TestTopGotoFocus:
    """The top-view goto arrow is a keyboard focus sub-stop of the TREE region."""

    def test_up_on_first_node_with_title_enters_top_goto(self, nav: MainScreenNavigation) -> None:
        first, second = MagicMock(), MagicMock()
        nav._tree_view_screen.get_visible_nodes.return_value = [first, second]  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = first  # ty: ignore[missing-attribute]
        nav._tree_view_screen.is_top_goto_active = True  # ty: ignore[invalid-assignment]

        assert nav._handle_tree_key(KEY_UP) is True

        assert nav._top_goto_focused is True
        nav._tree_view_screen.enter_top_goto_focus.assert_called_once()  # ty: ignore[missing-attribute]
        nav._tree_view_screen.select_node.assert_not_called()  # ty: ignore[missing-attribute]

    def test_up_on_first_node_without_title_stays_in_tree(self, nav: MainScreenNavigation) -> None:
        first, second = MagicMock(), MagicMock()
        nav._tree_view_screen.get_visible_nodes.return_value = [first, second]  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = first  # ty: ignore[missing-attribute]
        nav._tree_view_screen.is_top_goto_active = False  # ty: ignore[invalid-assignment]

        assert nav._handle_tree_key(KEY_UP) is True

        assert nav._top_goto_focused is False
        nav._tree_view_screen.enter_top_goto_focus.assert_not_called()  # ty: ignore[missing-attribute]
        # The normal (clamped) move keeps the selection on the first node.
        nav._tree_view_screen.select_node.assert_called_once_with(first)  # ty: ignore[missing-attribute]

    def test_up_on_first_node_without_title_is_logged(
        self, nav: MainScreenNavigation, loguru_sink: list[str]
    ) -> None:
        """A driver waiting on Up's outcome needs a line whether or not the arrow is live."""
        first = MagicMock()
        nav._tree_view_screen.get_visible_nodes.return_value = [first]  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = first  # ty: ignore[missing-attribute]
        nav._tree_view_screen.is_top_goto_active = False  # ty: ignore[invalid-assignment]

        nav._handle_tree_key(KEY_UP)

        assert "Top-view goto arrow inactive: Up stays on the first node." in loguru_sink

    def test_up_on_non_first_node_moves_tree(self, nav: MainScreenNavigation) -> None:
        first, second = MagicMock(), MagicMock()
        nav._tree_view_screen.get_visible_nodes.return_value = [first, second]  # ty: ignore[missing-attribute]
        nav._tree_view_screen.get_selected_node.return_value = second  # ty: ignore[missing-attribute]
        nav._tree_view_screen.is_top_goto_active = True  # ty: ignore[invalid-assignment]

        assert nav._handle_tree_key(KEY_UP) is True

        assert nav._top_goto_focused is False
        nav._tree_view_screen.enter_top_goto_focus.assert_not_called()  # ty: ignore[missing-attribute]
        nav._tree_view_screen.select_node.assert_called_once_with(first)  # ty: ignore[missing-attribute]

    def test_enter_on_arrow_activates_and_exits(self, nav: MainScreenNavigation) -> None:
        nav._top_goto_focused = True

        assert nav._handle_tree_key(KEY_ENTER) is True

        nav._tree_view_screen.activate_top_goto.assert_called_once()  # ty: ignore[missing-attribute]
        nav._tree_view_screen.exit_top_goto_focus.assert_called_once()  # ty: ignore[missing-attribute]
        assert nav._top_goto_focused is False

    def test_an_arrow_left_with_no_title_gives_the_keys_back_to_the_tree(
        self, nav: MainScreenNavigation
    ) -> None:
        """A click took the top view's title away under the ring: Enter then had no title."""
        nav._top_goto_focused = True
        nav._tree_view_screen.is_top_goto_active = False  # ty: ignore[invalid-assignment]

        with patch.object(nav, "_tree_nav_activate") as activate:
            assert nav._handle_tree_key(KEY_ENTER) is True

        nav._tree_view_screen.activate_top_goto.assert_not_called()  # ty: ignore[missing-attribute]
        nav._tree_view_screen.exit_top_goto_focus.assert_called_once()  # ty: ignore[missing-attribute]
        assert nav._top_goto_focused is False
        activate.assert_called_once_with()

    def test_down_on_arrow_returns_to_tree(self, nav: MainScreenNavigation) -> None:
        nav._top_goto_focused = True

        assert nav._handle_tree_key(KEY_DOWN) is True

        nav._tree_view_screen.exit_top_goto_focus.assert_called_once()  # ty: ignore[missing-attribute]
        nav._tree_view_screen.activate_top_goto.assert_not_called()  # ty: ignore[missing-attribute]
        assert nav._top_goto_focused is False

    def test_escape_on_arrow_returns_to_tree_not_menu(self, nav: MainScreenNavigation) -> None:
        nav._top_goto_focused = True

        assert nav._handle_tree_key(KEY_ESCAPE) is True

        nav._tree_view_screen.exit_top_goto_focus.assert_called_once()  # ty: ignore[missing-attribute]
        nav._enter_menu_mode.assert_not_called()  # ty: ignore[missing-attribute]
        assert nav._top_goto_focused is False

    def test_sideways_keys_on_arrow_are_swallowed(self, nav: MainScreenNavigation) -> None:
        nav._top_goto_focused = True

        for key in (KEY_UP, KEY_LEFT, KEY_RIGHT):
            assert nav._handle_tree_key(key) is True

        nav._tree_view_screen.activate_top_goto.assert_not_called()  # ty: ignore[missing-attribute]
        nav._tree_view_screen.exit_top_goto_focus.assert_not_called()  # ty: ignore[missing-attribute]
        assert nav._top_goto_focused is True

    def test_other_keys_on_arrow_are_unhandled(self, nav: MainScreenNavigation) -> None:
        nav._top_goto_focused = True

        assert nav._handle_tree_key(KEY_TAB) is False

        nav._tree_view_screen.activate_top_goto.assert_not_called()  # ty: ignore[missing-attribute]
        nav._tree_view_screen.exit_top_goto_focus.assert_not_called()  # ty: ignore[missing-attribute]
        assert nav._top_goto_focused is True

    def test_save_focus_before_reader_clears_arrow(self, nav: MainScreenNavigation) -> None:
        nav._top_goto_focused = True

        nav.save_focus_before_reader()

        nav._tree_view_screen.exit_top_goto_focus.assert_called_once()  # ty: ignore[missing-attribute]
        assert nav._top_goto_focused is False


class TestFunViewBottomFocus:
    """The fun view owns its keyboard nav; the nav layer just enters/exits/delegates."""

    @staticmethod
    def _hide_nav_screens(nav: MainScreenNavigation) -> None:
        nav._main_index_screen.is_visible = False
        nav._speech_index_screen.is_visible = False
        nav._names_index_screen.is_visible = False
        nav._locations_index_screen.is_visible = False
        nav._statistics_screen.is_visible = False
        nav._history_screen.is_visible = False
        nav._search_screen.is_visible = False

    def test_enter_bottom_focus_enters_fun_nav(self, nav: MainScreenNavigation) -> None:
        self._hide_nav_screens(nav)
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = False

        nav.enter_bottom_focus()

        assert nav.is_in_bottom_focus
        nav._fun_image_view_screen.enter_nav_focus.assert_called_once_with(  # ty: ignore[missing-attribute]
            nav.exit_bottom_focus
        )

    def test_fun_nav_takes_precedence_over_title_view(self, nav: MainScreenNavigation) -> None:
        self._hide_nav_screens(nav)
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = True

        nav.enter_bottom_focus()

        nav._fun_image_view_screen.enter_nav_focus.assert_called_once()  # ty: ignore[missing-attribute]
        nav._bottom_title_view_screen.enter_nav_focus.assert_not_called()  # ty: ignore[missing-attribute]

    def test_bottom_key_delegates_to_fun_handle_key(self, nav: MainScreenNavigation) -> None:
        nav._focus_region = nav._focus_region.__class__(2)  # BOTTOM
        self._hide_nav_screens(nav)
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = False
        nav._fun_image_view_screen.handle_key.return_value = True  # ty: ignore[missing-attribute]

        assert nav._handle_bottom_key(KEY_UP) is True
        nav._fun_image_view_screen.handle_key.assert_called_once_with(KEY_UP)  # ty: ignore[missing-attribute]

    def test_exit_bottom_focus_exits_fun_nav(self, nav: MainScreenNavigation) -> None:
        self._hide_nav_screens(nav)

        nav.exit_bottom_focus()

        nav._fun_image_view_screen.exit_nav_focus.assert_called_once()  # ty: ignore[missing-attribute]

    def test_escape_reaches_the_fun_view_first(self, nav: MainScreenNavigation) -> None:
        """Regression: Escape used to exit the region before the fun view saw it.

        With the options menu open, the fun view's Escape closes the menu; the nav
        layer must not swallow the key on its way there.
        """
        nav._focus_region = nav._focus_region.__class__(2)  # BOTTOM
        self._hide_nav_screens(nav)
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = False
        nav._fun_image_view_screen.handle_key.return_value = True  # ty: ignore[missing-attribute]

        assert nav._handle_bottom_key(KEY_ESCAPE) is True
        nav._fun_image_view_screen.handle_key.assert_called_once_with(KEY_ESCAPE)  # ty: ignore[missing-attribute]
        assert nav.is_in_bottom_focus

    def test_escape_the_fun_view_declines_exits_the_region(self, nav: MainScreenNavigation) -> None:
        """A fun view that is visible but not in keyboard nav leaves Escape to the fallback."""
        nav._focus_region = nav._focus_region.__class__(2)  # BOTTOM
        self._hide_nav_screens(nav)
        nav._fun_image_view_screen.is_visible = True
        nav._bottom_title_view_screen.is_visible = False
        nav._fun_image_view_screen.handle_key.return_value = False  # ty: ignore[missing-attribute]

        assert nav._handle_bottom_key(KEY_ESCAPE) is True
        assert not nav.is_in_bottom_focus


class TestAListOpenedByMouse:
    """The keys take over a list the mouse opened on a bottom screen; Escape closes it."""

    @staticmethod
    def _open_on(nav: MainScreenNavigation, name: str) -> MagicMock:
        screen = cast("MagicMock", getattr(nav, f"_{name}_screen"))
        screen.is_visible = True
        screen.has_list_open_without_the_keys.return_value = True
        return screen

    @pytest.mark.parametrize("name", ["statistics", "search"])
    def test_escape_closes_it_and_the_keys_stay_where_they_were(
        self, nav: MainScreenNavigation, name: str
    ) -> None:
        screen = self._open_on(nav, name)
        assert nav.handle_key(KEY_ESCAPE) is True
        screen.close_open_list.assert_called_once_with()
        screen.take_keys_onto_open_list.assert_not_called()
        assert not nav.is_in_bottom_focus

    @pytest.mark.parametrize("name", ["statistics", "search"])
    def test_another_key_takes_the_keys_onto_it(
        self, nav: MainScreenNavigation, name: str, loguru_sink: list[str]
    ) -> None:
        screen = self._open_on(nav, name)
        assert nav.handle_key(KEY_DOWN) is True
        screen.take_keys_onto_open_list.assert_called_once_with(nav.exit_bottom_focus)
        screen.close_open_list.assert_not_called()
        assert nav.is_in_bottom_focus
        assert "Keys taken onto the open list." in loguru_sink

    def test_a_list_the_keys_have_is_left_to_the_screen(self, nav: MainScreenNavigation) -> None:
        screen = self._open_on(nav, "statistics")
        screen.has_list_open_without_the_keys.return_value = False
        for name in ("main_index", "speech_index", "names_index", "locations_index"):
            getattr(nav, f"_{name}_screen").is_visible = False  # the statistics screen shows
        nav.enter_bottom_focus()
        screen.handle_key.return_value = True
        assert nav.handle_key(KEY_DOWN) is True
        screen.handle_key.assert_called_once_with(KEY_DOWN)
        screen.take_keys_onto_open_list.assert_not_called()

    def test_a_hidden_screens_list_is_not_taken(self, nav: MainScreenNavigation) -> None:
        screen = self._open_on(nav, "search")
        screen.is_visible = False
        nav.handle_key(KEY_DOWN)
        screen.take_keys_onto_open_list.assert_not_called()


class TestOpenGroupNodeArrival:
    """Arriving on an open group node by the keys shows its view, as booting on it does."""

    @staticmethod
    def _group(*, is_open: bool, destination: object = "dest") -> MagicMock:
        node = MagicMock(spec=ButtonTreeViewNode)
        node.is_open = is_open
        node.nodes = [MagicMock()]
        node.destination = destination
        return node

    @staticmethod
    def _move_onto(nav: MainScreenNavigation, node: MagicMock) -> MagicMock:
        tree = cast("MagicMock", nav._tree_view_screen)
        tree.get_visible_nodes.return_value = [MagicMock(), node]
        tree.get_selected_node.return_value = None
        nav._tree_nav_move(-1)  # from nothing, Up lands on the last visible node
        return cast("MagicMock", nav._tree_view_manager)

    def test_an_open_group_node_shows_its_view(self, nav: MainScreenNavigation) -> None:
        node = self._group(is_open=True)
        manager = self._move_onto(nav, node)
        manager.set_view_state_for_node.assert_called_once_with(node)

    def test_a_closed_group_node_passed_changes_nothing(self, nav: MainScreenNavigation) -> None:
        manager = self._move_onto(nav, self._group(is_open=False))
        manager.set_view_state_for_node.assert_not_called()

    def test_a_title_renders_as_a_title(self, nav: MainScreenNavigation) -> None:
        title = _title_node()
        manager = self._move_onto(nav, title)
        manager.set_view_state_for_node.assert_not_called()
        manager.render_title_node.assert_called_once_with(title)

    def test_a_held_key_renders_the_group_node_only_once_the_presses_settle(
        self, nav: MainScreenNavigation, fake_trigger: FakeTrigger, fake_time: list[float]
    ) -> None:
        """A held key through open tags renders none of them on the way, as with titles."""
        title = _title_node()
        node = self._group(is_open=True)
        tree = cast("MagicMock", nav._tree_view_screen)
        manager = cast("MagicMock", nav._tree_view_manager)
        tree.get_visible_nodes.return_value = [title, node]
        tree.get_selected_node.return_value = None

        nav._tree_nav_move(1)  # the leading edge: the title renders at once
        tree.get_selected_node.return_value = title
        fake_time[0] = 0.05
        nav._tree_nav_move(1)  # rapid: onto the group, its render deferred
        tree.get_selected_node.return_value = node

        manager.set_view_state_for_node.assert_not_called()
        assert fake_trigger.scheduled
        fake_trigger.fire()
        manager.set_view_state_for_node.assert_called_once_with(node)
        assert nav._pending_view_node is None

    def test_a_deferred_group_render_is_skipped_once_the_selection_has_moved_on(
        self, nav: MainScreenNavigation, fake_trigger: FakeTrigger, fake_time: list[float]
    ) -> None:
        title = _title_node()
        node = self._group(is_open=True)
        tree = cast("MagicMock", nav._tree_view_screen)
        manager = cast("MagicMock", nav._tree_view_manager)
        tree.get_visible_nodes.return_value = [title, node]
        tree.get_selected_node.return_value = None

        nav._tree_nav_move(1)
        tree.get_selected_node.return_value = title
        fake_time[0] = 0.05
        nav._tree_nav_move(1)
        tree.get_selected_node.return_value = MagicMock()  # a click elsewhere meanwhile
        fake_trigger.fire()

        manager.set_view_state_for_node.assert_not_called()
