"""Tests for the corpus-wide statistics aggregator.

These are characterization tests: the expected figures are pinned against the
real ``barks_fantagraphics`` data, so a change to the corpus fails here and has
to be acknowledged rather than sliding through unnoticed.

No Kivy, no ``barks_reader.ui`` - this module is core and must stay that way.
"""
# ruff: noqa: PLR2004

from __future__ import annotations

import os
from types import SimpleNamespace
from typing import TYPE_CHECKING, Literal
from unittest.mock import patch

import pytest
from barks_fantagraphics.barks_payments import BARKS_PAYMENTS
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.comic_book_info import COVERS_SET, ONE_PAGERS
from barks_fantagraphics.entity_types import EntityType
from barks_fantagraphics.search_ports import CorpusTextTotals
from barks_fantagraphics.testing.fake_search import InMemoryFullTextSearch
from barks_reader.core import corpus_stats as corpus_stats_module
from barks_reader.core.corpus_stats import (
    CorpusStats,
    StatSection,
    _adjusted_payment_total,
    _attribution_section,
    _length_section,
    _script_and_art_titles,
    compute_static_stats,
    compute_text_stats,
    get_paid_records,
    get_stories,
    with_stories_read,
)
from comic_utils.cpi_calculator import get_adjusted_usd, get_latest_year

if TYPE_CHECKING:
    from pathlib import Path

_NUM_STORIES = 683


def _stats_scope(fixture_name: str, config: pytest.Config) -> Literal["module", "function"]:  # noqa: ARG001
    """Once per module normally; once per test under mutmut.

    mutmut credits everything a fixture computes to the first test that asked
    for it, then runs only that test against each mutant in the computation
    (docs/mutation-testing.md, trap 4). A module-scoped `stats` hid every row
    assertion below from it: 190 false survivors. The suite is not slowed: the
    whole computation takes a few milliseconds.
    """
    return "function" if os.environ.get("MUTANT_UNDER_TEST") else "module"


@pytest.fixture(scope=_stats_scope)
def stats() -> CorpusStats:
    return compute_static_stats()


def _section(stats: CorpusStats, heading: str) -> StatSection:
    return next(s for s in stats.sections if s.heading == heading)


def _payment_value_starting(stats: CorpusStats, prefix: str) -> str:
    """Return the Payment row whose label starts with `prefix`.

    The rate rows are labelled with the current CPI year, so matching on a prefix
    keeps these tests from needing an edit every time that year rolls over.
    """
    return next(r.value for r in _section(stats, "Payment").rows if r.label.startswith(prefix))


def _value(stats: CorpusStats, heading: str, label: str) -> str:
    return next(r.value for r in _section(stats, heading).rows if r.label == label)


class TestStorySelection:
    """The story set excludes covers, prose articles and collection entries."""

    def test_story_count(self) -> None:
        assert len(get_stories()) == _NUM_STORIES

    def test_covers_are_excluded(self) -> None:
        story_titles = {info.title for info in get_stories()}
        assert not (story_titles & COVERS_SET)

    def test_one_pagers_are_included(self) -> None:
        story_titles = {info.title for info in get_stories()}
        assert set(ONE_PAGERS) <= story_titles


class TestOpening:
    def test_headline_gives_the_count_and_the_span(self, stats: CorpusStats) -> None:
        assert stats.opening.headline == "683 stories, 1942\u20131973"

    def test_standfirst_gives_the_pages_and_the_rate(self, stats: CorpusStats) -> None:
        assert stats.opening.standfirst.startswith("6,591 pages,")
        assert stats.opening.standfirst.endswith("a page.")

    def test_standfirst_rate_matches_the_payment_row(self, stats: CorpusStats) -> None:
        # The opening hands the reader a rate to judge the rest of the page by,
        # so it has to be the same rate the Payment section reports.
        per_page = _payment_value_starting(stats, "Per page")
        assert per_page in stats.opening.standfirst


class TestCorpusSection:
    @pytest.mark.parametrize(
        ("label", "expected"),
        [
            ("Stories", "683"),
            ("One-pagers", "161"),
            ("Covers", "264"),
            ("Fantagraphics Volumes", "31"),
            ("Submitted to Western", "1942–1973"),  # noqa: RUF001
        ],
    )
    def test_row(self, stats: CorpusStats, label: str, expected: str) -> None:
        assert _value(stats, "The corpus", label) == expected


