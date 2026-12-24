"""Tests for the finding and cutting of the sound effects wall's tiles, and its review page."""

# cspell:ignore CLIK

from __future__ import annotations

import json
import re
import zipfile
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import generate_sound_effect_tiles as gen
import pytest
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.panel_boxes import PagePanelBoxes, PanelBox
from barks_reader.core.sound_effects import SoundEffectTile, read_wall
from cryptography.fernet import Fernet
from PIL import Image
from sound_effect_tiles import Box, Lettering, Place, Tile

if TYPE_CHECKING:
    from pathlib import Path

# The real title, since the review page has the year of each story.
ANDES = "Lost in the Andes!"
PANEL = PanelBox(1, 100, 100, 999, 699, 900, 600)
PAGE = PagePanelBoxes("042", 2000, 3000, PanelBox(0, 0, 0, 1999, 2999, 2000, 3000), [PANEL])


def stored(text: str = "CRASH!", group_id: str = "3") -> dict[str, str]:
    """Return the index's stored fields for a sound effect."""
    return {
        "title": ANDES,
        "fanta_vol": "7",
        "fanta_page": "042",
        "comic_page": "7",
        "content_id": group_id,
        "content_raw": text,
        "speaker": "none",
        "type": "sound_effect",
    }


def ocr_group(**changes: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return the OCR's group for the same sound effect."""
    corners = [[300, 300], [500, 300], [500, 400], [300, 400]]
    group = {"ai_text": "CRASH!", "type": "sound_effect", "panel_num": 1, "text_box": corners}
    return {**group, **changes}


def lettering(word: str = "CRASH", group_id: str = "3") -> Lettering:
    """Return the same sound effect as the wall has it."""
    return Lettering(
        ANDES,
        "7",
        Place(7, "042", 1),
        group_id,
        (word,),
        1,
        Box(300, 300, 500, 400),
        Box(100, 100, 1000, 700),
    )


class TestLetteringsOnPage:
    def test_joins_the_index_to_the_ocr(self) -> None:
        assert gen.letterings_on_page([stored()], {"3": ocr_group()}, PAGE) == [lettering()]

    @pytest.mark.parametrize(
        "groups",
        [
            {},
            {"3": ocr_group(type="dialogue")},
            {"3": ocr_group(ai_text="CRUSH!")},
            {"3": ocr_group(panel_num=-1)},
            {"3": ocr_group(panel_num=2)},
            {"3": ocr_group(text_box=[[1200, 300], [1400, 400]])},
        ],
        ids=["gone", "of another type", "reworded", "in no panel", "no such panel", "outside it"],
    )
    def test_leaves_out_one_whose_place_is_not_known(
        self, groups: dict[str, dict[str, Any]]
    ) -> None:
        assert gen.letterings_on_page([stored()], groups, PAGE) == []

    def test_leaves_out_one_with_no_word(self) -> None:
        groups = {"3": ocr_group(ai_text="!")}

        assert gen.letterings_on_page([stored("!")], groups, PAGE) == []

    def test_a_box_off_the_page_is_cut_to_it(self) -> None:
        groups = {"3": ocr_group(text_box=[[150.4, -20], [600, 400]])}

        (found,) = gen.letterings_on_page([stored()], groups, PAGE)

        assert found.box == Box(150, 0, 600, 400)


class TestFindLetterings:
    @pytest.fixture
    def database(self, tmp_path: Path) -> MagicMock:
        """Return a database of one volume, with the page's three files."""
        segments = {
            "size": [2000, 3000],
            "overall_bounds": [0, 0, 2000, 3000],
            "panels": [[100, 100, 900, 600]],
        }
        (tmp_path / "042.json").write_text(json.dumps(segments))
        (tmp_path / "042-easyocr-gemini-prelim-groups.json").write_text(
            json.dumps({"groups": {"3": ocr_group()}})
        )
        (tmp_path / "042.png").touch()
        database = MagicMock()
        database.get_fantagraphics_panel_segments_volume_dir.return_value = tmp_path
        database.get_fantagraphics_restored_ocr_prelim_volume_dir.return_value = tmp_path
        database.get_fantagraphics_restored_volume_image_dir.return_value = tmp_path
        return database

    def test_finds_an_effect_by_its_pages_files(self, database: MagicMock) -> None:
        assert gen.find_letterings(database, [stored()]) == [lettering()]

    @pytest.mark.parametrize(
        "missing", ["042.json", "042-easyocr-gemini-prelim-groups.json", "042.png"]
    )
    def test_a_page_without_one_of_them_is_passed_over(
        self, database: MagicMock, tmp_path: Path, missing: str
    ) -> None:
        (tmp_path / missing).unlink()

        assert gen.find_letterings(database, [stored()]) == []


class TestCutTiles:
    def test_a_tile_is_its_box_of_the_page_at_the_walls_height(self, tmp_path: Path) -> None:
        page = Image.new("RGB", (400, 400), "white")
        page.paste((255, 0, 0), (100, 100, 300, 200))
        page.save(tmp_path / "page.png")

        gen.cut_tiles(tmp_path / "page.png", {tmp_path / "tile.jpg": Box(100, 100, 300, 200)})

        with Image.open(tmp_path / "tile.jpg") as tile:
            assert tile.size == (2 * gen.TILE_HEIGHT, gen.TILE_HEIGHT)
            corner = tile.getpixel((5, 5))
        # Red, as near as a JPEG has it.
        assert corner == pytest.approx((255, 0, 0), abs=10)


def wall_data(page: str) -> dict[str, Any]:
    """Return the wall a review page was written with."""
    found = re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.DOTALL)
    assert found
    return json.loads(found[1])


