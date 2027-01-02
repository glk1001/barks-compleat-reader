"""Tests for finding and cutting the panel a wall's tile is from."""

from __future__ import annotations

import json
import zipfile
from dataclasses import replace
from pathlib import Path
from threading import Event, Thread
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_book_info import (
    ONE_PAGER_COLLECTION_PAGE_BASE,
    ONE_PAGER_COLLECTION_VOLUME,
    get_one_pager_collection_page_num,
    get_one_pager_fanta_vol_and_page,
)
from barks_fantagraphics.comics_database import get_fanta_title_for_volume
from barks_reader.core import wall_panels as panels_module
from barks_reader.core.fantagraphics_volumes import (
    FantagraphicsArchive,
    PageSourceKind,
    VolumeScanError,
)
from barks_reader.core.sound_effects import SoundEffectTile
from barks_reader.core.testing.fakes import FakeScheduler
from barks_reader.core.wall_panels import (
    LoadedPanel,
    PageView,
    PanelPlace,
    WallPanelLoader,
    WallPanels,
    cut_from_page,
    cut_panel,
    enlarge_tile,
    show_on_page,
)
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Iterator

_TILE = SoundEffectTile(
    "CRASH", 170, (), Titles.LOST_IN_THE_ANDES, "7", 7, "012", 2, "tiles/CRASH.jpg", 1.5
)
_SEGMENTS_DIR = Path("segments")
_WAIT_SECS = 10
# A page of 200 x 300 whose second panel is the red one.
_PAGE_SIZE = (200, 300)
_PANEL = (100, 50, 80, 40)
_RED = (255, 0, 0)
_WHITE = (255, 255, 255)
_CREAM = (247, 240, 225)
_BLACK = (0, 0, 0)
_OPAQUE = 255
_CLEAR = 0


def _volume(**kwargs: object) -> FantagraphicsArchive:
    fields: dict[str, object] = {
        "fanta_volume": 7,
        "archive_filename": Path("07.cbz"),
        "archive_image_subdir": None,
        "image_ext": ".jpg",
        "first_page": 1,
        "last_page": 200,
        "archive_images_page_map": {"012": Path("images/012.jpg")},
        "override_images_page_map": {},
        "extra_images_page_map": {},
        "override_archive_filename": Path("overrides/07.cbz"),
    }
    return FantagraphicsArchive(**(fields | kwargs))  # ty: ignore[invalid-argument-type]


def _finder(volume: FantagraphicsArchive | None) -> WallPanels:
    return WallPanels(lambda _volume: volume, lambda: _SEGMENTS_DIR)


