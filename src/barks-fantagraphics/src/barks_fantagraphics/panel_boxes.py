import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from comic_utils.comic_consts import JSON_FILE_EXT
from comic_utils.panel_segmentation import (
    RawOutline,
    Rect,
    get_enclosing_panel,
    get_panel_outlines,
)

from .barks_titles import Titles
from .comic_book import ComicBook, get_page_str
from .comic_book_info import get_one_pager_fanta_vol_and_page, get_one_pager_file
from .comics_consts import RESTORABLE_PAGE_TYPES
from .comics_database import ComicsDatabase
from .pages import get_sorted_srce_and_dest_pages


@dataclass(frozen=True, slots=True)
class PanelBox:
    """One panel of a page, as the rectangle round it.

    Attributes:
        outline: The panel's real shape, as ``(x, y)`` points round it, for a page whose
            panels a rectangle cannot hold - an L-shaped panel, a slanted gutter. The
            box is then the rectangle round the outline, and may overlap a neighbour's.
            None for an ordinary panel, whose box is its shape.

    """

    panel_num: int
    x0: int
    y0: int
    x1: int
    y1: int
    w: int
    h: int
    outline: tuple[tuple[int, int], ...] | None = None

    @property
    def box(self) -> tuple[int, int, int, int]:
        """Return the box's corners: x0, y0, x1, y1 (both corners included)."""
        return self.x0, self.y0, self.x1, self.y1


def get_enclosing_panel_position(panel_boxes: Sequence[PanelBox], rect: Rect) -> int:
    """Return which of a page's panels a rectangle is wholly inside.

    By the panel's real shape: its outline where it has one, its box where it does not.
    This is the one rule for which panel a piece of text is in. See
    ``comic_utils.panel_segmentation.get_enclosing_panel``.

    Args:
        panel_boxes: The page's panels.
        rect: The rectangle's corners: x0, y0, x1, y1.

    Returns:
        The position in ``panel_boxes`` of the panel that holds the rectangle, or -1 if
        none does.

    """
    return get_enclosing_panel(
        [(panel.x0, panel.y0, panel.w, panel.h) for panel in panel_boxes],
        [panel.outline for panel in panel_boxes],
        rect,
    )


@dataclass(frozen=True, slots=True)
class PagePanelBoxes:
    page_num: str
    page_width: int
    page_height: int
    overall_bounds: PanelBox
    panel_boxes: list[PanelBox]


@dataclass(frozen=True, slots=True)
class TitlePagesPanelBoxes:
    title: Titles
    volume: int
    pages: dict[str, PagePanelBoxes]


