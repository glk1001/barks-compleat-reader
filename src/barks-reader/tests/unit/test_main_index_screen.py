# ruff: noqa: SLF001

from __future__ import annotations

from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, call, patch

import barks_reader.core.main_index
import barks_reader.ui.index_screen
import barks_reader.ui.main_index_screen
import pytest
from barks_fantagraphics.barks_tags import TagGroups, Tags
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.index_items import IndexItem
from barks_reader.ui.main_index_screen import MainIndexScreen
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from unit_helpers import run_at_once, run_last_scheduled

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Sequence


@pytest.fixture
def mock_settings() -> MagicMock:
    settings = MagicMock()
    settings.file_paths.barks_panels_are_encrypted = False
    settings.show_fun_view_title_info = True
    return settings


@pytest.fixture
def main_index_screen(
    mock_settings: MagicMock,
    mock_font_manager: MagicMock,
    mock_user_error_handler: MagicMock,
) -> Generator[MainIndexScreen]:
    # Patch the superclass __init__ to avoid Kivy widget initialization
    with patch.object(barks_reader.ui.index_screen.IndexScreen, "__init__"):  # noqa: SIM117
        # Patch dependencies created in __init__
        with (
            patch.object(barks_reader.ui.main_index_screen, "ImageSelector"),
            patch.object(barks_reader.ui.main_index_screen, "ReaderFilePathsResolver"),
            patch.object(barks_reader.ui.main_index_screen, "PanelTextureLoader"),
            patch.object(MainIndexScreen, "_populate_alphabet_menu"),
        ):
            screen = MainIndexScreen(mock_settings, mock_font_manager, mock_user_error_handler)

            # What the stood-in super().__init__ would have set. The screen's own
            # constructor is left to set its own, so a test can hold it to that.
            screen.ids = MagicMock()
            screen.index_theme = MagicMock()
            screen._alphabet_buttons = {}
            screen._open_tag_widgets = []
            screen._nav_filled_item_btn = None
            screen._open_tag_item = None
            screen.treeview_index_node = MagicMock()
            screen.treeview_index_node.saved_state = {}

            yield screen


