# ruff: noqa: PLR2004, SLF001

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from barks_fantagraphics import comic_book as comic_book_module
from barks_fantagraphics import comic_book_info as cbi
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_book import (
    ComicBook,
    ComicBookDirs,
    FixesType,
    ModifiedType,
    _get_lookup_title,
    _get_pages_in_order,
    get_abbrev_jpg_page_list,
    get_abbrev_jpg_page_of_type_list,
    get_has_front,
    get_jpg_page_list,
    get_jpg_page_of_type_list,
    get_main_publication_info,
    get_num_splashes,
    get_page_num_str,
    get_page_str,
    get_story_files,
    get_story_files_of_page_type,
    get_total_num_pages,
)
from barks_fantagraphics.comic_book_info import ComicBookInfo
from barks_fantagraphics.comic_issues import Issues
from barks_fantagraphics.comics_consts import (
    BOUNDED_SUBDIR,
    IMAGES_SUBDIR,
    JSON_METADATA_FILENAME,
    THE_CHRONOLOGICAL_DIR,
    THE_COMICS_DIR,
    THE_YEARS_COMICS_DIR,
    PageType,
)
from barks_fantagraphics.fanta_comics_info import (
    FANTA_SOURCE_COMICS,
    FantaBook,
    FantaComicBookInfo,
)
from barks_fantagraphics.page_classes import OriginalPage
from comic_utils.panel_override_files import PanelOverrideFiles

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_fanta_book(volume: int = 1) -> FantaBook:
    return FantaBook(
        title="Carl Barks Vol 01",
        pub="Fantagraphics",
        volume=volume,
        year=2012,
        num_pages=280,
    )


def _make_comic_book_info(
    *,
    is_barks: bool = True,
    submitted_year: int = 1948,
) -> MagicMock:
    info = MagicMock()
    info.is_barks_title = is_barks
    info.submitted_day = 15
    info.submitted_month = 3
    info.submitted_year = submitted_year
    info.issue_name = 3  # index into ISSUE_NAME list → "Comics and Stories"
    info.issue_number = 91
    info.issue_month = 6
    info.issue_year = submitted_year
    info.get_formatted_title_from_issue_name.return_value = "FC #123"
    info.get_short_issue_title.return_value = "WDCS 91"
    return info


def _make_fanta_info(
    *,
    series_name: str = "WDCS",
    number_in_series: int = 1,
    chrono_number: int = 42,
    is_barks: bool = True,
    submitted_year: int = 1948,
    colorist: str = "Susan Daigle-Leach",
) -> FantaComicBookInfo:
    comic_book_info = _make_comic_book_info(
        is_barks=is_barks,
        submitted_year=submitted_year,
    )
    return FantaComicBookInfo(
        comic_book_info=comic_book_info,
        colorist=colorist,
        series_name=series_name,
        fantagraphics_volume="FANTA_01",
        number_in_series=number_in_series,
        fanta_chronological_number=chrono_number,
    )


def _make_dirs(base: Path = Path("/fake")) -> ComicBookDirs:
    return ComicBookDirs(
        srce_dir=base / "original",
        srce_upscayled_dir=base / "upscayled",
        srce_restored_dir=base / "restored",
        srce_restored_upscayled_dir=base / "restored-upscayled",
        srce_restored_svg_dir=base / "restored-svg",
        srce_restored_ocr_raw_dir=base / "ocr-raw",
        srce_restored_ocr_prelim_dir=base / "ocr-prelim",
        srce_restored_ocr_annotations_dir=base / "ocr-annotations",
        srce_fixes_dir=base / "fixes",
        srce_upscayled_fixes_dir=base / "upscayled-fixes",
        panel_segments_dir=base / "panel-segments",
    )


def _make_pages(*specs: tuple[str, PageType]) -> list[OriginalPage]:
    return [OriginalPage(page_filenames=s, page_type=t) for s, t in specs]


def _make_comic(
    *,
    title: str = "Test Title",
    issue_title: str = "",
    volume: int = 1,
    series_name: str = "WDCS",
    number_in_series: int = 1,
    chrono_number: int = 42,
    is_barks: bool = True,
    pages: list[OriginalPage] | None = None,
    base_dir: Path = Path("/fake"),
) -> ComicBook:
    if pages is None:
        pages = _make_pages(
            ("001", PageType.COVER),
            ("002", PageType.BODY),
            ("003", PageType.BODY),
        )
    assert pages is not None
    fanta_info = _make_fanta_info(
        series_name=series_name,
        number_in_series=number_in_series,
        chrono_number=chrono_number,
        is_barks=is_barks,
    )
    return ComicBook(
        ini_file=Path(f"/ini/{title}.ini"),
        title=title,
        title_font_file=Path("/fonts/test.ttf"),
        title_font_size=155,
        title_color=(214, 48, 39),
        byline="by",
        issue_title=issue_title,
        author_font_size=90,
        srce_dir_num_page_files=len(pages),
        dirs=_make_dirs(base_dir),
        intro_inset_file=Path("/insets/test.png"),
        config_page_images=pages,
        page_images_in_order=_get_pages_in_order(pages),
        publication_date="June 1948",
        extra_pub_info="",
        submitted_date="March 15, 1948",
        publication_text="Published in WDCS 91",
        fanta_book=_make_fanta_book(volume),
        fanta_info=fanta_info,
        solo_page_keys=frozenset(),
    )


# ---------------------------------------------------------------------------
# ComicBook properties
# ---------------------------------------------------------------------------


