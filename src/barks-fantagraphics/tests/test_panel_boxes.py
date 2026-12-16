# ruff: noqa: PLR2004, SLF001

from __future__ import annotations

import dataclasses
import json
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

if TYPE_CHECKING:
    from pathlib import Path

from dataclasses import FrozenInstanceError

import barks_fantagraphics.panel_boxes as panel_boxes_module
import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comics_consts import PageType
from barks_fantagraphics.panel_boxes import (
    PagePanelBoxes,
    TitlePanelBoxes,
    check_page_panel_boxes,
    get_enclosing_panel_position,
)
from panel_factories import make_page_panel_boxes, make_panel_box
from spec_mocks import mock_comic_book, mock_comics_database

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_panel_segments_json(
    width: int = 800,
    height: int = 600,
    panels: list[list[int]] | None = None,
    overall_bounds: list[int] | None = None,
) -> str:
    return json.dumps(
        {
            "size": [width, height],
            "panels": panels if panels is not None else [[10, 20, 90, 180]],
            "overall_bounds": overall_bounds if overall_bounds is not None else [0, 0, 799, 599],
        }
    )


# ---------------------------------------------------------------------------
# PanelBox
# ---------------------------------------------------------------------------


class TestPanelBox:
    def test_box_property_returns_coords(self) -> None:
        pb = make_panel_box(1, 10, 20, 100, 200)
        assert pb.box == (10, 20, 100, 200)

    def test_box_property_uses_stored_coords(self) -> None:
        pb = make_panel_box(3, 5, 15, 50, 150)
        assert pb.box == (5, 15, 50, 150)

    def test_is_frozen(self) -> None:
        pb = make_panel_box(1, 0, 0, 10, 10)
        with pytest.raises(FrozenInstanceError):
            # noinspection PyDataclass
            pb.x0 = 99  # ty: ignore[invalid-assignment]


# ---------------------------------------------------------------------------
# TitlePanelBoxes._get_panel_box
# ---------------------------------------------------------------------------


class TestGetEnclosingPanelPosition:
    """Which panel a piece of text is in: by the outline where there is one."""

    def test_a_rect_inside_a_plain_panels_box_is_in_that_panel(self) -> None:
        panels = [make_panel_box(1, 0, 0, 99, 99), make_panel_box(2, 200, 0, 299, 99)]

        assert get_enclosing_panel_position(panels, (210, 10, 290, 90)) == 1

    def test_a_rect_inside_no_panel_is_minus_one(self) -> None:
        panels = [make_panel_box(1, 0, 0, 99, 99)]

        assert get_enclosing_panel_position(panels, (50, 50, 150, 90)) == -1

    def test_a_panel_with_an_outline_holds_only_what_its_outline_holds(self) -> None:
        """An L's box holds the panel in its corner. The L does not."""
        l_shape = ((0, 0), (300, 0), (300, 300), (200, 300), (200, 100), (0, 100))
        in_the_corner = ((0, 120), (180, 120), (180, 300), (0, 300))
        boxed = [make_panel_box(1, 0, 0, 300, 300), make_panel_box(2, 0, 120, 180, 300)]
        outlined = [
            dataclasses.replace(panel, outline=outline)
            for panel, outline in zip(boxed, (l_shape, in_the_corner), strict=True)
        ]
        text_in_the_corner_panel = (20, 140, 160, 280)

        assert get_enclosing_panel_position(boxed, text_in_the_corner_panel) == 0
        assert get_enclosing_panel_position(outlined, text_in_the_corner_panel) == 1

    def test_the_position_is_the_place_in_the_list_and_not_the_panels_number(self) -> None:
        panels = [make_panel_box(7, 0, 0, 99, 99)]

        assert get_enclosing_panel_position(panels, (10, 10, 20, 20)) == 0


class TestGetPanelBox:
    def test_converts_ocr_box_format(self) -> None:
        # OCR box format: [x0, y0, width, height]
        result = TitlePanelBoxes._get_panel_box(1, [10, 20, 90, 180])

        assert result.panel_num == 1
        assert result.x0 == 10
        assert result.y0 == 20
        assert result.w == 90
        assert result.h == 180
        assert result.x1 == 10 + 90 - 1  # x0 + w - 1
        assert result.y1 == 20 + 180 - 1  # y0 + h - 1

    def test_panel_num_assigned_correctly(self) -> None:
        result = TitlePanelBoxes._get_panel_box(5, [0, 0, 100, 100])
        assert result.panel_num == 5


