"""The whole panel a wall's tile was cut from, out of the reader's own volumes. Kivy-free.

A tile says which panel of which volume page it is from, and the panel-segments files, which
the comic reader lays its pages out by, say where that panel is on the page. The page comes
from where the comic reader gets it: the volume's archive, or the bundled page that replaces
one of the archive's.

The panel is trimmed to its art, inside its border, by ``panel_trim``: what is cut away is
transparent, and the picture behind the panel shows there. A panel that is looked at for its shape
is shown on its page instead, the rest of which is dimmed (``wall_shapes.py``).
"""

from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from threading import Thread
from typing import TYPE_CHECKING, Any

from barks_fantagraphics.comic_book_info import ONE_PAGERS, get_one_pager_file
from barks_fantagraphics.comics_database import get_fanta_title_for_volume
from comic_utils.comic_consts import JSON_FILE_EXT
from comic_utils.panel_segmentation import get_panel_outlines
from comic_utils.pil_image_utils import contain_size
from loguru import logger
from PIL import Image

from .fantagraphics_volumes import PageSourceKind, VolumeScanError
from .image_pipeline import convert_mode
from .panel_image_loader import load_panel_pil
from .panel_trim import (
    art_mask,
    is_rectangle,
    outline_art_mask,
    trimmed,
    without_cleared_strips,
    without_paper_strips,
)
from .wall_shapes import box_round, cut_to_shape, lit_page

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from .fantagraphics_volumes import FantagraphicsArchive
    from .ports import Scheduler
    from .wall import WallTile
    from .wall_shapes import Shape

# How far past its own pixels a tile is drawn, where it stands in for its panel.
_MAX_TILE_ENLARGED = 2
# A lit page is cut to its panels and this part of its width past them.
_PAGE_MARGIN = 0.014
# The frame round its panel, as a part of the page's height as drawn, and no thinner in pixels.
_PAGE_FRAME = 1 / 280
_THINNEST_FRAME = 2
# Between the page and the panel beside it, as a part of the room's width.
_PAGE_GAP = 0.03


@dataclass(frozen=True, slots=True)
class PanelPlace:
    """Where a panel is to be had.

    Attributes:
        archive: The zip its page is in.
        page: The page's name in the zip.
        is_encrypted: Whether the page is encrypted, as the bundled ones are.
        segments_file: The file with the page's panels.
        panel: Which of them it is, from 1.

    """

    archive: Path
    page: str
    is_encrypted: bool
    segments_file: Path
    panel: int


def get_segments_file(segments_root_dir: Path, tile: WallTile) -> Path:
    """Return the panel-segments file of the page a tile is from, whether or not it is there.

    A one-pager that belongs to no story has none under its own page, only under its page of
    the one-pagers' collection.

    Args:
        segments_root_dir: The folder of the volumes' panel-segments files.
        tile: The tile.

    """

    def volume_dir(volume: int) -> Path:
        return segments_root_dir / get_fanta_title_for_volume(volume)

    if tile.title in ONE_PAGERS:
        return get_one_pager_file(tile.title, volume_dir, JSON_FILE_EXT)
    return volume_dir(tile.volume) / (tile.fanta_page + JSON_FILE_EXT)


@dataclass(frozen=True, slots=True)
class PageView:
    """How a panel is shown on its page.

    Attributes:
        shape: The panel's shape.
        ground: What the rest of the page is dimmed toward: the wall's ground.
        with_panel: Whether the panel is beside its page as well, for where the page is small.

    """

    shape: Shape
    ground: str
    with_panel: bool


class WallPanels:
    """Finds the panel a tile was cut from.

    Args:
        get_volume_archive: Returns what is known of a volume; None when the reader has no
            volumes, but prebuilt comics.
        get_segments_root_dir: Returns the folder of the volumes' panel-segments files.

    """

    def __init__(
        self,
        get_volume_archive: Callable[[int], FantagraphicsArchive | None],
        get_segments_root_dir: Callable[[], Path],
    ) -> None:
        self._get_volume_archive = get_volume_archive
        self._get_segments_root_dir = get_segments_root_dir

    def find(self, tile: WallTile) -> PanelPlace | None:
        """Return where a tile's panel is, or None when the reader has not got its page."""
        try:
            volume = self._get_volume_archive(tile.volume)
        except VolumeScanError as exc:
            logger.warning(f"No panels for the wall: {exc}")
            return None
        if volume is None:
            return None
        source = volume.page_source(tile.fanta_page, use_overrides=True)
        is_in_the_volume = source.kind is PageSourceKind.ARCHIVE
        archive = volume.archive_filename if is_in_the_volume else volume.override_archive_filename
        if source.path is None or archive is None:
            return None
        return PanelPlace(
            archive=archive,
            page=source.path.as_posix(),
            is_encrypted=not is_in_the_volume,
            segments_file=get_segments_file(self._get_segments_root_dir(), tile),
            panel=tile.panel,
        )


