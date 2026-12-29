# ruff: noqa: PLR2004, SLF001

from __future__ import annotations

import contextlib
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, patch

import barks_reader.ui.index_screen
import barks_reader.ui.popup_frame
import pytest
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_reader.core import log_markers
from barks_reader.core.image_selector import ImageInfo
from barks_reader.core.index_items import IndexItem
from barks_reader.core.keys import KEY_ESCAPE
from barks_reader.core.popup_frame import PopupSize
from barks_reader.core.user_error_types import ErrorTypes, TitleNotInFantaInfoError
from barks_reader.ui import reader_keyboard_nav
from barks_reader.ui.index_screen import (
    INDEX_NAV_FOCUS_GROUP,
    POPUP_NAV_FOCUS_GROUP,
    SAVED_NODE_STATE_FIRST_LETTER_KEY,
    IndexItemButton,
    IndexMenuButton,
    IndexNoItemsButton,
    IndexScreen,
    IndexTitleItemButton,
    PopupKeyboardNav,
    TextBoxWithTitleAndBorder,
    create_speech_bubble_popup,
    show_speech_bubbles_popup,
)
from barks_reader.ui.tree_view_nodes import MainTreeViewNode
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from unit_helpers import run_at_once, run_last_scheduled

if TYPE_CHECKING:
    from collections.abc import Generator

    from kivy.uix.widget import Widget


# Create a concrete implementation for testing
class ConcreteIndexScreen(IndexScreen):
    def __init__(self, **kwargs: Any) -> None:  # noqa: ANN401
        super().__init__(**kwargs)
        # IndexScreen expects _font_manager to be available (usually set by subclasses)
        self._font_manager = MagicMock()

    def _new_index_image(self) -> None:
        pass

    def _create_index_button(self, item: Any) -> IndexItemButton:  # noqa: ANN401
        # Return a mock instead of a real widget
        btn = MagicMock(spec=IndexItemButton)
        btn.text = str(item)
        return btn

    def _cancel_index_image_change_events(self) -> None:
        pass

    def _next_background_image(self) -> None:
        pass

    def _handle_item_expansion(self, button: Button, item: IndexItem) -> None:
        pass

    def _get_sub_items_layout(self, item: IndexItem) -> BoxLayout:
        layout = self._new_sub_items_layout()
        layout.add_widget(Button(text=f"under {item.display_text}"))
        return layout

    def _index_item_font(self) -> tuple[str, float]:
        return "Roboto", 14

    def _get_items_for_letter(self, first_letter: str) -> list[IndexItem]:
        if first_letter == "A":
            return [
                IndexItem(id="Apple", display_text="Apple"),
                IndexItem(id="Ant", display_text="Ant"),
            ]
        return []

    def _populate_index_for_letter(self, first_letter: str) -> None:
        self._populate_index_grid(first_letter)


@pytest.fixture
def mock_app() -> Generator[MagicMock]:
    with patch.object(barks_reader.ui.index_screen.App, "get_running_app") as mock_get_app:
        mock_app_instance = MagicMock()
        mock_get_app.return_value = mock_app_instance
        yield mock_app_instance


@pytest.fixture
def index_screen(mock_app: MagicMock) -> ConcreteIndexScreen:  # noqa: ARG001
    # Patch IndexMenuButton and IndexItemButton to avoid instantiation of Kivy widgets
    with (
        patch.object(barks_reader.ui.index_screen, "IndexMenuButton") as mock_menu_btn_cls,
        patch.object(barks_reader.ui.index_screen, "IndexItemButton") as mock_item_btn_cls,
    ):
        # Configure mock menu button
        def create_menu_btn(text: str | None = None) -> MagicMock:
            btn = MagicMock(spec=IndexMenuButton)
            btn.text = text
            return btn

        mock_menu_btn_cls.side_effect = create_menu_btn

        # Configure mock item button
        def create_item_btn(text: str | None = None, **_kwargs: Any) -> MagicMock:  # noqa: ANN401
            btn = MagicMock(spec=IndexItemButton)
            btn.text = text
            return btn

        mock_item_btn_cls.side_effect = create_item_btn

        screen = ConcreteIndexScreen()

        # Manually set ids since we bypassed KV loading
        screen.ids = MagicMock()
        screen.ids.alphabet_side_layout = MagicMock()
        screen.ids.left_column_layout = MagicMock()
        screen.ids.middle_column_layout = MagicMock()
        screen.ids.right_column_layout = MagicMock()
        screen.ids.index_scroll_view = MagicMock()

        # Mock treeview_index_node
        screen.treeview_index_node = MagicMock(spec=MainTreeViewNode)
        screen.treeview_index_node.saved_state = {}

        return screen


