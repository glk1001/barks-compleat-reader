# ruff: noqa: SLF001

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, call, patch

import barks_reader.core.reader_utils
import pytest
from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM, Titles
from barks_fantagraphics.comic_book_info import NON_COMIC_TITLES, SYNTHETIC_TITLES
from barks_fantagraphics.comics_database import TitleNotFoundError
from barks_fantagraphics.fanta_comics_info import (
    ALL_FANTA_COMIC_BOOK_INFO,
    SERIES_COVERS,
    SERIES_ONE_PAGERS,
)
from barks_reader.core import log_markers
from barks_reader.core.goto_page import GotoPageOffer
from barks_reader.core.image_selector import ImageInfo
from barks_reader.core.navigation import (
    NavigationCoordinator,
    TitleTarget,
    YearRangeKind,
)
from barks_reader.core.navigation import navigation_coordinator as coordinator_module
from barks_reader.core.navigation.view_states import ViewStates
from barks_reader.core.ports import TitleViewChoices
from barks_reader.core.reader_consts_and_types import COMIC_BEGIN_PAGE
from barks_reader.core.user_error_types import ErrorTypes, TitleNotInFantaInfoError


def _choices(
    *,
    goto_page_active: bool = False,
    goto_page_num: str = "",
    tagged_pages: tuple[str, ...] = (),
    use_overrides_active: bool = True,
) -> TitleViewChoices:
    """Return what the title view's rows hold, as its `choices` gives it."""
    return TitleViewChoices(
        goto_page_active=goto_page_active,
        goto_page_num=goto_page_num,
        tagged_pages=tagged_pages,
        use_overrides_active=use_overrides_active,
    )


NO_WIKI_BUNDLE_LOGGED = "Wiki requested but no valid wiki bundle is configured."