def cut_panel(place: PanelPlace, within: tuple[int, int]) -> Image.Image:
    """Cut a panel out of its page, trimmed to its art, at the size it is to be drawn.

    Slow: the whole page is decoded.

    Args:
        place: Where the panel is.
        within: The width and height it is to fill as much of as its shape allows.

    Returns:
        The panel, in RGBA.

    """
    segments = json.loads(place.segments_file.read_text(encoding="utf-8"))
    with zipfile.ZipFile(place.archive) as opened:
        page = load_panel_pil(zipfile.Path(opened, place.page), encrypted_zip=place.is_encrypted)
    return _fitted(cut_from_page(page, segments, place.panel), within)


def show_on_page(place: PanelPlace, view: PageView, within: tuple[int, int]) -> Image.Image:
    """Return a panel's page, dimmed but for the panel, at the size it is to be drawn.

    Slow: the whole page is decoded.

    Args:
        place: Where the panel is.
        view: How it is to be shown.
        within: The width and height the page is to fill as much of as its shape allows, or the
            page and the panel beside it.

    Returns:
        The page in RGBA, with the panel at its right if that was asked for and there is room.

    """
    segments = json.loads(place.segments_file.read_text(encoding="utf-8"))
    with zipfile.ZipFile(place.archive) as opened:
        page = load_panel_pil(zipfile.Path(opened, place.page), encrypted_zip=place.is_encrypted)
    across, down = segments["size"]
    left, top, right, foot = segments["overall_bounds"]
    margin = _PAGE_MARGIN * across
    # The part of the page that is shown, as parts of the page. A panel may reach past the rest.
    x0, y0, x1, y1 = box_round(
        (
            (max(left - margin, 0) / across, max(top - margin, 0) / down),
            (min(right + margin, across) / across, min(foot + margin, down) / down),
            *view.shape,
        )
    )
    shown = page.crop(_in_pixels((x0, y0, x1, y1), page.size))
    shape = tuple(((x - x0) / (x1 - x0), (y - y0) / (y1 - y0)) for x, y in view.shape)
    small = _fitted(shown, within)
    lit = lit_page(small, shape, view.ground, max(small.height * _PAGE_FRAME, _THINNEST_FRAME))
    lit = lit.convert("RGBA")
    gap = round(within[0] * _PAGE_GAP)
    room = (within[0] - lit.width - gap, within[1])
    if not view.with_panel or room[0] < lit.width / 2:
        return lit
    panel = _fitted(shown.crop(_in_pixels(box_round(shape), shown.size)), room)
    both = Image.new("RGBA", (lit.width + gap + panel.width, max(lit.height, panel.height)))
    both.paste(lit, (0, (both.height - lit.height) // 2))
    both.paste(cut_to_shape(panel, shape), (lit.width + gap, (both.height - panel.height) // 2))
    return both


def _in_pixels(
    parts: tuple[float, float, float, float], size: tuple[int, int]
) -> tuple[int, int, int, int]:
    left, top, right, foot = parts
    return (
        round(left * size[0]),
        round(top * size[1]),
        round(right * size[0]),
        round(foot * size[1]),
    )


def cut_from_page(
    page: Image.Image, segments: Mapping[str, Any], panel: int, *, for_a_tile: bool = False
) -> Image.Image:
    """Cut a panel out of its page, trimmed to its art.

    Args:
        page: The page, of any size.
        segments: The page's panel-segments JSON.
        panel: Which of its panels, from 1.
        for_a_tile: Whether it is to have a plain ground, on which a strip along its edge that
            is all but cleared would show.

    Returns:
        The panel, at the page's size, with what is not its art transparent.

    """
    left, top, width, height = segments["panels"][panel - 1]
    outline = get_panel_outlines(segments)[panel - 1]
    # The segments are in the pixels of the page they were made from. A reader's own scan
    # may be another size.
    across, down = page.width / segments["size"][0], page.height / segments["size"][1]
    corner = (round(left * across), round(top * down))
    box = page.crop((*corner, round((left + width) * across), round((top + height) * down)))
    art = (
        art_mask(box, (across + down) / 2)
        if outline is None or is_rectangle(outline)
        else outline_art_mask(outline, box.size, corner, (across, down))
    )
    scale = (across + down) / 2
    cut = trimmed(box, art)
    if for_a_tile:
        cut = without_cleared_strips(cut, scale)
    return without_paper_strips(cut, scale)


def enlarge_tile(
    wall_file: Path, tile: WallTile, within: tuple[int, int], shape: Shape | None = None
) -> Image.Image:
    """Return a tile's own picture enlarged, to stand in for a panel that is not to be had.

    Args:
        wall_file: The wall's file.
        tile: The tile.
        within: The width and height there are for it.
        shape: The shape it is to be cut to, if any.

    Returns:
        The picture, enlarged no further than it can bear.

    """
    with zipfile.ZipFile(wall_file) as opened:
        picture = load_panel_pil(zipfile.Path(opened, tile.image))
    most = (picture.width * _MAX_TILE_ENLARGED, picture.height * _MAX_TILE_ENLARGED)
    enlarged = _fitted(picture, (min(within[0], most[0]), min(within[1], most[1])))
    return enlarged if shape is None else cut_to_shape(enlarged, shape)


def _fitted(picture: Image.Image, within: tuple[int, int]) -> Image.Image:
    return picture.resize(contain_size(picture.size, within), Image.Resampling.LANCZOS)


@dataclass(frozen=True, slots=True)
class LoadedPanel:
    """What there is to show of a tile's panel.

    Attributes:
        picture: The panel in RGBA, at the size it is to be drawn; None when neither it nor
            the tile could be read.
        is_whole: Whether it is the whole panel, and not the tile standing in for it.

    """

    picture: Image.Image | None
    is_whole: bool


type PanelCallback = Callable[[LoadedPanel], None]


class WallPanelLoader:
    """Loads one tile's panel at a time off the UI thread, and hands it back on it.

    Args:
        scheduler: Carries the panel back to the UI thread.
        panels: Finds it.

    """

    def __init__(self, scheduler: Scheduler, panels: WallPanels) -> None:
        self._scheduler = scheduler
        self._panels = panels
        # Counts the loads asked for and called off: a panel overtaken by either is dropped.
        self._generation = 0

    def load(
        self,
        wall_file: Path,
        tile: WallTile,
        within: tuple[int, int],
        on_loaded: PanelCallback,
        on_page: PageView | None = None,
    ) -> None:
        """Load a tile's panel, in place of any asked for before.

        Args:
            wall_file: The wall's file, for the tile when its panel is not to be had.
            tile: The tile.
            within: The width and height there are for the panel.
            on_loaded: Called on the UI thread with the panel.
            on_page: How to show it on its page; None for the panel alone.

        """
        self._generation += 1
        generation = self._generation

        def deliver(panel: LoadedPanel) -> None:
            if self._generation == generation:
                on_loaded(panel)

        def work() -> None:
            panel = self._load(
                wall_file, tile, within, on_page, lambda: self._generation == generation
            )
            if panel is not None:
                self._scheduler.schedule_once(lambda: deliver(panel))

        Thread(target=work, daemon=True).start()

    def cancel(self) -> None:
        """Hand back nothing that is still being loaded."""
        self._generation += 1

    def _load(
        self,
        wall_file: Path,
        tile: WallTile,
        within: tuple[int, int],
        on_page: PageView | None,
        is_wanted: Callable[[], bool],
    ) -> LoadedPanel | None:
        """Return a tile's panel, or None if it was overtaken while its page was looked for."""
        try:
            place = self._panels.find(tile)
            if not is_wanted():  # the volumes may have been scanned, and that is slow
                return None
            if place is not None:
                picture = (
                    cut_panel(place, within)
                    if on_page is None
                    else show_on_page(place, on_page, within)
                )
                return LoadedPanel(convert_mode(picture, "RGBA"), is_whole=True)
        except Exception:  # noqa: BLE001
            logger.exception(f'Error cutting the panel of the wall\'s tile "{tile.name}":')
        try:
            shape = None if on_page is None else on_page.shape
            picture = convert_mode(enlarge_tile(wall_file, tile, within, shape), "RGBA")
        except Exception:  # noqa: BLE001
            logger.exception(f'Error loading the wall\'s picture "{tile.image}":')
            picture = None
        return LoadedPanel(picture, is_whole=False)
