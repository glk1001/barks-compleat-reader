"""Tests for the reading of the wall of silhouettes' picks, and the making of its file."""

from __future__ import annotations

import io
import json
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import generate_silhouette_tiles as gen
import panel_choices
import pytest
import whole_panels
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.silhouette_wall import SILHOUETTE_KINDS, read_silhouette_wall
from cryptography.fernet import Fernet
from panel_choices import PanelChoice
from PIL import Image
from silhouette_tiles import CHOICES_FILE, read_silhouette_choices
from sound_effect_tiles import ChoicesError
from wall_cutting import CutTile

if TYPE_CHECKING:
    from pathlib import Path

ANDES = Titles.LOST_IN_THE_ANDES
KLONDIKE = Titles.BACK_TO_THE_KLONDIKE
GAG = Titles.HIGH_RIDER
SEGMENTS: dict[str, Any] = {
    "size": [100, 200],
    "overall_bounds": [0, 0, 99, 199],
    "panels": [[0, 0, 100, 98], [0, 100, 100, 100]],
    "outlines": [None, None],
}


class TestReadPanelChoices:
    def test_a_kind_and_the_panels_of_its_stories(self) -> None:
        text = (
            "# a note\n\n[Classic]\nBack to the Klondike = 19/3, 21/5\n"
            "\n[Far off]\nBack to the Klondike = 2/1\n"
        )
        assert read_silhouette_choices(text) == [
            PanelChoice(KLONDIKE, 19, 3, "Classic"),
            PanelChoice(KLONDIKE, 21, 5, "Classic"),
            PanelChoice(KLONDIKE, 2, 1, "Far off"),
        ]

    @pytest.mark.parametrize(
        ("text", "message"),
        [
            ("[Classic]\nBack to the Klondike", "Line 2 is no story and its panels"),
            ("[Classic]\nBack to the Klondike = ", "Line 2 is no story and its panels"),
            ("[Classic]\nBack to the Klondike = 19", "Line 2 is no story and its panels"),
            ("[Classic]\nPies = 19/3", "Line 2 is no story and its panels"),
            ("Back to the Klondike = 19/3", "Line 1 is no story and its panels under a kind"),
            ("[Background]", "Line 1 is no kind of silhouette"),
            (
                "[Classic]\nBack to the Klondike = 19/3\n[Far off]\nBack to the Klondike = 19/3",
                "Line 4 has panel 19/3 again",
            ),
        ],
    )
    def test_a_line_that_is_not_that_is_named(self, text: str, message: str) -> None:
        with pytest.raises(ChoicesError, match=f"^{message}"):
            read_silhouette_choices(text)

    def test_there_are_picks_of_every_kind(self) -> None:
        choices = read_silhouette_choices(CHOICES_FILE.read_text(encoding="utf-8"))
        assert {choice.kind for choice in choices} == set(SILHOUETTE_KINDS)


@pytest.fixture
def database() -> MagicMock:
    database = MagicMock()
    database.get_fantagraphics_volume_title.side_effect = lambda volume: f"Vol. {volume}"
    return database


@pytest.fixture
def segments_dir(tmp_path: Path) -> Path:
    root = tmp_path / "segments"
    for volume, page in (("Vol. 12", "062"), ("Vol. 20", "126")):
        (root / volume).mkdir(parents=True)
        (root / volume / f"{page}.json").write_text(json.dumps(SEGMENTS), encoding="utf-8")
    return root


def _find(
    database: MagicMock, segments_dir: Path, *choices: PanelChoice
) -> list[tuple[str, whole_panels.PickedPanel]]:
    """Find the picks, in stories whose page 19 is page 062 of volume 12."""
    with patch.object(panel_choices, "volume_pages", return_value=(12, {"19": "062"})):
        return panel_choices.find_picked_panels(database, MagicMock(), segments_dir, choices)