class TestFinding:
    def test_the_page_is_the_volumes_own_and_the_panel_the_tiles(self) -> None:
        assert _finder(_volume()).find(_TILE) == PanelPlace(
            archive=Path("07.cbz"),
            page="images/012.jpg",
            is_encrypted=False,
            segments_file=_SEGMENTS_DIR / get_fanta_title_for_volume(7) / "012.json",
            panel=2,
        )

    def test_the_volume_asked_for_is_the_tiles(self) -> None:
        get_volume = MagicMock(return_value=None)
        assert WallPanels(get_volume, lambda: _SEGMENTS_DIR).find(_TILE) is None
        get_volume.assert_called_once_with(7)

    @pytest.mark.parametrize("pages", ["override_images_page_map", "extra_images_page_map"])
    def test_a_bundled_page_comes_first_and_is_encrypted(self, pages: str) -> None:
        place = _finder(_volume(**{pages: {"012": Path("012.jpg")}})).find(_TILE)
        assert place is not None
        assert (place.archive, place.page) == (Path("overrides/07.cbz"), "012.jpg")
        assert place.is_encrypted

    def test_a_missing_volume_has_only_its_bundled_pages(self) -> None:
        missing = {"archive_images_page_map": {}, "is_missing": True}
        assert _finder(_volume(**missing)).find(_TILE) is None
        bundled = _volume(**missing, extra_images_page_map={"012": Path("012.jpg")})
        assert bundled.page_source("012", use_overrides=True).kind is PageSourceKind.EXTRA
        assert _finder(bundled).find(_TILE) is not None

    def test_with_no_volumes_or_none_that_can_be_scanned_there_is_no_panel(self) -> None:
        assert _finder(None).find(_TILE) is None
        cannot = MagicMock(side_effect=VolumeScanError("two of volume 7"))
        assert WallPanels(cannot, lambda: _SEGMENTS_DIR).find(_TILE) is None

    @pytest.mark.parametrize("at_home", [True, False], ids=["at home", "in the collection"])
    def test_a_one_pagers_panels_may_be_in_the_collection_alone(
        self, tmp_path: Path, at_home: bool
    ) -> None:
        """One that belongs to no story has no segments under its own page of its volume."""
        title = Titles.FASHION_IN_FLIGHT
        volume, page = get_one_pager_fanta_vol_and_page(title)
        number = get_one_pager_collection_page_num(title)
        assert volume is not None
        assert page is not None
        assert number is not None
        tile = replace(_TILE, title=title, page=None, volume=volume, fanta_page=f"{page:03}")
        in_collection = f"{ONE_PAGER_COLLECTION_PAGE_BASE + number - 1:03}.json"
        folder, name = (
            (volume, f"{page:03}.json") if at_home else (ONE_PAGER_COLLECTION_VOLUME, in_collection)
        )
        file = tmp_path / get_fanta_title_for_volume(folder) / name
        file.parent.mkdir()
        file.touch()

        pages = {tile.fanta_page: Path("images/x.jpg")}
        archive = _volume(archive_images_page_map=pages)
        place = WallPanels(lambda _volume: archive, lambda: tmp_path).find(tile)

        assert place is not None
        assert place.segments_file == file


def _place(tmp_path: Path, scale: int = 1) -> PanelPlace:
    """Return the place of the red panel, on a page `scale` times the size of its segments."""
    left, top, width, height = (scale * each for each in _PANEL)
    page = Image.new("RGB", (scale * _PAGE_SIZE[0], scale * _PAGE_SIZE[1]), _WHITE)
    page.paste(_RED, (left, top, left + width, top + height))
    with zipfile.ZipFile(tmp_path / "07.cbz", "w") as opened, opened.open("012.png", "w") as out:
        page.save(out, "PNG")
    segments_file = tmp_path / "012.json"
    segments_file.write_text(
        json.dumps({"size": _PAGE_SIZE, "panels": [[0, 0, 90, 40], _PANEL]}), encoding="utf-8"
    )
    return PanelPlace(tmp_path / "07.cbz", "012.png", False, segments_file, 2)  # noqa: FBT003


class TestCutting:
    @pytest.mark.parametrize("scale", [1, 2])
    def test_the_whole_panel_is_cut_and_nothing_else(self, tmp_path: Path, scale: int) -> None:
        """On a scan of another size too: the box is in the pixels of the segments' page."""
        panel = cut_panel(_place(tmp_path, scale), (80, 100))
        assert panel.size == (80, 40)
        assert panel.tobytes() == Image.new("RGBA", (80, 40), (*_RED, _OPAQUE)).tobytes()

    def test_it_fills_what_its_shape_allows(self, tmp_path: Path) -> None:
        place = _place(tmp_path)
        assert cut_panel(place, (160, 1000)).size == (160, 80)
        assert cut_panel(place, (1000, 20)).size == (40, 20)

    @pytest.mark.parametrize("is_encrypted", [True, False])
    def test_the_page_is_decrypted_only_if_it_is_encrypted(
        self, tmp_path: Path, is_encrypted: bool
    ) -> None:
        at = _place(tmp_path)
        place = PanelPlace(at.archive, at.page, is_encrypted, at.segments_file, at.panel)
        page = Image.new("RGB", _PAGE_SIZE)
        with patch.object(panels_module, "load_panel_pil", return_value=page) as load:
            cut_panel(place, (80, 40))
        assert load.call_args.kwargs == {"encrypted_zip": is_encrypted}


