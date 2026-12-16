# ruff: noqa: PLR2004, FBT003
# cspell:ignore Andez  (a deliberate miss)

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, ClassVar
from unittest.mock import MagicMock, patch

import barks_fantagraphics.comics_helpers as comics_helpers_module
import pytest
import typer
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE
from barks_fantagraphics.comic_book_info import ONE_PAGERS
from barks_fantagraphics.comics_consts import PageType
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.comics_helpers import (
    draw_panel_bounds_on_image,
    get_comic_titles,
    get_display_title,
    get_issue_title,
    get_issue_titles,
    get_title_from_volume_page,
    get_titles,
    get_titles_and_info,
    get_volume_and_page,
    validate_ini_files_against_barks_titles,
)
from panel_factories import make_page_panel_boxes, make_panel_box
from PIL import Image
from spec_mocks import mock_comic_book, mock_comics_database

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.panel_boxes import PagePanelBoxes, PanelBox

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_db() -> MagicMock:
    return mock_comics_database()


def _make_fanta_info(is_barks: bool = True) -> MagicMock:
    info = MagicMock()
    info.comic_book_info.is_barks_title = is_barks
    return info


# ---------------------------------------------------------------------------
# get_titles_and_info
# ---------------------------------------------------------------------------


class TestGetTitlesAndInfo:
    def test_single_title_returns_one_tuple(self) -> None:
        db = _make_db()
        fanta_info = _make_fanta_info()
        fanta_info.comic_book_info.get_title_str.return_value = "My Title"
        db.get_fanta_comic_book_info.return_value = fanta_info

        result = get_titles_and_info(db, [], "My Title")

        db.get_fanta_comic_book_info.assert_called_once_with("My Title")
        assert result == [("My Title", fanta_info)]

    def test_an_issue_comes_back_as_its_story_title(self, db: ComicsDatabase) -> None:
        # The real database: "FC 9" has to go on as a title the other lookups know.
        result = get_titles_and_info(db, [], "FC 9")

        assert [title for title, _ in result] == ["Donald Duck Finds Pirate Gold"]
        assert result[0][1].comic_book_info.get_title_str() == "Donald Duck Finds Pirate Gold"

    def test_both_title_and_volumes_raises(self) -> None:
        db = _make_db()
        with pytest.raises(ValueError, match="not both"):
            get_titles_and_info(db, [1], "My Title")
        db.get_fanta_comic_book_info.assert_not_called()

    def test_neither_title_nor_volumes_raises(self) -> None:
        db = _make_db()
        with pytest.raises(ValueError, match="neither was given"):
            get_titles_and_info(db, [], "")
        db.get_configured_titles_in_fantagraphics_volumes.assert_not_called()

    def test_volumes_configured_only_true(self) -> None:
        db = _make_db()
        expected = [("T1", _make_fanta_info()), ("T2", _make_fanta_info())]
        db.get_configured_titles_in_fantagraphics_volumes.return_value = expected

        result = get_titles_and_info(db, [1, 2], "", configured_only=True)

        db.get_configured_titles_in_fantagraphics_volumes.assert_called_once_with([1, 2], False)
        assert result == expected

    def test_volumes_configured_only_false(self) -> None:
        db = _make_db()
        expected = [("T1", _make_fanta_info())]
        db.get_all_titles_in_fantagraphics_volumes.return_value = expected

        result = get_titles_and_info(db, [1], "", configured_only=False)

        db.get_all_titles_in_fantagraphics_volumes.assert_called_once_with([1])
        assert result == expected

    def test_exclude_non_comics_passed_through(self) -> None:
        db = _make_db()
        db.get_configured_titles_in_fantagraphics_volumes.return_value = []

        get_titles_and_info(db, [1], "", configured_only=True, exclude_non_comics=True)

        db.get_configured_titles_in_fantagraphics_volumes.assert_called_once_with([1], True)


# ---------------------------------------------------------------------------
# get_titles
# ---------------------------------------------------------------------------


