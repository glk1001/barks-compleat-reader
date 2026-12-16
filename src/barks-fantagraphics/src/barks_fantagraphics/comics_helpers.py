from configparser import ConfigParser, ExtendedInterpolation
from pathlib import Path

import typer
from intspan import intspan
from loguru import logger
from PIL import Image, ImageDraw, ImageFont

from .barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM
from .comic_book import get_page_str
from .comic_book_info import (
    COVERS_SET,
    ONE_PAGER_LOCATIONS,
    ONE_PAGERS,
    get_one_pager_fanta_vol_and_page,
    get_title_str_from_filename,
)
from .comics_consts import PageType
from .comics_database import ComicsDatabase, TitleNotFoundError
from .comics_utils import get_safe_title, get_titles_sorted_by_submission_date
from .fanta_comics_info import FantaComicBookInfo
from .pages import get_sorted_srce_and_dest_pages
from .panel_boxes import PagePanelBoxes, PanelBox

PANEL_NUMBER_FONT_SIZE = 80

# The box round a panel that has an outline. The outline is the panel; the box is what
# anything that does not know about outlines takes the panel to be.
OUTLINED_PANEL_BOX_RGB = (0, 90, 255)
OUTLINED_PANEL_BOX_WIDTH = 3

# How far along the way from an outline's corner to its middle a panel number is tried
# at, and how much room is kept round the number.
_NUMBER_STEP = 10
_NUMBER_MARGIN = 10


def get_titles_and_info(
    comics_database: ComicsDatabase,
    volumes: list[int],
    title: str,
    configured_only: bool = True,
    exclude_non_comics: bool = False,
) -> list[tuple[str, FantaComicBookInfo]]:
    """Return the titles, with their info, of one title or of whole volumes.

    Args:
        comics_database: The database to look the titles up in.
        volumes: The Fantagraphics volumes to list; empty when ``title`` is given.
        title: A story title or a single-story issue ("FC 9"); empty when ``volumes``
            is given.
        configured_only: Whether to list only the volumes' titles that have an ini file.
        exclude_non_comics: Whether to leave the volumes' articles out.

    Returns:
        ``(story title, info)`` pairs. A title given as an issue comes back as the
        story's own title, so that it can be looked up as one.

    Raises:
        ValueError: If both or neither of ``volumes`` and ``title`` are given.
        TitleNotFoundError: If ``title`` is not a known title.

    """
    if volumes and title:
        msg = "Give volumes or a title, not both."
        raise ValueError(msg)

    if title:
        fanta_info = comics_database.get_fanta_comic_book_info(title)
        return [(fanta_info.comic_book_info.get_title_str(), fanta_info)]

    if not volumes:
        msg = "Give volumes or a title: neither was given."
        raise ValueError(msg)

    if configured_only:
        return comics_database.get_configured_titles_in_fantagraphics_volumes(
            volumes, exclude_non_comics
        )

    return comics_database.get_all_titles_in_fantagraphics_volumes(volumes)


def get_titles(
    comics_database: ComicsDatabase,
    volumes: list[int],
    title: str,
    submission_date_sorted: bool = True,
    configured_only: bool = True,
    exclude_non_comics: bool = False,
) -> list[str]:
    """Return the titles of one title or of whole volumes.

    Args:
        comics_database: The database to look the titles up in.
        volumes: The Fantagraphics volumes to list; empty when ``title`` is given.
        title: A story title or a single-story issue; empty when ``volumes`` is given.
        submission_date_sorted: Whether to sort by submission date, not as listed.
        configured_only: Whether to list only the volumes' titles that have an ini file.
        exclude_non_comics: Whether to leave the volumes' articles out.

    Returns:
        The story titles.

    Raises:
        ValueError: If both or neither of ``volumes`` and ``title`` are given, or a title
            to be sorted has no submission date.
        TitleNotFoundError: If ``title`` is not a known title.

    """
    titles_and_info = get_titles_and_info(
        comics_database, volumes, title, configured_only, exclude_non_comics
    )

    if submission_date_sorted:
        return get_titles_sorted_by_submission_date(titles_and_info)

    return [t[0] for t in titles_and_info]