def _segments(place: PanelPlace, outlines: list[list[list[int]]]) -> None:
    place.segments_file.write_text(
        json.dumps({"size": _PAGE_SIZE, "panels": [[0, 0, 90, 40], _PANEL], "outlines": outlines}),
        encoding="utf-8",
    )


class TestTrimming:
    def test_a_panel_is_cut_inside_its_border(self, tmp_path: Path) -> None:
        """A red panel with a black border and a cream gutter in its box: only red is left.

        Thin, for a panel 40 high: no edge is cut by more than 15% of the panel.
        """
        place = _place(tmp_path)
        page = Image.new("RGB", _PAGE_SIZE, _CREAM)
        left, top, width, height = _PANEL
        page.paste(_BLACK, (left + 1, top + 1, left + width - 1, top + height - 1))
        page.paste(_RED, (left + 3, top + 3, left + width - 3, top + height - 3))
        with patch.object(panels_module, "load_panel_pil", return_value=page):
            panel = cut_panel(place, (width, height))
        colours = panel.getcolors(panel.width * panel.height) or []
        assert {colour for _, colour in colours} == {(*_RED, _OPAQUE)}

    def test_a_rectangles_outline_is_left_to_its_pixels(self, tmp_path: Path) -> None:
        place = _place(tmp_path)
        _segments(
            place,
            [[[0, 0], [89, 0], [89, 39], [0, 39]], [[100, 50], [179, 50], [179, 89], [100, 89]]],
        )
        with patch.object(panels_module, "art_mask", wraps=panels_module.art_mask) as by_pixels:
            cut_panel(place, (80, 40))
        by_pixels.assert_called_once()

    def test_a_panel_of_another_shape_is_cut_to_its_outline(self, tmp_path: Path) -> None:
        place = _place(tmp_path)
        # The red panel's top-left half.
        _segments(place, [[[0, 0], [89, 0], [0, 39]], [[100, 50], [179, 50], [100, 89]]])
        panel = cut_panel(place, (80, 40))
        assert panel.getpixel((panel.width // 4, panel.height // 4)) == (*_RED, _OPAQUE)
        corner = panel.getpixel((panel.width - 2, panel.height - 2))
        assert isinstance(corner, tuple)
        assert corner[3] == _CLEAR

    def test_a_strip_held_open_by_a_speck_goes_from_a_tile_alone(self) -> None:
        """Behind the app's panel is a picture, and behind a tile a plain ground."""
        page = Image.new("RGB", (400, 300), _RED)
        # Cut to an outline that is 10 in from the top, but for a spike 2 wide.
        spike = [[0, 10], [200, 10], [200, 0], [202, 0], [202, 10], [399, 10]]
        segments = {
            "size": [400, 300],
            "panels": [[0, 0, 400, 300]],
            "outlines": [[*spike, [399, 299], [200, 299], [0, 200]]],
        }
        in_the_app = cut_from_page(page, segments, 1)
        for_a_tile = cut_from_page(page, segments, 1, for_a_tile=True)
        assert for_a_tile.width == in_the_app.width
        assert in_the_app.height - 15 < for_a_tile.height < in_the_app.height


class TestOnItsPage:
    """The page is dimmed toward the wall's ground, but for the panel, which has a frame."""

    # The red panel's upper left half, as parts of the page.
    _SHAPE = ((0.5, 50 / 300), (0.9, 50 / 300), (0.5, 90 / 300))

    def _shown(
        self, tmp_path: Path, within: tuple[int, int], *, with_panel: bool = False
    ) -> Image.Image:
        place = _place(tmp_path, scale=2)
        segments = {
            "size": _PAGE_SIZE,
            "overall_bounds": [0, 0, 199, 299],
            "panels": [[0, 0, 90, 40], _PANEL],
        }
        place.segments_file.write_text(json.dumps(segments), encoding="utf-8")
        return show_on_page(place, PageView(self._SHAPE, "#000000", with_panel), within)

    def test_the_panel_alone_is_lit(self, tmp_path: Path) -> None:
        page = self._shown(tmp_path, (1000, 600))
        assert page.size == pytest.approx((400, 600), abs=1)
        assert page.mode == "RGBA"
        assert page.getpixel((220, 120)) == (*_RED, _OPAQUE)
        white_dimmed = page.getpixel((50, 400))
        assert isinstance(white_dimmed, tuple)
        assert white_dimmed[0] < 80  # noqa: PLR2004
        # The panel's other half is a neighbor's.
        red_dimmed = page.getpixel((350, 175))
        assert isinstance(red_dimmed, tuple)
        assert 60 < red_dimmed[0] < 90  # noqa: PLR2004

    def test_it_is_cut_to_its_panels_but_for_one_that_goes_past_them(self, tmp_path: Path) -> None:
        place = _place(tmp_path)
        bounds = [100, 100, 149, 199]  # the panel's top is above them, and its right past them
        place.segments_file.write_text(
            json.dumps({"size": _PAGE_SIZE, "overall_bounds": bounds}), encoding="utf-8"
        )
        page = show_on_page(place, PageView(self._SHAPE, "#000000", with_panel=False), (1000, 153))
        # From just left of the bounds to the panel's right, and from its top to just below them.
        assert page.size == pytest.approx((83, 153), abs=1)

    def test_the_panel_is_beside_it_cut_to_its_shape(self, tmp_path: Path) -> None:
        both = self._shown(tmp_path, (1000, 600), with_panel=True)
        assert both.height == 600  # noqa: PLR2004
        assert 980 <= both.width <= 1000  # noqa: PLR2004
        middle = both.height // 2
        assert both.getpixel((460, middle - 100)) == (*_RED, _OPAQUE)
        lower_right = both.getpixel((both.width - 10, middle + 120))
        between = both.getpixel((412, middle))
        assert isinstance(lower_right, tuple)
        assert isinstance(between, tuple)
        assert lower_right[3] == between[3] == _CLEAR

    def test_with_little_room_beside_the_page_it_is_alone(self, tmp_path: Path) -> None:
        assert self._shown(tmp_path, (500, 600), with_panel=True).width <= 400  # noqa: PLR2004


class TestTheTileInstead:
    @pytest.mark.parametrize(
        ("within", "size"),
        [((90, 500), (90, 60)), ((500, 500), (120, 80))],
        ids=["to fit", "no more than twice"],
    )
    def test_it_is_enlarged(
        self, tmp_path: Path, within: tuple[int, int], size: tuple[int, int]
    ) -> None:
        file = tmp_path / "wall.zip"
        with zipfile.ZipFile(file, "w") as opened:
            opened.writestr(_TILE.image, b"")
        tile = Image.new("RGB", (60, 40))
        with patch.object(panels_module, "load_panel_pil", return_value=tile) as load:
            assert enlarge_tile(file, _TILE, within).size == size
        assert load.call_args.args[0].name == "CRASH.jpg"

    def test_it_is_cut_to_its_shape(self, tmp_path: Path) -> None:
        file = tmp_path / "wall.zip"
        with zipfile.ZipFile(file, "w") as opened:
            opened.writestr(_TILE.image, b"")
        tile = Image.new("RGB", (60, 40))
        upper_left = ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))
        with patch.object(panels_module, "load_panel_pil", return_value=tile):
            picture = enlarge_tile(file, _TILE, (60, 40), upper_left)
        assert picture.getpixel((2, 2)) == (*_BLACK, _OPAQUE)
        assert picture.getpixel((57, 37)) == (*_BLACK, _CLEAR)


