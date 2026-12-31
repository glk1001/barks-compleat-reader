# ruff: noqa: SLF001

"""The payment data, and each error ``validate_payment_data`` can report.

The first class holds the real data to the validator. The rest exercise each individual
error branch by patching the module-level data tables with minimal synthetic fixtures.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import replace
from fractions import Fraction
from unittest.mock import patch

import pytest
from barks_fantagraphics import barks_payments as bp_module
from barks_fantagraphics.barks_payments import (
    PaymentInfo,
    get_one_pager_page_count_errors,
    validate_payment_data,
)
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_book_info import ComicBookInfo
from barks_fantagraphics.comic_issues import Issues


def _info(
    title: Titles,
    submitted_day: int,
    submitted_month: int,
    submitted_year: int,
) -> ComicBookInfo:
    return ComicBookInfo(
        title=title,
        is_barks_title=True,
        issue_name=Issues.US,
        issue_number=1,
        issue_month=1,
        issue_year=1943,
        submitted_day=submitted_day,
        submitted_month=submitted_month,
        submitted_year=submitted_year,
    )


def _payment(
    title: Titles,
    accepted_day: int,
    accepted_month: int,
    accepted_year: int,
) -> PaymentInfo:
    return PaymentInfo(
        title=title,
        num_pages=10,
        accepted_day=accepted_day,
        accepted_month=accepted_month,
        accepted_year=accepted_year,
        payment=100.0,
    )


def _run_validation(
    capsys: pytest.CaptureFixture[str],
    *,
    title_info: list[ComicBookInfo],
    payments: dict[Titles, PaymentInfo],
    one_pagers: list[Titles] | None = None,
    non_comic: list[Titles] | None = None,
    expect_assertion_error: str = "",
) -> str:
    """Run ``validate_payment_data`` against patched data tables and return its output."""
    with (
        patch.object(bp_module, "BARKS_TITLE_INFO", title_info),
        patch.object(bp_module, "BARKS_PAYMENTS", payments),
        patch.object(bp_module, "ONE_PAGERS", one_pagers or []),
        patch.object(bp_module, "NON_COMIC_TITLES", non_comic or []),
    ):
        if expect_assertion_error:
            with pytest.raises(AssertionError, match=expect_assertion_error):
                validate_payment_data()
        else:
            validate_payment_data()  # Should not raise.

    return capsys.readouterr().out


class TestTheRealPaymentData:
    def test_the_current_data_is_valid(self) -> None:
        validate_payment_data()  # no raise

    def test_one_pagers_agree_with_the_payment_and_bibliography_page_counts(self) -> None:
        assert get_one_pager_page_count_errors() == []

    def test_no_payment_is_zero(self) -> None:
        # An amount nobody has is -1.0. A zero is a placeholder that was never filled in.
        zeros = [t.name for t, info in bp_module.BARKS_PAYMENTS.items() if info.payment == 0]
        assert zeros == []

    def test_the_payments_are_in_submission_order(self) -> None:
        # Titles are in submission order, so the payments' titles must only ever rise.
        titles = list(bp_module.BARKS_PAYMENTS)
        out_of_order = [
            later.name for earlier, later in itertools.pairwise(titles) if later < earlier
        ]
        assert out_of_order == []


class TestValidatePaymentData:
    def test_happy_path_within_acceptance_window_passes(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        title = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        out = _run_validation(
            capsys,
            title_info=[_info(title, 1, 1, 1943)],
            payments={title: _payment(title, 15, 2, 1943)},
        )
        assert "0 issue(s) found" in out

    def test_missing_payment_for_multi_page_title_raises(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # Multi-page (non one-pager) without a payment entry — counted as
        # ``missing_payment_errors`` and fails the assertion.
        title = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        out = _run_validation(
            capsys,
            title_info=[_info(title, 1, 1, 1943)],
            payments={},
            expect_assertion_error="1 title.s. have no payment info",
        )
        assert "has no payment info" in out
        assert "missing payment info: 1" in out

    def test_missing_payment_for_one_pager_does_not_raise(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # One-pagers without payment info are reported but not counted as a
        # hard error — assertion still passes.
        title = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        out = _run_validation(
            capsys,
            title_info=[_info(title, 1, 1, 1943)],
            payments={},
            one_pagers=[title],
        )
        assert "missing one-pager payments: 1" in out
        assert "missing payment info: 0" in out

    def test_accepted_before_submitted_is_date_order_error(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        title = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        out = _run_validation(
            capsys,
            title_info=[_info(title, 15, 6, 1943)],
            payments={title: _payment(title, 1, 6, 1943)},
            expect_assertion_error="1 title.s. were accepted before they were submitted",
        )
        assert "is before submitted date" in out
        assert " accepted-before-submitted: 1," in out
        assert "known accepted-before-submitted: 0," in out

    def test_a_known_accepted_before_submitted_title_passes(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        title = Titles.LOST_IN_THE_ANDES
        out = _run_validation(
            capsys,
            title_info=[_info(title, 21, 10, 1948)],
            payments={title: _payment(title, 14, 10, 1948)},
        )
        assert "is before submitted date" not in out
        assert "0 issue(s) found" in out
        assert "known accepted-before-submitted: 1," in out

    def test_a_known_title_whose_dates_are_now_in_order_is_stale(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        title = Titles.LOST_IN_THE_ANDES
        out = _run_validation(
            capsys,
            title_info=[_info(title, 14, 10, 1948)],
            payments={title: _payment(title, 14, 10, 1948)},  # The same day: in order.
            expect_assertion_error="1 title.s. in ACCEPTED_BEFORE_SUBMITTED_TITLES",
        )
        assert '"Lost in the Andes!": accepted date 1948-10-14 is no longer before' in out
        assert "no-longer-accepted-before-submitted: 1," in out
        assert "1 issue(s) found" in out

    def test_the_real_known_titles_are_all_still_accepted_before_submitted(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        validate_payment_data()
        out = capsys.readouterr().out
        known = len(bp_module.ACCEPTED_BEFORE_SUBMITTED_TITLES)
        assert f"known accepted-before-submitted: {known}," in out
        assert "0 issue(s) found" in out

    def test_accepted_more_than_13_months_after_submitted_is_gap_error(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        title = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        out = _run_validation(
            capsys,
            title_info=[_info(title, 1, 1, 1943)],
            payments={title: _payment(title, 15, 3, 1944)},  # 14 months later.
            expect_assertion_error="1 title.s. were accepted more than 13 months after",
        )
        assert "more than 13 months after" in out
        assert "13-months-after-submitted: 1" in out

    def test_exactly_13_months_after_is_not_a_gap_error(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        title = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        out = _run_validation(
            capsys,
            title_info=[_info(title, 1, 1, 1943)],
            payments={title: _payment(title, 1, 2, 1944)},  # Exactly 13 months.
        )
        assert "0 issue(s) found" in out

    def test_submitted_day_minus_one_normalised_to_first_of_month(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # When the day is unknown (-1), the function uses day=1 — so an
        # accepted date later in the same month must NOT be flagged as
        # accepted-before-submitted.
        title = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        out = _run_validation(
            capsys,
            title_info=[_info(title, -1, 5, 1943)],
            payments={title: _payment(title, 20, 5, 1943)},
        )
        assert "0 issue(s) found" in out

    def test_non_comic_titles_are_skipped(self, capsys: pytest.CaptureFixture[str]) -> None:
        # A non-comic entry with no payment info should not be flagged.
        title = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        out = _run_validation(
            capsys,
            title_info=[_info(title, 1, 1, 1943)],
            payments={},
            non_comic=[title],
        )
        assert "0 issue(s) found" in out

    def test_summary_counts_all_categories(self, capsys: pytest.CaptureFixture[str]) -> None:
        # Mix of: 1 missing multi-page, 1 missing one-pager, 1 date-order
        # error, 1 date-gap error, 1 good entry.
        t_missing = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD
        t_one_pager = Titles.VICTORY_GARDEN_THE
        t_order = Titles.RABBITS_FOOT_THE
        t_gap = Titles.LIFEGUARD_DAZE
        t_good = Titles.GOOD_DEEDS

        out = _run_validation(
            capsys,
            title_info=[
                _info(t_missing, 1, 1, 1943),
                _info(t_one_pager, 1, 1, 1943),
                _info(t_order, 15, 6, 1943),
                _info(t_gap, 1, 1, 1943),
                _info(t_good, 1, 1, 1943),
            ],
            payments={
                t_order: _payment(t_order, 1, 6, 1943),
                t_gap: _payment(t_gap, 15, 3, 1944),
                t_good: _payment(t_good, 15, 2, 1943),
            },
            one_pagers=[t_one_pager],
            expect_assertion_error="1 title.s. have no payment info",
        )
        assert "4 issue(s) found" in out
        assert "missing payment info: 1" in out
        assert "missing one-pager payments: 1" in out
        assert "accepted-before-submitted: 1" in out
        assert "13-months-after-submitted: 1" in out


def _one_pager_errors(
    *,
    one_pagers: list[Titles],
    payments: dict[Titles, PaymentInfo],
    bib_page_counts: dict[Titles, str],
    covers: frozenset[Titles] = frozenset(),
) -> list[str]:
    """Run ``get_one_pager_page_count_errors`` against patched tables."""
    any_entry = next(iter(bp_module.TITLE_TO_BIB_ENTRY.values()))
    bib = {t: replace(any_entry, title=t, page_count=c) for t, c in bib_page_counts.items()}
    with (
        patch.object(bp_module, "ONE_PAGERS", one_pagers),
        patch.object(bp_module, "BARKS_PAYMENTS", payments),
        patch.object(bp_module, "TITLE_TO_BIB_ENTRY", bib),
        patch.object(bp_module, "COVERS_SET", covers),
    ):
        return get_one_pager_page_count_errors()


def _paid(title: Titles, num_pages: int) -> PaymentInfo:
    return replace(_payment(title, 1, 1, 1943), num_pages=num_pages)


_ONE = Titles.VICTORY_GARDEN_THE
_STORY = Titles.RABBITS_FOOT_THE


class TestOnePagerPageCountErrors:
    def test_one_page_or_less_in_both_tables_is_no_error(self) -> None:
        errors = _one_pager_errors(
            one_pagers=[_ONE, Titles.GOOD_DEEDS],
            payments={_ONE: _paid(_ONE, 1), Titles.GOOD_DEEDS: _paid(Titles.GOOD_DEEDS, 1)},
            bib_page_counts={_ONE: "7/8 (back cover)", Titles.GOOD_DEEDS: "½"},
        )
        assert errors == []

    def test_a_one_pager_with_no_bibliography_entry_is_no_error(self) -> None:
        # The one-pager after it is still checked: here its count is too long.
        later = Titles.GOOD_DEEDS
        errors = _one_pager_errors(
            one_pagers=[_ONE, later],
            payments={_ONE: _paid(_ONE, 1), later: _paid(later, 1)},
            bib_page_counts={later: "2"},
        )
        assert errors == [f'One-pager {later.name} is "2" pages in the bibliography.']

    def test_a_one_pager_with_no_payment_is_an_error(self) -> None:
        errors = _one_pager_errors(one_pagers=[_ONE], payments={}, bib_page_counts={})
        assert errors == [f"One-pager {_ONE.name} has no payment info."]

    def test_a_one_pager_paid_for_more_pages_is_an_error(self) -> None:
        errors = _one_pager_errors(
            one_pagers=[_ONE], payments={_ONE: _paid(_ONE, 2)}, bib_page_counts={}
        )
        assert errors == [f"One-pager {_ONE.name} was paid for 2 pages, not 1."]

    @pytest.mark.parametrize("page_count", ["2", "1¾", "3/2", ""])
    def test_a_one_pager_longer_than_a_page_in_the_bibliography_is_an_error(
        self, page_count: str
    ) -> None:
        errors = _one_pager_errors(
            one_pagers=[_ONE], payments={_ONE: _paid(_ONE, 1)}, bib_page_counts={_ONE: page_count}
        )
        assert errors == [f'One-pager {_ONE.name} is "{page_count}" pages in the bibliography.']

    def test_a_title_paid_for_one_page_must_be_a_one_pager(self) -> None:
        errors = _one_pager_errors(
            one_pagers=[], payments={_STORY: _paid(_STORY, 1)}, bib_page_counts={}
        )
        assert errors == [f"{_STORY.name} was paid for 1 page but is not in ONE_PAGERS."]

    @pytest.mark.parametrize("page_count", ["1 (inside front cover)", "⅞", "3/8"])
    def test_a_title_of_a_page_or_less_in_the_bibliography_must_be_a_one_pager(
        self, page_count: str
    ) -> None:
        errors = _one_pager_errors(one_pagers=[], payments={}, bib_page_counts={_STORY: page_count})
        assert errors == [
            f'{_STORY.name} is "{page_count}" pages in the bibliography but is not in ONE_PAGERS.'
        ]

    def test_longer_stories_and_covers_need_not_be_one_pagers(self) -> None:
        cover = Titles.COMICS_AND_STORIES_405_COVER
        errors = _one_pager_errors(
            one_pagers=[],
            payments={_STORY: _paid(_STORY, 10), cover: _paid(cover, 1)},
            bib_page_counts={_STORY: "10 (pp. 1-10)", Titles.GOOD_DEEDS: "5¾", cover: "1"},
            covers=frozenset({cover}),
        )
        assert errors == []


class TestBibPageCount:
    @pytest.mark.parametrize(
        ("page_count", "expected"),
        [
            ("10", Fraction(10)),
            ("10 (pp. 1-10)", Fraction(10)),
            ("7/8", Fraction(7, 8)),
            ("⅞", Fraction(7, 8)),
            ("5¾", Fraction(23, 4)),
            ("1 1/2", Fraction(3, 2)),
            ("17 5/6", Fraction(107, 6)),
            ("7 7/8 (pp. 21-28)", Fraction(63, 8)),
            ("  3 3/4", Fraction(15, 4)),
            ("1 (inside back cover)", Fraction(1)),
        ],
    )
    def test_count(self, page_count: str, expected: Fraction) -> None:
        assert bp_module._get_bib_page_count(page_count) == expected

    @pytest.mark.parametrize("page_count", ["", "(front cover)"])
    def test_an_entry_with_no_count_is_none(self, page_count: str) -> None:
        assert bp_module._get_bib_page_count(page_count) is None

    def test_a_mixed_count_over_one_page_is_not_a_one_pager(self) -> None:
        errors = _one_pager_errors(
            one_pagers=[],
            payments={_STORY: _paid(_STORY, 2)},
            bib_page_counts={_STORY: "1 1/2"},
        )
        assert errors == []

    def test_every_mixed_count_in_the_bibliography_keeps_its_fraction(self) -> None:
        mixed = [
            entry.page_count
            for entry in bp_module.TITLE_TO_BIB_ENTRY.values()
            if re.match(r"\s*\d+\s+\d+/\d+", entry.page_count)
        ]
        assert mixed  # The bibliography writes some counts this way ("17 5/6").
        for page_count in mixed:
            count = bp_module._get_bib_page_count(page_count)
            assert count is not None, page_count
            assert count.denominator != 1, page_count
