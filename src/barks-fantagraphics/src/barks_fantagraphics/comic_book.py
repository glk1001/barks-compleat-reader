from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import TYPE_CHECKING

from comic_utils.comic_consts import (
    CBZ_FILE_EXT,
    JPG_FILE_EXT,
    JSON_FILE_EXT,
    PNG_FILE_EXT,
    SVG_FILE_EXT,
)
from comic_utils.panel_override_files import PanelOverrideFiles
from loguru import logger

from .barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM, Titles
from .comic_book_info import (
    FILENAME_TO_TITLE_SPECIAL_CASE_MAP,
    get_panel_override_home,
    is_covers_collection,
    is_one_pager_collection,
)
from .comics_consts import (
    BOUNDED_SUBDIR,
    IMAGES_SUBDIR,
    JSON_METADATA_FILENAME,
    RESTORABLE_PAGE_TYPES,
    STORY_PAGE_TYPES,
    STORY_PAGE_TYPES_STR_LIST,
    THE_CHRONOLOGICAL_DIR,
    THE_CHRONOLOGICAL_DIRS_DIR,
    THE_COMICS_DIR,
    THE_YEARS_COMICS_DIR,
    PageType,
)
from .comics_utils import (
    get_abbrev_path,
    get_dest_comic_dirname,
    get_dest_comic_zip_file_stem,
    get_formatted_first_published_str,
    get_formatted_submitted_date,
    get_safe_file_title,
    get_safe_title,
)
from .fanta_comics_info import (
    CENSORED_TITLES,
    FANTA_SOURCE_COMICS,
    HAND_RESTORED_PAGES,
    HAND_RESTORED_TITLES,
    FantaBook,
    FantaComicBookInfo,
    get_fanta_volume_str,
)
from .ocr_file_paths import (
    get_ocr_boxes_annotated_filename,
    get_ocr_prelim_annotated_filename,
    get_ocr_prelim_groups_json_filename,
)
from .page_classes import OriginalPage

if TYPE_CHECKING:
    import zipfile
    from collections.abc import Callable

INTRO_TITLE_DEFAULT_FONT_SIZE = 155
# The colours a story's ini can name as its "title_color": flat colours like old comic
# printing, each strong enough to read inside the title's black outline on the cream page.
TITLE_COLORS: dict[str, tuple[int, int, int]] = {
    "red": (214, 48, 39),  # the default: any story; the strongest on the cream
    "orange": (232, 115, 42),  # desert, autumn and fire stories
    "yellow": (247, 196, 38),  # gold and treasure; the weakest on the cream, leans on the outline
    "green": (62, 155, 58),  # jungle, farm and Christmas stories
    "teal": (31, 154, 168),  # sea and island stories
    "blue": (38, 104, 178),  # sky, snow and water stories
    "purple": (106, 63, 160),  # spooky and mystery stories
    "brown": (181, 101, 29),  # western, frontier and mining stories
}
INTRO_TITLE_DEFAULT_COLOR = TITLE_COLORS["red"]
# What the byline says of Barks's part, as a story's ini names it in "byline": the whole
# story, by default; or, where the credits name another writer or artist, only his part.
BYLINES = (
    "by",  # the default: he wrote and drew it
    "art by",  # another wrote the script
    "story by",  # he wrote and laid it out, another drew it
    "story begun by",  # another finished both story and art
)
INTRO_DEFAULT_BYLINE = BYLINES[0]
INTRO_AUTHOR_DEFAULT_FONT_SIZE = 90

# (volume, page_num) pairs that are "edited" or "added" fixes special cases. The build
# reads them through is_fixes_special_case / is_fixes_special_case_added.
_FIXES_SPECIAL_CASES: frozenset[tuple[int, str]] = frozenset(
    {
        (16, "209"),  # Happy New Year page
        (4, "227"),  # Restored "The Bill Collectors"
    }
)

_FIXES_SPECIAL_CASES_ADDED: frozenset[tuple[int, str]] = frozenset(
    {
        (4, "227"),  # Restored "The Bill Collectors"
        (7, "240"),  # Copied from volume 8, jpeg 31
        (7, "241"),  # Copied from volume 8, jpeg 32
        (16, "235"),  # Copied from volume 14, jpeg 145
        (28, "207"),  # "A Spicy Take" cover restored from Internet image
        # Non-comic title pages — volume 1
        (1, "268"),
        # Non-comic title pages — volume 2
        (2, "252"),
        (2, "253"),
        (2, "254"),
        (2, "255"),
        (2, "256"),
        (2, "257"),
        (2, "258"),
        (2, "259"),
        (2, "260"),
        (2, "261"),
        # Non-comic title pages — volume 7
        (7, "260"),
        (7, "261"),
        (7, "262"),
        (7, "263"),
        (7, "264"),
        (7, "265"),
        (7, "266"),
    }
)


