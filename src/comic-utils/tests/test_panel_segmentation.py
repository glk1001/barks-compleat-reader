# ruff: noqa: ANN401 - these tests deliberately feed malformed values to the validator.

from __future__ import annotations

import contextlib
import json
import subprocess
from pathlib import Path
from typing import Any, ClassVar
from unittest.mock import patch

import comic_utils.panel_segmentation as panel_segmentation_module
import pytest
from comic_utils.panel_segmentation import (
    KumikoBound,
    KumikoPanelSegmentation,
    PanelGaps,
    PanelMatch,
    PanelSegmentsFault,
    PanelSegmentsFinding,
    apply_panel_order_override,
    expand_panels_to_typical_gutter,
    find_absorbing_panels,
    get_distance_outside_outline,
    get_enclosing_panel,
    get_kumiko_panel_bound,
    get_min_max_panel_values,
    get_outline_box,
    get_outline_pixel_area,
    get_panel_gaps,
    get_panel_order,
    get_panel_outlines,
    get_panel_segments_finding_msg,
    get_reading_order,
    get_rect_area_in_outline,
    has_tight_gap,
    is_point_in_outline,
    is_rect_in_outline,
    match_panels,
    order_panel_outlines,
    read_panel_order_override,
    read_panel_outlines,
    sort_panels_in_reading_order,
    validate_panel_segments,
)
from PIL import Image


class TestGetKumikoPanelBound:
    def test_maps_the_raw_bound_positionally(self) -> None:
        assert get_kumiko_panel_bound((1, 2, 3, 4)) == KumikoBound(left=1, top=2, width=3, height=4)


class TestGetMinMaxPanelValues:
    def test_single_panel_uses_inclusive_extents(self) -> None:
        # width 100 starting at x=10 covers pixels 10..109 inclusive.
        result = get_min_max_panel_values({"panels": [[10, 20, 100, 200]]})
        assert result == (10, 20, 109, 219)

    def test_multiple_panels_take_overall_min_and_max(self) -> None:
        panels = [
            [50, 60, 100, 100],  # x: 50..149, y: 60..159
            [10, 300, 20, 20],  # x: 10..29,  y: 300..319
            [400, 5, 50, 10],  # x: 400..449, y: 5..14
        ]
        assert get_min_max_panel_values({"panels": panels}) == (10, 5, 449, 319)

    def test_panel_at_origin_is_valid(self) -> None:
        # Regression: the old implementation used 0 as an "unset" sentinel for the
        # maxima, so a 1x1 panel at the origin was rejected as "no panels".
        assert get_min_max_panel_values({"panels": [[0, 0, 1, 1]]}) == (0, 0, 0, 0)

    def test_no_panels_raises(self) -> None:
        with pytest.raises(ValueError, match="no panels"):
            get_min_max_panel_values({"panels": []})

    @pytest.mark.parametrize("panel", [[-1, 0, 10, 10], [0, -1, 10, 10]])
    def test_negative_origin_raises(self, panel: list[int]) -> None:
        with pytest.raises(ValueError, match="negative origin"):
            get_min_max_panel_values({"panels": [panel]})

    @pytest.mark.parametrize("panel", [[0, 0, 0, 10], [0, 0, 10, 0], [0, 0, -5, 10]])
    def test_non_positive_size_raises(self, panel: list[int]) -> None:
        with pytest.raises(ValueError, match="non-positive size"):
            get_min_max_panel_values({"panels": [panel]})


def _completed(stdout: str) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=0, stdout=stdout, stderr="")


def _run_kumiko(
    seg: KumikoPanelSegmentation, page: Path, kumiko_says: list[dict[str, Any]]
) -> tuple[dict[str, Any], Any]:
    """Segment a small page with kumiko's answer set; return the result and the run's call."""
    answer = _completed(json.dumps(kumiko_says))
    with patch.object(subprocess, "run", return_value=answer) as run:
        result = seg.get_panels_segment_info(Image.new("RGB", (4, 4)), page)
    return result, run.call_args


class TestKumikoPanelSegmentation:
    def test_saves_work_image_and_returns_first_segment(self, tmp_path: Path) -> None:
        work_dir = tmp_path / "work"
        work_dir.mkdir()
        seg = KumikoPanelSegmentation(work_dir, tmp_path / "building")
        page_info = {"panels": [[0, 0, 4, 4]], "processing_time": 1.5}

        result, call = _run_kumiko(seg, tmp_path / "pages" / "007.png", [page_info])

        assert result == page_info
        work_file = work_dir / "007_orig.jpg"
        assert work_file.is_file()
        # The whole command: kumiko's own script, run from the building repo's environment.
        assert call.args == (
            [
                "uv",
                "run",
                "--directory",
                str(tmp_path / "building"),
                str(Path.home() / "Prj/github/kumiko" / "kumiko"),
                "-i",
                str(work_file),
            ],
        )
        # check=True is what turns a failed run into the logged error below, not a
        # JSON error on its empty output.
        assert call.kwargs == {"capture_output": True, "text": True, "check": True}

    def test_no_panel_expansion_flag_is_passed(self, tmp_path: Path) -> None:
        seg = KumikoPanelSegmentation(tmp_path, tmp_path, no_panel_expansion=True)

        _result, call = _run_kumiko(seg, tmp_path / "p.png", [{"panels": []}])

        assert call.args[0][-3:] == ["-i", str(tmp_path / "p_orig.jpg"), "--no-panel-expansion"]

    def test_kumiko_failure_is_logged_and_re_raised(self, tmp_path: Path) -> None:
        seg = KumikoPanelSegmentation(tmp_path, tmp_path)
        error = subprocess.CalledProcessError(2, ["kumiko"], output="out", stderr="boom")
        logged: list[str] = []

        with (
            patch.object(subprocess, "run", side_effect=error),
            patch.object(panel_segmentation_module.logger, "error", side_effect=logged.append),
            pytest.raises(subprocess.CalledProcessError),
        ):
            seg.get_panels_segment_info(Image.new("RGB", (4, 4)), tmp_path / "p.png")

        assert logged == ["Kumiko failed with return code 2", "STDOUT: out", "STDERR: boom"]

    def test_multiple_pages_in_output_is_rejected(self, tmp_path: Path) -> None:
        seg = KumikoPanelSegmentation(tmp_path, tmp_path)

        with pytest.raises(AssertionError):
            _run_kumiko(seg, tmp_path / "p.png", [{"panels": []}, {"panels": []}])


# ---------------------------------------------------------------------------
# Reading order
# ---------------------------------------------------------------------------


# Real page geometries (x, y, w, h) from the Fantagraphics segments files.
JOGGED_2X2_TIERS = [  # Vol 10 p020: kumiko emitted this column-wise.
    [222, 194, 965, 511],
    [222, 731, 994, 780],
    [1189, 194, 885, 648],
    [1218, 868, 856, 647],
]
TALL_RIGHT_PANEL = [  # Vol 28 p093: panel 4 spans tiers 1 and 2.
    [147, 232, 891, 560],
    [1104, 232, 442, 560],
    [147, 857, 880, 631],
    [1612, 232, 335, 1228],
    [1093, 857, 854, 603],
]
TALL_LEFT_PANEL = [  # Vol 10 p065, tiers 3-4: panel 1 is tall, 2 and 3 stack beside it.
    [155, 1537, 743, 1319],
    [923, 1534, 1075, 651],
    [923, 2212, 1075, 644],
]


