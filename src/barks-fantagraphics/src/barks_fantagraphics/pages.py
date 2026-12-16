from __future__ import annotations

import inspect
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from comic_utils.comic_consts import JPG_FILE_EXT, ROMAN_NUMERALS

from .comic_book import (
    ComicBook,
    ModifiedType,
    get_page_str,
)
from .comics_consts import (
    BACK_MATTER_PAGES,
    DEST_TARGET_HEIGHT,
    FRONT_MATTER_PAGES,
    PAGE_NUM_HEIGHT,
    RESTORABLE_PAGE_TYPES,
    PageType,
)
from .comics_utils import get_timestamp
from .page_classes import (
    CleanPage,
    ComicDimensions,
    OriginalPage,
    RequiredDimensions,
    SrceAndDestPages,
)
from .panel_bounding import (
    get_required_panels_bbox_width_height,
    set_dest_panel_bounding_boxes,
    set_srce_panel_bounding_boxes,
)

if TYPE_CHECKING:
    import zipfile
    from collections.abc import Callable

_current_frame = inspect.currentframe()
assert _current_frame is not None
THIS_SCRIPT_DIR = Path(inspect.getfile(_current_frame)).resolve().parent

TITLE_EMPTY_FILENAME = "title_empty"
EMPTY_FILENAME = "empty"
DEST_FILE_EXT = ".jpg"

EMPTY_IMAGE_FILEPATH = THIS_SCRIPT_DIR / "empty_page.png"
TITLE_EMPTY_IMAGE_FILEPATH = EMPTY_IMAGE_FILEPATH
EMPTY_IMAGE_FILES = {
    EMPTY_IMAGE_FILEPATH,
    TITLE_EMPTY_IMAGE_FILEPATH,
}


class SrceStoryFileNotFoundError(FileNotFoundError):
    """Raised when a ``SrceStoryFileResolver`` cannot locate the source story file."""


class SrceStoryFileResolver(ABC):
    """Strategy describing where to find a story page's source image on disk.

    Different builds may pull from different source pipelines (the final restored
    JPG, the SVG-derived alpha PNG, etc.). A subclass owns that lookup so the rest
    of the page-list pipeline stays agnostic of the source kind.
    """

    @abstractmethod
    def get_story_file(self, comic: ComicBook, page: CleanPage) -> Path:
        """Return the absolute path to the source image for ``page`` in ``comic``."""


class FinalStoryFileResolver(SrceStoryFileResolver):
    """Resolves to the final restored story file (typically the JPG scan)."""

    def get_story_file(self, comic: ComicBook, page: CleanPage) -> Path:
        """Return the page's final srce story file."""
        return Path(comic.get_final_srce_story_file(page.page_filename, page.page_type)[0])


class SvgPngStoryFileResolver(SrceStoryFileResolver):
    """Resolves to the ``.png`` alpha-channel rendition of the restored SVG.

    If the PNG is missing and a ``fallback`` resolver is configured, the lookup is
    delegated to it (useful when not every page has been SVG-rendered yet). With no
    fallback, a missing PNG raises ``SrceStoryFileNotFoundError``.
    """

    def __init__(self, fallback: SrceStoryFileResolver | None = None) -> None:
        self._fallback = fallback

    def get_story_file(self, comic: ComicBook, page: CleanPage) -> Path:
        """Return the page's restored SVG-PNG file, or the fallback resolver's file.

        Raises:
            SrceStoryFileNotFoundError: If the PNG is missing and there is no fallback.

        """
        png_path = comic.get_srce_restored_svg_png_story_file(page.page_filename)
        if png_path.is_file():
            return png_path
        if self._fallback is not None:
            return self._fallback.get_story_file(comic, page)
        msg = f'SVG-PNG source file not found: "{png_path}".'
        raise SrceStoryFileNotFoundError(msg)


def get_max_timestamp(pages: list[CleanPage]) -> float:
    """Return the newest modification time of the pages' files."""
    return max(get_timestamp(Path(p.page_filename)) for p in pages)


def get_page_num_str(page: CleanPage) -> str:
    """Return the page number to print on a page, by its own number."""
    return get_page_number_str(page, page.page_num)