class TestComicBookProperties:
    def test_chronological_number(self) -> None:
        comic = _make_comic(chrono_number=99)
        assert comic.chronological_number == 99

    def test_submitted_year(self) -> None:
        comic = _make_comic()
        assert comic.submitted_year == 1948

    def test_series_name(self) -> None:
        comic = _make_comic(series_name="FC")
        assert comic.series_name == "FC"

    def test_number_in_series(self) -> None:
        comic = _make_comic(number_in_series=7)
        assert comic.number_in_series == 7

    def test_is_barks_title(self) -> None:
        comic = _make_comic(is_barks=True)
        assert comic.is_barks_title()

    def test_get_fanta_volume(self) -> None:
        comic = _make_comic(volume=5)
        assert comic.get_fanta_volume() == 5

    def test_get_ini_title(self) -> None:
        comic = _make_comic(title="The Victory Garden")
        assert comic.get_ini_title() == "The Victory Garden"

    def test_get_series_comic_title(self) -> None:
        comic = _make_comic(series_name="FC", number_in_series=12)
        assert comic.get_series_comic_title() == "FC 12"


class TestComicBookPostInit:
    def test_rejects_empty_series_name(self) -> None:
        with pytest.raises(AssertionError):
            _make_comic(series_name="")

    def test_rejects_zero_number_in_series(self) -> None:
        with pytest.raises(AssertionError):
            _make_comic(number_in_series=0)

    def test_rejects_barks_title_without_title(self) -> None:
        with pytest.raises(AssertionError):
            _make_comic(title="", is_barks=True)

    def test_non_barks_title_can_have_empty_title(self) -> None:
        comic = _make_comic(title="", is_barks=False, issue_title="FC #495")
        assert comic.title == ""


# ---------------------------------------------------------------------------
# Image directory methods
# ---------------------------------------------------------------------------