class TestGetTitles:
    def test_submission_date_sorted_true_delegates_to_sorter(self) -> None:
        db = _make_db()
        fanta_info = _make_fanta_info()
        db.get_configured_titles_in_fantagraphics_volumes.return_value = [
            ("B Title", fanta_info),
            ("A Title", fanta_info),
        ]

        with patch.object(
            comics_helpers_module,
            "get_titles_sorted_by_submission_date",
            return_value=["A Title", "B Title"],
        ) as mock_sort:
            result = get_titles(db, [1], "", submission_date_sorted=True)

        # The sorter is handed the titles with their info, as the database listed them.
        mock_sort.assert_called_once_with([("B Title", fanta_info), ("A Title", fanta_info)])
        assert result == ["A Title", "B Title"]

    def test_submission_date_sorted_false_preserves_order(self) -> None:
        db = _make_db()
        fanta_info = _make_fanta_info()
        db.get_configured_titles_in_fantagraphics_volumes.return_value = [
            ("B Title", fanta_info),
            ("A Title", fanta_info),
        ]

        result = get_titles(db, [1], "", submission_date_sorted=False)

        assert result == ["B Title", "A Title"]

    def test_single_title_bypasses_volume_lookup(self) -> None:
        db = _make_db()
        fanta_info = _make_fanta_info()
        fanta_info.comic_book_info.get_title_str.return_value = "Exact Title"
        db.get_fanta_comic_book_info.return_value = fanta_info

        result = get_titles(db, [], "Exact Title", submission_date_sorted=False)

        assert result == ["Exact Title"]


# ---------------------------------------------------------------------------
# get_issue_titles
# ---------------------------------------------------------------------------


class TestGetIssueTitles:
    def test_returns_correct_four_tuple(self) -> None:
        db = _make_db()
        db.is_story_title.return_value = (True, "")
        fanta_info = MagicMock()
        fanta_info.get_short_issue_title.return_value = "WDC 001"

        result = get_issue_titles(db, [("My Title", fanta_info)])

        assert len(result) == 1
        ttl, issue_title, info, is_configured = result[0]
        assert ttl == "My Title"
        assert issue_title == "WDC 001"
        assert info is fanta_info
        assert is_configured is True

    def test_empty_list_returns_empty(self) -> None:
        db = _make_db()
        assert get_issue_titles(db, []) == []

    def test_not_configured_flag(self) -> None:
        db = _make_db()
        db.is_story_title.return_value = (False, "")
        fanta_info = MagicMock()
        fanta_info.get_short_issue_title.return_value = "FOO 002"

        result = get_issue_titles(db, [("Unconfigured", fanta_info)])

        _, _, _, is_configured = result[0]
        assert is_configured is False

    def test_multiple_items(self) -> None:
        db = _make_db()
        db.is_story_title.return_value = (True, "")
        info_a = MagicMock()
        info_a.get_short_issue_title.return_value = "WDC 001"
        info_b = MagicMock()
        info_b.get_short_issue_title.return_value = "WDC 002"

        result = get_issue_titles(db, [("Title A", info_a), ("Title B", info_b)])

        assert result == [
            ("Title A", "WDC 001", info_a, True),
            ("Title B", "WDC 002", info_b, True),
        ]


# ---------------------------------------------------------------------------
# get_display_title
# ---------------------------------------------------------------------------


class TestGetDisplayTitle:
    def test_not_configured_returns_title_as_is(self) -> None:
        db = _make_db()
        db.is_story_title.return_value = (False, "")

        result = get_display_title(db, "Some Title")

        assert result == "Some Title"

    def test_real_titles_are_bracketed_only_when_not_barks_own(self, db: ComicsDatabase) -> None:
        assert get_display_title(db, "Lost in the Andes!") == "Lost in the Andes!"
        assert get_display_title(db, "The Victory Garden") == "(The Victory Garden)"


# ---------------------------------------------------------------------------
# get_issue_title
# ---------------------------------------------------------------------------


class TestGetIssueTitle:
    def test_not_configured_returns_title_as_is(self) -> None:
        db = _make_db()
        db.is_story_title.return_value = (False, "")

        result = get_issue_title(db, "Unknown Title")

        assert result == "Unknown Title"

    def test_configured_returns_safe_issue_title(self) -> None:
        db = _make_db()
        db.is_story_title.return_value = (True, "")
        comic = mock_comic_book()
        comic.get_comic_issue_title.return_value = "WDC & S 001: Some Title"
        db.get_comic_book.return_value = comic

        with patch.object(
            comics_helpers_module, "get_safe_title", return_value="WDC and S 001 Some Title"
        ) as mock_safe:
            result = get_issue_title(db, "Configured Title")

        mock_safe.assert_called_once_with("WDC & S 001: Some Title")
        assert result == "WDC and S 001 Some Title"