def get_issue_titles(
    comics_database: ComicsDatabase,
    title_info_list: list[tuple[str, FantaComicBookInfo]],
) -> list[tuple[str, str, FantaComicBookInfo, bool]]:
    """Return each title with its issue and whether it has an ini file.

    Args:
        comics_database: The database that knows which titles are configured.
        title_info_list: ``(title, info)`` pairs.

    Returns:
        ``(title, short issue title, info, is configured)`` for each pair, in order.

    """
    comic_issue_title_info_list = []
    for title_info in title_info_list:
        ttl = title_info[0]
        cb_info = title_info[1]
        title_is_configured, _ = comics_database.is_story_title(ttl)
        comic_issue_title = cb_info.get_short_issue_title()
        comic_issue_title_info_list.append(
            (ttl, comic_issue_title, title_info[1], title_is_configured)
        )

    return comic_issue_title_info_list


def get_display_title(comics_database: ComicsDatabase, ttl: str) -> str:
    """Return a title as shown: in brackets if Barks did not name it himself.

    Args:
        comics_database: The database to look the title up in.
        ttl: The story title.

    Returns:
        The display title; ``ttl`` unchanged if it has no ini file.

    """
    title_is_configured, _ = comics_database.is_story_title(ttl)
    if not title_is_configured:
        disp_title = ttl
    else:
        fanta_info = comics_database.get_fanta_comic_book_info(ttl)
        disp_title = fanta_info.comic_book_info.get_display_title()

    return disp_title


def get_issue_title(comics_database: ComicsDatabase, ttl: str) -> str:
    """Return the issue a story came out in, in short: "FC 223".

    Args:
        comics_database: The database to look the title up in.
        ttl: The story title.

    Returns:
        The short issue title; ``ttl`` unchanged if it has no ini file.

    """
    title_is_configured, _ = comics_database.is_story_title(ttl)
    if not title_is_configured:
        comic_issue_title = ttl
    else:
        comic = comics_database.get_comic_book(ttl)
        comic_issue_title = get_safe_title(comic.get_comic_issue_title())

    return comic_issue_title


def get_volume_and_page(
    comics_database: ComicsDatabase, title_str: str, page_num_str: str
) -> tuple[int, str]:
    """Return the volume and scan page that hold a page of a story.

    Args:
        comics_database: The database to look the title up in.
        title_str: The story title.
        page_num_str: Which of the story's body pages, counted from 1; empty for the first.

    Returns:
        The Fantagraphics volume and the scan page's name ("227"). A one-pager gives the
        one page it is on, whatever ``page_num_str`` says.

    Raises:
        RuntimeError: If the story has no such page, or a one-pager has no location.

    """
    title = STR_TITLE_TO_ENUM[title_str]
    if title in ONE_PAGERS:
        volume, page = get_one_pager_fanta_vol_and_page(title)
        if volume is None or page is None:
            msg = f'Could not find one-pager\'s volume and page for "{title_str}".'
            raise RuntimeError(msg)
        return volume, get_page_str(page)

    comic = comics_database.get_comic_book(title_str)
    volume = comic.get_fanta_volume()
    valid_page_list = [
        p.page_filenames for p in comic.page_images_in_order if p.page_type == PageType.BODY
    ]

    # The story's nth page is the nth BODY page, not the first one's number plus n - 1:
    # the BODY pages of "The Bill Collectors" are not in a row.
    page_index = int(page_num_str) - 1 if page_num_str else 0
    if not 0 <= page_index < len(valid_page_list):
        msg = f'Page {page_num_str} not valid for "{title_str}".'
        raise RuntimeError(msg)

    return volume, valid_page_list[page_index]