class TestIndexScreen:
    def test_init(self, index_screen: ConcreteIndexScreen) -> None:
        assert index_screen.index_theme is not None
        assert index_screen._alphabet_buttons == {}

    def test_populate_alphabet_menu(self, index_screen: ConcreteIndexScreen) -> None:
        index_screen._populate_alphabet_menu()

        # Check if buttons were added to alphabet_side_layout
        # 0 + ' + A-Z = 28 buttons
        assert index_screen.ids.alphabet_side_layout.add_widget.call_count == 28
        assert "A" in index_screen._alphabet_buttons
        assert "Z" in index_screen._alphabet_buttons
        assert "0" in index_screen._alphabet_buttons
        assert "'" in index_screen._alphabet_buttons

    def test_on_letter_press(self, index_screen: ConcreteIndexScreen) -> None:
        index_screen._populate_alphabet_menu()
        button_a = index_screen._alphabet_buttons["A"]

        with patch.object(index_screen, "_populate_index_for_letter") as mock_populate:
            index_screen.on_letter_press(button_a)

            assert index_screen.treeview_index_node is not None
            assert (
                index_screen.treeview_index_node.saved_state[SAVED_NODE_STATE_FIRST_LETTER_KEY]
                == "A"
            )
            assert button_a.is_selected is True
            assert index_screen._selected_letter_button == button_a
            mock_populate.assert_called_with("A")

    def test_populate_index_grid(self, index_screen: ConcreteIndexScreen) -> None:
        # Setup
        index_screen.ids.left_column_layout.clear_widgets = MagicMock()
        index_screen.ids.right_column_layout.clear_widgets = MagicMock()
        index_screen.ids.middle_column_layout.clear_widgets = MagicMock()

        # Test with items (Letter A returns ["Apple", "Ant"])
        index_screen._populate_index_grid("A")

        index_screen.ids.left_column_layout.clear_widgets.assert_called_once()
        index_screen.ids.right_column_layout.clear_widgets.assert_called_once()

        # 2 items. Split point (2+1)//2 = 1.
        # Left: Apple. Right: Ant.
        assert index_screen.ids.left_column_layout.add_widget.call_count == 1
        assert index_screen.ids.right_column_layout.add_widget.call_count == 1

        # Test with no items
        index_screen.ids.left_column_layout.reset_mock()
        index_screen.ids.right_column_layout.reset_mock()
        index_screen.ids.middle_column_layout.reset_mock()

        index_screen._populate_index_grid("Z")  # Returns []

        # Should add "No items" button to left column
        assert index_screen.ids.left_column_layout.add_widget.call_count == 1
        # Check text of added widget
        args, _ = index_screen.ids.left_column_layout.add_widget.call_args
        assert "*** No index items for 'Z' ***" in args[0].text
        # The real row, of the kind the keys pass over: not a stand-in for any item row.
        assert isinstance(args[0], IndexNoItemsButton)

    def test_on_is_visible_true(self, index_screen: ConcreteIndexScreen) -> None:
        index_screen._populate_alphabet_menu()

        # Case 1: No selected button, no saved state -> Default 'A'
        with patch.object(index_screen, "on_letter_press") as mock_press:
            index_screen.on_is_visible(index_screen, value=True)
            mock_press.assert_called_with(index_screen._alphabet_buttons["A"])

        # Case 2: Saved state exists
        assert index_screen.treeview_index_node is not None
        index_screen.treeview_index_node.saved_state[SAVED_NODE_STATE_FIRST_LETTER_KEY] = "B"
        with patch.object(index_screen, "on_letter_press") as mock_press:
            index_screen.on_is_visible(index_screen, value=True)
            mock_press.assert_called_with(index_screen._alphabet_buttons["B"])

        # Case 3: Already selected button: its letter stays, only the image is new.
        selected = index_screen._alphabet_buttons["C"]
        index_screen._selected_letter_button = selected
        with (
            patch.object(index_screen, "_new_index_image") as mock_new_image,
            patch.object(index_screen, "on_letter_press") as mock_press,
        ):
            index_screen.on_is_visible(index_screen, value=True)
            mock_new_image.assert_called_once_with()
            mock_press.assert_not_called()
        assert index_screen._selected_letter_button is selected

    def test_a_saved_letter_this_index_does_not_have_shows_a(
        self, index_screen: ConcreteIndexScreen, loguru_sink: list[str]
    ) -> None:
        """A saved state is read at every start: a bad one must not stop each boot."""
        index_screen._populate_alphabet_menu()
        assert index_screen.treeview_index_node is not None
        index_screen.treeview_index_node.saved_state[SAVED_NODE_STATE_FIRST_LETTER_KEY] = "?"

        with patch.object(index_screen, "on_letter_press") as mock_press:
            index_screen.on_is_visible(index_screen, value=True)

        mock_press.assert_called_once_with(index_screen._alphabet_buttons["A"])
        assert "No '?' in this index's alphabet: showing 'A' instead." in loguru_sink

    def test_sub_items_are_not_added_once_the_grid_has_moved_on(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """A letter press in the frame between: the expansion has no button to open under."""
        add_sub_items = MagicMock()
        index_screen._open_tag_button = MagicMock(spec=IndexItemButton)
        index_screen._pending_focus_resync = (index_screen._open_tag_button, 1)

        with patch.object(Clock, "schedule_once") as schedule:
            index_screen._schedule_sub_items(add_sub_items)
            index_screen._open_tag_button = None  # as a grid filled anew leaves it
            run_last_scheduled(schedule)

        add_sub_items.assert_not_called()
        assert index_screen._sub_items_pending is False
        assert index_screen._pending_focus_resync is None

    @pytest.mark.parametrize("letter", ["A", "Q"])
    def test_a_grid_filled_anew_has_nothing_open(
        self, index_screen: ConcreteIndexScreen, letter: str
    ) -> None:
        """Whoever fills it, a prefix press as much as a letter's; with items or with none.

        Left as it was, the open state went on pointing at rows taken out of the grid.
        """
        index_screen._open_tag_widgets = [MagicMock(), MagicMock()]
        index_screen._open_tag_button = MagicMock()
        index_screen._open_tag_item = IndexItem(id="Apple", display_text="Apple")
        version = index_screen._grid_version

        index_screen._populate_index_grid(letter)

        assert index_screen._open_tag_widgets == []
        assert index_screen._open_tag_button is None
        assert index_screen._open_tag_item is None
        assert index_screen._grid_version == version + 1

    def test_sub_items_are_not_added_under_a_button_gone_from_the_grid(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        add_sub_items = MagicMock()
        index_screen._open_tag_button = MagicMock(spec=IndexItemButton)
        index_screen._open_tag_button.parent = None  # removed with its sub-item list

        with patch.object(Clock, "schedule_once") as schedule:
            index_screen._schedule_sub_items(add_sub_items)
            run_last_scheduled(schedule)

        add_sub_items.assert_not_called()

    def test_a_second_expansion_before_the_frame_replaces_the_first(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """Two presses in one slow frame once put two lists of sub-items in."""
        first, second = MagicMock(), MagicMock()
        index_screen._open_tag_button = MagicMock(spec=IndexItemButton)

        with patch.object(Clock, "schedule_once") as schedule:
            index_screen._schedule_sub_items(first)
            first_event = schedule.return_value
            index_screen._schedule_sub_items(second)
            first_event.cancel.assert_called_once_with()
            run_last_scheduled(schedule)

        first.assert_not_called()
        second.assert_called_once_with(0.0)
        assert index_screen._sub_items_event is None

    def test_a_hidden_index_stops_changing_its_background(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        rotation = MagicMock()
        index_screen._index_image_change_event = rotation
        # The base class's own, which `ConcreteIndexScreen` stubs out.
        with (
            patch.object(
                ConcreteIndexScreen,
                "_cancel_index_image_change_events",
                IndexScreen._cancel_index_image_change_events,
            ),
            patch.object(index_screen, "on_letter_press") as pressed,
        ):
            index_screen.on_is_visible(index_screen, value=False)

        rotation.cancel.assert_called_once_with()
        assert index_screen._index_image_change_event is None
        pressed.assert_not_called()  # and shows no letter

    def test_resync_item_focus_first_expand(self, index_screen: ConcreteIndexScreen) -> None:
        """First expansion: no prior sub-items, count increases, focus moves to first sub-item."""
        parent_btn = MagicMock(spec=IndexItemButton)
        sub_item_btn = MagicMock(spec=IndexItemButton)

        # After expansion the column has [parent_btn, sub_item_btn, other_btn].
        col_buttons = [parent_btn, sub_item_btn, MagicMock(spec=IndexItemButton)]
        with patch.object(index_screen, "_get_col_buttons", return_value=col_buttons):
            index_screen._nav_active = True
            index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
            index_screen._nav_focused_col = 0
            index_screen._nav_focused_item_idx = 0

            # old_count=2 (before expansion), now 3 buttons → expansion detected.
            index_screen._resync_item_focus(parent_btn, old_count=2)

            assert index_screen._nav_focused_item_idx == 1

    def test_resync_item_focus_switch_expand(self, index_screen: ConcreteIndexScreen) -> None:
        """Second expansion after switching items: old sub-items removed then new ones added.

        The parent button's position shifts after old sub-items above it are removed,
        so resync must locate the button's current index before adding 1.
        """
        btn_a = MagicMock(spec=IndexItemButton)
        btn_b = MagicMock(spec=IndexItemButton)  # The button we just expanded.
        new_sub = MagicMock(spec=IndexItemButton)

        # After old sub-items removed and new ones added: [btn_a, btn_b, new_sub].
        col_buttons = [btn_a, btn_b, new_sub]
        with patch.object(index_screen, "_get_col_buttons", return_value=col_buttons):
            index_screen._nav_active = True
            index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
            index_screen._nav_focused_col = 0
            # Stale index from before the synchronous removal shifted positions.
            index_screen._nav_focused_item_idx = 5

            # old_count=2 (post-removal, pre-addition), now 3 → expansion detected.
            index_screen._resync_item_focus(btn_b, old_count=2)

            # Focus should land on new_sub (btn_b is at index 1, so first sub-item is 2).
            assert index_screen._nav_focused_item_idx == 2

    def test_an_expansion_moves_the_focus_once_its_sub_items_are_in(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """However late the frame that adds them: a fixed delay once ran before it."""
        parent = MagicMock(spec=IndexItemButton)
        sub_item = MagicMock(spec=IndexItemButton)
        column = [parent, MagicMock(spec=IndexItemButton)]

        def expand(**_kw: object) -> None:
            index_screen._open_tag_button = parent  # as every expansion sets it first
            index_screen._schedule_sub_items(lambda _dt: column.insert(1, sub_item))

        parent.trigger_action.side_effect = expand
        index_screen._nav_active = True
        index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
        index_screen._nav_focused_col = 0
        index_screen._nav_focused_item_idx = 0

        with (
            patch.object(index_screen, "_get_col_buttons", side_effect=lambda _col: column),
            patch.object(Clock, "schedule_once") as schedule,
        ):
            index_screen._activate_focused_item()
            assert index_screen._nav_focused_item_idx == 0  # nothing to move to yet

            add_sub_items = schedule.call_args.args[0]
            add_sub_items(0.2)

        assert index_screen._nav_focused_item_idx == 1  # the first sub-item
        assert index_screen._pending_focus_resync is None

    def test_an_action_can_hand_the_focus_to_an_item_in_another_column(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """A cross-reference opens its target on another page: the focus follows it there."""
        pressed = MagicMock(spec=IndexItemButton)
        target = MagicMock(spec=IndexItemButton)
        sub_item = MagicMock(spec=IndexItemButton)
        columns = {0: [pressed], 1: []}

        def go_to_target(**_kw: object) -> None:
            columns[0] = [MagicMock(spec=IndexItemButton)]
            columns[1] = [MagicMock(spec=IndexItemButton), target]
            index_screen._hand_focus_to(target)
            index_screen._open_tag_button = target
            index_screen._schedule_sub_items(lambda _dt: columns[1].insert(2, sub_item))

        pressed.trigger_action.side_effect = go_to_target
        index_screen.num_columns = 2
        index_screen._nav_active = True
        index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
        index_screen._nav_focused_col = 0
        index_screen._nav_focused_item_idx = 0

        with (
            patch.object(index_screen, "_get_col_buttons", side_effect=lambda col: columns[col]),
            patch.object(Clock, "schedule_once") as schedule,
        ):
            index_screen._activate_focused_item()
            run_last_scheduled(schedule)  # the target's sub-items go in

        assert index_screen._nav_focused_col == 1
        assert index_screen._nav_focused_item_idx == 2  # the target's first sub-item
        assert index_screen._focus_handoff is None

    def test_no_focus_is_handed_on_without_keyboard_nav(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._nav_active = False
        index_screen._nav_focused_col = 0
        index_screen._hand_focus_to(MagicMock(spec=IndexItemButton))
        assert index_screen._nav_focused_col == 0
        assert index_screen._focus_handoff is None

    def test_a_collapse_resyncs_the_focus_at_once(self, index_screen: ConcreteIndexScreen) -> None:
        btn_a = MagicMock(spec=IndexItemButton)
        btn_b = MagicMock(spec=IndexItemButton)
        index_screen._nav_active = True
        index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
        index_screen._nav_focused_col = 0
        index_screen._nav_focused_item_idx = 0

        with (
            patch.object(index_screen, "_get_col_buttons", return_value=[btn_a, btn_b]),
            patch.object(Clock, "schedule_once") as schedule,
        ):
            index_screen._activate_focused_item()

        schedule.assert_not_called()
        btn_a.trigger_action.assert_called_once_with(duration=0)
        assert index_screen._nav_focused_item_idx == 0

    def test_resync_item_focus_collapse(self, index_screen: ConcreteIndexScreen) -> None:
        """Collapse: count unchanged or decreased, focus stays on the parent button."""
        btn_a = MagicMock(spec=IndexItemButton)
        btn_b = MagicMock(spec=IndexItemButton)

        col_buttons = [btn_a, btn_b]
        with patch.object(index_screen, "_get_col_buttons", return_value=col_buttons):
            index_screen._nav_active = True
            index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
            index_screen._nav_focused_col = 0
            index_screen._nav_focused_item_idx = 0

            # old_count=3, now 2 → collapse.
            index_screen._resync_item_focus(btn_a, old_count=3)

            assert index_screen._nav_focused_item_idx == 0

    def test_on_goto_background_title(self, index_screen: ConcreteIndexScreen) -> None:
        mock_func = MagicMock()
        index_screen.on_goto_background_title_func = mock_func

        # No image info
        index_screen._current_image_info = None
        index_screen.on_goto_background_title()
        mock_func.assert_not_called()

        # With image info
        info = ImageInfo()
        index_screen._current_image_info = info
        index_screen.on_goto_background_title()
        mock_func.assert_called_with(info)


class TestPopupKeyboardNavOnTheFrame:
    """The speech-bubble popup's keys reach its list through the frame.

    The main screen yields to the modal popup (see `_modal_popup_is_open`), and the
    frame takes every key while it is open, asking the nav helper about each first.
    """

    @staticmethod
    def _make_nav() -> PopupKeyboardNav:
        return PopupKeyboardNav(MagicMock())

    def test_it_is_the_frames_key_handler(self) -> None:
        nav = self._make_nav()
        assert nav._popup.key_handler == nav.handle_key

    def test_opening_is_logged_and_the_focus_drawn_next_frame(self, loguru_sink: list[str]) -> None:
        nav = self._make_nav()
        with patch.object(barks_reader.ui.index_screen, "Clock") as clock:
            nav._on_opened()

        clock.schedule_once.assert_called_once()
        assert "Speech bubbles popup opened." in loguru_sink

    def test_dismissal_clears_the_focus_and_is_logged(self, loguru_sink: list[str]) -> None:
        nav = self._make_nav()
        with patch.object(PopupKeyboardNav, "_clear_focus") as clear:
            nav._on_dismissed()

        clear.assert_called_once_with()
        assert "Speech bubbles popup dismissed." in loguru_sink

    def test_drawing_the_focus_logs_the_entry_it_landed_on(self, loguru_sink: list[str]) -> None:
        """The ring inside the popup logs like every other, so a test can step it."""
        nav = self._make_nav()
        entry = MagicMock()
        entry.text = "a bubble"
        with (
            patch.object(PopupKeyboardNav, "_get_entries", return_value=[entry]),
            patch.object(reader_keyboard_nav, "_draw_highlight") as draw,
        ):
            nav._draw_focus()
        assert sum(line.startswith("Nav focus on") for line in loguru_sink) == 1
        # The shared ring: it is drawn again when the entry moves under a resized popup.
        draw.assert_called_once()
        entry.bind.assert_called()

    def test_clearing_the_focus_takes_the_shared_ring_off_every_entry(self) -> None:
        nav = self._make_nav()
        entries = [MagicMock(), MagicMock()]
        with (
            patch.object(PopupKeyboardNav, "_get_entries", return_value=entries),
            patch.object(barks_reader.ui.index_screen, "clear_focus_highlight") as clear,
        ):
            nav._clear_focus()
        assert [call.args for call in clear.call_args_list] == [
            (entry, POPUP_NAV_FOCUS_GROUP) for entry in entries
        ]


class _FakeWidget:
    """Minimal stand-in for a Kivy widget in the expand/collapse state machine."""

    def __init__(self, parent: _FakeWidget | None = None, owner_button: object = None) -> None:
        self.parent = parent
        self.owner_button = owner_button

    def remove_widget(self, widget: _FakeWidget) -> None:
        widget.parent = None


class TestSplitItems:
    """The column split must keep dealing items exactly as it always has."""

    @staticmethod
    def _old_three_column_bounds(num: int) -> list[tuple[int, int]]:
        split1 = (num + 2) // 3
        split2 = split1 + (num - split1 + 1) // 2
        return [(0, split1), (split1, split2), (split2, num)]

    @staticmethod
    def _old_two_column_bounds(num: int) -> list[tuple[int, int]]:
        split_point = (num + 1) // 2
        return [(0, split_point), (split_point, num)]

    @pytest.mark.parametrize("num_columns", [2, 3])
    @pytest.mark.parametrize("num_items", range(21))
    def test_matches_the_original_formulas(
        self, index_screen: ConcreteIndexScreen, num_columns: int, num_items: int
    ) -> None:
        index_screen.num_columns = num_columns
        items = [IndexItem(id=f"i{n}", display_text=f"i{n}") for n in range(num_items)]

        columns = index_screen._split_items(items)

        expected_bounds = (
            self._old_three_column_bounds(num_items)
            if num_columns == 3
            else self._old_two_column_bounds(num_items)
        )
        assert columns == [items[start:end] for start, end in expected_bounds]

    @pytest.mark.parametrize("num_columns", [2, 3])
    def test_deals_every_item_exactly_once(
        self, index_screen: ConcreteIndexScreen, num_columns: int
    ) -> None:
        index_screen.num_columns = num_columns
        items = [IndexItem(id=f"i{n}", display_text=f"i{n}") for n in range(17)]

        columns = index_screen._split_items(items)

        assert len(columns) == num_columns
        assert [item for column in columns for item in column] == items


class TestExpansionStateMachine:
    def test_clicking_the_owning_button_again_is_a_collapse(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        button = MagicMock()
        container = _FakeWidget(owner_button=button)
        index_screen._open_tag_widgets = [container]

        is_collapse, level = index_screen._get_level_of_click_for_collapse(button)

        assert is_collapse is True
        assert level == 0

    def test_clicking_a_different_button_is_not_a_collapse(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        container = _FakeWidget(owner_button=MagicMock())
        index_screen._open_tag_widgets = [container]

        is_collapse, level = index_screen._get_level_of_click_for_collapse(MagicMock())

        assert is_collapse is False
        assert level == -1

    def test_collapse_closes_the_level_and_everything_below_it(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        parent = _FakeWidget()
        outer, middle, inner = (_FakeWidget(parent=parent) for _ in range(3))
        index_screen._open_tag_widgets = [outer, middle, inner]

        index_screen._handle_collapse(1)

        assert index_screen._open_tag_widgets == [outer]
        assert middle.parent is None
        assert inner.parent is None
        assert outer.parent is parent

    def test_switching_to_a_top_level_item_closes_everything(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        parent = _FakeWidget()
        outer, inner = (_FakeWidget(parent=parent) for _ in range(2))
        index_screen._open_tag_widgets = [outer, inner]
        # A button that is not inside any open container.
        unrelated_button = _FakeWidget(parent=_FakeWidget())

        index_screen._handle_expand_or_switch(cast("Button", unrelated_button))

        assert index_screen._open_tag_widgets == []

    def test_drilling_down_keeps_the_containers_above_the_click(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        parent = _FakeWidget()
        outer = _FakeWidget(parent=parent)
        inner = _FakeWidget(parent=parent)
        index_screen._open_tag_widgets = [outer, inner]
        # A button living inside the outer container.
        button_in_outer = _FakeWidget(parent=outer)

        index_screen._handle_expand_or_switch(cast("Button", button_in_outer))

        assert index_screen._open_tag_widgets == [outer]
        assert inner.parent is None

    def test_a_press_inside_a_nested_container_keeps_the_one_it_is_in(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """As the screens nest them: a tag's list goes into the group's list above it."""
        outer = _FakeWidget(parent=_FakeWidget())
        inner = _FakeWidget(parent=outer)
        deeper = _FakeWidget(parent=inner)
        index_screen._open_tag_widgets = [outer, inner, deeper]
        button_in_inner = _FakeWidget(parent=inner)

        index_screen._handle_expand_or_switch(cast("Button", button_in_inner))

        assert index_screen._open_tag_widgets == [outer, inner]
        assert inner.parent is outer
        assert deeper.parent is None


class TestFindItem:
    def test_an_item_is_found_by_its_column_and_its_place_there(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        wanted = MagicMock(spec=IndexItemButton)
        columns = {0: [MagicMock(spec=IndexItemButton)], 1: [MagicMock(), wanted], 2: []}
        index_screen.num_columns = 3
        with patch.object(index_screen, "_get_col_buttons", side_effect=lambda col: columns[col]):
            assert index_screen._find_item(wanted) == (1, 1)
            assert index_screen._find_item(MagicMock(spec=IndexItemButton)) is None
            assert index_screen._find_item(None) is None

    def test_closing_from_a_level_takes_it_and_the_deeper_ones_out(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        parent = _FakeWidget()
        outer, middle, inner = (_FakeWidget(parent=parent) for _ in range(3))
        inner.parent = None  # already out of the grid: nothing to remove it from
        index_screen._open_tag_widgets = [outer, middle, inner]

        index_screen._close_open_widgets_from(1)

        assert index_screen._open_tag_widgets == [outer]
        assert (outer.parent, middle.parent) == (parent, None)


class TestOnIndexItemPress:
    def test_terminal_item_short_circuits_before_any_expansion(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        item = IndexItem(id="Apple", display_text="Apple")
        with (
            patch.object(ConcreteIndexScreen, "_handle_terminal_item", return_value=True),
            patch.object(ConcreteIndexScreen, "_handle_expand_or_switch") as expand,
            patch.object(ConcreteIndexScreen, "_handle_item_expansion") as expansion,
        ):
            index_screen._on_index_item_press(MagicMock(), item)

        expand.assert_not_called()
        expansion.assert_not_called()

    def test_collapse_short_circuits_before_expansion(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        item = IndexItem(id="Apple", display_text="Apple")
        with (
            patch.object(
                ConcreteIndexScreen, "_get_level_of_click_for_collapse", return_value=(True, 0)
            ),
            patch.object(ConcreteIndexScreen, "_handle_collapse") as collapse,
            patch.object(ConcreteIndexScreen, "_handle_item_expansion") as expansion,
        ):
            index_screen._on_index_item_press(MagicMock(), item)

        collapse.assert_called_once_with(0)
        expansion.assert_not_called()

    def test_expand_cleans_up_then_expands(self, index_screen: ConcreteIndexScreen) -> None:
        item = IndexItem(id="Apple", display_text="Apple")
        button = MagicMock()
        with (
            patch.object(ConcreteIndexScreen, "_handle_expand_or_switch") as expand,
            patch.object(ConcreteIndexScreen, "_handle_item_expansion") as expansion,
        ):
            index_screen._on_index_item_press(button, item)

        expand.assert_called_once_with(button)
        expansion.assert_called_once_with(button, item)


class TestIndexScreenMarkers:
    def test_an_empty_letter_logs_no_items(
        self, index_screen: ConcreteIndexScreen, loguru_sink: list[str]
    ) -> None:
        """The populated line fires for a letter with items; an empty letter says so instead."""
        index_screen._populate_index_grid("B")
        assert "Populated index page for letter 'B': no items." in loguru_sink


class TestEnterNavFocusMarker:
    def test_entering_nav_focus_logs_once_the_focus_is_drawn(
        self, index_screen: ConcreteIndexScreen, loguru_sink: list[str]
    ) -> None:
        index_screen._selected_letter_button = None
        with patch.object(ConcreteIndexScreen, "_draw_letter_focus") as draw:
            index_screen.enter_nav_focus(lambda: None)
        draw.assert_called_once()
        assert loguru_sink[-1] == "IndexScreen: entered nav focus."

    def test_a_restored_item_focus_logs_too(
        self, index_screen: ConcreteIndexScreen, loguru_sink: list[str]
    ) -> None:
        with (
            patch.object(ConcreteIndexScreen, "_restore_item_focus", return_value=True),
            patch.object(ConcreteIndexScreen, "_draw_letter_focus") as draw,
        ):
            index_screen.enter_nav_focus(lambda: None)
        draw.assert_not_called()
        assert "IndexScreen: entered nav focus." in loguru_sink


# ---------------------------------------------------------------------------
# The remote's keys inside the speech-bubble popup, and in the items panel:
# the paths no GUI test walks.
# ---------------------------------------------------------------------------

_module = barks_reader.ui.index_screen


class _StubbedPopupNav(PopupKeyboardNav):
    """The popup's navigator over stand-in bubbles, its drawing recorded rather than done."""

    def __init__(self, entries: list[MagicMock]) -> None:
        super().__init__(MagicMock())
        self.entries = entries
        self.drawn = MagicMock()
        self.cleared = MagicMock()

    def _get_entries(self) -> list[TextBoxWithTitleAndBorder]:
        return cast("list[TextBoxWithTitleAndBorder]", self.entries)

    def _draw_focus(self) -> None:
        self.drawn()

    def _clear_focus(self) -> None:
        self.cleared()


def _stand_in_popup(nav: PopupKeyboardNav) -> MagicMock:
    """Return the stand-in popup a navigator was made with, to set its body."""
    return cast("MagicMock", nav._popup)


def _popup_nav(entries: list[MagicMock]) -> tuple[_StubbedPopupNav, MagicMock, MagicMock]:
    nav = _StubbedPopupNav(entries)
    return nav, nav.drawn, nav.cleared


class TestPopupKeyboardNavKeys:
    def test_down_and_up_step_through_the_bubbles(self) -> None:
        nav, drawn, _ = _popup_nav([MagicMock(), MagicMock(), MagicMock()])
        assert nav.handle_key(_module.KEY_DOWN) is True
        assert nav.handle_key(_module.KEY_DOWN) is True
        assert nav._focused_idx == 2
        assert nav.handle_key(_module.KEY_UP) is True
        assert nav._focused_idx == 1
        assert drawn.call_count == 3

    def test_the_focus_stops_at_either_end(self) -> None:
        nav, drawn, cleared = _popup_nav([MagicMock(), MagicMock()])
        nav.handle_key(_module.KEY_UP)  # already at the first
        nav._focused_idx = 1
        nav.handle_key(_module.KEY_DOWN)  # already at the last
        assert nav._focused_idx == 1
        drawn.assert_not_called()
        cleared.assert_not_called()

    def test_with_no_bubbles_nothing_moves(self) -> None:
        nav, drawn, _ = _popup_nav([])
        nav.handle_key(_module.KEY_DOWN)
        assert nav._focused_idx == 0
        drawn.assert_not_called()

    def test_page_keys_scroll_the_bubbles_within_bounds(self) -> None:
        nav, _, _ = _popup_nav([])
        content = MagicMock(spec=_module.ScrollView)
        content.scroll_y = 0.5
        _stand_in_popup(nav).body = content
        assert nav.handle_key(_module.KEY_PAGE_DOWN) is True
        assert content.scroll_y < 0.5
        content.scroll_y = 0.95
        nav.handle_key(_module.KEY_PAGE_UP)
        assert content.scroll_y == 1.0

    def test_with_no_bubbles_no_focus_is_drawn(self, loguru_sink: list[str]) -> None:
        nav = PopupKeyboardNav(MagicMock())
        _stand_in_popup(nav).body = MagicMock(children=[])
        nav._draw_focus()
        assert nav._focused_idx == 0
        assert not any(line.startswith("Nav focus on") for line in loguru_sink)

    def test_another_key_is_not_the_popups(self) -> None:
        nav, _, _ = _popup_nav([])
        assert nav.handle_key(_module.KEY_LEFT) is False

    def test_the_bubbles_are_the_grids_children_in_display_order(self) -> None:
        nav = PopupKeyboardNav(MagicMock())
        _stand_in_popup(nav).body = MagicMock(children=[])  # the placeholder before the first show
        assert nav._get_entries() == []
        first, second = MagicMock(), MagicMock()
        grid = MagicMock()
        grid.children = [second, first]  # Kivy keeps the last added first
        _stand_in_popup(nav).body = MagicMock(children=[grid])
        assert nav._get_entries() == [first, second]


@pytest.fixture
def items_nav(index_screen: ConcreteIndexScreen) -> Generator[tuple[ConcreteIndexScreen, dict]]:
    """Put the items panel in nav mode, over stand-in columns each test fills."""
    columns: dict[int, list[MagicMock]] = {0: [], 1: []}
    index_screen._nav_active = True
    index_screen._nav_panel = _module._IndexNavPanel.ITEMS
    index_screen._nav_focused_col = 0
    index_screen._nav_focused_item_idx = 0
    with (
        patch.object(index_screen, "_get_col_buttons", side_effect=lambda col: columns[col]),
        patch.object(_module, "draw_focus_highlight"),
        patch.object(_module, "clear_focus_in_list"),
    ):
        yield index_screen, columns


class TestItemsPanelKeys:
    def test_a_screen_out_of_nav_mode_takes_no_key(self, index_screen: ConcreteIndexScreen) -> None:
        index_screen._nav_active = False
        assert index_screen.handle_key(_module.KEY_DOWN) is False

    def test_page_keys_scroll_the_index(self, items_nav: tuple[ConcreteIndexScreen, dict]) -> None:
        screen, _ = items_nav
        screen.ids.index_scroll_view.scroll_y = 0.5
        assert screen.handle_key(_module.KEY_PAGE_DOWN) is True
        assert screen.ids.index_scroll_view.scroll_y < 0.5
        screen.ids.index_scroll_view.scroll_y = 0.05
        screen.handle_key(_module.KEY_PAGE_DOWN)
        assert screen.ids.index_scroll_view.scroll_y == 0.0
        screen.handle_key(_module.KEY_PAGE_UP)
        assert screen.ids.index_scroll_view.scroll_y > 0.0

    def test_another_key_is_not_the_panels(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, _ = items_nav
        assert screen.handle_key(_module.KEY_PAGE_DOWN + 1000) is False

    def test_down_past_a_columns_last_item_goes_to_the_next_columns_first(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0], columns[1] = [MagicMock(), MagicMock()], [MagicMock()]
        screen._nav_focused_item_idx = 1
        screen.handle_key(_module.KEY_DOWN)
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (1, 0)

    def test_up_from_a_columns_first_item_goes_to_the_previous_columns_last(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0], columns[1] = [MagicMock(), MagicMock(), MagicMock()], [MagicMock()]
        screen._nav_focused_col = 1
        screen.handle_key(_module.KEY_UP)
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (0, 2)

    def test_up_from_a_later_item_goes_to_the_one_above(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0] = [MagicMock(), MagicMock(), MagicMock()]
        screen._nav_focused_item_idx = 2
        screen.handle_key(_module.KEY_UP)
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (0, 1)
        assert screen._nav_focused_btn is columns[0][1]

    def test_up_from_the_very_first_item_stays(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0] = [MagicMock()]
        screen.handle_key(_module.KEY_UP)
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (0, 0)

    def test_right_into_an_empty_column_or_past_the_last_stays(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0] = [MagicMock()]
        screen.handle_key(_module.KEY_RIGHT)  # column 1 is empty
        assert screen._nav_focused_col == 0
        columns[1] = [MagicMock()]
        screen._nav_focused_col = 1
        screen.handle_key(_module.KEY_RIGHT)  # no column 2
        assert screen._nav_focused_col == 1

    def test_keys_in_an_empty_column_do_nothing(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, _ = items_nav
        screen.handle_key(_module.KEY_DOWN)
        screen.handle_key(_module.KEY_ENTER)
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (0, 0)

    def test_right_from_the_letters_needs_items_to_go_to(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, _ = items_nav
        screen._nav_panel = _module._IndexNavPanel.ALPHABET
        screen._enter_items_panel()
        assert screen._nav_panel is _module._IndexNavPanel.ALPHABET

    def test_a_resync_out_of_the_items_panel_does_nothing(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0] = [MagicMock(), MagicMock()]
        screen._nav_panel = _module._IndexNavPanel.ALPHABET
        screen._nav_focused_item_idx = 1
        screen._resync_item_focus(MagicMock(), 1)
        assert screen._nav_focused_item_idx == 1

    def test_a_resync_whose_button_has_gone_stays_near_where_it_was(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0] = [MagicMock(), MagicMock()]
        screen._nav_focused_item_idx = 5
        screen._resync_item_focus(MagicMock(), 3)  # not in the column any more
        assert screen._nav_focused_item_idx == 1

    def test_an_item_whose_action_empties_its_column_leaves_no_focus_to_draw(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        only_item = MagicMock()
        columns[0] = [only_item]
        only_item.trigger_action.side_effect = lambda **_kw: columns[0].clear()

        screen.handle_key(_module.KEY_ENTER)

        only_item.trigger_action.assert_called_once_with(duration=0)
        assert screen._nav_focused_item_idx == 0
        assert screen._nav_focused_btn is None
        screen.ids.index_scroll_view.scroll_into_view.assert_not_called()

    def test_a_saved_item_focus_whose_button_has_gone_falls_back_to_the_letters(
        self, items_nav: tuple[ConcreteIndexScreen, dict], loguru_sink: list[str]
    ) -> None:
        """The grid is unchanged by its version, but the button is in no column."""
        screen, columns = items_nav
        columns[0], columns[1] = [MagicMock()], [MagicMock()]
        screen._nav_saved_grid_version = screen._grid_version
        screen._nav_focused_btn = MagicMock()
        with patch.object(ConcreteIndexScreen, "_draw_letter_focus") as draw_letter:
            screen.enter_nav_focus(lambda: None)
        draw_letter.assert_called_once()
        assert screen._nav_panel is _module._IndexNavPanel.ALPHABET
        assert "IndexScreen: entered nav focus." in loguru_sink


def test_the_speech_bubbles_popup_is_a_medium_frame_a_tap_outside_closes() -> None:
    with patch.object(barks_reader.ui.popup_frame, "Window") as window:
        window.width, window.height = 1760, 1300
        popup, nav = create_speech_bubble_popup("Roboto")
    assert popup.size_class is PopupSize.MEDIUM
    assert popup.pos_hint == {"center_x": 0.5, "center_y": 0.5}
    assert popup.auto_dismiss is True
    assert popup.key_handler == nav.handle_key
    assert nav.is_open is False


class TestShowSpeechBubblesPopup:
    @pytest.fixture
    def popup(self) -> Generator[MagicMock]:
        """Fill a stand-in popup, the widgets it is built from stood in for too."""
        with (
            patch.object(_module, "GridLayout"),
            patch.object(_module, "TextBoxWithTitleAndBorder"),
            patch.object(_module, "ReaderScrollView") as scroll_view_cls,
        ):
            popup = MagicMock()
            popup.scroll_view = scroll_view_cls.return_value
            yield popup

    def test_a_speaker_filter_is_named_in_the_title(self, popup: MagicMock) -> None:
        show_speech_bubbles_popup(
            popup,
            "Lost in the Andes!",
            "square eggs",
            MagicMock(fanta_pages={}),
            MagicMock(),
            speaker="other:Goldstein & Co.",
        )

        assert popup.title == (
            '[b][i]Lost in the Andes!  —  [/i]"square eggs"[/b][b]  —  [/b]Goldstein &amp; Co.'
        )
        popup.set_body.assert_called_once_with(popup.scroll_view)
        popup.open.assert_called_once()

    def test_without_a_speaker_the_title_is_the_story_and_the_search(
        self, popup: MagicMock
    ) -> None:
        show_speech_bubbles_popup(
            popup, "Lost in the Andes!", "eggs", MagicMock(fanta_pages={}), MagicMock()
        )
        assert popup.title == '[b][i]Lost in the Andes!  —  [/i]"eggs"[/b]'

    def test_a_search_that_looks_like_a_tag_is_shown_as_text(self) -> None:
        popup = MagicMock()
        show_speech_bubbles_popup(
            popup, "Lost in the Andes!", "[i]eggs", MagicMock(fanta_pages={}), MagicMock()
        )
        assert popup.title == '[b][i]Lost in the Andes!  —  [/i]"&bl;i&br;eggs"[/b]'


class TestSetBackgroundImage:
    @staticmethod
    def _load_andes(screen: ConcreteIndexScreen) -> tuple[ImageInfo, Any]:
        """Set the Andes panel as the background; return it and the loader's ready callback."""
        loader = MagicMock()
        screen._texture_loader = loader
        info = ImageInfo(from_title=Titles.LOST_IN_THE_ANDES, filename=Path("andes.png"))
        screen._set_background_image(info)
        filename, on_ready = loader.load_texture.call_args.args
        assert filename == Path("andes.png")
        return info, on_ready

    def test_a_failed_load_is_logged_and_keeps_the_background(
        self, index_screen: ConcreteIndexScreen, loguru_sink: list[str]
    ) -> None:
        """Raised on the Kivy clock, one bad panel in the rotation ended the app."""
        index_screen.current_title_str = "the story on show"
        _info, on_ready = self._load_andes(index_screen)

        on_ready(None, FileNotFoundError("no such panel"))

        assert index_screen.current_title_str == "the story on show"
        assert index_screen.image_texture is None
        failed = log_markers.IMAGE_LOAD_FAILED.format(filename="andes.png", error="no such panel")
        assert failed in loguru_sink

    def test_the_caption_and_goto_target_wait_for_the_picture(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """Set as the load began, they named the new story over the old picture."""
        _info, on_ready = self._load_andes(index_screen)
        on_ready(MagicMock(), None)
        loader = MagicMock()
        index_screen._texture_loader = loader
        ghost = ImageInfo(from_title=Titles.GHOST_OF_THE_GROTTO_THE, filename=Path("ghost.png"))

        index_screen._set_background_image(ghost)

        assert index_screen.current_title_str == ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES]
        assert index_screen._current_image_info is not ghost
        loader.load_texture.call_args.args[1](MagicMock(), None)
        assert index_screen.current_title_str == ENUM_TO_STR_TITLE[Titles.GHOST_OF_THE_GROTTO_THE]
        assert index_screen._current_image_info is ghost

    def test_a_loaded_texture_becomes_the_background(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        info, on_ready = self._load_andes(index_screen)
        texture = MagicMock()

        on_ready(texture, None)

        assert index_screen.image_texture is texture
        assert index_screen._current_image_info is info
        assert index_screen.current_title_str == ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES]

    def test_a_panel_really_from_good_neighbors_is_captioned_and_can_be_gone_to(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """The stand-in once named that story: it is told by its flag, not its title."""
        texture = MagicMock()
        real = ImageInfo(from_title=Titles.GOOD_NEIGHBORS, filename=Path("dir/neighbors.png"))
        index_screen._show_background_image(real, texture)
        assert index_screen._current_image_info is real
        assert index_screen.current_title_str == ENUM_TO_STR_TITLE[Titles.GOOD_NEIGHBORS]

    def test_the_selector_s_stand_in_is_shown_with_no_caption_and_nowhere_to_go(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        texture = MagicMock()
        stand_in = ImageInfo(
            from_title=Titles.GOOD_NEIGHBORS, filename=Path("dir/inset.png"), is_fallback=True
        )
        index_screen._show_background_image(stand_in, texture)
        assert index_screen.image_texture is texture
        assert index_screen._current_image_info is None
        assert index_screen.current_title_str == ""

    def test_a_title_barks_did_not_name_is_captioned_in_parentheses(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        caption = index_screen._get_background_title_str(Titles.VICTORY_GARDEN_THE)
        assert caption == "(The Victory Garden)"

    def test_a_background_shown_is_logged_by_its_file_name(
        self, index_screen: ConcreteIndexScreen, loguru_sink: list[str]
    ) -> None:
        andes = ImageInfo(from_title=Titles.LOST_IN_THE_ANDES, filename=Path("dir/andes.png"))

        index_screen._show_background_image(andes, MagicMock())
        index_screen._show_background_image(ImageInfo(), None)

        shown = [line for line in loguru_sink if "Index background image shown" in line]
        assert shown == [
            log_markers.INDEX_BACKGROUND_SHOWN.format(filename="andes.png"),
            log_markers.INDEX_BACKGROUND_SHOWN.format(filename="none"),
        ]

    def test_an_image_with_no_file_clears_the_background(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        _info, on_ready = self._load_andes(index_screen)
        on_ready(MagicMock(), None)
        loader = MagicMock()
        index_screen._texture_loader = loader

        index_screen._set_background_image(ImageInfo(from_title=Titles.LOST_IN_THE_ANDES))

        assert index_screen.image_texture is None
        loader.load_texture.assert_not_called()
        assert index_screen.current_title_str == ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES]


def test_a_title_whose_volume_is_missing_is_reported(index_screen: ConcreteIndexScreen) -> None:
    item = IndexItem(id=Titles.LOST_IN_THE_ANDES, display_text="Lost in the Andes!")
    index_screen.on_goto_title = MagicMock(side_effect=TitleNotInFantaInfoError("Andes"))
    index_screen._user_error_handler = MagicMock()
    with patch.object(_module.Clock, "schedule_once", side_effect=run_at_once):
        index_screen._handle_title(MagicMock(), item)
    error_type, _info = index_screen._user_error_handler.handle_error.call_args.args
    assert error_type is ErrorTypes.ArchiveVolumeNotAvailable


@pytest.mark.parametrize("focused", [True, False])
def test_a_pressed_title_row_goes_back_to_the_fill_it_had(
    index_screen: ConcreteIndexScreen, *, focused: bool
) -> None:
    """The keys still on it (its title did not open), the row keeps its focus fill."""
    item = IndexItem(id=Titles.LOST_IN_THE_ANDES, display_text="Lost in the Andes!")
    button = MagicMock()
    index_screen._nav_filled_item_btn = button if focused else MagicMock()
    theme = index_screen.index_theme
    with (
        patch.object(_module.Clock, "schedule_once", side_effect=run_at_once),
        patch.object(index_screen, "_goto_title_or_notice"),
    ):
        index_screen._handle_title(button, item)
    assert button.background_color == (theme.ITEM_BG_FOCUS if focused else theme.ITEM_BG)


class TestPopupKeyboardNavDeadEnds:
    def test_enter_with_no_bubbles_opens_nothing(self) -> None:
        nav, drawn, _ = _popup_nav([])
        assert nav.handle_key(_module.KEY_ENTER) is True
        drawn.assert_not_called()

    def test_page_keys_on_content_that_does_not_scroll_change_nothing(self) -> None:
        nav, _, _ = _popup_nav([])
        content = MagicMock()  # not a ScrollView
        content.scroll_y = 0.5
        nav._popup.content = content
        assert nav.handle_key(_module.KEY_PAGE_DOWN) is True
        assert content.scroll_y == 0.5


class TestAlphabetPanelEdges:
    def test_a_selected_letter_outside_the_alphabet_keeps_the_focus_where_it_was(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._selected_letter_button = MagicMock(text="#")
        index_screen._nav_focused_letter_idx = 3
        with (
            patch.object(ConcreteIndexScreen, "_restore_item_focus", return_value=False),
            patch.object(ConcreteIndexScreen, "_draw_letter_focus"),
        ):
            index_screen.enter_nav_focus(lambda: None)
        assert index_screen._nav_focused_letter_idx == 3

    def test_escape_with_no_one_to_hand_focus_back_to_still_leaves(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._nav_active = True
        index_screen._nav_panel = _module._IndexNavPanel.ALPHABET
        index_screen._nav_on_exit_request = None
        with patch.object(_module, "clear_focus_in_list"):
            assert index_screen.handle_key(KEY_ESCAPE) is True
        assert index_screen._nav_active is False

    def test_a_key_in_the_alphabet_draws_the_letter_focus_once(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """The press draws it: drawn again, each key logged two focus lines."""
        index_screen._populate_alphabet_menu()
        index_screen._nav_active = True
        index_screen._nav_focused_letter_idx = 0
        with (
            patch.object(index_screen, "_populate_index_for_letter"),
            patch.object(barks_reader.ui.index_screen, "clear_focus_in_list"),
            patch.object(barks_reader.ui.index_screen, "draw_focus_highlight") as draw,
        ):
            index_screen._move_letter_focus(1)

        letter = index_screen._letter_order[1]
        draw.assert_called_once_with(index_screen._alphabet_buttons[letter], INDEX_NAV_FOCUS_GROUP)

    def test_a_letter_with_no_button_is_not_selected(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._alphabet_buttons = {}
        index_screen._nav_focused_letter_idx = 0
        with patch.object(index_screen, "on_letter_press") as pressed:
            index_screen._select_focused_letter()
        pressed.assert_not_called()

    def test_a_letter_with_no_button_gets_no_focus_ring(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._alphabet_buttons = {}
        index_screen._nav_focused_letter_idx = 0
        with patch.object(_module, "draw_focus_highlight") as drawn:
            index_screen._draw_letter_focus()
        drawn.assert_not_called()

    def test_a_letter_that_cannot_be_selected_still_gets_the_focus(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """Selecting draws the ring itself; where nothing was selected, the move draws it."""
        index_screen._populate_alphabet_menu()
        index_screen._nav_focused_letter_idx = 0
        with (
            patch.object(index_screen, "_select_focused_letter", return_value=False),
            patch.object(index_screen, "_clear_letter_focus"),
            patch.object(index_screen, "_draw_letter_focus") as draw,
        ):
            index_screen._move_letter_focus(1)
        assert index_screen._nav_focused_letter_idx == 1
        draw.assert_called_once_with()

    def test_a_letter_that_was_selected_is_not_drawn_a_second_time(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._populate_alphabet_menu()
        index_screen._nav_focused_letter_idx = 0
        with (
            patch.object(index_screen, "_select_focused_letter", return_value=True),
            patch.object(index_screen, "_clear_letter_focus"),
            patch.object(index_screen, "_draw_letter_focus") as draw,
        ):
            index_screen._move_letter_focus(1)
        draw.assert_not_called()

    def test_focusing_the_item_already_focused_redraws_nothing(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._nav_focused_col, index_screen._nav_focused_item_idx = 1, 4
        with (
            patch.object(index_screen, "_clear_all_item_focus") as clear,
            patch.object(index_screen, "_draw_item_focus") as draw,
        ):
            index_screen._focus_cursor(index_screen._grid_cursor())
        clear.assert_not_called()
        draw.assert_not_called()
        assert (index_screen._nav_focused_col, index_screen._nav_focused_item_idx) == (1, 4)


class TestItemsPanelColumnEdges:
    def test_up_from_a_columns_top_with_an_empty_column_before_goes_up_out(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[1] = [MagicMock()]
        screen._nav_focused_col = 1
        with patch.object(screen, "_on_up_from_first_item") as up_out:
            screen.handle_key(_module.KEY_UP)
        up_out.assert_called_once_with()
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (1, 0)

    def test_down_past_the_last_columns_last_item_stays(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        screen.num_columns = 2
        columns[0], columns[1] = [MagicMock()], [MagicMock()]
        screen._nav_focused_col = 1
        screen.handle_key(_module.KEY_DOWN)
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (1, 0)

    def test_down_past_a_last_item_with_an_empty_column_next_stays(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        screen.num_columns = 2
        columns[0] = [MagicMock()]
        screen.handle_key(_module.KEY_DOWN)
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (0, 0)


class TestExpansionStateMachineEdges:
    def test_a_collapse_drops_a_level_already_taken_off_the_screen(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        detached = _FakeWidget(parent=None)
        index_screen._open_tag_widgets = [detached]
        index_screen._handle_collapse(0)
        assert index_screen._open_tag_widgets == []

    def test_a_switch_drops_a_level_already_taken_off_the_screen(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        detached = _FakeWidget(parent=None)
        index_screen._open_tag_widgets = [detached]
        index_screen._handle_expand_or_switch(cast("Button", _FakeWidget()))
        assert index_screen._open_tag_widgets == []

    def test_a_cycle_of_parents_is_walked_only_so_far(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """The walk up is capped, so a widget tree that loops cannot hang the press."""
        looped = _FakeWidget()
        looped.parent = looped
        index_screen._open_tag_widgets = [_FakeWidget(), _FakeWidget()]
        level = index_screen._get_level_of_click_for_expand_or_switch(cast("Button", looped))
        assert level == -1


class TestPinnedPress:
    """A press holds its row still through the rows opening or closing under it."""

    @staticmethod
    def _owner_layout(button: MagicMock | None, *rows: MagicMock) -> MagicMock:
        layout = MagicMock()
        layout.owner_button = button
        layout.children = list(reversed(rows))  # Kivy keeps children last-added-first
        return layout

    def test_an_expansion_is_pinned_with_the_expansion_as_its_populate(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        item = IndexItem(id="Apple", display_text="Apple")
        button = MagicMock()
        pinner = MagicMock()
        index_screen._row_pinner = pinner
        with (
            patch.object(ConcreteIndexScreen, "ids", new={"index_scroll_view": MagicMock()}),
            patch.object(ConcreteIndexScreen, "_handle_expand_or_switch") as expand,
            patch.object(ConcreteIndexScreen, "_handle_item_expansion") as expansion,
        ):
            index_screen._on_index_item_press(button, item)
            expand.assert_not_called()  # the expansion runs under the pin's hold
            pin = pinner.pin_row.call_args
            assert pin.args == (button,)
            assert pin.kwargs["expanding"] is True
            assert pin.kwargs["name"] == "Apple"
            assert pin.kwargs["revealed_marker"] == log_markers.INDEX_SUB_ITEMS_REVEALED
            pin.kwargs["populate"]()
        expand.assert_called_once_with(button)
        expansion.assert_called_once_with(button, item)

    def test_a_collapse_is_pinned_too(self, index_screen: ConcreteIndexScreen) -> None:
        item = IndexItem(id="Apple", display_text="Apple")
        button = MagicMock()
        pinner = MagicMock()
        index_screen._row_pinner = pinner
        index_screen._open_tag_widgets = [self._owner_layout(button)]
        with (
            patch.object(ConcreteIndexScreen, "ids", new={"index_scroll_view": MagicMock()}),
            patch.object(ConcreteIndexScreen, "_handle_collapse") as collapse,
        ):
            index_screen._on_index_item_press(button, item)
            pin = pinner.pin_row.call_args
            assert pin.kwargs["expanding"] is False
            pin.kwargs["populate"]()
        collapse.assert_called_once_with(0)

    def test_the_pin_reads_whether_the_row_is_open_and_its_first_rows(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        item = IndexItem(id="Apple", display_text="Apple")
        button = MagicMock()
        rows = [MagicMock(name=f"row{i}") for i in range(5)]
        pinner = MagicMock()
        index_screen._row_pinner = pinner
        with (
            patch.object(ConcreteIndexScreen, "ids", new={"index_scroll_view": MagicMock()}),
            patch.object(ConcreteIndexScreen, "_handle_expand_or_switch"),
            patch.object(ConcreteIndexScreen, "_handle_item_expansion"),
        ):
            index_screen._on_index_item_press(button, item)
        pin = pinner.pin_row.call_args
        assert pin.kwargs["is_open"]() is False
        assert pin.kwargs["first_rows"]() == []
        index_screen._sub_items_pending = True  # the sub-items await the next frame
        assert pin.kwargs["is_open"]() is True
        index_screen._sub_items_pending = False
        index_screen._open_tag_widgets = [self._owner_layout(button, *rows)]
        assert pin.kwargs["is_open"]() is True
        assert pin.kwargs["first_rows"]() == rows[:3]

    @pytest.mark.parametrize("titles", [1, 4])
    def test_a_speech_index_s_first_rows_are_its_rows_not_the_buttons_in_them(
        self, index_screen: ConcreteIndexScreen, titles: int
    ) -> None:
        """Each row there holds a title and its speech button; a lone row is still the row."""
        button = Button()
        layout = index_screen._new_sub_items_layout()
        rows = []
        for n in range(titles):
            row = BoxLayout(orientation="horizontal")
            row.add_widget(Button(text=f"Title {n}"))
            row.add_widget(Button(text="speech"))
            layout.add_widget(row)
            rows.append(row)
        layout.owner_button = button
        index_screen._open_tag_widgets = [layout]
        assert index_screen._first_sub_item_rows(button, 3) == rows[:3]

    def test_the_focus_resync_after_an_expansion_does_not_scroll(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """The pin glides the first rows in; a scroll's animation would write over it."""
        with patch.object(ConcreteIndexScreen, "_draw_item_focus") as draw:
            index_screen._nav_active = True
            index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
            with patch.object(ConcreteIndexScreen, "_get_col_buttons", return_value=[MagicMock()]):
                index_screen._resync_item_focus(MagicMock(), 0)
        draw.assert_called_once_with(scroll=False)


class TestFocusFollowsAPress:
    """A press by mouse moves the keyboard focus to what was pressed; the keys press as before."""

    def test_an_item_pressed_by_mouse_takes_the_focus_and_is_pressed_as_the_keys_press(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        item = IndexItem(id="Apple", display_text="Apple")
        button = MagicMock()
        index_screen._nav_active = True
        index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ALPHABET
        with (
            patch.object(
                ConcreteIndexScreen, "_get_col_buttons", return_value=[MagicMock(), button]
            ),
            patch.object(ConcreteIndexScreen, "_activate_focused_item") as activate,
            patch.object(ConcreteIndexScreen, "_handle_expand_or_switch") as expand,
        ):
            index_screen._on_index_item_press(button, item)
        assert index_screen._nav_panel == barks_reader.ui.index_screen._IndexNavPanel.ITEMS
        assert (index_screen._nav_focused_col, index_screen._nav_focused_item_idx) == (0, 1)
        activate.assert_called_once_with()
        expand.assert_not_called()  # the press by the keys does the pressing

    def test_an_item_in_no_column_is_pressed_without_moving_the_focus(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """A press on a row outside the columns (an opened title's) leaves the ring where it is."""
        item = IndexItem(id="Apple", display_text="Apple")
        button = MagicMock()
        index_screen._nav_active = True
        index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ALPHABET
        with (
            patch.object(ConcreteIndexScreen, "_get_col_buttons", return_value=[MagicMock()]),
            patch.object(ConcreteIndexScreen, "_activate_focused_item") as activate,
            patch.object(ConcreteIndexScreen, "_handle_expand_or_switch") as expand,
            patch.object(ConcreteIndexScreen, "_handle_item_expansion"),
        ):
            index_screen._on_index_item_press(button, item)
        assert index_screen._nav_panel == barks_reader.ui.index_screen._IndexNavPanel.ALPHABET
        activate.assert_not_called()
        expand.assert_called_once_with(button)

    def test_the_press_by_the_keys_presses_the_item_once(
        self, index_screen: ConcreteIndexScreen, row_pinner_stub: MagicMock
    ) -> None:
        """The keys' press comes back through the mouse press, which lets it by unplaced."""
        item = IndexItem(id="Apple", display_text="Apple")
        button = MagicMock()
        button.trigger_action.side_effect = lambda **_: index_screen._on_index_item_press(
            button, item
        )
        index_screen._nav_active = True
        index_screen._row_pinner = row_pinner_stub
        with (
            patch.object(ConcreteIndexScreen, "_get_col_buttons", return_value=[button]),
            patch.object(ConcreteIndexScreen, "_clear_letter_focus"),
            patch.object(ConcreteIndexScreen, "_clear_all_item_focus"),
            patch.object(ConcreteIndexScreen, "_draw_item_focus"),
            patch.object(ConcreteIndexScreen, "_handle_expand_or_switch") as expand,
            patch.object(ConcreteIndexScreen, "_handle_item_expansion") as expansion,
        ):
            index_screen._on_index_item_press(button, item)
        button.trigger_action.assert_called_once_with(duration=0)
        expand.assert_called_once_with(button)
        expansion.assert_called_once_with(button, item)
        assert index_screen._pressing_focused_item is False

    def test_a_press_by_the_keys_is_not_placed_again(
        self, index_screen: ConcreteIndexScreen, row_pinner_stub: MagicMock
    ) -> None:
        item = IndexItem(id="Apple", display_text="Apple")
        button = MagicMock()
        index_screen._nav_active = True
        index_screen._row_pinner = row_pinner_stub
        index_screen._pressing_focused_item = True  # inside _activate_focused_item
        with (
            patch.object(ConcreteIndexScreen, "_place_focus_on") as place,
            patch.object(ConcreteIndexScreen, "_handle_expand_or_switch") as expand,
            patch.object(ConcreteIndexScreen, "_handle_item_expansion"),
        ):
            index_screen._on_index_item_press(button, item)
        place.assert_not_called()
        expand.assert_called_once_with(button)

    def test_a_letter_pressed_by_mouse_takes_the_letter_focus(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._nav_active = True
        index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
        index_screen.treeview_index_node = MagicMock()
        index_screen.treeview_index_node.saved_state = {}
        button = MagicMock(text="C")
        with (
            patch.object(ConcreteIndexScreen, "_populate_index_for_letter"),
            patch.object(ConcreteIndexScreen, "_draw_letter_focus") as draw,
        ):
            index_screen.on_letter_press(button)
        assert index_screen._nav_panel == barks_reader.ui.index_screen._IndexNavPanel.ALPHABET
        assert index_screen._letter_order[index_screen._nav_focused_letter_idx] == "C"
        draw.assert_called_once_with()

    def test_a_letter_shown_by_a_key_pressed_item_moves_the_letter_focus_without_drawing_it(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """A cross-reference shows another page: Left from its items is then on that letter."""
        index_screen._nav_active = True
        index_screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
        index_screen._pressing_focused_item = True
        index_screen._nav_focused_letter_idx = index_screen._letter_order.index("A")
        index_screen.treeview_index_node = MagicMock()
        index_screen.treeview_index_node.saved_state = {}
        with (
            patch.object(ConcreteIndexScreen, "_populate_index_for_letter"),
            patch.object(ConcreteIndexScreen, "_draw_letter_focus") as draw,
        ):
            index_screen.on_letter_press(MagicMock(text="C"))
        assert index_screen._letter_order[index_screen._nav_focused_letter_idx] == "C"
        assert index_screen._nav_panel == barks_reader.ui.index_screen._IndexNavPanel.ITEMS
        draw.assert_not_called()


class TestMovingBetweenThePanels:
    """Left, Right, Enter and Escape between the A-Z menu and the items."""

    def test_enter_in_the_alphabet_shows_the_focused_letter(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._populate_alphabet_menu()
        index_screen._nav_active = True
        index_screen._nav_panel = _module._IndexNavPanel.ALPHABET
        index_screen._nav_focused_letter_idx = index_screen._letter_order.index("C")

        with patch.object(index_screen, "on_letter_press") as pressed:
            assert index_screen.handle_key(_module.KEY_ENTER) is True

        pressed.assert_called_once_with(index_screen._alphabet_buttons["C"])

    def test_right_from_the_alphabet_lands_on_the_first_item(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0] = [MagicMock(), MagicMock()]
        screen._nav_panel = _module._IndexNavPanel.ALPHABET
        screen._nav_focused_col, screen._nav_focused_item_idx = 1, 1  # stale, from before

        assert screen.handle_key(_module.KEY_RIGHT) is True

        assert screen._nav_panel is _module._IndexNavPanel.ITEMS
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (0, 0)
        assert screen._nav_focused_btn is columns[0][0]

    def test_right_from_the_alphabet_stays_when_the_letter_has_no_items(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, _columns = items_nav
        screen._nav_panel = _module._IndexNavPanel.ALPHABET

        assert screen.handle_key(_module.KEY_RIGHT) is True

        assert screen._nav_panel is _module._IndexNavPanel.ALPHABET

    def test_the_row_that_says_a_letter_has_no_items_is_not_one_the_keys_reach(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        """Built as the screen builds an empty letter: Right from the alphabet stays."""
        column = BoxLayout()
        column.add_widget(_module.IndexNoItemsButton(text="*** No index items for 'X' ***"))
        index_screen.ids.left_column_layout = column
        index_screen._nav_active = True
        index_screen._nav_panel = _module._IndexNavPanel.ALPHABET

        assert index_screen._get_col_buttons(0) == []
        assert index_screen.handle_key(_module.KEY_RIGHT) is True
        assert index_screen._nav_panel is _module._IndexNavPanel.ALPHABET

    def test_an_item_beside_the_no_items_row_is_still_reached(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        column = BoxLayout()
        item = _module.IndexItemButton(text="Apple")
        column.add_widget(_module.IndexNoItemsButton(text="none"))
        column.add_widget(item)
        index_screen.ids.left_column_layout = column

        assert index_screen._get_col_buttons(0) == [item]

    @pytest.mark.parametrize("key", [_module.KEY_LEFT, KEY_ESCAPE])
    def test_left_from_the_first_column_and_escape_go_back_to_the_alphabet(
        self, items_nav: tuple[ConcreteIndexScreen, dict], key: int
    ) -> None:
        screen, columns = items_nav
        columns[0] = [MagicMock()]

        assert screen.handle_key(key) is True

        assert screen._nav_panel is _module._IndexNavPanel.ALPHABET
        assert screen._nav_active is True  # still on the screen: only Escape there leaves

    def test_left_from_a_later_column_goes_to_the_column_before(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0], columns[1] = [MagicMock()], [MagicMock()]
        screen._nav_focused_col = 1

        assert screen.handle_key(_module.KEY_LEFT) is True

        assert screen._nav_panel is _module._IndexNavPanel.ITEMS
        assert screen._nav_focused_col == 0

    def test_coming_back_to_an_unchanged_grid_puts_the_focus_on_the_item_it_left(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        left = MagicMock()
        columns[0], columns[1] = [MagicMock()], [MagicMock(), left]
        screen._nav_focused_btn = left
        screen._nav_saved_grid_version = screen._grid_version
        screen._nav_focused_col, screen._nav_focused_item_idx = 0, 0  # stale
        screen._nav_active = False

        screen.enter_nav_focus(lambda: None)

        assert screen._nav_panel is _module._IndexNavPanel.ITEMS
        assert (screen._nav_focused_col, screen._nav_focused_item_idx) == (1, 1)

    def test_coming_back_to_a_grid_filled_again_starts_at_the_alphabet(
        self, items_nav: tuple[ConcreteIndexScreen, dict]
    ) -> None:
        screen, columns = items_nav
        columns[0] = [MagicMock()]
        screen._nav_focused_btn = columns[0][0]
        screen._nav_saved_grid_version = screen._grid_version - 1  # another letter since
        screen._nav_active = False

        screen.enter_nav_focus(lambda: None)

        assert screen._nav_panel is _module._IndexNavPanel.ALPHABET


class TestTheColumnsButtons:
    """The buttons of a column, read from the widgets: the top one first."""

    @staticmethod
    def _button() -> MagicMock:
        return MagicMock(spec=Button)

    @staticmethod
    def _box(*children: object) -> SimpleNamespace:
        # Kivy lists children newest first: the last added, the lowest on screen, leads.
        return SimpleNamespace(children=list(reversed(children)))

    def test_a_columns_buttons_include_those_in_its_open_lists_in_screen_order(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        first, sub_one, sub_two, last = (self._button() for _ in range(4))
        index_screen.ids.left_column_layout = self._box(
            first, self._box(sub_one, self._box(sub_two)), last
        )

        assert index_screen._get_col_buttons(0) == [first, sub_one, sub_two, last]

    def test_with_two_columns_the_middle_one_is_left_out(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        in_middle, in_right = self._button(), self._button()
        index_screen.ids.left_column_layout = self._box()
        index_screen.ids.middle_column_layout = self._box(in_middle)
        index_screen.ids.right_column_layout = self._box(in_right)

        index_screen.num_columns = 2
        assert index_screen._get_col_buttons(1) == [in_right]
        index_screen.num_columns = 3
        assert index_screen._get_col_buttons(1) == [in_middle]
        assert index_screen._get_col_buttons(2) == [in_right]


class TestTheRotatingBackground:
    """What `ConcreteIndexScreen` stubs out: the base class's image rotation."""

    def test_change_pics_shows_a_new_image_once_a_letter_is_on_show(
        self, index_screen: ConcreteIndexScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(index_screen, "_new_index_image") as new_image:
            index_screen._selected_letter_button = None
            index_screen.update_background_image()
            new_image.assert_not_called()
            assert log_markers.INDEX_BACKGROUND_CHANGE_ASKED not in loguru_sink

            index_screen._selected_letter_button = MagicMock()
            index_screen.update_background_image()
            new_image.assert_called_once_with()
            assert log_markers.INDEX_BACKGROUND_CHANGE_ASKED in loguru_sink

    def test_a_new_image_is_shown_at_once_and_then_at_each_interval(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        earlier = MagicMock()
        index_screen._index_image_change_event = earlier
        with (
            patch.object(
                ConcreteIndexScreen, "_cancel_index_image_change_events", autospec=True
            ) as cancel,
            patch.object(index_screen, "_reset_background_image_caches") as reset_caches,
            patch.object(index_screen, "_next_background_image") as next_image,
            patch.object(Clock, "schedule_interval") as schedule,
        ):
            cancel.side_effect = IndexScreen._cancel_index_image_change_events
            IndexScreen._new_index_image(index_screen)

            reset_caches.assert_called_once_with()
            earlier.cancel.assert_called_once_with()
            next_image.assert_called_once_with()
            tick, seconds = schedule.call_args.args
            assert seconds == index_screen.index_image_change_seconds
            assert index_screen._index_image_change_event is schedule.return_value

            tick(0.0)
            assert next_image.call_count == 2

    def test_cancelling_with_no_rotation_running_does_nothing(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        index_screen._index_image_change_event = None
        IndexScreen._cancel_index_image_change_events(index_screen)
        assert index_screen._index_image_change_event is None


class TestTheBubblesPopupsPages:
    def test_each_page_gets_a_box_and_a_press_on_it_goes_to_that_page(self) -> None:
        pages = {
            "fanta-3": MagicMock(comic_page="5"),
            "fanta-9": MagicMock(comic_page="11"),
        }
        on_page_press = MagicMock()
        with (
            patch.object(_module, "GridLayout") as grid_cls,
            patch.object(_module, "TextBoxWithTitleAndBorder") as box_cls,
            patch.object(_module, "ReaderScrollView"),
            patch.object(_module, "format_page_speech_bubbles", return_value="bubbles") as fmt,
        ):
            box_cls.side_effect = MagicMock
            show_speech_bubbles_popup(
                MagicMock(),
                "Lost in the Andes!",
                "eggs",
                MagicMock(fanta_pages=pages),
                on_page_press,
                text_font_size=20,
            )

        boxes = [added.args[0] for added in grid_cls.return_value.add_widget.call_args_list]
        assert [(box.title, box.content) for box in boxes] == [
            ("Page 5", "bubbles"),
            ("Page 11", "bubbles"),
        ]
        # The speaker line is set a step smaller than the lettering.
        speaker_size = fmt.call_args_list[0].args[2]
        assert 0 < speaker_size < 20
        # Each box goes to its own page: the first, not the last one made.
        release = boxes[0].ids.the_text_id.bind.call_args.kwargs["on_release"]
        release(MagicMock())
        on_page_press.assert_called_once_with("Lost in the Andes!", "5")

    def test_a_one_pagers_box_is_headed_by_its_issue_and_a_press_names_no_page(self) -> None:
        on_page_press = MagicMock()
        with (
            patch.object(_module, "GridLayout") as grid_cls,
            patch.object(_module, "TextBoxWithTitleAndBorder") as box_cls,
            patch.object(_module, "ReaderScrollView"),
            patch.object(_module, "format_page_speech_bubbles", return_value="bubbles"),
        ):
            box_cls.side_effect = MagicMock
            show_speech_bubbles_popup(
                MagicMock(),
                "Nest Egg Collector",
                "money",
                MagicMock(fanta_pages={"112": MagicMock(comic_page="112")}),
                on_page_press,
            )

        boxes = [added.args[0] for added in grid_cls.return_value.add_widget.call_args_list]
        assert [(box.title, box.content) for box in boxes] == [("Uncle Scrooge #39", "bubbles")]
        boxes[0].ids.the_text_id.bind.call_args.kwargs["on_release"](MagicMock())
        on_page_press.assert_called_once_with("Nest Egg Collector", "")


class TestThePopupsNavState:
    def test_the_popup_is_open_until_it_is_dismissed_not_until_it_has_faded(self) -> None:
        """Enter straight after Escape opened the comic of the bubble the ring had been on."""
        popup = MagicMock(is_closing=False)
        nav = PopupKeyboardNav(popup)
        assert nav.is_open is True
        popup.is_closing = True  # in the window still
        assert nav.is_open is False
        popup.is_closing, popup.parent = False, None
        assert nav.is_open is False

    def test_enter_presses_the_focused_bubble(self) -> None:
        nav = PopupKeyboardNav(MagicMock())
        entries = [MagicMock(), MagicMock()]
        nav._focused_idx = 1
        with patch.object(PopupKeyboardNav, "_get_entries", return_value=entries):
            assert nav.handle_key(_module.KEY_ENTER) is True

        entries[1].ids.the_text_id.trigger_action.assert_called_once_with(duration=0)
        entries[0].ids.the_text_id.trigger_action.assert_not_called()

    @pytest.mark.parametrize("fails", [False, True])
    def test_a_press_is_the_keys_only_while_enter_makes_it(self, fails: bool) -> None:
        """The mouse's next press must not pass for Enter's, though Enter's handler raised."""
        nav = PopupKeyboardNav(MagicMock())
        seen: list[bool] = []

        def press(*, duration: float) -> None:
            assert duration == 0  # over on return: a timed one is released after the flag is down
            seen.append(nav.is_pressing_bubble)
            if fails:
                raise RuntimeError

        entry = MagicMock()
        entry.ids.the_text_id.trigger_action.side_effect = press
        assert nav.is_pressing_bubble is False
        with (
            patch.object(PopupKeyboardNav, "_get_entries", return_value=[entry]),
            pytest.raises(RuntimeError) if fails else contextlib.nullcontext(),
        ):
            nav.handle_key(_module.KEY_ENTER)

        assert seen == [True]
        assert nav.is_pressing_bubble is False

    def test_a_focus_past_the_last_entry_is_brought_back_to_it(self) -> None:
        nav = PopupKeyboardNav(MagicMock())
        entries = [MagicMock(), MagicMock()]
        nav._focused_idx = 5
        with (
            patch.object(PopupKeyboardNav, "_get_entries", return_value=entries),
            patch.object(_module, "draw_focus_highlight") as draw,
        ):
            nav._draw_focus()

        assert nav._focused_idx == 1
        draw.assert_called_once_with(
            entries[1], POPUP_NAV_FOCUS_GROUP, line_width=3, under_children=True
        )


def _has_ring(widget: Widget, group: str = _module.INDEX_NAV_FOCUS_GROUP) -> bool:
    """Whether a focus ring of `group` is drawn on `widget`, in either of its layers."""
    canvas = widget.canvas
    assert canvas is not None
    return bool(canvas.after.get_group(group) or canvas.before.get_group(group))


class TestTheItemsFocusOnRealWidgets:
    """The focus ring and fill on real columns of buttons, as the screen builds them.

    The other tests stand a mock in for every row, so none of them sees a ring drawn or
    a fill put back.
    """

    @pytest.fixture
    def screen(self, index_screen: ConcreteIndexScreen) -> ConcreteIndexScreen:
        """Return the screen in nav mode over a real left column of three item rows."""
        column = BoxLayout(orientation="vertical")
        for name in ("Ant", "Apple", "Axe"):
            column.add_widget(Button(text=name))
        index_screen.ids.left_column_layout = column
        index_screen.ids.middle_column_layout = BoxLayout(orientation="vertical")
        index_screen.ids.right_column_layout = BoxLayout(orientation="vertical")
        index_screen._nav_active = True
        index_screen._nav_panel = _module._IndexNavPanel.ITEMS
        index_screen._nav_focused_col = 0
        index_screen._nav_focused_item_idx = 0
        return index_screen

    @staticmethod
    def _rows(screen: ConcreteIndexScreen) -> list[Button]:
        return screen._get_col_buttons(0)

    def test_the_focused_row_has_the_ring_and_the_fill(self, screen: ConcreteIndexScreen) -> None:
        screen._draw_item_focus()
        first, second, _ = self._rows(screen)
        assert _has_ring(first)
        assert list(first.background_color) == list(screen.index_theme.ITEM_BG_FOCUS)
        assert not _has_ring(second)
        screen.ids.index_scroll_view.scroll_into_view.assert_called_once_with(first)

    def test_down_moves_the_ring_and_the_fill_and_puts_the_old_rows_fill_back(
        self, screen: ConcreteIndexScreen
    ) -> None:
        screen._draw_item_focus()
        first, second, _ = self._rows(screen)

        assert screen.handle_key(_module.KEY_DOWN) is True

        assert not _has_ring(first)
        assert list(first.background_color) == list(screen.index_theme.ITEM_BG)
        assert _has_ring(second)
        assert list(second.background_color) == list(screen.index_theme.ITEM_BG_FOCUS)

    def test_clearing_the_focus_reaches_a_row_of_sub_items_inside_the_column(
        self, screen: ConcreteIndexScreen
    ) -> None:
        """Sub-items sit in a layout of their own in the column, a level down."""
        sub_items = BoxLayout(orientation="vertical")
        title = Button(text="A title under Apple")
        sub_items.add_widget(title)
        screen.ids.left_column_layout.add_widget(sub_items, index=1)  # under "Apple"
        assert [row.text for row in self._rows(screen)] == [
            "Ant",
            "Apple",
            "A title under Apple",
            "Axe",
        ]
        screen._nav_focused_item_idx = 2
        screen._draw_item_focus()
        assert _has_ring(title)

        screen._clear_all_item_focus()

        assert not _has_ring(title)
        assert list(title.background_color) == list(screen.index_theme.ITEM_BG)

    def test_a_button_in_no_column_is_not_one_the_focus_can_be_placed_on(
        self, screen: ConcreteIndexScreen
    ) -> None:
        assert screen._place_focus_on(Button(text="elsewhere")) is False
        assert screen._nav_focused_item_idx == 0

    def test_leaving_nav_mode_twice_clears_nothing_the_second_time(
        self, screen: ConcreteIndexScreen
    ) -> None:
        screen._nav_active = False
        with patch.object(screen, "_clear_all_item_focus") as clear:
            screen.exit_nav_focus()
        clear.assert_not_called()


def test_an_open_container_is_found_by_the_button_it_opened_under(
    index_screen: ConcreteIndexScreen,
) -> None:
    """One lookup, by identity, behind "is it open", "close it" and "its first rows"."""
    group, tag, closed = MagicMock(), MagicMock(), MagicMock()
    first_rows = [MagicMock(), MagicMock()]
    outer = MagicMock(owner_button=group, children=[MagicMock(), MagicMock()])
    inner = MagicMock(owner_button=tag, children=list(reversed(first_rows)))
    index_screen._open_tag_widgets = [outer, inner]

    assert index_screen._open_level_of(group) == 0
    assert index_screen._open_level_of(tag) == 1
    assert index_screen._open_level_of(closed) is None
    assert index_screen._is_open_owner(tag) is True
    assert index_screen._is_open_owner(closed) is False
    assert index_screen._get_level_of_click_for_collapse(tag) == (True, 1)
    assert index_screen._get_level_of_click_for_collapse(closed) == (False, -1)
    assert index_screen._first_sub_item_rows(tag, 2) == first_rows
    assert index_screen._first_sub_item_rows(closed, 2) == []


class TestOpeningSubItems:
    """What every index does to open an item: written once, in the base screen."""

    @pytest.fixture
    def opened(self, index_screen: ConcreteIndexScreen) -> tuple[ConcreteIndexScreen, Button]:
        """Return the screen with "Apple" opened in a real column, and its row."""
        column = BoxLayout(orientation="vertical")
        rows = [Button(text=name) for name in ("Ant", "Apple", "Axe")]
        for row in rows:
            column.add_widget(row)
        index_screen.ids.left_column_layout = column
        item = IndexItem(id="Apple", display_text="Apple")
        with (
            patch.object(_module.Clock, "schedule_once", side_effect=run_at_once),
            patch.object(index_screen, "_sub_items_added") as added,
        ):
            index_screen._open_sub_items(rows[1], item)
        added.assert_called_once_with(item, index_screen._open_tag_widgets[-1])
        return index_screen, rows[1]

    def test_the_sub_items_go_in_directly_under_the_items_row(
        self, opened: tuple[ConcreteIndexScreen, Button]
    ) -> None:
        screen, row = opened
        assert [button.text for button in screen._get_col_buttons(0)] == [
            "Ant",
            "Apple",
            "under Apple",
            "Axe",
        ]
        assert (screen._open_tag_button, screen._open_tag_item) == (
            row,
            IndexItem(id="Apple", display_text="Apple"),
        )

    def test_their_layout_is_tagged_with_the_row_and_is_as_tall_as_its_rows(
        self, opened: tuple[ConcreteIndexScreen, Button]
    ) -> None:
        screen, row = opened
        (layout,) = screen._open_tag_widgets
        assert layout.owner_button is row
        assert screen._is_open_owner(row) is True
        assert layout.size_hint_y is None
        layout.minimum_height = 75
        assert layout.height == 75

    def test_the_row_for_a_letter_with_no_items_is_in_the_index_s_item_font(
        self, index_screen: ConcreteIndexScreen
    ) -> None:
        with patch.object(_module, "IndexNoItemsButton") as button_cls:
            button = IndexScreen._get_no_items_button(index_screen, "X")
        assert button is button_cls.return_value
        assert button_cls.call_args.kwargs == {
            "text": "*** No index items for 'X' ***",
            "color": index_screen.index_theme.MENU_TEXT,
            "font_name": "Roboto",
            "font_size": 14,
        }

    @pytest.mark.parametrize("was_selected", [True, False])
    def test_a_selection_moves_from_the_button_that_had_it(self, *, was_selected: bool) -> None:
        old = MagicMock(is_selected=True) if was_selected else None
        new = MagicMock(is_selected=False)
        _module.move_selection(old, new)
        assert new.is_selected is True
        if old is not None:
            assert old.is_selected is False

    def test_a_button_pressed_again_keeps_its_selection(self) -> None:
        button = MagicMock(is_selected=True)
        _module.move_selection(button, button)
        assert button.is_selected is True


def test_the_alphabet_panel_leaves_a_key_that_is_not_its_own(
    index_screen: ConcreteIndexScreen,
) -> None:
    index_screen._nav_active = True
    index_screen._nav_panel = _module._IndexNavPanel.ALPHABET
    assert index_screen.handle_key(ord("q")) is False


def test_a_letter_pressed_that_the_menu_does_not_have_moves_no_letter_focus(
    index_screen: ConcreteIndexScreen,
) -> None:
    """A button not of the menu (a saved letter of another index): the page is still shown."""
    index_screen._nav_active = True
    index_screen._nav_focused_letter_idx = 3
    with (
        patch.object(ConcreteIndexScreen, "_populate_index_for_letter") as populate,
        patch.object(ConcreteIndexScreen, "_draw_letter_focus") as draw,
    ):
        index_screen.on_letter_press(MagicMock(text="?"))
    populate.assert_called_once_with("?")
    assert index_screen._nav_focused_letter_idx == 3
    draw.assert_not_called()


def test_a_bubble_s_text_box_keeps_its_title_and_content() -> None:
    box = TextBoxWithTitleAndBorder("Page 5", "Quack!")
    assert (box.title, box.content) == ("Page 5", "Quack!")


class TestPopupKeyboardNavOnRealWidgets:
    def test_escape_closes_the_popup(self) -> None:
        nav, _, _ = _popup_nav([MagicMock()])
        assert nav.handle_key(KEY_ESCAPE) is True
        _stand_in_popup(nav).dismiss.assert_called_once_with()

    def test_the_focused_bubble_gets_the_ring_and_is_scrolled_into_view(self) -> None:
        """Over a real scroll view of real bubbles: Down rings the second and shows it."""
        grid = GridLayout(cols=1)
        bubbles = [BoxLayout(), BoxLayout(), BoxLayout()]
        for bubble in bubbles:
            grid.add_widget(bubble)
        body = ScrollView()
        body.add_widget(grid)
        nav = PopupKeyboardNav(MagicMock(body=body))

        with patch.object(body, "scroll_to") as scroll_to:
            nav._draw_focus()
            assert nav.handle_key(_module.KEY_DOWN) is True

        group = _module.POPUP_NAV_FOCUS_GROUP
        assert [_has_ring(bubble, group) for bubble in bubbles] == [False, True, False]
        assert [found.args for found in scroll_to.call_args_list] == [(bubbles[0],), (bubbles[1],)]


class TestATitleCutToItsColumn:
    """A title too long for its row gives way to an ellipsis; its pages are kept."""

    WIDE = 600
    NARROW = 150

    @staticmethod
    def _button(full_text: str, width: float) -> IndexTitleItemButton:
        button = IndexTitleItemButton(
            full_text=full_text,
            font_name="Roboto",
            font_size=14,
            italic=True,
            padding=[20, 0, 0, 0],
        )
        button.width = width
        return button

    @staticmethod
    def _shown_width(button: IndexTitleItemButton) -> float:
        measure = _module.CoreLabel(font_name="Roboto", font_size=14, italic=True)
        return measure.get_extents(button.text)[0]

    def test_a_title_with_room_shows_whole(self) -> None:
        button = self._button("Donald Duck's Atom Bomb, 5", self.WIDE)
        assert button.text == "Donald Duck's Atom Bomb, 5"

    def test_a_title_too_long_is_cut_and_keeps_its_pages(self) -> None:
        button = self._button("Donald Duck's Atom Bomb, 5", self.NARROW)

        assert button.text.startswith("Donald")
        assert button.text.endswith("\u2026, 5")
        assert self._shown_width(button) <= self.NARROW - 20

    def test_as_much_of_the_title_shows_as_fits(self) -> None:
        title, pages = "Donald Duck's Atom Bomb", ", 5"
        button = self._button(title + pages, self.NARROW)
        kept = len(button.text) - len("\u2026" + pages)

        one_more = f"{title[: kept + 1]}\u2026{pages}"
        measure = _module.CoreLabel(font_name="Roboto", font_size=14, italic=True)
        assert 0 < kept < len(title)
        assert measure.get_extents(one_more)[0] > self.NARROW - 20 - dp(4)

    def test_an_article_listed_after_the_title_is_cut_with_it(self) -> None:
        button = self._button("Golden Christmas Tree, The, 11", self.NARROW)

        assert button.text.startswith("Golden")
        assert button.text.endswith("\u2026, 11")
        assert ", The" not in button.text

    def test_a_title_with_no_pages_ends_in_the_ellipsis(self) -> None:
        button = self._button("A Very Long Title Indeed With No Page", self.NARROW)

        assert button.text.startswith("A Very")
        assert button.text.endswith("\u2026")

    def test_a_row_widened_shows_the_whole_title_again(self) -> None:
        button = self._button("Donald Duck's Atom Bomb, 5", self.NARROW)

        button.width = self.WIDE

        assert button.text == "Donald Duck's Atom Bomb, 5"

    def test_a_row_with_no_width_yet_keeps_the_whole_text(self) -> None:
        button = self._button("Donald Duck's Atom Bomb, 5", 0)
        assert button.text == "Donald Duck's Atom Bomb, 5"

    def test_a_bold_row_is_measured_in_bold(self) -> None:
        """A tag group's rows are bold, and wider for it: measured plain, they overran."""
        title, pages = "Donald Duck's Atom Bomb", ", 5"
        button = IndexTitleItemButton(
            full_text=title + pages,
            font_name="Roboto",
            font_size=14,
            bold=True,
            padding=[20, 0, 0, 0],
        )
        button.width = self.NARROW
        measure = _module.CoreLabel(font_name="Roboto", font_size=14, bold=True)
        assert button.text.endswith("\u2026, 5")
        assert measure.get_extents(button.text)[0] <= self.NARROW - 20

    def test_a_row_of_markup_is_left_whole_for_kivy_to_cut(self) -> None:
        """A tag's heading: cut by the character, its markup tags would be cut through."""
        heading = "Uncle Scrooge: [i]outside the Uncle Scrooge series[/i]"
        button = IndexTitleItemButton(full_text=heading, markup=True, font_size=14)
        button.width = self.NARROW
        assert button.text == heading
        assert (button.shorten, button.shorten_from) == (True, "right")

    def test_a_plain_row_is_cut_here_and_not_by_kivy_as_well(self) -> None:
        button = self._button("Donald Duck's Atom Bomb, 5", self.NARROW)
        assert button.shorten is False

    def test_a_row_fills_its_column_unless_told_otherwise(self) -> None:
        assert IndexTitleItemButton().size_hint == [1, None]
        assert IndexTitleItemButton(size_hint=(0.9, None)).size_hint == [0.9, None]


class TestATitleRowsFill:
    """A title row draws its own fill, from a little ahead of its text to its end."""

    @staticmethod
    def _fill(button: IndexTitleItemButton) -> tuple[Color, Rectangle]:
        canvas = button.canvas
        assert canvas is not None
        colour, rectangle = (
            instruction
            for instruction in canvas.before.children
            if isinstance(instruction, (Color, Rectangle))
        )
        return colour, rectangle

    @pytest.mark.parametrize(
        ("state", "colour"), [("normal", [0.1, 0.2, 0.3, 1.0]), ("down", [0.9, 0.8, 0.7, 1.0])]
    )
    def test_the_fill_is_the_colour_of_the_rows_state(
        self, state: str, colour: list[float]
    ) -> None:
        button = IndexTitleItemButton(
            full_text="A title",
            background_color_normal=(0.1, 0.2, 0.3, 1.0),
            background_color_down=(0.9, 0.8, 0.7, 1.0),
        )
        button.padding = [50, 0, 0, 0]
        button.pos = (10, 20)
        button.size = (300, 25)

        button.state = state  # bound: the canvas is redrawn as the state changes

        drawn_colour, rectangle = self._fill(button)
        assert drawn_colour.rgba == pytest.approx(colour)
        # From 0.8 of the indent, a little ahead of the text, to the row's end.
        assert rectangle.pos == (10 + 40, 20)
        assert rectangle.size == (300 - 40, 25)

    def test_the_fill_runs_on_under_a_speech_button_beside_the_row(self) -> None:
        button = IndexTitleItemButton(full_text="A title", fill_past_right=21)
        button.padding = [50, 0, 0, 0]
        button.pos = (10, 20)
        button.size = (300, 21)

        _, rectangle = self._fill(button)
        assert rectangle.pos == (10 + 40, 20)
        assert rectangle.size == (300 - 40 + 21, 21)
