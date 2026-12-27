"""Tests for the finding of the wall of characters' panels, its sheets and its review page."""

from __future__ import annotations

import base64
import io
import json
import re
from types import MappingProxyType
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

import generate_character_tiles as gen
import pytest
from barks_fantagraphics.barks_tags_data import BARKS_HEARD_ONLY
from barks_fantagraphics.barks_tags_enums import Tags
from barks_fantagraphics.panel_boxes import PagePanelBoxes, PanelBox
from character_tiles import Crop, Picture, Sighting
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


def test_the_review_page_has_the_wall_and_the_choices() -> None:
    picture = Picture(Place(7, "042", 1), Crop(1, 2, 50, 60))
    tile = gen.WallTile(ZIPPO, picture, None, (sighting(title=ANDES),))
    page = gen.review_page(
        '<script type="application/json">WALL_DATA</script>',
        [tile],
        {"Zippo": picture, "Sharky": None},
        {picture.place: "data:</script>"},
        {"Zippo": "one of three"},
    )
    found = re.fullmatch(r'<script type="application/json">(.*)</script>', page)
    assert found
    assert "</" not in found[1]
    data = json.loads(found[1])
    assert data["kept"] == {"Zippo": "7/042/1 @ 1 2 50 60", "Sharky": "drop"}
    assert data["images"] == {"7/042/1": "data:</script>"}
    assert data["tiles"] == [
        {
            "name": "Zippo",
            "stories": 1,
            "picture": "7/042/1 @ 1 2 50 60",
            "proposed": None,
            "note": "one of three",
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