# ---------------------------------------------------------------------------
# get_title_from_volume_page
# ---------------------------------------------------------------------------


def _make_srce_dest_pages(page_stems: list[str], dest_page_nums: list[int]) -> MagicMock:
    srce_pages = [MagicMock(page_filename=f"{stem}.jpg") for stem in page_stems]
    dest_pages = [MagicMock(page_num=num) for num in dest_page_nums]
    result = MagicMock()
    result.srce_pages = srce_pages
    result.dest_pages = dest_pages
    return result


class TestGetTitleFromVolumePage:
    # Real (non-one-pager) titles are required: the function looks each up in
    # STR_TITLE_TO_ENUM to skip one-pagers before searching its pages.
    TITLE_A = "Donald Duck Finds Pirate Gold"
    TITLE_B = "The Victory Garden"

    def test_page_found_returns_title_and_page_num(self) -> None:
        db = _make_db()
        db.get_all_titles_in_fantagraphics_volumes.return_value = [(self.TITLE_A, MagicMock())]
        db.get_comic_book.return_value = mock_comic_book()
        srce_dest = _make_srce_dest_pages(["page-001", "page-002"], [10, 11])

        with patch.object(
            comics_helpers_module, "get_sorted_srce_and_dest_pages", return_value=srce_dest
        ):
            title, page_num = get_title_from_volume_page(db, 1, "page-002")

        assert title == self.TITLE_A
        assert page_num == 11

    def test_page_not_found_returns_empty_and_minus_one(self) -> None:
        db = _make_db()
        db.get_all_titles_in_fantagraphics_volumes.return_value = [(self.TITLE_A, MagicMock())]
        db.get_comic_book.return_value = mock_comic_book()
        srce_dest = _make_srce_dest_pages(["page-001"], [5])

        with patch.object(
            comics_helpers_module, "get_sorted_srce_and_dest_pages", return_value=srce_dest
        ):
            title, page_num = get_title_from_volume_page(db, 1, "page-999")

        assert title == ""
        assert page_num == -1

    def test_stops_at_first_matching_title(self) -> None:
        db = _make_db()
        titles = [(self.TITLE_A, MagicMock()), (self.TITLE_B, MagicMock())]
        db.get_all_titles_in_fantagraphics_volumes.return_value = titles
        db.get_comic_book.side_effect = [mock_comic_book(), mock_comic_book()]
        srce_dest1 = _make_srce_dest_pages(["page-001"], [3])
        srce_dest2 = _make_srce_dest_pages(["page-002"], [7])

        with patch.object(
            comics_helpers_module,
            "get_sorted_srce_and_dest_pages",
            side_effect=[srce_dest1, srce_dest2],
        ):
            title, page_num = get_title_from_volume_page(db, 1, "page-001")

        assert title == self.TITLE_A
        assert page_num == 3
        assert db.get_comic_book.call_count == 1

    def test_no_titles_returns_empty(self) -> None:
        db = _make_db()
        db.get_all_titles_in_fantagraphics_volumes.return_value = []

        title, page_num = get_title_from_volume_page(db, 1, "page-001")

        assert title == ""
        assert page_num == -1

    def test_cover_titles_are_skipped(self) -> None:
        # Covers sit in a volume's title list but have no ini file, so calling
        # 'get_comic_book' on one raises TitleNotFoundError. They must be skipped.
        db = _make_db()
        titles = [("Comics and Stories #178 Cover", MagicMock()), (self.TITLE_A, MagicMock())]
        db.get_all_titles_in_fantagraphics_volumes.return_value = titles
        db.get_comic_book.return_value = mock_comic_book()
        srce_dest = _make_srce_dest_pages(["page-001"], [3])

        with patch.object(
            comics_helpers_module, "get_sorted_srce_and_dest_pages", return_value=srce_dest
        ):
            title, page_num = get_title_from_volume_page(db, 17, "page-001")

        assert title == self.TITLE_A
        assert page_num == 3
        db.get_comic_book.assert_called_once_with(self.TITLE_A)

    def test_one_pager_numeric_page_short_circuits(self) -> None:
        # "If the Hat Fits" is a one-pager at volume 5, fanta page 123 -> comic page 2.
        db = _make_db()

        title, page_num = get_title_from_volume_page(db, 5, "123")

        assert title == "If the Hat Fits"
        assert page_num == 2
        db.get_all_titles_in_fantagraphics_volumes.assert_not_called()