class TestStoriesRead:
    """The one row that is the user's own: how many of the stories the history has finished."""

    def test_the_row_follows_the_stories_row(self, stats: CorpusStats) -> None:
        shown = with_stories_read(stats, frozenset({"Lost in the Andes!", "Vacation Time"}))

        labels = [row.label for row in _section(shown, "The corpus").rows]
        assert labels[:2] == ["Stories", "You have read"]
        assert _value(shown, "The corpus", "You have read") == "2 of 683"

    def test_with_nothing_read_the_row_is_still_there(self, stats: CorpusStats) -> None:
        # The page cannot scroll: its height must not depend on the history.
        assert _value(with_stories_read(stats, frozenset()), "The corpus", "You have read") == (
            "0 of 683"
        )

    def test_only_stories_count(self, stats: CorpusStats) -> None:
        cover = ENUM_TO_STR_TITLE[next(iter(COVERS_SET))]
        finished = frozenset({cover, "No Such Story", "Lost in the Andes!"})

        assert _value(with_stories_read(stats, finished), "The corpus", "You have read") == (
            "1 of 683"
        )

    def test_a_one_pager_is_a_story(self, stats: CorpusStats) -> None:
        one_pager = ENUM_TO_STR_TITLE[ONE_PAGERS[0]]

        assert _value(
            with_stories_read(stats, frozenset({one_pager})), "The corpus", "You have read"
        ).startswith("1 of")

    def test_nothing_else_changes(self, stats: CorpusStats) -> None:
        shown = with_stories_read(stats, frozenset({"Lost in the Andes!"}))

        assert shown.opening == stats.opening
        assert shown.sections[1:] == stats.sections[1:]
        assert [row for row in shown.sections[0].rows if row.label != "You have read"] == list(
            stats.sections[0].rows
        )
        assert len(stats.sections[0].rows) + 1 == len(shown.sections[0].rows)  # stats untouched


class TestAttributionSection:
    """Attribution comes from Barrier's bibliography, never from is_barks_title."""

    @pytest.mark.parametrize(
        ("label", "expected"),
        [
            ("Script and art", "563"),
            ("Art only", "79"),
            ("Script only", "30"),
            ("Art, script rewritten", "11"),
        ],
    )
    def test_row(self, stats: CorpusStats, label: str, expected: str) -> None:
        assert _value(stats, "Barks's hand", label) == expected

    def test_rows_account_for_every_story(self, stats: CorpusStats) -> None:
        total = sum(int(row.value.replace(",", "")) for row in _section(stats, "Barks's hand").rows)
        assert total == _NUM_STORIES

    def test_the_footnote_credits_the_bibliography(self, stats: CorpusStats) -> None:
        assert (
            _section(stats, "Barks's hand").footnote
            == "Attribution as stated in Michael Barrier's bibliography, with 5 roles corrected"
            " and 4 added for stories it does not list."
        )

    def test_a_story_barrier_does_not_list_has_the_role_added_for_it(self) -> None:
        # Two rejected stories wholly his, and one he left unfinished, finished twice.
        unlisted = [
            Titles.SILENT_NIGHT,
            Titles.MILKMAN_THE,
            Titles.PIED_PIPER_OF_DUCKBURG_THE,
            Titles.PIED_PIPER_OF_DUCKBURG,
        ]
        stories = [info for info in get_stories() if info.title in unlisted]
        assert len(stories) == len(unlisted)
        assert _script_and_art_titles(stories) == {Titles.SILENT_NIGHT, Titles.MILKMAN_THE}
        section = _attribution_section(stories)
        rows = {row.label: row.value for row in section.rows}
        assert (rows["Script and art"], rows["Script only"]) == ("2", "2")
        assert section.footnote == (
            "Attribution as stated in Michael Barrier's bibliography, with 0 roles corrected"
            " and 4 added for stories it does not list."
        )

    def test_a_correction_counts_over_barriers_mark(self) -> None:
        # Barrier left The Day the Farm Stood Still unmarked; Vic Lockman wrote it.
        stories = [
            info for info in get_stories() if info.title is Titles.DAY_THE_FARM_STOOD_STILL_THE
        ]
        assert _script_and_art_titles(stories) == frozenset()
        rows = {row.label: row.value for row in _attribution_section(stories).rows}
        assert (rows["Script and art"], rows["Art only"]) == ("0", "1")

    def test_a_bucket_no_story_falls_in_counts_zero(self) -> None:
        """Built from one story Barks wholly made, so three of the four buckets are empty."""
        stories = [info for info in get_stories() if info.title is Titles.VACATION_TIME]
        rows = {row.label: row.value for row in _attribution_section(stories).rows}
        assert rows == {
            "Script and art": "1",
            "Art only": "0",
            "Script only": "0",
            "Art, script rewritten": "0",
        }
        assert _attribution_section(stories).footnote == (
            "Attribution as stated in Michael Barrier's bibliography, with 0 roles corrected"
            " and 0 added for stories it does not list."
        )

    def test_is_barks_title_would_have_given_a_different_answer(self) -> None:
        # Guards the trap the module docstring warns about: is_barks_title means
        # "Barks titled it", not "Barks made it", and is nowhere near 558.
        assert sum(1 for info in get_stories() if info.is_barks_title) == 330