def get_front_matter_page_num_str(page: CleanPage, ordinal: int) -> str:
    """Render a front-matter page's position as its displayed page number.

    Front matter is numbered with roman numerals, except in the synthetic
    collections, which are hundreds of pages long and so are numbered as an
    ordinary book (see `CleanPage.use_arabic_page_num`).

    This is the one place that rule lives. Callers differ in *which* ordinal they
    pass - `get_page_number_str` uses the page's own number, while the metadata
    file numbers by position - so they are not interchangeable, but they must
    agree on roman-versus-arabic.

    Args:
        page: The page being numbered.
        ordinal: Its position within the front matter, counting from one.

    Returns:
        The displayed page number.

    """
    if page.use_arabic_page_num:
        return str(ordinal)

    assert ordinal in ROMAN_NUMERALS
    return ROMAN_NUMERALS[ordinal]


def get_page_number_str(page: CleanPage, page_number: int) -> str:
    """Return the page number to print on a page: empty, arabic or roman.

    A borderless painting and the front page print none; front matter prints roman
    numerals; every other page prints `page_number`.

    Args:
        page: The page.
        page_number: The number to print.

    Returns:
        The number as printed, or an empty string.

    """
    if page.page_type in [PageType.PAINTING_NO_BORDER, PageType.BACK_PAINTING_NO_BORDER]:
        return ""
    if page.page_type == PageType.FRONT:
        assert page_number == 0
        return ""
    if page.page_type not in FRONT_MATTER_PAGES:
        return str(page_number)

    return get_front_matter_page_num_str(page, page_number)


def get_sorted_srce_and_dest_pages(
    comic: ComicBook,
    get_full_paths: bool,
    srce_story_file_resolver: SrceStoryFileResolver | None = None,
) -> SrceAndDestPages:
    """Return the srce and dest page lists: another name for the in-order function.

    Kept because the comic-building repo calls it by this name. It loads no panel
    geometry; ``get_sorted_srce_and_dest_pages_with_dimensions`` is the one that does.

    Args:
        comic: The comic whose pages to list.
        get_full_paths: Whether to resolve each page's full srce and dest paths.
        srce_story_file_resolver: How to find a page's srce file, or None for the default.

    Returns:
        The srce and dest pages, in order.

    """
    return get_srce_and_dest_pages_in_order(comic, get_full_paths, srce_story_file_resolver)


def get_sorted_srce_and_dest_pages_with_dimensions(
    comic: ComicBook,
    get_full_paths: bool,
    get_srce_panel_segments_file: Callable[[str], Path] | None = None,
    check_srce_page_timestamps: bool = True,
    srce_story_file_resolver: SrceStoryFileResolver | None = None,
) -> tuple[SrceAndDestPages, ComicDimensions, RequiredDimensions]:
    """Return the srce and dest pages with their panel geometry worked out.

    Reads every srce page's panel-segments file, so each must exist (and, unless
    told otherwise, be no older than its image).

    Args:
        comic: The comic whose pages to list.
        get_full_paths: Whether to resolve each page's full srce and dest paths.
        get_srce_panel_segments_file: Where a page's segments file is, or None for the comic's own.
        check_srce_page_timestamps: Whether a segments file older than its image is an error.
        srce_story_file_resolver: How to find a page's srce file, or None for the default.

    Returns:
        The pages with their bounding boxes set, the srce dimensions and the required ones.

    """
    if get_srce_panel_segments_file is None:
        get_srce_panel_segments_file = comic.get_srce_panel_segments_file

    srce_and_dest_pages = get_srce_and_dest_pages_in_order(
        comic, get_full_paths, srce_story_file_resolver
    )

    srce_panels_segment_info_files = [
        get_srce_panel_segments_file(get_page_str(srce_page.page_num))
        for srce_page in srce_and_dest_pages.srce_pages
    ]
    set_srce_panel_bounding_boxes(
        srce_and_dest_pages.srce_pages,
        srce_panels_segment_info_files,
        check_srce_page_timestamps,
    )

    srce_dim, required_dim = get_required_panels_bbox_width_height(
        srce_and_dest_pages.srce_pages,
        DEST_TARGET_HEIGHT,
        PAGE_NUM_HEIGHT,
    )

    set_dest_panel_bounding_boxes(srce_dim, required_dim, srce_and_dest_pages)

    return srce_and_dest_pages, srce_dim, required_dim