@dataclass(frozen=True, slots=True)
class ComicBookDirs:
    """The directories of a comic's Fantagraphics volume, one for each kind of file."""

    srce_dir: Path
    srce_upscayled_dir: Path
    srce_restored_dir: Path
    srce_restored_upscayled_dir: Path
    srce_restored_svg_dir: Path
    srce_restored_ocr_raw_dir: Path
    srce_restored_ocr_prelim_dir: Path
    srce_restored_ocr_annotations_dir: Path
    srce_fixes_dir: Path
    srce_upscayled_fixes_dir: Path
    panel_segments_dir: Path


class FixesType(Enum):
    """Which tree a fixes file stands in for: the original scans or the upscayled ones."""

    ORIGINAL = auto()
    UPSCAYLED = auto()


class ModifiedType(Enum):
    """How a page's file relates to the volume's own scan.

    ORIGINAL is the scan itself, MODIFIED a fixes file that replaces a scan, and ADDED a
    fixes file for a page the volume has no scan of.
    """

    ORIGINAL = auto()
    MODIFIED = auto()
    ADDED = auto()


@dataclass(frozen=True, slots=True)
class ComicBook:
    """One story as it is built into a comic: its ini settings, its pages and where its files are.

    Made by `ComicsDatabase.get_comic_book` from the story's ini file. The ``srce``
    methods name files in the story's Fantagraphics volume; the ``dest`` methods name what
    the build writes.
    """

    ini_file: Path
    title: str
    title_font_file: Path
    title_font_size: int
    title_color: tuple[int, int, int]
    byline: str
    # NOTE: Need 'issue_title' to force a series title that has
    #       changed from another title. E.g., FC 495 == Uncle Scrooge #3
    issue_title: str
    author_font_size: int

    srce_dir_num_page_files: int
    dirs: ComicBookDirs

    intro_inset_file: Path | zipfile.Path
    config_page_images: list[OriginalPage]
    page_images_in_order: list[OriginalPage]

    publication_date: str
    submitted_date: str
    publication_text: str
    extra_pub_info: str

    fanta_book: FantaBook
    fanta_info: FantaComicBookInfo
    solo_page_keys: frozenset[str]

    # TODO(glk): Eventually just use fanta_info.comic_book_info.chronological_number
    @property
    def chronological_number(self) -> int:
        """The story's place in the Fantagraphics chronological order, counted from 1."""
        return self.fanta_info.fanta_chronological_number

    @property
    def submitted_year(self) -> int:
        """The year Barks submitted the story."""
        return self.fanta_info.comic_book_info.submitted_year

    @property
    def series_name(self) -> str:
        """The name of the series the built comic is filed under."""
        return self.fanta_info.series_name

    @property
    def number_in_series(self) -> int:
        """The story's place in its series, counted from 1."""
        return self.fanta_info.number_in_series

    def __post_init__(self) -> None:  # noqa: D105
        assert self.series_name != ""
        assert self.number_in_series > 0
        assert self.title or not self.is_barks_title()

        if self.extra_pub_info:
            object.__setattr__(
                self, "publication_text", self.publication_text + "\n" + self.extra_pub_info
            )

    def is_barks_title(self) -> bool:
        """Return whether Barks named the story himself."""
        return self.fanta_info.comic_book_info.is_barks_title

    def get_fanta_volume(self) -> int:
        """Return the number of the Fantagraphics volume the story is in."""
        return self.fanta_book.volume

    @staticmethod
    def _get_image_subdir(dirpath: Path) -> Path:
        return dirpath / IMAGES_SUBDIR

    def get_srce_image_dir(self) -> Path:
        """Return the directory of the volume's original scans."""
        return self._get_image_subdir(self.dirs.srce_dir)

    def get_srce_upscayled_image_dir(self) -> Path:
        """Return the directory of the volume's upscayled pages."""
        return self._get_image_subdir(self.dirs.srce_upscayled_dir)

    def get_srce_restored_image_dir(self) -> Path:
        """Return the directory of the volume's restored pages."""
        return self._get_image_subdir(self.dirs.srce_restored_dir)

    def get_srce_restored_upscayled_image_dir(self) -> Path:
        """Return the directory of the volume's restored, upscayled pages."""
        return self._get_image_subdir(self.dirs.srce_restored_upscayled_dir)

    def get_srce_restored_svg_image_dir(self) -> Path:
        """Return the directory of the volume's restored pages as SVG."""
        return self._get_image_subdir(self.dirs.srce_restored_svg_dir)

    def get_srce_original_fixes_image_dir(self) -> Path:
        """Return the directory of the volume's fixes to its original scans."""
        return self._get_image_subdir(self.dirs.srce_fixes_dir)

    def get_srce_upscayled_fixes_image_dir(self) -> Path:
        """Return the directory of the volume's fixes to its upscayled pages."""
        return self._get_image_subdir(self.dirs.srce_upscayled_fixes_dir)

    def get_panel_override_files(self, page_num: int) -> PanelOverrideFiles:
        """Return where a page's hand-made panel overrides go, whether or not it has any.

        In this volume, unless this is the "All One-Pagers" collection: a one-pager's are in
        its own volume, under its own page number.
        """
        volume = self.get_fanta_volume()
        home_volume, home_page = get_panel_override_home(volume, page_num)
        fixes_dir = self.dirs.srce_fixes_dir
        if home_volume != volume:
            fixes_dir = fixes_dir.with_name(
                FANTA_SOURCE_COMICS[get_fanta_volume_str(home_volume)].title
            )

        return PanelOverrideFiles(
            self._get_image_subdir(fixes_dir) / BOUNDED_SUBDIR, get_page_str(home_page)
        )

    def get_srce_original_story_files(self, page_types: list[PageType]) -> list[Path]:
        """Return the original scan of each of the story's pages of the given types."""
        return self._get_story_files(page_types, self.get_srce_original_story_file)

    def get_srce_upscayled_story_files(self, page_types: list[PageType]) -> list[Path]:
        """Return the upscayled file of each of the story's pages of the given types."""
        return self._get_story_files(page_types, self.get_srce_upscayled_story_file)

    def get_srce_restored_story_files(self, page_types: list[PageType]) -> list[Path]:
        """Return the restored file of each of the story's pages of the given types."""
        return self._get_story_files(page_types, self._get_srce_restored_story_file)

    def get_srce_restored_upscayled_story_files(self, page_types: list[PageType]) -> list[Path]:
        """Return the restored, upscayled file of each of the story's pages of the given types."""
        return self._get_story_files(page_types, self.get_srce_restored_upscayled_story_file)

    def get_srce_restored_svg_story_files(self, page_types: list[PageType]) -> list[Path]:
        """Return the restored SVG file of each of the story's pages of the given types."""
        return self._get_story_files(page_types, self.get_srce_restored_svg_story_file)

    def get_srce_restored_ocr_raw_story_files(
        self,
        page_types: list[PageType],
    ) -> list[tuple[Path, Path]]:
        """Return the raw OCR files of each of the story's pages of the given types.

        Returns:
            For each page, its EasyOCR file and its PaddleOCR file.

        """
        return [
            self._get_srce_restored_ocr_raw_story_file(page.page_filenames)
            for page in self.page_images_in_order
            if page.page_type in page_types
        ]

    def get_srce_panel_segments_files(self, page_types: list[PageType]) -> list[Path]:
        """Return the panel segments file of each of the story's pages of the given types."""
        return self._get_story_files(page_types, self.get_srce_panel_segments_file)

    def get_final_srce_original_story_files(
        self,
        page_types: list[PageType],
    ) -> list[tuple[Path, ModifiedType]]:
        """Return the original-size file to use for each of the story's pages of the given types.

        Returns:
            For each page, the file, a fix where there is one, and how it relates to the scan.

        Raises:
            RuntimeError: If a page's fixes file is not allowed for its page type.

        """
        return self._get_story_files_with_mods(page_types, self.get_final_srce_original_story_file)

    def get_final_srce_upscayled_story_files(
        self,
        page_types: list[PageType],
    ) -> list[tuple[Path, ModifiedType]]:
        """Return the upscayled file to use for each of the story's pages of the given types.

        Returns:
            For each page, the file, a fix where there is one, and how it relates to the scan.

        Raises:
            RuntimeError: If a page has a ".jpg" upscayled fix, both an upscayled file and a fix,
                or a fixes file not allowed for its page type.

        """
        return self._get_story_files_with_mods(page_types, self.get_final_srce_upscayled_story_file)

    def get_final_srce_story_files(
        self,
        page_types: list[PageType],
    ) -> list[tuple[Path, ModifiedType]]:
        """Return the file the build uses for each of the story's pages of the given types.

        Returns:
            For each page, the file and how it relates to the scan.

        Raises:
            FileNotFoundError: If a page has no file to build from.
            RuntimeError: If a restored page is a ".jpg", or a fixes file is not allowed.

        """
        return self._get_story_files_with_mods(page_types, self.get_final_srce_story_file)

    def _get_story_files(
        self,
        page_types: list[PageType],
        get_story_file: Callable[[str], Path],
    ) -> list[Path]:
        return [
            get_story_file(page.page_filenames)
            for page in self.page_images_in_order
            if page.page_type in page_types
        ]

    def _get_story_files_with_mods(
        self,
        page_types: list[PageType],
        get_story_file: Callable[[str, PageType], tuple[Path, ModifiedType]],
    ) -> list[tuple[Path, ModifiedType]]:
        return [
            get_story_file(page.page_filenames, page.page_type)
            for page in self.page_images_in_order
            if page.page_type in page_types
        ]

    def get_srce_original_story_file(self, page_num: str) -> Path:
        """Return the original scan of a page: "227.jpg" in the scans directory."""
        return self.get_srce_image_dir() / (page_num + JPG_FILE_EXT)

    def get_srce_upscayled_story_file(self, page_num: str) -> Path:
        """Return the upscayled file of a page, a .png."""
        return self.get_srce_upscayled_image_dir() / (page_num + PNG_FILE_EXT)

    def _get_srce_restored_story_file(self, page_num: str) -> Path:
        return self.get_srce_restored_image_dir() / (page_num + PNG_FILE_EXT)

    def get_srce_restored_upscayled_story_file(self, page_num: str) -> Path:
        """Return the restored, upscayled file of a page, a .png."""
        return self.get_srce_restored_upscayled_image_dir() / (page_num + PNG_FILE_EXT)

    def get_srce_restored_svg_story_file(self, page_num: str) -> Path:
        """Return the restored SVG file of a page."""
        return self.get_srce_restored_svg_image_dir() / (page_num + SVG_FILE_EXT)

    def get_srce_restored_svg_png_story_file(self, page_num: str) -> Path:
        """Return the .png made from a page's restored SVG: "227.svg.png"."""
        return self.get_srce_restored_svg_image_dir() / (page_num + SVG_FILE_EXT + PNG_FILE_EXT)

    def _get_srce_restored_ocr_raw_story_file(self, page_num: str) -> tuple[Path, Path]:
        return self.dirs.srce_restored_ocr_raw_dir / (
            page_num + ".easyocr" + JSON_FILE_EXT
        ), self.dirs.srce_restored_ocr_raw_dir / (page_num + ".paddleocr" + JSON_FILE_EXT)

    def get_ocr_prelim_groups_json_file(self, page_num: str, ocr_type: str) -> Path:
        """Return the preliminary OCR groups file of a page, for one OCR engine."""
        return self.dirs.srce_restored_ocr_prelim_dir / get_ocr_prelim_groups_json_filename(
            page_num, ocr_type
        )

    def get_ocr_prelim_annotated_file(self, page_num: str, ocr_type: str) -> Path:
        """Return the image of a page with its preliminary OCR groups drawn on, for one engine."""
        return self.dirs.srce_restored_ocr_annotations_dir / get_ocr_prelim_annotated_filename(
            page_num, ocr_type
        )

    def get_ocr_boxes_annotated_file(self, page_num: str, ocr_type: str) -> Path:
        """Return the image of a page with its OCR boxes drawn on, for one OCR engine."""
        return self.dirs.srce_restored_ocr_annotations_dir / get_ocr_boxes_annotated_filename(
            page_num, ocr_type
        )

    def get_srce_panel_segments_file(self, page_num: str) -> Path:
        """Return the panel segments file of a page, a .json."""
        return self.dirs.panel_segments_dir / (page_num + JSON_FILE_EXT)

    def get_srce_original_fixes_story_file(self, page_num: str) -> Path:
        """Return the fix to a page's original scan.

        Returns:
            The .jpg fix if there is one, else the .png, whether or not that exists.

        Raises:
            RuntimeError: If the page has both a .jpg and a .png fix.

        """
        jpg_fixes_file = self.get_srce_original_fixes_image_dir() / (page_num + JPG_FILE_EXT)
        png_fixes_file = self.get_srce_original_fixes_image_dir() / (page_num + PNG_FILE_EXT)
        if jpg_fixes_file.is_file() and png_fixes_file.is_file():
            msg = f'Cannot have both .jpg and .png fixes file "{jpg_fixes_file}"'
            raise RuntimeError(msg)

        if jpg_fixes_file.is_file():
            return jpg_fixes_file

        return png_fixes_file

    def get_srce_upscayled_fixes_story_file(self, page_num: str) -> Path:
        """Return the fix to a page's upscayled file, a .png."""
        return self.get_srce_upscayled_fixes_image_dir() / (page_num + PNG_FILE_EXT)

    def get_final_srce_original_story_file(
        self,
        page_num: str,
        page_type: PageType,
    ) -> tuple[Path, ModifiedType]:
        """Return the original-size file to use for a page: its fix if it has one, else its scan.

        Args:
            page_num: The page, as it appears in a filename ("227").
            page_type: The page's type, which decides whether a fix is allowed.

        Returns:
            The file and how it relates to the scan.

        Raises:
            RuntimeError: If the fixes file is not allowed for the page type.

        """
        srce_file = self.get_srce_original_story_file(page_num)
        srce_fixes_file = self.get_srce_original_fixes_story_file(page_num)

        return self._get_final_story_file(
            FixesType.ORIGINAL,
            page_num,
            page_type,
            srce_file,
            srce_fixes_file,
        )

    def get_final_srce_upscayled_story_file(
        self,
        page_num: str,
        page_type: PageType,
    ) -> tuple[Path, ModifiedType]:
        """Return the upscayled file to use for a page: its upscayled fix if it has one.

        Args:
            page_num: The page, as it appears in a filename ("227").
            page_type: The page's type, which decides whether a fix is allowed.

        Returns:
            The file and how it relates to the scan.

        Raises:
            RuntimeError: If the page has a ".jpg" upscayled fix, both an upscayled file and a
                fix, or a fixes file not allowed for the page type.

        """
        srce_file = self.get_srce_original_story_file(page_num)
        srce_upscayled_fixes_file_jpg = self.get_srce_upscayled_fixes_image_dir() / (
            page_num + JPG_FILE_EXT
        )
        if srce_upscayled_fixes_file_jpg.is_file():
            msg = f'Upscayled fixes file must be .png not .jpg: "{srce_upscayled_fixes_file_jpg}".'
            raise RuntimeError(msg)
        srce_upscayled_fixes_file = self.get_srce_upscayled_fixes_story_file(page_num)
        srce_upscayled_file = self.get_srce_upscayled_story_file(page_num)

        final_file, mod_type = self._get_final_story_file(
            FixesType.UPSCAYLED,
            page_num,
            page_type,
            srce_file,
            srce_upscayled_fixes_file,
        )

        if mod_type == ModifiedType.ORIGINAL:
            final_file = srce_upscayled_file
        elif srce_upscayled_file.is_file():
            msg = (
                f"Cannot have an upscayled file and a fixes file:"
                f' "{srce_upscayled_file}" and "{srce_upscayled_fixes_file}".'
            )
            raise RuntimeError(msg)

        return final_file, mod_type

    def get_final_srce_story_file(
        self,
        page_num: str,
        page_type: PageType,
    ) -> tuple[Path, ModifiedType]:
        """Return the file the build uses for a page.

        A page of a restorable type comes from the restored tree, unless the whole title was
        restored by hand; any other page is its fix or its original scan. A title page and a
        blank page have no file and are named by a placeholder.

        Args:
            page_num: The page, as it appears in a filename ("227").
            page_type: The page's type.

        Returns:
            The file and how it relates to the scan.

        Raises:
            FileNotFoundError: If the page has no file to build from.
            RuntimeError: If the restored page is a ".jpg", or a fixes file is not allowed.

        """
        if page_type == PageType.TITLE:
            return Path("TITLE PAGE"), ModifiedType.ORIGINAL
        if page_type == PageType.BLANK_PAGE:
            return Path("EMPTY PAGE"), ModifiedType.ORIGINAL

        if self.get_title_str() not in HAND_RESTORED_TITLES and page_type in RESTORABLE_PAGE_TYPES:
            srce_restored_file_jpg = self.get_srce_restored_image_dir() / (page_num + JPG_FILE_EXT)
            if srce_restored_file_jpg.is_file():
                msg = f'Restored files should be png not jpg: "{srce_restored_file_jpg}".'
                raise RuntimeError(msg)

            srce_restored_file = self._get_srce_restored_story_file(page_num)
            if srce_restored_file.is_file():
                return srce_restored_file, ModifiedType.ORIGINAL

            if self.is_synthetic_collection():
                # An unrestored collection page legitimately has no restored file yet -
                # fall back to its staged fixes file (the original scan).
                logger.warning(
                    f'No restored file "{get_abbrev_path(srce_restored_file)}" for'
                    f" collection page {page_num} - falling back to the fixes file.",
                )
                srce_file, mod_type = self.get_final_srce_original_story_file(page_num, page_type)
                if srce_file.is_file():
                    return srce_file, mod_type

            msg = (
                f'Could not find restored source file "{srce_restored_file}"'
                f' of type "{page_type.name}"'
            )
            raise FileNotFoundError(msg)

        srce_file, mod_type = self.get_final_srce_original_story_file(page_num, page_type)
        if srce_file.is_file():
            return srce_file, mod_type

        msg = f'Could not find source file "{srce_file}" of type "{page_type.name}"'
        raise FileNotFoundError(msg)

    def _get_final_story_file(
        self,
        file_type: FixesType,
        page_num: str,
        page_type: PageType,
        primary_file: Path,
        fixes_file: Path,
    ) -> tuple[Path, ModifiedType]:
        if not fixes_file.is_file():
            return primary_file, ModifiedType.ORIGINAL

        # Fixes file exists - use it unless a special case.
        if primary_file.is_file():
            # Fixes file is an EDITED file.
            if self._is_edited_fixes_special_case(page_num):
                logger.info(
                    f"NOTE: Special case - using EDITED {page_type.name}"
                    f" {file_type.name} fixes file:"
                    f' "{get_abbrev_path(fixes_file)}".',
                )
            else:
                logger.info(
                    f"NOTE: Using EDITED {file_type.name}"
                    f' fixes file: "{get_abbrev_path(fixes_file)}".',
                )
                if page_type not in STORY_PAGE_TYPES:
                    msg = (
                        f"EDITED {file_type.name} fixes page '{page_num}',"
                        f' must be in "{", ".join(STORY_PAGE_TYPES_STR_LIST)}"'
                    )
                    raise RuntimeError(msg)
            mod_type = ModifiedType.MODIFIED
        elif self._is_added_fixes_special_case(page_num, page_type):
            # Fixes file is a special case ADDED file.
            logger.info(
                f"NOTE: Special case - using ADDED {file_type.name} fixes file"
                f' for {page_type.name} page: "{get_abbrev_path(fixes_file)}".',
            )
            mod_type = ModifiedType.ADDED
        else:
            # Fixes file is an ADDED file - must not be a COVER or BODY page.
            logger.info(
                f"NOTE: Using ADDED {file_type.name} fixes file of type {page_type.name}:"
                f' "{get_abbrev_path(fixes_file)}".',
            )
            if page_type in STORY_PAGE_TYPES:
                msg = (
                    f"ADDED {file_type.name} page '{page_num}',"
                    f' must NOT be in "{", ".join(STORY_PAGE_TYPES_STR_LIST)}"'
                )
                raise RuntimeError(msg)
            mod_type = ModifiedType.ADDED

        return fixes_file, mod_type

    @staticmethod
    def is_fixes_special_case(volume: int, page_num: str) -> bool:
        """Return whether an edited fixes page may be of a non-story page type."""
        return (volume, page_num) in _FIXES_SPECIAL_CASES

    @staticmethod
    def is_fixes_special_case_added(volume: int, page_num: str) -> bool:
        """Return whether an added fixes page may be of a story page type."""
        return (volume, page_num) in _FIXES_SPECIAL_CASES_ADDED

    def is_hand_restored(self, page_num: str) -> bool:
        """Return whether this page's restored file was made by hand, not by the pipeline.

        True for every page of a hand-restored title, whose pages the build takes from the
        fixes tree rather than the restored one, and for the individually declared pages in
        `HAND_RESTORED_PAGES`, whose restored file is itself the hand work.

        Such a page carries no restore recipe, so every recipe test calls it stale. Acting
        on that would either redo work whose output nothing reads, or overwrite a page that
        no re-run can make again.

        Args:
            page_num: The page, as it appears in a filename ("227").

        Returns:
            True if the upscale and restore must leave this page alone.

        """
        return (
            self.get_title_str() in HAND_RESTORED_TITLES
            or (self.fanta_book.volume, page_num) in HAND_RESTORED_PAGES
        )

    def _is_edited_fixes_special_case(self, page_num: str) -> bool:
        return self.is_fixes_special_case(self.fanta_book.volume, page_num)

    def is_synthetic_collection(self) -> bool:
        """Return whether this comic is a synthetic collection with staged extra pages."""
        title = self.fanta_info.comic_book_info.title
        return is_one_pager_collection(title) or is_covers_collection(title)

    def _is_added_fixes_special_case(self, page_num: str, page_type: PageType) -> bool:
        if self.is_fixes_special_case_added(self.fanta_book.volume, page_num):
            return True
        if self.is_synthetic_collection():
            # The synthetic collections' pages ("All One-Pagers" in FANTA_01, "All
            # Covers" in FANTA_02) are staged as "extra" (ADDED) fixes. Allow ADDED for
            # them so upscayl/restore can build pages that aren't already part of
            # another comic.
            return True
        if self.get_title_str() in CENSORED_TITLES:
            return page_type == PageType.BODY

        return False

    def get_story_file_sources(self, page_num: str) -> list[Path]:
        """Return the files a page could be built from that exist, best first.

        The restored file, then the upscayled fix or else the upscayled file, then the
        original fix or else the original scan.
        """
        srce_restored_file = self._get_srce_restored_story_file(page_num)
        srce_upscayled_file = self.get_srce_upscayled_story_file(page_num)
        srce_upscayled_fixes_file = self.get_srce_upscayled_fixes_story_file(page_num)
        srce_original_file = self.get_srce_original_story_file(page_num)
        srce_original_fixes_file = self.get_srce_original_fixes_story_file(page_num)

        sources = []

        if srce_restored_file.is_file():
            sources.append(srce_restored_file)

        if srce_upscayled_fixes_file.is_file():
            sources.append(srce_upscayled_fixes_file)
        elif srce_upscayled_file.is_file():
            sources.append(srce_upscayled_file)

        if srce_original_fixes_file.is_file():
            sources.append(srce_original_fixes_file)
        elif srce_original_file.is_file():
            sources.append(srce_original_file)

        return sources

    def get_final_fixes_panel_bounds_file(self, page_num: int) -> Path | None:
        """Return a fixes page's image with its panel bounds drawn on, or None if there is none."""
        panels_bounds_file = self.get_panel_override_files(page_num).bounds_file
        return panels_bounds_file if panels_bounds_file.is_file() else None

    def get_final_fixes_panel_outlines_file(self, page_num: int) -> Path | None:
        """Return the page's "NNN-outlines.json" fix, or None when there is none."""
        outlines_file = self.get_panel_override_files(page_num).outlines_file
        return outlines_file if outlines_file.is_file() else None

    def get_final_fixes_overall_panel_bounds_file(self, page_num: int) -> Path | None:
        """Return the page's "NNN-overall-bounds-only.jpg" fix, or None when there is none."""
        overall_bounds_file = self.get_panel_override_files(page_num).overall_bounds_file
        return overall_bounds_file if overall_bounds_file.is_file() else None

    def get_final_fixes_panel_order_file(self, page_num: int) -> Path | None:
        """Return the page's "NNN-panel-order.json" fix, or None when there is none."""
        panel_order_file = self.get_panel_override_files(page_num).panel_order_file
        return panel_order_file if panel_order_file.is_file() else None

    # TODO: Should dest stuff be elsewhere??
    @staticmethod
    def get_dest_root_dir() -> Path:
        """Return the directory that holds every built comic's own directory."""
        return THE_CHRONOLOGICAL_DIRS_DIR

    def get_dest_dir(self) -> Path:
        """Return the built comic's directory."""
        return self.get_dest_root_dir() / self.get_dest_rel_dirname()

    def get_dest_rel_dirname(self) -> str:
        """Return the name of the built comic's directory: "042 Lost in the Andes!"."""
        return get_dest_comic_dirname(
            _get_lookup_title(self.title, self.get_ini_title()),
            self.chronological_number,
        )

    def get_series_comic_title(self) -> str:
        """Return the comic's series and its number in it: "Donald Duck Adventures 7"."""
        return f"{self.series_name} {self.number_in_series}"

    def get_dest_image_dir(self) -> Path:
        """Return the directory of the built comic's page images."""
        return self.get_dest_dir() / IMAGES_SUBDIR

    @staticmethod
    def get_dest_zip_root_dir() -> Path:
        """Return the directory that holds every built comic's zip."""
        return THE_CHRONOLOGICAL_DIR

    def get_dest_series_zip_symlink_dir(self) -> Path:
        """Return the directory of links to the zips of this comic's series."""
        return THE_COMICS_DIR / self.series_name

    def get_dest_year_zip_symlink_dir(self) -> Path:
        """Return the directory of links to the zips of this comic's submission year."""
        return THE_YEARS_COMICS_DIR / str(self.submitted_year)

    def get_dest_comic_zip_filename(self) -> str:
        """Return the name of the built comic's zip: "042 Title [FC 223].cbz"."""
        return f"{self.get_title_with_issue_num()}{CBZ_FILE_EXT}"

    def get_dest_comic_zip(self) -> Path:
        """Return the built comic's zip."""
        return self.get_dest_zip_root_dir() / self.get_dest_comic_zip_filename()

    def get_dest_series_comic_zip_symlink_filename(self) -> str:
        """Return the name of the series link to the zip, numbered by place in the series."""
        file_title = get_safe_file_title(_get_lookup_title(self.title, self.get_ini_title()))
        full_title = f"{file_title} [{self.get_comic_issue_title()}]"
        return f"{self.number_in_series:03d} {full_title}{CBZ_FILE_EXT}"

    def get_dest_series_comic_zip_symlink(self) -> Path:
        """Return the link to the zip in its series directory."""
        return (
            self.get_dest_series_zip_symlink_dir()
            / self.get_dest_series_comic_zip_symlink_filename()
        )

    def get_dest_year_comic_zip_symlink(self) -> Path:
        """Return the link to the zip in its submission year's directory."""
        return self.get_dest_year_zip_symlink_dir() / self.get_dest_comic_zip_filename()

    def get_ini_title(self) -> str:
        """Return the name of the story's ini file, less its extension."""
        return Path(self.ini_file).stem

    def get_title_str(self) -> str:
        """Return the story's title as the title lists hold it.

        Not `get_ini_title`, which is the ini file's name: a filename cannot hold a "?",
        so "Fun? What's That?" is named "Fun What's That" there and matches no title list.
        """
        ini_title = self.get_ini_title()
        return FILENAME_TO_TITLE_SPECIAL_CASE_MAP.get(ini_title, ini_title)

    def get_title_enum(self) -> Titles:
        """Return the story's `Titles` member."""
        return STR_TITLE_TO_ENUM[self.get_title_str()]

    def get_comic_title(self) -> str:
        """Return the title lettered on the comic's title page.

        The ini file's title; else its issue title; else the issue the story came out in,
        over several lines.
        """
        if self.title != "":
            return self.title
        if self.issue_title != "":
            return self.issue_title

        return self.fanta_info.comic_book_info.get_formatted_title_from_issue_name()

    def get_comic_issue_title(self) -> str:
        """Return the issue the story came out in, in short: "FC 223"."""
        return self.fanta_info.get_short_issue_title()

    def get_title_with_issue_num(self) -> str:
        """Return the built comic's name: "042 Title [FC 223]"."""
        return get_dest_comic_zip_file_stem(
            _get_lookup_title(self.title, self.get_ini_title()),
            self.chronological_number,
            self.get_comic_issue_title(),
        )

    def get_metadata_filepath(self) -> Path:
        """Return the metadata file the build writes into the comic's directory."""
        return self.get_dest_dir() / JSON_METADATA_FILENAME


