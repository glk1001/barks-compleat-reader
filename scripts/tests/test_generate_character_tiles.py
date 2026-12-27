"""Tests for the finding of the wall of characters' panels, its sheets and its review page."""

from __future__ import annotations

import base64
import io
import json
import re
from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import generate_character_tiles as gen
import pytest
from barks_fantagraphics.barks_tags_data import BARKS_HEARD_ONLY
from barks_fantagraphics.barks_tags_enums import Tags
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.panel_boxes import PagePanelBoxes, PanelBox
from barks_reader.core.character_wall import CharacterTile, read_characters
from character_tiles import Crop, Picture, Sighting
from cryptography.fernet import Fernet
from PIL import Image
from sound_effect_tiles import Box, ChoicesError, Place

if TYPE_CHECKING:
    from pathlib import Path

ANDES = "Lost in the Andes!"
PANELS = [PanelBox(1, 100, 100, 999, 699, 900, 600), PanelBox(2, 1100, 100, 1999, 699, 900, 600)]
PAGE = PagePanelBoxes("042", 2200, 3000, PanelBox(0, 0, 0, 2199, 2999, 2200, 3000), PANELS)
STORIES = {"1": (ANDES, "7")}


def ocr_group(speaker: str = "Zippo", **changes: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return a balloon in the page's first panel."""
    corners = [[300, 300], [500, 300], [500, 400], [300, 400]]
    group = {
        "ai_text": "HELLO\nTHERE!",
        "type": "dialogue",
        "panel_num": 1,
        "text_box": corners,
        "speaker": speaker,
        "identified_by": ["balloon-tail"],
    }
    return {**group, **changes}


def sighting(panel: int = 1, title: str = ANDES, page: str = "7", *, says: bool = True) -> Sighting:
    """Return a panel of the page."""
    return Sighting(
        title,
        page,
        Place(7, "042", panel),
        Box(100, 100, 1000, 700),
        lines=("HI!",) if says else (),
    )


ZIPPO = gen.Character("Zippo", frozenset({"Zippo"}), frozenset({ANDES}), 1, {ANDES: ("7",)})


class TestWallCharacters:
    def test_the_three_with_no_tag_open_it_and_those_in_most_stories_follow(self) -> None:
        characters = gen.wall_characters()
        names = [character.name for character in characters]
        assert names[:4] == [*gen.UNTAGGED, Tags.DAISY.value]
        assert len(set(names)) == len(names)
        counts = [character.num_stories for character in characters[3:]]
        assert counts == sorted(counts, reverse=True)
        assert counts[-1] == 1

    def test_the_one_offs_are_by_the_year_of_their_story(self) -> None:
        one_offs = [one for one in gen.wall_characters() if one.num_stories == 1]
        years = [gen.story_of(next(iter(one.titles))).submitted_year for one in one_offs]
        assert years == sorted(years)

    def test_one_only_ever_heard_is_not_there(self) -> None:
        names = {character.name for character in gen.wall_characters()}
        assert Tags.CLIPSKI.value not in names
        assert Tags.SWAMPHOLE_MCDUCK.value in names

    def test_a_story_a_character_is_only_heard_in_is_not_one_to_cut_from(self) -> None:
        (daisy,) = (one for one in gen.wall_characters() if one.name == Tags.DAISY.value)
        heard = {
            gen.ENUM_TO_STR_TITLE[title] for tag, title in BARKS_HEARD_ONLY if tag == Tags.DAISY
        }
        assert heard
        assert not heard & daisy.titles
        assert daisy.num_stories == len(daisy.titles) + len(heard)

    def test_the_tags_that_sort_stories_are_no_characters(self) -> None:
        names = {character.name for character in gen.wall_characters()}
        assert Tags.GYRO_GEARLOOSE.value in names
        assert Tags.GYRO_IN_GG.value not in names


class TestSightingsOnPage:
    def test_who_speaks_in_a_panel_and_who_else(self) -> None:
        groups = {
            "1": ocr_group(),
            "2": ocr_group("Donald"),
            "3": ocr_group("none", type="narration"),
        }
        found = gen.sightings_on_page(STORIES, groups, PAGE, 7)
        assert found["Zippo"] == [
            Sighting(
                title=ANDES,
                story_page="7",
                place=Place(7, "042", 1),
                panel=Box(100, 100, 1000, 700),
                texts=(Box(300, 300, 500, 400),) * 3,
                lines=("HELLO THERE!",),
                is_placed=True,
                others=("Donald",),
            )
        ]
        assert set(found) == {"", "Zippo", "Donald"}

    def test_a_voice_from_outside_the_panel_is_not_drawn_in_it(self) -> None:
        groups = {"1": ocr_group(identified_by=["off-panel"]), "2": ocr_group("Donald")}
        found = gen.sightings_on_page(STORIES, groups, PAGE, 7)
        assert "Zippo" not in found
        assert found["Donald"][0].others == ("Zippo",)

    def test_a_speaker_nothing_points_to_is_not_placed(self) -> None:
        found = gen.sightings_on_page(STORIES, {"1": ocr_group(identified_by=None)}, PAGE, 7)
        assert not found["Zippo"][0].is_placed

    def test_every_panel_is_there_for_one_who_says_nothing(self) -> None:
        found = gen.sightings_on_page(STORIES, {"1": ocr_group(type="sound_effect")}, PAGE, 7)
        assert [one.place.panel for one in found[""]] == [1, 2]
        assert not any(one.lines or one.texts for one in found[""])
        assert set(found) == {""}


class TestFindSightings:
    def test_a_one_pager_is_itself_and_not_the_story_it_is_printed_beside(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        one_pager = gen.ONE_PAGERS[0]
        monkeypatch.setattr(gen, "_ONE_PAGER_AT", {(7, "042"): one_pager})
        for name in ("042.json", "042.png"):
            (tmp_path / name).write_text(json.dumps({"groups": {"1": ocr_group()}}))
        monkeypatch.setattr(
            gen, "get_one_pager_file", lambda _title, _dir, end: tmp_path / f"042{end}"
        )
        monkeypatch.setattr(
            gen, "get_ocr_prelim_groups_json_file", lambda *_args: tmp_path / "042.json"
        )
        boxes = MagicMock()
        boxes.return_value.get_panel_boxes.return_value = PAGE
        monkeypatch.setattr(gen, "TitlePanelBoxes", boxes)
        fields = {"title": ANDES, "fanta_vol": "7", "fanta_page": "042", "comic_page": "7"}
        found = gen.find_sightings(MagicMock(), [{**fields, "content_id": "1"}])
        assert found["Zippo"][0].title == gen.ENUM_TO_STR_TITLE[one_pager]

    def test_a_page_with_no_picture_is_passed_over(self, tmp_path: Path) -> None:
        database = MagicMock()
        database.get_fantagraphics_panel_segments_volume_dir.return_value = tmp_path
        fields = {"title": ANDES, "fanta_vol": "7", "fanta_page": "042", "comic_page": "7"}
        assert not gen.find_sightings(database, [{**fields, "content_id": "1"}])


class TestPanelsOf:
    def test_only_the_character_s_own_stories(self) -> None:
        elsewhere = sighting(2, title="Vacation Time")
        assert gen.panels_of(ZIPPO, {"Zippo": [elsewhere, sighting()]}) == [sighting()]

    def test_one_with_no_tag_may_be_in_any(self) -> None:
        donald = gen.Character("Donald Duck", frozenset({"Donald"}))
        elsewhere = sighting(2, title="Vacation Time")
        assert len(gen.panels_of(donald, {"Donald": [elsewhere, sighting()]})) == 2  # noqa: PLR2004

    def test_the_marked_page_for_one_who_says_nothing(self) -> None:
        there, not_there = sighting(says=False), sighting(2, page="8", says=False)
        assert gen.panels_of(ZIPPO, {"": [there, not_there]}) == [there]

    def test_the_whole_story_where_no_page_is_marked(self) -> None:
        unmarked = gen.Character("Zippo", ZIPPO.speakers, ZIPPO.titles, 1, {ANDES: ()})
        panels = [sighting(says=False), sighting(2, page="8", says=False)]
        assert gen.panels_of(unmarked, {"": panels}) == panels


class TestWallTile:
    panels = (sighting(1), sighting(2))
    by_place = MappingProxyType({one.place: one for one in (*panels, sighting(3))})
    chosen = Picture(Place(7, "042", 3), Crop(10, 10, 60, 60))

    def test_a_proposal_is_given_its_margin(self) -> None:
        proposal = Picture(Place(7, "042", 2), Crop(30, 30, 60, 70))
        tile = gen.wall_tile(ZIPPO, self.panels, proposal, {}, self.by_place)
        assert tile.picture == tile.proposed
        assert tile.picture is not None
        assert tile.picture.crop is not None
        assert tile.picture.crop.left < 30  # noqa: PLR2004
        assert [one.place.panel for one in tile.shown] == [2, 1]

    def test_a_choice_is_cut_as_it_is_and_the_proposed_one_kept_by(self) -> None:
        proposal = Picture(Place(7, "042", 2), Crop(30, 30, 60, 70))
        tile = gen.wall_tile(ZIPPO, self.panels, proposal, {"Zippo": self.chosen}, self.by_place)
        assert tile.picture == self.chosen
        assert tile.proposed is not None
        assert [one.place.panel for one in tile.shown] == [3, 2, 1]

    def test_one_dropped_can_still_be_given_a_panel(self) -> None:
        tile = gen.wall_tile(ZIPPO, self.panels, None, {"Zippo": None}, self.by_place)
        assert tile.picture is None
        assert tile.shown == self.panels

    def test_a_panel_there_is_not_is_refused(self) -> None:
        nowhere = Picture(Place(7, "042", 9))
        with pytest.raises(ChoicesError, match='"Zippo" is 7/042/9, and there is no such panel'):
            gen.wall_tile(ZIPPO, self.panels, None, {"Zippo": nowhere}, self.by_place)

    def test_one_in_many_stories_has_more_to_choose_from(self) -> None:
        panels = [sighting(number) for number in range(1, 31)]
        many = gen.Character("Donald Duck", frozenset({"Donald"}))
        shown = [len(gen.wall_tile(one, panels, None, {}, {}).shown) for one in (ZIPPO, many)]
        assert shown == [8, 24]


@pytest.fixture
def page_image(tmp_path: Path) -> Path:
    """Return a page that is red where its first panel is."""
    page = Image.new("RGB", (2200, 3000), "white")
    page.paste("red", (100, 100, 1000, 700))
    file = tmp_path / "042.png"
    page.save(file)
    return file


def test_a_panel_is_put_inside_the_page(page_image: Path) -> None:
    place = Place(7, "042", 1)
    encoded = gen.encoded_panels(page_image, {place: Box(100, 100, 1000, 700)})[place]
    kind, _, data = encoded.partition(",")
    assert kind == "data:image/webp;base64"
    with Image.open(io.BytesIO(base64.b64decode(data))) as image:
        assert image.size == (510, 340)
        red, green, _blue = image.convert("RGB").getpixel((250, 170))  # ty: ignore[not-iterable]
    assert red > 200  # noqa: PLR2004
    assert green < 50  # noqa: PLR2004


WHOLE = gen.WallTile(ZIPPO, Picture(Place(7, "042", 1), Crop(0, 0, 50, 100)), None, ())
BY_PLACE = MappingProxyType({Place(7, "042", 1): sighting()})


def opened(cut: gen.CutTile) -> Image.Image:
    """Return a tile's picture."""
    return Image.open(io.BytesIO(cut.image))


class TestTileFrom:
    def test_a_big_picture_is_made_a_tile_s_height(self) -> None:
        cut = gen.tile_from(Image.new("RGB", (1200, 800)))
        assert (opened(cut).size, cut.aspect) == ((600, gen.TILE_HEIGHT), 1.5)

    def test_a_small_one_is_not_enlarged(self) -> None:
        cut = gen.tile_from(Image.new("RGB", (90, 60)))
        assert (opened(cut).size, cut.aspect) == ((90, 60), 1.5)

    @pytest.mark.parametrize("mode", ["RGBA", "LA"])
    def test_what_is_transparent_is_white(self, mode: str) -> None:
        assert opened(gen.tile_from(Image.new(mode, (20, 20)))).getpixel((9, 9)) == (255,) * 3


class TestCutTiles:
    @staticmethod
    def _cut(tmp_path: Path, tile: gen.WallTile = WHOLE, **own: str) -> dict[str, gen.CutTile]:
        with (
            patch.object(gen, "page_image_file", return_value=tmp_path / "042.png"),
            patch.object(gen, "sharp_page_image_file", return_value=tmp_path / "big.png"),
            patch.object(gen.os, "cpu_count", return_value=1),
        ):
            return gen.cut_tiles(MagicMock(), [tile], BY_PLACE, own, tmp_path)

    def test_a_tile_is_cut_from_the_page_that_has_the_most_of_it(
        self, page_image: Path, tmp_path: Path
    ) -> None:
        with Image.open(page_image) as page:
            page.resize((4400, 6000)).save(tmp_path / "big.png")
        # Half the panel, inside its border: 442 by 584 of the page, and twice that here.
        cut = self._cut(tmp_path)["Zippo"]
        assert opened(cut).size == (303, gen.TILE_HEIGHT)
        red, green, _blue = opened(cut).getpixel((1, 1))  # ty: ignore[not-iterable]
        assert red > 200  # noqa: PLR2004
        assert green < 50  # noqa: PLR2004

    def test_one_with_no_picture_has_no_tile(self, tmp_path: Path) -> None:
        assert self._cut(tmp_path, replace(WHOLE, picture=None)) == {}

    def test_a_picture_of_the_maintainer_s_own_is_the_tile(self, tmp_path: Path) -> None:
        Image.new("RGB", (100, 80), "blue").save(tmp_path / "zippo.png")
        cut = self._cut(tmp_path, Zippo="zippo.png")["Zippo"]
        assert opened(cut).size == (100, 80)

    def test_one_that_is_not_in_the_folder_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(ChoicesError, match=r'picture for "Zippo" is not there: .*zippo\.png'):
            self._cut(tmp_path, Zippo="zippo.png")

    def test_one_with_no_panel_to_open_is_refused(self, tmp_path: Path) -> None:
        Image.new("RGB", (100, 80)).save(tmp_path / "zippo.png")
        with pytest.raises(ChoicesError, match=r"volume/page/panel with zippo\.png"):
            self._cut(tmp_path, replace(WHOLE, picture=None), Zippo="zippo.png")


def test_the_big_page_is_used_where_there_is_one(tmp_path: Path) -> None:
    database = MagicMock()
    database.get_fantagraphics_restored_volume_image_dir.return_value = tmp_path / "page"
    database.get_fantagraphics_restored_upscayled_volume_image_dir.return_value = tmp_path
    assert gen.sharp_page_image_file(database, 7, "042") == tmp_path / "page" / "042.png"
    (tmp_path / "042.png").touch()
    assert gen.sharp_page_image_file(database, 7, "042") == tmp_path / "042.png"


def test_no_two_characters_have_pictures_of_one_name() -> None:
    names = [gen.image_name(character.name) for character in gen.wall_characters()]
    assert len(set(names)) == len(names)
    assert "tiles/pablo-mañana.jpg" in names


class TestWallTable:
    cuts = MappingProxyType({"Zippo": gen.CutTile(b"", 0.75)})

    def test_a_row_says_who_it_is_and_where_the_picture_is_from(self) -> None:
        dropped = replace(WHOLE, picture=None)
        assert gen.wall_table([WHOLE, dropped], BY_PLACE, self.cuts) == [
            CharacterTile(
                name="Zippo",
                stories=1,
                title=Titles.LOST_IN_THE_ANDES,
                page="7",
                volume=7,
                fanta_page="042",
                panel=1,
                image="tiles/zippo.jpg",
                aspect=0.75,
            )
        ]

    def test_a_one_pager_has_no_page_to_open_at(self) -> None:
        title = gen.ENUM_TO_STR_TITLE[Titles.IF_THE_HAT_FITS]
        by_place = {Place(7, "042", 1): sighting(title=title)}
        (row,) = gen.wall_table([WHOLE], by_place, self.cuts)
        assert row.page is None


@pytest.mark.parametrize("with_wall_file", [False, True])
def test_main_writes_what_is_asked_for(
    page_image: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, with_wall_file: bool
) -> None:
    monkeypatch.setenv("BARKS_ZIPS_KEY", Fernet.generate_key().decode())
    (tmp_path / "boxes.txt").write_text("Zippo = 7/042/1 @ 0 0 50 100  # a doubt")
    (tmp_path / "choices.txt").write_text("")
    wall_file, review_file = tmp_path / "Characters.zip", tmp_path / "out" / "wall.html"
    with (
        patch.object(gen, "SearchEngine"),
        patch.object(gen, "ComicsDatabase"),
        patch.object(gen, "find_sightings", return_value={"": [sighting()]}),
        patch.object(gen, "wall_characters", return_value=[ZIPPO]),
        patch.object(gen, "page_image_file", return_value=page_image),
        patch.object(gen, "sharp_page_image_file", return_value=page_image),
        patch.object(gen, "BOXES_FILE", tmp_path / "boxes.txt"),
        patch.object(gen, "CHOICES_FILE", tmp_path / "choices.txt"),
        patch.object(gen.os, "cpu_count", return_value=1),
        patch.object(gen, "load_dotenv"),
    ):
        gen.main(
            indexes_dir=tmp_path,
            review_file=None if with_wall_file else review_file,
            wall_file=wall_file if with_wall_file else None,
        )
    assert review_file.is_file() != with_wall_file
    assert wall_file.is_file() == with_wall_file
    if with_wall_file:
        assert [tile.name for tile in read_characters(wall_file)] == ["Zippo"]


def test_the_review_page_has_the_wall_and_the_choices() -> None:
    picture = Picture(Place(7, "042", 1), Crop(1, 2, 50, 60))
    tile = gen.WallTile(ZIPPO, picture, None, (sighting(title=ANDES),))
    page = gen.review_page(
        '<script type="application/json">WALL_DATA</script>',
        [tile],
        {"Zippo": picture, "Sharky": None},
        {picture.place: "data:</script>"},
        {"Zippo": "one of three"},
        {"Zippo": gen.CutTile(b"a tile", 0.8)},
        {"Zippo": "zippo.png", "Annie": "annie.png"},
    )
    found = re.fullmatch(r'<script type="application/json">(.*)</script>', page)
    assert found
    assert "</" not in found[1]
    data = json.loads(found[1])
    assert data["kept"] == {
        "Zippo": "7/042/1 @ 1 2 50 60 with zippo.png",
        "Sharky": "drop",
        "Annie": "annie.png",
    }
    assert data["images"] == {"7/042/1": "data:</script>"}
    assert data["tiles"] == [
        {
            "name": "Zippo",
            "stories": 1,
            "picture": "7/042/1 @ 1 2 50 60",
            "proposed": None,
            "note": "one of three",
            "own": "zippo.png",
            "cut": {"image": "data:image/jpeg;base64,YSB0aWxl", "aspect": 0.8},
            "panels": [{"place": "7/042/1", "from": f"{ANDES}, 1948", "aspect": 1.5}],
        }
    ]


def test_the_template_has_one_place_for_the_wall() -> None:
    assert gen.REVIEW_TEMPLATE.read_text(encoding="utf-8").count(">WALL_DATA<") == 1


class TestSheets:
    def test_the_text_says_who_to_look_for(self) -> None:
        silent = sighting(2, says=False)
        assert gen.sheet_text([(ZIPPO, sighting()), (ZIPPO, silent)]) == (
            "Zippo\n"
            f"  1: 7/042/1 ({ANDES}) HI!\n"
            f"  2: 7/042/2 ({ANDES}) (says nothing: may or may not be in this panel)\n"
        )

    def test_a_sheet_has_the_panel_under_its_grid(self, page_image: Path, tmp_path: Path) -> None:
        file = tmp_path / "sheet.png"
        gen.draw_sheet(file, [(page_image, sighting())] * 5)
        with Image.open(file) as sheet:
            assert sheet.size == (4 * 470, 2 * 410)
            assert sheet.getpixel((20, 40)) == (255, 0, 0)
            assert sheet.getpixel((231, 50)) == (255, 0, 255)

    def test_a_character_is_not_split_over_two_sheets(
        self, page_image: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(gen, "page_image_file", lambda *_args: page_image)
        wanted = [
            (gen.Character(name, frozenset(), frozenset({ANDES})), [sighting()] * 3)
            for name in "ABCDEF"
        ]
        assert gen.write_sheets(tmp_path / "sheets", wanted, MagicMock()) == 2  # noqa: PLR2004
        texts = [(tmp_path / "sheets" / f"sheet-00{n}.txt").read_text() for n in (1, 2)]
        assert re.findall(r"^\w$", texts[0], re.MULTILINE) == list("ABCDE")
        assert re.findall(r"^\w$", texts[1], re.MULTILINE) == ["F"]
