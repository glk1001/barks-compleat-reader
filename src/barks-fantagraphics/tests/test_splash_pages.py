import pytest
from barks_fantagraphics.barks_tags_enums import Tags
from barks_fantagraphics.splash_pages import (
    PanelFractions,
    get_panel_fractions,
    get_splash_kind,
    get_splash_pages,
)

# Fractions of a page's panel area, gutters left out.
_EIGHTH = PanelFractions(0.12, 0.12)
_SIXTH = PanelFractions(0.16, 0.16)

_EIGHT_PANELS = [_EIGHTH] * 8
_SIX_PANELS = [_SIXTH] * 6


def _rectangle(fraction: float) -> PanelFractions:
    """Return a panel that fills its box."""
    return PanelFractions(area=fraction, box=fraction)


class TestGetPanelFractions:
    def test_each_panel_is_a_fraction_of_the_overall_bounds(self) -> None:
        # The bounds are inclusive: x 100 to 299 and y 200 to 599 are 200 by 400 pixels.
        segments = {
            "overall_bounds": [100, 200, 299, 599],
            "panels": [[100, 200, 200, 200], [100, 400, 100, 200]],
        }
        assert get_panel_fractions(segments) == [_rectangle(0.5), _rectangle(0.25)]

    def test_a_page_with_no_panels_has_no_fractions(self) -> None:
        assert get_panel_fractions({"overall_bounds": [0, 0, 0, 0], "panels": []}) == []

    def test_bounds_with_no_area_give_no_fractions(self) -> None:
        segments = {"overall_bounds": [300, 200, 100, 600], "panels": [[100, 200, 200, 200]]}
        assert get_panel_fractions(segments) == []

    def test_bounds_with_exactly_no_area_give_no_fractions(self) -> None:
        # x 100 to 99 is no pixels wide.
        segments = {"overall_bounds": [100, 200, 99, 600], "panels": [[100, 200, 1, 1]]}
        assert get_panel_fractions(segments) == []

    def test_one_pixel_bounds_still_give_fractions(self) -> None:
        segments = {"overall_bounds": [5, 5, 5, 5], "panels": [[5, 5, 1, 1]]}
        assert get_panel_fractions(segments) == [_rectangle(1.0)]


class TestGetSplashPages:
    def test_a_half_page_panel_among_eight_to_a_page_is_a_splash(self) -> None:
        pages = {"1": _EIGHT_PANELS, "2": [_rectangle(0.49), *[_EIGHTH] * 4], "3": _EIGHT_PANELS}
        assert get_splash_pages(pages) == ["2"]

    def test_a_two_thirds_page_panel_among_six_to_a_page_is_a_splash(self) -> None:
        pages = {"1": _SIX_PANELS, "2": [_rectangle(0.66), _SIXTH, _SIXTH], "3": _SIX_PANELS}
        assert get_splash_pages(pages) == ["2"]

    def test_a_half_page_panel_among_six_to_a_page_is_a_splash(self) -> None:
        pages = {
            "1": _SIX_PANELS,
            "2": [_rectangle(0.49), _SIXTH, _SIXTH, _SIXTH],
            "3": _SIX_PANELS,
        }
        assert get_splash_pages(pages) == ["2"]

    @pytest.mark.parametrize(
        ("largest", "is_splash"),
        [(0.42, False), (0.46, False), (0.469, False), (0.47, True), (1.0, True)],
    )
    def test_the_largest_panel_must_cover_half_the_page_less_the_gutters(
        self, largest: float, is_splash: bool
    ) -> None:
        # A page-1 title panel drawn short of half the page covers 0.40 to 0.46; a
        # half-page one 0.47 up.
        pages = {"1": _EIGHT_PANELS, "2": [_rectangle(largest), *[_EIGHTH] * 4], "3": _EIGHT_PANELS}
        assert get_splash_pages(pages) == (["2"] if is_splash else [])

    @pytest.mark.parametrize(
        ("area", "box", "is_splash"),
        [
            pytest.param(0.352, 0.493, True, id="an L, one corner given up"),
            pytest.param(0.370, 0.588, True, id="a corner given up, and slanted edges"),
            pytest.param(
                0.289, 0.494, True, id="two corners given up, and still the page's picture"
            ),
            pytest.param(0.285, 0.47, True, id="just on both lines"),
            pytest.param(0.284, 0.49, False, id="just under the outline's line"),
            pytest.param(0.278, 0.492, False, id="a zigzag strip, two corners given up"),
            pytest.param(0.242, 0.492, False, id="a slanted strip between panels"),
            pytest.param(0.419, 0.469, False, id="big, but not laid out as half the page"),
        ],
    )
    def test_a_panel_that_is_no_rectangle_must_cover_enough_of_the_page_itself(
        self, area: float, box: float, is_splash: bool
    ) -> None:
        pages = {"1": _EIGHT_PANELS, "2": [PanelFractions(area, box), *[_EIGHTH] * 5]}
        assert get_splash_pages(pages) == (["2"] if is_splash else [])

    def test_the_two_lines_are_not_met_by_two_panels_between_them(self) -> None:
        strip, rectangle = PanelFractions(0.25, 0.49), PanelFractions(0.40, 0.40)
        assert get_splash_pages({"1": [strip, rectangle]}) == []

    def test_every_splash_is_returned_in_page_order(self) -> None:
        splash = [_rectangle(0.5), *[_EIGHTH] * 4]
        pages = {"1": splash, "2": _EIGHT_PANELS, "3": _EIGHT_PANELS, "4": splash}
        assert get_splash_pages(pages) == ["1", "4"]

    def test_pages_with_no_panels_are_never_splashes(self) -> None:
        assert get_splash_pages({"1": [], "2": _EIGHT_PANELS}) == []
        assert get_splash_pages({"1": []}) == []