def get_title_from_volume_page(
    comics_database: ComicsDatabase, volume: int, page: str
) -> tuple[str, int]:
    """Return the story a scan page of a volume belongs to.

    Args:
        comics_database: The database to look the volume's titles up in.
        volume: The Fantagraphics volume.
        page: The scan page's name ("227").

    Returns:
        The story's title and the page's number within the built comic; for a one-pager,
        its page within its original issue. ``("", -1)`` if no story has the page.

    """
    # Is it a one-pager?
    try:
        page_num = int(page)
        for title, (vol, fanta_page, comic_page) in ONE_PAGER_LOCATIONS.items():
            if vol == volume and page_num == fanta_page:
                return ENUM_TO_STR_TITLE[title], comic_page
    except ValueError:
        pass

    titles = comics_database.get_all_titles_in_fantagraphics_volumes([volume])

    found_title = ""
    found_page = -1
    for title in titles:
        title_enum = STR_TITLE_TO_ENUM[title[0]]
        if title_enum in ONE_PAGERS:
            logger.debug(f'Skipping one-pager title "{title[0]}".')
            continue
        if title_enum in COVERS_SET:
            # Covers have no ini file, so 'get_comic_book' can't resolve them. They're
            # also excluded from RESTORABLE_PAGE_TYPES, so no page here can be a cover.
            logger.debug(f'Skipping cover title "{title[0]}".')
            continue
        comic_book = comics_database.get_comic_book(title[0])
        srce_and_dest_pages = get_sorted_srce_and_dest_pages(comic_book, get_full_paths=False)
        srce_pages = [Path(p.page_filename).stem for p in srce_and_dest_pages.srce_pages]
        if page in srce_pages:
            page_index = srce_pages.index(page)
            found_title = title[0]
            found_page = srce_and_dest_pages.dest_pages[page_index].page_num
            break

    return found_title, found_page


def _is_inside_outline(x: float, y: float, outline: tuple[tuple[int, int], ...]) -> bool:
    """Return whether a point is inside an outline, by counting the edges to its right."""
    inside = False
    for (x0, y0), (x1, y1) in zip(outline, (*outline[1:], outline[0]), strict=True):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _get_number_place_in_outline(
    outline: tuple[tuple[int, int], ...], number_size: tuple[float, float]
) -> tuple[int, int]:
    """Return where to draw a panel's number so that it is inside the panel's outline.

    As near the outline's top right corner as it fits, which is where an ordinary panel's
    number goes. The corner of the box will not do: where two slanted edges meet in an
    apex the box's corner is on the gutter, or in the next panel.

    Args:
        outline: The panel's outline.
        number_size: The width and height of the number as it will be drawn.

    Returns:
        The top left corner of the number.

    """
    corner_x, corner_y = max(outline, key=lambda point: point[0] - point[1])
    middle_x = sum(x for x, _ in outline) / len(outline)
    middle_y = sum(y for _, y in outline) / len(outline)
    half_w = number_size[0] / 2 + _NUMBER_MARGIN
    half_h = number_size[1] / 2 + _NUMBER_MARGIN

    distance = max(abs(middle_x - corner_x), abs(middle_y - corner_y))
    num_steps = max(1, int(distance / _NUMBER_STEP))
    # If it fits nowhere on the way - a sliver of a panel - the middle will have to do.
    x, y = middle_x, middle_y
    for step in range(num_steps + 1):
        try_x = corner_x + (middle_x - corner_x) * step / num_steps
        try_y = corner_y + (middle_y - corner_y) * step / num_steps
        if all(
            _is_inside_outline(try_x + dx, try_y + dy, outline)
            for dx in (-half_w, half_w)
            for dy in (-half_h, half_h)
        ):
            x, y = try_x, try_y
            break

    return round(x - number_size[0] / 2), round(y - number_size[1] / 2)


def _draw_outlined_panel_box(
    draw: ImageDraw.ImageDraw, panel: PanelBox, bounds_color: tuple[int, int, int, int]
) -> None:
    """Draw, thinly, the box round a panel that has an outline."""
    box_color = (*OUTLINED_PANEL_BOX_RGB, bounds_color[3])
    draw.rectangle(panel.box, outline=box_color, width=OUTLINED_PANEL_BOX_WIDTH)