# Three tiers of two panels, 25 pixels apart, but for a caption drawn 2 pixels from its picture.
EVEN_PANELS = [
    [100, 100, 400, 300],
    [525, 100, 475, 300],
    [100, 425, 500, 300],
    [625, 425, 375, 300],
    [100, 750, 200, 300],
    [302, 750, 698, 300],
]


class TestGetPanelGaps:
    def test_only_a_box_next_to_another_has_a_gap(self) -> None:
        gaps = get_panel_gaps(EVEN_PANELS)

        assert gaps.across == [25, 25, 2]
        # One for each pair that share enough of their width, and none that skips a tier.
        assert set(gaps.down) == {25}

    def test_a_panel_beside_the_upper_one_does_not_hide_the_lower_one(self) -> None:
        """The right-hand panel starts a little higher than the left, and reaches less far."""
        panels = [[100, 103, 400, 297], [525, 100, 475, 308], [100, 416, 600, 300]]

        assert sorted(get_panel_gaps(panels).down) == [8, 16]

    def test_boxes_that_overlap_have_a_negative_gap(self) -> None:
        assert get_panel_gaps([[0, 0, 100, 100], [95, 0, 100, 100]]).across == [-5]

    def test_a_single_panel_has_none(self) -> None:
        gaps = get_panel_gaps([[0, 0, 100, 100]])

        assert gaps == PanelGaps([], [])
        assert gaps.get_smallest() is None


class TestHasTightGap:
    @pytest.mark.parametrize(("gap", "is_tight"), [(-5, True), (10, True), (11, False)])
    def test_ten_pixels_is_tight(self, gap: int, is_tight: bool) -> None:
        assert has_tight_gap([[0, 0, 100, 100], [100 + gap, 0, 100, 100]]) is is_tight
        assert has_tight_gap([[0, 0, 100, 100], [0, 100 + gap, 100, 100]]) is is_tight

    @pytest.mark.parametrize("panels", [[], [[0, 0, 100, 100]]])
    def test_boxes_on_their_own_are_not_tight(self, panels: list[list[int]]) -> None:
        assert has_tight_gap(panels) is False


class TestExpandPanelsToTypicalGutter:
    def test_one_tight_gap_does_not_close_up_the_others(self) -> None:
        assert expand_panels_to_typical_gutter(EVEN_PANELS) == EVEN_PANELS

    def test_a_title_is_filled_out_to_the_typical_gutter(self) -> None:
        panels = [list(p) for p in EVEN_PANELS]
        panels[0] = [150, 140, 300, 220]

        assert expand_panels_to_typical_gutter(panels) == EVEN_PANELS

    def test_no_side_is_moved_inwards(self) -> None:
        """A box already closer than the typical gutter, or overlapping, stays as found."""
        panels = [list(p) for p in EVEN_PANELS]
        panels[4] = [100, 750, 207, 300]

        assert expand_panels_to_typical_gutter(panels) == panels

    def test_the_panels_given_are_not_changed(self) -> None:
        panels = [[0, 0, 100, 100], [150, 10, 100, 80], [0, 125, 250, 100]]

        assert expand_panels_to_typical_gutter(panels) != panels
        assert panels == [[0, 0, 100, 100], [150, 10, 100, 80], [0, 125, 250, 100]]

    @pytest.mark.parametrize("panels", [[], [[5, 6, 100, 200]]])
    def test_a_box_on_its_own_is_unchanged(self, panels: list[list[int]]) -> None:
        assert expand_panels_to_typical_gutter(panels) == panels


def _order(panels: list[list[int]]) -> list[int]:
    return [panels.index(p) + 1 for p in sort_panels_in_reading_order(panels)]


class TestSortPanelsInReadingOrder:
    def test_clean_grid_is_unchanged(self) -> None:
        grid = [[x, y, 900, 600] for y in (0, 700, 1400, 2100) for x in (0, 1000)]
        assert _order(grid) == list(range(1, 9))

    def test_jogged_tiers_are_read_across_not_down(self) -> None:
        assert _order(JOGGED_2X2_TIERS) == [1, 3, 2, 4]

    def test_tall_panel_is_read_in_the_tier_it_starts_in(self) -> None:
        assert _order(TALL_RIGHT_PANEL) == [1, 2, 4, 3, 5]

    def test_tall_left_panel_then_stacked_neighbors(self) -> None:
        assert _order(TALL_LEFT_PANEL) == [1, 2, 3]

    def test_small_top_jitter_does_not_split_a_tier(self) -> None:
        panels = [[1000, 3, 900, 600], [0, 0, 900, 600]]
        assert _order(panels) == [2, 1]

    @pytest.mark.parametrize(
        ("lower_by", "order"),
        [
            pytest.param(400, [2, 1], id="at the tolerance: one tier, read across"),
            pytest.param(401, [1, 2], id="a pixel over: a tier of its own, read after"),
        ],
    )
    def test_a_panel_starts_a_tier_when_over_two_fifths_of_a_panel_lower(
        self, lower_by: int, order: list[int]
    ) -> None:
        # Both 1000 high, so the tolerance is 400. The lower panel is the left one, so
        # whether it shares the first panel's tier decides which of them is read first.
        panels = [[1000, 0, 900, 1000], [0, lower_by, 900, 1000]]
        assert _order(panels) == order

    def test_single_panel(self) -> None:
        assert sort_panels_in_reading_order([[5, 6, 7, 8]]) == [[5, 6, 7, 8]]

    def test_empty(self) -> None:
        assert sort_panels_in_reading_order([]) == []

    def test_returns_new_lists(self) -> None:
        panels = [(0, 0, 10, 10)]
        result = sort_panels_in_reading_order(panels)
        assert result == [[0, 0, 10, 10]]
        assert isinstance(result[0], list)


class TestGetReadingOrder:
    def test_it_gives_positions_in_the_order_the_panels_are_read(self) -> None:
        assert get_reading_order(JOGGED_2X2_TIERS) == [0, 2, 1, 3]

    def test_it_agrees_with_the_sorted_panels(self) -> None:
        order = get_reading_order(TALL_RIGHT_PANEL)

        assert [TALL_RIGHT_PANEL[i] for i in order] == sort_panels_in_reading_order(
            TALL_RIGHT_PANEL
        )

    def test_panels_with_the_same_box_keep_the_order_they_came_in(self) -> None:
        # What a slanted gutter leaves: two panels the boxes cannot tell apart.
        panels = [[500, 0, 400, 300], [0, 0, 400, 300], [0, 0, 400, 300]]

        assert get_reading_order(panels) == [1, 2, 0]

    def test_empty(self) -> None:
        assert get_reading_order([]) == []


class TestGetPanelOrder:
    def test_without_an_override_it_is_reading_order(self) -> None:
        assert get_panel_order(JOGGED_2X2_TIERS) == [0, 2, 1, 3]

    def test_the_override_picks_from_reading_order_not_from_the_order_given(self) -> None:
        # Reading order is positions 0, 2, 1, 3, and the override asks for its 2nd first.
        assert get_panel_order(JOGGED_2X2_TIERS, [2, 1, 3, 4]) == [2, 0, 1, 3]

    def test_it_agrees_with_sorting_the_panels_and_then_applying_the_override(self) -> None:
        override = [4, 3, 2, 1]

        order = get_panel_order(JOGGED_2X2_TIERS, override)

        assert [JOGGED_2X2_TIERS[i] for i in order] == apply_panel_order_override(
            sort_panels_in_reading_order(JOGGED_2X2_TIERS), override
        )

    def test_an_override_that_is_no_permutation_raises(self) -> None:
        with pytest.raises(ValueError, match="not a permutation"):
            get_panel_order(JOGGED_2X2_TIERS, [1, 2, 3])


