"""The numbers behind the Appendix "Statistics" charts.

Each chart on the Statistics screen is a pre-rendered PNG that
``scripts/generate_stats_images.py`` draws from one ``Series`` computed here. Keeping
the numbers apart from the drawing is what makes them checkable: the unit tests
assert their shape and tie them to the Introduction's "By the Numbers" page, and the
corpus validator recomputes them against the ``chart-data.json`` sidecar the script
writes beside the PNGs, so an edited ledger without a rerun is caught.

The populations are the ones ``corpus_stats`` already vets, for the two traps the
charts fell into: ``is_barks_title`` means "Barks named it", not "Barks made it", and
the payment ledger's ``-1`` sentinel (an unknown amount or date) must never be summed
or charted. This module is Kivy-free and imports no plotting library.

The per-year series are split by Barks's part in each story (``ROLES``), from the
bibliography's ``get_barks_role``: a column is drawn as its parts, one on another.

The screen's two other menus are in ``speech_statistics``: the charts of who says
what, which are series like these but worked out from the search index, and the
word clouds.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_bibliography import Qualifier, get_barks_role
from barks_fantagraphics.barks_payments import BARKS_PAYMENTS
from barks_fantagraphics.barks_tags import (
    BARKS_PLACE_PARENTS,
    BARKS_TAGGED_TITLES,
    get_all_tags_in_tag_category,
)
from barks_fantagraphics.barks_tags_enums import TagCategories, TagGroups, Tags
from barks_fantagraphics.comic_book_info import ONE_PAGERS
from barks_fantagraphics.fanta_comics_info import ALL_FANTA_COMIC_BOOK_INFO, SERIES_EXTRAS
from comic_utils.cpi_calculator import get_adjusted_usd

from .corpus_stats import PART_TAGS, get_paid_records, get_stories

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles

# The sidecar the generator writes beside the PNGs, holding every series below.
CHART_DATA_FILE: Final = "chart-data.json"

# Series name -> the PNG the Statistics screen shows for it.
CHART_FILES: Final[dict[str, str]] = {
    "stories_per_year": "stories_per_year.png",
    "pages_per_year": "pages_per_year.png",
    "payments_per_year": "payments_per_year.png",
    "payment_rate": "payment_rate.png",
    "payment_rate_then": "payment_rate_then.png",
    "stories_per_series": "stories_per_series.png",
    "top_characters": "top_characters.png",
    "cast_by_year": "cast_by_year.png",
    "top_locations": "top_locations.png",
}

# Each chart and each word cloud is drawn twice: wide, for the panel under the tree,
# and in the shape of a page, for the right-hand page of the two-page spread, where a
# wide chart filled two fifths of the page. The page-shaped one is the same file name
# with this before ".png".
PAGE_CHART_SUFFIX: Final = "-page"


def page_chart_file(filename: str) -> str:
    """Name the page-shaped drawing of a chart or a word cloud.

    Args:
        filename: The wide drawing's file name, such as ``stories_per_year.png``.

    Returns:
        The page-shaped chart's file name: ``stories_per_year-page.png``.

    """
    stem, dot, extension = filename.rpartition(".")
    return f"{stem}{PAGE_CHART_SUFFIX}{dot}{extension}"


# Series name -> the page-shaped PNG the Statistics screen shows for it on the spread.
PAGE_CHART_FILES: Final[dict[str, str]] = {
    name: page_chart_file(filename) for name, filename in CHART_FILES.items()
}

# The Statistics screen's menu: each chart with a tab of its own, its label and file,
# in menu order.
CHART_ITEMS: Final[list[tuple[str, str]]] = [
    ("Stories per Year", CHART_FILES["stories_per_year"]),
    ("Pages per Year", CHART_FILES["pages_per_year"]),
    ("Titles per Series", CHART_FILES["stories_per_series"]),
    ("Top Locations", CHART_FILES["top_locations"]),
]
# The rest are the rows of two lists, as a tab for each would be too many for the row:
# the Pay list, and the Characters list.
PAY_ITEMS: Final[list[tuple[str, str]]] = [
    ("Paid per Year", CHART_FILES["payments_per_year"]),
    ("Pay per Page", CHART_FILES["payment_rate"]),
    ("Pay per Page, Then", CHART_FILES["payment_rate_then"]),
]
CHARACTER_ITEMS: Final[list[tuple[str, str]]] = [
    ("Top Characters", CHART_FILES["top_characters"]),
    ("The Cast, by Year", CHART_FILES["cast_by_year"]),
]


def items_in(statistics_dir: Path, items: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
    """Return the menu items whose image is in `statistics_dir`, in their order.

    A list of the screen has a row for an image only where there is one to show: an
    era the index has no story of has no word cloud, and a data pack made before an
    image was drawn has none of it.

    Args:
        statistics_dir: The folder the charts are in.
        items: ``(label, filename)`` pairs, the file each a wide drawing.

    Returns:
        The pairs whose file is there.

    """
    return [(label, filename) for label, filename in items if (statistics_dir / filename).is_file()]


# The most bars a ranked chart shows; it shows fewer where a tie straddles the cut,
# but for the places, whose chart names the rest of the tie.
TOP_N: Final = 10
# A role paid for fewer pages than this in a year has no rate that year: two pages of
# art in 1953 made a spike over every other rate on the chart.
MIN_RATE_PAGES: Final = 10
# A year with more than this share of its stories' pages paid an unknown amount is
# charted, and named as being part of the year's pay.
MAX_SHARE_OF_PAY_UNKNOWN: Final = 0.1
_CENTS: Final = 2

# The colour at the sides of every chart and word cloud, which the screen paints
# around them: a midnight blue, dark enough that the one set of them sits in
# every theme. A sheet lightens toward its middle, and its sides
# are this colour exactly, so the bands beside an image join it without a seam.
CHART_GROUND: Final[tuple[float, float, float, float]] = (0x0C / 255, 0x16 / 255, 0x28 / 255, 1.0)


# Barks's part in a story, as the per-year charts split it, in the order the parts are
# stacked. A story whose script he rewrote is with those he wrote and drew: he had a
# hand in both, and eleven stories are too few for a part of their own.
SCRIPT_AND_ART: Final = "Script and art"
ART_ONLY: Final = "Art only"
SCRIPT_ONLY: Final = "Script only"
ROLES: Final = (SCRIPT_AND_ART, ART_ONLY, SCRIPT_ONLY)
# The part of the stories' count that is one-page gags, whatever he did of them: a
# quarter of the stories, and one page in forty.
ONE_PAGE: Final = "One-pagers"


def role_of(title: Titles) -> str:
    """Return which of ROLES a title is charted under.

    Args:
        title: A story, or any title the bibliography gives a role.

    Returns:
        The role's name: one of ROLES.

    Raises:
        KeyError: No role is known for the title (see ``get_barks_role``).

    """
    qualifier = get_barks_role(title)
    if qualifier is Qualifier.ART_ONLY:
        return ART_ONLY
    if qualifier is Qualifier.SCRIPT_ONLY:
        return SCRIPT_ONLY
    return SCRIPT_AND_ART


@dataclass(frozen=True, slots=True)
class Part:
    """One part of a series, a role's or another's: its value at each of the series' labels.

    A value is None only in a series of rates, where the role has nothing to divide
    in that year; in a series of sums it is zero there.
    """

    name: str
    values: tuple[int | float | None, ...]


@dataclass(frozen=True, slots=True)
class Series:
    """One chart's data: a label per bar or point and the value at each.

    Labels are years for the per-year charts and names for the rest. Money is
    rounded to cents so a series survives the JSON sidecar unchanged. A per-year
    series has its parts too, one for each of ROLES (and the count of the stories one
    for its one-pagers, the cast one for each character); the other charts have none.
    """

    name: str
    labels: tuple[int | str, ...]
    values: tuple[int | float, ...]
    parts: tuple[Part, ...] = ()

    @property
    def total(self) -> float:
        """Return the sum of the values."""
        return sum(self.values)


def stories_per_year() -> Series:
    """Count the stories Barks submitted each year, by their submitted date.

    The one-pagers are a part of their own: a year of a dozen gags looked as busy as
    one of a dozen ten-pagers.
    """
    return _per_year_in_parts(
        "stories_per_year",
        (
            (
                info.submitted_year,
                ONE_PAGE if info.title in ONE_PAGERS else role_of(info.title),
                1,
            )
            for info in get_stories()
        ),
        (*ROLES, ONE_PAGE),
    )


def pages_per_year() -> Series:
    """Sum the stories' pages each year, by their submitted date.

    The year is the one stories_per_year counts the story in, so the two charts of
    what Barks drew are of the same years; the ledger's accepted date, a month or
    so later, is left to the two charts of what he was paid. Page counts come from
    the payment ledger, so a story without a record is omitted rather than counted
    as zero (today every story has one).
    """
    return _per_year_by_role(
        "pages_per_year",
        (
            (info.submitted_year, role_of(info.title), BARKS_PAYMENTS[info.title].num_pages)
            for info in get_stories()
            if info.title in BARKS_PAYMENTS
        ),
    )


def payments_per_year() -> Series:
    """Sum what Barks was paid each year, in the latest CPI year's dollars."""
    nominal = _pay_as_paid("payments_per_year")

    def adjusted(amounts: tuple[int | float | None, ...]) -> tuple[float, ...]:
        return tuple(
            round(get_adjusted_usd(amount or 0, int(year)), _CENTS)
            for year, amount in zip(nominal.labels, amounts, strict=True)
        )

    return Series(
        nominal.name,
        nominal.labels,
        adjusted(nominal.values),
        tuple(Part(part.name, adjusted(part.values)) for part in nominal.parts),
    )


