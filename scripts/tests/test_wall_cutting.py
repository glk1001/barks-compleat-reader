"""Tests for the cutting of the walls' tiles from the restored pages."""

from __future__ import annotations

import base64
import io
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import pytest
import wall_cutting as cutting
from PIL import Image
from sound_effect_tiles import Box, Place

if TYPE_CHECKING:
    from pathlib import Path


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
    encoded = cutting.encoded_panels(page_image, {place: Box(100, 100, 1000, 700)})[place]
    kind, _, data = encoded.partition(",")
    assert kind == "data:image/webp;base64"
    with Image.open(io.BytesIO(base64.b64decode(data))) as image:
        assert image.size == (510, 340)
        red, green, _blue = image.convert("RGB").getpixel((250, 170))  # ty: ignore[not-iterable]
    assert red > 200  # noqa: PLR2004
    assert green < 50  # noqa: PLR2004


def opened(cut: cutting.CutTile) -> Image.Image:
    """Return a tile's picture."""
    return Image.open(io.BytesIO(cut.image))


class TestTileFrom:
    def test_a_big_picture_is_made_a_tile_s_height(self) -> None:
        cut = cutting.tile_from(Image.new("RGB", (1200, 800)))
        assert (opened(cut).size, cut.aspect) == ((600, cutting.TILE_HEIGHT), 1.5)

    def test_a_small_one_is_not_enlarged(self) -> None:
        cut = cutting.tile_from(Image.new("RGB", (90, 60)))
        assert (opened(cut).size, cut.aspect) == ((90, 60), 1.5)

    @pytest.mark.parametrize("mode", ["RGBA", "LA"])
    def test_what_is_transparent_is_white(self, mode: str) -> None:
        assert opened(cutting.tile_from(Image.new(mode, (20, 20)))).getpixel((9, 9)) == (255,) * 3


def test_a_tile_is_cut_from_the_big_page_by_the_small_one_s_pixels(
    page_image: Path, tmp_path: Path
) -> None:
    sharp_image = tmp_path / "big.png"
    with Image.open(page_image) as page:
        # Twice as wide and three times as tall, so that neither scale can pass for the other.
        page.resize((4400, 9000), Image.Resampling.NEAREST).save(sharp_image)
    boxes = {"all red": Box(100, 100, 200, 150), "half red": Box(950, 100, 1050, 150)}
    cuts = cutting.cut_from_page(page_image, sharp_image, boxes)
    assert {name: opened(cut).size for name, cut in cuts.items()} == dict.fromkeys(
        boxes, (200, 150)
    )

    def is_red(name: str, x: int) -> bool:
        _red, green, _blue = opened(cuts[name]).getpixel((x, 75))  # ty: ignore[not-iterable]
        return green < 50  # noqa: PLR2004

    assert [is_red("all red", x) for x in (10, 190)] == [True, True]
    assert [is_red("half red", x) for x in (10, 190)] == [True, False]


def test_the_big_page_is_used_where_there_is_one(tmp_path: Path) -> None:
    database = MagicMock()
    database.get_fantagraphics_restored_volume_image_dir.return_value = tmp_path / "page"
    database.get_fantagraphics_restored_upscayled_volume_image_dir.return_value = tmp_path
    assert cutting.sharp_page_image_file(database, 7, "042") == tmp_path / "page" / "042.png"
    (tmp_path / "042.png").touch()
    assert cutting.sharp_page_image_file(database, 7, "042") == tmp_path / "042.png"


def test_panels_of_several_pages_are_put_in_together(page_image: Path) -> None:
    panels = {Place(7, "042", 1): Box(100, 100, 1000, 700), Place(7, "043", 2): Box(0, 0, 90, 90)}
    with (
        patch.object(cutting, "page_image_file", return_value=page_image),
        patch.object(cutting.os, "cpu_count", return_value=1),
    ):
        assert set(cutting.encode_panels(MagicMock(), panels)) == set(panels)


def test_a_tile_there_is_not_is_none_in_the_page() -> None:
    assert cutting.cut_in_page(None) is None
    assert cutting.cut_in_page(cutting.CutTile(b"a tile", 0.8)) == {
        "image": "data:image/jpeg;base64,YSB0aWxl",
        "aspect": 0.8,
    }