class TestGetSplashKind:
    @pytest.mark.parametrize(
        ("page", "panel", "kind"),
        [
            pytest.param("17", _rectangle(0.49), Tags.SPLASH_FULL, id="half a page"),
            pytest.param("15", _rectangle(0.66), Tags.SPLASH_FULL, id="two-thirds of a page"),
            pytest.param("9", PanelFractions(0.45, 0.5), Tags.SPLASH_FULL, id="on the line"),
            pytest.param("9", PanelFractions(0.449, 0.5), Tags.SPLASH_CUT, id="under the line"),
            pytest.param("15", PanelFractions(0.63, 0.748), Tags.SPLASH_CUT, id="big but cut"),
            pytest.param("6", PanelFractions(0.358, 0.654), Tags.SPLASH_CUT, id="corners cut"),
            pytest.param("1", _rectangle(1.0), Tags.SPLASH_FULL, id="a full-page title panel"),
            pytest.param("1", _rectangle(0.715), Tags.SPLASH_TITLE, id="a big title panel"),
            pytest.param("1", _rectangle(0.49), Tags.SPLASH_TITLE, id="a title panel"),
            pytest.param("1", PanelFractions(0.379, 0.494), Tags.SPLASH_TITLE, id="a cut title"),
            pytest.param("7", _EIGHTH, None, id="no splash"),
        ],
    )
    def test_the_kind_is_by_the_page_and_whether_the_panel_is_cut(
        self, page: str, panel: PanelFractions, kind: Tags | None
    ) -> None:
        assert get_splash_kind(page, [_EIGHTH, panel]) is kind

    def test_a_page_with_no_panels_has_no_kind(self) -> None:
        assert get_splash_kind("2", []) is None


class TestGetPanelFractionsWithOutlines:
    def test_an_outline_that_is_its_box_changes_nothing(self) -> None:
        boxes = {"overall_bounds": [0, 0, 99, 99], "panels": [[0, 0, 100, 50], [0, 50, 50, 50]]}
        outlined = {
            **boxes,
            "outlines": [
                [[0, 0], [99, 0], [99, 49], [0, 49]],
                [[0, 50], [49, 50], [49, 99], [0, 99]],
            ],
        }

        assert get_panel_fractions(outlined) == get_panel_fractions(boxes)

    def test_a_slanted_panel_is_measured_by_its_outline_not_its_box(self) -> None:
        """Two panels split corner to corner: each box is the whole page, each panel half."""
        segments = {
            "overall_bounds": [0, 0, 100, 100],
            "panels": [[0, 0, 101, 101], [0, 0, 101, 101]],
            "outlines": [[[0, 0], [100, 0], [0, 100]], [[100, 0], [100, 100], [0, 100]]],
        }

        upper, lower = get_panel_fractions(segments)

        assert upper == lower
        assert upper.box == 1.0
        # A little over half, as each has the pixels of the shared edge.
        assert 0.5 < upper.area < 0.51  # noqa: PLR2004

    def test_an_l_shaped_panel_does_not_count_the_panel_in_its_corner(self) -> None:
        segments = {
            "overall_bounds": [0, 0, 299, 299],
            "panels": [[0, 0, 300, 300], [0, 110, 190, 190]],
            "outlines": [
                [[0, 0], [299, 0], [299, 299], [200, 299], [200, 100], [0, 100]],
                [[0, 110], [189, 110], [189, 299], [0, 299]],
            ],
        }

        l_shaped, in_its_corner = get_panel_fractions(segments)

        assert l_shaped.box == 1.0
        assert l_shaped.area < 0.6  # noqa: PLR2004
        assert in_its_corner == _rectangle(190 * 190 / (300 * 300))

    def test_outlines_that_do_not_pair_off_with_the_panels_are_ignored(self) -> None:
        segments = {
            "overall_bounds": [0, 0, 99, 99],
            "panels": [[0, 0, 100, 50], [0, 50, 50, 50]],
            "outlines": [[[0, 0], [99, 0], [0, 49]]],
        }

        assert get_panel_fractions(segments) == [_rectangle(0.5), _rectangle(0.25)]