# ---------------------------------------------------------------------------
# TitlePanelBoxes._get_overall_bounds_box
# ---------------------------------------------------------------------------


class TestGetOverallBoundsBox:
    def test_converts_bounds_format(self) -> None:
        # Overall bounds format: [x0, y0, x1, y1]
        result = TitlePanelBoxes._get_overall_bounds_box(0, [0, 0, 799, 599])

        assert result.panel_num == 0
        assert result.x0 == 0
        assert result.y0 == 0
        assert result.x1 == 799
        assert result.y1 == 599
        assert result.w == 799 - 0 + 1  # x1 - x0 + 1
        assert result.h == 599 - 0 + 1  # y1 - y0 + 1

    def test_non_zero_origin(self) -> None:
        result = TitlePanelBoxes._get_overall_bounds_box(0, [10, 20, 110, 220])

        assert result.x0 == 10
        assert result.y0 == 20
        assert result.x1 == 110
        assert result.y1 == 220
        assert result.w == 101  # 110 - 10 + 1
        assert result.h == 201  # 220 - 20 + 1


# ---------------------------------------------------------------------------
# TitlePanelBoxes.get_panel_boxes
# ---------------------------------------------------------------------------


class TestGetPanelBoxes:
    @staticmethod
    def _make_tpb() -> TitlePanelBoxes:
        return TitlePanelBoxes(_comics_database=mock_comics_database())

    def test_raises_when_file_not_found(self, tmp_path: Path) -> None:
        tpb = self._make_tpb()
        missing = tmp_path / "nonexistent.json"

        with pytest.raises(FileNotFoundError, match="panel segments file"):
            tpb.get_panel_boxes(missing, "001")

    def test_parses_size_correctly(self, tmp_path: Path) -> None:
        tpb = self._make_tpb()
        f = tmp_path / "panels.json"
        f.write_text(_make_panel_segments_json(width=1024, height=768))

        result = tpb.get_panel_boxes(f, "001")

        assert result.page_width == 1024
        assert result.page_height == 768
        assert result.page_num == "001"

    def test_parses_single_panel(self, tmp_path: Path) -> None:
        tpb = self._make_tpb()
        f = tmp_path / "panels.json"
        f.write_text(_make_panel_segments_json(panels=[[5, 10, 80, 160]]))

        result = tpb.get_panel_boxes(f, "002")

        assert len(result.panel_boxes) == 1
        pb = result.panel_boxes[0]
        assert pb.panel_num == 1
        assert pb.x0 == 5
        assert pb.y0 == 10
        assert pb.w == 80
        assert pb.h == 160
        assert pb.x1 == 5 + 80 - 1
        assert pb.y1 == 10 + 160 - 1

    def test_an_ordinary_panel_has_no_outline(self, tmp_path: Path) -> None:
        f = tmp_path / "panels.json"
        f.write_text(_make_panel_segments_json(panels=[[5, 10, 80, 160]]))

        result = self._make_tpb().get_panel_boxes(f, "002")

        assert result.panel_boxes[0].outline is None
        assert result.overall_bounds.outline is None

    def test_a_page_with_outlines_gives_each_panel_its_own(self, tmp_path: Path) -> None:
        l_shape = [[0, 0], [99, 0], [99, 99], [50, 99], [50, 39], [0, 39]]
        in_the_corner = [[0, 50], [39, 50], [39, 99], [0, 99]]
        segments = json.loads(_make_panel_segments_json(panels=[[0, 0, 100, 100], [0, 50, 40, 50]]))
        f = tmp_path / "panels.json"
        f.write_text(json.dumps({**segments, "outlines": [l_shape, in_the_corner]}))

        result = self._make_tpb().get_panel_boxes(f, "062")

        first, second = result.panel_boxes
        assert first.outline == ((0, 0), (99, 0), (99, 99), (50, 99), (50, 39), (0, 39))
        assert second.outline == ((0, 50), (39, 50), (39, 99), (0, 99))
        # The boxes are still the rectangles, for every reader that knows nothing else.
        assert (first.box, second.box) == ((0, 0, 99, 99), (0, 50, 39, 99))

    def test_outlines_that_do_not_pair_off_with_the_panels_are_not_shown(
        self, tmp_path: Path
    ) -> None:
        segments = json.loads(_make_panel_segments_json(panels=[[0, 0, 100, 100]]))
        f = tmp_path / "panels.json"
        f.write_text(json.dumps({**segments, "outlines": []}))

        result = self._make_tpb().get_panel_boxes(f, "062")

        assert result.panel_boxes[0].outline is None

    def test_parses_multiple_panels_in_order(self, tmp_path: Path) -> None:
        tpb = self._make_tpb()
        f = tmp_path / "panels.json"
        f.write_text(
            _make_panel_segments_json(panels=[[0, 0, 50, 50], [50, 50, 50, 50], [100, 100, 50, 50]])
        )

        result = tpb.get_panel_boxes(f, "003")

        assert len(result.panel_boxes) == 3
        assert result.panel_boxes[0].panel_num == 1
        assert result.panel_boxes[1].panel_num == 2
        assert result.panel_boxes[2].panel_num == 3

    def test_parses_overall_bounds(self, tmp_path: Path) -> None:
        tpb = self._make_tpb()
        f = tmp_path / "panels.json"
        f.write_text(_make_panel_segments_json(overall_bounds=[5, 10, 795, 590]))

        result = tpb.get_panel_boxes(f, "001")

        ob = result.overall_bounds
        assert ob.panel_num == 0
        assert ob.x0 == 5
        assert ob.y0 == 10
        assert ob.x1 == 795
        assert ob.y1 == 590

    def test_empty_panels_list(self, tmp_path: Path) -> None:
        tpb = self._make_tpb()
        f = tmp_path / "panels.json"
        f.write_text(_make_panel_segments_json(panels=[]))

        result = tpb.get_panel_boxes(f, "001")

        assert result.panel_boxes == []