class TestImageDirMethods:
    def test_get_srce_image_dir(self) -> None:
        comic = _make_comic(base_dir=Path("/root"))
        assert comic.get_srce_image_dir() == Path("/root/original") / IMAGES_SUBDIR

    def test_get_srce_upscayled_image_dir(self) -> None:
        comic = _make_comic(base_dir=Path("/root"))
        assert comic.get_srce_upscayled_image_dir() == Path("/root/upscayled") / IMAGES_SUBDIR

    def test_get_srce_restored_image_dir(self) -> None:
        comic = _make_comic(base_dir=Path("/root"))
        assert comic.get_srce_restored_image_dir() == Path("/root/restored") / IMAGES_SUBDIR

    def test_get_srce_restored_upscayled_image_dir(self) -> None:
        comic = _make_comic(base_dir=Path("/root"))
        expected = Path("/root/restored-upscayled") / IMAGES_SUBDIR
        assert comic.get_srce_restored_upscayled_image_dir() == expected

    def test_get_srce_restored_svg_image_dir(self) -> None:
        comic = _make_comic(base_dir=Path("/root"))
        assert comic.get_srce_restored_svg_image_dir() == Path("/root/restored-svg") / IMAGES_SUBDIR

    def test_get_srce_original_fixes_image_dir(self) -> None:
        comic = _make_comic(base_dir=Path("/root"))
        assert comic.get_srce_original_fixes_image_dir() == Path("/root/fixes") / IMAGES_SUBDIR

    def test_get_srce_upscayled_fixes_image_dir(self) -> None:
        comic = _make_comic(base_dir=Path("/root"))
        expected = Path("/root/upscayled-fixes") / IMAGES_SUBDIR
        assert comic.get_srce_upscayled_fixes_image_dir() == expected

    def test_get_panel_override_files(self) -> None:
        comic = _make_comic(base_dir=Path("/root"))
        bounded_dir = Path("/root/fixes") / IMAGES_SUBDIR / BOUNDED_SUBDIR
        assert comic.get_panel_override_files(42) == PanelOverrideFiles(bounded_dir, "042")

    def test_a_staged_one_pagers_overrides_are_in_its_own_volume(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Collection page 500 is the first located one-pager, here volume 27 page 36."""
        monkeypatch.setattr(cbi, "ONE_PAGER_LOCATIONS", {Titles.SMALL_FRYERS: (27, 36, 0)})
        comic = _make_comic(volume=1, base_dir=Path("/root"))

        override_files = comic.get_panel_override_files(500)

        volume_dir = Path("/root") / FANTA_SOURCE_COMICS["FANTA_27"].title
        assert override_files == PanelOverrideFiles(
            volume_dir / IMAGES_SUBDIR / BOUNDED_SUBDIR, "036"
        )


# ---------------------------------------------------------------------------
# Story file path methods
# ---------------------------------------------------------------------------


class TestStoryFilePaths:
    def test_get_srce_original_story_file(self) -> None:
        comic = _make_comic()
        result = comic.get_srce_original_story_file("042")
        assert result == comic.get_srce_image_dir() / "042.jpg"

    def test_get_srce_upscayled_story_file(self) -> None:
        comic = _make_comic()
        result = comic.get_srce_upscayled_story_file("042")
        assert result == comic.get_srce_upscayled_image_dir() / "042.png"

    def test_get_srce_restored_upscayled_story_file(self) -> None:
        comic = _make_comic()
        result = comic.get_srce_restored_upscayled_story_file("042")
        assert result == comic.get_srce_restored_upscayled_image_dir() / "042.png"

    def test_get_srce_restored_svg_story_file(self) -> None:
        comic = _make_comic()
        result = comic.get_srce_restored_svg_story_file("042")
        assert result == comic.get_srce_restored_svg_image_dir() / "042.svg"

    def test_get_srce_upscayled_fixes_story_file(self) -> None:
        comic = _make_comic()
        result = comic.get_srce_upscayled_fixes_story_file("042")
        assert result == comic.get_srce_upscayled_fixes_image_dir() / "042.png"

    def test_get_srce_panel_segments_file(self) -> None:
        comic = _make_comic()
        result = comic.get_srce_panel_segments_file("042")
        assert result == comic.dirs.panel_segments_dir / "042.json"

    def test_get_srce_restored_ocr_raw_story_file(self) -> None:
        comic = _make_comic()
        easy, paddle = comic._get_srce_restored_ocr_raw_story_file("042")
        assert easy == comic.dirs.srce_restored_ocr_raw_dir / "042.easyocr.json"
        assert paddle == comic.dirs.srce_restored_ocr_raw_dir / "042.paddleocr.json"


# ---------------------------------------------------------------------------
# Story file list methods
# ---------------------------------------------------------------------------


class TestStoryFileLists:
    def test_get_srce_original_story_files_filters_by_page_type(self) -> None:
        comic = _make_comic()
        files = comic.get_srce_original_story_files([PageType.COVER])
        assert len(files) == 1
        assert files[0].name == "001.jpg"

    def test_get_srce_original_story_files_body_pages(self) -> None:
        comic = _make_comic()
        files = comic.get_srce_original_story_files([PageType.BODY])
        assert len(files) == 2

    def test_get_srce_upscayled_story_files(self) -> None:
        comic = _make_comic()
        files = comic.get_srce_upscayled_story_files([PageType.BODY])
        assert all(f.suffix == ".png" for f in files)

    def test_get_srce_panel_segments_files(self) -> None:
        comic = _make_comic()
        files = comic.get_srce_panel_segments_files([PageType.COVER, PageType.BODY])
        assert len(files) == 3
        assert all(f.suffix == ".json" for f in files)


# ---------------------------------------------------------------------------
# Original fixes story file (filesystem-dependent)
# ---------------------------------------------------------------------------


class TestGetSrceOriginalFixesStoryFile:
    def test_returns_png_when_no_jpg(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        # Neither file exists — returns png path by default
        result = comic.get_srce_original_fixes_story_file("042")
        assert result.suffix == ".png"

    def test_returns_jpg_when_it_exists(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        jpg_path = comic.get_srce_original_fixes_image_dir() / "042.jpg"
        jpg_path.parent.mkdir(parents=True, exist_ok=True)
        jpg_path.touch()
        result = comic.get_srce_original_fixes_story_file("042")
        assert result == jpg_path

    def test_raises_when_both_jpg_and_png_exist(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        img_dir = comic.get_srce_original_fixes_image_dir()
        img_dir.mkdir(parents=True, exist_ok=True)
        (img_dir / "042.jpg").touch()
        (img_dir / "042.png").touch()
        with pytest.raises(RuntimeError, match="Cannot have both"):
            comic.get_srce_original_fixes_story_file("042")


# ---------------------------------------------------------------------------
# _get_final_story_file
# ---------------------------------------------------------------------------


class TestGetFinalStoryFile:
    def test_returns_primary_when_fixes_not_found(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        primary = tmp_path / "primary.jpg"
        fixes = tmp_path / "fixes.png"
        # Neither exists — fixes_file.is_file() is False
        result, mod = comic._get_final_story_file(
            FixesType.ORIGINAL, "042", PageType.BODY, primary, fixes
        )
        assert result == primary
        assert mod == ModifiedType.ORIGINAL

    def test_returns_modified_when_both_exist_and_story_type(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        primary = tmp_path / "primary.jpg"
        fixes = tmp_path / "fixes.png"
        primary.touch()
        fixes.touch()
        result, mod = comic._get_final_story_file(
            FixesType.ORIGINAL, "042", PageType.BODY, primary, fixes
        )
        assert result == fixes
        assert mod == ModifiedType.MODIFIED

    def test_an_edited_special_case_may_be_a_non_story_page(self, tmp_path: Path) -> None:
        # Volume 16 page 209, the Happy New Year page, is in the table of special cases.
        comic = _make_comic(volume=16, base_dir=tmp_path)
        primary = tmp_path / "primary.jpg"
        fixes = tmp_path / "fixes.png"
        primary.touch()
        fixes.touch()
        result, mod = comic._get_final_story_file(
            FixesType.ORIGINAL, "209", PageType.SPLASH, primary, fixes
        )
        assert result == fixes
        assert mod == ModifiedType.MODIFIED

    def test_raises_when_edited_non_story_type(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        primary = tmp_path / "primary.jpg"
        fixes = tmp_path / "fixes.png"
        primary.touch()
        fixes.touch()
        with pytest.raises(RuntimeError, match="EDITED"):
            comic._get_final_story_file(FixesType.ORIGINAL, "042", PageType.SPLASH, primary, fixes)

    def test_returns_added_when_primary_missing_and_non_story_type(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        primary = tmp_path / "primary.jpg"
        fixes = tmp_path / "fixes.png"
        fixes.touch()
        # primary does NOT exist, non-story page type
        result, mod = comic._get_final_story_file(
            FixesType.ORIGINAL, "042", PageType.SPLASH, primary, fixes
        )
        assert result == fixes
        assert mod == ModifiedType.ADDED

    def test_raises_when_added_file_has_story_type(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        primary = tmp_path / "primary.jpg"
        fixes = tmp_path / "fixes.png"
        fixes.touch()
        with pytest.raises(RuntimeError, match="ADDED"):
            comic._get_final_story_file(FixesType.ORIGINAL, "042", PageType.BODY, primary, fixes)


# ---------------------------------------------------------------------------
# get_final_srce_story_file
# ---------------------------------------------------------------------------


class TestGetFinalSrceStoryFile:
    def test_title_page_returns_placeholder(self) -> None:
        comic = _make_comic()
        path, mod = comic.get_final_srce_story_file("001", PageType.TITLE)
        assert path == Path("TITLE PAGE")
        assert mod == ModifiedType.ORIGINAL

    def test_blank_page_returns_placeholder(self) -> None:
        comic = _make_comic()
        path, mod = comic.get_final_srce_story_file("001", PageType.BLANK_PAGE)
        assert path == Path("EMPTY PAGE")
        assert mod == ModifiedType.ORIGINAL

    def test_restorable_page_uses_restored_file(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        restored_file = comic._get_srce_restored_story_file("002")
        restored_file.parent.mkdir(parents=True, exist_ok=True)
        restored_file.touch()

        with patch.object(
            type(comic),
            "get_ini_title",
            return_value="Some Non-Hand-Restored Title",
        ):
            path, mod = comic.get_final_srce_story_file("002", PageType.BODY)
        assert path == restored_file
        assert mod == ModifiedType.ORIGINAL

    def test_restorable_page_raises_when_restored_missing(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        with (
            patch.object(
                type(comic),
                "get_ini_title",
                return_value="Some Non-Hand-Restored Title",
            ),
            pytest.raises(FileNotFoundError, match="Could not find restored"),
        ):
            comic.get_final_srce_story_file("002", PageType.BODY)

    def test_one_pager_collection_falls_back_to_fixes_file(self, tmp_path: Path) -> None:
        # An unrestored one-pager collection page uses its staged fixes file (the
        # original scan) instead of requiring a restored file.
        comic = _make_comic(base_dir=tmp_path)
        fixes_file = comic.get_srce_original_fixes_image_dir() / "002.jpg"
        fixes_file.parent.mkdir(parents=True, exist_ok=True)
        fixes_file.touch()

        with (
            patch.object(comic.fanta_info.comic_book_info, "title", Titles.ALL_ONE_PAGERS),
            patch.object(
                type(comic),
                "get_ini_title",
                return_value="Some Non-Hand-Restored Title",
            ),
        ):
            path, mod = comic.get_final_srce_story_file("002", PageType.BODY)
        assert path == fixes_file
        assert mod == ModifiedType.ADDED

    def test_one_pager_collection_raises_when_fixes_also_missing(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        with (
            patch.object(comic.fanta_info.comic_book_info, "title", Titles.ALL_ONE_PAGERS),
            patch.object(
                type(comic),
                "get_ini_title",
                return_value="Some Non-Hand-Restored Title",
            ),
            pytest.raises(FileNotFoundError, match="Could not find restored"),
        ):
            comic.get_final_srce_story_file("002", PageType.BODY)

    def test_covers_collection_falls_back_to_fixes_file(self, tmp_path: Path) -> None:
        # The "All Covers" collection uses the same staged-fixes fallback as the
        # one-pager collection.
        comic = _make_comic(base_dir=tmp_path)
        fixes_file = comic.get_srce_original_fixes_image_dir() / "002.jpg"
        fixes_file.parent.mkdir(parents=True, exist_ok=True)
        fixes_file.touch()

        with (
            patch.object(comic.fanta_info.comic_book_info, "title", Titles.ALL_COVERS),
            patch.object(
                type(comic),
                "get_ini_title",
                return_value="Some Non-Hand-Restored Title",
            ),
        ):
            path, mod = comic.get_final_srce_story_file("002", PageType.BODY)
        assert path == fixes_file
        assert mod == ModifiedType.ADDED

    def test_restorable_page_raises_when_jpg_found(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        jpg_file = comic.get_srce_restored_image_dir() / "002.jpg"
        jpg_file.parent.mkdir(parents=True, exist_ok=True)
        jpg_file.touch()

        with (
            patch.object(
                type(comic),
                "get_ini_title",
                return_value="Some Non-Hand-Restored Title",
            ),
            pytest.raises(RuntimeError, match="should be png not jpg"),
        ):
            comic.get_final_srce_story_file("002", PageType.BODY)


# ---------------------------------------------------------------------------
# is_fixes_special_case / is_fixes_special_case_added
# ---------------------------------------------------------------------------


class TestFixesSpecialCases:
    """Which volume and page may break each rule: (volume, page, edited, added)."""

    @pytest.mark.parametrize(
        ("volume", "page_num", "edited", "added"),
        [
            pytest.param(16, "209", True, False, id="the Happy New Year page"),
            pytest.param(4, "227", True, True, id="the restored Bill Collectors page"),
            pytest.param(7, "240", False, True, id="copied from volume 8"),
            pytest.param(7, "241", False, True, id="copied from volume 8, the next"),
            pytest.param(16, "235", False, True, id="copied from volume 14"),
            pytest.param(28, "207", False, True, id="a cover restored from another image"),
            pytest.param(1, "268", False, True, id="volume 1's added title page"),
            *[
                pytest.param(2, str(page), False, True, id=f"volume 2's added page {page}")
                for page in range(252, 262)
            ],
            *[
                pytest.param(7, str(page), False, True, id=f"volume 7's added page {page}")
                for page in range(260, 267)
            ],
            pytest.param(1, "001", False, False, id="an ordinary page"),
            pytest.param(16, "227", False, False, id="a special page number in another volume"),
            pytest.param(2, "262", False, False, id="one past volume 2's added pages"),
        ],
    )
    def test_a_page_is_special_only_where_listed(
        self, volume: int, page_num: str, edited: bool, added: bool
    ) -> None:
        assert ComicBook.is_fixes_special_case(volume, page_num) is edited
        assert ComicBook.is_fixes_special_case_added(volume, page_num) is added


class TestIsEditedFixesSpecialCase:
    def test_vol16_page_209(self) -> None:
        comic = _make_comic(volume=16)
        assert comic._is_edited_fixes_special_case("209")

    def test_vol4_page_227_comes_from_the_table(self) -> None:
        comic = _make_comic(volume=4)
        assert comic._is_edited_fixes_special_case("227")

    def test_the_page_of_another_volume_is_not_special(self) -> None:
        assert not _make_comic(volume=4)._is_edited_fixes_special_case("209")
        assert not _make_comic(volume=16)._is_edited_fixes_special_case("227")

    def test_not_special(self) -> None:
        comic = _make_comic(volume=1)
        assert not comic._is_edited_fixes_special_case("001")


class TestIsAddedFixesSpecialCase:
    def test_delegates_to_static(self) -> None:
        comic = _make_comic(volume=7)
        assert comic._is_added_fixes_special_case("240", PageType.BODY)

    def test_censored_title_body_page(self) -> None:
        comic = _make_comic()
        with patch.object(
            type(comic),
            "get_ini_title",
            return_value="Good Deeds",
        ):
            assert comic._is_added_fixes_special_case("999", PageType.BODY)

    def test_censored_title_non_body_page(self) -> None:
        comic = _make_comic()
        with patch.object(
            type(comic),
            "get_ini_title",
            return_value="Good Deeds",
        ):
            assert not comic._is_added_fixes_special_case("999", PageType.COVER)


class TestIsHandRestored:
    def test_vol4_page_227_is_hand_restored(self) -> None:
        comic = _make_comic(volume=4)
        assert comic.is_hand_restored("227")

    def test_another_page_of_the_same_volume_is_not(self) -> None:
        comic = _make_comic(volume=4)
        assert not comic.is_hand_restored("226")

    def test_the_same_page_number_in_another_volume_is_not(self) -> None:
        """The pair is the key, not the page number on its own."""
        comic = _make_comic(volume=5)
        assert not comic.is_hand_restored("227")

    def test_every_page_of_a_hand_restored_title_is(self) -> None:
        comic = _make_comic(volume=1)
        with patch.object(type(comic), "get_ini_title", return_value="Good Deeds"):
            assert comic.is_hand_restored("258")
            assert comic.is_hand_restored("267")

    def test_a_censored_title_that_is_not_hand_restored_is_not(self) -> None:
        """CENSORED_TITLES is a longer list than HAND_RESTORED_TITLES."""
        comic = _make_comic(volume=1)
        with patch.object(type(comic), "get_ini_title", return_value="The Milkman"):
            assert not comic.is_hand_restored("258")

    def test_an_ordinary_title_is_not(self) -> None:
        comic = _make_comic(volume=1)
        assert not comic.is_hand_restored("001")

    def test_a_title_whose_filename_drops_a_character_is_still_matched(self) -> None:
        # The ini of "Fun? What's That?" is named without the "?"s.
        comic = _make_comic(title="Fun What's That", volume=1)
        assert comic.get_ini_title() == "Fun What's That"
        assert comic.get_title_str() == "Fun? What's That?"
        assert comic.get_title_enum() == Titles.FUN_WHATS_THAT
        with patch.object(comic_book_module, "HAND_RESTORED_TITLES", ["Fun? What's That?"]):
            assert comic.is_hand_restored("001")
        with patch.object(comic_book_module, "CENSORED_TITLES", ["Fun? What's That?"]):
            assert comic._is_added_fixes_special_case("001", PageType.BODY)
            assert not comic._is_added_fixes_special_case("001", PageType.COVER)

    def test_an_ordinary_title_is_its_own_title_str(self) -> None:
        assert _make_comic(title="Good Deeds").get_title_str() == "Good Deeds"


# ---------------------------------------------------------------------------
# get_comic_title / get_comic_issue_title / get_title_with_issue_num
# ---------------------------------------------------------------------------


class TestTitleMethods:
    def test_get_comic_title_uses_title_when_set(self) -> None:
        comic = _make_comic(title="Lost in the Andes")
        assert comic.get_comic_title() == "Lost in the Andes"

    def test_get_comic_title_falls_back_to_issue_title(self) -> None:
        comic = _make_comic(title="", issue_title="FC #495", is_barks=False)
        assert comic.get_comic_title() == "FC #495"

    def test_get_comic_title_falls_back_to_formatted(self) -> None:
        comic = _make_comic(title="", issue_title="", is_barks=False)
        assert comic.get_comic_title() == "FC #123"

    def test_get_comic_issue_title(self) -> None:
        comic = _make_comic()
        # get_short_issue_title delegates to comic_book_info mock
        assert comic.get_comic_issue_title() == "WDCS 91"


# ---------------------------------------------------------------------------
# Destination path methods
# ---------------------------------------------------------------------------


class TestDestPaths:
    def test_get_dest_image_dir(self) -> None:
        comic = _make_comic()
        result = comic.get_dest_image_dir()
        assert result.name == IMAGES_SUBDIR

    def test_get_metadata_filepath(self) -> None:
        comic = _make_comic()
        result = comic.get_metadata_filepath()
        assert result.name == JSON_METADATA_FILENAME

    def test_get_dest_comic_zip_filename(self) -> None:
        comic = _make_comic(title="Test")
        result = comic.get_dest_comic_zip_filename()
        assert result.endswith(".cbz")


# ---------------------------------------------------------------------------
# Module-level functions
# ---------------------------------------------------------------------------


class TestGetLookupTitle:
    def test_uses_title_when_non_empty(self) -> None:
        result = _get_lookup_title("Lost in the Andes", "file_title")
        assert "Lost" in result

    def test_uses_file_title_when_title_empty(self) -> None:
        result = _get_lookup_title("", "file_title")
        assert result == "file_title"

    def test_asserts_on_both_empty(self) -> None:
        with pytest.raises(AssertionError):
            _get_lookup_title("", "")


class TestGetPagesInOrder:
    def test_single_page(self) -> None:
        pages = _make_pages(("042", PageType.BODY))
        result = _get_pages_in_order(pages)
        assert len(result) == 1
        assert result[0].page_filenames == "042"

    def test_range_expansion(self) -> None:
        pages = _make_pages(("10-13", PageType.BODY))
        result = _get_pages_in_order(pages)
        assert len(result) == 4
        assert [p.page_filenames for p in result] == ["010", "011", "012", "013"]
        assert all(p.page_type == PageType.BODY for p in result)

    def test_mixed_single_and_range(self) -> None:
        pages = _make_pages(
            ("001", PageType.COVER),
            ("2-4", PageType.BODY),
            ("005", PageType.BACK_MATTER),
        )
        result = _get_pages_in_order(pages)
        assert len(result) == 5

    def test_a_range_of_one_page_is_that_page(self) -> None:
        result = _get_pages_in_order(_make_pages(("7-7", PageType.BODY)))
        assert [p.page_filenames for p in result] == ["007"]

    def test_a_range_running_backwards_is_an_error(self) -> None:
        with pytest.raises(ValueError, match='Page range "120-110" runs backwards'):
            _get_pages_in_order(_make_pages(("120-110", PageType.BODY)))


class TestGetPageStr:
    def test_zero_pads_to_three(self) -> None:
        assert get_page_str(1) == "001"
        assert get_page_str(42) == "042"
        assert get_page_str(999) == "999"

    def test_four_digits(self) -> None:
        assert get_page_str(1000) == "1000"


class TestGetPageNumStr:
    def test_returns_stem(self) -> None:
        assert get_page_num_str(Path("042.jpg")) == "042"
        assert get_page_num_str(Path("/some/dir/page.png")) == "page"


class TestGetStoryFiles:
    def test_returns_correct_paths(self) -> None:
        comic = _make_comic()
        image_dir = Path("/out")
        files = get_story_files(image_dir, comic, ".png")
        # COVER + 2 BODY = 3 story pages
        assert len(files) == 3
        assert files[0] == Path("/out/001.png")


class TestGetStoryFilesOfPageType:
    def test_filters_by_type(self) -> None:
        comic = _make_comic()
        files = get_story_files_of_page_type(Path("/out"), comic, ".png", [PageType.COVER])
        assert len(files) == 1


class TestPageListFunctions:
    def test_get_abbrev_jpg_page_list(self) -> None:
        comic = _make_comic()
        result = get_abbrev_jpg_page_list(comic)
        assert result == ["001", "002", "003"]

    def test_get_abbrev_jpg_page_of_type_list(self) -> None:
        comic = _make_comic()
        result = get_abbrev_jpg_page_of_type_list(comic, [PageType.COVER])
        assert result == ["001"]

    def test_get_jpg_page_list(self) -> None:
        comic = _make_comic()
        result = get_jpg_page_list(comic)
        assert result == ["001", "002", "003"]

    def test_get_jpg_page_of_type_list(self) -> None:
        comic = _make_comic()
        result = get_jpg_page_of_type_list(comic, [PageType.BODY])
        assert result == ["002", "003"]


class TestGetHasFront:
    def test_true_when_first_page_is_front(self) -> None:
        pages = _make_pages(
            ("001", PageType.FRONT),
            ("002", PageType.BODY),
        )
        comic = _make_comic(pages=pages)
        assert get_has_front(comic)

    def test_false_when_first_page_is_not_front(self) -> None:
        comic = _make_comic()
        assert not get_has_front(comic)


class TestGetNumSplashes:
    def test_counts_splash_pages(self) -> None:
        pages = _make_pages(
            ("001", PageType.SPLASH),
            ("002", PageType.SPLASH),
            ("003", PageType.BODY),
        )
        comic = _make_comic(pages=pages)
        assert get_num_splashes(comic) == 2

    def test_zero_splashes(self) -> None:
        comic = _make_comic()
        assert get_num_splashes(comic) == 0


class TestGetTotalNumPages:
    def test_counts_all_pages(self) -> None:
        comic = _make_comic()
        assert get_total_num_pages(comic) == 3


# ---------------------------------------------------------------------------
# get_main_publication_info
# ---------------------------------------------------------------------------


class TestGetMainPublicationInfo:
    """The whole text of each form, from a real `ComicBookInfo` in a volume 7 of 2012."""

    FIRST_PUBLISHED = "Comics and Stories #91, June 1948"
    SUBMITTED = "Submitted to Western Publishing on March 15th, 1947\n"

    @staticmethod
    def _publication_info(file_title: str) -> str:
        comic_book_info = ComicBookInfo(
            title=Titles.LOST_IN_THE_ANDES,
            is_barks_title=True,
            issue_name=Issues.CS,
            issue_number=91,
            issue_month=6,
            issue_year=1948,
            submitted_day=15,
            submitted_month=3,
            submitted_year=1947,
        )
        fanta_info = FantaComicBookInfo(
            comic_book_info=comic_book_info,
            colorist="Susan Daigle-Leach",
            series_name="WDCS",
            fantagraphics_volume="FANTA_07",
            number_in_series=1,
            fanta_chronological_number=42,
        )
        fanta_book = FantaBook(
            title="Carl Barks Vol 07", pub="Fantagraphics", volume=7, year=2012, num_pages=280
        )
        return get_main_publication_info(file_title, fanta_info, fanta_book)

    def test_a_regular_title(self) -> None:
        assert self._publication_info("Regular Title") == (
            f"First published in {self.FIRST_PUBLISHED}\n"
            f"{self.SUBMITTED}"
            "\n"
            "This edition published in Fantagraphics CBDL, Volume 7, 2012\n"
            "Color restoration by Susan Daigle-Leach"
        )

    def test_silent_night_says_it_was_rejected(self) -> None:
        assert self._publication_info("Silent Night") == (
            "(*) Rejected by Western editors in 1945, this story was originally\n"
            f" intended for publication in {self.FIRST_PUBLISHED}\n"
            f"{self.SUBMITTED}"
        )

    def test_the_milkman_says_it_was_rejected_and_names_the_colorist(self) -> None:
        assert self._publication_info("The Milkman") == (
            "(*) Rejected by Western editors in 1957, this story was originally\n"
            f" intended for publication in {self.FIRST_PUBLISHED}\n"
            f"{self.SUBMITTED}"
            "\n"
            "Color restoration by Susan Daigle-Leach"
        )

    def test_good_deeds_has_no_fantagraphics_edition(self) -> None:
        assert self._publication_info("Good Deeds") == (
            f"First published in {self.FIRST_PUBLISHED}\n{self.SUBMITTED}"
        )


# ---------------------------------------------------------------------------
# get_final_fixes_panel_bounds_file
# ---------------------------------------------------------------------------


class TestGetFinalFixesPanelBoundsFile:
    def test_returns_none_when_missing(self) -> None:
        comic = _make_comic()
        assert comic.get_final_fixes_panel_bounds_file(42) is None

    def test_returns_path_when_exists(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        bounds_dir = comic.get_panel_override_files(42).bounded_dir
        bounds_dir.mkdir(parents=True, exist_ok=True)
        bounds_file = bounds_dir / "042.jpg"
        bounds_file.touch()
        result = comic.get_final_fixes_panel_bounds_file(42)
        assert result == bounds_file


# ---------------------------------------------------------------------------
# get_story_file_sources
# ---------------------------------------------------------------------------


class TestGetStoryFileSources:
    def test_empty_when_no_files_exist(self) -> None:
        comic = _make_comic()
        sources = comic.get_story_file_sources("042")
        assert sources == []

    def test_includes_restored_when_exists(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        restored = comic._get_srce_restored_story_file("042")
        restored.parent.mkdir(parents=True, exist_ok=True)
        restored.touch()
        sources = comic.get_story_file_sources("042")
        assert restored in sources

    def test_includes_original_when_exists(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        original = comic.get_srce_original_story_file("042")
        original.parent.mkdir(parents=True, exist_ok=True)
        original.touch()
        sources = comic.get_story_file_sources("042")
        assert original in sources

    def test_prefers_fixes_over_original(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        original = comic.get_srce_original_story_file("042")
        original.parent.mkdir(parents=True, exist_ok=True)
        original.touch()
        # Create a png fixes file
        fixes_dir = comic.get_srce_original_fixes_image_dir()
        fixes_dir.mkdir(parents=True, exist_ok=True)
        fixes_file = fixes_dir / "042.png"
        fixes_file.touch()
        sources = comic.get_story_file_sources("042")
        assert fixes_file in sources
        assert original not in sources


# ---------------------------------------------------------------------------
# The build pipeline's file lookups (barks-comic-building and barks-ocr call these)
# ---------------------------------------------------------------------------


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    return path


class TestPipelineStoryFileLists:
    def test_restored_upscayled_and_svg_lists_hold_the_body_pages(self) -> None:
        comic = _make_comic()
        body = [PageType.BODY]
        assert comic.get_srce_restored_story_files(body) == [
            comic.get_srce_restored_image_dir() / f"{p}.png" for p in ("002", "003")
        ]
        assert comic.get_srce_restored_upscayled_story_files(body) == [
            comic.get_srce_restored_upscayled_story_file(p) for p in ("002", "003")
        ]
        assert comic.get_srce_restored_svg_story_files(body) == [
            comic.get_srce_restored_svg_story_file(p) for p in ("002", "003")
        ]

    def test_the_ocr_raw_files_come_in_easyocr_and_paddleocr_pairs(self) -> None:
        comic = _make_comic()
        (cover,) = comic.get_srce_restored_ocr_raw_story_files([PageType.COVER])
        assert cover == comic._get_srce_restored_ocr_raw_story_file("001")

    def test_an_svg_page_renders_to_a_png_beside_it(self) -> None:
        comic = _make_comic()
        png = comic.get_srce_restored_svg_png_story_file("042")
        assert png == comic.get_srce_restored_svg_image_dir() / "042.svg.png"

    def test_the_ocr_prelim_and_annotation_files_are_in_their_dirs(self) -> None:
        comic = _make_comic()
        groups = comic.get_ocr_prelim_groups_json_file("042", "easyocr")
        annotated = comic.get_ocr_prelim_annotated_file("042", "easyocr")
        boxes = comic.get_ocr_boxes_annotated_file("042", "easyocr")
        assert groups.parent == comic.dirs.srce_restored_ocr_prelim_dir
        assert annotated.parent == boxes.parent == comic.dirs.srce_restored_ocr_annotations_dir
        assert len({groups.name, annotated.name, boxes.name}) == 3
        assert all(
            f.name.startswith("042") and "easyocr" in f.name for f in (groups, annotated, boxes)
        )

    def test_the_final_lists_carry_each_pages_modification(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        _touch(comic.get_srce_original_story_file("001"))
        cover = [PageType.COVER]
        original = comic.get_srce_original_story_file("001")
        assert comic.get_final_srce_original_story_files(cover) == [
            (original, ModifiedType.ORIGINAL)
        ]
        assert comic.get_final_srce_upscayled_story_files(cover) == [
            (comic.get_srce_upscayled_story_file("001"), ModifiedType.ORIGINAL)
        ]
        assert comic.get_final_srce_story_files(cover) == [(original, ModifiedType.ORIGINAL)]


class TestGetFinalSrceUpscayledStoryFile:
    def test_without_a_fix_it_is_the_upscayled_file(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        assert comic.get_final_srce_upscayled_story_file("002", PageType.BODY) == (
            comic.get_srce_upscayled_story_file("002"),
            ModifiedType.ORIGINAL,
        )

    def test_a_jpg_fix_is_refused(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        _touch(comic.get_srce_upscayled_fixes_image_dir() / "002.jpg")
        with pytest.raises(RuntimeError, match=r"must be \.png not \.jpg"):
            comic.get_final_srce_upscayled_story_file("002", PageType.BODY)

    def test_a_png_fix_of_an_original_page_is_the_modified_file(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        _touch(comic.get_srce_original_story_file("002"))
        fix = _touch(comic.get_srce_upscayled_fixes_story_file("002"))
        assert comic.get_final_srce_upscayled_story_file("002", PageType.BODY) == (
            fix,
            ModifiedType.MODIFIED,
        )

    def test_a_fix_beside_an_upscayled_file_is_refused(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        _touch(comic.get_srce_original_story_file("002"))
        _touch(comic.get_srce_upscayled_fixes_story_file("002"))
        _touch(comic.get_srce_upscayled_story_file("002"))
        with pytest.raises(RuntimeError, match="Cannot have an upscayled file and a fixes file"):
            comic.get_final_srce_upscayled_story_file("002", PageType.BODY)


class TestGetFinalSrceStoryFileForACover:
    """A page type that is never restored (a cover) is read from its original scan."""

    def test_the_original_scan(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        original = _touch(comic.get_srce_original_story_file("001"))
        assert comic.get_final_srce_story_file("001", PageType.COVER) == (
            original,
            ModifiedType.ORIGINAL,
        )

    def test_no_scan_at_all_is_an_error(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        with pytest.raises(FileNotFoundError, match="Could not find source file"):
            comic.get_final_srce_story_file("001", PageType.COVER)


class TestStoryFileSources:
    def test_an_upscayled_fix_stands_for_the_upscayled_file(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        _touch(comic.get_srce_upscayled_story_file("002"))
        fix = _touch(comic.get_srce_upscayled_fixes_story_file("002"))
        assert comic.get_story_file_sources("002") == [fix]

    def test_without_a_fix_the_upscayled_file_is_a_source(self, tmp_path: Path) -> None:
        comic = _make_comic(base_dir=tmp_path)
        upscayled = _touch(comic.get_srce_upscayled_story_file("002"))
        assert comic.get_story_file_sources("002") == [upscayled]


class TestPanelFixes:
    @pytest.mark.parametrize(
        ("lookup", "suffix"),
        [
            ("get_final_fixes_overall_panel_bounds_file", "-overall-bounds-only.jpg"),
            ("get_final_fixes_panel_order_file", "-panel-order.json"),
            ("get_final_fixes_panel_outlines_file", "-outlines.json"),
        ],
    )
    def test_a_fix_is_found_only_when_it_is_there(
        self, tmp_path: Path, lookup: str, suffix: str
    ) -> None:
        comic = _make_comic(base_dir=tmp_path)
        assert getattr(comic, lookup)(7) is None
        fix = _touch(comic.get_panel_override_files(7).bounded_dir / f"007{suffix}")
        assert getattr(comic, lookup)(7) == fix


class TestDestZipPaths:
    def test_the_zip_and_its_series_and_year_symlinks(self) -> None:
        comic = _make_comic(series_name="WDCS", number_in_series=7)
        zip_name = comic.get_dest_comic_zip_filename()
        assert zip_name.endswith(".cbz")
        assert comic.get_dest_comic_zip() == THE_CHRONOLOGICAL_DIR / zip_name
        assert comic.get_dest_series_zip_symlink_dir() == THE_COMICS_DIR / "WDCS"
        symlink_name = comic.get_dest_series_comic_zip_symlink_filename()
        assert symlink_name.startswith("007 Test Title [")
        assert symlink_name.endswith("].cbz")
        assert comic.get_dest_series_comic_zip_symlink() == THE_COMICS_DIR / "WDCS" / symlink_name
        year_dir = THE_YEARS_COMICS_DIR / str(comic.submitted_year)
        assert comic.get_dest_year_zip_symlink_dir() == year_dir
        assert comic.get_dest_year_comic_zip_symlink() == year_dir / zip_name

    def test_the_title_enum_comes_from_the_ini_name(self) -> None:
        comic = _make_comic(title="Lost in the Andes!")
        assert comic.get_title_enum() is Titles.LOST_IN_THE_ANDES
