from __future__ import annotations

import random
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Self, cast

from barks_fantagraphics.barks_tags import BARKS_ROLE_ALIASES, BARKS_ROLE_NAMES, TagGroups, Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM, Titles
from barks_fantagraphics.comic_search import ComicSearch, SearchMode
from barks_fantagraphics.search_filters import SearchFilter, apply_filter
from barks_fantagraphics.search_query import has_query_syntax, replace_word
from barks_fantagraphics.tag_query import has_tag_syntax
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.properties import (  # ty: ignore[import-not-found]
    BooleanProperty,
    ObjectProperty,
    StringProperty,
)
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.all_search import AllSearch, HandOff
from barks_reader.core.image_selector import ImageInfo, caption_title
from barks_reader.core.keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_LEFT,
    KEY_NUMPAD_ENTER,
    KEY_RIGHT,
    KEY_TAB,
    KEY_UP,
    is_escape_key,
)
from barks_reader.core.main_layout import MainLayoutMode
from barks_reader.core.nav_focus import log_nav_focus
from barks_reader.core.reader_consts_and_types import CHRONO_YEAR_RANGES
from barks_reader.core.reader_formatter import get_display_title_str
from barks_reader.core.reader_palette import theme
from barks_reader.core.reader_settings import BARKS_READER_SECTION, SHOW_FUN_VIEW_TITLE_INFO
from barks_reader.core.reader_utils import get_concat_page_nums_str, get_tagged_pages
from barks_reader.core.search_chip_row import (
    CHIP_BORDER_NONE,
    ChipRow,
    RowKey,
    chip_bg_active,
    chip_bg_normal,
    chip_border_focused,
)
from barks_reader.core.search_focus import (
    FocusArea,
    ListPart,
    RowPart,
    SearchFocus,
    SearchScreenMode,
)
from barks_reader.core.search_state import (
    ALL_SPEAKERS,
    ALL_YEARS,
    BASKET_MODE_VALUE,
    EVERYWHERE,
    ONLY_IN_TAGS,
    VOLUMES_KEY,
    YEARS_KEY,
    EraChoice,
    TagBasket,
    TagScope,
    WordBasket,
    listed_title,
    search_lifting_speaker,
)
from barks_reader.core.settings_notifier import settings_notifier
from barks_reader.core.speech_hits import (
    MAX_WORD_SEARCH_TITLE_AND_PAGES_LEN,
    SpeechHitRow,
    comic_pages,
    speech_hit_rows,
)
from barks_reader.core.story_notes import story_note

from .index_screen import (
    TitleShowSpeechButton,
    create_speech_bubble_popup,
    show_speech_bubbles_popup,
)
from .reader_keyboard_nav import (
    clear_focus_in_list,
    update_focus_in_list,
)
from .search_all_panel import AllSearchPanel
from .search_said_by import SaidByFilter
from .search_widgets import (
    CLEAR_BUTTON_COLOR,
    RESULT_ROW_HEIGHT_DP,
    _chip_bg_member,
    _chip_stack,
    _chips_of,
    _make_basket_chip,
    _make_era_chip,
    _NoticeLabel,
    _plus_text,
    _PlusButton,
    _query_row_text,
    _QueryRowButton,
    _row_holding,
    _row_stripe,
    _ScopeChipButton,
    _SearchResultButton,
    _show_from_the_top,
    _SuggestionButton,
    _TagChipButton,
    _TagQueryChip,
    _TagRow,
    _WordRow,
    story_row,
)
from .touch_keyboard import TouchAwareTextInput  # noqa: F401  # used in .kv

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from barks_fantagraphics.search_evaluate import Suggestion, WordQueryResult
    from barks_fantagraphics.whoosh_search_engine import TitleInfo
    from kivy.input import MotionEvent
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.textinput import TextInput
    from kivy.uix.widget import Widget

    from barks_reader.core.reader_settings import ReaderSettings
    from barks_reader.core.wiki_search import WikiSearch

    from .font_manager import FontManager
    from .index_screen import BubbleTitleShown

SEARCH_SCREEN_KV_FILE = Path(__file__).with_suffix(".kv")

SEARCH_IMAGE_CHANGE_SECONDS = 10

_SEARCH_NAV_FOCUS_GROUP = "search_nav_focus"


