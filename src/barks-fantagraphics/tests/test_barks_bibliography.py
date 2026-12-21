"""Sanity checks for the generated ``barks_bibliography`` data module.

The module is generated from Michael Barrier's bibliography by
``experiments/bibliography/parse_bibliography.py``. These tests guard the
invariants the generator guarantees, so an accidental hand-edit or a
regeneration regression is caught.
"""

import re

import pytest
from barks_fantagraphics.barks_bibliography import (
    BIBLIOGRAPHY,
    TITLE_TO_BIB_ENTRY,
    UNLISTED_ROLES,
    BibEntry,
    BibIssue,
    BibSeries,
    Disposition,
    Qualifier,
    get_barks_role,
)
from barks_fantagraphics.barks_covers import BARKS_COVER_BY_KEY, BARKS_COVERS, get_cover_title
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_book_info import BARKS_TITLE_INFO, COVERS_SET
from barks_fantagraphics.comic_issues import Issues

# Barrier's bibliography ends with issues bearing 1978 cover dates.
LAST_BIBLIOGRAPHY_YEAR = 1978
MIN_SERIES = 39
MIN_ISSUES = 400
MIN_ENTRIES = 900

# Curated titles with no counterpart in Barrier's 1978 bibliography: later
# reprints/originals (post-1978) and a few documented findings (see
# experiments/bibliography/overrides.py). Cover titles are included: each cover
# entry carries its cover's title (and its cover_key - see the cover tests below).
EXPECTED_WITHOUT_BIB_ENTRY: frozenset[Titles] = frozenset(
    {
        Titles.SILENT_NIGHT,
        Titles.MILKMAN_THE,
    }
    | {c.title for c in BARKS_TITLE_INFO if c.issue_year > LAST_BIBLIOGRAPHY_YEAR}
)


def test_structure_is_populated() -> None:
    """The tree has the expected breadth and dataclass types."""
    assert len(BIBLIOGRAPHY) >= MIN_SERIES
    assert all(isinstance(s, BibSeries) for s in BIBLIOGRAPHY)
    issues = [i for s in BIBLIOGRAPHY for i in s.issues]
    entries = [e for i in issues for e in i.entries]
    assert all(isinstance(i, BibIssue) for i in issues)
    assert all(isinstance(e, BibEntry) for e in entries)
    assert len(issues) > MIN_ISSUES
    assert len(entries) > MIN_ENTRIES


def test_title_index_round_trips() -> None:
    """Each index key equals the title stored on its entry."""
    for title, entry in TITLE_TO_BIB_ENTRY.items():
        assert entry.title is title


def test_every_curated_title_maps_or_is_documented() -> None:
    """Every ComicBookInfo title maps to an entry, except the documented set."""
    missing = {c.title for c in BARKS_TITLE_INFO if c.title not in TITLE_TO_BIB_ENTRY}
    assert missing == EXPECTED_WITHOUT_BIB_ENTRY


def test_mapped_entries_have_descriptions() -> None:
    """A matched entry carries descriptive text; only cover titles map to covers."""
    for title, entry in TITLE_TO_BIB_ENTRY.items():
        assert entry.is_cover == (title in COVERS_SET)
        assert entry.description or entry.notes


def test_cover_entries_carry_their_cover_title() -> None:
    """A cover entry's title and cover_key identify the same BARKS_COVERS record."""
    for entry in _all_entries():
        if entry.cover_key is not None:
            assert entry.title is get_cover_title(BARKS_COVER_BY_KEY[entry.cover_key])
        else:
            assert entry.title not in COVERS_SET


def _all_entries() -> list[BibEntry]:
    return [e for s in BIBLIOGRAPHY for i in s.issues for e in i.entries]


