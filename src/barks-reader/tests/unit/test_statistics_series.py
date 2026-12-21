"""The numbers behind the Appendix Statistics charts.

Three charts went wrong in one afternoon (2026-10-20) and each test here is one of
the ways they did: a year with no bar because the filter was ``is_barks_title``, a
"year -1" bar from the ledger's sentinel, and an axis squashed by it. The counts
pinned here are the corpus's as of that date, the way ``test_corpus_stats`` pins its
683 stories; a data change that moves them is meant to be seen.
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

import barks_reader.core.statistics_series
import pytest
from barks_fantagraphics.barks_payments import BARKS_PAYMENTS
from barks_fantagraphics.barks_tags import (
    BARKS_PLACE_PARENTS,
    BARKS_TAGGED_TITLES,
    get_place_ancestors,
    get_story_places,
)
from barks_fantagraphics.barks_tags_enums import Tags
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO, COVERS_SET
from barks_fantagraphics.fanta_comics_info import (
    ALL_FANTA_COMIC_BOOK_INFO,
    SERIES_COVERS,
    SERIES_EXTRAS,
)
from barks_reader.core.corpus_stats import (
    _adjusted_payment_total,
    _story_page_counts,
    get_paid_records,
    get_stories,
)
from barks_reader.core.statistics_series import (
    CHART_FILES,
    CHART_ITEMS,
    MOST_FREQUENT_FILE,
    MOST_FREQUENT_ITEM,
    PAGE_CHART_FILES,
    TOP_N,
    WORDCLOUD_GLOB,
    Series,
    all_series,
    dump_series,
    load_series,
    page_chart_file,
    pages_per_year,
    payment_rate,
    payments_per_year,
    stories_per_series,
    stories_per_year,
    stories_submitted_in,
    top_characters,
    top_locations,
    wordcloud_items,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

FIRST_YEAR = 1942
LAST_YEAR = 1973  # The last script Barks submitted (1973); 1982's entries are collections.
_NUM_STORIES = 683
_NUM_PAGES = 6591
_WORDCLOUD_ERAS = ((1943, 1946), (1947, 1950), (1951, 1955), (1956, 1959))


def _is_descending(series: Series) -> bool:
    return list(series.values) == sorted(series.values, reverse=True)


class TestPerYearCharts:
    """Every year on the axis is a real year of Barks's working life."""

    @pytest.mark.parametrize(
        "series", [stories_per_year(), pages_per_year(), payments_per_year(), payment_rate()]
    )
    def test_years_are_real(self, series: Series) -> None:
        # The ledger's -1 sentinel once put a "year -1" bar on the pages chart.
        assert all(FIRST_YEAR <= int(year) <= LAST_YEAR for year in series.labels)
        assert list(series.labels) == sorted(series.labels)

    @pytest.mark.parametrize("series", [stories_per_year(), pages_per_year()])
    def test_barks_submitted_something_every_year(self, series: Series) -> None:
        # The stories chart once had no 1953: the filter was is_barks_title.
        assert series.labels == tuple(range(FIRST_YEAR, LAST_YEAR + 1))
        assert all(value > 0 for value in series.values)


class TestStoriesPerYear:
    def test_counts_every_story(self) -> None:
        assert stories_per_year().total == len(get_stories()) == _NUM_STORIES

    def test_1953_is_a_full_year(self) -> None:
        series = stories_per_year()
        assert series.values[series.labels.index(1953)] == 30  # noqa: PLR2004

    def test_not_only_the_stories_barks_titled(self) -> None:
        self_titled = sum(1 for info in get_stories() if info.is_barks_title)
        assert stories_per_year().total > self_titled

    def test_covers_are_not_stories(self) -> None:
        assert not {info.title for info in get_stories()} & COVERS_SET
        assert stories_per_year().total < len(BARKS_TITLE_INFO) - len(COVERS_SET)