class TestApplyPanelOrderOverride:
    def test_reorders(self) -> None:
        panels = [[1, 0, 1, 1], [2, 0, 1, 1], [3, 0, 1, 1]]
        assert apply_panel_order_override(panels, [3, 1, 2]) == [
            [3, 0, 1, 1],
            [1, 0, 1, 1],
            [2, 0, 1, 1],
        ]

    @pytest.mark.parametrize(
        "order",
        [
            [1, 2],
            [1, 1, 2],
            [0, 1, 2],
            [1, 2, 4],
            # Equal to 1, 2, 3 by value, so only the check that each is an int refuses them.
            [True, 2, 3],
            [1.0, 2, 3],
        ],
    )
    def test_non_permutation_raises(self, order: list[int]) -> None:
        panels = [[0, 0, 1, 1]] * 3
        with pytest.raises(ValueError, match="not a permutation"):
            apply_panel_order_override(panels, order)


class TestReadPanelOrderOverride:
    def test_reads_list(self, tmp_path: Path) -> None:
        f = tmp_path / "012-panel-order.json"
        f.write_text("[2, 1, 3]", encoding="utf-8")
        assert read_panel_order_override(f) == [2, 1, 3]

    @pytest.mark.parametrize("text", ['{"a": 1}', '["1", 2]', "[1.5, 2]", "[true, 2]"])
    def test_rejects_non_int_list(self, tmp_path: Path, text: str) -> None:
        f = tmp_path / "012-panel-order.json"
        f.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError, match="JSON list of ints"):
            read_panel_order_override(f)


# An L-shaped panel across the top and down the right, with a square one in its corner.
L_SHAPE = [[0, 0], [99, 0], [99, 99], [50, 99], [50, 39], [0, 39]]
IN_THE_CORNER = [[0, 50], [39, 50], [39, 99], [0, 99]]


class TestReadPanelOutlines:
    def test_reads_the_outlines_as_written(self, tmp_path: Path) -> None:
        f = tmp_path / "012-outlines.json"
        f.write_text(json.dumps([IN_THE_CORNER, L_SHAPE]), encoding="utf-8")

        assert read_panel_outlines(f) == [IN_THE_CORNER, L_SHAPE]

    @pytest.mark.parametrize(
        "text",
        [
            pytest.param('{"panels": 5}', id="not a list"),
            pytest.param("[]", id="no outlines"),
        ],
    )
    def test_rejects_what_is_not_a_list_of_outlines(self, tmp_path: Path, text: str) -> None:
        f = tmp_path / "012-outlines.json"
        f.write_text(text, encoding="utf-8")

        with pytest.raises(ValueError, match="JSON list of outlines"):
            read_panel_outlines(f)

    @pytest.mark.parametrize(
        "outline",
        [
            pytest.param([[0, 0], [9, 0]], id="two points"),
            pytest.param([[0, 0], [9, 0], [9]], id="a point with one coordinate"),
            pytest.param([[0, 0], [9, 0], [9, 9, 9]], id="a point with three"),
            pytest.param([[0, 0], [9, 0], [9, 9.5]], id="a coordinate that is not an int"),
            pytest.param([[0, 0], [9, 0], [9, True]], id="a coordinate that is a bool"),
            pytest.param([[0, 0], [9, 0], "99"], id="a point that is a string"),
            pytest.param("0,0 9,0 9,9", id="an outline that is a string"),
            pytest.param(5, id="an outline that is a number"),
        ],
    )
    def test_rejects_a_bad_outline_and_says_which(self, tmp_path: Path, outline: Any) -> None:
        f = tmp_path / "012-outlines.json"
        f.write_text(json.dumps([IN_THE_CORNER, outline]), encoding="utf-8")

        with pytest.raises(ValueError, match=r"Outline 2 .* 3 or more \[x, y\] points"):
            read_panel_outlines(f)

    def test_three_points_are_enough(self, tmp_path: Path) -> None:
        f = tmp_path / "012-outlines.json"
        f.write_text("[[[0, 0], [9, 0], [9, 9]]]", encoding="utf-8")

        assert read_panel_outlines(f) == [[[0, 0], [9, 0], [9, 9]]]


class TestGetOutlineBox:
    def test_the_box_holds_every_point_edges_included(self) -> None:
        # x runs 0..99 and y 0..99, which is 100 pixels each way.
        assert get_outline_box(L_SHAPE) == [0, 0, 100, 100]

    def test_the_box_starts_where_the_outline_does(self) -> None:
        assert get_outline_box([[30, 70], [10, 80], [25, 95]]) == [10, 70, 21, 26]


class TestGetPanelOutlines:
    """What a page's panels are shown with: never an error, the validator's job is that."""

    PANELS: ClassVar = [[0, 0, 100, 100], [0, 50, 40, 50]]

    def test_each_panel_gets_its_outline(self) -> None:
        info = {"panels": self.PANELS, "outlines": [L_SHAPE, IN_THE_CORNER]}

        assert get_panel_outlines(info) == [L_SHAPE, IN_THE_CORNER]

    def test_a_page_without_outlines_has_none_for_each_panel(self) -> None:
        assert get_panel_outlines({"panels": self.PANELS}) == [None, None]

    @pytest.mark.parametrize(
        "outlines",
        [
            pytest.param([L_SHAPE], id="too few"),
            pytest.param([L_SHAPE] * 3, id="too many"),
            pytest.param("outlines", id="a string"),
            pytest.param(None, id="nothing"),
        ],
    )
    def test_outlines_that_do_not_pair_off_with_the_panels_are_left_out(
        self, outlines: Any
    ) -> None:
        info = {"panels": self.PANELS, "outlines": outlines}

        assert get_panel_outlines(info) == [None, None]

    def test_an_outline_that_is_not_one_is_left_out_and_the_rest_kept(self) -> None:
        info = {"panels": self.PANELS, "outlines": [L_SHAPE, [[0, 50], [39, 50]]]}

        assert get_panel_outlines(info) == [L_SHAPE, None]

    def test_a_page_with_no_panels_has_no_outlines(self) -> None:
        assert get_panel_outlines({"panels": []}) == []


class TestOrderPanelOutlines:
    def test_panels_are_the_outlines_boxes_in_reading_order(self) -> None:
        panels, outlines = order_panel_outlines([IN_THE_CORNER, L_SHAPE])

        assert panels == [[0, 0, 100, 100], [0, 50, 40, 50]]
        assert outlines == [L_SHAPE, IN_THE_CORNER]

    def test_the_order_override_moves_each_outline_with_its_panel(self) -> None:
        panels, outlines = order_panel_outlines([L_SHAPE, IN_THE_CORNER], [2, 1])

        assert panels == [[0, 50, 40, 50], [0, 0, 100, 100]]
        assert outlines == [IN_THE_CORNER, L_SHAPE]

    def test_outlines_with_the_same_box_are_not_mixed_up(self) -> None:
        # A slanted gutter cuts a rectangle into two triangles with one box between them.
        upper = [[0, 0], [99, 0], [0, 99]]
        lower = [[99, 0], [99, 99], [0, 99]]

        panels, outlines = order_panel_outlines([upper, lower], [2, 1])

        assert panels == [[0, 0, 100, 100], [0, 0, 100, 100]]
        assert outlines == [lower, upper]

    def test_a_bad_order_override_raises(self) -> None:
        with pytest.raises(ValueError, match="not a permutation"):
            order_panel_outlines([L_SHAPE, IN_THE_CORNER], [1, 2, 3])

    def test_the_outlines_given_are_not_the_lists_returned(self) -> None:
        given = [[[0, 0], [9, 0], [9, 9]]]

        _panels, outlines = order_panel_outlines(given)
        outlines[0][0][0] = 5

        assert given == [[[0, 0], [9, 0], [9, 9]]]


