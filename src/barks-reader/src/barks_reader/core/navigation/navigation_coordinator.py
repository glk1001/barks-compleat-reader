"""NavigationCoordinator: single entry-point for all title navigation and content-opening flows.

Extracted from MainScreen to eliminate the God Object pattern where MainScreen defined ~10 private
callback methods that mediated between TreeViewManager, ViewStateManager, and ComicReaderManager.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_covers import get_cover_collection_page_num
from barks_fantagraphics.barks_tags import TagGroups, Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM, Titles
from barks_fantagraphics.comic_book_info import (
    COVERS_SET,
    NON_COMIC_TITLES,
    ONE_PAGERS,
    ComicBookInfo,
    get_one_pager_collection_page_num,
)
from barks_fantagraphics.comics_database import TitleNotFoundError
from barks_fantagraphics.fanta_comics_info import (
    SERIES_COVERS,
    SERIES_ONE_PAGERS,
    FantaComicBookInfo,
    get_fanta_info,
)
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.collection_page_groups import (
    get_collection_group_page_range,
)
from barks_reader.core.document_chapters import list_document_pages
from barks_reader.core.goto_page import GotoPageOffer, goto_page_after_reading
from barks_reader.core.image_selector import ImageInfo
from barks_reader.core.reader_consts_and_types import (
    COMIC_BEGIN_PAGE,
)
from barks_reader.core.reader_tree_view_utils import find_tree_view_title_node
from barks_reader.core.reader_utils import get_tagged_pages
from barks_reader.core.user_error_types import (
    ErrorInfo,
    ErrorTypes,
    TitleNotInFantaInfoError,
    get_volume_not_available_error_info,
)
from barks_reader.core.wiki_integration import wiki_page_for_title

from .title_position import title_year_range

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path

    from barks_fantagraphics.comic_book import ComicBook
    from barks_fantagraphics.comics_database import ComicsDatabase
    from comic_utils.comic_consts import PanelPath

    from barks_reader.core.comic_reader_manager import ComicReaderManager
    from barks_reader.core.document_chapters import DocumentChapter
    from barks_reader.core.ports import (
        GroupNodePort,
        ScreenSwitcherPort,
        TitleRenderer,
        TitleViewPort,
        TreeNode,
        TreePort,
    )
    from barks_reader.core.reader_settings import ReaderSettings
    from barks_reader.core.saved_page_info import SavedPageInfo
    from barks_reader.core.special_overrides_handler import SpecialFantaOverrides
    from barks_reader.core.user_error_types import UserErrorHandlerPort

    from .title_position import YearRangeKey
    from .view_states import ViewStates


# The series each collection's pages are listed under. A collection is read a page at a
# time from a one-pager's row or a cover's, and has no row of its own to go to.
COLLECTION_SERIES: Final[dict[Titles, str]] = {
    Titles.ALL_ONE_PAGERS: SERIES_ONE_PAGERS,
    Titles.ALL_COVERS: SERIES_COVERS,
}


@dataclass(frozen=True, slots=True)
class TitleTarget:
    """Immutable description of a title navigation target.

    Replaces the diverse callback signatures that MainScreen previously passed
    to TreeViewManager and other components.
    """

    fanta_info: FantaComicBookInfo
    title_image_file: PanelPath | None = None
    tag: Tags | TagGroups | None = None


class NavigationCoordinator:
    """Single entry-point for all flows that navigate to a title or open content.

    Owns the wiring between ViewStateManager, TreeViewManager, ComicReaderManager,
    and the screen widgets. MainScreen delegates to this instead of defining ~10
    private callback methods.
    """

    def __init__(
        self,
        reader_settings: ReaderSettings,
        comics_database: ComicsDatabase,
        renderer: TitleRenderer,
        comic_reader_manager: ComicReaderManager,
        bottom_title_view_screen: TitleViewPort,
        screen_switchers: ScreenSwitcherPort,
        special_fanta_overrides: SpecialFantaOverrides,
        user_error_handler: UserErrorHandlerPort,
        on_active_changed: Callable[[bool], None],
    ) -> None:
        self._reader_settings = reader_settings
        self._comics_database = comics_database
        self._renderer = renderer
        self._comic_reader_manager = comic_reader_manager
        self._bottom_title_view_screen = bottom_title_view_screen
        self._screen_switchers = screen_switchers
        self._special_fanta_overrides = special_fanta_overrides
        self._user_error_handler = user_error_handler
        self._on_active_changed = on_active_changed

        self._tree: TreePort | None = None
        self._year_range_nodes: Mapping[YearRangeKey, GroupNodePort] = {}
        self._series_nodes: Mapping[str, TreeNode] = {}
        self._find_tag_node: Callable[[Tags], TreeNode | None] = lambda _tag: None
        self._current_fanta_info: FantaComicBookInfo | None = None
        self._read_comic_view_state: ViewStates | None = None
        # A tag's pages in the comic open now, for the goto-page row when it closes.
        self._read_comic_tagged_pages: tuple[str, ...] = ()
        self._doc_reader_close_view_state: ViewStates | None = None

    def set_tree_view_manager(self, tree: TreePort) -> None:
        """Set the tree, in the app its `TreeViewManager` (deferred: each needs the other)."""
        self._tree = tree

    def set_year_range_nodes(self, year_range_nodes: Mapping[YearRangeKey, GroupNodePort]) -> None:
        """Set the year-range nodes title rows sit under (deferred: filled by the tree build)."""
        self._year_range_nodes = year_range_nodes

    def set_series_nodes(self, series_nodes: Mapping[str, TreeNode]) -> None:
        """Set each series' node, by the series' name (deferred: filled by the tree build)."""
        self._series_nodes = series_nodes

    def set_tag_node_finder(self, find_tag_node: Callable[[Tags], TreeNode | None]) -> None:
        """Set what returns a tag's node, made if need be (deferred: the tree builder's)."""
        self._find_tag_node = find_tag_node

    # === State queries ===

    @property
    def current_fanta_info(self) -> FantaComicBookInfo | None:
        """The currently selected title, if any."""
        return self._current_fanta_info

    # === Primary path: tree-view title selection ===

    def select_title(self, target: TitleTarget, *, preserve_top_view: bool = False) -> None:
        """Handle 'user picked a title from the tree view'.

        Sets the title on the view renderer, transitions to ON_TITLE_NODE,
        configures goto-page checkbox, and handles tag-page navigation if a tag
        is provided.

        If ``preserve_top_view`` is True the top background image is left unchanged
        (used when a single-child node is auto-selected on expand).
        """
        self._current_fanta_info = target.fanta_info
        self._renderer.render_title(
            target.fanta_info,
            title_image_file=target.title_image_file,
            preserve_top_view=preserve_top_view,
        )
        title = target.fanta_info.comic_book_info.title
        # A tag's pages for the title, looked up once: only a tag has any, not a group.
        tagged_pages = get_tagged_pages((target.tag,), title) if type(target.tag) is Tags else []
        if not tagged_pages:  # else the tag's offer is the one, and the one logged
            self._set_goto_page_checkbox()
        self._set_use_overrides_checkbox()

        if target.tag is not None:
            self._set_tag_goto_page_checkbox(target.tag, title, tagged_pages)

    # === Navigation paths ===

    def navigate_to_chrono_title(self, image_info: ImageInfo, *, offer_page: bool = True) -> bool:
        """Navigate to a title's position in the tree from a background image.

        Resolves the parent node (year-range node, or the One Pagers series node
        for one-pagers), opens the tree to the correct position, then updates the
        title view. `offer_page` False leaves the page to goto to the caller, which
        has a page of its own to offer: one offer, and one offer logged.

        Returns:
            True if the title view now shows the title. False if it does not: the
            title is an article, opened in the reader instead; a collection, whose
            series node is gone to instead; or has no row in the tree. A caller with
            a page of its own to offer offers it only on True.

        """
        assert image_info.from_title is not None
        if self._read_instead_if_article(image_info.from_title):
            return False
        if self._go_to_series_instead_if_collection(image_info.from_title):
            return False

        logger.debug(
            log_markers.GOTO_TITLE.format(
                name=image_info.from_title.name, filename=image_info.filename
            )
        )
        title_fanta_info = self._get_fanta_info(image_info.from_title)

        parent_node = self._get_title_parent_node(image_info.from_title, title_fanta_info)
        parent_node.ensure_populated()
        logger.debug(f"Parent node has {len(parent_node.nodes)} nodes.")

        # Before anything moves: a title with no row went on as None, to fail a frame
        # later inside the tree, with the title view already changed.
        title_node = find_tree_view_title_node(parent_node.nodes, image_info.from_title)
        if title_node is None:
            logger.error(f'Goto title: "{image_info.from_title.name}" has no row in the tree.')
            return False

        assert self._tree is not None

        # Go Back returns to the node left: the tree's history remembers it when the
        # title's row is selected, and closing the tree on the way forgets nothing.
        self._tree.deselect_and_close_open_nodes()

        self._tree.open_node_and_parent_nodes(parent_node)
        self._tree.goto_node(title_node, scroll_to=True)

        self._title_row_selected(title_fanta_info, image_info.filename, offer_page=offer_page)
        return True

    def _get_title_parent_node(
        self, title: Titles, title_fanta_info: FantaComicBookInfo
    ) -> GroupNodePort:
        """Return the tree node whose children contain ``title``.

        The year-range node of the group the title sits in (`title_year_range`), so
        opening it populates that group's lazy title rows.
        """
        kind, year_range = title_year_range(title, title_fanta_info)
        year_node = self._year_range_nodes.get((kind, year_range))
        if not year_node:
            msg = f"No year node found for range '{year_range}'."
            raise RuntimeError(msg)
        return year_node

    def navigate_to_title_with_page(
        self, image_info: ImageInfo, page_to_goto: str, tagged_pages: Sequence[str] = ()
    ) -> bool:
        """Navigate to a title and set a specific page (from index screens).

        Delegates to navigate_to_chrono_title, then sets the goto-page checkbox.
        ``tagged_pages`` are the pages the entry lists: a tag's, for a title under a tag,
        or a speech index term's or a word search's. The goto-page row steps through
        them, and the comic marks them.

        Returns:
            True if the title view now shows the title, as `navigate_to_chrono_title`: a
            caller that opens the comic next would open the last title's on False.

        """
        title = image_info.from_title
        if title is not None and self._read_instead_if_article(title):
            return False

        # One-pagers ignore the index page (reading deep-links to the gag's page in
        # the collection), so don't set a misleading goto-page checkbox for them.
        offers = bool(page_to_goto) and title is not None and title not in ONE_PAGERS
        went_there = self.navigate_to_chrono_title(image_info, offer_page=not offers)

        # Not for a title that was not gone to: the page was offered on the title
        # view of whichever title was left showing.
        if offers and went_there:
            assert title is not None
            self._offer_tagged_pages(title, page_to_goto, tagged_pages)
        return went_there

    def _read_instead_if_article(self, title: Titles) -> bool:
        """Open ``title`` in the reader if it is an article, which has no place in the tree.

        Every goto comes through here: an article is under no year range, so the
        lookup of its tree node raised (an index background showing an article's image).
        """
        if title not in NON_COMIC_TITLES:
            return False
        # No view to put back on its close: the screen that asked is as it was left,
        # as after a comic. A fixed one showed the Indexes view in place of the Main
        # Index's letter, a search or the history.
        self.read_article(title, None)
        return True

    def _go_to_series_instead_if_collection(self, title: Titles) -> bool:
        """Go to the series node of ``title`` if it is a collection, which has no row.

        Every goto comes through here: a collection is dated 1982 and in no year
        range, so the lookup of its tree node raised and ended the app (a top view
        showing one of the All One-Pagers pictures, and its arrow pressed).
        """
        series_name = COLLECTION_SERIES.get(title)
        if series_name is None:
            return False
        series_node = self._series_nodes.get(series_name)
        if series_node is None:
            msg = f"No series node found for '{series_name}'."
            raise RuntimeError(msg)

        logger.info(log_markers.GOTO_COLLECTION_SERIES.format(name=title.name, series=series_name))
        assert self._tree is not None
        self._tree.setup_and_select_node(series_node)
        return True

    def navigate_to_tag(self, tag: Tags) -> None:
        """Go to the node of `tag` in the tree, opened on its stories.

        Args:
            tag: The tag.

        Raises:
            RuntimeError: The tree has no node for it.

        """
        tag_node = self._find_tag_node(tag)
        if tag_node is None:
            msg = f"No node found for the tag '{tag.value}'."
            raise RuntimeError(msg)

        logger.info(log_markers.GOTO_TAG.format(tag=tag.value))
        assert self._tree is not None
        self._tree.setup_and_select_node(tag_node)

    def navigate_to_search_result(self, title_str: str, tags: Sequence[Tags] = ()) -> bool:
        """Navigate to a title from search results.

        Args:
            title_str: The display title string from the search screen.
            tags: The tags the title was listed by, if any. The first with a tagged
                page in the title sets the goto-page checkbox, as picking the title
                under that tag in the tree view does.

        Returns:
            True if the title view now shows the title, as `navigate_to_chrono_title`: a
            click then takes the keys off the search, which on False may still be on show.

        """
        title_str = ComicBookInfo.get_title_str_from_display_title(title_str)
        if title_str not in STR_TITLE_TO_ENUM:
            logger.debug(f'Search goto title: not found: "{title_str}".')
            return False
        title = STR_TITLE_TO_ENUM[title_str]
        image_info = ImageInfo(from_title=title, filename=None)
        # Every listed tag's pages in the story, together: a basket of tags found it.
        pages = get_tagged_pages(tags, title)
        try:
            went_there = self.navigate_to_chrono_title(image_info, offer_page=not pages)
        except TitleNotInFantaInfoError as e:
            # Search lists every Barks title, some in no Fantagraphics volume: a notice,
            # as the Main Index gives, not a crash.
            logger.warning(e)
            self._user_error_handler.handle_error(
                ErrorTypes.ArchiveVolumeNotAvailable,
                get_volume_not_available_error_info(image_info),
            )
            return False
        if pages and went_there:
            logger.debug(f'Setting tags goto page for ({[t.value for t in tags]}, "{title_str}").')
            self._offer_tagged_pages(title, pages[0], pages)
        return went_there

    # === Content-opening paths ===

    def read_comic(self) -> bool:
        """Open the currently selected title in the comic reader.

        Returns:
            True if the comic was successfully opened, False on error.

        """
        assert self._current_fanta_info is not None
        title = self._current_fanta_info.comic_book_info.title
        if title in ONE_PAGERS:
            # One-pagers have no comic of their own - read them as a page within
            # the pre-baked "All One-Pagers" collection.
            return self._read_title_in_collection(
                title, Titles.ALL_ONE_PAGERS, get_one_pager_collection_page_num(title)
            )
        if title in COVERS_SET:
            # Same for covers: each is a page within the "All Covers" collection.
            return self._read_title_in_collection(
                title, Titles.ALL_COVERS, get_cover_collection_page_num(title)
            )

        try:
            comic_book = self._get_comic_book()
        except TitleNotFoundError as e:
            self._report_title_not_found(e, STR_TITLE_TO_ENUM[e.title])
            return False

        choices = self._bottom_title_view_screen.choices()
        self._leave_for_the_reader(tagged_pages=choices.tagged_pages)

        self._comic_reader_manager.read_barks_comic_book(
            self._current_fanta_info,
            comic_book,
            choices.goto_page_num if choices.goto_page_active else COMIC_BEGIN_PAGE,
            choices.use_overrides_active,
            tagged_pages=self._read_comic_tagged_pages,
        )
        return True

    def _read_title_in_collection(
        self, title: Titles, collection: Titles, page_num: int | None
    ) -> bool:
        """Open a synthetic collection at the selected member title's page.

        One-pagers and covers are not standalone comics; each is a body page in
        its collection ("All One-Pagers"/"All Covers"). Opens the collection
        comic and jumps to the member's 1-based position within it.

        Args:
            title: The selected member title (a one-pager or cover).
            collection: The collection title to open.
            page_num: The member's 1-based page position, or None if unlocated.

        Returns:
            True if the collection was opened, False on error.

        """
        collection_info = get_fanta_info(collection)
        if page_num is None or collection_info is None:
            logger.error(
                f'Cannot open "{ENUM_TO_STR_TITLE[title]}":'
                f' it is not present in the "{ENUM_TO_STR_TITLE[collection]}" collection.'
            )
            return False

        try:
            comic_book = self._comics_database.get_comic_book(ENUM_TO_STR_TITLE[collection])
        except TitleNotFoundError as e:
            self._report_title_not_found(e, STR_TITLE_TO_ENUM[e.title])
            return False

        self._leave_for_the_reader()

        # Open only the member's year-range group so the loader holds ~40-55 pages
        # instead of the whole 128/186-page collection.
        collection_page_range = get_collection_group_page_range(collection, page_num)

        self._comic_reader_manager.read_barks_comic_book(
            collection_info,
            comic_book,
            str(page_num),
            self._bottom_title_view_screen.choices().use_overrides_active,
            history_title_str=ENUM_TO_STR_TITLE[title],
            collection_page_range=collection_page_range,
        )
        return True

    def read_article(self, article_title: Titles, return_view_state: ViewStates | None) -> None:
        """Open a non-comic article in the comic reader.

        Args:
            article_title: The article to read.
            return_view_state: The view to render when the article closes, or None to
                leave the main screen as it was when the article opened.

        """
        self._leave_for_the_reader(return_view_state)

        page_to_first_goto = (
            "i" if article_title == Titles.RICH_TOMMASO___ON_COLORING_BARKS else "1"
        )
        try:
            self._comic_reader_manager.read_article_as_comic_book(article_title, page_to_first_goto)
        except TitleNotFoundError as e:
            # No reader came up over the main screen: left inactive, it took no key,
            # and its action bar went a second later.
            self._read_comic_view_state = None
            self._on_active_changed(True)  # noqa: FBT003
            self._report_title_not_found(e, article_title)

    def _leave_for_the_reader(
        self, return_view_state: ViewStates | None = None, tagged_pages: Sequence[str] = ()
    ) -> None:
        """Make the main screen inactive for a comic reader about to open over it.

        Args:
            return_view_state: The view to render when the reader closes, or None to
                leave the main screen as it is.
            tagged_pages: The pages a tag marks in the comic, kept for its close.

        """
        self._on_active_changed(False)  # noqa: FBT003
        self._read_comic_view_state = return_view_state
        self._read_comic_tagged_pages = tuple(tagged_pages)

    def _report_title_not_found(self, error: TitleNotFoundError, title: Titles) -> None:
        """Log `error` and tell the user the volume holding `title` is not available."""
        logger.error(error)
        error_info = ErrorInfo(file_volume=-1, title=title)
        self._user_error_handler.handle_error(ErrorTypes.ArchiveVolumeNotAvailable, error_info)

    def open_document(
        self,
        doc_dir: Path,
        title: str,
        return_view_state: ViewStates | None = None,
        *,
        resume: bool = False,
        single_page: bool = False,
        chapters: Sequence[DocumentChapter] = (),
    ) -> None:
        """Open a document in the document reader.

        Args:
            doc_dir: The folder of page images.
            title: The title shown in the reader's bar.
            return_view_state: The view to come back to when the document closes.
            resume: Open at the page last left on.
            single_page: Show one page at a time on the two-page spread as well.
            chapters: The parts the document is one of, in reading order: a page turn
                past either end of it opens the part beside it. None for a document
                that stands alone.

        """
        # Before the main screen is left: a folder the data pack lacks raised from the
        # reader's listing, with the main screen already inactive under no reader.
        if not list_document_pages(doc_dir):
            logger.error(log_markers.DOCUMENT_NOT_OPENED.format(title=title, path=doc_dir))
            return

        self._on_active_changed(False)  # noqa: FBT003
        self._doc_reader_close_view_state = return_view_state
        self._screen_switchers.switch_to_document_reader(
            doc_dir, title, resume=resume, single_page=single_page, chapters=chapters
        )

    def open_wiki(self) -> None:
        """Open the Carl Barks Wiki screen on the configured bundle.

        A no-op when no valid bundle is configured — normally unreachable,
        since the wiki tree node is only built when the setting resolves.
        """
        self.open_wiki_page(None)

    def open_corpus_stats(self) -> None:
        """Open the Introduction's "By the Numbers" page as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_corpus_stats()

    def open_atlas(self) -> None:
        """Open the atlas, The Stories' map of where they go, as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_atlas()

    def open_ledger(self) -> None:
        """Open the Ledger, the sums of money in the stories, as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_ledger()

    def open_quotes(self) -> None:
        """Open Quotable Barks, the best lines of the stories, as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_quotes()

    def open_sound_effects(self) -> None:
        """Open the wall of sound effects as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_sound_effects()

    def open_characters(self) -> None:
        """Open the wall of characters as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_characters()

    def open_signs(self) -> None:
        """Open the wall of signs as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_signs()

    def open_splashes(self) -> None:
        """Open the wall of splashes as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_splashes()

    def open_silhouettes(self) -> None:
        """Open the wall of silhouettes as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_silhouettes()

    def open_irregular_panels(self) -> None:
        """Open the wall of irregular panels as a full-window screen."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_irregular_panels()

    def open_wiki_page_for_title(self, title: Titles) -> bool:
        """Open the Carl Barks Wiki at ``title``'s story page.

        A no-op when no valid bundle is configured or the title's page is not
        written yet — normally unreachable, since the bottom title view's
        "Goto wiki page" button is only visible when both hold.

        Args:
            title: The canonical title whose wiki story page to open.

        Returns:
            True if the wiki opened; False if there was nothing to open, so the
            caller knows no reader will close and call it back.

        """
        bundle = self._wiki_bundle()
        if bundle is None:
            return False
        page = wiki_page_for_title(bundle, title)
        if page is None:
            logger.error(f'Wiki page requested but none exists for "{ENUM_TO_STR_TITLE[title]}".')
            return False
        self._show_wiki(bundle, page)
        return True

    def open_wiki_page(self, page: Path | None, search_text: str | None = None) -> bool:
        """Open the Carl Barks Wiki at `page`, or with `search_text` in its search box.

        For the All search's wiki rows: a page found, or "more wiki pages", which
        opens where the wiki was left with the text searched.

        Args:
            page: The bundle page to open at; None keeps where the wiki was left.
            search_text: Text to search the wiki for, as if typed in its box.

        Returns:
            True if the wiki opened; False if no valid bundle is configured, so the
            caller knows no reader will close and call it back.

        """
        bundle = self._wiki_bundle()
        if bundle is None:
            return False
        self._show_wiki(bundle, page, search_text)
        return True

    def _wiki_bundle(self) -> Path | None:
        """Return the wiki bundle in use; with none, None, and the log says a wiki was asked for."""
        bundle = self._reader_settings.wiki_bundle_dir
        if bundle is None:
            logger.error("Wiki requested but no valid wiki bundle is configured.")
        return bundle

    def _show_wiki(self, bundle: Path, page: Path | None, search_text: str | None = None) -> None:
        """Leave the main screen for the Wiki Reader: one way in for every wiki opening."""
        self._on_active_changed(False)  # noqa: FBT003
        self._screen_switchers.switch_to_wiki_reader(bundle, page, search_text=search_text)

    # === Return paths ===

    def on_comic_closed(self) -> None:
        """Handle return from comic reader. Restores view state, saves last-read page."""
        if self._read_comic_view_state is not None:
            self._renderer.render_state(self._read_comic_view_state)
            self._read_comic_view_state = None

        # Only the title's own comic, opened under a tag, has a tag's pages to keep.
        tagged_pages = self._read_comic_tagged_pages
        self._read_comic_tagged_pages = ()

        if not self._current_fanta_info:
            return

        last_read_page = self._comic_reader_manager.comic_closed()
        self._set_goto_page_checkbox(last_read_page, tagged_pages)

    def on_document_closed(self) -> None:
        """Handle return from document reader. Restores view state."""
        if self._doc_reader_close_view_state is not None:
            self._renderer.render_state(self._doc_reader_close_view_state)
            self._doc_reader_close_view_state = None

    # === Internal helpers ===

    def _title_row_selected(
        self,
        new_fanta_info: FantaComicBookInfo,
        title_image_file: PanelPath | None,
        *,
        offer_page: bool = True,
    ) -> None:
        self._current_fanta_info = new_fanta_info
        assert self._current_fanta_info is not None
        self._renderer.render_title(new_fanta_info, title_image_file=title_image_file)
        if offer_page:
            self._set_goto_page_checkbox()
        self._set_use_overrides_checkbox()

    def _set_tag_goto_page_checkbox(
        self, tag: Tags | TagGroups, title: Titles, tagged_pages: Sequence[str]
    ) -> None:
        """Offer the first of `tagged_pages`, the pages of `title` that `tag` is on, if any."""
        title_str = ENUM_TO_STR_TITLE[title]
        logger.debug(f'Setting tag goto page for ({tag.value}, "{title_str}").')

        if type(tag) is not Tags:
            return
        if not tagged_pages:
            logger.debug(f'No pages for ({tag.value}, "{title_str}").')
        else:
            self._offer_tagged_pages(title, tagged_pages[0], tagged_pages)

    def _offer_tagged_pages(self, title: Titles, page: str, tagged_pages: Sequence[str]) -> None:
        """Offer `page` among `tagged_pages` on the goto-page row, the page last read kept.

        The entry's page is offered, but the page last read stays a step away, whether
        the title came from a tag in the tree, an index or a search: the same story
        steps the same by every route. A page with no list to be among (a history row's,
        a document figure's) is a list of its own, or there would be nothing to step to.
        """
        logger.debug(f"Setting page to goto: {page}.")
        self._bottom_title_view_screen.show_goto_page(
            GotoPageOffer.make(
                page,
                active=True,
                tagged_pages=tagged_pages or (page,),
                kept_page=self._page_last_read(title),
            )
        )

    def _page_last_read(self, title: Titles) -> str:
        """Return the page `title` was last read to, or "" with nothing read."""
        last_read_page = self._comic_reader_manager.get_last_read_page(ENUM_TO_STR_TITLE[title])
        return last_read_page.display_page_num if last_read_page else ""

    def _set_goto_page_checkbox(
        self, last_read_page: SavedPageInfo | None = None, tagged_pages: Sequence[str] = ()
    ) -> None:
        """Offer the page last read, among a tag's pages when the title is under one.

        Args:
            last_read_page: The page last read; looked up when not given.
            tagged_pages: The tag's pages in the title, kept a step away from the page
                last read; with nothing read, the first of them is offered, as on arrival.

        """
        assert self._current_fanta_info is not None
        title = self._current_fanta_info.comic_book_info.title
        if title in ONE_PAGERS or title in COVERS_SET:
            # Read as a page of their collection, which ignores any page to goto: the
            # collection's page last read is no page of theirs to offer.
            self._bottom_title_view_screen.show_goto_page(GotoPageOffer())
            return

        if not last_read_page:
            title_str = self._current_fanta_info.comic_book_info.get_title_str()
            last_read_page = self._comic_reader_manager.get_last_read_page(title_str)

        last_read = last_read_page.display_page_num if last_read_page else ""
        self._bottom_title_view_screen.show_goto_page(
            goto_page_after_reading(last_read, tagged_pages)
        )

    def _set_use_overrides_checkbox(self) -> None:
        assert self._current_fanta_info is not None
        title = self._current_fanta_info.comic_book_info.title
        if (
            self._reader_settings.use_prebuilt_archives
            or not self._special_fanta_overrides.is_title_where_overrides_are_optional(title)
        ):
            self._bottom_title_view_screen.set_overrides_state(active=True)
            return

        self._bottom_title_view_screen.set_overrides_state(
            description=self._special_fanta_overrides.get_description(title),
            active=self._special_fanta_overrides.get_overrides_setting(title),
        )

    def _get_comic_book(self) -> ComicBook:
        assert self._current_fanta_info is not None
        title_str = self._current_fanta_info.comic_book_info.get_title_str()

        overrides_intro_inset_file = self._special_fanta_overrides.get_inset_file(
            self._current_fanta_info.comic_book_info.title,
            self._bottom_title_view_screen.choices().use_overrides_active,
        )

        return self._comics_database.get_comic_book(title_str, overrides_intro_inset_file)

    @staticmethod
    def _get_fanta_info(title: Titles) -> FantaComicBookInfo:
        fanta_info = get_fanta_info(title)
        if fanta_info is None:
            raise TitleNotInFantaInfoError(ENUM_TO_STR_TITLE[title])

        return fanta_info
