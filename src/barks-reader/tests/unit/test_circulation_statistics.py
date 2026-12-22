"""The circulation charts' table of figures, and the series and lists made from it."""

from __future__ import annotations

from itertools import pairwise

import pytest
from barks_fantagraphics.fanta_comics_info import ALL_FANTA_COMIC_BOOK_INFO
from barks_reader.core.circulation_statistics import (
    BARRIER,
    CIRCULATION_CHART_FILES,
    CIRCULATION_CHARTS,
    CIRCULATION_ITEMS,
    CIRCULATION_SPANS,
    DONALD_DUCK_PRINTED,
    PAGE_CIRCULATION_CHART_FILES,
    PRICE_RISE,
    PRINTED,
    SHERMAN,
    SOLD,
    SOURCES,
    STATEMENTS,
    UNCLE_SCROOGE_PRINTED,
    UNCLE_SCROOGE_SOLD,
    WDCS_PRINTED,
    WDCS_SOLD,
    Figure,
    Line,
    circulation_series,
    series_of,
)
from barks_reader.core.speech_statistics import PAGE_SPEECH_CHART_FILES, SPEECH_CHART_FILES
from barks_reader.core.statistics_series import (
    CHART_FILES,
    PAGE_CHART_FILES,
    Part,
    Series,
    dump_series,
    load_series,
)

LINES = (WDCS_PRINTED, WDCS_SOLD, DONALD_DUCK_PRINTED, UNCLE_SCROOGE_SOLD, UNCLE_SCROOGE_PRINTED)
FIRST_STATEMENT = 1960  # the first year a statement gave a circulation figure
A_LINE = pytest.mark.parametrize("line", LINES, ids=lambda line: line.name)


class TestAFigure:
    def test_an_issue_is_labelled_by_its_month_and_stands_at_it(self) -> None:
        figure = Figure(1953, 9, 3_038_000, SHERMAN)

        assert figure.label == "1953-09"
        assert figure.when == pytest.approx(1953 + 8 / 12)

    def test_a_january_issue_stands_at_the_years_start(self) -> None:
        assert Figure(1945, 1, 1, BARRIER).when == 1945  # noqa: PLR2004

    def test_a_years_figure_is_labelled_by_the_year_and_stands_at_its_middle(self) -> None:
        figure = Figure(1960, None, 1_004_901, STATEMENTS)

        assert figure.label == "1960"
        assert figure.when == 1960.5  # noqa: PLR2004

    def test_a_figure_is_a_count_unless_it_says_otherwise(self) -> None:
        figure = Figure(1960, 10, 1_375_000, BARRIER)

        assert (figure.about, figure.over) == (False, False)