class TestLengthSection:
    @pytest.mark.parametrize(
        ("label", "expected"),
        [
            ("One page", "161"),
            ("Short (2–12 pages)", "384"),  # noqa: RUF001
            ("Long (13+ pages)", "138"),
            ("Story pages", "6,591"),
            ("Mean pages", "9.7"),
            ("Longest (script and art)", "Vacation Time, 33 pages"),
        ],
    )
    def test_row(self, stats: CorpusStats, label: str, expected: str) -> None:
        assert _value(stats, "Length", label) == expected

    def test_bands_partition_the_stories(self, stats: CorpusStats) -> None:
        bands = ("One page", "Short (2–12 pages)", "Long (13+ pages)")  # noqa: RUF001
        total = sum(int(_value(stats, "Length", label).replace(",", "")) for label in bands)
        assert total == _NUM_STORIES

    def test_no_footnote_while_the_ledger_covers_every_story(self, stats: CorpusStats) -> None:
        assert _section(stats, "Length").footnote is None

    def test_a_shortfall_in_the_ledger_is_footnoted(self) -> None:
        """Built directly: the real ledger has no shortfall, so the branch needs one made."""
        pages = {Titles.LOST_IN_THE_ANDES: 32, Titles.VACATION_TIME: 33}
        section = _length_section(
            pages, total_pages=65, num_stories=3, script_and_art=frozenset({Titles.VACATION_TIME})
        )
        assert section.footnote == (
            "Page figures cover 2 of 3 stories; the rest are absent from the payment ledger."
        )
        assert _length_section(pages, 65, 2, frozenset({Titles.VACATION_TIME})).footnote is None
        longest = next(r.value for r in section.rows if r.label == "Longest (script and art)")
        assert longest == "Vacation Time, 33 pages"


class TestLongestScriptAndArtStory:
    def test_it_excludes_a_longer_story_barks_only_drew(self, stats: CorpusStats) -> None:
        # "Donald Duck Finds Pirate Gold" is 64 pages - nearly twice the winner -
        # but Barks drew it to someone else's script, so it must not appear here.
        value = _value(stats, "Length", "Longest (script and art)")
        assert "Pirate Gold" not in value
        assert value == "Vacation Time, 33 pages"

    def test_the_winner_really_is_unqualified_in_the_bibliography(self) -> None:
        from barks_fantagraphics.barks_bibliography import TITLE_TO_BIB_ENTRY  # noqa: PLC0415
        from barks_fantagraphics.barks_titles import Titles  # noqa: PLC0415

        assert TITLE_TO_BIB_ENTRY[Titles.VACATION_TIME].effective_qualifier is None

    def test_no_longer_script_and_art_story_was_passed_over(self, stats: CorpusStats) -> None:
        from barks_fantagraphics.barks_bibliography import get_barks_role  # noqa: PLC0415
        from barks_fantagraphics.barks_payments import BARKS_PAYMENTS  # noqa: PLC0415
        from barks_reader.core.corpus_stats import get_stories  # noqa: PLC0415

        longest = max(
            BARKS_PAYMENTS[info.title].num_pages
            for info in get_stories()
            if info.title in BARKS_PAYMENTS and get_barks_role(info.title) is None
        )
        assert _value(stats, "Length", "Longest (script and art)").endswith(f"{longest} pages")

    def test_a_tie_for_the_longest_goes_to_the_title_first_alphabetically(self) -> None:
        """Listed later in the ledger, so only the tie-break can put it first."""
        pages = {Titles.VACATION_TIME: 33, Titles.LOST_IN_THE_ANDES: 33}
        section = _length_section(
            pages, total_pages=66, num_stories=2, script_and_art=frozenset(pages)
        )
        longest = next(r.value for r in section.rows if r.label == "Longest (script and art)")
        assert longest == "Lost in the Andes!, 33 pages"