# ---------------------------------------------------------------------------
# validate_panel_segments
# ---------------------------------------------------------------------------

PAGE = (1000, 1500)
CLEAN_PANELS = [[0, 0, 400, 300], [500, 0, 400, 300], [0, 400, 400, 300], [500, 400, 400, 300]]


def _segments(
    panels: list[Any],
    *,
    size: Any = PAGE,
    overall: Any = None,
    numbering: Any = "ltr",
) -> dict[str, Any]:
    if overall is None and panels:
        # The bounds the panels really have, where they have any: a malformed panel
        # leaves them unset, and such a test names its own.
        with contextlib.suppress(ValueError, TypeError):
            overall = list(get_min_max_panel_values({"panels": panels}))
    return {
        "filename": "x.jpg",
        "size": list(size) if isinstance(size, tuple) else size,
        "numbering": numbering,
        "gutters": [0, 0],
        "license": None,
        "panels": panels,
        "overall_bounds": overall,
    }


def _findings(info: dict[str, Any], **kwargs: Any) -> list[PanelSegmentsFinding]:
    kwargs.setdefault("has_overall_bounds_override", False)
    return validate_panel_segments(info, **kwargs)


def _faults(info: dict[str, Any], **kwargs: Any) -> list[PanelSegmentsFault]:
    return [f.fault for f in _findings(info, **kwargs)]


# An L across the top and down the right: a 300 pixel square with its bottom left corner,
# 200 pixels wide and 200 high, cut out of it.
TOP_AND_RIGHT_L = [[0, 0], [300, 0], [300, 300], [200, 300], [200, 100], [0, 100]]

# Volume 22 page 062 and volume 9 page 076, as traced: the two pages whose text went to
# the wrong panel while a panel was only ever its box.
PAGE_22_062_OUTLINES = [
    [[2017, 192], [233, 194], [230, 822], [1185, 822], [1188, 1062], [2011, 1064]],
    [[1158, 850], [230, 856], [232, 2034], [1073, 2033], [1074, 1933], [1162, 1931]],
    [[1189, 1093], [1191, 1931], [2016, 1931], [2016, 1095]],
    [[1074, 2061], [232, 2063], [235, 2802], [1078, 2804]],
    [[1105, 1964], [1110, 2804], [2020, 2803], [2017, 1963]],
]
PAGE_9_076_OUTLINES = [
    [[239, 944], [1143, 478], [1144, 201], [242, 197]],
    [[1174, 199], [1175, 462], [1349, 744], [2049, 799], [2049, 199]],
    [[1162, 501], [239, 982], [240, 1508], [643, 1505], [1211, 583]],
    [
        [675, 1502],
        [2048, 1510],
        [2049, 830],
        [1436, 779],
        [1424, 761],
        [1409, 776],
        [1336, 771],
        [1225, 607],
        [985, 998],
        [960, 997],
        [972, 1019],
    ],
    [[240, 1538], [241, 2333], [2050, 2117], [2048, 1541]],
    [[1212, 2246], [241, 2360], [239, 2847], [1209, 2850]],
    [[2050, 2147], [1245, 2239], [1239, 2849], [2048, 2853]],
]


def _boxes(outlines: list[list[list[int]]]) -> list[list[int]]:
    return [get_outline_box(outline) for outline in outlines]


class TestIsPointInOutline:
    @pytest.mark.parametrize(
        ("point", "inside"),
        [
            ((150, 50), True),  # in the L's top arm
            ((250, 200), True),  # in its right arm
            ((100, 200), False),  # in the corner cut out of it
            ((350, 50), False),  # off to the right
            ((100, 100), True),  # on the edge of the cut-out corner
            ((200, 100), True),  # on the inner corner itself
            ((0, 0), True),  # on an outer corner
            ((300, 150), True),  # on the right side
        ],
    )
    def test_a_point_is_inside_or_on_the_outline_or_it_is_not(
        self, point: tuple[int, int], inside: bool
    ) -> None:
        assert is_point_in_outline(*point, TOP_AND_RIGHT_L) is inside

    def test_the_way_round_the_outline_is_drawn_makes_no_difference(self) -> None:
        assert is_point_in_outline(250, 200, TOP_AND_RIGHT_L[::-1])
        assert not is_point_in_outline(100, 200, TOP_AND_RIGHT_L[::-1])


class TestIsRectInOutline:
    @pytest.mark.parametrize(
        ("rect", "inside"),
        [
            ((10, 10, 290, 90), True),  # in the top arm
            ((210, 110, 290, 290), True),  # in the right arm
            ((0, 0, 300, 100), True),  # the whole top arm, touching it all round
            ((200, 0, 300, 300), True),  # the whole right arm
            ((10, 110, 190, 290), False),  # in the corner cut out of the L
            ((150, 50, 250, 150), False),  # over the inner corner
            ((250, 50, 350, 90), False),  # hanging out of the right side
            ((0, 100, 200, 300), False),  # exactly the cut-out corner: it only touches
        ],
    )
    def test_a_rect_is_wholly_inside_the_outline_or_it_is_not(
        self, rect: tuple[int, int, int, int], inside: bool
    ) -> None:
        assert is_rect_in_outline(rect, TOP_AND_RIGHT_L) is inside

    def test_all_four_corners_inside_is_not_enough(self) -> None:
        """The corner cut out of an L can cut into a rectangle whose corners all miss it."""
        notched = [[0, 0], [300, 0], [300, 300], [0, 300], [0, 200], [100, 200], [100, 100]]
        notched += [[0, 100]]
        across_the_notch = (50, 50, 250, 250)

        x0, y0, x1, y1 = across_the_notch
        assert all(is_point_in_outline(x, y, notched) for x in (x0, x1) for y in (y0, y1))
        assert not is_rect_in_outline(across_the_notch, notched)

    def test_a_rect_with_no_width_is_judged_by_its_corners(self) -> None:
        assert is_rect_in_outline((250, 110, 250, 290), TOP_AND_RIGHT_L)
        assert not is_rect_in_outline((100, 110, 100, 290), TOP_AND_RIGHT_L)