class TestNavigationCoordinator:
    def test_select_title_sets_current_fanta_info(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.get_title_str.return_value = "Title"

        target = TitleTarget(fanta_info=mock_fanta_info)
        nav_coord.select_title(target)

        assert nav_coord.current_fanta_info == mock_fanta_info
        nav_coord_deps["renderer"].render_title.assert_called_with(
            mock_fanta_info, title_image_file=None, preserve_top_view=False
        )

    def test_navigate_to_chrono_title(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        image_info = ImageInfo(filename=Path("img.png"), from_title=Titles.ADVENTURE_DOWN_UNDER)

        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.get_title_str.return_value = "Title Str"
        mock_fanta_info.comic_book_info.submitted_year = 1942

        mock_year_node = MagicMock()
        mock_year_node.nodes = []
        nav_coord.set_year_range_nodes({(YearRangeKind.CHRONO, (1942, 1946)): mock_year_node})

        with (
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=mock_fanta_info,
            ),
            patch.object(
                coordinator_module,
                "find_tree_view_title_node",
                return_value=MagicMock(),
            ),
        ):
            nav_coord.navigate_to_chrono_title(image_info)

            assert nav_coord.current_fanta_info == mock_fanta_info
            nav_coord_deps["renderer"].render_title.assert_called_with(
                mock_fanta_info, title_image_file=image_info.filename
            )

    def test_an_article_behind_a_background_image_is_read_not_looked_up_by_year(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """An article is under no year range: the goto of its image was a RuntimeError."""
        article = next(iter(NON_COMIC_TITLES))

        nav_coord.navigate_to_chrono_title(ImageInfo(from_title=article))

        nav_coord_deps["comic_reader_manager"].read_article_as_comic_book.assert_called_once()
        nav_coord_deps["renderer"].render_title.assert_not_called()

    @pytest.mark.parametrize(
        ("collection", "series"),
        [(Titles.ALL_ONE_PAGERS, SERIES_ONE_PAGERS), (Titles.ALL_COVERS, SERIES_COVERS)],
    )
    def test_a_collection_behind_a_background_image_goes_to_its_series_node(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        loguru_sink: list[str],
        collection: Titles,
        series: str,
    ) -> None:
        """A collection is in no year range: the goto of its image was a RuntimeError.

        The top view showed one of the All One-Pagers pictures, its arrow was pressed,
        and the app ended (2026-12-14).
        """
        tree_manager = MagicMock()
        nav_coord.set_tree_view_manager(tree_manager)
        nodes = {SERIES_ONE_PAGERS: MagicMock(), SERIES_COVERS: MagicMock()}
        nav_coord.set_series_nodes(nodes)

        went_there = nav_coord.navigate_to_chrono_title(ImageInfo(from_title=collection))

        assert went_there is False
        tree_manager.setup_and_select_node.assert_called_once_with(nodes[series])
        tree_manager.goto_node.assert_not_called()
        nav_coord_deps["renderer"].render_title.assert_not_called()
        assert nav_coord.current_fanta_info is None
        marker = log_markers.GOTO_COLLECTION_SERIES
        assert marker.format(name=collection.name, series=series) in loguru_sink

    def test_a_tag_is_gone_to_at_its_node_with_its_stories_open(
        self, nav_coord: NavigationCoordinator, loguru_sink: list[str]
    ) -> None:
        tree_manager, pete = MagicMock(), MagicMock()
        nav_coord.set_tree_view_manager(tree_manager)
        nav_coord.set_tag_node_finder({Tags.BLACK_PETE: pete, Tags.GUS_GOOSE: MagicMock()}.get)

        nav_coord.navigate_to_tag(Tags.BLACK_PETE)

        tree_manager.setup_and_select_node.assert_called_once_with(pete)
        assert log_markers.GOTO_TAG.format(tag="Black Pete") in loguru_sink

    def test_a_tag_with_no_node_is_an_error(self, nav_coord: NavigationCoordinator) -> None:
        with pytest.raises(RuntimeError, match="No node found for the tag 'Black Pete'"):
            nav_coord.navigate_to_tag(Tags.BLACK_PETE)

    def test_a_collection_gone_to_with_a_page_is_offered_no_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """The title view of whichever title was left showing is not the collection's."""
        nav_coord.set_series_nodes({SERIES_ONE_PAGERS: MagicMock()})

        nav_coord.navigate_to_title_with_page(ImageInfo(from_title=Titles.ALL_ONE_PAGERS), "3")

        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_not_called()

    def test_a_collection_whose_series_has_no_tree_node_is_an_error(
        self, nav_coord: NavigationCoordinator
    ) -> None:
        nav_coord.set_series_nodes({SERIES_COVERS: MagicMock()})
        with pytest.raises(RuntimeError, match="No series node found for 'One Pagers'"):
            nav_coord.navigate_to_chrono_title(ImageInfo(from_title=Titles.ALL_ONE_PAGERS))

    def test_a_collection_gone_to_before_the_tree_is_built_is_the_same_error(
        self, nav_coord: NavigationCoordinator
    ) -> None:
        with pytest.raises(RuntimeError, match="No series node found for 'One Pagers'"):
            nav_coord.navigate_to_chrono_title(ImageInfo(from_title=Titles.ALL_ONE_PAGERS))

    def test_every_collection_has_a_series_to_go_to(self) -> None:
        # A collection added with no series here is in no year range either: its
        # goto would end the app as the one-pagers' did.
        assert set(coordinator_module.COLLECTION_SERIES) == set(SYNTHETIC_TITLES)

    def test_a_title_with_no_row_under_its_year_changes_nothing(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        """The missing row went on as None, to fail a frame later inside the tree."""
        tree_manager = MagicMock()
        nav_coord.set_tree_view_manager(tree_manager)
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.submitted_year = 1942
        nav_coord.set_year_range_nodes({(YearRangeKind.CHRONO, (1942, 1946)): MagicMock(nodes=[])})

        with (
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=mock_fanta_info,
            ),
            patch.object(
                coordinator_module,
                "find_tree_view_title_node",
                return_value=None,
            ),
        ):
            went_there = nav_coord.navigate_to_chrono_title(
                ImageInfo(from_title=Titles.ADVENTURE_DOWN_UNDER)
            )

        assert went_there is False
        tree_manager.deselect_and_close_open_nodes.assert_not_called()
        tree_manager.goto_node.assert_not_called()
        nav_coord_deps["renderer"].render_title.assert_not_called()
        assert any("ADVENTURE_DOWN_UNDER" in line and "no row" in line for line in loguru_sink)

    def test_navigate_to_chrono_title_one_pager_navigates_year_range_node(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """One-pagers navigate to the year-range group under the One Pagers node."""
        tree_manager = MagicMock()
        nav_coord.set_tree_view_manager(tree_manager)
        image_info = ImageInfo(filename=Path("img.png"), from_title=Titles.IF_THE_HAT_FITS)
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.submitted_year = 1948  # -> (1946, 1952) group

        mock_year_node = MagicMock()
        mock_year_node.nodes = []
        nav_coord.set_year_range_nodes({(YearRangeKind.ONE_PAGER, (1946, 1952)): mock_year_node})

        mock_title_node = MagicMock()
        with (
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=mock_fanta_info,
            ),
            patch.object(
                coordinator_module,
                "find_tree_view_title_node",
                return_value=mock_title_node,
            ),
        ):
            nav_coord.navigate_to_chrono_title(image_info)

        # Title view shown AND the correct year-range group is opened and navigated to.
        nav_coord_deps["renderer"].render_title.assert_called_with(
            mock_fanta_info, title_image_file=image_info.filename
        )
        mock_year_node.ensure_populated.assert_called_once()
        tree_manager.open_node_and_parent_nodes.assert_called_once_with(mock_year_node)
        tree_manager.goto_node.assert_called_once_with(mock_title_node, scroll_to=True)

    def test_navigate_to_chrono_title_cover_navigates_year_range_node(
        self, nav_coord: NavigationCoordinator
    ) -> None:
        """Covers navigate to the year-range group under the Covers node."""
        tree_manager = MagicMock()
        nav_coord.set_tree_view_manager(tree_manager)
        image_info = ImageInfo(
            filename=Path("img.png"), from_title=Titles.COMICS_AND_STORIES_104_COVER
        )
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.submitted_year = 1953  # -> (1953, 1955) group

        mock_year_node = MagicMock()
        mock_year_node.nodes = []
        nav_coord.set_year_range_nodes({(YearRangeKind.COVER, (1953, 1955)): mock_year_node})

        mock_title_node = MagicMock()
        with (
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=mock_fanta_info,
            ),
            patch.object(
                coordinator_module,
                "find_tree_view_title_node",
                return_value=mock_title_node,
            ),
        ):
            nav_coord.navigate_to_chrono_title(image_info)

        mock_year_node.ensure_populated.assert_called_once()
        tree_manager.open_node_and_parent_nodes.assert_called_once_with(mock_year_node)
        tree_manager.goto_node.assert_called_once_with(mock_title_node, scroll_to=True)

    def test_navigate_to_chrono_title_undated_cover_folds_into_final_group(
        self, nav_coord: NavigationCoordinator
    ) -> None:
        """An undated cover (submitted_year == -1) resolves to the final Covers group."""
        tree_manager = MagicMock()
        nav_coord.set_tree_view_manager(tree_manager)
        image_info = ImageInfo(filename=Path("img.png"), from_title=Titles.UNCLE_SCROOGE_6_COVER)
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.submitted_year = -1  # undated -> final group

        mock_year_node = MagicMock()
        mock_year_node.nodes = []
        nav_coord.set_year_range_nodes({(YearRangeKind.COVER, (1960, 1965)): mock_year_node})

        with (
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=mock_fanta_info,
            ),
            patch.object(
                coordinator_module,
                "find_tree_view_title_node",
                return_value=MagicMock(),
            ),
        ):
            nav_coord.navigate_to_chrono_title(image_info)

        tree_manager.open_node_and_parent_nodes.assert_called_once_with(mock_year_node)

    def test_navigate_to_chrono_title_closes_the_tree_then_goes_to_the_row(
        self, nav_coord: NavigationCoordinator
    ) -> None:
        image_info = ImageInfo(filename=Path("img.png"), from_title=Titles.ADVENTURE_DOWN_UNDER)

        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.get_title_str.return_value = "Title Str"
        mock_fanta_info.comic_book_info.submitted_year = 1942

        mock_year_node = MagicMock()
        mock_year_node.nodes = []
        nav_coord.set_year_range_nodes({(YearRangeKind.CHRONO, (1942, 1946)): mock_year_node})

        # Go Back is the tree's own: its history remembers the node left when the
        # title's row is selected, so the coordinator saves and restores nothing.
        tree = MagicMock()
        title_node = MagicMock()
        nav_coord.set_tree_view_manager(tree)

        with (
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=mock_fanta_info,
            ),
            patch.object(
                coordinator_module,
                "find_tree_view_title_node",
                return_value=title_node,
            ),
        ):
            nav_coord.navigate_to_chrono_title(image_info)

        assert [c[0] for c in tree.method_calls] == [
            "deselect_and_close_open_nodes",
            "open_node_and_parent_nodes",
            "goto_node",
        ]
        tree.goto_node.assert_called_once_with(title_node, scroll_to=True)

    def test_read_comic_calls_comic_reader(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.get_title_str.return_value = "Title"
        nav_coord._current_fanta_info = mock_fanta_info

        nav_coord_deps["bottom_title_view_screen"].choices.return_value = _choices(
            goto_page_active=True,
            goto_page_num="10",
            use_overrides_active=False,
            tagged_pages=("10", "11", "14"),
        )
        mock_comic = MagicMock()
        nav_coord_deps["comics_database"].get_comic_book.return_value = mock_comic

        result = nav_coord.read_comic()

        assert result is True
        nav_coord_deps["on_active_changed"].assert_called_once()
        nav_coord_deps["comic_reader_manager"].read_barks_comic_book.assert_called_once_with(
            mock_fanta_info,
            mock_comic,
            "10",
            False,  # noqa: FBT003 - use_overrides_active, passed positionally
            tagged_pages=("10", "11", "14"),
        )

    def test_read_comic_one_pager_opens_collection_at_its_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """Selecting a one-pager opens the collection at the one-pager's page."""
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.title = Titles.IF_THE_HAT_FITS  # a one-pager
        nav_coord._current_fanta_info = mock_fanta_info
        nav_coord_deps["bottom_title_view_screen"].choices.return_value = _choices(
            use_overrides_active=False
        )

        mock_collection_info = MagicMock()
        mock_comic = MagicMock()
        nav_coord_deps["comics_database"].get_comic_book.return_value = mock_comic

        with (
            patch.object(
                coordinator_module,
                "get_one_pager_collection_page_num",
                return_value=7,
            ),
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=mock_collection_info,
            ),
        ):
            result = nav_coord.read_comic()

        assert result is True
        # Opens the collection comic with the collection's fanta_info, at page "7".
        manager = nav_coord_deps["comic_reader_manager"]
        manager.read_barks_comic_book.assert_called_once()
        call = manager.read_barks_comic_book.call_args
        assert call.args[0] is mock_collection_info
        assert call.args[1] is mock_comic
        assert call.args[2] == "7"
        # Opens only page 7's year-range group (the first one-pager group).
        assert call.kwargs["collection_page_range"] == (1, 43)
        # History records the one-pager's own title, not the collection's.
        assert call.kwargs["history_title_str"] == ENUM_TO_STR_TITLE[Titles.IF_THE_HAT_FITS]

    def test_read_comic_cover_opens_collection_at_its_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """Selecting a cover opens the All Covers collection at the cover's page."""
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.title = Titles.FOUR_COLOR_189_COVER  # a cover
        nav_coord._current_fanta_info = mock_fanta_info
        nav_coord_deps["bottom_title_view_screen"].choices.return_value = _choices(
            use_overrides_active=False
        )

        mock_collection_info = MagicMock()
        mock_comic = MagicMock()
        nav_coord_deps["comics_database"].get_comic_book.return_value = mock_comic

        with (
            patch.object(
                coordinator_module,
                "get_cover_collection_page_num",
                return_value=3,
            ),
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=mock_collection_info,
            ),
        ):
            result = nav_coord.read_comic()

        assert result is True
        manager = nav_coord_deps["comic_reader_manager"]
        manager.read_barks_comic_book.assert_called_once()
        call = manager.read_barks_comic_book.call_args
        assert call.args[0] is mock_collection_info
        assert call.args[1] is mock_comic
        assert call.args[2] == "3"
        # Opens only page 3's year-range group (the first cover group). Derived from
        # BARKS_COVERS order - see TestGroupRanges in test_collection_page_groups.py
        # before editing this number.
        assert call.kwargs["collection_page_range"] == (1, 56)
        # History records the cover's own title, not the collection's.
        assert call.kwargs["history_title_str"] == ENUM_TO_STR_TITLE[Titles.FOUR_COLOR_189_COVER]

    def test_read_comic_unlocated_one_pager_returns_false(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """A one-pager not present in the collection does not open anything."""
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.title = Titles.IF_THE_HAT_FITS
        nav_coord._current_fanta_info = mock_fanta_info

        with patch.object(
            coordinator_module,
            "get_one_pager_collection_page_num",
            return_value=None,
        ):
            result = nav_coord.read_comic()

        assert result is False
        nav_coord_deps["comic_reader_manager"].read_barks_comic_book.assert_not_called()

    def test_on_comic_closed_restores_view_state(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        nav_coord._read_comic_view_state = ViewStates.ON_INDEX_NODE
        mock_fanta_info = MagicMock()
        nav_coord._current_fanta_info = mock_fanta_info

        mock_last_page = MagicMock()
        mock_last_page.display_page_num = "5"
        nav_coord_deps["comic_reader_manager"].comic_closed.return_value = mock_last_page

        nav_coord.on_comic_closed()

        nav_coord_deps["renderer"].render_state.assert_called_with(ViewStates.ON_INDEX_NODE)
        assert nav_coord._read_comic_view_state is None

    @staticmethod
    def _close_comic_read_under_a_tag(
        nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock], last_read: str
    ) -> MagicMock:
        nav_coord._current_fanta_info = MagicMock()
        bottom = nav_coord_deps["bottom_title_view_screen"]
        bottom.choices.return_value = _choices(tagged_pages=("1", "14"))
        nav_coord.read_comic()
        bottom.choices.return_value = _choices()  # what the panel holds now must not matter
        last_page = MagicMock()
        last_page.display_page_num = last_read
        nav_coord_deps["comic_reader_manager"].comic_closed.return_value = last_page
        bottom.show_goto_page.reset_mock()
        nav_coord.on_comic_closed()
        return bottom.show_goto_page

    def test_a_comic_closed_under_a_tag_offers_the_last_page_among_the_tags(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        offered = self._close_comic_read_under_a_tag(nav_coord, nav_coord_deps, "9")
        offered.assert_called_once_with(
            GotoPageOffer.make("9", active=True, tagged_pages=("1", "14"))
        )

    def test_a_comic_closed_at_its_beginning_under_a_tag_offers_the_tags_first_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        offered = self._close_comic_read_under_a_tag(nav_coord, nav_coord_deps, COMIC_BEGIN_PAGE)
        offered.assert_called_once_with(
            GotoPageOffer.make("1", active=True, tagged_pages=("1", "14"))
        )

    def test_the_tags_pages_last_only_until_the_comic_closes(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        self._close_comic_read_under_a_tag(nav_coord, nav_coord_deps, "9")
        offered = nav_coord_deps["bottom_title_view_screen"].show_goto_page
        offered.reset_mock()
        nav_coord.on_comic_closed()  # a comic opened some other way, e.g. a collection
        offered.assert_called_once_with(GotoPageOffer.make("9", active=True))

    @pytest.mark.parametrize("opener", ["collection", "article"])
    def test_a_comic_opened_another_way_drops_the_tags_pages_of_one_never_closed(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock], opener: str
    ) -> None:
        nav_coord._current_fanta_info = MagicMock()
        bottom = nav_coord_deps["bottom_title_view_screen"]
        bottom.choices.return_value = _choices(tagged_pages=("1", "14"))
        nav_coord.read_comic()  # its reader never opened, so it never closed
        if opener == "collection":
            assert nav_coord._read_title_in_collection(
                Titles.IF_THE_HAT_FITS, Titles.ALL_ONE_PAGERS, 1
            )
        else:
            nav_coord.read_article(next(iter(NON_COMIC_TITLES)), ViewStates.ON_INDEX_NODE)
        last_page = MagicMock()
        last_page.display_page_num = "9"
        nav_coord_deps["comic_reader_manager"].comic_closed.return_value = last_page
        bottom.show_goto_page.reset_mock()

        nav_coord.on_comic_closed()

        bottom.show_goto_page.assert_called_once_with(GotoPageOffer.make("9", active=True))

    def test_a_comic_closed_at_its_beginning_with_no_tag_offers_no_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        nav_coord._current_fanta_info = MagicMock()
        last_page = MagicMock()
        last_page.display_page_num = COMIC_BEGIN_PAGE
        nav_coord_deps["comic_reader_manager"].comic_closed.return_value = last_page

        nav_coord.on_comic_closed()

        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_called_once_with(
            GotoPageOffer()
        )

    def test_on_document_closed_restores_view_state(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        nav_coord._doc_reader_close_view_state = ViewStates.ON_INTRO_NODE

        nav_coord.on_document_closed()

        nav_coord_deps["renderer"].render_state.assert_called_with(ViewStates.ON_INTRO_NODE)
        assert nav_coord._doc_reader_close_view_state is None

    def test_open_wiki_passes_no_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        bundle = Path("/bundle")
        nav_coord_deps["reader_settings"].wiki_bundle_dir = bundle

        nav_coord.open_wiki()

        nav_coord_deps["on_active_changed"].assert_called_with(False)  # noqa: FBT003
        nav_coord_deps["screen_switchers"].switch_to_wiki_reader.assert_called_once_with(
            bundle, None, search_text=None
        )

    @pytest.mark.parametrize(
        ("page", "search_text"),
        [(Path("/bundle/concept/characters/gyro.md"), None), (None, "gyro")],
        ids=["a page", "searching"],
    )
    def test_open_wiki_page_opens_the_wiki_at_a_page_or_searching(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        page: Path | None,
        search_text: str | None,
    ) -> None:
        bundle = Path("/bundle")
        nav_coord_deps["reader_settings"].wiki_bundle_dir = bundle

        assert nav_coord.open_wiki_page(page, search_text) is True

        nav_coord_deps["on_active_changed"].assert_called_with(False)  # noqa: FBT003
        nav_coord_deps["screen_switchers"].switch_to_wiki_reader.assert_called_once_with(
            bundle, page, search_text=search_text
        )

    def test_open_wiki_page_with_no_bundle_is_a_noop(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        nav_coord_deps["reader_settings"].wiki_bundle_dir = None

        assert nav_coord.open_wiki_page(None, "gyro") is False

        nav_coord_deps["on_active_changed"].assert_not_called()
        nav_coord_deps["screen_switchers"].switch_to_wiki_reader.assert_not_called()
        assert NO_WIKI_BUNDLE_LOGGED in loguru_sink

    def test_a_wiki_opened_with_a_bundle_logs_no_missing_bundle(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        nav_coord_deps["reader_settings"].wiki_bundle_dir = Path("/bundle")

        assert nav_coord.open_wiki_page(None) is True

        assert NO_WIKI_BUNDLE_LOGGED not in loguru_sink

    def test_open_wiki_page_for_title_no_bundle_is_noop(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        nav_coord_deps["reader_settings"].wiki_bundle_dir = None

        assert nav_coord.open_wiki_page_for_title(Titles.LOST_IN_THE_ANDES) is False

        nav_coord_deps["on_active_changed"].assert_not_called()
        nav_coord_deps["screen_switchers"].switch_to_wiki_reader.assert_not_called()

    def test_open_wiki_page_for_title_missing_page_is_noop(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        nav_coord_deps["reader_settings"].wiki_bundle_dir = Path("/bundle")

        with patch.object(
            coordinator_module,
            "wiki_page_for_title",
            return_value=None,
        ):
            assert nav_coord.open_wiki_page_for_title(Titles.LOST_IN_THE_ANDES) is False

        nav_coord_deps["on_active_changed"].assert_not_called()
        nav_coord_deps["screen_switchers"].switch_to_wiki_reader.assert_not_called()

    def test_open_wiki_page_for_title_opens_wiki_at_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        bundle = Path("/bundle")
        page = bundle / "concept" / "stories" / "donald-duck" / "lost-in-the-andes.md"
        nav_coord_deps["reader_settings"].wiki_bundle_dir = bundle

        with patch.object(
            coordinator_module,
            "wiki_page_for_title",
            return_value=page,
        ) as wiki_page_mock:
            assert nav_coord.open_wiki_page_for_title(Titles.LOST_IN_THE_ANDES) is True

        wiki_page_mock.assert_called_with(bundle, Titles.LOST_IN_THE_ANDES)
        nav_coord_deps["on_active_changed"].assert_called_with(False)  # noqa: FBT003
        nav_coord_deps["screen_switchers"].switch_to_wiki_reader.assert_called_once_with(
            bundle, page, search_text=None
        )


class TestNavigateToSearchResult:
    """A title picked from tag-search results offers its tagged page, as the tree does."""

    TRAPPER = ENUM_TO_STR_TITLE[Titles.MIGHTY_TRAPPER_THE]

    def _navigate(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        tags: tuple[Tags, ...],
        *,
        title: str = TRAPPER,
        offers: bool = True,
    ) -> None:
        nav_coord_deps["comic_reader_manager"].get_last_read_page.return_value = None
        with patch.object(nav_coord, "navigate_to_chrono_title", return_value=True) as chrono:
            assert nav_coord.navigate_to_search_result(title, tags) is True
        # With pages to offer, this offer is the one: the chrono path makes none.
        chrono.assert_called_once_with(
            ImageInfo(from_title=STR_TITLE_TO_ENUM[title]), offer_page=not offers
        )

    def test_a_tag_with_a_page_in_the_title_sets_goto_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        self._navigate(nav_coord, nav_coord_deps, (Tags.FIRST_DAISY,))
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_called_once_with(
            GotoPageOffer.make("2", active=True, tagged_pages=["2"], kept_page="")
        )

    def test_a_tag_with_no_page_in_the_title_adds_none(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        self._navigate(nav_coord, nav_coord_deps, (Tags.GYRO_GEARLOOSE, Tags.FIRST_DAISY))
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_called_once_with(
            GotoPageOffer.make("2", active=True, tagged_pages=["2"], kept_page="")
        )

    def test_a_basket_of_tags_offers_every_tags_pages_together(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """Only the first tag's pages were offered: the others' were dropped."""
        andes = Titles.LOST_IN_THE_ANDES
        with patch.object(
            barks_reader.core.reader_utils,
            "BARKS_TAGGED_PAGES",
            {(Tags.AWFULTONIANS, andes): ["19", "26"], (Tags.SPLASH, andes): ["17", "26"]},
        ):
            self._navigate(nav_coord, nav_coord_deps, (Tags.AWFULTONIANS, Tags.SPLASH), title=ANDES)
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_called_once_with(
            GotoPageOffer.make("17", active=True, tagged_pages=["17", "19", "26"], kept_page="")
        )

    @pytest.mark.parametrize("tags", [(), (Tags.GYRO_GEARLOOSE,)], ids=["no-tags", "no-page"])
    def test_without_a_tagged_page_the_last_read_page_stands(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        tags: tuple[Tags, ...],
    ) -> None:
        self._navigate(nav_coord, nav_coord_deps, tags, offers=False)
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_not_called()

    def test_an_unknown_title_is_not_navigated_to(self, nav_coord: NavigationCoordinator) -> None:
        with patch.object(nav_coord, "navigate_to_chrono_title") as chrono:
            assert not nav_coord.navigate_to_search_result("No Such Story", (Tags.FIRST_DAISY,))
        chrono.assert_not_called()

    def test_a_title_in_no_volume_is_a_notice_not_a_crash(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        # Listed by Title search, but in no Fantagraphics volume.
        title = Titles.ATTIC_ANTICS
        assert title not in ALL_FANTA_COMIC_BOOK_INFO

        shown = nav_coord.navigate_to_search_result(f"({ENUM_TO_STR_TITLE[title]})")
        assert shown is False  # the search is still on show, and keeps the keys

        error_type, error_info = nav_coord_deps["user_error_handler"].handle_error.call_args.args
        assert error_type is ErrorTypes.ArchiveVolumeNotAvailable
        assert error_info.title is title
        assert error_info.file_volume == -1
        assert 'Title "Attic Antics" not in Fanta info.' in loguru_sink


ANDES = ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES]


class TestAVolumeNotAvailable:
    """A comic whose volume is missing is reported to the user, not opened."""

    def _not_found(self, nav_coord_deps: dict[str, MagicMock]) -> None:
        nav_coord_deps["comics_database"].get_comic_book.side_effect = TitleNotFoundError(
            "gone", ANDES
        )

    def _assert_reported(self, nav_coord_deps: dict[str, MagicMock]) -> None:
        handle_error = nav_coord_deps["user_error_handler"].handle_error
        error_type, error_info = handle_error.call_args.args
        assert error_type is ErrorTypes.ArchiveVolumeNotAvailable
        assert error_info.title is Titles.LOST_IN_THE_ANDES
        nav_coord_deps["comic_reader_manager"].read_barks_comic_book.assert_not_called()
        nav_coord_deps["on_active_changed"].assert_not_called()

    def test_reading_a_story(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        nav_coord._current_fanta_info = ALL_FANTA_COMIC_BOOK_INFO[Titles.LOST_IN_THE_ANDES]
        self._not_found(nav_coord_deps)
        assert nav_coord.read_comic() is False
        self._assert_reported(nav_coord_deps)

    def test_reading_a_page_of_a_collection(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        mock_fanta_info = MagicMock()
        mock_fanta_info.comic_book_info.title = Titles.IF_THE_HAT_FITS  # a one-pager
        nav_coord._current_fanta_info = mock_fanta_info
        self._not_found(nav_coord_deps)
        with (
            patch.object(
                coordinator_module,
                "get_one_pager_collection_page_num",
                return_value=7,
            ),
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=MagicMock(),
            ),
        ):
            assert nav_coord.read_comic() is False
        self._assert_reported(nav_coord_deps)


class TestYearRangeParentNode:
    def test_a_title_with_no_year_range_is_an_error(self, nav_coord: NavigationCoordinator) -> None:
        info = MagicMock()
        info.comic_book_info.submitted_year = 1900  # in no chronological range
        with pytest.raises(RuntimeError, match="No year range found"):
            nav_coord._get_title_parent_node(Titles.LOST_IN_THE_ANDES, info)

    def test_a_range_with_no_tree_node_is_an_error(self, nav_coord: NavigationCoordinator) -> None:
        info = ALL_FANTA_COMIC_BOOK_INFO[Titles.LOST_IN_THE_ANDES]
        nav_coord.set_year_range_nodes({})
        with pytest.raises(RuntimeError, match=r"No year node found for range '\(1947, 1950\)'"):
            nav_coord._get_title_parent_node(Titles.LOST_IN_THE_ANDES, info)

    def test_a_range_of_another_section_is_not_the_titles(
        self, nav_coord: NavigationCoordinator
    ) -> None:
        """The same years under One Pagers are another node: the section is in the key."""
        info = ALL_FANTA_COMIC_BOOK_INFO[Titles.LOST_IN_THE_ANDES]
        nav_coord.set_year_range_nodes({(YearRangeKind.ONE_PAGER, (1947, 1950)): MagicMock()})
        with pytest.raises(RuntimeError, match="No year node found"):
            nav_coord._get_title_parent_node(Titles.LOST_IN_THE_ANDES, info)


class TestNavigateToTitleWithPage:
    """From an index screen: to the title, and its goto-page set to the page indexed."""

    def test_an_article_is_read_rather_than_navigated_to(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        article = next(iter(NON_COMIC_TITLES))
        with patch.object(nav_coord, "navigate_to_chrono_title") as navigated:
            shown = nav_coord.navigate_to_title_with_page(ImageInfo(from_title=article), "3")
        assert shown is False
        navigated.assert_not_called()
        nav_coord_deps["comic_reader_manager"].read_article_as_comic_book.assert_called_once()

    def test_an_article_closed_leaves_the_screen_it_was_opened_from(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """Closed, an article from the Main Index showed the Indexes view, not its letter."""
        article = next(iter(NON_COMIC_TITLES))
        nav_coord.navigate_to_title_with_page(ImageInfo(from_title=article), "3")
        nav_coord_deps["renderer"].render_state.reset_mock()

        nav_coord.on_comic_closed()

        nav_coord_deps["renderer"].render_state.assert_not_called()

    def test_an_article_not_found_is_reported_with_the_main_screen_active_again(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """The screen was left inactive under no reader: no keys, and its bar soon gone."""
        article = next(iter(NON_COMIC_TITLES))
        nav_coord_deps[
            "comic_reader_manager"
        ].read_article_as_comic_book.side_effect = TitleNotFoundError(
            "gone", ENUM_TO_STR_TITLE[article]
        )

        nav_coord.read_article(article, ViewStates.ON_APPENDIX_NODE)

        assert [c.args for c in nav_coord_deps["on_active_changed"].call_args_list] == [
            (False,),
            (True,),
        ]
        error_type, error_info = nav_coord_deps["user_error_handler"].handle_error.call_args.args
        assert error_type is ErrorTypes.ArchiveVolumeNotAvailable
        assert error_info.title is article
        nav_coord.on_comic_closed()  # none comes, but nothing waits for one either
        nav_coord_deps["renderer"].render_state.assert_not_called()

    def test_a_story_goes_to_its_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        image_info = ImageInfo(from_title=Titles.LOST_IN_THE_ANDES)
        nav_coord_deps["comic_reader_manager"].get_last_read_page.return_value = None
        with patch.object(nav_coord, "navigate_to_chrono_title", return_value=True) as navigated:
            assert nav_coord.navigate_to_title_with_page(image_info, "12") is True
        navigated.assert_called_once_with(image_info, offer_page=False)  # this offer is the one
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_called_once_with(
            GotoPageOffer(page="12", active=True, tagged_pages=("12",), pages=("12",))
        )

    def test_a_page_of_no_list_keeps_the_page_last_read_a_step_away(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """A history row's page, or a document figure's: the page last read was dropped."""
        nav_coord_deps["comic_reader_manager"].get_last_read_page.return_value = MagicMock(
            display_page_num="15"
        )
        with patch.object(nav_coord, "navigate_to_chrono_title"):
            nav_coord.navigate_to_title_with_page(
                ImageInfo(from_title=Titles.LOST_IN_THE_ANDES), "7"
            )
        (offer,) = nav_coord_deps["bottom_title_view_screen"].show_goto_page.call_args.args
        assert (offer.page, offer.pages) == ("7", ("7", "15"))
        assert offer.text == "Goto page 7 (1 of 2):"

    def test_a_title_under_a_tag_offers_all_its_tagged_pages(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        image_info = ImageInfo(from_title=Titles.ADVENTURE_DOWN_UNDER)
        nav_coord_deps["comic_reader_manager"].get_last_read_page.return_value = None
        with patch.object(nav_coord, "navigate_to_chrono_title"):
            nav_coord.navigate_to_title_with_page(image_info, "7", ("7", "13", "16", "17"))
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_called_once_with(
            GotoPageOffer.make("7", active=True, tagged_pages=("7", "13", "16", "17"), kept_page="")
        )

    def test_the_page_last_read_stays_a_step_away_as_under_a_tag(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """The tree and tag search kept it; the index routes dropped it.

        So the same story stepped differently by route.
        """
        image_info = ImageInfo(from_title=Titles.ADVENTURE_DOWN_UNDER)
        last_page = MagicMock()
        last_page.display_page_num = "9"
        nav_coord_deps["comic_reader_manager"].get_last_read_page.return_value = last_page
        with patch.object(nav_coord, "navigate_to_chrono_title"):
            nav_coord.navigate_to_title_with_page(image_info, "7", ("7", "13"))
        nav_coord_deps["comic_reader_manager"].get_last_read_page.assert_called_with(
            "Adventure Down Under"
        )
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_called_once_with(
            GotoPageOffer.make("7", active=True, tagged_pages=("7", "13"), kept_page="9")
        )

    def test_a_one_pager_sets_no_page(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        """Reading one deep-links to its page in the collection; the index's page would mislead."""
        with patch.object(nav_coord, "navigate_to_chrono_title"):
            nav_coord.navigate_to_title_with_page(ImageInfo(from_title=Titles.IF_THE_HAT_FITS), "1")
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_not_called()


def test_the_atlas_opens_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_atlas()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_corpus_stats.assert_not_called()


def test_the_ledger_opens_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_ledger()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_ledger.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_not_called()


def test_the_quotes_opens_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_quotes()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_quotes.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_not_called()


def test_the_sound_effects_open_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_sound_effects()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_sound_effects.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_not_called()


def test_the_characters_open_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_characters()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_characters.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_not_called()


def test_the_signs_open_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_signs()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_signs.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_not_called()


def test_the_splashes_open_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_splashes()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_splashes.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_not_called()


def test_the_silhouettes_open_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_silhouettes()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_silhouettes.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_not_called()


def test_the_irregular_panels_open_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_irregular_panels()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_irregular_panels.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_not_called()


def test_by_the_numbers_opens_over_a_main_screen_made_inactive(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord.open_corpus_stats()

    nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
    nav_coord_deps["screen_switchers"].switch_to_corpus_stats.assert_called_once_with()
    nav_coord_deps["screen_switchers"].switch_to_atlas.assert_not_called()


def test_the_wiki_without_a_bundle_opens_nothing(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
) -> None:
    nav_coord_deps["reader_settings"].wiki_bundle_dir = None
    nav_coord.open_wiki()
    nav_coord_deps["screen_switchers"].switch_to_wiki_reader.assert_not_called()
    nav_coord_deps["on_active_changed"].assert_not_called()


class TestTitleSelectedUnderATag:
    """Arriving under a tag offers its first page; the page last read stays a step away."""

    ANDES = ALL_FANTA_COMIC_BOOK_INFO[Titles.LOST_IN_THE_ANDES]

    def _select(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        last_read: str | None,
    ) -> MagicMock:
        last_page = None
        if last_read is not None:
            last_page = MagicMock()
            last_page.display_page_num = last_read
        nav_coord_deps["comic_reader_manager"].get_last_read_page.return_value = last_page
        with patch.object(
            barks_reader.core.reader_utils,
            "BARKS_TAGGED_PAGES",
            {(Tags.AWFULTONIANS, Titles.LOST_IN_THE_ANDES): ["19", "26", "31"]},
        ):
            nav_coord.select_title(TitleTarget(fanta_info=self.ANDES, tag=Tags.AWFULTONIANS))
        nav_coord_deps["comic_reader_manager"].get_last_read_page.assert_called_with(
            "Lost in the Andes!"
        )
        return nav_coord_deps["bottom_title_view_screen"].show_goto_page

    def test_the_tags_first_page_is_offered_and_the_page_last_read_kept(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        offered = self._select(nav_coord, nav_coord_deps, "25")
        assert offered.call_args_list[-1] == call(
            GotoPageOffer.make("19", active=True, tagged_pages=["19", "26", "31"], kept_page="25")
        )

    def test_with_nothing_read_only_the_tags_pages_are_offered(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        offered = self._select(nav_coord, nav_coord_deps, None)
        assert offered.call_args_list[-1] == call(
            GotoPageOffer.make("19", active=True, tagged_pages=["19", "26", "31"], kept_page="")
        )


def test_a_tag_on_no_page_of_a_title_leaves_goto_page_alone(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock], loguru_sink: list[str]
) -> None:
    with patch.object(barks_reader.core.reader_utils, "BARKS_TAGGED_PAGES", {}):
        nav_coord._set_tag_goto_page_checkbox(Tags.ALASKA, Titles.BACK_TO_THE_KLONDIKE, [])
    nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_not_called()
    assert 'No pages for (Alaska, "Back to the Klondike").' in loguru_sink


def test_a_title_with_no_fanta_info_is_refused() -> None:
    with (
        patch.object(coordinator_module, "get_fanta_info", return_value=None),
        pytest.raises(TitleNotInFantaInfoError),
    ):
        NavigationCoordinator._get_fanta_info(Titles.BACK_TO_THE_KLONDIKE)


@pytest.mark.parametrize("title", [Titles.IF_THE_HAT_FITS, Titles.COMICS_AND_STORIES_104_COVER])
def test_a_one_pager_or_cover_closed_offers_no_page_of_its_collection(
    nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock], title: Titles
) -> None:
    """A one-pager reads as a page of "All One-Pagers", a cover of "All Covers".

    The page it closes at is the collection's, and reading it again ignores any page to
    goto, so none is offered.
    """
    nav_coord._current_fanta_info = MagicMock()
    nav_coord._current_fanta_info.comic_book_info.title = title
    last_page = MagicMock()
    last_page.display_page_num = "2"
    nav_coord_deps["comic_reader_manager"].comic_closed.return_value = last_page

    nav_coord.on_comic_closed()

    nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_called_once_with(
        GotoPageOffer()
    )
    nav_coord_deps["comic_reader_manager"].get_last_read_page.assert_not_called()


class TestNoPageOfferedForATitleNotGoneTo:
    """With no row in the tree the title view keeps the last title: its page row must too."""

    def test_an_index_rows_page_is_not_offered(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        image_info = ImageInfo(from_title=Titles.LOST_IN_THE_ANDES)

        with patch.object(nav_coord, "navigate_to_chrono_title", return_value=False) as navigated:
            shown = nav_coord.navigate_to_title_with_page(image_info, "7", ("7", "13"))
        assert shown is False

        navigated.assert_called_once_with(image_info, offer_page=False)
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_not_called()

    def test_a_search_results_tagged_pages_are_not_offered(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        with (
            patch.object(nav_coord, "navigate_to_chrono_title", return_value=False),
            patch.object(
                coordinator_module,
                "get_tagged_pages",
                return_value=["7"],
            ),
        ):
            shown = nav_coord.navigate_to_search_result("Lost in the Andes!", (Tags.ALASKA,))

        assert shown is False
        nav_coord_deps["bottom_title_view_screen"].show_goto_page.assert_not_called()

    def test_a_title_gone_to_says_so(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock]
    ) -> None:
        nav_coord.set_tree_view_manager(MagicMock())
        fanta_info = MagicMock()
        fanta_info.comic_book_info.submitted_year = 1942
        nav_coord.set_year_range_nodes({(YearRangeKind.CHRONO, (1942, 1946)): MagicMock(nodes=[])})

        with (
            patch.object(
                coordinator_module,
                "get_fanta_info",
                return_value=fanta_info,
            ),
            patch.object(
                coordinator_module,
                "find_tree_view_title_node",
                return_value=MagicMock(),
            ),
        ):
            went_there = nav_coord.navigate_to_chrono_title(
                ImageInfo(from_title=Titles.ADVENTURE_DOWN_UNDER)
            )

        assert went_there is True
        nav_coord_deps["renderer"].render_title.assert_called_once()


class TestOpenDocument:
    def test_a_document_with_pages_opens_over_an_inactive_main_screen(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock], tmp_path: Path
    ) -> None:
        (tmp_path / "page-001.png").write_bytes(b"")

        nav_coord.open_document(tmp_path, "How To", ViewStates.ON_INTRO_HOW_TO_NODE, resume=True)

        nav_coord_deps["on_active_changed"].assert_called_once_with(False)  # noqa: FBT003
        nav_coord_deps["screen_switchers"].switch_to_document_reader.assert_called_once_with(
            tmp_path, "How To", resume=True, single_page=False, chapters=()
        )

    def test_a_document_whose_folder_is_missing_leaves_the_main_screen_as_it_is(
        self,
        nav_coord: NavigationCoordinator,
        nav_coord_deps: dict[str, MagicMock],
        tmp_path: Path,
        loguru_sink: list[str],
    ) -> None:
        """Left inactive under no reader, the main screen took no key."""
        gone = tmp_path / "How To"

        nav_coord.open_document(gone, "How To", ViewStates.ON_INTRO_HOW_TO_NODE)

        nav_coord_deps["on_active_changed"].assert_not_called()
        nav_coord_deps["screen_switchers"].switch_to_document_reader.assert_not_called()
        assert log_markers.DOCUMENT_NOT_OPENED.format(title="How To", path=gone) in loguru_sink
        nav_coord.on_document_closed()  # none comes, and no view waits to be rendered
        nav_coord_deps["renderer"].render_state.assert_not_called()

    def test_a_document_folder_with_no_pages_is_not_opened(
        self, nav_coord: NavigationCoordinator, nav_coord_deps: dict[str, MagicMock], tmp_path: Path
    ) -> None:
        (tmp_path / "notes.txt").write_bytes(b"")

        nav_coord.open_document(tmp_path, "How To")

        nav_coord_deps["screen_switchers"].switch_to_document_reader.assert_not_called()