class TestPagesPerYear:
    def test_sums_to_the_by_the_numbers_page_total(self) -> None:
        assert pages_per_year().total == sum(_story_page_counts(get_stories()).values())
        assert pages_per_year().total == _NUM_PAGES

    def test_covers_pages_are_not_counted(self) -> None:
        every_record = sum(p.num_pages for p in BARKS_PAYMENTS.values())
        assert pages_per_year().total < every_record

    def test_pages_are_counted_in_the_year_the_story_was_submitted(self) -> None:
        # The ledger's accepted date put seven stories' pages in the year after, or
        # before, the one Stories per Year counts them in.
        submitted: dict[int, int] = {}
        accepted: dict[int, int] = {}
        for info in get_stories():
            record = BARKS_PAYMENTS[info.title]
            submitted[info.submitted_year] = (
                submitted.get(info.submitted_year, 0) + record.num_pages
            )
            accepted[record.accepted_year] = (
                accepted.get(record.accepted_year, 0) + record.num_pages
            )
        assert submitted != accepted, "no story was accepted in another year: this tests nothing"

        series = pages_per_year()

        assert dict(zip(series.labels, series.values, strict=True)) == submitted

    def test_the_years_are_those_of_stories_per_year(self) -> None:
        assert pages_per_year().labels == stories_per_year().labels

    def test_the_two_busiest_years(self) -> None:
        # By the accepted date these were 355 and 360: "Island in the Sky" (18 pages,
        # submitted in 1959) was in 1960, and two ten-pagers of January 1960 in 1959.
        series = pages_per_year()
        by_year = dict(zip(series.labels, series.values, strict=True))
        assert (by_year[1959], by_year[1960]) == (353, 362)
        assert max(series.values) == by_year[1960]


class TestPaymentCharts:
    def test_payments_sum_to_the_by_the_numbers_total(self) -> None:
        adjusted = _adjusted_payment_total(get_paid_records())
        assert payments_per_year().total == pytest.approx(adjusted, abs=0.5)

    def test_payments_only_from_records_with_an_amount(self) -> None:
        years = {record.accepted_year for record in get_paid_records()}
        assert set(payments_per_year().labels) == years

    def test_rate_is_payment_over_pages_each_year(self) -> None:
        paid, rate = payments_per_year(), payment_rate()
        assert rate.labels == paid.labels
        pages_by_year: dict[int, int] = {}
        for record in get_paid_records():
            pages_by_year[record.accepted_year] = (
                pages_by_year.get(record.accepted_year, 0) + record.num_pages
            )
        for year, amount, per_page in zip(paid.labels, paid.values, rate.values, strict=True):
            assert per_page == pytest.approx(amount / pages_by_year[int(year)], abs=0.01)

    def test_money_is_rounded_to_cents(self) -> None:
        for series in (payments_per_year(), payment_rate()):
            assert all(round(value, 2) == value for value in series.values)


class TestRankedCharts:
    def test_series_counts_every_fantagraphics_title_but_the_extras(self) -> None:
        series = stories_per_series()
        names = [info.series_name for info in ALL_FANTA_COMIC_BOOK_INFO.values()]
        extras = names.count(SERIES_EXTRAS)
        assert extras > 0
        assert series.total == len(ALL_FANTA_COMIC_BOOK_INFO) - extras
        assert "Unknown" not in series.labels
        assert set(series.labels) == set(names) - {SERIES_EXTRAS}
        assert _is_descending(series)

    def test_covers_are_a_series_of_titles(self) -> None:
        # The chart counts titles, not stories: the covers keep their bar.
        series = stories_per_series()
        names = [info.series_name for info in ALL_FANTA_COMIC_BOOK_INFO.values()]
        assert series.values[series.labels.index(SERIES_COVERS)] == names.count(SERIES_COVERS) > 0

    # Called in the test, not at collection, so mutmut sees the test run them.
    @pytest.mark.parametrize(
        ("make_series", "bars"), [(top_characters, TOP_N), (top_locations, TOP_N - 1)]
    )
    def test_top_n_descending(self, make_series: Callable[[], Series], bars: int) -> None:
        # Ten characters; nine places, the tenth being one of four with four stories.
        series = make_series()
        assert len(series.labels) == bars
        assert _is_descending(series)
        assert len(set(series.labels)) == bars
        assert max(series.values) <= _NUM_STORIES

    @pytest.mark.parametrize("make_series", [top_characters, top_locations])
    def test_no_tie_is_cut_in_two(self, make_series: Callable[..., Series]) -> None:
        shown = make_series()
        every = make_series(top_n=_NUM_STORIES)
        left_out = every.values[len(shown.values) :]
        assert left_out
        assert shown.values[-1] > left_out[0]

    def test_a_part_tag_is_not_a_character(self) -> None:
        # "Gyro not in GG series" holds part of Gyro's stories; it is not a third
        # character between him and Daisy.
        for tag in (Tags.GYRO_IN_GG, Tags.GYRO_NOT_IN_GG, Tags.SCROOGE_NOT_IN_US):
            assert tag.value not in top_characters().labels

    def test_no_location_ranked_is_within_another(self) -> None:
        # The USA holds the American West, which holds the Grand Canyon: ranked
        # together, one story filled a bar for each.
        every = top_locations(top_n=len(BARKS_PLACE_PARENTS))
        for inner in (Tags.GRAND_CANYON, Tags.AMERICAN_SOUTHWEST, Tags.AMERICAN_WEST):
            assert inner.value not in every.labels
        ranked = {Tags(label) for label in every.labels}
        for place in ranked:
            assert ranked.isdisjoint(get_place_ancestors(place))

    def test_a_location_counts_the_stories_of_the_places_within_it(self) -> None:
        every = top_locations(top_n=len(BARKS_PLACE_PARENTS))
        counts = dict(zip(every.labels, every.values, strict=True))
        # Worked out the other way: from each story's own places up to the outermost.
        expected: Counter[str] = Counter()
        for places in get_story_places().values():
            outermost = {
                [place, *(a for a in get_place_ancestors(place) if isinstance(a, Tags))][-1]
                for place in places
            }
            expected.update(place.value for place in outermost)
        assert counts == dict(expected)
        # No story is tagged the USA itself: its whole bar is from the places within it.
        assert counts[Tags.USA.value] > len(BARKS_TAGGED_TITLES[Tags.AMERICAN_WEST])

    def test_equal_counts_rank_by_name(self) -> None:
        ranked = barks_reader.core.statistics_series._ranked(  # noqa: SLF001
            "ranked", {"b": 1, "c": 2, "a": 1}, 3
        )
        assert ranked == Series("ranked", ("c", "a", "b"), (2, 1, 1))


