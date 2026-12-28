"""Tests for the finding of the wall of signs' pictures, and its review page."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import generate_sign_tiles as gen
import pytest
import wall_cutting as cutting
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.panel_boxes import PagePanelBoxes, PanelBox
from barks_reader.core.sign_wall import SIGN_KINDS, SignTile, read_sign_wall
from cryptography.fernet import Fernet
from PIL import Image
from sign_tiles import Sign, pick_signs, read_signs
from sound_effect_tiles import Box, Place
from wall_cutting import CutTile

if TYPE_CHECKING:
    from pathlib import Path

ANDES = "Lost in the Andes!"
PANELS = [PanelBox(1, 100, 100, 999, 699, 900, 600), PanelBox(2, 1100, 100, 1999, 699, 900, 600)]
PAGE = PagePanelBoxes("042", 2200, 3000, PanelBox(0, 0, 0, 2199, 2999, 2200, 3000), PANELS)
PLACE = Place(7, "042", 1)
SIGN = Sign("KEEP OUT!", ANDES, "7", PLACE, Box(300, 300, 500, 400), Box(100, 100, 1000, 700))
LINES = "[Warnings and notices]\nKEEP OUT! = 7/042/1  # a doubt"


def stored(**changes: str) -> dict[str, str]:
    """Return what the index has for a sign."""
    fields = {
        "title": ANDES,
        "fanta_vol": "7",
        "fanta_page": "042",
        "comic_page": "7",
        "content_id": "1",
        "content_raw": "KEEP\nOUT!",
        "panel_num": "1",
        "speaker": "",
        "type": "background",
    }
    return {**fields, **changes}


def ocr_group(**changes: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return the same sign as the OCR has it, in the page's first panel."""
    corners = [[300, 300], [500, 300], [500, 400], [300, 400]]
    group = {"ai_text": "KEEP\nOUT!", "type": "background", "panel_num": 1, "text_box": corners}
    return {**group, **changes}