# ---------------------------------------------------------------------------
# draw_panel_bounds_on_image
# ---------------------------------------------------------------------------


def _outlined(panel_num: int, outline: list[tuple[int, int]]) -> PanelBox:
    """Make a panel with an outline, its box the rectangle round it."""
    xs, ys = [x for x, _ in outline], [y for _, y in outline]
    box = make_panel_box(panel_num, min(xs), min(ys), max(xs), max(ys))
    return dataclasses.replace(box, outline=tuple(outline))


class TestDrawPanelBoundsOnImageWithOutlines:
    """Pixel checks on a white page: an L-shaped panel with an ordinary one in its corner.

    The L runs across the top of a 600x600 page and down its right side. Its box is the
    whole page, so the box's bottom left corner is far from the L itself.
    """

    WHITE = (255, 255, 255)
    GREEN = (0, 128, 0)  # the default bounds colour
    BLUE = (0, 90, 255)  # the box round an outlined panel
    RED = (255, 0, 0)  # the numbers

    L_SHAPE: ClassVar = [(0, 0), (599, 0), (599, 599), (400, 599), (400, 200), (0, 200)]
    ON_THE_LS_INNER_EDGE = (200, 197)  # its lower edge, far from either number
    ON_THE_LS_BOX_ONLY = (1, 400)  # the box's left side, well below the L
    IN_THE_CORNER = (20, 260, 360, 580)

    def _page(self) -> PagePanelBoxes:
        panels = [_outlined(1, self.L_SHAPE), make_panel_box(2, *self.IN_THE_CORNER)]
        overall = make_panel_box(0, 0, 0, 599, 599)
        return make_page_panel_boxes(panels, overall, page_width=600, page_height=600)

    def _drawn(self, bounds_color: tuple[int, int, int, int] = (0, 128, 0, 255)) -> Image.Image:
        image = Image.new("RGB", (600, 600), "white")
        draw_panel_bounds_on_image(
            image, self._page(), bounds_color=bounds_color, include_overall_bound=False
        )
        return image

    @staticmethod
    def _red_pixels(image: Image.Image, box: tuple[int, int, int, int]) -> int:
        x0, y0, x1, y1 = box
        return sum(
            image.getpixel((x, y)) == (255, 0, 0) for x in range(x0, x1) for y in range(y0, y1)
        )

    def test_the_outline_is_drawn_heavily_in_the_bounds_colour(self) -> None:
        assert self._drawn().getpixel(self.ON_THE_LS_INNER_EDGE) == self.GREEN

    def test_its_box_is_drawn_thinly_in_another_colour(self) -> None:
        image = self._drawn()

        assert image.getpixel(self.ON_THE_LS_BOX_ONLY) == self.BLUE
        # Thin: three pixels in from the page's edge there is paper again.
        assert image.getpixel((self.ON_THE_LS_BOX_ONLY[0] + 3, 400)) == self.WHITE

    def test_the_bounds_colour_is_for_the_outline_and_not_for_its_box(self) -> None:
        image = self._drawn(bounds_color=(128, 0, 128, 255))

        assert image.getpixel(self.ON_THE_LS_INNER_EDGE) == (128, 0, 128)
        assert image.getpixel(self.ON_THE_LS_BOX_ONLY) == self.BLUE

    def test_the_ordinary_panel_beside_it_is_drawn_as_its_box(self) -> None:
        image = self._drawn()
        x0, y0, x1, _y1 = self.IN_THE_CORNER

        assert image.getpixel((x0 + 100, y0 + 5)) == self.GREEN
        # And numbered where an ordinary panel always was: in its top right corner.
        assert self._red_pixels(image, (x1 - 80, y0 + 20, x1, y0 + 120)) > 0

    def test_an_outline_is_not_drawn_over_by_another_panels_thin_box(self) -> None:
        """The L's box crosses the corner panel; the corner panel's own box wins there."""
        x0, y0, _x1, _y1 = self.IN_THE_CORNER

        assert self._drawn().getpixel((x0 + 2, y0 + 100)) == self.GREEN

    def test_the_number_of_an_outlined_panel_is_inside_its_outline(self) -> None:
        image = self._drawn()

        # In the L's top right, and nowhere in the notch its box also covers.
        assert self._red_pixels(image, (400, 10, 590, 190)) > 0
        assert self._red_pixels(image, (10, 210, 390, 250)) == 0

    def test_a_number_at_an_apex_is_moved_in_until_it_fits(self) -> None:
        """Two slanted edges meeting top right: the box's corner there is on the gutter."""
        triangle = [(20, 580), (580, 20), (580, 580)]
        page = make_page_panel_boxes(
            [_outlined(1, triangle)],
            make_panel_box(0, 0, 0, 599, 599),
            page_width=600,
            page_height=600,
        )
        image = Image.new("RGB", (600, 600), "white")

        draw_panel_bounds_on_image(image, page, include_overall_bound=False)

        red = [(x, y) for x in range(600) for y in range(600) if image.getpixel((x, y)) == self.RED]
        assert red
        # Every pixel of the number is below the slanted edge, which is the line x + y = 600.
        assert all(x + y > 600 for x, y in red)

    def test_a_panel_too_thin_for_its_number_still_gets_one(self) -> None:
        sliver = [(100, 100), (500, 100), (500, 110), (100, 110)]
        page = make_page_panel_boxes(
            [_outlined(7, sliver)],
            make_panel_box(0, 0, 0, 599, 599),
            page_width=600,
            page_height=600,
        )
        image = Image.new("RGB", (600, 600), "white")

        draw_panel_bounds_on_image(image, page, include_overall_bound=False)

        assert self._red_pixels(image, (200, 50, 400, 160)) > 0