def _get_lookup_title(title: str, file_title: str) -> str:
    if title != "":
        return get_safe_title(title)

    assert file_title != ""
    return file_title


def get_main_publication_info(
    file_title: str,
    fanta_info: FantaComicBookInfo,
    fanta_book: FantaBook,
) -> str:
    """Return the publication lines for a comic's title page.

    Where and when the story first came out, when Barks submitted it, and the
    Fantagraphics edition and colorist. The two stories Western rejected say so instead.

    Args:
        file_title: The story's title.
        fanta_info: The story's Fantagraphics info.
        fanta_book: The volume the story is in.

    Returns:
        The lines, separated by newlines.

    """
    first_published = get_formatted_first_published_str(fanta_info.comic_book_info)
    submitted_date = get_formatted_submitted_date(fanta_info.comic_book_info)

    if file_title == ENUM_TO_STR_TITLE[Titles.SILENT_NIGHT]:
        # Originally intended for WDCS 64
        return (
            f"(*) Rejected by Western editors in 1945, this story was originally\n"
            f" intended for publication in {first_published}\n"
            f"Submitted to Western Publishing{submitted_date}\n"
        )
    if file_title == ENUM_TO_STR_TITLE[Titles.MILKMAN_THE]:
        # Originally intended for WDCS 215
        return (
            f"(*) Rejected by Western editors in 1957, this story was originally\n"
            f" intended for publication in {first_published}\n"
            f"Submitted to Western Publishing{submitted_date}\n"
            "\n"
            f"Color restoration by {fanta_info.colorist}"
        )

    if file_title == ENUM_TO_STR_TITLE[Titles.GOOD_DEEDS]:
        fanta_pub_info = ""
    else:
        fanta_pub_info = (
            "\n"
            f"This edition published in {fanta_book.pub} CBDL,"
            f" Volume {fanta_book.volume}, {fanta_book.year}\n"
            f"Color restoration by {fanta_info.colorist}"
        )

    return (
        f"First published in {first_published}\n"
        f"Submitted to Western Publishing{submitted_date}\n"
        f"{fanta_pub_info}"
    )


