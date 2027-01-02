"""Tests for the reading of the wall of irregular panels' picks, and the making of its file."""

from __future__ import annotations

import io
import json
import re
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import generate_irregular_tiles as gen
import panel_choices
import pytest
import whole_panels
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.irregular_wall import IRREGULAR_KINDS, read_irregular_wall
from cryptography.fernet import Fernet
from irregular_tiles import (
    CHOICES_FILE,
    ROUND_SHAPES_FILE,
    panel_shape,
    read_irregular_choices,
    read_round_shapes,
    shape_name,
)
from panel_choices import PanelChoice
from PIL import Image
from sound_effect_tiles import ChoicesError
from wall_cutting import CutTile

if TYPE_CHECKING:
    from pathlib import Path

KLONDIKE = Titles.BACK_TO_THE_KLONDIKE
GAG = Titles.HIGH_RIDER
SEGMENTS: dict[str, Any] = {
    "size": [1000, 2000],
    "panels": [[0, 0, 500, 600], [500, 0, 500, 600]],
    "outlines": [None, [[500, 0], [999, 0], [999, 599], [500, 599]]],
}
ROUND = ((0.0, 0.0), (400.0, 0.0), (200.0, 500.0))


@pytest.fixture
def picked(tmp_path: Path) -> whole_panels.PickedPanel:
    file = tmp_path / "062.json"
    file.write_text(json.dumps(SEGMENTS), encoding="utf-8")
    return whole_panels.PickedPanel(KLONDIKE, "19", 12, "062", 2, file)


class TestThePicks:
    def test_they_are_under_their_kinds(self) -> None:
        assert read_irregular_choices("[Round]\nBack to the Klondike = 19/3\n") == [
            PanelChoice(KLONDIKE, 19, 3, "Round")
        ]
        with pytest.raises(ChoicesError, match=r"^Line 1 is no kind of irregular panel"):
            read_irregular_choices("[Classic]\n")

    def test_there_are_picks_of_every_kind_and_a_shape_for_every_round_one(self) -> None:
        choices = read_irregular_choices(CHOICES_FILE.read_text(encoding="utf-8"))
        assert {choice.kind for choice in choices} == set(IRREGULAR_KINDS)
        shapes = read_round_shapes(ROUND_SHAPES_FILE.read_text(encoding="utf-8"))
        assert len(shapes) == sum(choice.kind == "Round" for choice in choices)


class TestTheShapes:
    def test_one_is_the_pages_outline_less_the_border_as_parts_of_the_page(
        self, picked: whole_panels.PickedPanel
    ) -> None:
        assert panel_shape(picked, SEGMENTS, {}) == (
            (0.507, 0.0035),
            (0.992, 0.0035),
            (0.992, 0.296),
            (0.507, 0.296),
        )

    def test_a_round_one_is_as_it_was_drawn(self, picked: whole_panels.PickedPanel) -> None:
        assert shape_name(picked) == "12/062/2"
        shape = panel_shape(picked, SEGMENTS, {"12/062/2": ROUND})
        assert shape == ((0.0, 0.0), (0.4, 0.0), (0.2, 0.25))

    def test_a_panel_with_none_is_named(self, picked: whole_panels.PickedPanel) -> None:
        with pytest.raises(ChoicesError, match=re.escape("no shape for the panel 12/062/1.")):
            gen.find_shapes([picked._replace(panel=1)], {})

    def test_a_shape_for_a_panel_not_on_the_wall_is_named(
        self, picked: whole_panels.PickedPanel
    ) -> None:
        shapes = {"12/062/2": ROUND, "1/099/4": ROUND}
        with pytest.raises(ChoicesError, match=r"not on the wall: 1/099/4\.$"):
            gen.find_shapes([picked], shapes)


def test_a_one_pager_s_tile_has_no_page_to_offer(picked: whole_panels.PickedPanel) -> None:
    gag = picked._replace(title=GAG, page="1")
    (tile,) = gen.wall_table([("Round", gag)], [ROUND], [CutTile(b"", 2.0)])
    assert (tile.title, tile.page, tile.shape) == (GAG, None, ROUND)


def test_a_tile_is_the_rectangle_round_the_panel_neighbors_and_all(
    tmp_path: Path, picked: whole_panels.PickedPanel
) -> None:
    page = Image.new("RGB", (200, 400), "red")
    page.paste((0, 0, 255), (100, 0, 200, 400))
    page.save(tmp_path / "062.png")
    with patch.object(whole_panels, "_page_image_of", return_value=tmp_path / "062.png"):
        (cut,) = whole_panels.cut_parts_of_pages(
            MagicMock(), [picked], [(0.25, 0.25, 0.75, 0.5)], 50
        )
    assert cut.aspect == pytest.approx(1.0)
    with Image.open(io.BytesIO(cut.image)) as tile:
        assert tile.size == (50, 50)
        left, right = tile.convert("RGB").getpixel((5, 25)), tile.convert("RGB").getpixel((45, 25))
    assert isinstance(left, tuple)
    assert isinstance(right, tuple)
    assert left[0] > 200 > left[2]  # noqa: PLR2004
    assert right[2] > 200 > right[0]  # noqa: PLR2004


def test_the_wall_s_file_is_one_the_app_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(gen.KEY_VARIABLE, Fernet.generate_key().decode())
    database = MagicMock()
    database.get_fantagraphics_volume_title.side_effect = lambda volume: f"Vol. {volume}"
    (tmp_path / "segments" / "Vol. 12").mkdir(parents=True)
    segments_file = tmp_path / "segments" / "Vol. 12" / "062.json"
    segments_file.write_text(json.dumps(SEGMENTS), encoding="utf-8")
    choices, shapes = tmp_path / "choices.txt", tmp_path / "shapes.json"
    choices.write_text("[Zigzag]\nBack to the Klondike = 19/2\n", encoding="utf-8")
    shapes.write_text("{}", encoding="utf-8")
    wall_file = tmp_path / "wall.zip"
    data = io.BytesIO()
    Image.new("RGB", (20, 10), "red").save(data, "JPEG")
    with (
        patch.object(gen, "CHOICES_FILE", choices),
        patch.object(gen, "ROUND_SHAPES_FILE", shapes),
        patch.object(gen, "ComicsDatabase", return_value=database),
        patch.object(gen, "make_layout_builder"),
        patch.object(panel_choices, "volume_pages", return_value=(12, {"19": "062"})),
        patch.object(
            gen, "cut_parts_of_pages", return_value=[CutTile(data.getvalue(), 2.0)]
        ) as cut,
        patch.object(gen, "load_dotenv"),
    ):
        gen.main(tmp_path / "segments")
        assert not wall_file.exists()
        gen.main(tmp_path / "segments", wall_file)

    assert cut.call_args.args[2] == [(0.507, 0.0035, 0.992, 0.296)]
    (tile,) = read_irregular_wall(wall_file)
    assert (tile.title, tile.page, tile.kind) == (KLONDIKE, "19", "Zigzag")
    assert (tile.volume, tile.fanta_page, tile.panel) == (12, "062", 2)
    assert (tile.image, tile.aspect) == ("tiles/001.jpg", 2.0)
    assert len(tile.shape) == 4  # noqa: PLR2004
