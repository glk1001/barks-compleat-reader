"""Tests for the reading of the wall of splashes' picks, and the cutting of their tiles."""

from __future__ import annotations

import io
import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Self
from unittest.mock import MagicMock, patch

import generate_splash_tiles as gen
import pytest
import wall_cutting as cutting
import whole_panels
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comics_consts import PageType
from barks_reader.core.splash_wall import SplashTile, get_kind_of_splash, read_splash_wall
from cryptography.fernet import Fernet
from PIL import Image
from sound_effect_tiles import ChoicesError
from splash_tiles import CHOICES_FILE, read_splash_choices
from whole_panels import PickedPanel

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

BIN = Titles.FORBIDIUM_MONEY_BIN_THE
VOLUME_TITLE = "Carl Barks Vol. 22"
# A page of 100 by 200: a small panel in the corner of the big one, which goes round it.
OUTLINE = [[40, 0], [99, 0], [99, 119], [0, 119], [0, 40], [40, 40]]
SEGMENTS: dict[str, Any] = {
    "size": [100, 200],
    "overall_bounds": [0, 0, 99, 199],
    "panels": [[0, 0, 38, 38], [0, 0, 100, 120], [0, 122, 100, 78]],
    "outlines": [None, OUTLINE, None],
}


class TestReadSplashChoices:
    def test_a_story_and_its_pages(self) -> None:
        text = "# a note\n\nThe Forbidium Money Bin = 6, 15\nLost in the Andes! = 17\n"
        assert read_splash_choices(text) == {BIN: ["6", "15"], Titles.LOST_IN_THE_ANDES: ["17"]}

    @pytest.mark.parametrize(
        "text",
        [
            "The Forbidium Money Bin",
            "The Forbidium Money Bin = ",
            "The Forbidium Money Bin = six",
            "Pies = 6",
            "The Forbidium Money Bin = 6\nThe Forbidium Money Bin = 15",
        ],
    )
    def test_a_line_that_is_not_that_is_named(self, text: str) -> None:
        with pytest.raises(ChoicesError, match=r"^Line \d is no story and its pages"):
            read_splash_choices(text)

    def test_the_picks_are_all_tagged_as_splashes(self) -> None:
        choices = read_splash_choices(CHOICES_FILE.read_text(encoding="utf-8"))
        tiles = [
            SplashTile(title, page, 1, "001", 1, "", 1.0)
            for title, pages in choices.items()
            for page in pages
        ]
        assert [tile.name for tile in tiles if get_kind_of_splash(tile) is None] == []


@pytest.fixture
def database() -> MagicMock:
    database = MagicMock()
    database.get_comic_book.return_value.get_fanta_volume.return_value = 22
    database.get_fantagraphics_volume_title.return_value = VOLUME_TITLE
    return database


@pytest.fixture
def builder() -> MagicMock:
    """Lay each story out as a cover, then pages 6 and 7."""
    pages = [
        SimpleNamespace(
            display_page_num=page,
            page_type=page_type,
            srce_page=SimpleNamespace(page_filename=f"/volume/{fanta_page}.jpg"),
        )
        for page, page_type, fanta_page in (
            ("6", PageType.COVER, "050"),
            ("6", PageType.BODY, "056"),
            ("7", PageType.BODY, "057"),
        )
    ]
    builder = MagicMock()
    builder.build.return_value.page_map = dict(enumerate(pages))
    return builder


@pytest.fixture
def segments_dir(tmp_path: Path) -> Path:
    volume_dir = tmp_path / "segments" / VOLUME_TITLE
    volume_dir.mkdir(parents=True)
    (volume_dir / "056.json").write_text(json.dumps(SEGMENTS), encoding="utf-8")
    plain = {**SEGMENTS, "panels": [[0, 0, 100, 60], [0, 62, 100, 60]], "outlines": [None, None]}
    (volume_dir / "057.json").write_text(json.dumps(plain), encoding="utf-8")
    return volume_dir.parent