class TestTheCutOfARankedChart:
    """At most top_n bars, and a run of equal counts is shown whole or not at all."""

    @staticmethod
    def _ranked(counts: dict[str, int], top_n: int) -> Series:
        return barks_reader.core.statistics_series._ranked("ranked", counts, top_n)  # noqa: SLF001

    def test_a_cut_between_different_counts_keeps_top_n(self) -> None:
        ranked = self._ranked({"a": 5, "b": 4, "c": 3, "d": 2}, 2)
        assert ranked == Series("ranked", ("a", "b"), (5, 4))

    def test_a_tie_across_the_cut_is_left_out_whole(self) -> None:
        # Kept by name, "b" had a bar and "c", with as many, had none.
        ranked = self._ranked({"a": 5, "b": 3, "c": 3, "d": 1}, 2)
        assert ranked == Series("ranked", ("a",), (5,))

    def test_a_tie_that_ends_at_the_cut_is_kept(self) -> None:
        ranked = self._ranked({"a": 5, "b": 3, "c": 3, "d": 1}, 3)
        assert ranked == Series("ranked", ("a", "b", "c"), (5, 3, 3))

    def test_a_tie_wholly_above_the_cut_is_kept(self) -> None:
        ranked = self._ranked({"a": 5, "b": 5, "c": 3, "d": 1}, 3)
        assert ranked == Series("ranked", ("a", "b", "c"), (5, 5, 3))

    def test_fewer_than_top_n_are_all_kept(self) -> None:
        ranked = self._ranked({"a": 2, "b": 2}, 5)
        assert ranked == Series("ranked", ("a", "b"), (2, 2))

    def test_a_tie_for_first_wider_than_the_cut_is_kept_whole(self) -> None:
        # Nothing ranks above it, and a chart of no bars says less than one of three.
        ranked = self._ranked({"a": 4, "b": 4, "c": 4, "d": 1}, 2)
        assert ranked == Series("ranked", ("a", "b", "c"), (4, 4, 4))

    def test_no_counts_is_no_bars(self) -> None:
        assert self._ranked({}, 3) == Series("ranked", (), ())


class TestWordcloudEras:
    def test_the_eras_cover_the_golden_years_once_each(self) -> None:
        first, last = _WORDCLOUD_ERAS[0][0], _WORDCLOUD_ERAS[-1][1]
        in_eras = [stories_submitted_in(a, b) for a, b in _WORDCLOUD_ERAS]
        assert sum(map(len, in_eras)) == len(stories_submitted_in(first, last))
        titles = [info.title for era in in_eras for info in era]
        assert len(titles) == len(set(titles))

    def test_1951_55_holds_every_story_not_twenty(self) -> None:
        # The eras once came from is_barks_title and this one had 20 stories.
        assert len(stories_submitted_in(1951, 1955)) == 155  # noqa: PLR2004