def test_every_entry_has_exactly_one_disposition() -> None:
    """Zero undisposed entries - the permanent one-to-one invariant."""
    for entry in _all_entries():
        assert isinstance(entry.disposition, Disposition)
        # The disposition's payload fields agree with the disposition kind:
        # matched stories and covers both carry a title; only covers a cover_key.
        title_dispositions = (Disposition.MATCHED_TITLE, Disposition.COVER)
        assert (entry.disposition in title_dispositions) == (entry.title is not None)
        assert (entry.disposition == Disposition.COVER) == (entry.cover_key is not None)
        if entry.disposition in (Disposition.EXCLUDED_SECTION, Disposition.EXCLUDED_ENTRY):
            assert entry.disposition_reason


def test_matched_story_entries_have_unique_titles() -> None:
    """Story/gag entry <-> Titles member is one-to-one (covers indexed separately)."""
    matched = [e for e in _all_entries() if e.disposition == Disposition.MATCHED_TITLE]
    story_titles = [t for t in TITLE_TO_BIB_ENTRY if t not in COVERS_SET]
    assert len(matched) == len(story_titles)


_MONTH_SPAN_RE = re.compile(r"([A-Za-z]{3,9})\.?\s*-\s*([A-Za-z]{3,9})\.?")
_YEAR_RE = re.compile(r"19\d{2}")
_MONTH_PREFIXES = (
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
)


def _month_number(token: str) -> int:
    prefix = token.lower()[:3]
    return _MONTH_PREFIXES.index(prefix) + 1 if prefix in _MONTH_PREFIXES else -1


def _expected_curated_year(issue: BibIssue) -> int:
    """Curated issue year implied by Barrier's issue date.

    Dell dated quarterly issues with a cover-date span; when the span crosses a
    year boundary with a single printed year ("Dec.-Feb. 1956", "Nov.-Jan.
    1960"), that year belongs to the *end* month while comic_book_info dates
    the issue by the start month - so expect Barrier's year minus one. A
    bracketed code date ("[(November) 1960]") already carries the true year,
    and a two-year span ("Dec. 1953-Feb. 1954") parses to the start year -
    both agree with the curated year as-is.
    """
    if "[" not in issue.raw_date:
        span = _MONTH_SPAN_RE.search(issue.raw_date)
        if span and len(_YEAR_RE.findall(issue.raw_date)) == 1:
            start, end = (_month_number(t) for t in span.groups())
            if start > end > 0:
                return issue.issue_year - 1
    return issue.issue_year


def test_matched_entries_sit_in_the_curated_issue() -> None:
    """A matched entry's enclosing issue agrees with ComicBookInfo's issue.

    The issue *number* is the join key the generator matches on; Barrier
    records unnumbered giveaway issues (March of Comics, Firestone, Kite Fun
    Book) as number -1 where the curated data assigns the conventional number,
    so -1 skips the number comparison. The year is compared after normalizing
    Barrier's boundary-crossing cover-date spans (see _expected_curated_year).
    """
    cbi_by_title = {c.title: c for c in BARKS_TITLE_INFO}
    for series in BIBLIOGRAPHY:
        for issue in series.issues:
            for entry in issue.entries:
                if entry.disposition != Disposition.MATCHED_TITLE:
                    continue
                assert entry.title is not None
                cbi = cbi_by_title[entry.title]
                assert issue.issue_name is cbi.issue_name, entry.title.name
                # -1 = an unnumbered giveaway (March of Comics 4, the Firestone
                # Christmas books, the Kite Fun Book): Barrier has no number to
                # compare, while the curated data assigns the conventional one.
                if issue.issue_number != -1:
                    assert issue.issue_number == cbi.issue_number, entry.title.name
                assert issue.issue_year != -1, entry.title.name
                assert cbi.issue_year == _expected_curated_year(issue), entry.title.name