def get_srce_and_dest_pages_in_order(
    comic: ComicBook,
    get_full_paths: bool,
    srce_story_file_resolver: SrceStoryFileResolver | None = None,
) -> SrceAndDestPages:
    """Return the srce and dest page lists, without loading any panel geometry.

    ``get_sorted_srce_and_dest_pages_with_dimensions`` wraps this and then reads every
    page's panel-segments file to size the dest pages. That makes it the wrong call
    for a caller that only wants to know which source page maps to which dest
    page: it requires a segments file to exist for every page and to be no
    older than its image, neither of which the mapping depends on.

    That is not hypothetical. The synthetic "All One-Pagers" collection is 133
    pages of reprints, and its pages legitimately have no segments file at all
    -- the one-pagers are not in any title, so nothing ever segmented them.
    Callers that only need the mapping use this instead and are unaffected.
    """
    required_pages = get_required_pages_in_order(comic.page_images_in_order)

    # The synthetic collections are hundreds of COVER pages long. COVER is front
    # matter, which is numbered with roman numerals, and those only run to "x" - so
    # number these as an ordinary book instead.
    use_arabic_page_num = comic.is_synthetic_collection()

    srce_page_list = []
    dest_page_list = []

    file_section_num = 1
    file_page_num = 0
    in_front_matter = True
    in_body = False
    in_back_matter = False
    page_num = 0
    for page in required_pages:
        if in_front_matter and page.page_type == PageType.BODY:
            in_front_matter = False
            in_body = True
            file_section_num += 1
            file_page_num = 1
            page_num = 1
        elif in_body and page.page_type != PageType.BODY:
            if page.page_type not in BACK_MATTER_PAGES:
                msg = (
                    f"Processing back matter but page type is incorrect:"
                    f' "{page.page_type}" - "{page.page_filename}"'
                )
                raise ValueError(msg)
            in_body = False
            in_back_matter = True
            file_section_num += 1
            file_page_num = 1
            page_num += 1
        elif page.page_type != PageType.FRONT:
            if in_front_matter and page.page_type not in FRONT_MATTER_PAGES:
                msg = (
                    f"Processing front matter but page type is incorrect:"
                    f' "{page.page_type}" - "{page.page_filename}"'
                )
                raise ValueError(msg)
            if in_back_matter and page.page_type not in BACK_MATTER_PAGES:
                msg = (
                    f"Processing back matter but page type is incorrect:"
                    f' "{page.page_type}" - "{page.page_filename}"'
                )
                raise ValueError(msg)
            file_page_num += 1
            page_num += 1

        file_num_str = f"{file_section_num}-{file_page_num:02d}"
        if get_full_paths:
            srce_file = str(get_full_srce_filepath(comic, page, srce_story_file_resolver))
            dest_file = str(comic.get_dest_image_dir() / (file_num_str + DEST_FILE_EXT))
        else:
            srce_file = get_relative_srce_filepath(page)
            dest_file = file_num_str + DEST_FILE_EXT

        srce_page_list.append(
            CleanPage(srce_file, page.page_type, page.page_num, use_arabic_page_num),
        )
        dest_page_list.append(
            CleanPage(
                dest_file,
                page.page_type,
                page_num,
                use_arabic_page_num,
            ),
        )

    return SrceAndDestPages(srce_page_list, dest_page_list)


def get_required_pages_in_order(page_images_in_book: list[OriginalPage]) -> list[CleanPage]:
    """Return a comic's listed pages as clean pages, numbered where the file name is a number."""
    req_pages = []

    for page_image in page_images_in_book:
        filename = page_image.page_filenames

        if filename == TITLE_EMPTY_FILENAME:
            assert page_image.page_type == PageType.TITLE
            req_pages.append(CleanPage(filename, page_image.page_type))
        elif filename == EMPTY_FILENAME:
            assert page_image.page_type == PageType.BLANK_PAGE
            req_pages.append(CleanPage(filename, page_image.page_type))
        else:
            file_num = int(filename)
            req_pages.append(CleanPage(filename, page_image.page_type, file_num))

    return req_pages


def get_full_srce_filepath(
    comic: ComicBook,
    page: CleanPage,
    resolver: SrceStoryFileResolver | None = None,
) -> Path:
    """Return a page's full srce path; the stock image for a title or blank page.

    Args:
        comic: The comic the page is in.
        page: The page.
        resolver: How to find a story page's file, or None for the final story file.

    Returns:
        The file's path.

    """
    if page.page_filename == TITLE_EMPTY_FILENAME:
        return TITLE_EMPTY_IMAGE_FILEPATH
    if page.page_filename == EMPTY_FILENAME:
        return EMPTY_IMAGE_FILEPATH

    if resolver is None:
        resolver = FinalStoryFileResolver()
    return resolver.get_story_file(comic, page)