def _get_pages_in_order(config_pages: list[OriginalPage]) -> list[OriginalPage]:
    page_images = []
    for config_page in config_pages:
        if "-" not in config_page.page_filenames:
            page_images.append(config_page)
        else:
            start, end = config_page.page_filenames.split("-")
            start_num = int(start)
            end_num = int(end)
            if start_num > end_num:
                # An empty range would build the story with these pages missing.
                msg = f'Page range "{config_page.page_filenames}" runs backwards.'
                raise ValueError(msg)
            for file_num in range(start_num, end_num + 1):
                filename = get_page_str(file_num)
                page_images.append(OriginalPage(filename, config_page.page_type))

    return page_images


def get_page_str(page_num: int) -> str:
    """Return a page number as it appears in a filename: 7 gives "007"."""
    return f"{page_num:03d}"


def get_page_num_str(filename: Path) -> str:
    """Return the page a file is for: its name, less its extension."""
    return filename.stem


def get_story_files(image_dir: Path, comic: ComicBook, file_ext: str) -> list[Path]:
    """Return the file in a directory for each of a comic's story pages."""
    return get_story_files_of_page_type(image_dir, comic, file_ext, STORY_PAGE_TYPES)


def get_story_files_of_page_type(
    image_dir: Path,
    comic: ComicBook,
    file_ext: str,
    page_types: list[PageType],
) -> list[Path]:
    """Return the file in a directory for each of a comic's pages of the given types.

    Args:
        image_dir: The directory the files are in.
        comic: The comic.
        file_ext: The files' extension, with its dot.
        page_types: The page types wanted.

    Returns:
        The files, in page order, whether or not they exist.

    """
    return [
        image_dir / (page.page_filenames + file_ext)
        for page in comic.page_images_in_order
        if page.page_type in page_types
    ]