@dataclass(frozen=True, slots=True)
class TitlePanelBoxes:
    _comics_database: ComicsDatabase

    def get_page_panel_boxes(self, title: Titles) -> TitlePagesPanelBoxes:
        """Return the panel boxes of every page of a title, by page number.

        A located one-pager is one page, keyed by its home volume and page wherever its
        segments file is.

        Args:
            title: The title.

        Returns:
            The title, its volume and each page's boxes.

        """
        located = self._one_pager_volume_and_page(title)
        if located is not None:
            # Keyed by the home volume and page whichever tree the segments are read
            # from - a one-pager that belongs to no story has them only in the collection.
            volume, page_num = located
            segments_file = get_one_pager_file(
                title,
                self._comics_database.get_fantagraphics_panel_segments_volume_dir,
                JSON_FILE_EXT,
            )
            page_boxes = self.get_panel_boxes(segments_file, page_num)
            return TitlePagesPanelBoxes(title, volume, {page_num: page_boxes})

        volume = self._comics_database.get_fanta_volume_int_for(title)
        comic = self._comics_database.get_comic_book_for(title)

        pages = {
            page_num: self._get_panel_boxes(comic, page_num)
            for page_num in self._get_srce_page_nums(comic)
        }

        return TitlePagesPanelBoxes(title, volume, pages)

    @staticmethod
    def _one_pager_volume_and_page(title: Titles) -> tuple[int, str] | None:
        """Return a located one-pager's host volume and page, or None for anything else.

        One-pagers have no ``.ini``, so ``get_comic_book_for`` cannot resolve them --
        which is what stopped them being prepped at all. Nothing here needs a
        ``ComicBook``: ``ONE_PAGER_LOCATIONS`` holds both the volume and the page,
        and ``get_one_pager_file`` finds the segments file.
        """
        volume, fanta_page = get_one_pager_fanta_vol_and_page(title)
        if volume is None or fanta_page is None:
            return None
        return volume, get_page_str(fanta_page)

    def get_panel_boxes(self, panel_segments_file: Path, page_num: str) -> PagePanelBoxes:
        """Read one page's panel boxes from its panel-segments file.

        Args:
            panel_segments_file: The page's panel-segments JSON file.
            page_num: The page's number, kept on the result.

        Returns:
            The page's size, overall bounds and panels, numbered from 1.

        Raises:
            FileNotFoundError: If the segments file does not exist.

        """
        if not panel_segments_file.is_file():
            msg = f'Could not find panel segments file "{panel_segments_file}".'
            raise FileNotFoundError(msg)
        panel_segments = json.loads(panel_segments_file.read_text())

        page_width = panel_segments["size"][0]
        page_height = panel_segments["size"][1]
        panel_boxes = [
            self._get_panel_box(i + 1, panel, outline)
            for i, (panel, outline) in enumerate(
                zip(panel_segments["panels"], get_panel_outlines(panel_segments), strict=True)
            )
        ]
        overall_bounds = self._get_overall_bounds_box(0, panel_segments["overall_bounds"])

        return PagePanelBoxes(page_num, page_width, page_height, overall_bounds, panel_boxes)

    @staticmethod
    def _get_panel_box(
        panel_num: int, ocr_box: list[int], outline: RawOutline | None = None
    ) -> PanelBox:
        x0 = ocr_box[0]
        y0 = ocr_box[1]
        w = ocr_box[2]
        h = ocr_box[3]
        x1 = x0 + w - 1
        y1 = y0 + h - 1
        points = None if outline is None else tuple((point[0], point[1]) for point in outline)
        return PanelBox(panel_num, x0, y0, x1, y1, w, h, points)

    @staticmethod
    def _get_overall_bounds_box(panel_num: int, overall_bounds: list[int]) -> PanelBox:
        x0 = overall_bounds[0]
        y0 = overall_bounds[1]
        x1 = overall_bounds[2]
        y1 = overall_bounds[3]
        w = x1 - x0 + 1
        h = y1 - y0 + 1
        return PanelBox(panel_num, x0, y0, x1, y1, w, h)

    def _get_panel_boxes(self, comic: ComicBook, page_num: str) -> PagePanelBoxes:
        panel_segments_file = comic.get_srce_panel_segments_file(page_num)
        return self.get_panel_boxes(panel_segments_file, page_num)

    @staticmethod
    def _get_srce_page_nums(comic: ComicBook) -> list[str]:
        return [
            get_page_str(srce_page.page_num)
            for srce_page in get_sorted_srce_and_dest_pages(comic, get_full_paths=True).srce_pages
            if srce_page.page_type in RESTORABLE_PAGE_TYPES
        ]


def check_page_panel_boxes(page_size: tuple[int, int], page_panel_boxes: PagePanelBoxes) -> None:
    """Check an image's size is the size its panel segments were made for.

    Args:
        page_size: The image's width and height.
        page_panel_boxes: The page's panel boxes.

    Raises:
        RuntimeError: If the width or the height differs.

    """
    if page_size[0] != page_panel_boxes.page_width:
        msg = (
            f"Image width {page_size[0]}"
            f" does not match panel segment info size[0] {page_panel_boxes.page_width}."
        )
        raise RuntimeError(msg)
    if page_size[1] != page_panel_boxes.page_height:
        msg = (
            f"Image height {page_size[1]}"
            f" does not match panel segment info size[1] {page_panel_boxes.page_height}."
        )
        raise RuntimeError(msg)