def get_relative_srce_filepath(page: CleanPage) -> str:
    """Return a page's srce file name: the stock image's for a title or blank page."""
    if page.page_filename == TITLE_EMPTY_FILENAME:
        rel_srce_file = Path(TITLE_EMPTY_IMAGE_FILEPATH).name
    elif page.page_filename == EMPTY_FILENAME:
        rel_srce_file = Path(EMPTY_IMAGE_FILEPATH).name
    else:
        rel_srce_file = str(page.page_filename) + JPG_FILE_EXT

    return rel_srce_file


def get_page_mod_type(comic: ComicBook, page: CleanPage) -> ModifiedType:
    """Return how a page's srce was modified: its final, upscayled or original file's way."""
    if page.page_type in (PageType.TITLE, PageType.BLANK_PAGE):
        mod_type = ModifiedType.ORIGINAL
    else:
        page_num_str = get_page_str(page.page_num)
        _, mod_type = comic.get_final_srce_story_file(page_num_str, page.page_type)
        if mod_type == ModifiedType.ORIGINAL:
            _, mod_type = comic.get_final_srce_upscayled_story_file(page_num_str, page.page_type)
        if mod_type == ModifiedType.ORIGINAL:
            _, mod_type = comic.get_final_srce_original_story_file(page_num_str, page.page_type)

    return mod_type


def get_srce_dest_map(
    comic: ComicBook,
    srce_dim: ComicDimensions,
    required_dim: RequiredDimensions,
    pages: SrceAndDestPages,
) -> dict[str, str | int | dict[str, dict[str, str]]]:
    """Return the record of a build: its folders, dimensions and each dest page's srce.

    Args:
        comic: The comic built.
        srce_dim: The srce pages' panel dimensions.
        required_dim: The dest pages' required panel dimensions.
        pages: The srce and dest pages, in order.

    Returns:
        The map written beside the built comic.

    """
    srce_dest_map: dict[str, str | int | dict[str, dict[str, str]]] = {
        "srce_dirname": Path(comic.dirs.srce_dir).name,
        "dest_dirname": comic.get_dest_rel_dirname(),
        "srce_min_panels_bbox_width": srce_dim.min_panels_bbox_width,
        "srce_max_panels_bbox_width": srce_dim.max_panels_bbox_width,
        "srce_min_panels_bbox_height": srce_dim.min_panels_bbox_height,
        "srce_max_panels_bbox_height": srce_dim.max_panels_bbox_height,
        "dest_required_bbox_width": required_dim.panels_bbox_width,
        "dest_required_bbox_height": required_dim.panels_bbox_height,
    }

    dest_page_map = {}
    for srce_page, dest_page in zip(pages.srce_pages, pages.dest_pages, strict=True):
        short_srce_page = {
            "file": Path(srce_page.page_filename).name,
            "type": dest_page.page_type.name,
        }
        dest_page_map[Path(dest_page.page_filename).name] = short_srce_page

    srce_dest_map["pages"] = dest_page_map

    return srce_dest_map


@dataclass(frozen=True, slots=True)
class SrceDependency:
    file: Path | zipfile.Path
    timestamp: float
    independent: bool
    mod_type: ModifiedType = ModifiedType.ORIGINAL


def _timestamp_or_not_on_disk(file: Path) -> float:
    return get_timestamp(file) if file.is_file() else -1


def get_restore_stage_dependencies(
    restored_upscayled_file: Path,
    restored_svg_file: Path,
    upscayled_file: Path,
    original_file: Path,
    *,
    upscayled_mod_type: ModifiedType = ModifiedType.ORIGINAL,
    original_mod_type: ModifiedType = ModifiedType.ORIGINAL,
) -> list[SrceDependency]:
    """Return the stages a restored page was made from, newest stage first.

    The one place that says what the restore pipeline's stages are and what order they
    come in. A comic's own chain and the integrity check's chain for a page staged into
    a collection both end in these four, and each used to spell the order out for
    itself.

    Args:
        restored_upscayled_file: The restored page before it was scaled down.
        restored_svg_file: The svg of the page that was restored.
        upscayled_file: The upscayled scan the svg was made from.
        original_file: The scan that was upscayled.
        upscayled_mod_type: Whether `upscayled_file` is the plain file or a fix.
        original_mod_type: Whether `original_file` is the plain file or a fix.

    Returns:
        One dependency per stage, none of them independent. A file not on disk has the
        timestamp -1.

    """
    return [
        SrceDependency(
            restored_upscayled_file,
            _timestamp_or_not_on_disk(restored_upscayled_file),
            independent=False,
        ),
        SrceDependency(
            restored_svg_file, _timestamp_or_not_on_disk(restored_svg_file), independent=False
        ),
        SrceDependency(
            upscayled_file,
            _timestamp_or_not_on_disk(upscayled_file),
            independent=False,
            mod_type=upscayled_mod_type,
        ),
        SrceDependency(
            original_file,
            _timestamp_or_not_on_disk(original_file),
            independent=False,
            mod_type=original_mod_type,
        ),
    ]