def get_abbrev_jpg_page_list(comic: ComicBook) -> list[str]:
    """Return a comic's story pages as its ini file lists them, ranges kept: "10-13"."""
    return get_abbrev_jpg_page_of_type_list(comic, STORY_PAGE_TYPES)


def get_abbrev_jpg_page_of_type_list(comic: ComicBook, page_types: list[PageType]) -> list[str]:
    """Return a comic's pages of the given types as its ini file lists them, ranges kept."""
    return [
        page.page_filenames for page in comic.config_page_images if page.page_type in page_types
    ]


def get_jpg_page_list(comic: ComicBook) -> list[str]:
    """Return the page name of each of a comic's story pages, in order."""
    return get_jpg_page_of_type_list(comic, STORY_PAGE_TYPES)


def get_jpg_page_of_type_list(comic: ComicBook, page_types: list[PageType]) -> list[str]:
    """Return the page name of each of a comic's pages of the given types, in order."""
    return [
        page.page_filenames for page in comic.page_images_in_order if page.page_type in page_types
    ]


def get_has_front(comic: ComicBook) -> bool:
    """Return whether a comic's first page is a front page."""
    return comic.page_images_in_order[0].page_type == PageType.FRONT


def get_num_splashes(comic: ComicBook) -> int:
    """Return how many splash pages a comic has."""
    return len(get_jpg_page_of_type_list(comic, [PageType.SPLASH]))


def get_total_num_pages(comic: ComicBook) -> int:
    """Return how many pages a comic has."""
    return len(comic.page_images_in_order)