class TestDrawPanelBoundsOnImage:
    """Pixel checks on a white page.

    The panel number is drawn as 80px red text from ``(x1 - 80, y0 + 20)``, so the
    sampled pixels keep clear of that strip: the panel corner sits above it and the
    page edge to its left.
    """

    WHITE = (255, 255, 255)
    GREEN = (0, 128, 0)  # the default bounds colour
    RED = (255, 0, 0)  # the overall bound's colour
    PANEL = (40, 20, 90, 80)
    PANEL_CORNER = (85, 25)  # inside the panel outline (width 10), clear of the text
    PANEL_INTERIOR = (70, 30)
    PAGE_EDGE = (0, 100)  # on the overall bound's outline (width 2)

    @staticmethod
    def _make_page_panel_boxes(panels: list[PanelBox], overall: PanelBox) -> PagePanelBoxes:
        return make_page_panel_boxes(panels, overall, page_width=100, page_height=200)

    def _one_panel_page(self) -> PagePanelBoxes:
        panel = make_panel_box(1, *self.PANEL)
        overall = make_panel_box(0, 0, 0, 100, 200)
        return self._make_page_panel_boxes([panel], overall)

    @staticmethod
    def _white_page() -> Image.Image:
        return Image.new("RGB", (100, 200), "white")

    def test_no_panels_draws_only_the_overall_bound(self) -> None:
        image = self._white_page()
        ppb = self._make_page_panel_boxes([], make_panel_box(0, 0, 0, 100, 200))

        assert draw_panel_bounds_on_image(image, ppb) is True

        assert image.getpixel(self.PAGE_EDGE) == self.RED
        assert image.getpixel(self.PANEL_INTERIOR) == self.WHITE

    def test_panel_outline_in_the_default_colour(self) -> None:
        image = self._white_page()

        draw_panel_bounds_on_image(image, self._one_panel_page())

        assert image.getpixel(self.PANEL_CORNER) == self.GREEN
        assert image.getpixel(self.PANEL_INTERIOR) == self.WHITE
        assert image.getpixel(self.PAGE_EDGE) == self.RED

    def test_bounds_color_is_used_for_the_panel_outline(self) -> None:
        image = self._white_page()

        draw_panel_bounds_on_image(image, self._one_panel_page(), bounds_color=(0, 0, 255, 255))

        assert image.getpixel(self.PANEL_CORNER) == (0, 0, 255)

    def test_include_overall_bound_false_leaves_the_page_edge(self) -> None:
        image = self._white_page()

        draw_panel_bounds_on_image(image, self._one_panel_page(), include_overall_bound=False)

        assert image.getpixel(self.PAGE_EDGE) == self.WHITE
        assert image.getpixel(self.PANEL_CORNER) == self.GREEN

    def test_every_panel_is_outlined(self) -> None:
        image = Image.new("RGB", (200, 400), "white")
        panels = [
            make_panel_box(1, 0, 0, 100, 200),
            make_panel_box(2, 100, 200, 200, 400),
        ]
        overall = make_panel_box(0, 0, 0, 200, 400)
        ppb = make_page_panel_boxes(panels, overall, page_width=200, page_height=400)

        draw_panel_bounds_on_image(image, ppb)

        assert image.getpixel((95, 5)) == self.GREEN  # panel 1's top-right corner
        assert image.getpixel((195, 205)) == self.GREEN  # panel 2's top-right corner
        assert image.getpixel((150, 100)) == self.WHITE  # in no panel