class _Loading:
    """A loader, what it handed back, and its threads."""

    def __init__(self) -> None:
        self.place: PanelPlace | None = MagicMock()
        self.scheduler = FakeScheduler()
        self.got: list[LoadedPanel] = []
        self.workers: list[Thread] = []
        self.panels = MagicMock()
        self.panels.find.side_effect = lambda _tile: self.place
        self.loader = WallPanelLoader(self.scheduler, self.panels)

    def start_thread(self, **kwargs: object) -> Thread:
        worker = Thread(**kwargs)  # ty: ignore[invalid-argument-type]
        self.workers.append(worker)
        return worker

    def load(self) -> None:
        self.loader.load(Path("wall.zip"), _TILE, (80, 40), self.got.append)

    def finish(self) -> None:
        for worker in self.workers:
            worker.join(_WAIT_SECS)
            assert not worker.is_alive()


@pytest.fixture
def loading() -> Iterator[_Loading]:
    made = _Loading()
    with (
        patch.object(panels_module, "Thread", side_effect=made.start_thread),
        patch.object(panels_module, "cut_panel", return_value=Image.new("RGB", (80, 40))),
        patch.object(panels_module, "enlarge_tile", return_value=Image.new("RGB", (60, 40))),
    ):
        yield made
        made.finish()