def _pay_as_paid(name: str) -> Series:
    """Sum what Barks was paid each year, in the dollars of the day."""
    return _per_year_by_role(
        name,
        (
            (record.accepted_year, role_of(record.title), record.payment)
            for record in get_paid_records()
        ),
    )


def payment_rate() -> Series:
    """Give the pay per page each year, in the latest CPI year's dollars.

    A part's rate is that role's pay over that role's pages, and None in a year the
    role was paid for fewer than MIN_RATE_PAGES: the rates are not parts of the year's
    rate, as sums are.
    """
    return _pay_per_page("payment_rate", payments_per_year())


def payment_rate_then() -> Series:
    """Give the pay per page each year as payment_rate does, in the dollars of the day."""
    return _pay_per_page("payment_rate_then", _pay_as_paid("paid"))


def _pay_per_page(name: str, paid: Series) -> Series:
    """Divide each year's pay by the pages it was for, in all and for each role."""
    pages = _per_year_by_role(
        "pages",
        (
            (record.accepted_year, role_of(record.title), record.num_pages)
            for record in get_paid_records()
        ),
    )
    assert pages.labels == paid.labels
    return Series(
        name,
        pages.labels,
        tuple(
            round(amount / num_pages, _CENTS)
            for amount, num_pages in zip(paid.values, pages.values, strict=True)
        ),
        tuple(
            Part(
                paid_part.name,
                tuple(
                    round((amount or 0) / num_pages, _CENTS)
                    if num_pages and num_pages >= MIN_RATE_PAGES
                    else None
                    for amount, num_pages in zip(paid_part.values, pages_part.values, strict=True)
                ),
            )
            for paid_part, pages_part in zip(paid.parts, pages.parts, strict=True)
        ),
    )