# ---------------------------------------------------------------------------
# TitlePanelBoxes._get_srce_page_nums
# ---------------------------------------------------------------------------


class TestGetSrcePageNums:
    def test_returns_restorable_pages_only(self) -> None:
        body_page = MagicMock(page_num=1, page_type=PageType.BODY)
        cover_page = MagicMock(page_num=2, page_type=PageType.COVER)
        front_page = MagicMock(page_num=3, page_type=PageType.FRONT_MATTER)
        back_page = MagicMock(page_num=4, page_type=PageType.BACK_MATTER)

        srce_dest = MagicMock()
        srce_dest.srce_pages = [body_page, cover_page, front_page, back_page]

        comic = mock_comic_book()
        with patch.object(
            panel_boxes_module, "get_sorted_srce_and_dest_pages", return_value=srce_dest
        ):
            result = TitlePanelBoxes._get_srce_page_nums(comic)

        # COVER is not in RESTORABLE_PAGE_TYPES; BODY, FRONT_MATTER, BACK_MATTER are
        assert result == ["001", "003", "004"]

    def test_empty_srce_pages(self) -> None:
        srce_dest = MagicMock()
        srce_dest.srce_pages = []

        comic = mock_comic_book()
        with patch.object(
            panel_boxes_module, "get_sorted_srce_and_dest_pages", return_value=srce_dest
        ):
            result = TitlePanelBoxes._get_srce_page_nums(comic)

        assert result == []

    def test_page_num_formatted_with_leading_zeros(self) -> None:
        page = MagicMock(page_num=5, page_type=PageType.BODY)
        srce_dest = MagicMock()
        srce_dest.srce_pages = [page]

        comic = mock_comic_book()
        with patch.object(
            panel_boxes_module, "get_sorted_srce_and_dest_pages", return_value=srce_dest
        ):
            result = TitlePanelBoxes._get_srce_page_nums(comic)

        assert result == ["005"]


# ---------------------------------------------------------------------------
# TitlePanelBoxes._get_panel_boxes
# ---------------------------------------------------------------------------