class TestGetEnclosingPanel:
    BOXES: ClassVar = [[0, 0, 100, 100], [200, 0, 100, 100]]
    NO_OUTLINES: ClassVar = [None, None]

    def test_a_rect_inside_a_box_is_in_that_panel(self) -> None:
        assert get_enclosing_panel(self.BOXES, self.NO_OUTLINES, (210, 10, 290, 90)) == 1

    def test_a_rect_that_touches_the_edges_of_its_box_is_still_inside_it(self) -> None:
        assert get_enclosing_panel(self.BOXES, self.NO_OUTLINES, (0, 0, 100, 100)) == 0

    def test_a_rect_that_hangs_out_of_every_box_is_in_no_panel(self) -> None:
        assert get_enclosing_panel(self.BOXES, self.NO_OUTLINES, (90, 10, 210, 90)) == -1
        assert get_enclosing_panel(self.BOXES, self.NO_OUTLINES, (50, 50, 101, 90)) == -1

    def test_the_first_of_two_overlapping_boxes_wins(self) -> None:
        """What a page without outlines has always done, and still does."""
        overlapping = [[0, 0, 200, 200], [100, 100, 200, 200]]

        assert get_enclosing_panel(overlapping, [None, None], (120, 120, 180, 180)) == 0

    def test_an_outline_decides_where_a_panel_has_one(self) -> None:
        """Each of an L and the panel in its corner is inside the other's box, or nearly."""
        in_the_corner = [[0, 120], [180, 120], [180, 300], [0, 300]]
        boxes = _boxes([TOP_AND_RIGHT_L, in_the_corner])

        by_box = get_enclosing_panel(boxes, [None, None], (20, 140, 160, 280))
        by_shape = get_enclosing_panel(boxes, [TOP_AND_RIGHT_L, in_the_corner], (20, 140, 160, 280))

        assert by_box == 0, "the L's box holds the corner panel's text"
        assert by_shape == 1

    def test_soon_is_in_the_panel_it_was_lettered_in(self) -> None:
        """Volume 22 page 062: the caption is in panel 2, under panel 1's overhang."""
        soon = (254, 865, 470, 993)
        boxes = _boxes(PAGE_22_062_OUTLINES)

        assert get_enclosing_panel(boxes, [None] * 5, soon) == 0
        assert get_enclosing_panel(boxes, PAGE_22_062_OUTLINES, soon) == 1

    def test_text_in_the_arm_of_an_l_stays_in_the_l(self) -> None:
        """Volume 22 page 062: the barrel's label, in the part of panel 1 beside panel 2."""
        cosmic_rays = (1829, 903, 1991, 1002)

        assert (
            get_enclosing_panel(_boxes(PAGE_22_062_OUTLINES), PAGE_22_062_OUTLINES, cosmic_rays)
            == 0
        )

    def test_a_balloon_inside_three_slanted_panels_boxes_goes_to_none_of_the_wrong_ones(
        self,
    ) -> None:
        """Volume 9 page 076: by the boxes the bear balloon was panel 1's. It is panel 3's.

        Its corner is a pixel over the slanted gutter, so the whole of it is inside no
        outline. Whoever asks then tries a smaller rectangle, as they always have for
        text that overhangs a border, and that is in panel 3.
        """
        bear = (747, 716, 986, 793)
        smaller = (767, 736, 966, 773)
        boxes = _boxes(PAGE_9_076_OUTLINES)

        assert get_enclosing_panel(boxes, [None] * 7, bear) == 0
        assert get_enclosing_panel(boxes, PAGE_9_076_OUTLINES, bear) == -1
        panel_3 = 2
        assert get_enclosing_panel(boxes, PAGE_9_076_OUTLINES, smaller) == panel_3

    def test_a_page_can_mix_panels_with_outlines_and_panels_without(self) -> None:
        boxes = [*_boxes([TOP_AND_RIGHT_L]), [400, 0, 100, 100]]

        assert get_enclosing_panel(boxes, [TOP_AND_RIGHT_L, None], (410, 10, 490, 90)) == 1
        assert get_enclosing_panel(boxes, [TOP_AND_RIGHT_L, None], (10, 110, 190, 290)) == -1


class TestGetOutlinePixelArea:
    def test_an_outline_that_is_a_box_holds_the_boxes_pixels(self) -> None:
        """A box 101 wide and 51 high, whose corners are 100 and 50 apart."""
        as_outline = [[10, 20], [110, 20], [110, 70], [10, 70]]

        assert get_outline_pixel_area(as_outline) == 101 * 51

    def test_the_way_round_it_is_drawn_makes_no_difference(self) -> None:
        assert get_outline_pixel_area(TOP_AND_RIGHT_L) == get_outline_pixel_area(
            TOP_AND_RIGHT_L[::-1]
        )

    def test_an_l_holds_its_square_less_the_corner_cut_out(self) -> None:
        """The pixels on the two edges of the cut belong to the L, not to the cut."""
        whole_square = 301 * 301
        cut_corner = 200 * 200

        assert get_outline_pixel_area(TOP_AND_RIGHT_L) == whole_square - cut_corner

    def test_a_slanted_edge_is_counted_to_the_pixel(self) -> None:
        """Half a 4 by 4 square: 15 of the 25 points of the grid are in or on it."""
        triangle = [[0, 0], [4, 0], [0, 4]]

        assert get_outline_pixel_area(triangle) == 15  # noqa: PLR2004

    def test_fewer_than_three_points_hold_nothing(self) -> None:
        assert get_outline_pixel_area([[0, 0], [10, 10]]) == 0.0


class TestGetRectAreaInOutline:
    @pytest.mark.parametrize(
        ("rect", "area"),
        [
            ((10, 10, 110, 60), 5000),  # wholly inside the top arm
            ((10, 110, 190, 290), 0),  # wholly in the corner cut out of the L
            ((400, 0, 500, 100), 0),  # clear of it altogether
            ((250, 50, 350, 90), 2000),  # half out of the right side
            ((150, 50, 250, 150), 7500),  # over the inner corner: a quarter is cut out
            ((0, 0, 300, 300), 50000),  # the whole square: all of the L
        ],
    )
    def test_the_area_inside_is_what_the_l_covers_of_the_rect(
        self, rect: tuple[int, int, int, int], area: int
    ) -> None:
        assert get_rect_area_in_outline(rect, TOP_AND_RIGHT_L) == pytest.approx(area)

    def test_the_way_round_the_outline_is_drawn_makes_no_difference(self) -> None:
        over_the_corner = (150, 50, 250, 150)

        assert get_rect_area_in_outline(over_the_corner, TOP_AND_RIGHT_L[::-1]) == pytest.approx(
            7500
        )

    def test_a_slanted_edge_cuts_a_rect_cornerwise(self) -> None:
        triangle = [[0, 0], [100, 0], [0, 100]]

        assert get_rect_area_in_outline((0, 0, 100, 100), triangle) == pytest.approx(5000)
        assert get_rect_area_in_outline((50, 50, 100, 100), triangle) == pytest.approx(0)

    def test_the_bear_balloon_is_all_but_a_sliver_inside_its_panel(self) -> None:
        """Volume 9 page 076: a corner of the balloon's box is a pixel over the gutter."""
        bear = (747, 716, 986, 793)
        whole = (986 - 747) * (793 - 716)

        inside = get_rect_area_in_outline(bear, PAGE_9_076_OUTLINES[2])

        assert 0.999 * whole < inside < whole


class TestGetDistanceOutsideOutline:
    @pytest.mark.parametrize(
        ("point", "distance"),
        [
            ((150, 50), 0.0),  # inside
            ((300, 150), 0.0),  # on an edge
            ((340, 150), 40.0),  # straight out from the right side
            ((100, 130), 30.0),  # in the cut corner, below the top arm
            ((330, 340), 50.0),  # out past the bottom right corner, a 3-4-5 away
        ],
    )
    def test_a_point_is_as_far_out_as_the_nearest_edge(
        self, point: tuple[int, int], distance: float
    ) -> None:
        assert get_distance_outside_outline(*point, TOP_AND_RIGHT_L) == pytest.approx(distance)