class TestLoading:
    def test_the_panel_is_handed_back_in_rgba(self, loading: _Loading) -> None:
        loading.load()
        loading.finish()
        (got,) = loading.got
        assert got.is_whole
        assert got.picture is not None
        assert (got.picture.size, got.picture.mode) == ((80, 40), "RGBA")

    def test_with_no_panel_to_be_had_it_is_the_tile(self, loading: _Loading) -> None:
        loading.place = None
        loading.load()
        loading.finish()
        (got,) = loading.got
        assert not got.is_whole
        assert got.picture is not None
        assert (got.picture.size, got.picture.mode) == ((60, 40), "RGBA")

    def test_a_panel_that_cannot_be_cut_is_logged_and_is_the_tile(
        self, loading: _Loading, loguru_sink: list[str]
    ) -> None:
        with patch.object(panels_module, "cut_panel", side_effect=KeyError("012.jpg")):
            loading.load()
            loading.finish()
        assert [(each.is_whole, each.picture is None) for each in loading.got] == [(False, False)]
        assert any('panel of the wall\'s tile "CRASH"' in line for line in loguru_sink)

    def test_with_neither_it_is_handed_back_empty(self, loading: _Loading) -> None:
        loading.place = None
        with patch.object(panels_module, "enlarge_tile", side_effect=OSError("torn")):
            loading.load()
            loading.finish()
        assert loading.got == [LoadedPanel(None, is_whole=False)]

    @pytest.mark.parametrize("overtake", [True, False], ids=["overtaken", "called off"])
    def test_a_panel_no_longer_wanted_is_dropped(self, loading: _Loading, overtake: bool) -> None:
        waiting: list = []
        with patch.object(loading.scheduler, "schedule_once", side_effect=waiting.append):
            loading.load()
            if overtake:
                loading.load()
            else:
                loading.loader.cancel()
            loading.finish()
        for deliver in waiting:
            deliver()
        assert len(loading.got) == overtake

    def test_a_panel_overtaken_while_its_page_is_looked_for_is_not_cut(
        self, loading: _Loading
    ) -> None:
        """The volumes may be scanned to find it, and the reader has gone on by then."""
        found = Event()

        def find(_tile: object) -> PanelPlace | None:
            assert found.wait(_WAIT_SECS)
            return loading.place

        with (
            patch.object(loading.panels, "find", side_effect=find),
            patch.object(
                panels_module, "cut_panel", return_value=Image.new("RGB", (80, 40))
            ) as cut,
        ):
            for _ in range(3):
                loading.load()
            found.set()
            loading.finish()
        cut.assert_called_once()
        assert len(loading.got) == 1

    def test_asked_for_on_its_page_it_is_shown_there(self, loading: _Loading) -> None:
        view = PageView(((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)), "#000000", with_panel=False)
        page = Image.new("RGBA", (20, 30))
        with patch.object(panels_module, "show_on_page", return_value=page) as show:
            loading.loader.load(Path("wall.zip"), _TILE, (80, 40), loading.got.append, view)
            loading.finish()
        show.assert_called_once_with(loading.place, view, (80, 40))
        (got,) = loading.got
        assert got.is_whole
        assert got.picture is not None
        assert got.picture.size == page.size