class SearchScreen(FloatLayout):
    """Bottom view screen for search. Mode is set externally via set_mode()."""

    # A chip pressed by the keys places the focus itself; pressed otherwise (the mouse),
    # the focus follows the press once the list has been rebuilt. A class default: a
    # screen built bare, without __init__, presses chips too.
    _pressing_chip_by_key: bool = False
    # A story's or a wiki page's row likewise: pressed by the keys, they go on to the title
    # view with it, or come back to it from the wiki.
    _pressing_row_by_key: bool = False
    # The scope row's stories everywhere, with the search they were found for: the row
    # is shown again on every listing, and need not search again for an unchanged one.
    _scope_found: tuple[tuple[str, str, str, SearchFilter | None], dict[str, TitleInfo]] | None = (
        None
    )
    # True while a picked suggestion puts its query in the box: the query runs next,
    # so the box's text does not pick its lone match on the way (`_on_suggestion_picked`).
    _query_follows: bool = False
    # Where an All row sent the user, until the tree has shown that search (`set_mode`).
    _pending_hand_off: HandOff | None = None
    # True from the bar's Search until the tree has shown the search it opens on, which
    # is then cleared (`clear_the_next_search_shown`).
    _clear_next_shown: bool = False

    is_visible = BooleanProperty(defaultvalue=False)
    image_texture = ObjectProperty(allownone=True)
    # The book's layout: on the two-page spread the title search stacks its box over
    # its results on the page; the tag and word searches keep their columns.
    layout_mode = StringProperty(MainLayoutMode.SINGLE.value)
    current_title_str = StringProperty()
    show_current_title = BooleanProperty(defaultvalue=True)
    on_goto_title: Callable[[str, Sequence[Tags]], bool] | None = ObjectProperty(
        None, allownone=True
    )
    # The story, the page to open at, and every page its row lists, to step through.
    # Returns whether the title view now shows the story.
    on_goto_title_with_page: Callable[[ImageInfo, str, Sequence[str]], bool] | None = (
        ObjectProperty(None, allownone=True)
    )
    # Called once a pressed bubble's story is on the title view: its comic is opened.
    on_bubble_title_shown: BubbleTitleShown | None = ObjectProperty(None, allownone=True)
    # Called when a row pressed by mouse or touch leaves the search, for its story once that
    # is on the title view, or for the wiki: the keys, in the search box since it was typed
    # in, are given up.
    on_clicked_away: Callable[[], None] | None = ObjectProperty(None, allownone=True)

    # Per-mode widget ID mapping: mode -> (input, clear_button, scroll_view, results_layout)
    _MODE_WIDGETS: ClassVar[dict[SearchScreenMode, tuple[str, str, str, str]]] = {
        SearchScreenMode.ALL: (
            "all_search_input",
            "all_clear_button",
            "all_results_scroll",
            "all_results_layout",
        ),
        SearchScreenMode.TITLE: (
            "title_search_input",
            "title_clear_button",
            "title_results_scroll",
            "title_results_layout",
        ),
        SearchScreenMode.TAG: (
            "tag_search_input",
            "tag_clear_button",
            "tag_results_scroll",
            "tag_title_results_layout",
        ),
        SearchScreenMode.WORD: (
            "word_search_input",
            "word_clear_button",
            "word_results_scroll",
            "word_results_layout",
        ),
    }

    # Each mode's content: its box and its lists, of which one mode's is shown.
    _MODE_CONTENT: ClassVar[dict[SearchScreenMode, str]] = {
        SearchScreenMode.ALL: "all_search_content",
        SearchScreenMode.TITLE: "title_search_content",
        SearchScreenMode.TAG: "tag_search_content",
        SearchScreenMode.WORD: "word_search_content",
    }

    def __init__(
        self,
        reader_settings: ReaderSettings,
        font_manager: FontManager,
        wiki_search: WikiSearch | None = None,
        **kwargs: object,
    ) -> None:
        # Where the keyboard is. Made first: building the kv layout reads it.
        self._focus = SearchFocus()
        super().__init__(**kwargs)
        self._reader_settings = reader_settings
        self._font_manager = font_manager
        self._search = ComicSearch(reader_settings.sys_file_paths.get_barks_reader_indexes_dir())

        self._current_image_info: ImageInfo | None = None
        self.on_goto_background_title_func: Callable[[ImageInfo], object] | None = None
        self.on_search_results_title_changed: Callable[[Titles], None] | None = None
        # Shows another search's node in the tree, for an All row that sends the user
        # on (MainScreen wires it to the tree view manager).
        self.on_hand_off: Callable[[SearchScreenMode], None] | None = None
        # Opens the Wiki Reader at a page, or searching a text, for an All wiki row.
        self.on_open_wiki: Callable[[Path | None, str | None], None] | None = None
        # The stories each mode lists now, and those the background rotates through: the
        # ones of the mode on screen.
        self._listed_titles: dict[SearchScreenMode, list[Titles]] = {}
        self._search_result_titles: list[Titles] = []
        self._image_change_event = None
        self.show_current_title = self._reader_settings.show_fun_view_title_info

        settings_notifier.register_callback(
            BARKS_READER_SECTION, SHOW_FUN_VIEW_TITLE_INFO, self._on_change_show_current_title
        )

        self._active_mode = SearchScreenMode.TITLE

        self._nav_on_exit_request: Callable[[], None] | None = None
        # Set by MainScreenNavigation; lets Enter in a search input pull the app's
        # keyboard focus to this screen when nav isn't active (mouse-click flow).
        self.on_request_nav_focus: Callable[[], None] | None = None

        # The All search's list.
        self._all_panel = self._make_all_panel(self.ids.all_results_layout, wiki_search)

        # Tag search state
        self._current_tag = None
        self._selected_tag: str = ""
        self._selected_member: str = ""
        self._tag_chip_strings: list[str] = []
        self._tag_chip_counts: dict[str, int] = {}
        # The listed chips that are groups, which open to their members and close.
        self._tag_chip_groups: set[str] = set()
        # The subgroup open among the open group's members (the data nests no deeper).
        self._open_subgroup: TagGroups | None = None
        self._tag_titles: list[str] = []

        # Word search state
        self._word_search_results: list[SpeechHitRow] = []
        # Read the index's word list now, not on the first keystroke (an empty
        # query matches nothing, but builds the cached list it matches against).
        self._search.get_words_matching("")
        self._selected_word: str = ""
        # The typed query the word results are for, and what it found; "" and None
        # while the results are a picked word's (or there are none).
        self._word_query: str = ""
        self._word_query_result: WordQueryResult | None = None
        # The box's text while it is a query to run (Return runs it), else "".
        self._box_query: str = ""
        # The speaker the word results are narrowed to, its chip and its list.
        self._said_by = self._make_said_by(self.ids.speaker_chips_layout)
        self._init_picks_and_filters()

        # The last result pressed (a row, or a part of a word row), for restoring the
        # focus after Go Back. Its widget, not its index: a list built since, or another
        # mode's list, holds new rows, so an index would land on some other story.
        self._last_activated_result: Widget | None = None
        self._last_activated_word_sub_focus = RowPart.TITLE

        # Persistent highlight of each mode's last-opened result row (mouse or keyboard):
        # one a mode, as each mode keeps its list while another is on screen.
        self._selected_result_buttons: dict[SearchScreenMode, _SearchResultButton] = {}

        self._speech_bubble_popup, self._popup_nav = create_speech_bubble_popup(
            self._font_manager.speech_bubble_popup_title_font_name,
        )
        # The pages of the story whose bubbles the popup shows: a bubble pressed offers
        # them all, as the story's row does, not the one page pressed.
        self._bubble_title_pages: tuple[str, ...] = ()

    def _init_picks_and_filters(self) -> None:
        """Set up what the searches hold between keystrokes, and the chip rows that show it."""
        # The words picked with their + to search together, and the row showing them.
        self._word_basket = WordBasket()
        self._basket_row = ChipRow(
            self.ids.word_basket_layout,
            _make_basket_chip,
            self._on_basket_chip_picked,
            selected=BASKET_MODE_VALUE,
        )
        # Whether the results are the basket's, which typing in the box leaves in place.
        self._basket_results: bool = False
        # The tags picked with their + (or typed), and the row showing them, under the box.
        self._tag_basket = TagBasket()
        self._tag_basket_row = ChipRow(
            self.ids.tag_basket_layout,
            _make_basket_chip,
            self._on_tag_basket_chip_picked,
            selected=BASKET_MODE_VALUE,
        )
        self._tag_basket_results: bool = False
        # The tag box's text while it combines tags (Return combines them), else "".
        self._tag_box_query: str = ""
        # The tag whose stories are listed alone, if any: what a new era lists again.
        self._listed_tag: str = ""
        # The era both searches list stories from, and its row in each results panel.
        self._era = EraChoice(tuple(CHRONO_YEAR_RANGES))
        self._era_rows = {
            mode: ChipRow(self.ids[layout_id], _make_era_chip, self._on_era_selected)
            for mode, layout_id in (
                (SearchScreenMode.TAG, "tag_era_layout"),
                (SearchScreenMode.WORD, "word_era_layout"),
            )
        }
        for row in self._era_rows.values():
            row.set_options(self._era.options())
        # The word search's tag scope: everywhere, or only the stories of the tags the tag
        # search has selected. Offered only while it would narrow the word results (or
        # is in force), each choice with its stories; refreshed on entering Word.
        self._scope_row = ChipRow(
            self.ids.word_scope_layout, self._make_scope_chip, self._on_scope_selected
        )
        self._scope = TagScope()
        self._scope_counts: dict[str, int] = {}

    def _make_all_panel(self, layout: BoxLayout, wiki_search: WikiSearch | None) -> AllSearchPanel:
        """Return the All list over `layout`, its rows doing what this screen's rows do."""
        return AllSearchPanel(
            layout,
            AllSearch(self._search, wiki_search),
            on_title=self._on_result_goto_title,
            on_wiki=self._open_wiki,
            on_hand_off=self._hand_off,
            on_row_released=self._mark_result_selected,
            on_listed=self._on_all_listed,
        )

    def _make_said_by(self, layout: Widget) -> SaidByFilter:
        """Return the speaker filter over `layout`, reading this screen's word search."""
        return SaidByFilter(
            layout,
            self._focus,
            indexed_speakers=self._search.get_speakers,
            searched=self._searched_for_said_by,
            find_stories=self._find_word_stories,
            on_picked=self._rerun_word_results,
        )

    def on_is_visible(self, _instance: Self, value: bool) -> None:
        """Stop the background rotating and close the speaker list once hidden.

        Shown again, the background goes on through the stories still listed, from
        the image it has.
        """
        if not value:
            self._cancel_image_change_event()
            self._said_by.close_list()  # the speaker list does not outlive the screen
        else:
            self._rotate_background(show_one_now=False)

    def on_touch_down(self, touch: MotionEvent) -> bool:
        """Take no press while hidden; else as a FloatLayout does."""
        # Hidden, the screen is sized (0, 0) but its fixed-height chip rows are not: at
        # zero width each chip wraps to its own row, and the column lies over whatever
        # screen is showing (an era chip took the Main Index's presses).
        if not self.is_visible:
            return False
        return bool(super().on_touch_down(touch))

    def set_mode(self, mode: str) -> None:
        """Switch to the given search mode: 'All', 'Title', 'Tag', or 'Word'.

        Raises:
            ValueError: `mode` is none of the four.

        """
        self._active_mode = SearchScreenMode(mode)

        for content_mode, content_id in self._MODE_CONTENT.items():
            self.ids[content_id].shown = self._active_mode == content_mode

        logger.debug(log_markers.SEARCH_MODE_SET.format(mode=self._active_mode))
        self._rotate_background()  # through this mode's stories, not the last one's
        if self._active_mode == SearchScreenMode.WORD:
            self._refresh_tag_scope()
        elif self._active_mode == SearchScreenMode.ALL:
            self._all_panel.warm_wiki()  # its first show: the wiki is ready by the typing
        if self._clear_next_shown:
            self._clear_next_shown = False
            # The keys are the bar's to hand over, on the next frame: taken here, they
            # reached the box before the remote's focus did, and an Escape between was lost.
            self._clears[self._active_mode](take_keys=False)
        hand_off = self._pending_hand_off
        if hand_off is not None and hand_off.mode == self._active_mode:
            self._pending_hand_off = None
            self._show_handed_off(hand_off)

    def clear_the_next_search_shown(self) -> None:
        """Clear the search the tree shows next, as its Clear button does (the bar's Search).

        The bar's Search is for a new search, so the one it opens on starts empty: its
        box, and for the tag and word searches the picks, filters and era too, which
        would otherwise narrow the new search unseen. Search in the tree and Go Back
        show a search as it was left. The tree picks which search opens, and shows it
        after this returns, so it is cleared when shown (`set_mode`).
        """
        self._clear_next_shown = True

    @property
    def _clears(self) -> dict[SearchScreenMode, Callable[..., None]]:
        return {
            SearchScreenMode.ALL: self.on_all_clear,
            SearchScreenMode.TITLE: self.on_title_clear,
            SearchScreenMode.TAG: self.on_tag_clear,
            SearchScreenMode.WORD: self.on_word_clear,
        }

    # --- Shared Helpers ---

    def _mark_result_selected(self, button: _SearchResultButton) -> None:
        """Mark `button` as the last-opened result, clearing any prior highlight.

        Bound into the row's on_release, so it fires for both mouse clicks and keyboard
        activation and the highlight survives navigating away and back.
        """
        last = self._selected_result_buttons.get(self._active_mode)
        if last is not None and last is not button:
            last.selected = False
        button.selected = True
        self._selected_result_buttons[self._active_mode] = button
        # Also drive the keyboard restore target, so a later keyboard Go Back lands its
        # focus ring on the same row the mouse opened.
        self._last_activated_result = button
        self._last_activated_word_sub_focus = RowPart.TITLE

    def _populate_title_results(
        self,
        layout: BoxLayout,
        title_strings: list[str],
        on_select: Callable[[str], None],
        pages_of: Callable[[str], str] | None = None,
        *,
        mode: SearchScreenMode,
        note_of: Callable[[str], str] | None = None,
    ) -> None:
        """Fill `layout` with a row per listed story.

        Args:
            layout: The results list.
            title_strings: The stories listed, as displayed.
            on_select: Called with a row's title when the row is pressed.
            pages_of: Returns the pages a row's story lists ("3-4,7"), or "" for none:
                a tag's pages in it, shown after the story's issue and year.
            mode: The search mode the list is of; its last-opened row goes with the
                old rows, and no other mode's does.
            note_of: Returns what a row says last, in brackets: "as Foxy Pete" where a
                listed tag's character plays a role in the story, "heard only" where
                it is only heard in it, or "".

        """
        layout.clear_widgets()
        self._selected_result_buttons.pop(mode, None)
        for i, title_str in enumerate(title_strings):
            pages = "" if pages_of is None else pages_of(title_str)
            btn = story_row(title_str, i, pages, "" if note_of is None else note_of(title_str))
            btn.bind(
                on_release=lambda b, t=title_str: self._on_result_row_released(b, t, on_select)
            )
            layout.add_widget(btn)
        _show_from_the_top(layout)

    def _on_result_row_released(
        self, button: _SearchResultButton, title_str: str, on_select: Callable[[str], None]
    ) -> None:
        self._mark_result_selected(button)
        on_select(title_str)

    def _on_result_goto_title(self, title_str: str, tags: Sequence[Tags] = ()) -> None:
        logger.info(log_markers.SEARCH_SELECTED_TITLE.format(title=title_str))
        if self.on_goto_title:
            self._story_row_opened(shown=self.on_goto_title(title_str, tags))

    def _story_row_opened(self, *, shown: bool) -> None:
        """Give up the keys when a click, not Enter, has put a row's story on the title view."""
        if shown:
            self._give_up_the_keys_if_clicked()

    def _give_up_the_keys_if_clicked(self) -> None:
        if not self._pressing_row_by_key and self.on_clicked_away:
            self.on_clicked_away()

    def _on_tag_result_goto_title(self, title_str: str) -> None:
        self._on_result_goto_title(title_str, self._listed_tags())

    def _listed_tags_pages_of(self) -> Callable[[str], str]:
        """Return a row's listed-tag pages, "3-4,7", as the Main Index rows show them.

        The tags are resolved here, once for the list, not again for every row.
        """
        tags = self._listed_tags()

        def pages_text(title_str: str) -> str:
            title = listed_title(title_str)
            if title is None:
                return ""
            pages = get_tagged_pages(tags, title)
            return get_concat_page_nums_str(pages) if pages else ""

        return pages_text

    def _listed_tags_note_of(self) -> Callable[[str], str]:
        """Return a row's note on the listed tags' characters: a role, or heard only."""
        tags = self._listed_tags()

        def note_text(title_str: str) -> str:
            title = listed_title(title_str)
            return "" if title is None else story_note(tags, title)

        return note_text

    def _listed_tags(self) -> list[Tags]:
        """Return the tags the listed stories were found by: the one listed, or those picked.

        Only tags, not groups, and of the picked ones only those included: a tagged
        page is a tag's.
        """
        if self._tag_basket_results:
            names = self._tag_basket.selection().included
        else:
            names = (self._listed_tag,) if self._listed_tag else ()
        items = [self._search.resolve_tag(name.lower())[0] for name in names]
        return [item for item in items if isinstance(item, Tags)]

    # --- Title Search ---

    def on_title_search_text(self, text: str) -> None:
        """List the titles matching the box's `text`; none for a letter or less."""
        results_layout: BoxLayout = self.ids.title_results_layout
        results_layout.clear_widgets()

        if len(text) <= 1:
            # Nothing listed: no story to rotate.
            self._update_background_from_results(SearchScreenMode.TITLE, [])
            return

        title_enums, title_strings = self._get_titles_matching(text)
        self._populate_title_results(
            results_layout, title_strings, self._on_result_goto_title, mode=SearchScreenMode.TITLE
        )
        self._update_background_from_results(SearchScreenMode.TITLE, title_enums)
        logger.debug(log_markers.SEARCH_TITLE_RESULTS.format(count=len(title_strings), text=text))

    def _get_titles_matching(self, value: str) -> tuple[list[Titles], list[str]]:
        result = self._search.search(value, SearchMode.TITLE)
        return result.titles, result.title_strings

    def on_title_clear(self, *, take_keys: bool = True) -> None:
        """Empty the title box, and give it the keyboard.

        Args:
            take_keys: Whether the box takes the keyboard too: not when the bar's Search
                clears it, which hands the keys over itself.

        """
        logger.debug(log_markers.SEARCH_CLEARED.format(mode="title"))
        self._cancel_image_change_event()
        self.ids.title_search_input.text = ""
        if take_keys:
            self.ids.title_search_input.focus = True

    # --- All Search ---

    def on_all_search_text(self, text: str) -> None:
        """List what each search finds for the All box's `text` (kv callback)."""
        self._all_panel.show(text)

    def _on_all_listed(self, titles: list[Titles]) -> None:
        """Note the All list's new stories: its old rows, the one marked opened too, are gone."""
        self._selected_result_buttons.pop(SearchScreenMode.ALL, None)
        self._update_background_from_results(SearchScreenMode.ALL, titles)

    def _open_wiki(self, page: Path | None, text: str | None) -> None:
        """Open the Wiki Reader for an All wiki row: at its page, or searching the text.

        For a clicked row the keys are given up first: the wiki's close puts them back where
        they were at its opening, and drew a ring on the row.
        """
        if self.on_open_wiki is not None:
            self._give_up_the_keys_if_clicked()
            self.on_open_wiki(page, text)

    def _hand_off(self, hand_off: HandOff) -> None:
        """Send the user on to the search an All row is for: the tree first, then the box.

        The tree shows that search's node (a jump, so Go Back returns to All as it is),
        and showing it sets the mode, which fills the box (`_show_handed_off`): filled
        before, the box would be another mode's while All was still on show.

        The ring on the row pressed is cleared first, while All is still the mode:
        every later clear walks the rows of the search then on show, so it stayed
        drawn on All's hidden row, to be seen when All was next shown by the tree.
        """
        self._clear_result_focus()
        self._pending_hand_off = hand_off
        if self.on_hand_off is not None:
            self.on_hand_off(hand_off.mode)

    def _show_handed_off(self, hand_off: HandOff) -> None:
        """Put an All row's text in this search's box, then pick it, run it, or leave it there.

        A tag or word picked lists its stories, and the keys go to the first; a query
        run goes on as Return in the box would; a "more" row's text is left in the box,
        listing everything, with the keys there to type on.
        """
        box = self._active_input()
        # The box's text is listed as typed, but a query to run must not pick a lone
        # word on the way (as a picked suggestion's query does not).
        self._query_follows = hand_off.run
        try:
            if box.text == hand_off.text:
                # The same text sets off no change: list it again, as typed, all the same.
                # `ids` holds a weak proxy, which a property will not dispatch on.
                box.property("text").dispatch(box.__self__)
            else:
                box.text = hand_off.text
        finally:
            self._query_follows = False
        if hand_off.run:
            self._run_word_query(hand_off.text)
            self._focus_after_query()
        elif hand_off.pick:
            self._pick_handed_off(hand_off.text)
        else:
            self._ensure_nav_active()
            self._nav_to_input()
        logger.info(
            log_markers.ALL_SEARCH_HANDED_OFF.format(text=hand_off.text, mode=hand_off.mode)
        )

    def _pick_handed_off(self, text: str) -> None:
        """Pick an All row's tag or word, unless typing it picked it, then go to its stories."""
        if self._active_mode == SearchScreenMode.TAG:
            if self._selected_tag != text or self._selected_member:
                self._on_tag_result_selected(text)
        elif self._selected_word != text or self._word_query:
            self._on_word_chip_selected(text)
        self._ensure_nav_active()
        self._blur_all_inputs()
        if self._get_active_result_rows():
            self._nav_to_results(once_settled=True)
        else:
            self._nav_back_to_chips()

    def on_all_clear(self, *, take_keys: bool = True) -> None:
        """Empty the All box, and give it the keyboard.

        Args:
            take_keys: Whether the box takes the keyboard too: not when the bar's Search
                clears it, which hands the keys over itself.

        """
        logger.debug(log_markers.SEARCH_CLEARED.format(mode="all"))
        self.ids.all_search_input.text = ""
        if take_keys:
            self.ids.all_search_input.focus = True

    # --- Tag Search ---

    def _reset_tag_list(self) -> None:
        """Empty the tag list and what it holds; one reset for typing and for Clear.

        Its chips, their counts and groups, the tag picked and its open group, the open
        member and subgroup, the typed tags. The picked tag goes with its stories: left
        picked, Return in the box did not pick the new list's first tag.
        """
        self.ids.tag_chips_layout.clear_widgets()
        self._tag_chip_strings = []
        self._tag_chip_counts = {}
        self._tag_chip_groups = set()
        self._selected_tag = ""
        self._current_tag = None
        self._selected_member = ""
        self._open_subgroup = None
        self._tag_box_query = ""

    def on_tag_search_text(self, text: str) -> None:
        """List the tags matching the box's `text`, or the typed tags to combine."""
        self._reset_tag_list()
        if not self._tag_basket_results:  # the picked tags' stories stay while typing
            self._clear_tag_title_results()

        if len(text) <= 1:
            return

        if has_tag_syntax(text):
            # Tags to combine ("scrooge + gyro -christmas"): offered as one chip, which
            # Return in the box also presses. Logged as no matches, so every keystroke
            # still leaves its line.
            self._tag_box_query = text
            logger.debug(log_markers.SEARCH_TAG_RESULTS.format(count=0, text=text))
            self._show_tag_query_chip(text)
            return

        # An alias typed whole first, then aliases starting with the text, then (from
        # three letters) aliases with it inside; each with the stories it lists.
        matches = self._search.get_tags_matching(text)
        self._tag_chip_strings = [match.label for match in matches]
        self._tag_chip_counts = {match.label: match.title_count for match in matches}
        self._tag_chip_groups = {m.label for m in matches if isinstance(m.item, TagGroups)}
        logger.debug(
            log_markers.SEARCH_TAG_RESULTS.format(count=len(self._tag_chip_strings), text=text)
        )

        self._rebuild_tag_chips()

        # Picked as typed when it is the only one, or the text is its name whole
        # ("africa" also finds Central and South Africa, but means Africa).
        if len(matches) == 1 or (matches and matches[0].exact):
            self._on_tag_result_selected(matches[0].label)

    def _rebuild_tag_chips(self) -> None:
        """Rebuild the tag chips layout, inserting member chips after the selected group."""
        container: BoxLayout = self.ids.tag_chips_layout
        container.clear_widgets()

        selected = self._selected_tag
        open_group = self._current_tag if isinstance(self._current_tag, TagGroups) else None

        # Find the split point (index after the selected group chip)
        split_idx: int | None = None
        if open_group is not None and selected:
            for i, tag_str in enumerate(self._tag_chip_strings):
                if tag_str == selected:
                    split_idx = i + 1
                    break

        if split_idx is not None and open_group is not None:
            before = self._tag_chip_strings[:split_idx]
            after = self._tag_chip_strings[split_idx:]
            container.add_widget(self._make_main_chip_stack(before, selected))
            for member_stack in self._make_member_stacks(open_group):
                container.add_widget(member_stack)
            if after:
                container.add_widget(self._make_main_chip_stack(after, selected))
        else:
            container.add_widget(self._make_main_chip_stack(self._tag_chip_strings, selected))

    def _make_main_chip_stack(self, tag_strings: list[str], selected: str) -> BoxLayout:
        stack = _chip_stack()
        for tag_str in tag_strings:
            count = self._tag_chip_counts.get(tag_str)
            btn = _TagChipButton(
                text=tag_str,
                count_text="" if count is None else str(count),
                is_group=tag_str in self._tag_chip_groups,
                is_open=tag_str == selected and isinstance(self._current_tag, TagGroups),
            )
            btn.chip_bg_color = chip_bg_active() if tag_str == selected else chip_bg_normal()
            btn.bind(on_release=lambda _b, t=tag_str: self._on_tag_chip_pressed(t))
            stack.add_widget(self._make_tag_row(btn))
        return stack

    def _make_tag_row(self, chip: _TagChipButton) -> _TagRow:
        name = chip.text
        # Narrow and fixed, so the chip keeps nearly the whole row for a tag's name.
        plus = _PlusButton(
            text=_plus_text(name in self._tag_basket),
            size_hint=(None, None),
            width=dp(24),
            halign="center",
            padding=[0, 0],
        )
        plus.bind(on_release=lambda _b, t=name: self._toggle_tag_basket(t))
        return _TagRow(chip, plus)

    def _tag_rows(self) -> list[_TagRow]:
        if not hasattr(self.ids, "tag_chips_layout"):
            return []
        return [
            row
            for stack in reversed(self.ids.tag_chips_layout.children)
            for row in reversed(stack.children)
            if isinstance(row, _TagRow)
        ]

    def _show_tag_query_chip(self, text: str, notices: tuple[str, ...] = ()) -> None:
        """Show the typed tags as one chip to combine them, and any notice under it."""
        stack = _chip_stack()
        chip = _TagQueryChip(text=f"Combine:  {text}")
        chip.bind(on_release=lambda _b, t=text: self._run_tag_query(t))
        stack.add_widget(chip)
        for notice in notices:
            stack.add_widget(_NoticeLabel(text=notice, disabled=True))
        self.ids.tag_chips_layout.clear_widgets()
        self.ids.tag_chips_layout.add_widget(stack)

    def _make_member_stacks(self, group: TagGroups, depth: int = 1) -> list[BoxLayout]:
        """Return the stacks of `group`'s member chips, indented by `depth`.

        An open subgroup's members follow its chip, a level further in: the stack
        breaks there, so each stack's chips stay one level's.
        """
        stacks: list[BoxLayout] = []
        rows: list[_TagRow] = []
        for member in self._search.get_tag_group_members(group):
            rows.append(self._make_member_row(member))
            if member is self._open_subgroup:
                stacks.append(self._make_member_stack(rows, depth))
                rows = []
                stacks.extend(self._make_member_stacks(member, depth + 1))
        if rows:
            stacks.append(self._make_member_stack(rows, depth))
        return stacks

    @staticmethod
    def _make_member_stack(rows: list[_TagRow], depth: int) -> BoxLayout:
        # Indented to show they belong to the group above; no more, since each member
        # row also holds its +, and a subgroup's members less again, so their chips
        # keep room for a name on one line.
        stack = _chip_stack(indent=dp(22) + dp(14) * (depth - 1))
        stack.is_member_layout = True
        for row in rows:
            stack.add_widget(row)
        return stack

    def _make_member_row(self, member: Tags | TagGroups) -> _TagRow:
        label = member.value
        btn = _TagChipButton(
            text=label,
            count_text=str(self._search.get_tag_title_count(member)),
            is_group=isinstance(member, TagGroups),
            is_open=member is self._open_subgroup,
        )
        btn.chip_bg_color = (
            chip_bg_active() if label == self._selected_member else _chip_bg_member()
        )
        btn.bind(on_release=lambda _b, m=member: self._on_member_chip_pressed(m))
        return self._make_tag_row(btn)

    def _show_tag_titles(self, tag_str: str) -> None:
        """Look up a tag's stories in the era and populate the results list."""
        _, titles = self._search.resolve_tag(tag_str.lower())
        titles = self._era.in_era(titles or [])
        self._listed_tag = tag_str
        self._tag_titles = self._search.get_title_display_strings(titles) if titles else []
        logger.debug(log_markers.TAG_TITLES_LISTED.format(tag=tag_str, count=len(titles)))
        title_results_layout: BoxLayout = self.ids.tag_title_results_layout
        self._populate_title_results(
            title_results_layout,
            self._tag_titles,
            self._on_tag_result_goto_title,
            pages_of=self._listed_tags_pages_of(),
            note_of=self._listed_tags_note_of(),
            mode=SearchScreenMode.TAG,
        )
        self._add_none_in_era_row(title_results_layout, titles)
        self._update_background_from_results(SearchScreenMode.TAG, titles)

    def _add_none_in_era_row(self, layout: BoxLayout, titles: list[Titles]) -> None:
        """Say so when the era leaves nothing of a list, so an empty list is not a mystery."""
        if not titles and self._era.years is not None:
            layout.add_widget(_SearchResultButton(text=f"None in {self._era.label}", disabled=True))

    def _on_tag_chip_pressed(self, tag_str: str) -> None:
        """Pick a listed tag; pressed again, a picked group closes, or opens again.

        While the picked tags' stories are listed, the open group does not close: its
        own stories are listed again, and the next press closes it.
        """
        if (
            tag_str == self._selected_tag
            and tag_str in self._tag_chip_groups
            and not self._tag_basket_results
            and isinstance(self._current_tag, TagGroups)
        ):
            self._close_tag_group()
            return
        self._on_tag_result_selected(tag_str)

    def _on_tag_result_selected(self, tag_str: str) -> None:
        logger.info(log_markers.TAG_SELECTED_TAG.format(tag=tag_str))
        self._tag_basket_results = False
        self._selected_tag = tag_str
        self._selected_member = ""
        self._open_subgroup = None
        self._current_tag, _ = self._search.resolve_tag(tag_str.lower())
        self._rebuild_tag_chips()
        self._show_tag_titles(tag_str)
        self._follow_chip_press()

    def _close_tag_group(self) -> None:
        """Close the picked group: its members go, and its own stories are listed."""
        logger.info(log_markers.TAG_GROUP_CLOSED.format(group=self._selected_tag))
        self._selected_member = ""
        self._open_subgroup = None
        self._current_tag = None
        self._rebuild_tag_chips()
        self._show_tag_titles(self._selected_tag)
        self._follow_chip_press()

    def _follow_chip_press(self) -> None:
        """Move the keyboard focus to the chip just pressed by mouse, once the list settles.

        Left where it was, the ring sat on a stale chip and the next key went on from it.
        A press by the keys places the focus itself.
        """
        if (
            self._pressing_chip_by_key
            or not self._focus.active
            or self._focus.area != FocusArea.TAGS
        ):
            return
        self._once_the_list_settles(self._focus_selected_or_first_chip)

    @staticmethod
    def _once_the_list_settles(callback: Callable[[], None]) -> None:
        """Run `callback` two frames on, once a rebuilt chip or result list has settled.

        A press rebuilds a list; its new rows are laid out before the next frame, and
        a focus drawn or scrolled to before then lands on where the rows were. Two
        frames is empirical, from the first of these waits, and has not been seen short;
        one frame should do by Kivy's ordering, and has not been tried: it would save
        some 16 ms, and a wait cut too short shows only on the slower machines.
        """
        Clock.schedule_once(lambda _dt: Clock.schedule_once(lambda _dt2: callback()))

    def _on_member_chip_pressed(self, member: Tags | TagGroups) -> None:
        """Pick a member and list its stories; a subgroup opens its members, or closes them."""
        label = member.value
        logger.info(log_markers.TAG_SELECTED_MEMBER.format(member=label))
        self._tag_basket_results = False
        self._selected_member = label
        if isinstance(member, TagGroups):
            if member is self._open_subgroup:
                logger.info(log_markers.TAG_GROUP_CLOSED.format(group=label))
                self._open_subgroup = None
            else:
                logger.info(log_markers.TAG_GROUP_OPENED.format(group=label))
                self._open_subgroup = member
            self._rebuild_tag_chips()
        else:
            # Highlight the selected member chip
            for chip in self._get_member_chip_buttons():
                chip.chip_bg_color = chip_bg_active() if chip.text == label else _chip_bg_member()
        self._show_tag_titles(label)
        self._follow_chip_press()

    def _clear_tag_title_results(self) -> None:
        self.ids.tag_title_results_layout.clear_widgets()
        self._tag_titles = []
        self._listed_tag = ""
        self._update_background_from_results(SearchScreenMode.TAG, [])

    def on_tag_clear(self, *, take_keys: bool = True) -> None:
        """Empty the tag box, its tags, the picked tags and their stories, and the era.

        Args:
            take_keys: Whether the box takes the keyboard too: not when the bar's Search
                clears it, which hands the keys over itself.

        """
        logger.debug(log_markers.SEARCH_CLEARED.format(mode="tag"))
        self._cancel_image_change_event()
        self.ids.tag_search_input.text = ""
        self._reset_tag_list()
        self._tag_basket.clear()
        self._show_tag_basket()
        self._tag_basket_results = False
        self._clear_tag_title_results()
        self._set_era(ALL_YEARS)
        if take_keys:
            self.ids.tag_search_input.focus = True

    # --- Tag Search: the picked tags ---

    def _run_tag_query(self, text: str) -> bool:
        """Combine typed tags: they replace the picked ones. False, with a notice, if they cannot.

        Returns:
            Whether the text named tags to combine.

        """
        parsed = self._search.parse_tag_query(text)
        if parsed.selection is None:
            notice = parsed.error or "No tag is named."
            logger.info(log_markers.TAG_QUERY_NOTICE.format(notice=notice))
            self._show_tag_query_chip(text, (notice,))
            return False
        names = (*parsed.selection.included, *parsed.selection.excluded)
        self._tag_basket.fill(parsed.selection, {n: self._tag_label(n) for n in names})
        self._on_tag_basket_changed()
        return True

    def _tag_label(self, name: str) -> str:
        """Return the display name of the tag an alias names (its chip's text).

        A role keeps its own name: "foxy pete" is Foxy Pete, not Black Pete.
        """
        if (role := BARKS_ROLE_ALIASES.get(name.lower())) is not None:
            return BARKS_ROLE_NAMES[role]
        item, _ = self._search.resolve_tag(name.lower())
        return name if item is None else str(item.value)

    def _toggle_tag_basket(self, tag: str) -> None:
        """Pick a tag to combine with the others, or put it back; then list their stories."""
        self._tag_basket.toggle(tag)
        self._on_tag_basket_changed()

    def _on_tag_basket_chip_picked(self, value: str) -> None:
        """Flip ALL/ANY, or step a tag on (included, left out, put back): its chip was pressed."""
        focused = self._tag_basket_row.focused
        if value == BASKET_MODE_VALUE:
            mode = self._tag_basket.flip()
            logger.info(log_markers.TAG_BASKET_MODE.format(mode=mode.upper()))
            self._show_tag_basket()
            self._run_tag_basket()
        elif value in (YEARS_KEY, VOLUMES_KEY):  # a typed range: taken out, not stepped on
            self._tag_basket.drop_range(value)
            self._on_tag_basket_changed()
        else:
            self._tag_basket.cycle(value)
            self._on_tag_basket_changed()
        if self._focus.area == FocusArea.BASKET:
            self._refocus_basket(focused)

    def _on_tag_basket_changed(self) -> None:
        basket = self._tag_basket
        logger.info(
            log_markers.TAG_BASKET_CHANGED.format(
                count=len(basket), mode=basket.combine.upper(), tags=basket.selection().describe()
            )
        )
        self._show_tag_basket()
        self._mark_tag_rows()
        self._run_tag_basket()

    def _show_tag_basket(self) -> None:
        """Rebuild the picked-tags row: ALL/ANY, then each tag ("not" one left out)."""
        self._tag_basket_row.set_options(self._tag_basket.chip_options())
        self._tag_basket_row.set_selected(BASKET_MODE_VALUE)

    def _mark_tag_rows(self) -> None:
        for row in self._tag_rows():
            row.plus_button.text = _plus_text(row.chip.text in self._tag_basket)

    def _run_tag_basket(self) -> None:
        """List the stories the picked tags list together; none picked, their results empty.

        Only theirs: a tag listed alone since keeps its stories.
        """
        if not self._tag_basket:
            if self._tag_basket_results:
                self._tag_basket_results = False
                self._clear_tag_title_results()
            return
        self._tag_basket_results = True
        selection = self._tag_basket.selection()
        titles = self._era.in_era(self._search.titles_for_tag_selection(selection))
        self._listed_tag = ""
        self._tag_titles = self._search.get_title_display_strings(titles) if titles else []
        logger.info(
            log_markers.TAG_COMBINED_RESULTS.format(tags=selection.describe(), count=len(titles))
        )
        layout: BoxLayout = self.ids.tag_title_results_layout
        self._populate_title_results(
            layout,
            self._tag_titles,
            self._on_tag_result_goto_title,
            pages_of=self._listed_tags_pages_of(),
            note_of=self._listed_tags_note_of(),
            mode=SearchScreenMode.TAG,
        )
        if not selection.included:
            layout.add_widget(
                _SearchResultButton(text="Include a tag to list stories", disabled=True)
            )
        elif not titles and self._era.years is not None:
            self._add_none_in_era_row(layout, titles)
        elif not titles:
            layout.add_widget(_SearchResultButton(text="No story has these tags", disabled=True))
        self._update_background_from_results(SearchScreenMode.TAG, titles)

    # --- Word Search ---

    def _reset_word_list(self) -> None:
        """Empty the word list: its rows, the word picked and the typed query."""
        self.ids.word_chips_layout.clear_widgets()
        self._selected_word = ""
        self._box_query = ""

    def _clear_word_results(self) -> None:
        """Empty the word search's stories, and stop the background rotating through them."""
        self.ids.word_results_layout.clear_widgets()
        self._word_search_results = []
        self._word_query = ""
        self._word_query_result = None
        self._update_background_from_results(SearchScreenMode.WORD, [])

    def on_word_search_text(self, text: str) -> None:
        """List the words matching the box's `text`; the picked words' stories stay."""
        self._reset_word_list()
        if not self._basket_results:  # the basket's results stay while more words are found
            self._clear_word_results()
        self._show_result_filters()

        if not text.strip():
            return

        # The words that are the text, then those starting with it, then (from three
        # characters) those with it inside; at most MAX_MATCHES_SHOWN of them.
        matches = self._search.get_words_matching(text)
        # A query that matches nothing otherwise looks exactly like a query that
        # never ran: the only word-search log line fires on picking a chip, so a
        # search returning zero leaves no trace at all. The count is every match,
        # shown or not.
        logger.debug(log_markers.WORD_SEARCH_MATCHED.format(text=text, count=matches.total))

        # Query syntax, or text no word matches, is a query to run: offered as the
        # list's first row, which Return in the box also runs.
        is_query = has_query_syntax(text) or not matches.total
        first_row = 0
        if is_query:
            self._box_query = text
            self._add_query_row(text)
            first_row = 1

        for i, word in enumerate(matches.words, start=first_row):
            self.ids.word_chips_layout.add_widget(self._make_word_row(word, i))
        if matches.more:
            # Says what was left out; disabled, so the keyboard walk passes it by.
            self.ids.word_chips_layout.add_widget(
                _SearchResultButton(
                    text=f"... {matches.more} more - type more of the word",
                    row_index=first_row + len(matches.words),
                    disabled=True,
                )
            )

        # A lone match is searched as typed; not over the picked words' stories, which
        # stay while more words are found (its + adds it, a press searches it alone).
        if (
            matches.total == 1
            and not is_query
            and not self._query_follows
            and not self._basket_results
        ):
            self._on_word_chip_selected(matches.words[0])

    def _make_word_row(self, word: str, row_index: int) -> _WordRow:
        btn = _SearchResultButton(
            text=word, row_index=row_index, color=theme().text_secondary, size_hint=(0.86, 1)
        )
        btn.bind(on_release=lambda _b, w=word: self._on_word_chip_selected(w))
        plus = _PlusButton(
            text=_plus_text(word in self._word_basket),
            row_index=row_index,
            size_hint=(0.14, 1),
            halign="center",
        )
        plus.bind(on_release=lambda _b, w=word: self._toggle_basket_word(w))
        return _WordRow(btn, plus)

    def _word_rows(self) -> list[_WordRow]:
        if not hasattr(self.ids, "word_chips_layout"):
            return []
        return [r for r in reversed(self.ids.word_chips_layout.children) if isinstance(r, _WordRow)]

    def _add_query_row(self, query: str, *, selected: bool = False) -> None:
        row = _QueryRowButton(
            text=_query_row_text(query), row_index=0, shorten=True, selected=selected
        )
        row.bind(on_release=lambda _b, q=query: self._run_word_query(q))
        self.ids.word_chips_layout.add_widget(row)

    # --- Word Search: typed queries ---

    def _run_word_query(
        self, query: str, *, list_words: bool = True, new_search: bool = True
    ) -> None:
        """Run a typed query and list what it found, its notices and its suggestions.

        The word list becomes the query's: its row (selected), then what the query
        tells the user, then close spellings for its words that are in no story.
        The results list its stories with how many bubbles matched in each.

        Args:
            query: The query text.
            list_words: Whether the word list becomes the query's; not for the
                basket's query, run beside the word list it is picked from.
            new_search: Whether the query is new, not the last one again under
                another filter: then a speaker who says none of it is lifted.

        """
        result, lifted = search_lifting_speaker(
            lambda speaker: self._search.run_word_query(
                query, speaker=speaker, search_filter=self._word_search_filter()
            ),
            self._said_by.speaker,
            new_search=new_search,
            found=lambda r: r.title_dict,
        )
        if lifted:
            self._said_by.lift(query)
        self._word_query = query
        self._word_query_result = result
        self._selected_word = ""
        self._basket_results = not list_words

        if result.used_literal_fallback:
            logger.info(log_markers.WORD_QUERY_FALLBACK.format(text=query, error=result.error))
        notices = list(result.notices)
        if result.error and not result.used_literal_fallback:
            notices.insert(0, result.error)
        for notice in notices:
            logger.info(log_markers.WORD_QUERY_NOTICE.format(notice=notice))

        if list_words:
            self._list_query_words(query, notices, result.suggestions)
        # Counted as listed: the line says how many stories the screen shows.
        found = self._stories_the_app_has(result.title_dict, query)
        self._list_word_stories(found, query, result.hit_counts)
        logger.info(log_markers.WORD_QUERY_RUN.format(text=query, count=len(found)))

    def _list_query_words(
        self, query: str, notices: list[str], suggestions: tuple[Suggestion, ...]
    ) -> None:
        layout = self.ids.word_chips_layout
        layout.clear_widgets()
        self._add_query_row(query, selected=True)
        for notice in notices:
            layout.add_widget(_NoticeLabel(text=notice, disabled=True))
        self._add_suggestion_rows(query, suggestions)

    def _add_suggestion_rows(self, query: str, suggestions: tuple[Suggestion, ...]) -> None:
        """List close spellings for `query`'s words; each row keeps the query it is for.

        Not the query listed when it is pressed: the picked words' query, run beside
        these rows, has replaced that by then.
        """
        layout = self.ids.word_chips_layout
        by_word: dict[str, list[Suggestion]] = {}
        for suggestion in suggestions:
            by_word.setdefault(suggestion.word, []).append(suggestion)
        for word, offered in by_word.items():
            spellings = ", ".join(s.spelling for s in offered)
            logger.info(log_markers.WORD_SUGGESTIONS.format(word=word, spellings=spellings))
            layout.add_widget(_NoticeLabel(text=f'Did you mean, for "{word}":', disabled=True))
            for i, suggestion in enumerate(offered):
                row = _SuggestionButton(suggestion, text=f"   {suggestion.spelling}", row_index=i)
                row.bind(on_release=lambda _b, sg=suggestion: self._on_suggestion_picked(sg, query))
                layout.add_widget(row)

    def _on_suggestion_picked(self, suggestion: Suggestion, typed_query: str) -> None:
        """Put the spelling in place of the word it is for, in `typed_query`, and run that.

        The box's new text relists its words, as typing does, but does not pick a lone
        match: that searched for the spelling and listed it, for the query to search
        and list again straight after.
        """
        query = replace_word(typed_query, suggestion.word, suggestion.spelling)
        self._query_follows = True
        try:
            self.ids.word_search_input.text = query
        finally:
            self._query_follows = False
        self._run_word_query(query)

    def _focus_after_query(self) -> None:
        """Hand the keyboard on from a query: its first story, else its first suggestion.

        With neither, back to the box to type another.
        """
        self._ensure_nav_active()
        self._blur_all_inputs()
        if self._active_mode == SearchScreenMode.TAG:
            self._focus_after_tag_query()
            return
        if self._word_search_results:
            self._nav_to_results(once_settled=True)
            return
        rows = self._get_word_chip_buttons()
        first = next((i for i, r in enumerate(rows) if isinstance(r, _SuggestionButton)), None)
        if first is None:
            self._nav_to_input()
            return
        self._focus.area = FocusArea.TAGS
        self._focus.chip_index = first
        self._focus.list_part = ListPart.ITEM
        self._once_the_list_settles(self._draw_chip_focus)

    def _on_word_chip_selected(self, word: str) -> None:
        logger.info(log_markers.WORD_SELECTED_CHIP.format(word=word))
        self._word_query = ""
        self._word_query_result = None
        self._basket_results = False
        self._selected_word = word
        self._mark_word_rows()
        self._show_word_results(word)

    def _mark_word_rows(self) -> None:
        """Fill the word searched alone; show each word's + or dash by whether it is picked."""
        for row in self._word_rows():
            # The kv rule paints a selected row. A colour set here was painted over when
            # a mouse click's press state lapsed, so a clicked word lost its fill.
            row.word_button.selected = row.word_button.text == self._selected_word
            row.plus_button.text = _plus_text(row.word_button.text in self._word_basket)

    # --- Word Search: the picked words ---

    def _toggle_basket_word(self, word: str) -> None:
        """Pick a word to search with the others, or put it back; then run the basket."""
        self._word_basket.toggle(word)
        self._on_basket_changed()

    def _on_basket_chip_picked(self, value: str) -> None:
        """Flip ALL/ANY, or take a word out: its chip in the picked-words row was pressed."""
        focused = self._basket_row.focused
        if value == BASKET_MODE_VALUE:
            mode = self._word_basket.flip()
            logger.info(log_markers.WORD_BASKET_MODE.format(mode=mode.upper()))
            self._show_basket()
            self._run_basket()
        else:
            self._word_basket.remove(value)
            self._on_basket_changed()
        if self._focus.area == FocusArea.BASKET:
            self._refocus_basket(focused)

    def _on_basket_changed(self) -> None:
        basket = self._word_basket
        logger.info(
            log_markers.WORD_BASKET_CHANGED.format(
                count=len(basket), mode=basket.combine.upper(), words=", ".join(basket.words)
            )
        )
        self._show_basket()
        self._mark_word_rows()
        self._run_basket()

    def _show_basket(self) -> None:
        """Rebuild the picked-words row: ALL/ANY, then each word with its x; none if empty."""
        self._basket_row.set_options(self._word_basket.chip_options())
        self._basket_row.set_selected(BASKET_MODE_VALUE)

    def _run_basket(self) -> None:
        """Search for the picked words together; with none picked, their results empty.

        Only theirs: a word searched alone since keeps its stories.
        """
        if self._word_basket:
            self._run_word_query(self._word_basket.query_text(), list_words=False)
            return
        if self._basket_results:
            self._basket_results = False
            self._clear_word_results()
        self._show_result_filters()

    def _active_basket_row(self) -> ChipRow:
        return (
            self._tag_basket_row if self._active_mode == SearchScreenMode.TAG else self._basket_row
        )

    def _active_basket_has_items(self) -> bool:
        if self._active_mode == SearchScreenMode.TAG:
            return bool(self._tag_basket)
        return self._active_mode == SearchScreenMode.WORD and bool(self._word_basket)

    def _refocus_basket(self, focused: int | None) -> None:
        """Keep the keyboard on the row, where it was; off an emptied row, to the list."""
        if self._active_basket_has_items():
            self._active_basket_row().enter_focus(focused)
            return
        self._nav_to_word_list_or_input()

    def _nav_to_word_list_or_input(self) -> None:
        """Focus the list's first row (the word or tag list), or the box if it is empty."""
        if self._get_active_chip_buttons():
            self._focus.area = FocusArea.TAGS
            self._focus.chip_index = 0
            self._focus.list_part = ListPart.ITEM
            self._draw_chip_focus()
        else:
            self._nav_to_input()

    def _nav_enter_basket(self) -> None:
        self._focus.area = FocusArea.BASKET
        self._active_basket_row().enter_focus(0)

    def _handle_basket_key(self, key: int) -> bool:
        """Keys on the picked-words (or picked-tags) row, under the search box.

        Left and Right walk it, and Enter flips ALL/ANY, takes a word out, or steps
        a tag on. Down goes to the list (or the results, with no list), Up to the box.
        """
        row = self._active_basket_row()
        match row.handle_key(key):
            case RowKey.UNHANDLED:
                return False
            case RowKey.EXIT_DOWN if (
                self._get_active_chip_buttons() or self._get_active_result_rows()
            ):
                row.clear_focus()
                if self._get_active_chip_buttons():
                    self._nav_to_word_list_or_input()
                else:
                    self._nav_to_results()
            case RowKey.EXIT_UP:
                row.clear_focus()
                self._nav_to_input()
            case RowKey.EXIT_ESCAPE:
                self._nav_escape()
            case _:
                pass
        return True

    def _show_word_results(self, word: str, *, new_search: bool = True) -> None:
        """Run the word search under the current speaker filter and list its titles.

        A new word (not the last one again under another filter) that the speaker
        never says, but others do, lifts the filter rather than list nothing.
        """
        found, lifted = search_lifting_speaker(
            self._find_word_stories, self._said_by.speaker, new_search=new_search, found=bool
        )
        if lifted:
            self._said_by.lift(word)
        self._list_word_stories(found, word)

    def _find_word_stories(
        self, speaker: str | None, *, scoped: bool = True
    ) -> dict[str, TitleInfo]:
        """Return the stories the listed word search finds, said by `speaker` (None: anyone).

        The typed query (or the picked words') when there is one, else the picked
        word; in the era either way, and in the tag scope unless not `scoped`.
        """
        word_filter = self._word_search_filter(scoped=scoped)
        if self._word_query:
            result = self._search.run_word_query(
                self._word_query, speaker=speaker, search_filter=word_filter
            )
            return result.title_dict
        found = self._search.find_words(self._selected_word, speaker=speaker)
        return found if word_filter is None else apply_filter(word_filter, found)

    @staticmethod
    def _stories_the_app_has(found: dict[str, TitleInfo], searched: str) -> dict[str, TitleInfo]:
        """Return the found stories less any the app has no title for, each of those warned of.

        A search index older than a title's renaming finds one: its row opened nothing.
        """
        for title_str in found:
            if title_str not in STR_TITLE_TO_ENUM:
                logger.warning(f'No title "{title_str}" for the search "{searched}".')
        return {t: info for t, info in found.items() if t in STR_TITLE_TO_ENUM}

    def _list_word_stories(
        self, found: dict[str, TitleInfo], searched: str, hit_counts: dict[str, int] | None = None
    ) -> None:
        """List the stories a search found, each with its pages (and hit count, if given)."""
        results_layout: BoxLayout = self.ids.word_results_layout
        results_layout.clear_widgets()
        self._show_result_filters()

        found = self._stories_the_app_has(found, searched)
        self._word_search_results = self._build_word_results(found, hit_counts)
        self._populate_word_results_layout(results_layout)
        self._update_background_from_results(
            SearchScreenMode.WORD, [STR_TITLE_TO_ENUM[ct] for ct in found]
        )

        if not found:
            results_layout.add_widget(
                _SearchResultButton(text=f'No results for "{searched}"', disabled=True)
            )

    # --- Word Search: speaker filter ---

    def _show_result_filters(self) -> None:
        """Show the word results' filters for what is listed now: the speaker chip, the scope.

        Each goes when nothing is searched, so wherever the results empty, both follow.
        """
        self._said_by.show()
        self._show_scope_row()

    def _searched_for_said_by(self) -> tuple[str, str, SearchFilter | None]:
        """Return what is searched, as the speaker filter reads it: query, word, filter."""
        return self._word_query, self._selected_word, self._word_search_filter()

    def has_list_open_without_the_keys(self) -> bool:
        """Return whether the speaker list is open on screen and not the keys'."""
        return self._said_by.list_open_without_the_keys()

    def close_open_list(self) -> None:
        """Close the speaker list."""
        self._said_by.close_list()

    def take_keys_onto_open_list(self, on_exit_request: Callable[[], None]) -> None:
        """Take the keys onto the open speaker list, the ring on the speaker picked now.

        The ring the keys left elsewhere (a story, a chip) goes: the list has them now.

        Args:
            on_exit_request: Called when the keys ask to leave the screen.

        """
        self._nav_on_exit_request = on_exit_request
        self._focus.active = True
        self._blur_all_inputs()
        self._clear_all_nav_focus()
        self._said_by.take_keys_onto_list()

    # --- The era, for both searches ---

    def _on_era_selected(self, value: str) -> None:
        """List both searches' stories again from the era a row just picked."""
        self._set_era(value)

    def _set_era(self, value: str) -> None:
        if value == self._era.value:
            for row in self._era_rows.values():
                row.set_selected(value)
            return
        self._era.select(value)
        logger.info(log_markers.ERA_FILTER_SET.format(era=self._era.label))
        for row in self._era_rows.values():
            row.set_selected(self._era.value)
        self._rerun_tag_results()
        self._rerun_word_results()

    def _rerun_tag_results(self) -> None:
        if self._tag_basket_results:
            self._run_tag_basket()
        elif self._listed_tag:
            self._show_tag_titles(self._listed_tag)

    def _panel_rows(self) -> list[tuple[FocusArea, ChipRow]]:
        """Return the active results panel's chip rows, top to bottom, by nav area.

        Word search: the era, the speaker chip (while a search is listed and the
        index has speakers), and the tag scope (while tags are selected). Tag
        search: the era.
        """
        if self._active_mode == SearchScreenMode.TAG:
            return [(FocusArea.ERA, self._era_rows[SearchScreenMode.TAG])]
        if self._active_mode != SearchScreenMode.WORD:
            return []
        rows = [(FocusArea.ERA, self._era_rows[SearchScreenMode.WORD])]
        if self._said_by.row.chips:
            rows.append((FocusArea.SPEAKERS, self._said_by.row))
        if self._scope_row.chips:
            rows.append((FocusArea.SCOPE, self._scope_row))
        return rows

    def _nav_enter_panel_row(self, area: FocusArea) -> None:
        self._focus.area = area
        dict(self._panel_rows())[area].enter_focus()

    def _nav_enter_era(self) -> None:
        self._nav_enter_panel_row(FocusArea.ERA)

    def _handle_panel_row_key(self, key: int) -> bool:
        """Keys on a chip row of the results panel: the speakers, the era, the tag scope.

        The row walks its chips with Left and Right, and Enter picks one and stays
        put, so a filter can be tried out without losing one's place. Left off the
        first chip goes back to the list; Down goes to the row below, then the
        stories; Up to the row above, then the search box.
        """
        rows = self._panel_rows()
        areas = [area for area, _ in rows]
        if self._focus.area not in areas:
            # The row went from under the keyboard: a tap emptied the scope or the
            # speakers. The key lands on the era, there in both Word and Tag search.
            self._nav_land_after_a_lost_panel_row(areas)
            return True
        here = areas.index(self._focus.area)
        row = rows[here][1]
        match row.handle_key(key):
            case RowKey.UNHANDLED:
                return False
            case RowKey.EXIT_LEFT if self._get_active_chip_buttons():
                row.clear_focus()
                self._nav_back_to_chips()
            case RowKey.EXIT_DOWN if here + 1 < len(rows):
                row.clear_focus()
                self._nav_enter_panel_row(areas[here + 1])
            case RowKey.EXIT_DOWN if self._get_active_result_rows():
                row.clear_focus()
                self._nav_to_results()
            case RowKey.EXIT_UP if here > 0:
                row.clear_focus()
                self._nav_enter_panel_row(areas[here - 1])
            case RowKey.EXIT_UP:
                row.clear_focus()
                self._nav_to_input()
            case RowKey.EXIT_ESCAPE:
                self._nav_escape()
            case _:  # handled on the row, or a way out to nowhere: stay on the row
                pass
        return True

    def _nav_land_after_a_lost_panel_row(self, areas: list[FocusArea]) -> None:
        logger.debug(log_markers.SEARCH_PANEL_ROW_LOST.format(area=self._focus.area))
        if FocusArea.ERA in areas:
            self._nav_enter_era()
        else:  # no panel rows at all now (not Word or Tag search): back to the box
            self._nav_to_input()

    def _rerun_word_results(self) -> None:
        if self._word_query:
            self._run_word_query(
                self._word_query, list_words=not self._basket_results, new_search=False
            )
        elif self._selected_word:
            self._show_word_results(self._selected_word, new_search=False)

    # --- The word search's tag scope ---

    def _selected_tags(self) -> tuple[str, frozenset[str]] | None:
        """Return the tags the tag search has selected, as typed, and their stories' titles.

        The tags picked with +, or, with none picked, the one tag whose stories are
        listed; None when there are neither.
        """
        if self._tag_basket.selection().included:
            selection = self._tag_basket.selection()
            titles = self._search.titles_for_tag_selection(selection)
            return selection.describe(), frozenset(ENUM_TO_STR_TITLE[t] for t in titles)
        if self._listed_tag:
            _, titles = self._search.resolve_tag(self._listed_tag.lower())
            return self._listed_tag, frozenset(ENUM_TO_STR_TITLE[t] for t in titles or [])
        return None

    def _refresh_tag_scope(self) -> None:
        """Offer 'Only in: <tags>' for the tags selected now; lift the scope if there are none.

        A scope in force follows a changed selection, and the word results are
        listed again under it.
        """
        selected = self._selected_tags()
        was_on = self._scope_row.selected == ONLY_IN_TAGS
        old_titles = self._scope.titles
        if selected is None:
            self._scope.clear()
            self._scope_counts = {}
            self._scope_row.set_options([])
            self._scope_row.set_selected(EVERYWHERE)
            if was_on:
                logger.info(log_markers.WORD_TAG_FILTER_SET.format(tags="Everywhere"))
                self._rerun_word_results()
            return
        self._scope.tags, self._scope.titles = selected
        self._show_scope_row()
        if was_on and self._scope.titles != old_titles:
            logger.info(log_markers.WORD_TAG_FILTER_SET.format(tags=self._scope.tags))
            self._rerun_word_results()

    def _show_scope_row(self) -> None:
        """Offer the tag scope, each choice with its stories, while it would narrow the list.

        Offered while the word search lists stories of which the tags tag some but
        not all, counted in the era and under the speaker; and while the scope is in
        force, so it can be lifted. Not while nothing is searched.
        """
        in_force = self._scope_row.selected == ONLY_IN_TAGS
        if not self._scope.tags or not (self._word_query or self._selected_word):
            self._scope_row.set_options([])
            return
        everywhere = self._unscoped_word_stories()
        in_tags = self._scope.count_in(everywhere)
        if not in_force and not self._scope.narrows(in_tags, len(everywhere)):
            self._scope_row.set_options([])
            return
        self._scope_counts = {EVERYWHERE: len(everywhere), ONLY_IN_TAGS: in_tags}
        focused = self._scope_row.focused
        self._scope_row.set_options(self._scope.options())
        if focused is not None:
            self._scope_row.enter_focus(focused)

    def _unscoped_word_stories(self) -> dict[str, TitleInfo]:
        """Return the listed word search's stories outside the tag scope: the row's count.

        Found once for each search, speaker and era: the row is shown again whenever
        the results are listed, and searched again every time.
        """
        searched = (
            self._word_query,
            self._selected_word,
            self._said_by.speaker,
            self._word_search_filter(scoped=False),
        )
        if self._scope_found is not None and self._scope_found[0] == searched:
            return self._scope_found[1]
        found = self._find_word_stories(self._said_by.speaker or None, scoped=False)
        self._scope_found = (searched, found)
        return found

    def _make_scope_chip(self, value: str, label: str) -> _ScopeChipButton:
        count = self._scope_counts.get(value)
        return _ScopeChipButton(
            text=label, value=value, count_text="" if count is None else str(count)
        )

    def _on_scope_selected(self, value: str) -> None:
        """List the word search's stories again, everywhere or only in the tags' stories."""
        tags = self._scope.tags if value == ONLY_IN_TAGS else "Everywhere"
        logger.info(log_markers.WORD_TAG_FILTER_SET.format(tags=tags))
        self._rerun_word_results()

    def _word_search_filter(self, *, scoped: bool = True) -> SearchFilter | None:
        """Return the word search's story filter: the era's years and the tag scope's stories.

        Without the tag scope's when not `scoped`: the scope row counts what it narrows.
        """
        in_force = scoped and self._scope_row.selected == ONLY_IN_TAGS
        return self._scope.search_filter(self._era, in_force=in_force)

    @staticmethod
    def _build_word_results(
        found: dict[str, TitleInfo], hit_counts: dict[str, int] | None = None
    ) -> list[SpeechHitRow]:
        """Return each story's row: title, first page, row text and its matches.

        With `hit_counts` (a typed query's), each row ends in its story's count of
        matching bubbles: "Lost in the Andes!, 3,5 (4)".
        """
        return speech_hit_rows(
            found, max_len=MAX_WORD_SEARCH_TITLE_AND_PAGES_LEN, hit_counts=hit_counts
        )

    def _populate_word_results_layout(self, results_layout: BoxLayout) -> None:
        logger.debug(log_markers.SEARCH_WORD_RESULTS.format(count=len(self._word_search_results)))
        self._selected_result_buttons.pop(SearchScreenMode.WORD, None)
        for i, (
            comic_title,
            first_page_num,
            title_with_pages,
            title_speech_info,
        ) in enumerate(self._word_search_results):
            row = BoxLayout(
                orientation="horizontal", size_hint_y=None, height=dp(RESULT_ROW_HEIGHT_DP)
            )

            # One line, shortened in the middle when the panel is too narrow for it:
            # wrapped, a long page list spilled out of its row, and the middle keeps
            # both the title's start and a query's hit count at the end.
            title_btn = _SearchResultButton(
                text=title_with_pages,
                row_index=i,
                size_hint=(0.94, 1),
                halign="left",
                valign="middle",
                shorten=True,
                shorten_from="center",
            )
            # Every page the row lists, so the title view steps through them all.
            pages = comic_pages(comic_title, title_speech_info)
            title_btn.bind(
                on_release=lambda b, ct=comic_title, fp=first_page_num, pg=pages: (
                    self._on_word_result_row_released(b, ct, fp, pg)
                ),
            )
            row.add_widget(title_btn)

            speech_btn = TitleShowSpeechButton(size_hint=(0.06, 1), background_color=_row_stripe(i))
            speech_btn.bind(
                on_release=lambda _b, ct=comic_title, tsi=title_speech_info: (
                    self._show_word_speech_bubbles(ct, tsi)
                ),
            )
            row.add_widget(speech_btn)

            results_layout.add_widget(row)
        _show_from_the_top(results_layout)

    def _on_word_result_row_released(
        self,
        button: _SearchResultButton,
        title_str: str,
        page_to_goto: str,
        pages: Sequence[str] = (),
    ) -> None:
        self._mark_result_selected(button)
        self._on_word_title_selected(title_str, page_to_goto, pages)

    def _on_word_title_selected(
        self, title_str: str, page_to_goto: str, pages: Sequence[str] = ()
    ) -> None:
        logger.info(
            log_markers.WORD_RESULT_OPENED.format(
                title=title_str, page=page_to_goto or log_markers.NO_PAGE
            )
        )
        self._story_row_opened(shown=self._goto_title_with_page(title_str, page_to_goto, pages))

    def _show_word_speech_bubbles(self, title_str: str, title_speech_info: TitleInfo) -> None:
        search_text = self._word_query or self._selected_word
        result = self._word_query_result if self._word_query else None
        # A query's words and their forms; a literal fallback, as a picked word, its text.
        highlight_terms = (
            result.highlight_terms if result and not result.used_literal_fallback else None
        )
        logger.info(log_markers.SHOW_BUBBLES_FOR_SEARCH.format(title=title_str, text=search_text))
        self._bubble_title_pages = comic_pages(title_str, title_speech_info)
        show_speech_bubbles_popup(
            self._speech_bubble_popup,
            title_str,
            search_text,
            title_speech_info,
            self._handle_bubble_title_press,
            speaker=self._said_by.speaker or None,
            text_font_size=self._font_manager.speech_bubble_text_font_size,
            highlight_terms=highlight_terms,
        )

    def _handle_bubble_title_press(self, title_str: str, page_to_goto: str) -> None:
        logger.info(
            log_markers.WORD_BUBBLE_PRESS.format(
                title=title_str, page=page_to_goto or log_markers.NO_PAGE
            )
        )
        self._speech_bubble_popup.dismiss()
        pages = self._bubble_title_pages
        by_keyboard = self._popup_nav.is_pressing_bubble  # read now: the press is over by then

        def goto_title() -> None:
            shown = self._goto_title_with_page(title_str, page_to_goto, pages)
            if shown and self.on_bubble_title_shown:
                self.on_bubble_title_shown(keyboard_initiated=by_keyboard)

        Clock.schedule_once(lambda _dt: goto_title(), 0.01)

    def _goto_title_with_page(
        self, title_str: str, page_to_goto: str, pages: Sequence[str] = ()
    ) -> bool:
        """Go to the story with its page offered; return whether the title view shows it."""
        if title_str not in STR_TITLE_TO_ENUM:
            logger.warning(f'No title "{title_str}" to go to.')
            return False
        title = STR_TITLE_TO_ENUM[title_str]
        image_info = ImageInfo(from_title=title, filename=None)
        if not self.on_goto_title_with_page:
            return False
        return self.on_goto_title_with_page(image_info, page_to_goto, tuple(pages))

    def on_word_clear(self, *, take_keys: bool = True) -> None:
        """Empty the word box, its words, the picked words, the filters and the stories.

        Args:
            take_keys: Whether the box takes the keyboard too: not when the bar's Search
                clears it, which hands the keys over itself.

        """
        logger.debug(log_markers.SEARCH_CLEARED.format(mode="word"))
        self._cancel_image_change_event()
        self.ids.word_search_input.text = ""
        self._reset_word_list()
        self._clear_word_results()
        self._word_basket.clear()
        self._show_basket()
        self._basket_results = False
        self._said_by.speaker = ALL_SPEAKERS
        self._scope_row.set_selected(EVERYWHERE)
        self._show_result_filters()
        self._set_era(ALL_YEARS)
        if take_keys:
            self.ids.word_search_input.focus = True

    # --- Background Image Update from Results ---

    def _update_background_from_results(self, mode: SearchScreenMode, titles: list[Titles]) -> None:
        """Note the stories `mode` lists now, and rotate through them if it is on screen.

        A hidden mode's list (both list again when the era changes) waits for its
        mode to be shown.
        """
        self._listed_titles[mode] = titles
        if mode == self._active_mode:
            self._rotate_background()

    def _rotate_background(self, *, show_one_now: bool = True) -> None:
        """Rotate the background through the stories the mode on screen lists; none, stop.

        With none, the background keeps the image it has, but no longer changes to
        stories of a list that has gone.

        Args:
            show_one_now: Whether to show one of the stories at once, not only from
                the next change on.

        """
        self._cancel_image_change_event()
        titles = self._listed_titles.get(self._active_mode, [])
        self._search_result_titles = titles
        if not titles or not self.on_search_results_title_changed:
            return
        if show_one_now:
            self.on_search_results_title_changed(random.choice(titles))
        self._image_change_event = Clock.schedule_interval(
            lambda _dt: self._next_background_image(), SEARCH_IMAGE_CHANGE_SECONDS
        )

    def shows_listed_stories(self) -> bool:
        """Return whether the background is rotating through stories the search lists."""
        return self._image_change_event is not None

    def _next_background_image(self) -> None:
        if not self._search_result_titles or not self.on_search_results_title_changed:
            return
        self.on_search_results_title_changed(random.choice(self._search_result_titles))

    def _cancel_image_change_event(self) -> None:
        if self._image_change_event:
            self._image_change_event.cancel()
            self._image_change_event = None

    # --- Background Image ---

    def set_background_image(self, image_info: ImageInfo) -> None:
        """Show `image_info` as the background, and name its story.

        An image with no story to name (the selector's stand-in too) has no caption
        and is nowhere for the arrow to go.
        """
        title = caption_title(image_info)
        self._current_image_info = None if title is None else image_info
        self.current_title_str = get_display_title_str(title)

    def on_goto_background_title(self) -> None:
        """Go to the story the background shows."""
        if self.on_goto_background_title_func and self._current_image_info:
            self.on_goto_background_title_func(self._current_image_info)

    def _on_change_show_current_title(self) -> None:
        self.show_current_title = self._reader_settings.show_fun_view_title_info

    # --- Keyboard Navigation ---

    def enter_nav_focus(self, on_exit_request: Callable[[], None]) -> None:
        """Take the keyboard, starting in the active search's box.

        Args:
            on_exit_request: Called when the keys ask to leave the screen.

        """
        self._nav_on_exit_request = on_exit_request
        self._focus.active = True
        self._nav_to_input()
        logger.debug(log_markers.SEARCH_ENTERED_NAV)

    def enter_nav_focus_at_last_result(self, on_exit_request: Callable[[], None]) -> None:
        """Enter nav focus, restoring focus to the last activated result if available."""
        self._nav_on_exit_request = on_exit_request
        self._focus.active = True
        # All keeps its own: a search it sent the user on to has pressed rows since.
        all_mode = self._active_mode == SearchScreenMode.ALL
        last = self._all_panel.last_pressed if all_mode else self._last_activated_result
        here = _row_holding(last, self._get_active_result_rows())
        if here is not None:
            self._focus.area = FocusArea.RESULTS
            self._focus.result_index = here
            self._focus.row_part = (
                RowPart.TITLE if all_mode else self._last_activated_word_sub_focus
            )
            self._once_the_list_settles(self._draw_restored_result_focus)
        else:
            self._nav_to_input()
        logger.debug(log_markers.SEARCH_ENTERED_NAV_AT_LAST_RESULT)

    def _draw_restored_result_focus(self) -> None:
        """Draw the ring on the row the keys were given back to, if they are still on it.

        It is drawn two frames on, and the keys may have left by then: a wiki closed
        by its "Goto Title" gives them back to its row, then to the title view.
        """
        if self._focus.active and self._focus.area == FocusArea.RESULTS:
            self._draw_result_focus()

    @property
    def is_nav_active(self) -> bool:
        """Whether the keys are on this screen."""
        return self._focus.active

    def adopt_nav_focus(self, on_exit_request: Callable[[], None]) -> None:
        """Activate nav without resetting the focus area or grabbing the input.

        Unlike `enter_nav_focus`, this preserves whatever focus state the screen has
        already set up — used when the screen itself claims focus (Enter in an input).
        """
        self._nav_on_exit_request = on_exit_request
        self._focus.active = True
        logger.debug(log_markers.SEARCH_ADOPTED_NAV)

    def _ensure_nav_active(self) -> None:
        if not self._focus.active and self.on_request_nav_focus:
            self.on_request_nav_focus()

    def on_search_input_focus(self, text_input: Widget, focused: bool) -> None:
        """Log a search box taking or losing the keyboard (kv callback).

        A box takes the keyboard a moment after focus is asked for, and the GUI
        path tests type into it only once this line says it has. The line names the
        box's own mode: a box may lose the keyboard after the mode has changed.
        """
        state = "focused" if focused else "unfocused"
        mode = next(
            (m for m, ids in self._MODE_WIDGETS.items() if self.ids[ids[0]] is text_input),
            self._active_mode,
        )
        logger.debug(log_markers.SEARCH_BOX_FOCUS.format(mode=mode, state=state))

    def on_search_input_enter(self) -> None:
        """Handle Enter in a search input (kv callback).

        Title mode: focus the first result row. Tag/Word modes: select the first
        chip if none is selected yet and land focus on the chips, so Up/Down move
        through them; Enter on a chip then moves focus right to its title list.
        """
        if self._active_mode == SearchScreenMode.TAG and self._tag_box_query:
            self._run_tag_query(self._tag_box_query)
            self._focus_after_query()
            return
        if self._active_mode == SearchScreenMode.WORD and self._box_query:
            self._run_word_query(self._box_query)
            self._focus_after_query()
            return
        if (
            self._active_mode in (SearchScreenMode.TAG, SearchScreenMode.WORD)
            and self._get_active_chip_buttons()
        ):
            self._enter_chips_from_input()
            return
        if self._get_active_result_rows():
            self._focus_first_result_row()
        # else: nothing to show — the input keeps focus, keep typing.

    def _enter_chips_from_input(self) -> None:
        chips = self._get_active_chip_buttons()
        self._focus.list_part = ListPart.ITEM
        if not self._get_selected_chip_text():
            # Auto-pick the first chip so its titles show without another keypress.
            chips[0].trigger_action(duration=0)
        self._ensure_nav_active()
        self._blur_all_inputs()
        self._focus.area = FocusArea.TAGS
        # Chips may have been rebuilt by the pick (e.g. a tag group inserting its
        # members) — resolve the focused index once the new widgets have settled.
        self._once_the_list_settles(self._focus_selected_or_first_chip)

    def _focus_after_tag_query(self) -> None:
        """From combined tags: their first story, else the picked-tags row, else the box."""
        if self._tag_titles:
            self._nav_to_results(once_settled=True)
        elif self._tag_basket:
            self._nav_enter_basket()
        elif self._tag_box_query:  # it could not be combined: the notice is under its chip
            self._focus.area = FocusArea.TAGS
            self._focus.chip_index = 0
            self._draw_chip_focus()
        else:
            self._nav_to_input()

    def _get_selected_chip_text(self) -> str:
        if self._active_mode == SearchScreenMode.WORD:
            return _query_row_text(self._word_query) if self._word_query else self._selected_word
        return self._selected_member or self._selected_tag

    def _focus_selected_or_first_chip(self) -> None:
        chips = self._get_active_chip_buttons()
        if not chips:
            return
        target = self._get_selected_chip_text()
        self._focus.chip_index = next((i for i, c in enumerate(chips) if c.text == target), 0)
        self._draw_chip_focus()

    def _focus_first_result_row(self) -> None:
        if not self._get_active_result_rows():
            return
        self._ensure_nav_active()
        self._blur_all_inputs()
        self._nav_to_results()

    def exit_nav_focus(self) -> None:
        """Give up the keyboard: every focus ring cleared, every box blurred.

        A speaker list the keys are on closes first: closed later, it gave the keys
        back to its chip, on a screen that no longer has them.
        """
        if self._focus.area == FocusArea.SAID_BY_LIST:
            self._said_by.close_list()
        self._blur_all_inputs()
        self._clear_all_nav_focus()
        self._focus.active = False
        self._focus.area = FocusArea.INPUT
        logger.debug(log_markers.SEARCH_EXITED_NAV)

    def handle_key(self, key: int) -> bool:
        """Handle a key for whatever the keyboard is on.

        Args:
            key: The key code.

        Returns:
            Whether the key was taken.

        """
        # While the speech-bubble popup is open its frame has the keys, and asks
        # PopupKeyboardNav about each first (the frame's `key_handler`), so this
        # handler is not reached: the modal-popup guard in main_screen yields first.
        if not self._focus.active:
            return False

        handlers = {
            FocusArea.INPUT: self._handle_input_key,
            FocusArea.CLEAR: self._handle_clear_key,
            FocusArea.TAGS: self._handle_tags_key,
            FocusArea.SPEAKERS: self._handle_panel_row_key,
            FocusArea.SAID_BY_LIST: self._said_by.handle_list_key,
            FocusArea.SCOPE: self._handle_panel_row_key,
            FocusArea.BASKET: self._handle_basket_key,
            FocusArea.ERA: self._handle_panel_row_key,
            FocusArea.RESULTS: self._handle_results_key,
        }
        handler = handlers.get(self._focus.area)
        # noinspection PyArgumentList
        return handler(key) if handler else False

    def _handle_input_key(self, key: int) -> bool:
        if is_escape_key(key):
            self._blur_all_inputs()
            if self._nav_on_exit_request:
                self._nav_on_exit_request()
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self.on_search_input_enter()
        elif key in (KEY_TAB, KEY_DOWN):
            self._blur_all_inputs()
            self._nav_to_tags_or_results()
        elif key == KEY_RIGHT:
            text_input = self._active_input()
            if text_input.cursor_index() >= len(text_input.text):
                # At the text's end: the x beside the box, which clears the search (its
                # picked words or tags, and the era, too); Right again is the results.
                self._blur_all_inputs()
                self._focus.area = FocusArea.CLEAR
                self._draw_clear_focus()
            else:
                return False
        else:
            # Let the text input handle the key
            return False
        return True

    def _nav_to_tags_or_results(self) -> None:
        if self._active_basket_has_items():
            self._nav_enter_basket()
            return
        self._focus.list_part = ListPart.ITEM
        if (
            self._active_mode in (SearchScreenMode.TAG, SearchScreenMode.WORD)
            and self._get_active_chip_buttons()
        ):
            self._focus.area = FocusArea.TAGS
            self._focus.chip_index = 0
            self._draw_chip_focus()
        elif self._get_active_result_rows():
            self._nav_to_results()
        elif self._panel_rows():
            # No stories listed: the era row is next; Up from it is the box again.
            self._nav_enter_panel_row(self._panel_rows()[0][0])
        else:
            # Nothing below the box (a title search with nothing listed): stay in it,
            # rather than on an empty list with no ring drawn.
            self._nav_to_input()

    def _handle_results_key(self, key: int) -> bool:
        rows = self._get_active_result_rows()
        if key == KEY_UP:
            self._handle_results_up()
        elif key == KEY_DOWN:
            if rows and self._focus.result_index < len(rows) - 1:
                self._focus.result_index += 1
                self._focus.row_part = RowPart.TITLE
                self._draw_result_focus()
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            focused = self._get_focused_result_widget(rows)
            # A notice row ("No results for ...") takes the ring, and nothing opens from it.
            if focused is not None and not focused.disabled:
                self._last_activated_result = focused
                self._last_activated_word_sub_focus = self._focus.row_part
                self._pressing_row_by_key = True
                try:
                    focused.trigger_action(duration=0)
                finally:
                    self._pressing_row_by_key = False
        elif key in (KEY_LEFT, KEY_RIGHT):
            return self._handle_results_left_right(key)
        elif key == KEY_TAB:
            self._clear_result_focus()
            self._nav_to_input()
        elif is_escape_key(key):
            self._nav_escape()
        else:
            return False
        return True

    def _handle_results_up(self) -> None:
        if self._focus.result_index > 0:
            self._focus.result_index -= 1
            self._focus.row_part = RowPart.TITLE
            self._draw_result_focus()
        elif self._panel_rows():
            # The panel's lowest chip row sits directly above the results.
            self._clear_result_focus()
            self._nav_enter_panel_row(self._panel_rows()[-1][0])
        else:
            # Nothing above the list (the title search has no chip rows): the box, as
            # Up from the top of the other searches' rows goes back to theirs.
            self._clear_result_focus()
            self._nav_to_input()

    def _handle_results_left_right(self, key: int) -> bool:
        if key == KEY_RIGHT:
            if self._active_mode == SearchScreenMode.WORD and self._focus.row_part == RowPart.TITLE:
                self._focus.row_part = RowPart.SPEECH
                self._draw_result_focus()
                return True
            return False
        # KEY_LEFT
        if self._active_mode == SearchScreenMode.WORD and self._focus.row_part == RowPart.SPEECH:
            self._focus.row_part = RowPart.TITLE
            self._draw_result_focus()
        elif (
            self._active_mode in (SearchScreenMode.TAG, SearchScreenMode.WORD)
            and self._get_active_chip_buttons()
        ):
            self._clear_result_focus()
            self._nav_back_to_chips()
        else:
            self._clear_result_focus()
            self._focus.area = FocusArea.CLEAR
            self._draw_clear_focus()
        return True

    def _nav_back_to_chips(self) -> None:
        """Put the keys on the word or tag list: on what is picked there, else its first row.

        The picked word or query row; of the tags, the picked member if a group is
        open, else the picked tag.
        """
        self._focus.area = FocusArea.TAGS
        self._focus.list_part = ListPart.ITEM
        self._focus_selected_or_first_chip()

    def _nav_to_input(self) -> None:
        """Put the keys in the search box."""
        self._focus.area = FocusArea.INPUT
        self._focus_active_input()

    def _nav_enter_results(self) -> None:
        self._focus.area = FocusArea.RESULTS
        self._focus.result_index = 0
        self._focus.row_part = RowPart.TITLE

    def _nav_to_results(self, *, once_settled: bool = False) -> None:
        """Put the keys on the first story listed, and draw the ring there.

        Args:
            once_settled: Whether to draw it only once the list, just built, has
                settled; else at once.

        """
        self._nav_enter_results()
        if once_settled:
            self._once_the_list_settles(self._draw_result_focus)
        else:
            self._draw_result_focus()

    def _clear_all_nav_focus(self) -> None:
        """Clear every focus ring the keys can leave: one list, for leaving and for Escape.

        Two copies of it could drift: a row added to one and not the other left a stale
        ring after Escape, or after leaving.
        """
        self._clear_result_focus()
        self._clear_chip_focus()
        self._said_by.row.clear_focus()
        self._basket_row.clear_focus()
        self._tag_basket_row.clear_focus()
        for era_row in self._era_rows.values():
            era_row.clear_focus()
        self._scope_row.clear_focus()
        self._clear_clear_focus()

    def _nav_escape(self) -> None:
        self._clear_all_nav_focus()
        self._focus.area = FocusArea.INPUT
        self._blur_all_inputs()
        if self._nav_on_exit_request:
            self._nav_on_exit_request()

    def _handle_clear_key(self, key: int) -> bool:
        if key == KEY_LEFT:
            self._clear_clear_focus()
            self._nav_to_input()
        elif key == KEY_RIGHT:
            if self._get_active_result_rows():  # with none, the focus stays on the x
                self._clear_clear_focus()
                self._nav_to_results()
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self._get_active_clear_button().trigger_action(duration=0)
            self._clear_clear_focus()
            self._focus.area = FocusArea.INPUT
        elif is_escape_key(key):
            self._nav_escape()
        else:
            return False
        return True

    def _handle_tags_key(self, key: int) -> bool:
        chips = self._get_active_chip_buttons()
        if self._active_mode in (
            SearchScreenMode.TAG,
            SearchScreenMode.WORD,
        ) and self._handle_list_row_key(key, chips):
            return True
        if key == KEY_DOWN:
            if chips and self._focus.chip_index < len(chips) - 1:
                self._focus.chip_index += 1
                self._draw_chip_focus()
        elif key == KEY_RIGHT:
            self._clear_chip_focus()
            self._focus.list_part = ListPart.ITEM
            # The panel's top chip row is the first thing to the right of the list.
            self._nav_enter_panel_row(self._panel_rows()[0][0])
        elif key in (KEY_LEFT, KEY_UP):
            self._handle_tags_up()
        elif key == KEY_TAB:
            self._clear_chip_focus()
            self._nav_to_results()
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            self._handle_tags_enter(chips)
        elif is_escape_key(key):
            self._nav_escape()
        else:
            return False
        return True

    def _handle_tags_up(self) -> None:
        """Up (or Left) on a list: the chip before; off the first, what sits above."""
        if self._focus.chip_index > 0:
            self._focus.chip_index -= 1
            self._draw_chip_focus()
            return
        self._clear_chip_focus()
        if self._active_basket_has_items():
            self._nav_enter_basket()  # the picked words or tags sit above the list
        else:
            self._nav_to_input()

    def _handle_list_row_key(self, key: int, chips: list[Button]) -> bool:
        """Keys between a word's or tag's row and its +; False for the list's own keys.

        Right on the word or tag moves to its +, Left back; Enter on the + picks it
        or puts it back, and stays there.
        """
        if not chips:
            return False
        chip = chips[min(self._focus.chip_index, len(chips) - 1)]
        row = chip.parent if isinstance(chip.parent, (_WordRow, _TagRow)) else None
        on_plus = row is not None and self._focus.list_part == ListPart.PLUS
        if key == KEY_RIGHT and row is not None and not on_plus:
            self._focus.list_part = ListPart.PLUS
        elif key == KEY_LEFT and on_plus:
            self._focus.list_part = ListPart.ITEM
        elif key in (KEY_ENTER, KEY_NUMPAD_ENTER) and row is not None and on_plus:
            if isinstance(row, _TagRow):
                self._toggle_tag_basket(row.chip.text)
            else:
                self._toggle_basket_word(row.item.text)
        else:
            return False
        self._draw_chip_focus()
        return True

    def _handle_tags_enter(self, chips: list[Button]) -> None:
        self._pressing_chip_by_key = True
        try:
            self._handle_tags_enter_by_key(chips)
        finally:
            self._pressing_chip_by_key = False

    def _handle_tags_enter_by_key(self, chips: list[Button]) -> None:
        if not chips or self._focus.chip_index >= len(chips):
            return
        focused_chip = chips[self._focus.chip_index]
        if isinstance(focused_chip, (_QueryRowButton, _SuggestionButton, _TagQueryChip)):
            focused_chip.trigger_action(duration=0)
            self._clear_chip_focus()
            self._focus_after_query()
            return
        was_main = focused_chip in self._get_main_tag_chip_buttons()
        is_open_group = (
            was_main and focused_chip.text == self._selected_tag and self._get_member_chip_buttons()
        )
        is_subgroup = (
            not was_main and isinstance(focused_chip, _TagChipButton) and focused_chip.is_group
        )
        if is_open_group or is_subgroup:
            # Pressed as the mouse presses it, and the focus stays on it: the open group
            # closes, or lists its own stories again in place of the picked tags'; a
            # subgroup opens or closes, so Down walks into its members.
            label = focused_chip.text
            focused_chip.trigger_action(duration=0)
            new_chips = self._get_tag_chip_buttons()
            self._focus.chip_index = next(
                (i for i, c in enumerate(new_chips) if c.text == label), 0
            )
            self._draw_chip_focus()
            return
        focused_chip.trigger_action(duration=0)
        self._clear_chip_focus()
        # If a main group chip was selected, focus and select the first member chip
        member_chips = self._get_member_chip_buttons()
        if was_main and self._active_mode == SearchScreenMode.TAG and member_chips:
            all_chips = self._get_tag_chip_buttons()
            selected_idx = next(
                (i for i, c in enumerate(all_chips) if c.text == self._selected_tag), -1
            )
            self._focus.chip_index = selected_idx + 1
            member_chips[0].trigger_action(duration=0)
            self._once_the_list_settles(self._draw_chip_focus)
        else:
            self._nav_to_results(once_settled=True)

    def _tag_chips(self, *, members: bool | None) -> list[_TagChipButton]:
        """Return the tag list's chips in visual order: a group's members, the rest, or all.

        Args:
            members: True for the open groups' members only, False for the rest, None
                for every chip.

        """
        if not hasattr(self.ids, "tag_chips_layout"):
            return []
        return [
            chip
            for stack in reversed(self.ids.tag_chips_layout.children)
            if members is None or getattr(stack, "is_member_layout", False) == members
            for chip in _chips_of(stack)
        ]

    def _get_main_tag_chip_buttons(self) -> list[_TagChipButton]:
        return self._tag_chips(members=False)

    def _get_member_chip_buttons(self) -> list[_TagChipButton]:
        return self._tag_chips(members=True)

    def _get_tag_chip_buttons(self) -> list[_TagChipButton]:
        """Return all tag chips (main + member) in visual order for keyboard nav."""
        return self._tag_chips(members=None)

    def _get_word_chip_buttons(self) -> list[Button]:
        if not hasattr(self.ids, "word_chips_layout"):
            return []
        # A word row's text, and the query and suggestion rows; not a notice, nor the
        # disabled "... N more" row that ends a long list.
        return [
            c.word_button if isinstance(c, _WordRow) else c
            for c in reversed(self.ids.word_chips_layout.children)
            if not c.disabled
        ]

    def _get_active_chip_buttons(self) -> list[Button]:
        if self._active_mode == SearchScreenMode.WORD:
            return self._get_word_chip_buttons()
        return self._get_tag_chip_buttons()

    def _update_tag_chip_colors(
        self, chips: list[_TagChipButton], focused_idx: int | None = None
    ) -> None:
        """Set bg and border colors on tag chips. If focused_idx is given, highlight that chip."""
        main_chips = {id(c) for c in self._get_main_tag_chip_buttons()}
        for i, chip in enumerate(chips):
            is_main = id(chip) in main_chips
            if is_main:
                is_selected = chip.text == self._selected_tag
                chip.chip_bg_color = chip_bg_active() if is_selected else chip_bg_normal()
            else:
                is_selected = chip.text == self._selected_member
                chip.chip_bg_color = chip_bg_active() if is_selected else _chip_bg_member()
            chip.chip_border_color = chip_border_focused() if i == focused_idx else CHIP_BORDER_NONE
        # Tag chips show focus by border colour, not a drawn ring, so log it here.
        if focused_idx is not None and 0 <= focused_idx < len(chips):
            log_nav_focus(chips[focused_idx])

    def _draw_chip_focus(self) -> None:
        chips = self._get_active_chip_buttons()
        if not chips:
            return
        self._focus.chip_index = min(self._focus.chip_index, len(chips) - 1)
        if self._active_mode == SearchScreenMode.WORD:
            target = chips[self._focus.chip_index]
            if self._focus.list_part == ListPart.PLUS and isinstance(target.parent, _WordRow):
                target = target.parent.plus_button
            else:
                self._focus.list_part = ListPart.ITEM
            widgets = self._word_list_focus_widgets(chips)
            update_focus_in_list(widgets, widgets.index(target), _SEARCH_NAV_FOCUS_GROUP)
            self.ids.word_chips_scroll.scroll_into_view(target)
        else:
            self._draw_tag_chip_focus(chips)

    def _draw_tag_chip_focus(self, chips: list[_TagChipButton]) -> None:
        """Border the focused tag chip; or, on its +, ring the + and border no chip."""
        chip = chips[self._focus.chip_index]
        pluses = [row.plus_button for row in self._tag_rows()]
        if self._focus.list_part == ListPart.PLUS and isinstance(chip.parent, _TagRow):
            self._update_tag_chip_colors(chips)
            update_focus_in_list(
                pluses, pluses.index(chip.parent.plus_button), _SEARCH_NAV_FOCUS_GROUP
            )
            self.ids.tag_chips_scroll.scroll_into_view(chip.parent.plus_button)
            return
        self._focus.list_part = ListPart.ITEM
        clear_focus_in_list(pluses, _SEARCH_NAV_FOCUS_GROUP)
        self._update_tag_chip_colors(chips, self._focus.chip_index)
        # The list outruns its window: the focus follows the keys off its edge otherwise.
        self.ids.tag_chips_scroll.scroll_into_view(chip)

    def _clear_chip_focus(self) -> None:
        chips = self._get_active_chip_buttons()
        if self._active_mode == SearchScreenMode.WORD:
            clear_focus_in_list(self._word_list_focus_widgets(chips), _SEARCH_NAV_FOCUS_GROUP)
        else:
            clear_focus_in_list(
                [row.plus_button for row in self._tag_rows()], _SEARCH_NAV_FOCUS_GROUP
            )
            self._update_tag_chip_colors(chips)

    def _word_list_focus_widgets(self, chips: list[Button]) -> list[Button]:
        """Return the word list's rows and their + buttons: all a focus ring can be on."""
        return [*chips, *(row.plus_button for row in self._word_rows())]

    def _active_widget(self, index: int) -> Widget:
        """Return the widget for the active mode at the given _MODE_WIDGETS index."""
        return self.ids[self._MODE_WIDGETS[self._active_mode][index]]

    def _active_input(self) -> TextInput:
        return cast("TextInput", self._active_widget(0))

    def _get_active_clear_button(self) -> Button:
        return cast("Button", self._active_widget(1))

    def _draw_clear_focus(self) -> None:
        r, g, b, _a = theme().accent_selection
        clear_button = self._get_active_clear_button()
        clear_button.background_color = (r, g, b, 1.0)
        log_nav_focus(clear_button)  # shown by fill colour, not a drawn ring

    def _clear_clear_focus(self) -> None:
        self._get_active_clear_button().background_color = CLEAR_BUTTON_COLOR

    def _focus_active_input(self) -> None:
        self._active_input().focus = True

    def _blur_all_inputs(self) -> None:
        for _input_id, _, _, _ in self._MODE_WIDGETS.values():
            self.ids[_input_id].focus = False

    def _get_active_results_scroll_view(self) -> ScrollView:
        return cast("ScrollView", self._active_widget(2))

    def _get_active_result_rows(self) -> list[Button]:
        if self._active_mode == SearchScreenMode.ALL:
            return list(self._all_panel.rows())  # not its section headings
        return list(reversed(self._active_widget(3).children))

    def _is_word_story_row(self, row: Widget) -> bool:
        """Return whether `row` is a word search story's: a layout of its title and bubbles.

        Told by its type, not by having children: a notice row is a button, and the kv
        rule gives every result button a child, the label of its detail.
        """
        return self._active_mode == SearchScreenMode.WORD and not isinstance(row, Button)

    def _get_focused_result_widget(self, rows: list[Button]) -> Button | None:
        if not rows:
            return None
        idx = min(self._focus.result_index, len(rows) - 1)
        row = rows[idx]
        if self._is_word_story_row(row):
            children = list(reversed(row.children))
            sub_idx = 1 if self._focus.row_part == RowPart.SPEECH else 0
            return children[min(sub_idx, len(children) - 1)]
        return row

    def _get_all_focusable_widgets(self, rows: list[Button]) -> list[Button]:
        widgets = []
        for row in rows:
            if self._is_word_story_row(row):
                widgets.extend(reversed(row.children))
            else:
                widgets.append(row)
        return widgets

    def _draw_result_focus(self) -> None:
        rows = self._get_active_result_rows()
        if not rows:
            return
        self._focus.result_index = min(self._focus.result_index, len(rows) - 1)
        all_widgets = self._get_all_focusable_widgets(rows)
        focused = self._get_focused_result_widget(rows)
        if focused is None:
            return
        try:
            focus_idx = all_widgets.index(focused)
        except ValueError:
            return
        update_focus_in_list(all_widgets, focus_idx, _SEARCH_NAV_FOCUS_GROUP)
        scroll_view = self._get_active_results_scroll_view()
        scroll_target = rows[self._focus.result_index]
        scroll_view.scroll_into_view(scroll_target)

    def _clear_result_focus(self) -> None:
        rows = self._get_active_result_rows()
        all_widgets = self._get_all_focusable_widgets(rows)
        clear_focus_in_list(all_widgets, _SEARCH_NAV_FOCUS_GROUP)