def _draw_panel(
    draw: ImageDraw.ImageDraw,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    panel: PanelBox,
    bounds_color: tuple[int, int, int, int],
) -> None:
    """Draw a panel's shape, heavily, and its number: its outline if it has one, else its box."""
    number = str(panel.panel_num)
    if panel.outline is None:
        draw.rectangle(panel.box, outline=bounds_color, width=10)
        draw.text((panel.x1 - 80, panel.y0 + 20), number, fill="red", font=font)
        return

    draw.polygon(panel.outline, outline=bounds_color, width=10)
    left, top, right, bottom = draw.textbbox((0, 0), number, font=font)
    x, y = _get_number_place_in_outline(panel.outline, (right - left, bottom - top))
    draw.text((x - left, y - top), number, fill="red", font=font)


def draw_panel_bounds_on_image(
    image: Image.Image,
    page_panel_boxes: PagePanelBoxes,
    bounds_color: tuple[int, int, int, int] = (0, 128, 0, 255),
    include_overall_bound: bool = True,
) -> bool:
    """Draw a page's panels, each with its number, onto an image of the page.

    An ordinary panel is drawn as its box, with its number in the top right corner. A
    panel with an outline is drawn as the outline, with its number inside it, and its
    box is drawn thinly in another colour: the outline is the panel, and the box is what
    everything that does not know about outlines takes it to be, so where that overlaps
    a neighbour is worth seeing.

    Args:
        image: The page image, drawn on in place.
        page_panel_boxes: The page's panels.
        bounds_color: The colour of the panels' shapes.
        include_overall_bound: Whether to outline the box around all the panels as well.

    Returns:
        True.

    """
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=PANEL_NUMBER_FONT_SIZE)

    # The thin boxes first, so that no panel's shape or number is drawn over by one.
    for panel in page_panel_boxes.panel_boxes:
        if panel.outline is not None:
            _draw_outlined_panel_box(draw, panel, bounds_color)
    for panel in page_panel_boxes.panel_boxes:
        _draw_panel(draw, font, panel, bounds_color)

    if include_overall_bound:
        draw.rectangle(page_panel_boxes.overall_bounds.box, outline="red", width=2)

    return True


def get_comic_titles(
    volumes_str: str, title_str: str, exclude_non_comics: bool = False
) -> tuple[ComicsDatabase, list[str]]:
    """Validate volume/title mutual exclusivity, parse args, and return database + titles.

    Raises:
        typer.BadParameter: If both or neither of volumes_str and title_str are provided,
            or if title_str is not a known title.

    """
    if volumes_str and title_str:
        msg = "Options --volume and --title are mutually exclusive."
        raise typer.BadParameter(msg)
    if not volumes_str and not title_str:
        msg = "One of the options --volume and --title is required."
        raise typer.BadParameter(msg)

    volumes = list(intspan(volumes_str))
    comics_database = ComicsDatabase()
    try:
        titles = get_titles(
            comics_database, volumes, title_str, exclude_non_comics=exclude_non_comics
        )
    except TitleNotFoundError as e:
        raise typer.BadParameter(str(e)) from e
    return comics_database, titles


def validate_ini_files_against_barks_titles() -> None:
    """Check every story's ini file is named after a title and agrees with it.

    Raises:
        ValueError: If an ini file is not named after a known title, or names another
            title inside.
        KeyError: If an ini file has no ``title`` key in its ``info`` section.

    """
    comics_database = ComicsDatabase()

    for file in comics_database.get_ini_filenames():
        ini_file = comics_database.get_story_titles_dir() / file
        # A parser per file: a shared one keeps the last file's values for a missing key.
        config = ConfigParser(interpolation=ExtendedInterpolation())
        config.read(ini_file, encoding="utf-8")

        story_title = get_title_str_from_filename(file)
        if story_title not in STR_TITLE_TO_ENUM:
            msg = f'Ini story title "{story_title}" not in STR_TITLE_TO_ENUM'
            raise ValueError(msg)

        title_in_ini = get_safe_title(config["info"]["title"])
        if title_in_ini not in ("", story_title):
            msg = f'Ini title "{title_in_ini}" != story title "{story_title}"'
            raise ValueError(msg)