class TestPrivateGetPanelBoxes:
    def test_delegates_to_get_panel_boxes(self, tmp_path: Path) -> None:
        db = mock_comics_database()
        tpb = TitlePanelBoxes(_comics_database=db)

        panel_file = tmp_path / "001.json"
        panel_file.write_text(_make_panel_segments_json())

        comic = mock_comic_book()
        comic.get_srce_panel_segments_file.return_value = panel_file

        result = tpb._get_panel_boxes(comic, "001")

        comic.get_srce_panel_segments_file.assert_called_once_with("001")
        assert isinstance(result, PagePanelBoxes)
        assert result.page_num == "001"


# ---------------------------------------------------------------------------
# TitlePanelBoxes.get_page_panel_boxes
# ---------------------------------------------------------------------------


class TestGetPagePanelBoxes:
    def test_returns_title_pages_panel_boxes(self, tmp_path: Path) -> None:
        db = mock_comics_database()
        db.get_fanta_volume_int_for.return_value = 3

        panel_file = tmp_path / "001.json"
        panel_file.write_text(_make_panel_segments_json())

        comic = mock_comic_book()
        comic.get_srce_panel_segments_file.return_value = panel_file
        db.get_comic_book_for.return_value = comic

        body_page = MagicMock(page_num=1, page_type=PageType.BODY)
        srce_dest = MagicMock()
        srce_dest.srce_pages = [body_page]

        tpb = TitlePanelBoxes(_comics_database=db)
        title = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD

        with patch.object(
            panel_boxes_module, "get_sorted_srce_and_dest_pages", return_value=srce_dest
        ):
            result = tpb.get_page_panel_boxes(title)

        assert result.title == title
        assert result.volume == 3
        assert "001" in result.pages
        assert isinstance(result.pages["001"], PagePanelBoxes)


class TestGetPagePanelBoxesOnePager:
    """A one-pager has no `.ini`, so it must resolve without a ComicBook."""

    def test_reads_the_segments_file_the_one_pager_resolver_finds(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Keyed by the home volume and page, wherever the segments file is found."""
        monkeypatch.setattr(
            panel_boxes_module,
            "get_one_pager_fanta_vol_and_page",
            lambda _title: (5, 123),
        )
        # A collection page's file, as for a one-pager that belongs to no story.
        panel_file = tmp_path / "595.json"
        panel_file.write_text(_make_panel_segments_json())
        resolver = MagicMock(return_value=panel_file)
        monkeypatch.setattr(panel_boxes_module, "get_one_pager_file", resolver)

        db = mock_comics_database()
        tpb = TitlePanelBoxes(_comics_database=db)

        result = tpb.get_page_panel_boxes(Titles.IF_THE_HAT_FITS)

        assert result.volume == 5
        assert list(result.pages) == ["123"]
        resolver.assert_called_once_with(
            Titles.IF_THE_HAT_FITS, db.get_fantagraphics_panel_segments_volume_dir, ".json"
        )
        db.get_comic_book_for.assert_not_called()

    def test_ordinary_title_is_left_to_the_comic_book_route(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            panel_boxes_module,
            "get_one_pager_fanta_vol_and_page",
            lambda _title: (None, None),
        )

        result = TitlePanelBoxes._one_pager_volume_and_page(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD)

        assert result is None


# ---------------------------------------------------------------------------
# check_page_panel_boxes
# ---------------------------------------------------------------------------


class TestCheckPagePanelBoxes:
    def test_matching_dimensions_no_error(self) -> None:
        ppb = make_page_panel_boxes(page_width=800, page_height=600)
        check_page_panel_boxes((800, 600), ppb)  # should not raise

    def test_width_mismatch_raises(self) -> None:
        ppb = make_page_panel_boxes(page_width=800, page_height=600)
        with pytest.raises(RuntimeError, match="width"):
            check_page_panel_boxes((900, 600), ppb)

    def test_height_mismatch_raises(self) -> None:
        ppb = make_page_panel_boxes(page_width=800, page_height=600)
        with pytest.raises(RuntimeError, match="height"):
            check_page_panel_boxes((800, 700), ppb)

    def test_both_mismatch_raises_on_width_first(self) -> None:
        ppb = make_page_panel_boxes(page_width=800, page_height=600)
        with pytest.raises(RuntimeError, match="width"):
            check_page_panel_boxes((900, 700), ppb)