class TestFindAbsorbingPanels:
    def test_the_lesser_piece_of_a_split_panel_is_part_of_the_whole_one(self) -> None:
        """Volume 28 page 107: two boxes across the page are one panel now."""
        old = [[148, 1524, 1001, 609], [1149, 1523, 811, 608]]
        new = [[148, 1521, 1812, 613]]
        match = match_panels(old, new)

        assert match == PanelMatch((0,), (1,))
        assert find_absorbing_panels(old, new, match) == {1: 0}

    def test_two_pieces_too_small_to_match_are_both_part_of_the_whole(self) -> None:
        """Volume 1 page 634: neither piece is a third of the panel they were cut from."""
        old = [[149, 1885, 724, 559], [899, 2033, 1045, 411]]
        new = [[148, 1518, 1797, 1032]]
        match = match_panels(old, new)

        assert match == PanelMatch((None,), (0, 1))
        assert find_absorbing_panels(old, new, match) == {0: 0, 1: 0}

    def test_a_piece_need_not_be_inside_to_the_pixel(self) -> None:
        """Volume 1 page 624: nine tenths of the old box is inside the new panel."""
        old = [[226, 187, 892, 639], [1139, 187, 887, 636]]
        new = [[147, 192, 1799, 872]]
        match = match_panels(old, new)

        assert find_absorbing_panels(old, new, match) == {match.unmatched_old[0]: 0}

    def test_a_panel_that_is_simply_gone_is_part_of_nothing(self) -> None:
        old = [[0, 0, 100, 100], [200, 0, 100, 100]]
        new = [[0, 0, 100, 100]]
        match = match_panels(old, new)

        assert match.unmatched_old == (1,)
        assert find_absorbing_panels(old, new, match) == {}

    def test_a_panel_half_inside_another_is_not_a_piece_of_it(self) -> None:
        old = [[0, 0, 300, 100], [250, 0, 100, 100]]
        new = [[0, 0, 300, 100]]
        match = match_panels(old, new)

        assert find_absorbing_panels(old, new, match) == {}

    def test_nothing_unmatched_means_nothing_absorbed(self) -> None:
        boxes = [[0, 0, 100, 100]]

        assert find_absorbing_panels(boxes, boxes, match_panels(boxes, boxes)) == {}


class TestMatchPanels:
    def test_the_same_boxes_are_unchanged(self) -> None:
        boxes = [[0, 0, 100, 100], [200, 0, 100, 100]]

        match = match_panels(boxes, boxes)

        assert match == PanelMatch((0, 1), ())
        assert match.is_unchanged

    def test_boxes_that_moved_a_little_keep_their_places(self) -> None:
        old = [[0, 0, 100, 100], [200, 0, 100, 100]]
        new = [[2, 3, 97, 95], [198, 0, 104, 101]]

        assert match_panels(old, new).is_unchanged

    def test_a_panel_the_page_did_not_have_pushes_the_later_ones_along(self) -> None:
        """Volume 21 page 024, where the segments had missed the inset in the bottom row."""
        old = [
            [154, 192, 1054, 871],
            [1233, 192, 699, 843],
            [154, 1066, 692, 863],
            [871, 1038, 1061, 892],
            [154, 1932, 903, 876],
            [1082, 1933, 850, 875],
        ]
        new = [
            [154, 194, 1049, 840],
            [1233, 193, 698, 843],
            [155, 1067, 690, 837],
            [873, 1051, 1057, 855],
            [155, 1932, 902, 871],
            [839, 1932, 304, 471],
            [1082, 1933, 847, 875],
        ]

        match = match_panels(old, new)

        assert match == PanelMatch((0, 1, 2, 3, 4, None, 5), ())
        assert not match.is_unchanged

    def test_the_bigger_boxes_round_slanted_panels_are_still_the_same_panels(self) -> None:
        """Volume 9 page 076: every box grew to hold its slanted panel, and none moved."""
        old = [
            [235, 195, 920, 473],
            [1171, 195, 883, 529],
            [235, 681, 910, 839],
            [1161, 737, 893, 783],
            [235, 1533, 1819, 590],
            [235, 2136, 986, 720],
            [1237, 2136, 817, 720],
        ]

        assert match_panels(old, _boxes(PAGE_9_076_OUTLINES)).is_unchanged

    def test_a_panel_that_is_gone_is_left_unmatched(self) -> None:
        old = [[0, 0, 100, 100], [200, 0, 100, 100], [0, 200, 300, 100]]
        new = [[0, 0, 100, 100], [0, 200, 300, 100]]

        match = match_panels(old, new)

        assert match == PanelMatch((0, 2), (1,))
        assert not match.is_unchanged

    def test_panels_read_in_another_order_are_matched_by_where_they_are(self) -> None:
        old = [[0, 0, 100, 100], [200, 0, 100, 100]]

        match = match_panels(old, old[::-1])

        assert match == PanelMatch((1, 0), ())
        assert not match.is_unchanged

    def test_two_panels_merged_into_one_leave_the_lesser_part_unmatched(self) -> None:
        old = [[0, 0, 180, 100], [200, 0, 100, 100]]
        new = [[0, 0, 300, 100]]

        assert match_panels(old, new) == PanelMatch((0,), (1,))

    def test_a_box_that_barely_meets_another_is_not_the_same_panel(self) -> None:
        old = [[0, 0, 100, 100]]
        new = [[90, 90, 100, 100]]

        assert match_panels(old, new) == PanelMatch((None,), (0,))

    def test_a_page_with_no_panels_before_has_all_new_ones(self) -> None:
        assert match_panels([], [[0, 0, 10, 10]]) == PanelMatch((None,), ())