class TestFindPickedPanels:
    def test_a_pick_is_where_its_panel_is(self, database: MagicMock, segments_dir: Path) -> None:
        pick = PanelChoice(KLONDIKE, 19, 2, "Classic")
        file = segments_dir / "Vol. 12" / "062.json"
        assert _find(database, segments_dir, pick) == [
            ("Classic", whole_panels.PickedPanel(KLONDIKE, "19", 12, "062", 2, file))
        ]

    def test_a_one_pager_is_at_its_own_page(self, database: MagicMock, segments_dir: Path) -> None:
        file = segments_dir / "Vol. 20" / "126.json"
        assert _find(database, segments_dir, PanelChoice(GAG, 1, 2, "Classic")) == [
            ("Classic", whole_panels.PickedPanel(GAG, "1", 20, "126", 2, file))
        ]

    def test_they_are_in_the_order_of_their_years_then_their_panels(
        self, database: MagicMock, segments_dir: Path
    ) -> None:
        picks = [
            PanelChoice(KLONDIKE, 19, 2, "Classic"),
            PanelChoice(KLONDIKE, 19, 1, "Scenery"),
            PanelChoice(ANDES, 19, 1, "Far off"),
        ]
        found = _find(database, segments_dir, *picks)
        assert [(picked.title, picked.panel, kind) for kind, picked in found] == [
            (ANDES, 1, "Far off"),
            (KLONDIKE, 1, "Scenery"),
            (KLONDIKE, 2, "Classic"),
        ]

    @pytest.mark.parametrize(
        ("page", "panel", "message"),
        [(20, 1, "has no page 20"), (19, 3, "page 19 has no panel 3"), (19, 0, "has no panel 0")],
    )
    def test_a_pick_that_is_nowhere_is_named(
        self, database: MagicMock, segments_dir: Path, page: int, panel: int, message: str
    ) -> None:
        with pytest.raises(ChoicesError, match=f"Back to the Klondike.*{message}"):
            _find(database, segments_dir, PanelChoice(KLONDIKE, page, panel, "Classic"))

    def test_a_one_pager_in_no_known_volume_is_named(
        self, database: MagicMock, segments_dir: Path
    ) -> None:
        with (
            patch.object(
                panel_choices, "get_one_pager_fanta_vol_and_page", return_value=(None, None)
            ),
            pytest.raises(ChoicesError, match=r"High Rider.* in no known volume"),
        ):
            _find(database, segments_dir, PanelChoice(GAG, 1, 2, "Classic"))


def test_a_one_pager_s_tile_has_no_page_to_offer(segments_dir: Path) -> None:
    file = segments_dir / "Vol. 20" / "126.json"
    picked = whole_panels.PickedPanel(GAG, "1", 20, "126", 2, file)
    (tile,) = gen.wall_table([("Classic", picked)], [CutTile(b"", 2.0)])
    assert (tile.title, tile.page, tile.volume, tile.fanta_page) == (GAG, None, 20, "126")


def test_the_wall_s_file_is_one_the_app_reads(
    tmp_path: Path, database: MagicMock, segments_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(gen.KEY_VARIABLE, Fernet.generate_key().decode())
    choices = tmp_path / "choices.txt"
    choices.write_text("[Light and dark]\nBack to the Klondike = 19/2\n", encoding="utf-8")
    wall_file = tmp_path / "wall.zip"
    data = io.BytesIO()
    Image.new("RGB", (20, 10), "red").save(data, "JPEG")
    with (
        patch.object(gen, "CHOICES_FILE", choices),
        patch.object(gen, "ComicsDatabase", return_value=database),
        patch.object(gen, "make_layout_builder"),
        patch.object(panel_choices, "volume_pages", return_value=(12, {"19": "062"})),
        patch.object(gen, "cut_whole_panels", return_value=[CutTile(data.getvalue(), 2.0)]),
        patch.object(gen, "load_dotenv"),
    ):
        gen.main(segments_dir)
        assert not wall_file.exists()
        gen.main(segments_dir, wall_file)

    (tile,) = read_silhouette_wall(wall_file)
    assert (tile.title, tile.page, tile.kind) == (KLONDIKE, "19", "Light and dark")
    assert (tile.volume, tile.fanta_page, tile.panel) == (12, "062", 2)
    assert (tile.image, tile.aspect) == ("tiles/001.jpg", 2.0)


def test_a_page_restored_by_hand_is_cut_from_its_fix(
    tmp_path: Path, database: MagicMock, segments_dir: Path
) -> None:
    database.get_fantagraphics_restored_upscayled_volume_image_dir.return_value = tmp_path / "big"
    database.get_fantagraphics_restored_volume_image_dir.return_value = tmp_path / "restored"
    database.get_fantagraphics_fixes_volume_image_dir.return_value = tmp_path / "fixes"
    file = segments_dir / "Vol. 12" / "062.json"
    picked = whole_panels.PickedPanel(KLONDIKE, "19", 12, "062", 2, file)
    restored = tmp_path / "restored" / "062.png"
    by_hand = tmp_path / "fixes" / "062.png"

    assert whole_panels._page_image_of(database, picked) == restored  # noqa: SLF001
    for page in (by_hand, restored):
        page.parent.mkdir()
        page.touch()
        assert whole_panels._page_image_of(database, picked) == page  # noqa: SLF001