def num_stories_with_pay() -> int:
    """Count the stories the ledger has an amount and a date for."""
    paid = {record.title for record in get_paid_records()}
    return sum(info.title in paid for info in get_stories())


def years_partly_paid() -> tuple[int, ...]:
    """Return the charted years the ledger lacks a good part of the pay for.

    Returns:
        The years of payments_per_year, ascending, with more than
        MAX_SHARE_OF_PAY_UNKNOWN of the pages submitted in them of no known amount.

    """
    paid = {record.title for record in get_paid_records()}
    pages: dict[int, int] = {}
    unknown: dict[int, int] = {}
    for info in get_stories():
        if info.title not in BARKS_PAYMENTS:
            continue
        year, num_pages = info.submitted_year, BARKS_PAYMENTS[info.title].num_pages
        pages[year] = pages.get(year, 0) + num_pages
        if info.title not in paid:
            unknown[year] = unknown.get(year, 0) + num_pages
    return tuple(
        int(year)
        for year in payments_per_year().labels
        if unknown.get(int(year), 0) > MAX_SHARE_OF_PAY_UNKNOWN * pages.get(int(year), 0)
    )


def stories_per_series() -> Series:
    """Count the Fantagraphics titles in each series, most numerous first.

    Covers and one-pagers are series of their own and are counted: these are titles,
    not stories, whatever the series is still named. The Extras (the volumes'
    introductions and collections) are no series of Barks's work and are left out.
    """
    counts: dict[str, int] = {}
    for info in ALL_FANTA_COMIC_BOOK_INFO.values():
        series = info.series_name or "Unknown"
        if series == SERIES_EXTRAS:
            continue
        counts[series] = counts.get(series, 0) + 1
    return ranked("stories_per_series", counts, len(counts))