class TestValidatePanelSegments:
    def test_clean_page(self) -> None:
        assert _faults(_segments(CLEAN_PANELS)) == []

    def test_unsorted_panels(self) -> None:
        info = _segments(JOGGED_2X2_TIERS, size=(2216, 3056))
        findings = _findings(info)
        assert [f.fault for f in findings] == [PanelSegmentsFault.NOT_IN_READING_ORDER]
        assert findings[0].detail == "[1, 3, 2, 4]"

    def test_unsorted_panels_matching_override_are_fine(self) -> None:
        info = _segments(JOGGED_2X2_TIERS, size=(2216, 3056))
        # Tier order is 1,3,2,4; this override says "read the tier-sorted panels as 1,3,2,4",
        # which lands back on the kumiko order the file has.
        assert _faults(info, panel_order_override=[1, 3, 2, 4]) == []

    def test_bad_override(self) -> None:
        assert _faults(_segments(CLEAN_PANELS), panel_order_override=[1, 2]) == [
            PanelSegmentsFault.BAD_ORDER_OVERRIDE
        ]

    def test_touching_panels_are_fine(self) -> None:
        assert _faults(_segments([[0, 0, 100, 100], [100, 0, 100, 100]])) == []

    def test_overlap(self) -> None:
        info = _segments([[0, 0, 100, 100], [50, 0, 100, 100]])
        findings = _findings(info)
        assert [(f.fault, f.panel_nums, f.detail) for f in findings] == [
            (PanelSegmentsFault.PANEL_OVERLAP, (1, 2), "50.0%")
        ]

    def test_overlap_at_threshold_is_fine(self) -> None:
        assert _faults(_segments([[0, 0, 100, 100], [90, 0, 100, 100]])) == []

    def test_the_overlap_allowed_is_the_caller_s_to_set(self) -> None:
        info = _segments([[0, 0, 100, 100], [90, 0, 100, 100]])  # 10% of the smaller panel
        assert _faults(info, max_overlap_percent=9.9) == [PanelSegmentsFault.PANEL_OVERLAP]
        assert _faults(info, max_overlap_percent=10.0) == []

    def test_no_panels(self) -> None:
        assert _faults(_segments([], overall=[0, 0, 1, 1])) == [PanelSegmentsFault.NO_PANELS]

    @pytest.mark.parametrize(
        "panel",
        [
            pytest.param([900, 0, 100, 100], id="flush to the right edge"),
            pytest.param([0, 1400, 100, 100], id="flush to the bottom edge"),
            pytest.param([0, 0, 1000, 1500], id="the whole page"),
        ],
    )
    def test_a_panel_reaching_the_page_s_edge_is_inside_it(self, panel: list[int]) -> None:
        info = _segments([panel], overall=[0, 0, 1, 1])
        assert _faults(info, has_overall_bounds_override=True) == []

    @pytest.mark.parametrize(
        "panel",
        [
            [950, 0, 100, 100],
            [901, 0, 100, 100],
            [0, 1450, 100, 100],
            [0, 1401, 100, 100],
            [-1, 0, 10, 10],
            [0, -1, 10, 10],
        ],
    )
    def test_panel_outside_page(self, panel: list[int]) -> None:
        info = _segments([panel], overall=[0, 0, 1, 1])
        findings = _findings(info, has_overall_bounds_override=True)
        assert [(f.fault, f.panel_nums) for f in findings] == [
            (PanelSegmentsFault.PANEL_OUTSIDE_PAGE, (1,))
        ]

    def test_non_positive_size_has_no_mismatch_cascade(self) -> None:
        info = _segments([[0, 0, 0, 10], [0, 20, 10, 10]], overall=[0, 20, 9, 29])
        assert _faults(info) == [PanelSegmentsFault.NON_POSITIVE_PANEL_SIZE]

    def test_bad_panel_shape(self) -> None:
        info = _segments([[0, 0, 10], [0, 20, 10, 10]], overall=[0, 20, 9, 29])
        findings = _findings(info)
        assert [(f.fault, f.panel_nums) for f in findings] == [
            (PanelSegmentsFault.BAD_PANEL_SHAPE, (1,))
        ]

    def test_overall_bounds_mismatch(self) -> None:
        info = _segments(CLEAN_PANELS, overall=[0, 0, 899, 700])
        findings = _findings(info)
        assert [f.fault for f in findings] == [PanelSegmentsFault.OVERALL_BOUNDS_MISMATCH]
        assert findings[0].detail == "expected [0, 0, 899, 699], got [0, 0, 899, 700]"

    def test_overall_bounds_mismatch_allowed_with_override(self) -> None:
        info = _segments(CLEAN_PANELS, overall=[0, 0, 899, 700])
        assert _faults(info, has_overall_bounds_override=True) == []

    @pytest.mark.parametrize(
        "overall",
        [
            pytest.param([0, 0, 999, 1499], id="the page's last pixel each way"),
            pytest.param([5, 5, 5, 5], id="one pixel"),
        ],
    )
    def test_overall_bounds_up_to_the_page_s_last_pixel_are_fine(self, overall: list[int]) -> None:
        info = _segments(CLEAN_PANELS, overall=overall)
        assert _faults(info, has_overall_bounds_override=True) == []

    @pytest.mark.parametrize(
        "overall",
        [
            [0, 0, 2000, 10],
            [0, 0, 1000, 10],  # x1 is a pixel, so the page's width is one past the last
            [0, 0, 10, 1500],
            [10, 10, 5, 20],
            [10, 10, 20, 5],
            [-1, 0, 5, 5],
            [0, -1, 5, 5],
            [0, 0, 5],
            "x",
        ],
    )
    def test_bad_overall_bounds(self, overall: Any) -> None:
        info = _segments(CLEAN_PANELS, overall=overall)
        assert _faults(info, has_overall_bounds_override=True) == [
            PanelSegmentsFault.BAD_OVERALL_BOUNDS
        ]

    def test_numbering_not_ltr(self) -> None:
        assert _faults(_segments(CLEAN_PANELS, numbering="rtl")) == [
            PanelSegmentsFault.NUMBERING_NOT_LTR
        ]

    def test_missing_size_still_checks_geometry(self) -> None:
        info = _segments([[0, 0, 100, 100], [50, 0, 100, 100]])
        del info["size"]
        findings = _findings(info)
        assert (findings[0].fault, findings[0].detail) == (PanelSegmentsFault.MISSING_KEY, "size")
        assert PanelSegmentsFault.PANEL_OVERLAP in [f.fault for f in findings]

    @pytest.mark.parametrize("key", ["panels", "size", "overall_bounds", "numbering"])
    def test_a_missing_key_is_named_and_is_the_only_finding_on_a_clean_page(self, key: str) -> None:
        info = _segments(CLEAN_PANELS)
        del info[key]
        findings = _findings(info)
        assert [(f.fault, f.detail) for f in findings] == [(PanelSegmentsFault.MISSING_KEY, key)]

    @pytest.mark.parametrize("size", [[0, 100], [100], ["a", 1], [True, 1], "big"])
    def test_bad_page_size(self, size: Any) -> None:
        assert _faults(_segments(CLEAN_PANELS, size=size)) == [PanelSegmentsFault.BAD_PAGE_SIZE]

    def test_page_size_mismatch(self) -> None:
        info = _segments(CLEAN_PANELS)
        assert _faults(info, actual_page_size=(1000, 1499)) == [
            PanelSegmentsFault.PAGE_SIZE_MISMATCH
        ]
        assert _faults(info, actual_page_size=(1000, 1500)) == []


def _outlined(outlines: list[Any], **kwargs: Any) -> dict[str, Any]:
    """Segments as the bounding run makes them for a page with an outlines override."""
    panels, ordered = order_panel_outlines(outlines)
    return {**_segments(panels, **kwargs), "outlines": ordered}


# Either side of a gutter that slants across a 1000x1500 page, and sharing one box.
ABOVE_THE_SLANT = [[0, 0], [999, 0], [0, 1499]]
BELOW_THE_SLANT = [[999, 20], [999, 1499], [20, 1499]]