def test_cover_registry_and_bibliography_covers_are_bijective() -> None:
    """The BARKS_COVERS registry and the bibliography's cover entries are one-to-one.

    Every ``BarksCover.key`` matches exactly one ``Disposition.COVER`` entry's
    ``cover_key`` and vice versa - no registry record without a bibliography
    cover entry, and no cover entry without a registry record.
    """
    registry_keys = {cover.key for cover in BARKS_COVERS}
    assert len(registry_keys) == len(BARKS_COVERS), "duplicate keys in BARKS_COVERS"

    cover_entries = [e for e in _all_entries() if e.disposition == Disposition.COVER]
    bib_keys = [key for e in cover_entries if (key := e.cover_key) is not None]
    assert len(bib_keys) == len(cover_entries), "cover entry with no cover_key"
    assert len(bib_keys) == len(set(bib_keys)), "duplicate cover keys among bibliography entries"
    bib_key_set = set(bib_keys)

    assert bib_key_set == registry_keys, (
        f"bibliography covers with no BARKS_COVERS record: {sorted(bib_key_set - registry_keys)}; "
        f"BARKS_COVERS records with no bibliography cover entry: "
        f"{sorted(registry_keys - bib_key_set)}"
    )


_TAG_RE = re.compile(r"<[^>]+>")


def test_cover_registry_agrees_with_its_bibliography_entry() -> None:
    """A registry record keeps its entry's description, and its date where Barrier gives one."""
    for entry in _all_entries():
        if entry.cover_key is None:
            continue
        cover = BARKS_COVER_BY_KEY[entry.cover_key]
        assert _TAG_RE.sub("", cover.description) == _TAG_RE.sub("", entry.description), cover.key
        if entry.submitted_year != -1:
            entry_date = (entry.submitted_year, entry.submitted_month, entry.submitted_day)
            cover_date = (cover.submitted_year, cover.submitted_month, cover.submitted_day)
            assert cover_date == entry_date, cover.key


def test_cover_registry_keys_are_consistent() -> None:
    """Each registry record's key property round-trips through BARKS_COVER_BY_KEY."""
    assert len(BARKS_COVER_BY_KEY) == len(BARKS_COVERS)
    for cover in BARKS_COVERS:
        assert BARKS_COVER_BY_KEY[cover.key] is cover
        if cover.illustrates is not None:
            assert isinstance(cover.illustrates, Titles)


# A submission date, or Barrier's "(Not listed.)", left behind in a description.
_DATE_IN_TEXT_RE = re.compile(r"\((?:<em>)?(?:Not listed|[A-Z][a-z]+\.? [\d?]+\??, 19\d\d)")


def test_matched_entries_are_dated_or_say_why_not() -> None:
    """A matched entry has a date, both of Barrier's alternatives, or no date given."""
    for title, entry in TITLE_TO_BIB_ENTRY.items():
        assert entry.submitted_year != -1 or entry.date_unavailable or entry.raw_date, title
        assert not _DATE_IN_TEXT_RE.search(entry.description), title


def test_a_heading_alone_takes_its_date_from_the_next_paragraph() -> None:
    entry = TITLE_TO_BIB_ENTRY[Titles.HOUND_OF_THE_WHISKERVILLES]
    assert (entry.submitted_year, entry.submitted_month, entry.submitted_day) == (1959, 7, 11)
    assert entry.description.startswith("Scrooge returns to Scotland")


def test_a_date_with_no_day_keeps_its_month() -> None:
    entry = TITLE_TO_BIB_ENTRY[Titles.FISHING_MYSTERY]
    assert (entry.submitted_year, entry.submitted_month, entry.submitted_day) == (1956, 8, -1)
    assert entry.raw_date == "August ?, 1956"


def test_two_alternative_dates_stay_in_the_raw_date() -> None:
    entry = TITLE_TO_BIB_ENTRY[Titles.COMICS_AND_STORIES_140_COVER]
    assert entry.raw_date == "May 10, 1951, or Sept. 27, 1951"
    assert (entry.submitted_year, entry.date_unavailable) == (-1, False)


def test_not_listed_entries_have_no_date() -> None:
    entry = TITLE_TO_BIB_ENTRY[Titles.UNCLE_SCROOGE_6_COVER]
    assert (entry.raw_date, entry.date_unavailable) == ("Not listed.", True)
    assert entry.description == "Scrooge scrubs bills on a washboard"