def top_characters(top_n: int = TOP_N) -> Series:
    """Rank the characters by the number of stories they are tagged in.

    Donald, Scrooge and the nephews have no tag, being in most stories, so this is
    the supporting cast.
    """
    characters = get_all_tags_in_tag_category(TagCategories.CHARACTERS)
    return ranked("top_characters", _tag_counts(characters), top_n)


def cast_by_year() -> Series:
    """Count the stories of each year that each of the top characters is in.

    A part is one of top_characters, and they are in the order of their first year:
    who comes when is what the chart is for. The series' own values are the stories
    of the year with any of them.
    """
    years = stories_per_year().labels
    submitted = {info.title: info.submitted_year for info in get_stories()}
    stories = {
        str(name): [title for title in BARKS_TAGGED_TITLES[Tags(name)] if title in submitted]
        for name in top_characters().labels
    }

    def by_year(titles: Iterable[Titles]) -> tuple[int, ...]:
        counts = Counter(submitted[title] for title in titles)
        return tuple(counts[int(year)] for year in years)

    arrivals = sorted(stories, key=lambda name: (min(submitted[t] for t in stories[name]), name))
    return Series(
        "cast_by_year",
        years,
        by_year({title for titles in stories.values() for title in titles}),
        tuple(Part(name, by_year(stories[name])) for name in arrivals),
    )


def top_locations(top_n: int = TOP_N) -> Series:
    """Rank the places by the number of stories set in them, each with those within it.

    Only a place within no other is ranked. A place lists the stories of every place
    within it, so with every place ranked a Grand Canyon story filled four bars (the
    Grand Canyon, the American Southwest, the American West and the USA), and thirteen
    of the twenty bars were inside another. Here it is one of the USA's, once.

    Duckburg is not ranked: only the stories that make something of the town are
    tagged with it, and its bar said that 16 of them all were set there.

    The chart always has its top_n bars. So few stories go to any one place that a tie
    is wide, and left out whole it cost two bars; the places of the tie that have no
    bar are ``locations_tied_with_the_last``, and the chart names them.
    """
    counts = _tag_counts(_places_away())
    every = ranked("top_locations", counts, len(counts))
    return Series(every.name, every.labels[:top_n], every.values[:top_n])


def locations_tied_with_the_last(top_n: int = TOP_N) -> tuple[str, ...]:
    """Return the places with as many stories as top_locations' last, and no bar there."""
    counts = _tag_counts(_places_away())
    shown = top_locations(top_n)
    return tuple(
        name
        for name in sorted(counts)
        if counts[name] == shown.values[-1] and name not in shown.labels
    )


def num_stories_away() -> int:
    """Count the stories set in some place outside Duckburg: those top_locations ranks."""
    return len({title for place in _places_away() for title in BARKS_TAGGED_TITLES.get(place, ())})


def all_series() -> list[Series]:
    """Compute every chart's series, in the order the screen lists the charts."""
    return [
        stories_per_year(),
        pages_per_year(),
        payments_per_year(),
        payment_rate(),
        payment_rate_then(),
        stories_per_series(),
        top_characters(),
        cast_by_year(),
        top_locations(),
    ]