class TestSidecar:
    def test_every_chart_has_a_series_and_a_file(self) -> None:
        assert [series.name for series in all_series()] == list(CHART_FILES)

    def test_is_indented_json(self) -> None:
        # The sidecar's bytes are fingerprinted in scripts/data-manifest.json: a change of
        # layout is a change of the data pack every machine holds.
        assert dump_series([Series("s", (1942,), (2,))]) == (
            '[\n  {\n    "name": "s",\n    "labels": [\n      1942\n    ],\n'
            '    "values": [\n      2\n    ]\n  }\n]'
        )

    def test_round_trips_through_json(self) -> None:
        series = all_series()
        assert load_series(dump_series(series)) == series

    def test_is_deterministic(self) -> None:
        assert dump_series(all_series()) == dump_series(all_series())

    def test_a_changed_value_is_a_different_series(self) -> None:
        series = stories_per_year()
        changed = Series(series.name, series.labels, (*series.values[:-1], 0))
        assert changed != series


class TestWordcloudItems:
    def test_discovers_and_sorts_wordclouds(self, tmp_path: Path) -> None:
        """Test that wordcloud files are discovered with correct labels."""
        (tmp_path / "tfidf_wordcloud_1943-46.png").touch()
        (tmp_path / "tfidf_wordcloud_1947-50.png").touch()
        (tmp_path / "tfidf_wordcloud_1951-54.png").touch()
        # Non-matching file should be ignored
        (tmp_path / "other_image.png").touch()

        result = wordcloud_items(tmp_path)

        assert result == [
            ("Word Cloud 1943-46", "tfidf_wordcloud_1943-46.png"),
            ("Word Cloud 1947-50", "tfidf_wordcloud_1947-50.png"),
            ("Word Cloud 1951-54", "tfidf_wordcloud_1951-54.png"),
        ]

    def test_empty_directory(self, tmp_path: Path) -> None:
        """Test that an empty directory returns no wordclouds."""
        assert wordcloud_items(tmp_path) == []

    def test_a_wordcloud_with_no_period_in_its_name_is_left_out(self, tmp_path: Path) -> None:
        """The glob matches an empty period, but there is nothing to label it with."""
        (tmp_path / "tfidf_wordcloud_.png").touch()
        (tmp_path / "tfidf_wordcloud_1943-46.png").touch()

        assert wordcloud_items(tmp_path) == [("Word Cloud 1943-46", "tfidf_wordcloud_1943-46.png")]

    def test_no_matching_files(self, tmp_path: Path) -> None:
        """Test that non-matching files are excluded."""
        (tmp_path / "stories_per_year.png").touch()
        (tmp_path / "most_frequent.png").touch()

        assert wordcloud_items(tmp_path) == []


class TestTheScreenAndTheGeneratorAgree:
    """The screen's menu and the generator's chart list are the same set of files."""

    def test_chart_files(self) -> None:
        assert [filename for _label, filename in CHART_ITEMS] == list(CHART_FILES.values())

    def test_every_chart_has_a_page_shaped_file_of_its_own(self) -> None:
        assert page_chart_file("stories_per_year.png") == "stories_per_year-page.png"
        assert PAGE_CHART_FILES.keys() == CHART_FILES.keys()
        assert PAGE_CHART_FILES["payment_rate"] == "payment_rate-page.png"
        every = [*CHART_FILES.values(), *PAGE_CHART_FILES.values()]
        assert len(set(every)) == 2 * len(CHART_FILES)

    def test_a_page_shaped_file_is_no_word_cloud(self, tmp_path: Path) -> None:
        for filename in PAGE_CHART_FILES.values():
            (tmp_path / filename).touch()
        assert wordcloud_items(tmp_path) == []

    def test_most_frequent_and_wordcloud_files(self, tmp_path: Path) -> None:
        # The generator once wrote word_statistics.png while the menu showed
        # most_frequent.png, and the table on screen fell a year behind the index.
        assert MOST_FREQUENT_ITEM[1] == MOST_FREQUENT_FILE
        (tmp_path / "tfidf_wordcloud_1943-46.png").touch()
        assert [p.name for p in tmp_path.glob(WORDCLOUD_GLOB)] == ["tfidf_wordcloud_1943-46.png"]
        assert wordcloud_items(tmp_path)