def get_restored_srce_dependencies(comic: ComicBook, srce_page: CleanPage) -> list[SrceDependency]:
    """Return the files a restored srce page depends on, with their timestamps.

    A blank page has none; a title page depends on the comic's ini file and inset. A
    file not on disk has the timestamp -1.

    Args:
        comic: The comic the page is in.
        srce_page: The page.

    Returns:
        The dependencies, the chain in order and the independent ones marked.

    """
    if srce_page.page_type == PageType.BLANK_PAGE:
        return []
    if srce_page.page_type == PageType.TITLE:
        return [
            SrceDependency(comic.ini_file, get_timestamp(comic.ini_file), independent=True),
            SrceDependency(
                comic.intro_inset_file,
                # A volume whose insets have not been drawn yet is an ordinary
                # not-yet-done state, not an unreadable comic, so it must not raise out
                # of a report. -1 is the same not-on-disk sentinel the panel segments
                # below use, and `fold_max` and `on_disk_chain` both already drop it.
                get_timestamp(comic.intro_inset_file) if comic.intro_inset_file.is_file() else -1,
                independent=True,
            ),
        ]

    page_num_str = get_page_str(srce_page.page_num)

    srce_panel_segments_file = comic.get_srce_panel_segments_file(page_num_str)
    srce_panel_segments_timestamp = (
        get_timestamp(srce_panel_segments_file) if Path(srce_panel_segments_file).is_file() else -1
    )
    srce_restored_file, restored_modded = comic.get_final_srce_story_file(
        page_num_str,
        srce_page.page_type,
    )
    srce_restored_timestamp = get_timestamp(Path(srce_restored_file))
    # The four look-ups below are used only for a restorable page (see the last branch).
    # They are made for every page all the same, to leave this build-critical order alone.
    srce_restored_upscayled_file = Path(comic.get_srce_restored_upscayled_story_file(page_num_str))
    srce_restored_svg_file = Path(comic.get_srce_restored_svg_story_file(page_num_str))
    srce_upscayl_file, upscayl_modded = comic.get_final_srce_upscayled_story_file(
        page_num_str,
        srce_page.page_type,
    )
    srce_original_file, original_modded = comic.get_final_srce_original_story_file(
        page_num_str,
        srce_page.page_type,
    )

    underlying_files = []
    if srce_page.page_type in RESTORABLE_PAGE_TYPES:
        underlying_files.append(
            SrceDependency(
                srce_panel_segments_file,
                srce_panel_segments_timestamp,
                independent=False,
            ),
        )
        # A page has one of these or the other, never both: the image its panels are
        # found in, or the outlines that are its panels.
        for panel_override_file in (
            comic.get_final_fixes_panel_bounds_file(srce_page.page_num),
            comic.get_final_fixes_panel_outlines_file(srce_page.page_num),
        ):
            if panel_override_file is None:
                continue
            # Independent, because the chain is linear and this dependency is not: the
            # panel segments are computed from the override *and* the restored page.
            # Putting it in the chain would make the restored page compare against it
            # instead of against the segments, which masks a real inverted-segments
            # fault whenever the override is the newest of the three. The segments are
            # graded against it by `stale_panel_segments` in the integrity checker.
            underlying_files.append(
                SrceDependency(
                    panel_override_file,
                    get_timestamp(panel_override_file),
                    independent=True,
                ),
            )

    underlying_files.append(
        SrceDependency(
            Path(srce_restored_file),
            srce_restored_timestamp,
            independent=False,
            mod_type=restored_modded,
        ),
    )

    if srce_page.page_type in RESTORABLE_PAGE_TYPES and not comic._is_added_fixes_special_case(  # noqa: SLF001
        get_page_str(srce_page.page_num),
        srce_page.page_type,
    ):
        underlying_files.extend(
            get_restore_stage_dependencies(
                srce_restored_upscayled_file,
                srce_restored_svg_file,
                Path(srce_upscayl_file),
                Path(srce_original_file),
                upscayled_mod_type=upscayl_modded,
                original_mod_type=original_modded,
            )
        )

    return underlying_files