def test_entries_barrier_leaves_undated_say_so() -> None:
    entry = TITLE_TO_BIB_ENTRY[Titles.TREEING_OFF]
    assert (entry.raw_date, entry.date_unavailable) == ("", True)


def test_a_role_correction_sits_beside_barriers_mark() -> None:
    entry = TITLE_TO_BIB_ENTRY[Titles.DAY_THE_FARM_STOOD_STILL_THE]
    assert entry.qualifier is None  # as Barrier printed it
    assert entry.corrected_qualifier is Qualifier.ART_ONLY
    assert entry.effective_qualifier is Qualifier.ART_ONLY
    assert entry.correction_note


def test_with_no_correction_the_role_is_barriers_mark() -> None:
    entry = TITLE_TO_BIB_ENTRY[Titles.TRUANT_OFFICER_DONALD]
    assert entry.correction_note is None
    assert entry.effective_qualifier is entry.qualifier


def test_every_correction_changes_barriers_mark_and_cites_evidence() -> None:
    corrected = {t: e for t, e in TITLE_TO_BIB_ENTRY.items() if e.correction_note is not None}
    assert set(corrected) == {
        Titles.DAY_THE_FARM_STOOD_STILL_THE,
        Titles.PHANTOM_JOKER_THE,
        Titles.TOO_MANY_PETS,
        Titles.DELIVERY_DILEMMA,
        Titles.LEMONADE_FLING_THE,
    }
    assert all(e.corrected_qualifier is not e.qualifier for e in corrected.values())
    assert not any(
        e.corrected_qualifier is not None
        for e in TITLE_TO_BIB_ENTRY.values()
        if e.correction_note is None
    )


def test_a_story_the_bibliography_does_not_list_has_a_role_of_its_own() -> None:
    """Every title with no entry is an unlisted story with a role, or no story at all."""
    extras = {c.title for c in BARKS_TITLE_INFO if c.issue_name is Issues.EXTRAS}
    assert set(UNLISTED_ROLES) == EXPECTED_WITHOUT_BIB_ENTRY - extras
    assert not set(UNLISTED_ROLES) & set(TITLE_TO_BIB_ENTRY)
    for title, (role, evidence) in UNLISTED_ROLES.items():
        assert role is None or isinstance(role, Qualifier), title
        assert evidence.strip(), title


def test_a_role_comes_from_the_bibliography_or_from_the_unlisted_roles() -> None:
    """get_barks_role reads the entry's effective role first, then UNLISTED_ROLES."""
    # Barrier's own mark, a correction to it, and an unmarked entry.
    assert get_barks_role(Titles.DONALD_DUCK_FINDS_PIRATE_GOLD) is Qualifier.ART_ONLY
    assert get_barks_role(Titles.PHANTOM_JOKER_THE) is Qualifier.SCRIPT_ONLY
    assert TITLE_TO_BIB_ENTRY[Titles.PHANTOM_JOKER_THE].qualifier is None
    assert get_barks_role(Titles.VACATION_TIME) is None
    # Stories he does not list: one wholly Barks's, one another artist finished.
    assert get_barks_role(Titles.SILENT_NIGHT) is None
    assert get_barks_role(Titles.PIED_PIPER_OF_DUCKBURG_THE) is Qualifier.SCRIPT_ONLY
    assert get_barks_role(Titles.PIED_PIPER_OF_DUCKBURG) is Qualifier.SCRIPT_ONLY
    for title, entry in TITLE_TO_BIB_ENTRY.items():
        assert get_barks_role(title) is entry.effective_qualifier


def test_a_title_with_no_role_known_is_an_error() -> None:
    """An article is in neither table, and asking its role is a mistake, not "all his"."""
    with pytest.raises(KeyError):
        get_barks_role(Titles.GEORGE_LUCAS___AN_APPRECIATION)