class TestFindSplashes:
    def test_a_pick_is_its_page_s_splash_panel(
        self, database: MagicMock, builder: MagicMock, segments_dir: Path
    ) -> None:
        (splash,) = gen.find_splashes(database, builder, segments_dir, {BIN: ["6"]})
        file = segments_dir / VOLUME_TITLE / "056.json"
        assert splash == PickedPanel(BIN, "6", 22, "056", 2, file)

    def test_they_are_in_the_order_of_their_years(
        self, database: MagicMock, builder: MagicMock, segments_dir: Path
    ) -> None:
        choices = {BIN: ["6"], Titles.LOST_IN_THE_ANDES: ["6"]}
        found = gen.find_splashes(database, builder, segments_dir, choices)
        assert [splash.title for splash in found] == [Titles.LOST_IN_THE_ANDES, BIN]

    @pytest.mark.parametrize(
        ("page", "message"),
        [("7", 'Money Bin" page 7 has no splash'), ("9", 'Money Bin" has no page 9')],
    )
    def test_a_pick_that_is_no_splash_is_named(
        self,
        database: MagicMock,
        builder: MagicMock,
        segments_dir: Path,
        page: str,
        message: str,
    ) -> None:
        with pytest.raises(ChoicesError, match=message):
            gen.find_splashes(database, builder, segments_dir, {BIN: [page]})


@pytest.fixture
def page_image(tmp_path: Path) -> Path:
    """Return the page four times the size, red all over."""
    file = tmp_path / "056.png"
    Image.new("RGB", (400, 800), "red").save(file)
    return file


@pytest.fixture
def splash(segments_dir: Path) -> PickedPanel:
    return PickedPanel(BIN, "6", 22, "056", 2, segments_dir / VOLUME_TITLE / "056.json")


def test_the_corner_a_splash_gave_up_is_as_dark_as_the_wall(
    page_image: Path, splash: PickedPanel
) -> None:
    cut = whole_panels.cut_whole_panel(page_image, splash, 720)
    with Image.open(io.BytesIO(cut.image)) as tile:
        corner = tile.convert("RGB").getpixel((20, 20))
        middle = tile.convert("RGB").getpixel((tile.width // 2, tile.height * 3 // 4))
    assert isinstance(corner, tuple)
    assert isinstance(middle, tuple)
    assert max(corner) < 40  # noqa: PLR2004
    assert middle[0] > 200  # noqa: PLR2004


class _Here:
    """A pool that does its work in this process, where the patches are."""

    def __init__(self, max_workers: int) -> None:
        del max_workers

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def map(self, work: Any, *args: Any) -> Iterator[Any]:  # noqa: ANN401
        return map(work, *args)


def test_the_wall_s_file_is_one_the_app_reads(
    tmp_path: Path,
    database: MagicMock,
    builder: MagicMock,
    segments_dir: Path,
    page_image: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(gen.KEY_VARIABLE, Fernet.generate_key().decode())
    choices = tmp_path / "choices.txt"
    choices.write_text("The Forbidium Money Bin = 6\n", encoding="utf-8")
    wall_file = tmp_path / "wall.zip"
    with (
        patch.object(gen, "CHOICES_FILE", choices),
        patch.object(gen, "ComicsDatabase", return_value=database),
        patch.object(gen, "make_layout_builder", return_value=builder),
        patch.object(whole_panels, "sharp_page_image_file", return_value=page_image),
        patch.object(whole_panels, "ProcessPoolExecutor", _Here),
        patch.object(gen, "load_dotenv"),
    ):
        gen.main(segments_dir)
        assert not wall_file.exists()
        gen.main(segments_dir, wall_file)

    (tile,) = read_splash_wall(wall_file)
    assert (tile.title, tile.page, tile.volume, tile.fanta_page, tile.panel) == (
        BIN,
        "6",
        22,
        "056",
        2,
    )
    assert tile.image == "tiles/001.jpg"


def test_a_tile_may_be_higher_and_on_another_ground() -> None:
    cut = cutting.tile_from(Image.new("RGBA", (900, 900)), 600, "#000000")
    with Image.open(io.BytesIO(cut.image)) as tile:
        assert tile.size == (600, 600)
        assert tile.getpixel((9, 9)) == (0, 0, 0)