def dump_series(series: list[Series]) -> str:
    """Serialize the series as the JSON text of the sidecar."""
    items = []
    for s in series:
        item: dict[str, object] = {"name": s.name, "labels": s.labels, "values": s.values}
        if s.parts:
            item["parts"] = [{"name": part.name, "values": part.values} for part in s.parts]
        items.append(item)
    return json.dumps(items, indent=2)


def load_series(text: str) -> list[Series]:
    """Read the series back from the sidecar's JSON text.

    A sidecar written before the per-year series had parts has none, and loads so.
    """
    return [
        Series(
            item["name"],
            tuple(item["labels"]),
            tuple(item["values"]),
            tuple(Part(part["name"], tuple(part["values"])) for part in item.get("parts", ())),
        )
        for item in json.loads(text)
    ]


def _per_year(name: str, items: Iterable[tuple[int, int | float]]) -> Series:
    """Sum the (year, amount) pairs by year, ascending; the amounts' type is kept."""
    totals: dict[int, int | float] = {}
    for year, amount in items:
        totals[year] = totals.get(year, 0) + amount
    years = sorted(totals)
    return Series(name, tuple(years), tuple(totals[year] for year in years))


def _per_year_by_role(name: str, items: Iterable[tuple[int, str, int | float]]) -> Series:
    """Sum the (year, role, amount) triples by year, and by role within each year."""
    return _per_year_in_parts(name, items, ROLES)


def _per_year_in_parts(
    name: str, items: Iterable[tuple[int, str, int | float]], parts: Sequence[str]
) -> Series:
    """Sum the (year, part, amount) triples by year, and by part within each year.

    Every part is there, of zeros where it has nothing, so a chart's legend and its
    colours do not depend on which parts the corpus happens to have.
    """
    by_part: dict[str, dict[int, int | float]] = {part: {} for part in parts}
    pairs = []
    for year, part, amount in items:
        by_part[part][year] = by_part[part].get(year, 0) + amount
        pairs.append((year, amount))
    total = _per_year(name, pairs)
    return Series(
        name,
        total.labels,
        total.values,
        tuple(
            Part(part, tuple(by_part[part].get(int(year), 0) for year in total.labels))
            for part in parts
        ),
    )


def ranked(name: str, counts: Mapping[str, int | float], top_n: int) -> Series:
    """Give the largest counts first, at most top_n of them, with no tie cut in two.

    Equal counts are ordered by name, so the series is stable run to run. Where the
    cut would fall inside a run of equal counts the whole run is left out: with the
    cut at ten, the tenth place tied with three more, and which of the four had a
    bar was a matter of spelling. A tie at the top that alone overflows top_n is
    kept whole, there being nothing above it to show.

    Args:
        name: The series' name.
        counts: Each label's count, or its rate.
        top_n: The most labels to keep.

    Returns:
        The series, its labels the kept names and its values their counts.

    """
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    kept = ranked[:top_n]
    if kept and len(ranked) > top_n and ranked[top_n][1] == kept[-1][1]:
        tied = kept[-1][1]
        above = [item for item in kept if item[1] != tied]
        kept = above or [item for item in ranked if item[1] == tied]
    return Series(name, tuple(k for k, _ in kept), tuple(v for _, v in kept))


def _places_within_no_other() -> set[Tags]:
    """Return the places whose parent is a group of places (a continent's), not a place."""
    return {place for place, parent in BARKS_PLACE_PARENTS.items() if isinstance(parent, TagGroups)}


def _places_away() -> set[Tags]:
    """Return the places within no other, but for Duckburg: home, and nowhere to go."""
    return _places_within_no_other() - {Tags.DUCKBURG}


def _tag_counts(tags: set[Tags]) -> dict[str, int]:
    """Count the titles tagged with each of the tags, leaving out untagged and part tags."""
    return {
        tag.value: len(BARKS_TAGGED_TITLES[tag])
        for tag in tags - PART_TAGS
        if BARKS_TAGGED_TITLES.get(tag)
    }