class TestTheTable:
    @A_LINE
    def test_every_figure_has_a_source_and_a_count(self, line: Line) -> None:
        assert line.kind in (PRINTED, SOLD)
        for figure in line.figures:
            assert figure.source in SOURCES, figure
            assert figure.copies > 0, figure
            assert figure.month is None or 1 <= figure.month <= 12, figure  # noqa: PLR2004

    @A_LINE
    def test_a_lines_figures_are_in_the_order_of_their_dates(self, line: Line) -> None:
        whens = [figure.when for figure in line.figures]

        assert all(here < there for here, there in pairwise(whens))

    def test_no_two_lines_share_a_name(self) -> None:
        assert len({line.name for line in LINES}) == len(LINES)

    @pytest.mark.parametrize("line", [WDCS_SOLD, UNCLE_SCROOGE_SOLD], ids=lambda line: line.name)
    def test_copies_sold_are_a_years_from_the_statements_of_1960_on(self, line: Line) -> None:
        # The statements carried no circulation figure before 1960.
        assert line.kind == SOLD
        for figure in line.figures:
            assert (figure.month, figure.source) == (None, STATEMENTS), figure
            assert figure.year >= FIRST_STATEMENT, figure
            assert not figure.about, figure

    def test_copies_printed_before_the_statements_are_single_issues_or_round_figures(self) -> None:
        for line in (WDCS_PRINTED, DONALD_DUCK_PRINTED):
            assert line.kind == PRINTED
            for figure in line.figures:
                assert figure.source in (BARRIER, SHERMAN), figure
                # A figure of no one issue is a round one, and drawn as a ring.
                assert figure.month is not None or figure.about, figure

    def test_the_peak_is_september_1953(self) -> None:
        peak = max(WDCS_PRINTED.figures, key=lambda figure: figure.copies)

        assert (peak.year, peak.month, peak.copies) == (1953, 9, 3_038_000)
        assert not peak.about

    def test_there_is_no_figure_for_the_six_years_after_the_peak(self) -> None:
        years = {figure.year for line in LINES for figure in line.figures}

        assert not years & set(range(1954, 1960))

    def test_uncle_scrooge_in_1961_is_the_statements_figure(self) -> None:
        # Barrier prints 835,928: the wiki's table follows the statement.
        in_1961 = next(figure for figure in UNCLE_SCROOGE_SOLD.figures if figure.year == 1961)  # noqa: PLR2004

        assert in_1961.copies == 853_928  # noqa: PLR2004

    def test_a_year_no_statement_gave_a_figure_for_has_none(self) -> None:
        assert 1962 not in {figure.year for figure in UNCLE_SCROOGE_SOLD.figures}  # noqa: PLR2004
        assert not {1961, 1962} & {figure.year for figure in WDCS_SOLD.figures}

    def test_more_copies_were_printed_of_uncle_scrooge_than_sold(self) -> None:
        sold = {figure.year: figure.copies for figure in UNCLE_SCROOGE_SOLD.figures}

        assert UNCLE_SCROOGE_PRINTED.kind == PRINTED
        for figure in UNCLE_SCROOGE_PRINTED.figures:
            assert figure.copies > sold[figure.year], figure

    def test_the_one_shots_are_dated_as_the_readers_own_four_color_issues(self) -> None:
        # Nos. 9, 29, 62, 108 and 147 of Four Color: Pirate Gold to Volcano Valley.
        issued = {
            info.comic_book_info.issue_number: (
                info.comic_book_info.issue_year,
                info.comic_book_info.issue_month,
            )
            for info in ALL_FANTA_COMIC_BOOK_INFO.values()
            if info.comic_book_info.get_issue_name() == "Four Color"
        }
        dated = [(figure.year, figure.month) for figure in DONALD_DUCK_PRINTED.figures]

        assert dated[:5] == [issued[number] for number in (9, 29, 62, 108, 147)]
        assert dated[5] == (1951, None)

    def test_the_one_shots_before_1947_are_about_a_million_each(self) -> None:
        *early, first_of_1947, in_1951 = DONALD_DUCK_PRINTED.figures

        assert [(figure.copies, figure.about) for figure in early] == [(1_000_000, True)] * 4
        assert (first_of_1947.copies, first_of_1947.about, first_of_1947.over) == (
            1_200_000,
            False,
            True,
        )
        assert (in_1951.about, in_1951.over) == (True, True)