# ---------------------------------------------------------------------------
# get_volume_and_page
# ---------------------------------------------------------------------------


def _mock_body_page(filename: str) -> MagicMock:
    return MagicMock(page_filenames=filename, page_type=PageType.BODY)


class TestGetVolumeAndPage:
    TITLE = "Donald Duck Finds Pirate Gold"
    ONE_PAGER = ENUM_TO_STR_TITLE[ONE_PAGERS[0]]

    @staticmethod
    def _db_with_pages(volume: int, pages: list[str]) -> MagicMock:
        db = _make_db()
        comic = db.get_comic_book.return_value
        comic.get_fanta_volume.return_value = volume
        cover = MagicMock(page_filenames="001", page_type=PageType.FRONT)
        comic.page_images_in_order = [cover, *(_mock_body_page(p) for p in pages)]
        return db

    def test_no_page_given_is_the_first_body_page(self) -> None:
        db = self._db_with_pages(7, ["021", "022", "023"])
        assert get_volume_and_page(db, self.TITLE, "") == (7, "021")

    def test_a_page_counts_from_the_first_body_page(self) -> None:
        db = self._db_with_pages(7, ["021", "022", "023"])
        assert get_volume_and_page(db, self.TITLE, "3") == (7, "023")

    def test_a_page_past_the_story_is_an_error(self) -> None:
        db = self._db_with_pages(7, ["021", "022", "023"])
        with pytest.raises(RuntimeError, match=f'Page 4 not valid for "{self.TITLE}"'):
            get_volume_and_page(db, self.TITLE, "4")

    def test_page_zero_is_an_error(self) -> None:
        db = self._db_with_pages(7, ["021", "022", "023"])
        with pytest.raises(RuntimeError, match=f'Page 0 not valid for "{self.TITLE}"'):
            get_volume_and_page(db, self.TITLE, "0")

    def test_a_page_is_counted_along_body_pages_that_are_not_in_a_row(self) -> None:
        db = self._db_with_pages(4, ["193", "194", "227", "195"])
        assert get_volume_and_page(db, self.TITLE, "3") == (4, "227")
        assert get_volume_and_page(db, self.TITLE, "4") == (4, "195")

    def test_the_bill_collectors_pages_follow_its_ini(self) -> None:
        # The one story whose BODY pages are out of order, read from the real database.
        # Not for building: the volume's source directories exist only where the
        # Fantagraphics books are.
        db = ComicsDatabase(for_building_comics=False)
        pages = [get_volume_and_page(db, "The Bill Collectors", str(n))[1] for n in (2, 3, 4, 10)]
        assert pages == ["194", "227", "195", "201"]
        with pytest.raises(RuntimeError, match="Page 11 not valid"):
            get_volume_and_page(db, "The Bill Collectors", "11")

    def test_a_one_pager_comes_from_its_located_page(self) -> None:
        db = _make_db()
        with patch.object(
            comics_helpers_module, "get_one_pager_fanta_vol_and_page", return_value=(12, 45)
        ):
            assert get_volume_and_page(db, self.ONE_PAGER, "") == (12, "045")
        db.get_comic_book.assert_not_called()

    def test_a_one_pager_not_located_is_an_error(self) -> None:
        with (
            patch.object(
                comics_helpers_module,
                "get_one_pager_fanta_vol_and_page",
                return_value=(None, None),
            ),
            pytest.raises(RuntimeError, match="Could not find one-pager's volume and page"),
        ):
            get_volume_and_page(_make_db(), self.ONE_PAGER, "")