class TestPaymentSection:
    """The ledger's -1 sentinel must never be summed as a real amount."""

    def test_sentinel_records_are_excluded(self) -> None:
        assert len(get_paid_records()) == 564
        assert len(get_paid_records()) < len(BARKS_PAYMENTS)

    def test_every_kept_record_has_a_real_amount_and_year(self) -> None:
        assert all(p.payment > 0 and p.accepted_year > 0 for p in get_paid_records())

    def test_a_dollar_is_a_real_amount(self) -> None:
        """Only the sentinels are left out: the smallest real payment is kept."""
        dollar = SimpleNamespace(payment=1, accepted_year=1950)
        ledger = {
            "a dollar": dollar,
            "no amount": SimpleNamespace(payment=-1, accepted_year=1950),
            "no date": SimpleNamespace(payment=5, accepted_year=-1),
        }
        with patch.object(corpus_stats_module, "BARKS_PAYMENTS", ledger):
            assert get_paid_records() == [dollar]

    def test_nominal_total_exceeds_a_blind_sum(self, stats: CorpusStats) -> None:
        # Blindly summing the column subtracts a dollar for each of the 383
        # sentinel rows, so the correct total is the larger of the two.
        blind = sum(p.payment for p in BARKS_PAYMENTS.values())
        correct = sum(p.payment for p in get_paid_records())
        assert correct > blind
        assert _value(stats, "Payment", "Total paid") == f"${correct:,.0f}"

    def test_inflation_adjustment_is_a_large_multiple(self) -> None:
        paid = get_paid_records()
        nominal = sum(p.payment for p in paid)
        assert _adjusted_payment_total(paid) > nominal * 10

    @pytest.mark.parametrize(
        ("label", "expected"),
        [
            ("Total paid", "$216,894"),
            ("Paid pages", "6,250"),
        ],
    )
    def test_row(self, stats: CorpusStats, label: str, expected: str) -> None:
        assert _value(stats, "Payment", label) == expected

    def test_per_year_averages_only_the_working_years(self, stats: CorpusStats) -> None:
        # Numerator and denominator have to cover the same span. Payments carry on
        # into 1971 (reprint and script work), and counting that money against
        # years that ended in 1966 would overstate the average.
        from barks_reader.core.corpus_stats import _RETIREMENT_YEAR  # noqa: PLC0415

        working = [p for p in get_paid_records() if p.accepted_year <= _RETIREMENT_YEAR]
        first_year = min(p.accepted_year for p in working)
        expected = _adjusted_payment_total(working) / (_RETIREMENT_YEAR - first_year + 1)

        assert _payment_value_starting(stats, "Per year") == f"${expected:,.0f}"

    def test_per_year_is_lower_than_averaging_the_whole_ledger(self, stats: CorpusStats) -> None:
        # The guard for the mistake above: if the later payments crept back into
        # the numerator the figure would rise, so pin the direction.
        from barks_reader.core.corpus_stats import _RETIREMENT_YEAR  # noqa: PLC0415

        paid = get_paid_records()
        first_year = min(p.accepted_year for p in paid)
        naive = _adjusted_payment_total(paid) / (_RETIREMENT_YEAR - first_year + 1)

        reported = float(_payment_value_starting(stats, "Per year").lstrip("$").replace(",", ""))
        assert reported < naive

    def test_the_rate_rows_are_labelled_with_the_tables_latest_year(
        self, stats: CorpusStats
    ) -> None:
        latest = get_latest_year()
        labels = [r.label for r in _section(stats, "Payment").rows]
        assert f"In {latest} dollars" in labels
        assert f"Per page ({latest} dollars)" in labels
        assert f"Per year ({latest} dollars)" in labels

    def test_footnote_states_the_averaged_years(self, stats: CorpusStats) -> None:
        footnote = _section(stats, "Payment").footnote
        assert footnote is not None
        assert "1942\u20131966" in footnote  # An en dash, as in the headline.

    def test_footnote_states_the_coverage(self, stats: CorpusStats) -> None:
        footnote = _section(stats, "Payment").footnote
        assert footnote is not None
        assert "564 of 947" in footnote


class TestAgainstTheShippedCpiTable:
    """The table the app ships covers every year the payment ledger asks it about.

    A payment accepted in a year the table lacks would crash the page.
    """

    def test_every_paid_year_is_in_the_shipped_table(self) -> None:
        for year in sorted({p.accepted_year for p in get_paid_records()}):
            assert get_adjusted_usd(1.0, year) > 1.0