class TestMainIndexScreen:
    def test_the_screen_is_built_with_its_own_selector_loader_and_index(
        self,
        main_index_screen: MainIndexScreen,
        mock_settings: MagicMock,
        mock_font_manager: MagicMock,
        mock_user_error_handler: MagicMock,
    ) -> None:
        # Still stood in while the fixture is live: the classes the constructor called.
        module = barks_reader.ui.main_index_screen
        resolver_class = cast("MagicMock", module.ReaderFilePathsResolver)
        selector_class = cast("MagicMock", module.ImageSelector)
        loader_class = cast("MagicMock", module.PanelTextureLoader)

        resolver_class.assert_called_once_with(mock_settings.file_paths)
        selector_class.assert_called_once_with(resolver_class.return_value, mock_settings)
        loader_class.assert_called_once_with()
        assert main_index_screen._random_title_images is selector_class.return_value
        assert main_index_screen._texture_loader is loader_class.return_value
        assert main_index_screen._font_manager is mock_font_manager
        assert main_index_screen._user_error_handler is mock_user_error_handler
        assert main_index_screen._tag_entries == {}
        assert main_index_screen._open_tag_item is None
        cast("MagicMock", main_index_screen._populate_alphabet_menu).assert_called_once_with()

    def test_the_index_built_at_the_start_has_entries_under_letters_and_titles_among_them(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        index = main_index_screen._item_index

        assert {"A", "L", "Z"} <= set(index)
        assert any(item.id is Titles.LOST_IN_THE_ANDES for item in index["L"])

    def test_get_items_for_letter(self, main_index_screen: MainIndexScreen) -> None:
        # Clear the index built during init so we can test with controlled data
        main_index_screen._item_index.clear()

        # Manually populate with test items
        main_index_screen._item_index["A"] = [
            IndexItem(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD, "Apple"),
            IndexItem(Titles.VICTORY_GARDEN_THE, "Ant, The"),
        ]
        main_index_screen._item_index["B"] = [IndexItem(Titles.RABBITS_FOOT_THE, "Banana")]

        # Test 'A'
        items_a = main_index_screen._get_items_for_letter("A")

        assert len(items_a) == 2  # noqa: PLR2004
        display_texts = [i.display_text for i in items_a]
        assert "Apple" in display_texts
        assert "Ant, The" in display_texts

        # Test 'B'
        items_b = main_index_screen._get_items_for_letter("B")
        assert len(items_b) == 1
        assert items_b[0].display_text == "Banana"

    def test_a_letter_with_no_entries_still_gets_a_background(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        """The menu offers X, which has no page: only a defaultdict kept this from a KeyError."""
        main_index_screen._item_index = {"A": [IndexItem(Titles.TRUANT_OFFICER_DONALD, "A")]}
        main_index_screen._selected_letter_button = MagicMock(text="X")
        main_index_screen._cached_all_titles_for_letter = []

        with patch.object(main_index_screen, "_set_background_image") as set_image:
            main_index_screen._next_background_image()

        main_index_screen._random_title_images.get_random_image.assert_called_once_with([])
        set_image.assert_called_once()
        assert "X" not in main_index_screen._item_index

    def test_create_index_button(self, main_index_screen: MainIndexScreen) -> None:
        item = IndexItem(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD, "My Title")

        with patch.object(barks_reader.ui.main_index_screen, "IndexItemButton") as mock_btn_cls:
            btn = main_index_screen._create_index_button(item)

            mock_btn_cls.assert_called_once()
            # Check args
            _, kwargs = mock_btn_cls.call_args
            assert kwargs["text"] == "My Title"
            assert btn is mock_btn_cls.return_value

    def test_a_cross_reference_row_reads_see_in_italics(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        item = IndexItem(Tags.GOLDIE_OGILT, "Glittering Goldie", see="O'Gilt, Goldie")
        with patch.object(barks_reader.ui.main_index_screen, "IndexItemButton") as mock_btn_cls:
            main_index_screen._create_index_button(item)
        _, kwargs = mock_btn_cls.call_args
        assert kwargs["text"] == "Glittering Goldie. [i]See[/i] O'Gilt, Goldie"
        assert kwargs["markup"] is True

    def test_on_index_item_press(self, main_index_screen: MainIndexScreen) -> None:
        # MainIndexScreen._on_index_item_press usually navigates to the title.

        mock_item = MagicMock()
        mock_item.id = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        mock_item.page_to_goto = "1"

        mock_button = MagicMock()

        # Mock the callback
        mock_callback = MagicMock()
        main_index_screen.on_goto_title = mock_callback

        # We need to patch Clock to execute the delayed calls
        with patch.object(Clock, "schedule_once") as mock_schedule:
            # Capture lambdas
            callbacks = []

            def side_effect(func: Callable[[float], None], _dt: float) -> None:
                callbacks.append(func)

            mock_schedule.side_effect = side_effect

            main_index_screen._on_index_item_press(mock_button, mock_item)

            # Execute callbacks (highlight, goto, reset)
            for cb in callbacks:
                cb(0)

            # Verify callback called
            mock_callback.assert_called()
            args, _ = mock_callback.call_args
            image_info = args[0]
            page = args[1]

            assert image_info.from_title == Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
            assert page == "1"


class TestTagMarkers:
    """The lines a GUI test waits on as a tag or tag group opens beneath its row."""

    def test_opening_a_tag_group_logs_it_and_schedules_its_tags(
        self, main_index_screen: MainIndexScreen, loguru_sink: list[str]
    ) -> None:
        group = next(iter(barks_reader.ui.main_index_screen.BARKS_TAG_GROUPS))
        with patch.object(Clock, "schedule_once") as schedule:
            main_index_screen._handle_item_expansion(MagicMock(), IndexItem(group, group.value))
        assert f'Handling tag group: "{group.name}".' in loguru_sink
        schedule.assert_called_once()

    def test_opening_a_tag_logs_it(
        self, main_index_screen: MainIndexScreen, loguru_sink: list[str]
    ) -> None:
        tag = next(iter(barks_reader.ui.main_index_screen.BARKS_TAGGED_TITLES))
        with patch.object(Clock, "schedule_once"):
            main_index_screen._handle_item_expansion(MagicMock(), IndexItem(tag, tag.value))
        assert f'Handling tag: "{tag.name}".' in loguru_sink

    def test_a_tag_no_title_carries_opens_nothing(
        self, main_index_screen: MainIndexScreen, loguru_sink: list[str]
    ) -> None:
        """A tag is indexed whether or not any title carries it, as "My Picks" can be."""
        tag = Tags.PERSONAL_FAVOURITES
        main_index_screen._open_tag_button = MagicMock()

        with (
            patch.object(barks_reader.ui.main_index_screen, "BARKS_TAGGED_TITLES", {}),
            patch.object(Clock, "schedule_once") as schedule,
        ):
            main_index_screen._handle_item_expansion(MagicMock(), IndexItem(tag, tag.value))

        schedule.assert_not_called()
        assert main_index_screen._open_tag_button is None
        assert f"No titles found for tag: {tag.name}" in loguru_sink

    def test_the_sub_items_added_are_counted(
        self, main_index_screen: MainIndexScreen, loguru_sink: list[str]
    ) -> None:
        group = next(iter(barks_reader.ui.main_index_screen.BARKS_TAG_GROUPS))
        main_index_screen._open_tag_item = IndexItem(group, group.value)
        main_index_screen._open_tag_button = MagicMock()
        layout = MagicMock()
        layout.children = [MagicMock()] * 3
        with (
            patch.object(main_index_screen, "_get_sub_items_layout", return_value=layout),
            patch.object(main_index_screen, "_insert_sub_items_layout"),
        ):
            main_index_screen._add_sub_items(0)
        assert f"Index sub-items added under '{group.name}': 3." in loguru_sink

    @staticmethod
    def _opened_sub_item_ids(
        screen: MainIndexScreen, item_id: Tags | TagGroups, members: Sequence[Titles | Tags]
    ) -> list[Titles | Tags]:
        """Open `item_id`, listing `members`, and return its sub-items' ids, top to bottom."""
        screen._open_tag_item = IndexItem(item_id, "")
        screen._open_tag_button = MagicMock(padding=[0, 0, 0, 0])
        module = barks_reader.ui.main_index_screen
        with (
            patch.object(barks_reader.core.main_index, "BARKS_TAGGED_TITLES", {item_id: members}),
            patch.object(
                barks_reader.core.main_index, "get_all_tags_in_tag_group", return_value=set(members)
            ),
            patch.object(screen, "_new_sub_items_layout") as new_layout,
            patch.object(module, "IndexTitleItemButton") as row_cls,
            patch.object(screen, "_on_index_item_press") as pressed,
        ):
            screen._get_sub_items_layout(screen._open_tag_item)
            # Each row built is added in turn, and its press opens the item bound to it.
            added = [c.args[0] for c in new_layout.return_value.add_widget.call_args_list]
            assert added == [row_cls.return_value] * len(members)
            for bound in row_cls.return_value.bind.call_args_list:
                bound.kwargs["on_release"](row_cls.return_value)
        return [c.args[1].id for c in pressed.call_args_list]

    @pytest.mark.parametrize(
        ("item_id", "member", "is_markup"),
        [
            (Tags.AMNESIA_STORIES, Titles.VICTORY_GARDEN_THE, False),
            (TagGroups.AFRICA, Tags.MAGICA_DE_SPELL, True),
        ],
    )
    def test_a_sub_item_row_is_given_its_whole_text_to_fit_and_stops_short_of_the_column(
        self,
        main_index_screen: MainIndexScreen,
        item_id: Tags | TagGroups,
        member: Titles | Tags,
        *,
        is_markup: bool,
    ) -> None:
        """A title's row fits its text itself, pages kept; a tag's markup is Kivy's to cut."""
        screen = main_index_screen
        screen._open_tag_button = MagicMock(padding=[0, 0, 0, 0])
        module = barks_reader.ui.main_index_screen
        with (
            patch.object(barks_reader.core.main_index, "BARKS_TAGGED_TITLES", {item_id: [member]}),
            patch.object(
                barks_reader.core.main_index, "get_all_tags_in_tag_group", return_value={member}
            ),
            patch.object(screen, "_new_sub_items_layout"),
            patch.object(module, "IndexTitleItemButton") as row_cls,
        ):
            screen._get_sub_items_layout(IndexItem(item_id, ""))
        (built,) = row_cls.call_args_list
        assert built.kwargs["markup"] is is_markup
        assert built.kwargs["size_hint"] == (0.90, None)
        assert built.kwargs["full_text"]
        assert "text" not in built.kwargs
        if is_markup:
            assert isinstance(member, Tags)
            assert built.kwargs["full_text"] == barks_reader.core.main_index.tag_heading_markup(
                member
            )

    def test_a_tags_titles_are_listed_in_the_order_barks_submitted_them(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        titles = [Titles.VICTORY_GARDEN_THE, Titles.DONALD_DUCK_FINDS_PIRATE_GOLD]
        listed = self._opened_sub_item_ids(main_index_screen, Tags.AMNESIA_STORIES, titles)
        assert listed == sorted(titles)
        assert listed[0] == Titles.DONALD_DUCK_FINDS_PIRATE_GOLD  # 1942, before 1943

    def test_a_tag_groups_tags_are_listed_by_heading(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        tags = [Tags.SOAPY_SLICK, Tags.P_J_MC_BRINE, Tags.MR_MC_SWINE]
        listed = self._opened_sub_item_ids(main_index_screen, TagGroups.PIG_VILLAINS, tags)
        assert listed == [Tags.P_J_MC_BRINE, Tags.MR_MC_SWINE, Tags.SOAPY_SLICK]

    def test_a_tag_group_with_no_tags_opens_nothing(
        self, main_index_screen: MainIndexScreen, loguru_sink: list[str]
    ) -> None:
        group = TagGroups.AFRICA
        main_index_screen._open_tag_button = MagicMock()

        with (
            patch.object(barks_reader.ui.main_index_screen, "BARKS_TAG_GROUPS", {}),
            patch.object(Clock, "schedule_once") as schedule,
        ):
            main_index_screen._handle_item_expansion(MagicMock(), IndexItem(group, group.value))

        schedule.assert_not_called()
        assert main_index_screen._open_tag_button is None
        assert f"No tags found for tag group: {group.name}" in loguru_sink


def _lay_out_page(screen: MainIndexScreen, *, content_height: int, view_height: int) -> MagicMock:
    """Give `screen` a laid-out page of that height in a view of that height; return the view."""

    def laid_out(height: int) -> MagicMock:
        layout = MagicMock(height=height)
        layout._trigger_layout.is_triggered = False
        return layout

    scroll_view = MagicMock(height=view_height, children=[laid_out(content_height)])
    screen.ids.index_scroll_view = scroll_view
    screen.ids.left_column_layout = laid_out(content_height)
    screen.ids.middle_column_layout = laid_out(content_height)
    screen.ids.right_column_layout = laid_out(content_height)
    return scroll_view


class TestSeeReferences:
    """A "See" cross-reference goes to its target's entry, on its letter page, and opens it."""

    @staticmethod
    def _page_with(screen: MainIndexScreen, entries: dict) -> MagicMock:
        """Return an on_letter_press stand-in that shows a page holding `entries`."""

        def show_page(_letter_button: object) -> None:
            screen._tag_entries.clear()
            screen._tag_entries.update(entries)

        return MagicMock(side_effect=show_page)

    def test_a_cross_reference_shows_its_targets_page_and_opens_it_a_frame_on(
        self, main_index_screen: MainIndexScreen, loguru_sink: list[str]
    ) -> None:
        """Pressed in the frame its page was built, the target was not laid out yet."""
        target_button = MagicMock()
        target_item = IndexItem(Tags.BLACK_PETE, "Black Pete")
        page = self._page_with(main_index_screen, {Tags.BLACK_PETE: (target_button, target_item)})
        letters = {"B": MagicMock(name="B")}
        see = IndexItem(Tags.BLACK_PETE, "Pete", see="Black Pete")
        main_index_screen._grid_version = 7
        with (
            patch.object(main_index_screen, "on_letter_press", page),
            patch.object(main_index_screen, "_alphabet_buttons", letters, create=True),
            patch.object(main_index_screen, "_hand_focus_to") as hand_focus,
            patch.object(main_index_screen, "_on_index_item_press") as press,
            patch.object(main_index_screen, "_open_see_target") as open_target,
            patch.object(Clock, "schedule_once") as schedule,
        ):
            assert main_index_screen._handle_terminal_item(MagicMock(), see) is True
            page.assert_called_once_with(letters["B"])
            hand_focus.assert_called_once_with(target_button)
            open_target.assert_not_called()
            run_last_scheduled(schedule)
        open_target.assert_called_once_with(target_button, target_item, 7)
        press.assert_not_called()
        assert 'Following "Pete" to "Black Pete".' in loguru_sink

    def test_a_digit_heading_is_on_the_0_page(self, main_index_screen: MainIndexScreen) -> None:
        page = self._page_with(main_index_screen, {})
        letters = {"0": MagicMock(name="0")}
        see = IndexItem(Tags.CAR_313, "car 313", see="313")
        with (
            patch.object(main_index_screen, "on_letter_press", page),
            patch.object(main_index_screen, "_alphabet_buttons", letters, create=True),
        ):
            main_index_screen._follow_see_reference(see)
        page.assert_called_once_with(letters["0"])

    def test_a_target_not_on_the_page_is_reported_and_nothing_opens(
        self, main_index_screen: MainIndexScreen, loguru_sink: list[str]
    ) -> None:
        page = self._page_with(main_index_screen, {})
        see = IndexItem(Tags.BLACK_PETE, "Pete", see="Black Pete")
        with (
            patch.object(main_index_screen, "on_letter_press", page),
            patch.object(main_index_screen, "_alphabet_buttons", {"B": MagicMock()}, create=True),
            patch.object(main_index_screen, "_on_index_item_press") as press,
        ):
            main_index_screen._follow_see_reference(see)
        press.assert_not_called()
        assert 'No entry "Black Pete" for the cross-reference "Pete".' in loguru_sink

    @staticmethod
    def _letter_buttons(*letters: str) -> dict[str, MagicMock]:
        buttons = {}
        for letter in letters:
            buttons[letter] = MagicMock(name=letter)
            buttons[letter].text = letter
        return buttons

    def test_a_target_on_another_page_is_found_through_the_real_letter_press(
        self, main_index_screen: MainIndexScreen, row_pinner_stub: MagicMock
    ) -> None:
        """The letter press rebuilds the page's entries; the target is one of the new ones."""
        screen = main_index_screen
        screen._row_pinner = row_pinner_stub
        letters = self._letter_buttons("B", "P")
        screen._selected_letter_button = letters["P"]
        screen._nav_active = False
        screen._tag_entries[Tags.BLACK_PETE] = (
            MagicMock(name="stale"),
            IndexItem(Tags.BLACK_PETE, "?"),
        )

        def populate(letter: str) -> None:
            for item in screen._get_items_for_letter(letter):
                screen._create_index_button(item)

        screen._grid_version = 0
        _lay_out_page(screen, content_height=300, view_height=400)
        with (
            patch.object(screen, "_alphabet_buttons", letters, create=True),
            patch.object(screen, "_populate_index_grid", side_effect=populate),
            patch.object(barks_reader.ui.main_index_screen, "IndexItemButton"),
            patch.object(screen, "_handle_item_expansion") as handle_tag,
            patch.object(Clock, "schedule_once", side_effect=run_at_once),
        ):
            screen._follow_see_reference(IndexItem(Tags.BLACK_PETE, "Pete", see="Black Pete"))

        assert screen._selected_letter_button is letters["B"]
        target_button, target_item = screen._tag_entries[Tags.BLACK_PETE]
        assert target_item == IndexItem(Tags.BLACK_PETE, "Black Pete")
        handle_tag.assert_called_once_with(target_button, target_item)

    def test_a_target_on_the_shown_page_is_opened_in_place(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        """No letter press: it would close every open tag and scroll back to the top."""
        screen = main_index_screen
        _lay_out_page(screen, content_height=300, view_height=400)
        screen._selected_letter_button = self._letter_buttons("G")["G"]
        target_button, target_item = MagicMock(), IndexItem(Tags.GYRO_GEARLOOSE, "Gyro Gearloose")
        screen._tag_entries[Tags.GYRO_GEARLOOSE] = (target_button, target_item)
        with (
            patch.object(screen, "on_letter_press") as letter_press,
            patch.object(screen, "_hand_focus_to") as hand_focus,
            patch.object(screen, "_on_index_item_press") as press,
        ):
            screen._follow_see_reference(
                IndexItem(Tags.GYRO_GEARLOOSE, "Gearloose", see="Gyro Gearloose")
            )
        letter_press.assert_not_called()
        hand_focus.assert_called_once_with(target_button)
        press.assert_called_once_with(target_button, target_item)

    def test_a_target_already_open_stays_open(
        self, main_index_screen: MainIndexScreen, loguru_sink: list[str]
    ) -> None:
        """A press on an open entry closes it: the cross-reference must not."""
        screen = main_index_screen
        _lay_out_page(screen, content_height=300, view_height=400)
        screen._selected_letter_button = self._letter_buttons("G")["G"]
        target_button, target_item = MagicMock(), IndexItem(Tags.GYRO_GEARLOOSE, "Gyro Gearloose")
        screen._tag_entries[Tags.GYRO_GEARLOOSE] = (target_button, target_item)
        screen._open_tag_widgets = [MagicMock(owner_button=target_button)]
        with (
            patch.object(screen, "_hand_focus_to") as hand_focus,
            patch.object(screen, "_on_index_item_press") as press,
        ):
            screen._follow_see_reference(
                IndexItem(Tags.GYRO_GEARLOOSE, "Gearloose", see="Gyro Gearloose")
            )
        hand_focus.assert_called_once_with(target_button)
        press.assert_not_called()
        assert '"Gyro Gearloose" is open already.' in loguru_sink

    @pytest.mark.parametrize("is_open", [False, True])
    def test_a_target_on_the_shown_page_is_brought_into_view_then_marked(
        self, main_index_screen: MainIndexScreen, *, is_open: bool
    ) -> None:
        """Clicked, "Cousin Coot" leads down its own page: out of view, nothing seemed to happen."""
        screen = main_index_screen
        screen._nav_active = False
        screen._selected_letter_button = self._letter_buttons("C")["C"]
        button, item = MagicMock(), IndexItem(Tags.COUSIN_COOT, "Coot, Cousin")
        screen._tag_entries[Tags.COUSIN_COOT] = (button, item)
        screen._open_tag_widgets = [MagicMock(owner_button=button)] if is_open else []
        scroll_view = _lay_out_page(screen, content_height=900, view_height=400)
        steps = MagicMock()
        steps.attach_mock(scroll_view.scroll_to, "scroll_to")
        with patch.object(screen, "_on_index_item_press") as press:
            steps.attach_mock(press, "press")
            screen._follow_see_reference(
                IndexItem(Tags.COUSIN_COOT, "Cousin Coot", see="Coot, Cousin")
            )
        pressed = [] if is_open else [call.press(button, item)]
        assert steps.mock_calls == [call.scroll_to(button, animate=False), *pressed]
        assert button.background_color is screen.index_theme.ITEM_BG_SELECTED

    @pytest.mark.parametrize("opened_by_hand", [False, True])
    def test_a_clicked_target_on_another_page_is_marked_as_it_opens(
        self,
        main_index_screen: MainIndexScreen,
        target: tuple[MagicMock, IndexItem],
        loguru_sink: list[str],
        *,
        opened_by_hand: bool,
    ) -> None:
        screen = main_index_screen
        screen._nav_active = False
        screen._open_tag_widgets = [MagicMock(owner_button=target[0])] if opened_by_hand else []
        _lay_out_page(screen, content_height=300, view_height=400)
        with patch.object(barks_reader.ui.index_screen.IndexScreen, "_on_index_item_press"):
            screen._open_see_target(*target, 3)
        assert target[0].background_color is screen.index_theme.ITEM_BG_SELECTED
        assert 'Index marked "Black Pete" as where the cross-reference led.' in loguru_sink

    def test_a_target_the_focus_ring_shows_is_not_tinted(
        self, main_index_screen: MainIndexScreen, target: tuple[MagicMock, IndexItem]
    ) -> None:
        main_index_screen._nav_active = True
        main_index_screen._mark_see_target(*target)
        assert target[0].background_color is not main_index_screen.index_theme.ITEM_BG_SELECTED

    @pytest.mark.parametrize("by_key", [False, True])
    def test_the_next_press_or_key_clears_the_mark(
        self,
        main_index_screen: MainIndexScreen,
        target: tuple[MagicMock, IndexItem],
        *,
        by_key: bool,
    ) -> None:
        screen = main_index_screen
        screen._nav_active = False
        screen._mark_see_target(*target)
        base = barks_reader.ui.index_screen.IndexScreen
        on_exit = MagicMock()
        with (
            patch.object(base, "enter_nav_focus") as enter,
            patch.object(base, "_on_index_item_press") as press,
        ):
            if by_key:
                screen.enter_nav_focus(on_exit)
                enter.assert_called_once_with(on_exit)
            else:
                screen._on_index_item_press(*target)
                press.assert_called_once_with(*target)
        assert target[0].background_color is screen.index_theme.ITEM_BG
        assert screen._see_target is None

    def test_clearing_the_mark_leaves_the_focus_fill_alone(
        self, main_index_screen: MainIndexScreen, target: tuple[MagicMock, IndexItem]
    ) -> None:
        screen = main_index_screen
        screen._nav_active = True
        screen._mark_see_target(*target)
        target[0].background_color = screen.index_theme.ITEM_BG_FOCUS
        screen._nav_filled_item_btn = target[0]
        screen._clear_see_target_mark()
        assert target[0].background_color is screen.index_theme.ITEM_BG_FOCUS
        assert screen._see_target is None

    @pytest.mark.parametrize(("is_target", "focused_row"), [(True, 1), (False, 2)])
    def test_the_focus_stays_on_a_target_opened_and_goes_into_any_other_entry(
        self,
        main_index_screen: MainIndexScreen,
        target: tuple[MagicMock, IndexItem],
        *,
        is_target: bool,
        focused_row: int,
    ) -> None:
        """Three rows, and the one pressed, the second, has just opened onto two more."""
        screen = main_index_screen
        screen._nav_active = True
        screen._nav_panel = barks_reader.ui.index_screen._IndexNavPanel.ITEMS
        screen._nav_focused_col, screen._nav_focused_item_idx = 0, 1
        screen._see_target = target[0] if is_target else None
        rows = [MagicMock(), target[0], MagicMock(), MagicMock(), MagicMock()]
        with (
            patch.object(screen, "_get_col_buttons", return_value=rows),
            patch.object(screen, "_clear_all_item_focus"),
            patch.object(screen, "_draw_item_focus") as draw,
        ):
            screen._resync_item_focus(target[0], 3)
        assert screen._nav_focused_item_idx == focused_row
        draw.assert_called_once_with(scroll=False)

    def test_another_page_forgets_the_mark(
        self, main_index_screen: MainIndexScreen, target: tuple[MagicMock, IndexItem]
    ) -> None:
        main_index_screen._nav_active = False
        main_index_screen._mark_see_target(*target)
        with patch.object(main_index_screen, "_populate_index_grid"):
            main_index_screen._populate_index_for_letter("C")
        assert main_index_screen._see_target is None

    @pytest.fixture
    def target(self, main_index_screen: MainIndexScreen) -> tuple[MagicMock, IndexItem]:
        """Return a target entry on the page shown, with the grid at version 3."""
        main_index_screen._grid_version = 3
        return MagicMock(name="target"), IndexItem(Tags.BLACK_PETE, "Black Pete")

    def test_a_target_on_a_page_taller_than_the_view_is_brought_into_view_then_pressed(
        self, main_index_screen: MainIndexScreen, target: tuple[MagicMock, IndexItem]
    ) -> None:
        """At once, and placed before the press: the pin holds the row where it finds it."""
        screen = main_index_screen
        scroll_view = _lay_out_page(screen, content_height=900, view_height=400)
        steps = MagicMock()
        steps.attach_mock(scroll_view.scroll_to, "scroll_to")
        steps.attach_mock(scroll_view.update_from_scroll, "update_from_scroll")
        with patch.object(screen, "_on_index_item_press") as press:
            steps.attach_mock(press, "press")
            screen._open_see_target(*target, 3)
        assert steps.mock_calls == [
            call.scroll_to(target[0], animate=False),
            call.update_from_scroll(),
            call.press(*target),
        ]

    def test_a_target_on_a_page_that_fits_the_view_is_pressed_where_it_is(
        self, main_index_screen: MainIndexScreen, target: tuple[MagicMock, IndexItem]
    ) -> None:
        screen = main_index_screen
        scroll_view = _lay_out_page(screen, content_height=400, view_height=400)
        with patch.object(screen, "_on_index_item_press") as press:
            screen._open_see_target(*target, 3)
        scroll_view.scroll_to.assert_not_called()
        press.assert_called_once_with(*target)

    def test_a_target_is_not_opened_once_another_page_is_shown(
        self, main_index_screen: MainIndexScreen, target: tuple[MagicMock, IndexItem]
    ) -> None:
        screen = main_index_screen
        scroll_view = _lay_out_page(screen, content_height=900, view_height=400)
        with patch.object(screen, "_on_index_item_press") as press:
            screen._open_see_target(*target, 2)
        press.assert_not_called()
        scroll_view.scroll_to.assert_not_called()

    def test_a_target_taken_off_its_page_is_not_opened(
        self, main_index_screen: MainIndexScreen, target: tuple[MagicMock, IndexItem]
    ) -> None:
        screen = main_index_screen
        _lay_out_page(screen, content_height=900, view_height=400)
        target[0].parent = None
        with patch.object(screen, "_on_index_item_press") as press:
            screen._open_see_target(*target, 3)
        press.assert_not_called()

    @pytest.mark.parametrize("pending", ["content", "column"])
    def test_a_target_waits_for_its_page_s_layout(
        self,
        main_index_screen: MainIndexScreen,
        target: tuple[MagicMock, IndexItem],
        pending: str,
    ) -> None:
        """The rows' places, and the page's height, are the layout's to give."""
        screen = main_index_screen
        scroll_view = _lay_out_page(screen, content_height=900, view_height=400)
        layout = scroll_view.children[0] if pending == "content" else screen._get_col_layouts()[1]
        layout._trigger_layout.is_triggered = True
        with (
            patch.object(screen, "_on_index_item_press") as press,
            patch.object(Clock, "schedule_once") as schedule,
        ):
            screen._open_see_target(*target, 3)
            press.assert_not_called()
            scroll_view.scroll_to.assert_not_called()

            layout._trigger_layout.is_triggered = False
            run_last_scheduled(schedule)
        scroll_view.scroll_to.assert_called_once_with(target[0], animate=False)
        press.assert_called_once_with(*target)

    def test_a_target_opened_by_hand_meanwhile_is_not_pressed_shut(
        self,
        main_index_screen: MainIndexScreen,
        target: tuple[MagicMock, IndexItem],
        loguru_sink: list[str],
    ) -> None:
        """A tap on the target in the frames before this ran opened it: a press closes it."""
        screen = main_index_screen
        scroll_view = _lay_out_page(screen, content_height=900, view_height=400)
        with (
            patch.object(screen, "_open_tag_widgets", [MagicMock(owner_button=target[0])]),
            patch.object(screen, "_on_index_item_press") as press,
        ):
            screen._open_see_target(*target, 3)
        press.assert_not_called()
        scroll_view.scroll_to.assert_not_called()
        assert '"Black Pete" is open already.' in loguru_sink

    def test_a_target_does_not_wait_for_ever_for_a_layout(
        self, main_index_screen: MainIndexScreen, target: tuple[MagicMock, IndexItem]
    ) -> None:
        """A layout that stays asked for had the target tried again every frame, no end."""
        screen = main_index_screen
        scroll_view = _lay_out_page(screen, content_height=900, view_height=400)
        scroll_view.children[0]._trigger_layout.is_triggered = True
        with (
            patch.object(screen, "_on_index_item_press") as press,
            patch.object(Clock, "schedule_once") as schedule,
        ):
            screen._open_see_target(*target, 3)
            frames = 0
            while not press.called:
                frames += 1
                assert frames <= 1000, "still waiting for the layout"  # noqa: PLR2004
                run_last_scheduled(schedule)
        assert frames == barks_reader.ui.main_index_screen._SEE_TARGET_LAYOUT_FRAMES
        press.assert_called_once_with(*target)

    def test_every_tag_row_on_a_page_is_remembered_but_no_cross_reference(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        tag_item = IndexItem(Tags.BLACK_PETE, "Black Pete")
        see_item = IndexItem(Tags.BLACK_PETE, "Pete", see="Black Pete")
        with patch.object(barks_reader.ui.main_index_screen, "IndexItemButton"):
            tag_button = main_index_screen._create_index_button(tag_item)
            main_index_screen._create_index_button(see_item)
        assert main_index_screen._tag_entries == {Tags.BLACK_PETE: (tag_button, tag_item)}


class TestSubItemsUnderTheirRow:
    def test_an_opened_tags_sub_items_go_in_directly_under_its_row(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        column = BoxLayout(orientation="vertical")
        above, tag_row, below = Button(text="A"), Button(text="Tag"), Button(text="Z")
        for row in (above, tag_row, below):
            column.add_widget(row)
        main_index_screen._open_tag_button = tag_row
        sub_items = BoxLayout()

        main_index_screen._insert_sub_items_layout(sub_items)

        # A layout's children run last-added first: the rows read top to bottom reversed.
        assert list(reversed(column.children)) == [above, tag_row, sub_items, below]
        assert sub_items.owner_button is tag_row
        assert main_index_screen._open_tag_widgets == [sub_items]


class TestSmallPaths:
    def test_a_title_row_has_nothing_under_it_to_open(
        self, main_index_screen: MainIndexScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(Clock, "schedule_once") as schedule:
            main_index_screen._handle_item_expansion(
                MagicMock(), IndexItem(Titles.GIFT_LION, "Gift Lion")
            )

        schedule.assert_not_called()
        assert not any(line.startswith("Handling tag") for line in loguru_sink)

    def test_a_new_letter_forgets_the_last_letters_background_titles(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        main_index_screen._cached_all_titles_for_letter = [MagicMock()]
        main_index_screen._cached_hierarchies = {Titles.GIFT_LION: MagicMock()}

        main_index_screen._reset_background_image_caches()

        assert main_index_screen._cached_all_titles_for_letter == []
        assert main_index_screen._cached_hierarchies == {}

    def test_a_backgrounds_caption_is_the_title_with_what_it_is_listed_under(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        hierarchy = MagicMock()
        hierarchy.get_title_with_hierarchy.return_value = "Africa / Gift Lion"
        main_index_screen._cached_hierarchies = {Titles.GIFT_LION: hierarchy}

        assert main_index_screen._get_background_title_str(Titles.GIFT_LION) == "Africa / Gift Lion"

    def test_the_menu_has_the_letters_the_index_files_under_and_no_apostrophe(
        self, main_index_screen: MainIndexScreen
    ) -> None:
        """Nothing is filed under an apostrophe: its page could only ever be empty."""
        assert main_index_screen._get_alphabet_letters() == "0ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        assert main_index_screen._letter_order == "0ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    def test_a_letter_with_no_entries_says_so_in_its_one_row(
        self, main_index_screen: MainIndexScreen, mock_font_manager: MagicMock
    ) -> None:
        mock_font_manager.main_index_item_font_name = "Roboto"
        mock_font_manager.main_index_item_font_size = 14
        main_index_screen.index_theme.MENU_TEXT = (1, 1, 1, 1)

        button = main_index_screen._get_no_items_button("X")

        assert button.text == "*** No index items for 'X' ***"
        assert isinstance(button, barks_reader.ui.index_screen.IndexNoItemsButton)