class TestGetTitleFromVolumePageSkipsOnePagers:
    def test_a_one_pager_in_the_volume_is_passed_over(self) -> None:
        """A page number that is no one-pager's goes on to search the stories."""
        one_pager = ENUM_TO_STR_TITLE[ONE_PAGERS[0]]
        db = _make_db()
        db.get_all_titles_in_fantagraphics_volumes.return_value = [
            (one_pager, MagicMock()),
            ("Donald Duck Finds Pirate Gold", MagicMock()),
        ]
        srce_dest = _make_srce_dest_pages(["999"], [3])

        with patch.object(
            comics_helpers_module, "get_sorted_srce_and_dest_pages", return_value=srce_dest
        ):
            assert get_title_from_volume_page(db, 1, "999") == ("Donald Duck Finds Pirate Gold", 3)

        db.get_comic_book.assert_called_once_with("Donald Duck Finds Pirate Gold")


# ---------------------------------------------------------------------------
# get_comic_titles
# ---------------------------------------------------------------------------


class TestGetComicTitles:
    def test_volume_and_title_together_are_refused(self) -> None:
        with pytest.raises(typer.BadParameter, match="mutually exclusive"):
            get_comic_titles("5", "Some Title")

    def test_neither_volume_nor_title_is_refused(self) -> None:
        with pytest.raises(typer.BadParameter, match="--volume and --title is required"):
            get_comic_titles("", "")

    def test_a_mistyped_title_is_a_bad_parameter_naming_the_closest(self) -> None:
        with pytest.raises(typer.BadParameter, match='Did you mean "Lost in the Andes!"'):
            get_comic_titles("", "Lost in the Andez")

    def test_an_issue_gives_its_story_title(self) -> None:
        _, titles = get_comic_titles("", "FC 9")
        assert titles == ["Donald Duck Finds Pirate Gold"]

    def test_a_volume_range_is_expanded(self) -> None:
        with (
            patch.object(comics_helpers_module, "ComicsDatabase") as database,
            patch.object(comics_helpers_module, "get_titles", return_value=["A", "B"]) as titles,
        ):
            db, found = get_comic_titles("5-7", "", exclude_non_comics=True)

        assert (db, found) == (database.return_value, ["A", "B"])
        titles.assert_called_once_with(
            database.return_value, [5, 6, 7], "", exclude_non_comics=True
        )


# ---------------------------------------------------------------------------
# validate_ini_files_against_barks_titles
# ---------------------------------------------------------------------------


class TestValidateIniFiles:
    @staticmethod
    def _run_with(tmp_path: Path, ini_name: str, title_line: str) -> None:
        (tmp_path / ini_name).write_text(f"[info]\n{title_line}\n", encoding="utf-8")
        db = _make_db()
        db.get_ini_filenames.return_value = [ini_name]
        db.get_story_titles_dir.return_value = tmp_path
        with patch.object(comics_helpers_module, "ComicsDatabase", return_value=db):
            validate_ini_files_against_barks_titles()

    def test_a_matching_or_empty_title_passes(self, tmp_path: Path) -> None:
        self._run_with(tmp_path, "Donald Duck Finds Pirate Gold.ini", "title =")
        self._run_with(tmp_path, "The Victory Garden.ini", "title = The Victory Garden")

    def test_an_ini_for_no_known_story_is_an_error(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match='Ini story title "No Such Story" not in'):
            self._run_with(tmp_path, "No Such Story.ini", "title =")

    def test_an_ini_with_no_title_key_does_not_borrow_the_last_files(self, tmp_path: Path) -> None:
        # One shared parser kept "The Victory Garden" for the second file, which was then
        # reported as naming another story.
        (tmp_path / "The Victory Garden.ini").write_text(
            "[info]\ntitle = The Victory Garden\n", encoding="utf-8"
        )
        (tmp_path / "Donald Duck Finds Pirate Gold.ini").write_text("[info]\n", encoding="utf-8")
        db = _make_db()
        db.get_ini_filenames.return_value = [
            "The Victory Garden.ini",
            "Donald Duck Finds Pirate Gold.ini",
        ]
        db.get_story_titles_dir.return_value = tmp_path
        with (
            patch.object(comics_helpers_module, "ComicsDatabase", return_value=db),
            pytest.raises(KeyError, match="title"),
        ):
            validate_ini_files_against_barks_titles()

    def test_an_ini_naming_another_title_is_an_error(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match='Ini title "The Victory Garden" != story title'):
            self._run_with(
                tmp_path, "Donald Duck Finds Pirate Gold.ini", "title = The Victory Garden"
            )