class TestCastSection:
    @pytest.mark.parametrize(
        ("label", "expected"),
        [
            ("Named characters", "48"),
            ("Places", "89"),
            ("Themes", "79"),
            ("Things", "43"),
            ("Most-tagged character", "Gyro Gearloose, 87 stories"),
        ],
    )
    def test_row(self, stats: CorpusStats, label: str, expected: str) -> None:
        assert _value(stats, "The cast", label) == expected


class TestTextStats:
    """The dialogue section needs the optional index and degrades to None."""

    def test_the_rows_and_the_footnote_come_from_the_index(self, tmp_path: Path) -> None:
        """A table of literals deserves a table of assertions: every label and figure."""
        fake = InMemoryFullTextSearch(
            corpus_text_totals=CorpusTextTotals(
                num_text_entities=1234,
                num_words=56789,
                num_titles=600,
                num_pages=4321,
                num_panels=9876,
            ),
            cleaned_terms=["a", "b", "c"],
            entity_terms={EntityType.PERSON: ["Donald", "Scrooge"]},
        )
        with patch.object(corpus_stats_module, "ComicSearch", return_value=fake) as search:
            section = compute_text_stats(tmp_path)
        search.assert_called_once_with(tmp_path)
        assert section is not None
        assert section.heading == "The words"
        assert [(r.label, r.value) for r in section.rows] == [
            ("Balloons and captions", "1,234"),
            ("Words spoken", "56,789"),
            ("Distinct words", "3"),
            ("Panels with text", "9,876"),
            ("Pages with text", "4,321"),
            ("Person names", "2"),
        ]
        assert section.footnote == (
            "Balloons include captions and sound effects."
            f" Text figures cover 600 of {len(get_stories()):,} stories currently indexed."
        )

    def test_missing_directory(self, tmp_path: Path) -> None:
        assert compute_text_stats(tmp_path / "not-there") is None

    def test_empty_directory(self, tmp_path: Path) -> None:
        # A directory with no Whoosh index must not raise a Whoosh error out of
        # core - the page renders fine without this section.
        assert compute_text_stats(tmp_path) is None

    def test_directory_with_junk_in_it(self, tmp_path: Path) -> None:
        (tmp_path / "readme.txt").write_text("not an index")
        assert compute_text_stats(tmp_path) is None


class TestStructure:
    def test_five_always_available_sections(self, stats: CorpusStats) -> None:
        assert [s.heading for s in stats.sections] == [
            "The corpus",
            "Barks's hand",
            "Length",
            "Payment",
            "The cast",
        ]

    def test_shares_are_set_only_where_the_rows_partition_a_whole(self, stats: CorpusStats) -> None:
        # A bar is only readable against its siblings, so a share belongs on a
        # group whose rows are all slices of one total - and nowhere else.
        with_shares = {
            section.heading
            for section in stats.sections
            if any(row.share is not None for row in section.rows)
        }
        assert with_shares == {"Barks's hand", "Length"}

    def test_attribution_shares_cover_the_whole_corpus(self, stats: CorpusStats) -> None:
        rows = _section(stats, "Barks's hand").rows
        shares = [row.share for row in rows if row.share is not None]
        assert len(shares) == len(rows)
        assert sum(shares) == pytest.approx(1.0)

    def test_length_band_shares_cover_the_whole_corpus(self, stats: CorpusStats) -> None:
        banded = [row.share for row in _section(stats, "Length").rows if row.share is not None]
        assert len(banded) == 3
        assert sum(banded) == pytest.approx(1.0)

    def test_every_share_is_a_fraction(self, stats: CorpusStats) -> None:
        for section in stats.sections:
            for row in section.rows:
                if row.share is not None:
                    assert 0.0 <= row.share <= 1.0

    def test_named_values_are_marked_as_prose(self, stats: CorpusStats) -> None:
        # These two carry a story title and a character name; everything else on
        # the page is a figure that belongs in the right-hand column.
        prose = {
            (section.heading, row.label)
            for section in stats.sections
            for row in section.rows
            if row.prose
        }
        assert prose == {
            ("Length", "Longest (script and art)"),
            ("The cast", "Most-tagged character"),
        }

    def test_every_row_has_a_label_and_a_value(self, stats: CorpusStats) -> None:
        for section in stats.sections:
            assert section.rows
            for row in section.rows:
                assert row.label
                assert row.value