class TestSignsOnPage:
    def test_where_a_sign_is_and_what_it_says(self) -> None:
        assert gen.signs_on_page([stored()], {"1": ocr_group()}, PAGE) == [SIGN]

    def test_the_panel_is_the_one_the_ocr_has(self) -> None:
        (found,) = gen.signs_on_page([stored(panel_num="2")], {"1": ocr_group()}, PAGE)
        assert found.place == PLACE

    def test_a_sign_whose_number_has_changed_is_the_same_sign(self) -> None:
        groups = {"1": ocr_group(ai_text="PIES"), "9": ocr_group()}
        assert gen.signs_on_page([stored()], groups, PAGE) == [SIGN]

    def test_the_same_words_twice_are_two_signs(self) -> None:
        second = [[1200, 300], [1400, 300], [1400, 400], [1200, 400]]
        groups = {"1": ocr_group(), "2": ocr_group(panel_num=2, text_box=second)}
        found = gen.signs_on_page([stored(), stored(content_id="2")], groups, PAGE)
        assert [sign.place.panel for sign in found] == [1, 2]

    @pytest.mark.parametrize(
        "groups",
        [
            {},
            {"1": ocr_group(type="dialogue")},
            {"1": ocr_group(ai_text="KEEP IN!")},
            {"1": ocr_group(panel_num=-1)},
            {"1": ocr_group(panel_num=3)},
            {"1": ocr_group(panel_num=2)},
            {"1": ocr_group(text_box=[[300, 300], [300, 300]])},
        ],
        ids=["gone", "no sign", "corrected", "no panel", "no such panel", "another's", "no box"],
    )
    def test_one_whose_place_is_not_known_is_passed_over(
        self, groups: dict[str, dict[str, Any]]
    ) -> None:
        assert gen.signs_on_page([stored()], groups, PAGE) == []

    def test_a_one_pager_is_itself_and_not_the_story_it_is_printed_beside(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        one_pager = cutting.ONE_PAGERS[0]
        monkeypatch.setattr(cutting, "_ONE_PAGER_AT", {(7, "042"): one_pager})
        (found,) = gen.signs_on_page([stored()], {"1": ocr_group()}, PAGE)
        assert found.title == gen.ENUM_TO_STR_TITLE[one_pager]


class TestFindSigns:
    @staticmethod
    def _find(tmp_path: Path) -> list[Sign]:
        database = MagicMock()
        database.get_fantagraphics_panel_segments_volume_dir.return_value = tmp_path
        database.get_fantagraphics_restored_volume_image_dir.return_value = tmp_path
        (tmp_path / "ocr.json").write_text(json.dumps({"groups": {"1": ocr_group()}}))
        (tmp_path / "042.json").touch()
        with (
            patch.object(gen, "TitlePanelBoxes") as boxes,
            patch.object(
                gen, "get_ocr_prelim_groups_json_file", return_value=tmp_path / "ocr.json"
            ),
        ):
            boxes.return_value.get_panel_boxes.return_value = PAGE
            return gen.find_signs(database, [stored()])

    def test_the_signs_of_every_page(self, tmp_path: Path) -> None:
        (tmp_path / "042.png").touch()
        assert self._find(tmp_path) == [SIGN]

    def test_a_page_with_no_picture_is_passed_over(self, tmp_path: Path) -> None:
        assert self._find(tmp_path) == []


def test_the_review_page_has_the_wall_and_what_was_left_off() -> None:
    tiles = pick_signs(read_signs(LINES), [SIGN])
    other = Sign("PIES", ANDES, "7", Place(7, "042", 2), SIGN.box, SIGN.panel)
    page = gen.review_page(
        '<script type="application/json">WALL_DATA</script>',
        tiles,
        {PLACE: "data:a panel"},
        {"KEEP OUT!": CutTile(b"a tile", 1.5)},
        [other],
    )
    found = re.fullmatch(r'<script type="application/json">(.*)</script>', page)
    assert found
    data = json.loads(found[1])
    assert data["wall"]["kinds"] == list(SIGN_KINDS)
    assert data["wall"]["file"] == "scripts/sign_choices.txt"
    assert data["kept"] == {"KEEP OUT!": "7/042/1"}
    assert data["images"] == {"7/042/1": "data:a panel"}
    assert data["others"] == [{"name": "PIES", "place": "7/042/2", "from": f"{ANDES}, 1948"}]
    (tile,) = data["tiles"]
    assert (tile["kind"], tile["note"]) == ("Warnings and notices", "a doubt")
    assert tile["picture"] == tile["proposed"] == f"7/042/1 @ {SIGN.crop}"
    assert tile["panels"] == [
        {"place": "7/042/1", "from": f"{ANDES}, 1948", "aspect": 1.5, "crop": list(SIGN.crop)}
    ]


class TestWallTable:
    @staticmethod
    def _table(*signs: Sign) -> list[SignTile]:
        lines = "".join(f"{sign.words} = {sign.place}\n" for sign in signs)
        tiles = pick_signs(read_signs(f"[For sale]\n{lines}"), signs)
        return gen.wall_table(tiles, {sign.words: CutTile(b"", 1.5) for sign in signs})

    def test_a_row_says_what_it_is_and_where_the_picture_is_from(self) -> None:
        assert self._table(SIGN) == [
            SignTile(
                name="KEEP OUT!",
                kind="For sale",
                title=Titles.LOST_IN_THE_ANDES,
                page="7",
                volume=7,
                fanta_page="042",
                panel=1,
                image="tiles/001.jpg",
                aspect=1.5,
            )
        ]

    def test_they_are_by_the_year_of_the_story_and_then_by_the_page(self) -> None:
        later = replace(SIGN, words="A", title="The Many Faces of Magica De Spell")
        next_page = replace(SIGN, words="B", place=Place(7, "043", 1))
        earlier = replace(SIGN, words="C", title="Donald Duck Finds Pirate Gold")
        rows = self._table(later, next_page, SIGN, earlier)
        assert [row.name for row in rows] == ["C", "KEEP OUT!", "B", "A"]
        assert [row.image for row in rows] == [f"tiles/00{number}.jpg" for number in range(1, 5)]

    def test_a_one_pager_has_no_page_to_open_at(self) -> None:
        one_pager = replace(SIGN, title=gen.ENUM_TO_STR_TITLE[Titles.IF_THE_HAT_FITS])
        assert [row.page for row in self._table(one_pager)] == [None]


@pytest.mark.parametrize(("with_page", "with_wall"), [(True, False), (False, True), (False, False)])
def test_main_writes_what_is_asked_for(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    with_page: bool,
    with_wall: bool,
) -> None:
    monkeypatch.setenv("BARKS_ZIPS_KEY", Fernet.generate_key().decode())
    page_image = tmp_path / "042.png"
    Image.new("RGB", (2200, 3000), "white").save(page_image)
    (tmp_path / "choices.txt").write_text(LINES)
    review_file, wall_file = tmp_path / "out" / "wall.html", tmp_path / "Signs.zip"
    with (
        patch.object(gen, "SearchEngine") as engine,
        patch.object(gen, "ComicsDatabase"),
        patch.object(gen, "find_signs", return_value=[SIGN]),
        patch.object(gen, "CHOICES_FILE", tmp_path / "choices.txt"),
        patch.object(cutting, "page_image_file", return_value=page_image),
        patch.object(cutting, "sharp_page_image_file", return_value=page_image),
        patch.object(cutting.os, "cpu_count", return_value=1),
        patch.object(gen, "load_dotenv"),
    ):
        engine.return_value.iter_all_stored_fields.return_value = [
            stored(),
            stored(type="dialogue"),
        ]
        gen.main(
            indexes_dir=tmp_path,
            review_file=review_file if with_page else None,
            wall_file=wall_file if with_wall else None,
        )
    assert review_file.is_file() == with_page
    assert wall_file.is_file() == with_wall
    if with_page:
        assert "KEEP OUT!" in review_file.read_text(encoding="utf-8")
    if with_wall:
        assert [tile.name for tile in read_sign_wall(wall_file)] == ["KEEP OUT!"]
    said = capsys.readouterr().out
    assert "1 signs in the index, 1 of them with a picture." in said
    assert "1 on the wall, from 1 stories, and 0 left off." in said