class TestReviewPage:
    def test_has_the_tiles_and_the_choices(self) -> None:
        tile = Tile("CRASH", 169, lettering(), (lettering(group_id="4"),), ("CLIK",))
        template = gen.REVIEW_TEMPLATE.read_text(encoding="utf-8")

        data = wall_data(
            gen.review_page(template, [tile], {"CRASH": Place(7, "042", 1), "POW": None})
        )

        assert data["kept"] == {"CRASH": "7/042/1", "POW": "drop"}
        (shown,) = data["tiles"]
        assert (shown["word"], shown["count"], shown["also"]) == ("CRASH", 169, ["CLIK"])
        assert shown["letterings"][0] == {
            "place": "7/042/1",
            "from": f"{ANDES}, 1948",
            "image": "images/07-042-3.jpg",
            "aspect": pytest.approx(256 / 156, abs=0.001),
        }
        assert shown["letterings"][1]["image"] == "images/07-042-4.jpg"

    def test_has_only_so_many_letterings_of_a_word(self) -> None:
        others = tuple(lettering(group_id=str(number)) for number in range(20))

        shown = gen.shown_letterings(Tile("CRASH", 21, lettering(), others))

        assert len(shown) == gen.MAX_LETTERINGS
        assert shown[0] == lettering()


class TestWallTable:
    def test_a_row_says_where_the_picture_is_from(self) -> None:
        tile = Tile("CRASH", 169, lettering(), (lettering(group_id="4"),), ("CLIK",))

        assert gen.wall_table([tile]) == [
            SoundEffectTile(
                word="CRASH",
                count=169,
                also=("CLIK",),
                title=Titles.LOST_IN_THE_ANDES,
                page="7",
                volume=7,
                fanta_page="042",
                panel=1,
                image="tiles/07-042-3.jpg",
                aspect=1.641,
            )
        ]

    def test_a_one_pager_has_no_page_to_open_at(self) -> None:
        one_pager = replace(lettering(), title=ENUM_TO_STR_TITLE[Titles.IF_THE_HAT_FITS])

        (row,) = gen.wall_table([Tile("CRASH", 1, one_pager, ())])

        assert row.page is None


class TestWriteWallFile:
    KEY = Fernet.generate_key().decode()

    def test_has_the_table_and_each_picture_encrypted(self, tmp_path: Path) -> None:
        (tmp_path / "07-042-3.jpg").write_bytes(b"a picture")
        # Two words with one picture, as they can be given by hand.
        table = gen.wall_table([Tile(word, 1, lettering(), ()) for word in ("CRASH", "CLIK")])
        wall_file = tmp_path / "Sound Effects.zip"
        wall_file.write_bytes(b"the last one")

        gen.write_wall_file(wall_file, table, tmp_path, self.KEY)

        assert read_wall(wall_file) == tuple(table)
        with zipfile.ZipFile(wall_file) as archive:
            assert archive.namelist() == ["tiles.json", "tiles/07-042-3.jpg"]
            stored_picture = archive.read("tiles/07-042-3.jpg")
        assert Fernet(self.KEY).decrypt(stored_picture) == b"a picture"
        assert list(tmp_path.glob("*.part")) == []

    def test_a_picture_that_is_missing_leaves_the_last_wall_alone(self, tmp_path: Path) -> None:
        wall_file = tmp_path / "Sound Effects.zip"
        wall_file.write_bytes(b"the last one")
        table = gen.wall_table([Tile("CRASH", 1, lettering(), ())])

        with pytest.raises(FileNotFoundError):
            gen.write_wall_file(wall_file, table, tmp_path, self.KEY)

        assert wall_file.read_bytes() == b"the last one"


@pytest.mark.parametrize("with_wall_file", [False, True])
def test_main_writes_the_page_and_every_image_it_names(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    with_wall_file: bool,
) -> None:
    monkeypatch.setenv("BARKS_ZIPS_KEY", TestWriteWallFile.KEY)
    wall_file = tmp_path / "Sound Effects.zip"
    Image.new("RGB", (2000, 3000), "white").save(tmp_path / "042.png")
    engine = MagicMock()
    engine.return_value.iter_all_stored_fields.return_value = [
        stored(),
        stored("SNAP", group_id="4"),
        {**stored("HELLO", group_id="5"), "type": "dialogue"},
    ]
    with (
        patch.object(gen, "SearchEngine", engine),
        patch.object(gen, "ComicsDatabase"),
        patch.object(gen, "find_letterings", return_value=[lettering()]),
        patch.object(gen, "page_image_file", return_value=tmp_path / "042.png"),
        patch.object(gen, "read_choices", return_value={}),
        patch.object(gen.os, "cpu_count", return_value=1),
        patch.object(gen, "load_dotenv"),
    ):
        gen.main(
            indexes_dir=tmp_path,
            output_dir=tmp_path / "out",
            wall_file=wall_file if with_wall_file else None,
        )

    data = wall_data((tmp_path / "out" / "index.html").read_text(encoding="utf-8"))
    images = [one["image"] for tile in data["tiles"] for one in tile["letterings"]]
    assert images == ["images/07-042-3.jpg"]
    assert all((tmp_path / "out" / image).is_file() for image in images)
    assert "No picture for 1: SNAP." in capsys.readouterr().out
    assert wall_file.is_file() == with_wall_file
    if with_wall_file:
        assert [tile.word for tile in read_wall(wall_file)] == ["CRASH"]
