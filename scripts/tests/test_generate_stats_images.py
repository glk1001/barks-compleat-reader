"""The statistics generator draws every chart and writes the sidecar it was drawn from."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

import generate_stats_images as gen
import numpy as np
import pytest
from barks_reader.core.statistics_series import (
    CHART_DATA_FILE,
    CHART_FILES,
    CHART_GROUND,
    MOST_FREQUENT_FILE,
    PAGE_CHART_FILES,
    ROLES,
    SCRIPT_AND_ART,
    Series,
    all_series,
    load_series,
    payment_rate,
    stories_per_year,
)
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Callable

_SPAN = (1942, 1973)


class TestMain:
    def test_writes_every_chart_and_the_sidecar(self, tmp_path: Path) -> None:
        gen.main(tmp_path, None)

        pngs = sorted(p.name for p in tmp_path.glob("*.png"))
        assert pngs == sorted([*CHART_FILES.values(), *PAGE_CHART_FILES.values()])
        for name in pngs:
            with Image.open(tmp_path / name) as image:
                assert image.size[0] > 1000  # noqa: PLR2004

    def test_each_chart_is_drawn_wide_and_in_the_shape_of_a_page(self, tmp_path: Path) -> None:
        gen.main(tmp_path, None)

        for name in CHART_FILES:
            with Image.open(tmp_path / CHART_FILES[name]) as wide:
                assert wide.size[0] > wide.size[1], name
            with Image.open(tmp_path / PAGE_CHART_FILES[name]) as page:
                # A comic page's shape, near enough to fill the spread's right-hand page.
                assert 1.4 < page.size[1] / page.size[0] < 1.6, name  # noqa: PLR2004
        assert load_series((tmp_path / CHART_DATA_FILE).read_text(encoding="utf-8")) == all_series()

    def test_every_chart_is_drawn_on_the_ground_the_screen_paints(self, tmp_path: Path) -> None:
        # The screen fills the window round a chart with CHART_GROUND: a chart drawn
        # on any other colour would show as a panel with bands beside it.
        gen.main(tmp_path, None)

        ground = tuple(round(channel * 255) for channel in CHART_GROUND[:3])
        for name in [*CHART_FILES.values(), *PAGE_CHART_FILES.values()]:
            with Image.open(tmp_path / name) as image:
                rgb = image.convert("RGB")
                width, height = rgb.size
                corners = [(0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)]
                assert [rgb.getpixel(corner) for corner in corners] == [ground] * 4, name

    def test_a_quoted_tilde_is_the_home_folder(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setenv("USERPROFILE", str(tmp_path))
        monkeypatch.chdir(tmp_path)

        gen.main(Path("~/Statistics"), None)

        assert (tmp_path / "Statistics" / CHART_DATA_FILE).is_file()
        assert not (tmp_path / "~").exists()

    def test_the_word_table_needs_the_index(self, tmp_path: Path) -> None:
        gen.gen_word_statistics(tmp_path, tmp_path / "no-such-indexes")
        assert not (tmp_path / MOST_FREQUENT_FILE).exists()

    def test_the_word_table_from_a_small_term_list(self, tmp_path: Path) -> None:
        indexes = tmp_path / "Indexes"
        indexes.mkdir()
        terms = [[f"word{i}", 100 - i] for i in range(12)]
        (indexes / "most-common-unstemmed-terms.json").write_text(
            json.dumps(terms), encoding="utf-8"
        )
        gen.gen_word_statistics(tmp_path, indexes)
        assert (tmp_path / MOST_FREQUENT_FILE).is_file()


class TestPlotters:
    def test_one_plotter_per_chart(self) -> None:
        assert gen.PLOTTERS.keys() == CHART_FILES.keys()

    def test_the_per_year_charts_share_the_years_of_every_series(self) -> None:
        # The pay series stop at 1971; the stories go on to 1973.
        assert gen.year_span(all_series()) == _SPAN
        assert gen.year_span([Series("s", (1950, 1944), (1, 2)), Series("t", ("a",), (3,))]) == (
            1944,
            1950,
        )

    def test_an_event_is_a_year_with_stories(self) -> None:
        years = stories_per_year().labels
        assert all(event.year in years for event in gen.EVENTS)
        assert gen.SCRIPT_YEARS[0] > max(event.year for event in gen.EVENTS)
        assert gen.SCRIPT_YEARS[1] == _SPAN[1]

    def test_a_chart_has_the_notes_of_every_chart_and_its_own(self) -> None:
        assert gen.events_for("payment_rate") == gen.EVENTS
        assert [(event.year, event.note) for event in gen.events_for("stories_per_year")] == [
            (1947, "Scrooge arrives"),
            (1950, "Ten-pagers paused"),
            (1966, "Barks retires"),
        ]
        assert [(event.year, event.note) for event in gen.events_for("pages_per_year")] == [
            (1946, "Paper shortage eases"),
            (1947, "Scrooge arrives"),
            (1966, "Barks retires"),
        ]

    def test_a_charts_own_note_is_on_a_year_it_has(self) -> None:
        # A note on a year its chart has no value for is not drawn at all.
        by_name = {series.name: series for series in all_series()}
        assert gen.CHART_EVENTS.keys() <= by_name.keys()
        for name, events in gen.CHART_EVENTS.items():
            assert name in gen.PLOTTERS
            for event in events:
                assert event.year in by_name[name].labels, (name, event)
                assert event.year < gen.SCRIPT_YEARS[0], (name, event)

    def test_a_series_with_one_lone_year_is_drawn(self, tmp_path: Path) -> None:
        # A run of one year has no line to draw: it is a dot.
        lone = Series("payment_rate", (1942, 1943, 1950), (10.0, 20.0, 15.0))
        gen.plot_payment_rate(lone, tmp_path, (1942, 1950), gen.WIDE)
        assert (tmp_path / CHART_FILES["payment_rate"]).is_file()

    def test_the_shapes_write_to_their_own_files(self) -> None:
        assert gen.SHAPES == (gen.WIDE, gen.PAGE)
        assert gen.WIDE.files is CHART_FILES
        assert gen.PAGE.files is PAGE_CHART_FILES
        assert gen.WIDE.width > gen.WIDE.height
        assert gen.PAGE.height > gen.PAGE.width
        assert (gen.WIDE.names_over_rows, gen.PAGE.names_over_rows) == (False, True)

    def test_the_plot_is_between_the_margins(self) -> None:
        assert gen.WIDE.plot_width == pytest.approx(0.90)
        assert gen.PAGE.plot_width == pytest.approx(0.855)


def _one_a_letter(text: str) -> float:
    """Measure a line as its letters, each a unit wide."""
    return float(len(text))


class TestWrapToWidth:
    @pytest.mark.parametrize(
        ("text", "width", "wrapped"),
        [
            ("", 5, ""),
            ("one", 5, "one"),
            ("one two", 7, "one two"),
            ("one two", 6, "one\ntwo"),
            ("one two three four", 9, "one two\nthree\nfour"),
            ("one two three four", 10, "one two\nthree four"),
            ("a mountain b", 4, "a\nmountain\nb"),
            ("one  two", 7, "one two"),
        ],
    )
    def test_lines_break_between_words(self, text: str, width: float, wrapped: str) -> None:
        assert gen.wrap_to_width(text, _one_a_letter, width) == wrapped

    def test_the_breaks_a_text_has_are_kept(self) -> None:
        wrapped = gen.wrap_to_width("1969 to 1973\nmostly these scripts", _one_a_letter, 12)
        assert wrapped == "1969 to 1973\nmostly these\nscripts"

    def test_a_line_that_fits_exactly_is_not_broken(self) -> None:
        assert gen.wrap_to_width("abc def", _one_a_letter, 7) == "abc def"
        assert gen.wrap_to_width("abc def", _one_a_letter, 6.99) == "abc\ndef"


class TestWrapEvenly:
    def test_a_line_that_fits_stays_one_line(self) -> None:
        assert gen.wrap_evenly("one two three", _one_a_letter, 20) == "one two three"

    def test_the_last_line_is_not_left_a_word(self) -> None:
        # Filled a line at a time this was "the titles of each series among" over "them".
        text = "the titles of each series among them"
        assert gen.wrap_to_width(text, _one_a_letter, 31) == (
            "the titles of each series among\nthem"
        )
        assert gen.wrap_evenly(text, _one_a_letter, 31) == "the titles of each\nseries among them"

    def test_it_takes_no_more_lines_than_filling_them_would(self) -> None:
        text = "aa bb cc dd ee ff gg hh"
        filled = gen.wrap_to_width(text, _one_a_letter, 11)
        even = gen.wrap_evenly(text, _one_a_letter, 11)
        assert even.count("\n") == filled.count("\n") == 1
        assert max(map(len, even.split("\n"))) <= 11  # noqa: PLR2004


class TestNoteMiddle:
    def test_a_note_with_room_is_over_its_year(self) -> None:
        assert gen.note_middle(1947, 2.0, 1941.5, 1968.2) == 1947  # noqa: PLR2004

    def test_a_note_is_moved_clear_of_the_shaded_years(self) -> None:
        assert gen.note_middle(1966, 3.0, 1941.5, 1968.2) == pytest.approx(1965.2)

    def test_a_note_is_moved_clear_of_the_plots_left_side(self) -> None:
        assert gen.note_middle(1943, 3.0, 1941.5, 1968.2) == pytest.approx(1944.5)

    def test_the_right_limit_wins(self) -> None:
        assert gen.note_middle(1950, 6.0, 1945.0, 1955.0) == pytest.approx(1949.0)


class TestConsecutiveRuns:
    def test_the_pay_rate_breaks_at_the_years_with_no_amount(self) -> None:
        # The line once ran from 1966 to 1969 through two years of no record.
        years = [int(year) for year in payment_rate().labels]
        runs = [[years[i] for i in run] for run in gen.consecutive_runs(years)]
        assert [(run[0], run[-1]) for run in runs] == [(1942, 1966), (1969, 1971)]

    @pytest.mark.parametrize(
        ("years", "runs"),
        [
            ([], []),
            ([1950], [[0]]),
            ([1950, 1951, 1952], [[0, 1, 2]]),
            ([1950, 1952], [[0], [1]]),
            ([1950, 1951, 1953, 1954, 1960], [[0, 1], [2, 3], [4]]),
        ],
    )
    def test_runs(self, years: list[int], runs: list[list[int]]) -> None:
        assert gen.consecutive_runs(years) == runs


class TestYearsInWords:
    @pytest.mark.parametrize(
        ("years", "words"),
        [
            ([], ""),
            ([1967], "1967"),
            ([1967, 1968], "1967 or 1968"),
            ([1967, 1968, 1972, 1973], "1967, 1968, 1972 or 1973"),
        ],
    )
    def test_year_list(self, years: list[int], words: str) -> None:
        assert gen.year_list(years) == words

    def test_years_without_a_value(self) -> None:
        series = Series("s", (1942, 1944), (1, 2))
        assert gen.years_without(series, (1942, 1945)) == [1943, 1945]
        assert gen.years_without(series, (1942, 1942)) == []

    def test_the_pay_charts_name_the_years_with_no_amount(self) -> None:
        assert gen._missing_amounts(payment_rate(), _SPAN) == (  # noqa: SLF001
            " No amount is recorded for 1967, 1968, 1972 or 1973."
        )
        assert gen._missing_amounts(stories_per_year(), _SPAN) == ""  # noqa: SLF001


class TestPeak:
    def test_the_first_of_equal_peaks(self) -> None:
        assert gen.peak_of(Series("s", (1942, 1943, 1944), (3, 7, 7))) == (1943, 7)

    def test_the_stories_peak(self) -> None:
        assert gen.peak_of(stories_per_year()) == (1959, 53)


class TestRoundEndedBar:
    def test_a_tall_bar_has_its_corners_at_the_radius(self) -> None:
        outline = gen.round_ended_bar(1.0, 3.0, 10.0, 0.5, 2.0)
        expected = [
            (1.0, 0.0),
            (1.0, 8.0),
            (1.0, 10.0),
            (1.5, 10.0),
            (2.5, 10.0),
            (3.0, 10.0),
            (3.0, 8.0),
            (3.0, 0.0),
            (1.0, 0.0),
        ]
        assert [tuple(point) for point in outline.tolist()] == expected
        assert len(outline) == len(gen._ROUND_ENDED_CODES)  # noqa: SLF001

    def test_a_bar_shorter_than_the_radius_stays_its_own_height(self) -> None:
        # Its corners shrink in proportion: it never dips below zero nor rises past its value.
        outline = gen.round_ended_bar(1.0, 3.0, 1.0, 0.5, 2.0)
        assert outline[:, 1].min() == 0.0
        assert outline[:, 1].max() == 1.0
        assert outline[1].tolist() == [1.0, 0.0]
        assert outline[3].tolist() == [1.25, 1.0]

    def test_a_bar_narrower_than_two_radii_is_a_round_top(self) -> None:
        outline = gen.round_ended_bar(0.0, 1.0, 10.0, 1.0, 2.0)
        assert outline[3].tolist() == outline[4].tolist() == [0.5, 10.0]
        assert outline[1].tolist() == [0.0, 9.0]

    def test_a_row_is_the_same_outline_turned(self) -> None:
        outline = gen.round_ended_bar(1.0, 3.0, 10.0, 0.5, 2.0)
        assert np.array_equal(outline[:, ::-1][:, 0], outline[:, 1])


class TestAxisFigures:
    @pytest.mark.parametrize(
        ("format_figure", "amount", "figure"),
        [
            (gen.COUNTS, 1200.0, "1,200"),
            (gen.DOLLARS, 450.0, "$450"),
            (gen.THOUSANDS_OF_DOLLARS, 160000.0, "$160K"),
            (gen.THOUSANDS_OF_DOLLARS, 0.0, "$0"),
        ],
    )
    def test_figures(
        self, format_figure: Callable[[float, int], str], amount: float, figure: str
    ) -> None:
        assert format_figure(amount, 0) == figure


class TestStackedSpans:
    def test_one_part_stands_on_the_ground(self) -> None:
        assert gen.stacked_spans([5], 0.2) == [(0, 5)]

    def test_parts_stand_one_on_another_with_ground_between(self) -> None:
        assert gen.stacked_spans([5, 3, 2], 0.2) == [(0, 5), (5.2, 8), (8.2, 10)]

    def test_the_top_is_the_total(self) -> None:
        assert gen.stacked_spans([5, 3, 2], 0.2)[-1][1] == 10  # noqa: PLR2004

    def test_a_part_of_nothing_has_no_height_and_takes_no_gap(self) -> None:
        spans = gen.stacked_spans([5, 0, 2], 0.2)
        assert spans == [(0, 5), (5, 5), (5.2, 7)]
        assert gen.stacked_spans([0, None, 2], 0.2) == [(0, 0), (0, 0), (0, 2)]

    def test_a_thin_part_keeps_all_its_height(self) -> None:
        # Under twice the gap: the gap would be half of it or more.
        assert gen.stacked_spans([5, 0.3], 0.2) == [(0, 5), (5, 5.3)]
        assert gen.stacked_spans([5, 0.4], 0.2) == [(0, 5), (5.2, 5.4)]


def _has_colour(path: Path, colour: str) -> bool:
    """Say whether an image has a fair patch of exactly this colour."""
    wanted = tuple(int(colour[i : i + 2], 16) for i in (1, 3, 5))
    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGB")).reshape(-1, 3)
    return int((pixels == wanted).all(axis=1).sum()) > 200  # noqa: PLR2004


class TestTheRolesColours:
    def test_each_role_has_a_colour_of_its_own(self) -> None:
        assert tuple(gen.ROLE_COLORS) == ROLES
        assert len(set(gen.ROLE_COLORS.values())) == len(ROLES)
        assert gen.ROLE_COLORS[SCRIPT_AND_ART] == gen.GOLD

    def test_a_per_year_chart_is_drawn_in_every_roles_colour(self, tmp_path: Path) -> None:
        gen.main(tmp_path, None)

        for files in (CHART_FILES, PAGE_CHART_FILES):
            for name in ("stories_per_year", "pages_per_year", "payments_per_year", "payment_rate"):
                for role in ROLES:
                    assert _has_colour(tmp_path / files[name], gen.ROLE_COLORS[role]), (name, role)
            # A ranked chart is of no role: it is all in the gold.
            assert _has_colour(tmp_path / files["top_characters"], gen.GOLD)
            assert not _has_colour(tmp_path / files["top_characters"], gen.BLUE)
            assert not _has_colour(tmp_path / files["top_characters"], gen.ACCENT)

    def test_a_series_with_no_parts_is_drawn_whole_in_the_gold(self, tmp_path: Path) -> None:
        whole = Series("stories_per_year", (1942, 1943, 1944), (3, 14, 13))
        gen.plot_stories_per_year(whole, tmp_path, (1942, 1944), gen.WIDE)
        drawn = tmp_path / CHART_FILES["stories_per_year"]
        assert _has_colour(drawn, gen.GOLD)
        assert not _has_colour(drawn, gen.BLUE)


class TestNoteBottoms:
    def test_notes_apart_stand_on_their_floors(self) -> None:
        bottoms = gen.note_bottoms([(1945, 1949), (1964, 1968)], [30, 12], [6, 6], 1)
        assert bottoms == [30, 12]

    def test_the_earlier_of_two_that_share_some_width_stands_over_the_later(self) -> None:
        bottoms = gen.note_bottoms([(1945, 1949), (1948, 1952)], [31, 33], [6, 6], 1)
        assert bottoms == [40, 33]

    def test_a_note_already_clear_of_the_one_under_it_is_left(self) -> None:
        bottoms = gen.note_bottoms([(1945, 1949), (1948, 1952)], [50, 33], [6, 6], 1)
        assert bottoms == [50, 33]

    def test_notes_that_only_touch_share_no_width(self) -> None:
        bottoms = gen.note_bottoms([(1945, 1949), (1949, 1953)], [31, 33], [6, 6], 1)
        assert bottoms == [31, 33]

    def test_three_in_a_row_make_stairs(self) -> None:
        sides = [(1944, 1948), (1947, 1951), (1950, 1954)]
        bottoms = gen.note_bottoms(sides, [10, 10, 10], [5, 6, 7], 2)
        # The first shares no width with the third, but stands over the second.
        assert bottoms == [27, 19, 10]

    def test_no_notes(self) -> None:
        assert gen.note_bottoms([], [], [], 1) == []