class TestValidatePanelSegmentsWithOutlines:
    """A page whose panels are outlines: the boxes may overlap, the outlines may not."""

    def test_an_l_shape_with_a_panel_in_its_corner_is_good(self) -> None:
        info = _outlined([L_SHAPE, IN_THE_CORNER])

        # The boxes overlap by the whole of the smaller panel, and that is as it should be.
        assert info["panels"] == [[0, 0, 100, 100], [0, 50, 40, 50]]
        assert _findings(info) == []

    def test_the_same_boxes_without_outlines_overlap(self) -> None:
        info = _outlined([L_SHAPE, IN_THE_CORNER])
        del info["outlines"]

        assert _faults(info) == [PanelSegmentsFault.PANEL_OVERLAP]

    def test_panels_either_side_of_a_slanted_gutter_are_good(self) -> None:
        assert _findings(_outlined([ABOVE_THE_SLANT, BELOW_THE_SLANT])) == []

    def test_outlines_that_cross_are_an_overlap(self) -> None:
        # The corner panel drawn twice as wide, so its right half is inside the L's leg.
        too_wide = [[0, 50], [79, 50], [79, 99], [0, 99]]

        findings = _findings(_outlined([L_SHAPE, too_wide]))

        assert [f.fault for f in findings] == [PanelSegmentsFault.PANEL_OVERLAP]
        assert findings[0].panel_nums == (1, 2)
        # Columns 50 to 79 of the 80 it is wide lie inside the L.
        assert findings[0].detail == "37.5%"

    def test_the_overlap_allowed_is_the_caller_s_to_set(self) -> None:
        too_wide = [[0, 50], [79, 50], [79, 99], [0, 99]]
        info = _outlined([L_SHAPE, too_wide])

        assert _findings(info, max_overlap_percent=37.5) == []
        assert _faults(info, max_overlap_percent=37.4) == [PanelSegmentsFault.PANEL_OVERLAP]

    def test_outlines_that_share_an_edge_do_not_overlap(self) -> None:
        left = [[0, 0], [50, 0], [50, 99], [0, 99]]
        right = [[50, 0], [99, 0], [99, 99], [50, 99]]

        assert _findings(_outlined([left, right])) == []

    @pytest.mark.parametrize(
        ("outlines", "detail"),
        [
            pytest.param([L_SHAPE], "1 outlines for 2 panels", id="too few"),
            pytest.param([L_SHAPE] * 3, "3 outlines for 2 panels", id="too many"),
            pytest.param([], "0 outlines for 2 panels", id="none"),
            pytest.param(5, "not a list, 5", id="not a list"),
            pytest.param("outlines", "not a list, 'outlines'", id="a string"),
        ],
    )
    def test_outlines_that_do_not_match_the_panels(self, outlines: Any, detail: str) -> None:
        info = _outlined([L_SHAPE, IN_THE_CORNER])
        info["outlines"] = outlines

        findings = _findings(info)

        # Nothing is said of the boxes' overlap: a page with outlines is not judged by it.
        assert [f.fault for f in findings] == [PanelSegmentsFault.OUTLINES_DO_NOT_MATCH_PANELS]
        assert findings[0].detail == detail

    @pytest.mark.parametrize(
        "outline",
        [
            pytest.param([[0, 50], [39, 50]], id="two points"),
            pytest.param([[0, 50], [39, 50], [39]], id="a point with one coordinate"),
            pytest.param([[0, 50], [39, 50], [39, 99.0]], id="a coordinate that is not an int"),
            pytest.param([0, 50, 40, 50], id="a box"),
            pytest.param(None, id="nothing"),
        ],
    )
    def test_a_bad_outline_is_named_by_its_panel(self, outline: Any) -> None:
        info = _outlined([L_SHAPE, IN_THE_CORNER])
        info["outlines"][1] = outline

        findings = _findings(info)

        assert [f.fault for f in findings] == [PanelSegmentsFault.BAD_OUTLINE_SHAPE]
        assert findings[0].panel_nums == (2,)

    def test_a_panel_that_is_not_the_box_round_its_outline(self) -> None:
        info = _outlined([L_SHAPE, IN_THE_CORNER])
        info["panels"][1] = [0, 50, 40, 49]
        info["overall_bounds"] = list(get_min_max_panel_values(info))

        findings = _findings(info)

        assert [f.fault for f in findings] == [PanelSegmentsFault.OUTLINE_BOX_MISMATCH]
        assert findings[0].panel_nums == (2,)
        assert findings[0].detail == "the panel is [0, 50, 40, 49] and the box is [0, 50, 40, 50]"

    def test_outlines_out_of_step_with_their_panels(self) -> None:
        """What a re-sort that moved the panels and left the outlines would leave behind."""
        info = _outlined([L_SHAPE, IN_THE_CORNER])
        info["outlines"].reverse()

        assert _faults(info) == [
            PanelSegmentsFault.OUTLINE_BOX_MISMATCH,
            PanelSegmentsFault.OUTLINE_BOX_MISMATCH,
        ]

    @pytest.mark.parametrize(
        "outline",
        [
            pytest.param([[0, 50], [1000, 50], [1000, 99], [0, 99]], id="off the right"),
            pytest.param([[0, 50], [39, 50], [39, 1500], [0, 1500]], id="off the bottom"),
            pytest.param([[-1, 50], [39, 50], [39, 99], [-1, 99]], id="off the left"),
            pytest.param([[0, -1], [39, -1], [39, 99], [0, 99]], id="off the top"),
        ],
    )
    def test_an_outline_outside_the_page(self, outline: list[list[int]]) -> None:
        info = {"outlines": [outline], **_segments([[0, 0, 10, 10]], overall=[0, 0, 9, 9])}
        info["panels"] = [get_outline_box(outline)]

        faults = _faults(info)

        assert PanelSegmentsFault.OUTLINE_OUTSIDE_PAGE in faults
        assert PanelSegmentsFault.OUTLINE_BOX_MISMATCH not in faults

    def test_an_outline_on_the_pages_last_pixels_is_inside_it(self) -> None:
        whole_page = [[0, 0], [999, 0], [999, 1499], [0, 1499]]

        assert _findings(_outlined([whole_page])) == []

    def test_a_point_a_million_pixels_out_is_reported_and_not_drawn(self) -> None:
        far_out = [[0, 50], [10**9, 50], [10**9, 10**9]]
        info = _outlined([L_SHAPE, far_out], overall=[0, 0, 99, 99])

        # No page size, so nothing says it is outside one, and still nothing is drawn.
        info["size"] = "unknown"
        faults = _faults(info)

        assert PanelSegmentsFault.PANEL_OVERLAP not in faults

    def test_the_order_override_is_checked_against_the_outlines_boxes(self) -> None:
        info = _outlined([L_SHAPE, IN_THE_CORNER])

        assert _faults(info, panel_order_override=[2, 1]) == [
            PanelSegmentsFault.NOT_IN_READING_ORDER
        ]

    def test_a_malformed_panel_does_not_stop_its_outline_being_checked(self) -> None:
        info = _outlined([L_SHAPE, IN_THE_CORNER])
        info["panels"][1] = "not a panel"
        info["outlines"][1] = [[0, 50], [39, 50]]

        assert _faults(info) == [
            PanelSegmentsFault.BAD_PANEL_SHAPE,
            PanelSegmentsFault.BAD_OUTLINE_SHAPE,
        ]


class TestGetPanelSegmentsFindingMsg:
    @pytest.mark.parametrize("fault", list(PanelSegmentsFault))
    def test_every_fault_formats(self, fault: PanelSegmentsFault) -> None:
        msg = get_panel_segments_finding_msg(PanelSegmentsFinding(fault, (3, 4), "DETAIL"))
        assert msg
        assert "{" not in msg
        if fault != PanelSegmentsFault.NO_PANELS:
            assert "DETAIL" in msg

    def test_overlap_names_both_panels(self) -> None:
        finding = PanelSegmentsFinding(PanelSegmentsFault.PANEL_OVERLAP, (2, 3), "23.4%")
        assert get_panel_segments_finding_msg(finding) == (
            "Panels 2 and 3 overlap by 23.4% of the smaller panel."
        )

    def test_a_bad_outline_names_its_panel_and_what_was_found(self) -> None:
        finding = PanelSegmentsFinding(PanelSegmentsFault.BAD_OUTLINE_SHAPE, (2,), "[[0, 0]]")
        assert get_panel_segments_finding_msg(finding) == (
            "The outline of panel 2 must be 3 or more [x, y] points, not [[0, 0]]."
        )