class TestTheCharts:
    def test_each_chart_has_its_lines_its_years_and_its_files(self) -> None:
        assert (
            CIRCULATION_CHARTS.keys() == CIRCULATION_SPANS.keys() == CIRCULATION_CHART_FILES.keys()
        )
        assert PAGE_CIRCULATION_CHART_FILES == {
            "copies_an_issue": "copies_an_issue-page.png",
            "copies_after_the_price_rise": "copies_after_the_price_rise-page.png",
        }

    def test_the_list_has_a_row_for_each_chart_in_order(self) -> None:
        assert [filename for _label, filename in CIRCULATION_ITEMS] == list(
            CIRCULATION_CHART_FILES.values()
        )
        assert [label for label, _filename in CIRCULATION_ITEMS] == [
            "Copies an Issue",
            "After the Price Rise",
        ]

    def test_no_circulation_chart_shares_a_name_or_a_file_with_another_chart(self) -> None:
        # All are in one sidecar, by name, and in one folder.
        assert not CIRCULATION_CHART_FILES.keys() & (CHART_FILES.keys() | SPEECH_CHART_FILES.keys())
        every = [
            *CHART_FILES.values(),
            *PAGE_CHART_FILES.values(),
            *SPEECH_CHART_FILES.values(),
            *PAGE_SPEECH_CHART_FILES.values(),
            *CIRCULATION_CHART_FILES.values(),
            *PAGE_CIRCULATION_CHART_FILES.values(),
        ]
        assert len(every) == len(set(every))

    @pytest.mark.parametrize("name", list(CIRCULATION_CHARTS))
    def test_every_figure_of_a_chart_is_in_the_years_it_shows(self, name: str) -> None:
        first, last = CIRCULATION_SPANS[name]

        for line in CIRCULATION_CHARTS[name]:
            assert all(first <= figure.year <= last for figure in line.figures), line.name
        assert first <= PRICE_RISE[0] <= last

    def test_a_chart_never_has_two_measures_in_one_line(self) -> None:
        for lines in CIRCULATION_CHARTS.values():
            assert len({line.name for line in lines}) == len(lines)

    def test_the_second_chart_starts_with_the_first_statements(self) -> None:
        assert CIRCULATION_SPANS["copies_after_the_price_rise"][0] == FIRST_STATEMENT
        assert PRICE_RISE == (1960, 12)


class TestTheSeries:
    def test_a_chart_of_years_alone(self) -> None:
        assert series_of("copies_after_the_price_rise") == Series(
            "copies_after_the_price_rise",
            ("1960", "1961", "1963", "1964", "1965", "1966"),
            (1_040_543, 853_928, 446_000, 502_759, 550_762, 491_530),
            (
                Part(WDCS_SOLD.name, (1_004_901, None, 446_000, 456_425, 410_209, 346_250)),
                Part(
                    UNCLE_SCROOGE_SOLD.name,
                    (1_040_543, 853_928, 299_155, 336_380, 330_925, 297_516),
                ),
                Part(UNCLE_SCROOGE_PRINTED.name, (None, None, 428_900, 502_759, 550_762, 491_530)),
            ),
        )

    def test_the_labels_are_in_the_order_of_their_dates(self) -> None:
        series = series_of("copies_an_issue")

        # An issue of May is before the figure of its year, which stands at midyear.
        assert series.labels[:9] == (
            "1942-09",
            "1942-10",
            "1943-09",
            "1944-12",
            "1945-01",
            "1946-04",
            "1947-05",
            "1947",
            "1950-08",
        )
        assert series.labels[-1] == "1966"
        assert len(series.labels) == len(set(series.labels))

    def test_a_part_is_one_line_with_nothing_where_it_has_no_figure(self) -> None:
        series = series_of("copies_an_issue")
        by_name = {
            part.name: dict(zip(series.labels, part.values, strict=True)) for part in series.parts
        }

        assert list(by_name) == [WDCS_PRINTED.name, WDCS_SOLD.name, DONALD_DUCK_PRINTED.name]
        assert by_name[WDCS_PRINTED.name]["1953-09"] == 3_038_000  # noqa: PLR2004
        assert by_name[WDCS_SOLD.name]["1953-09"] is None
        assert by_name[DONALD_DUCK_PRINTED.name]["1947-05"] == 1_200_000  # noqa: PLR2004
        for line in CIRCULATION_CHARTS["copies_an_issue"]:
            assert sum(value is not None for value in by_name[line.name].values()) == len(
                line.figures
            )

    def test_a_series_own_values_are_the_most_copies_at_each_label(self) -> None:
        series = series_of("copies_an_issue")

        assert max(series.values) == 3_038_000  # noqa: PLR2004
        assert series.values[series.labels.index("1960")] == 1_004_901  # noqa: PLR2004

    def test_every_chart_has_a_series_in_the_lists_order(self) -> None:
        assert [series.name for series in circulation_series()] == list(CIRCULATION_CHART_FILES)

    def test_the_series_go_through_the_sidecar_unchanged(self) -> None:
        series = circulation_series()

        assert load_series(dump_series(series)) == series
