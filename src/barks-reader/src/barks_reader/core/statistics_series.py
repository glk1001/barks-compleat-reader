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
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_bibliography import Qualifier, get_barks_role
from barks_fantagraphics.barks_payments import BARKS_PAYMENTS
from barks_fantagraphics.barks_tags import (
    BARKS_PLACE_PARENTS,
    BARKS_TAGGED_TITLES,
    get_all_tags_in_tag_category,
)
from barks_fantagraphics.barks_tags_enums import TagCategories, TagGroups
from barks_fantagraphics.fanta_comics_info import ALL_FANTA_COMIC_BOOK_INFO, SERIES_EXTRAS
from comic_utils.cpi_calculator import get_adjusted_usd

from .corpus_stats import PART_TAGS, get_paid_records, get_stories

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from barks_fantagraphics.barks_tags_enums import Tags
    from barks_fantagraphics.barks_titles import Titles
    from barks_fantagraphics.comic_book_info import ComicBookInfo

# The sidecar the generator writes beside the PNGs, holding every series below.
CHART_DATA_FILE: Final = "chart-data.json"

# Series name -> the PNG the Statistics screen shows for it.
CHART_FILES: Final[dict[str, str]] = {
    "stories_per_year": "stories_per_year.png",
    "pages_per_year": "pages_per_year.png",
    "payments_per_year": "payments_per_year.png",
    "payment_rate": "payment_rate.png",
    "stories_per_series": "stories_per_series.png",
    "top_characters": "top_characters.png",
    "top_locations": "top_locations.png",
}

# Each chart is drawn twice: wide, for the panel under the tree, and in the shape of a
# page, for the right-hand page of the two-page spread, where a wide chart filled two
# fifths of the page. The page-shaped one is the same file name with this before ".png".
PAGE_CHART_SUFFIX: Final = "-page"


def page_chart_file(filename: str) -> str:
    """Name the page-shaped drawing of a chart.

    Args:
        filename: A chart's file name, such as ``stories_per_year.png``.

    Returns:
        The page-shaped chart's file name: ``stories_per_year-page.png``.

    """
    stem, dot, extension = filename.rpartition(".")
    return f"{stem}{PAGE_CHART_SUFFIX}{dot}{extension}"


# Series name -> the page-shaped PNG the Statistics screen shows for it on the spread.
PAGE_CHART_FILES: Final[dict[str, str]] = {
    name: page_chart_file(filename) for name, filename in CHART_FILES.items()
}

# The screen's other images, under its Word Statistics menu: the most-frequent-words
# table the generator draws from the search index, and the era word clouds from
# ``scripts/generate_tfidf_wordcloud.py``.
MOST_FREQUENT_FILE: Final = "most_frequent.png"
WORDCLOUD_GLOB: Final = "tfidf_wordcloud_*.png"
_WORDCLOUD_PERIOD: Final = re.compile(r"^tfidf_wordcloud_(.+)\.png$")

# The Statistics screen's menu: each chart's label and file, in menu order.
CHART_ITEMS: Final[list[tuple[str, str]]] = [
    ("Stories per Year", CHART_FILES["stories_per_year"]),
    ("Pages per Year", CHART_FILES["pages_per_year"]),
    ("Payments per Year", CHART_FILES["payments_per_year"]),
    ("Payment Rate ($/page)", CHART_FILES["payment_rate"]),
    ("Titles per Series", CHART_FILES["stories_per_series"]),
    ("Top Characters", CHART_FILES["top_characters"]),
    ("Top Locations", CHART_FILES["top_locations"]),
]
# The Word Statistics menu's first item; the word clouds found follow it.
MOST_FREQUENT_ITEM: Final = ("Most Frequent", MOST_FREQUENT_FILE)


def wordcloud_items(statistics_dir: Path) -> list[tuple[str, str]]:
    """Return the era word clouds in `statistics_dir`, each labelled by its era.

    ``tfidf_wordcloud_1943-46.png`` is listed as ``"Word Cloud 1943-46"``; a file the
    glob matches but with no era in its name is left out.

    Args:
        statistics_dir: The folder the charts are in.

    Returns:
        ``(label, filename)`` pairs, in file-name order.

    """
    results: list[tuple[str, str]] = []
    for path in sorted(statistics_dir.glob(WORDCLOUD_GLOB)):
        m = _WORDCLOUD_PERIOD.match(path.name)
        if m:
            results.append((f"Word Cloud {m.group(1)}", path.name))
    return results


# The most bars a ranked chart shows; it shows fewer where a tie straddles the cut.
TOP_N: Final = 10
_CENTS: Final = 2

# The ground the charts are drawn on, which the screen paints around them: a neutral
# near-black, so the one set of charts sits in every theme.
CHART_GROUND: Final[tuple[float, float, float, float]] = (0.08, 0.08, 0.08, 1.0)


# Barks's part in a story, as the per-year charts split it, in the order the parts are
# stacked. A story whose script he rewrote is with those he wrote and drew: he had a
# hand in both, and eleven stories are too few for a part of their own.
SCRIPT_AND_ART: Final = "Script and art"
ART_ONLY: Final = "Art only"
SCRIPT_ONLY: Final = "Script only"
ROLES: Final = (SCRIPT_AND_ART, ART_ONLY, SCRIPT_ONLY)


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
    """One role's part of a series: its value at each of the series' labels.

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
    series has its parts too, one for each of ROLES; the other charts have none.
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
    """Count the stories Barks submitted each year, by their submitted date."""
    return _per_year_by_role(
        "stories_per_year",
        ((info.submitted_year, role_of(info.title), 1) for info in get_stories()),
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
    nominal = _per_year_by_role(
        "payments_per_year",
        (
            (record.accepted_year, role_of(record.title), record.payment)
            for record in get_paid_records()
        ),
    )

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


def payment_rate() -> Series:
    """Give the pay per page each year, in the latest CPI year's dollars.

    A part's rate is that role's pay over that role's pages, and None in a year the
    role was paid for none: the rates are not parts of the year's rate, as sums are.
    """
    pages = _per_year_by_role(
        "pages",
        (
            (record.accepted_year, role_of(record.title), record.num_pages)
            for record in get_paid_records()
        ),
    )
    paid = payments_per_year()
    assert pages.labels == paid.labels
    return Series(
        "payment_rate",
        pages.labels,
        tuple(
            round(amount / num_pages, _CENTS)
            for amount, num_pages in zip(paid.values, pages.values, strict=True)
        ),
        tuple(
            Part(
                paid_part.name,
                tuple(
                    round(amount / num_pages, _CENTS) if amount and num_pages else None
                    for amount, num_pages in zip(paid_part.values, pages_part.values, strict=True)
                ),
            )
            for paid_part, pages_part in zip(paid.parts, pages.parts, strict=True)
        ),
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
    return _ranked("stories_per_series", counts, len(counts))


def top_characters(top_n: int = TOP_N) -> Series:
    """Rank the characters by the number of stories they are tagged in.

    Donald, Scrooge and the nephews have no tag, being in most stories, so this is
    the supporting cast.
    """
    characters = get_all_tags_in_tag_category(TagCategories.CHARACTERS)
    return _ranked("top_characters", _tag_counts(characters), top_n)


def top_locations(top_n: int = TOP_N) -> Series:
    """Rank the places by the number of stories set in them, each with those within it.

    Only a place within no other is ranked. A place lists the stories of every place
    within it, so with every place ranked a Grand Canyon story filled four bars (the
    Grand Canyon, the American Southwest, the American West and the USA), and thirteen
    of the twenty bars were inside another. Here it is one of the USA's, once.
    """
    return _ranked("top_locations", _tag_counts(_places_within_no_other()), top_n)


def all_series() -> list[Series]:
    """Compute every chart's series, in the order the screen lists the charts."""
    return [
        stories_per_year(),
        pages_per_year(),
        payments_per_year(),
        payment_rate(),
        stories_per_series(),
        top_characters(),
        top_locations(),
    ]


def stories_submitted_in(start_year: int, end_year: int) -> list[ComicBookInfo]:
    """Return the stories submitted in the years from start_year to end_year inclusive.

    The word-cloud eras are cut from this, so they cover every story and not only
    the ones Barks titled himself.
    """
    return [info for info in get_stories() if start_year <= info.submitted_year <= end_year]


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
    """Sum the (year, role, amount) triples by year, and by role within each year.

    Every role has a part, of zeros where it has nothing, so a chart's legend and
    its colours do not depend on which roles the corpus happens to have.
    """
    by_role: dict[str, dict[int, int | float]] = {role: {} for role in ROLES}
    pairs = []
    for year, role, amount in items:
        by_role[role][year] = by_role[role].get(year, 0) + amount
        pairs.append((year, amount))
    total = _per_year(name, pairs)
    return Series(
        name,
        total.labels,
        total.values,
        tuple(
            Part(role, tuple(by_role[role].get(int(year), 0) for year in total.labels))
            for role in ROLES
        ),
    )


def _ranked(name: str, counts: dict[str, int], top_n: int) -> Series:
    """Give the largest counts first, at most top_n of them, with no tie cut in two.

    Equal counts are ordered by name, so the series is stable run to run. Where the
    cut would fall inside a run of equal counts the whole run is left out: with the
    cut at ten, the tenth place tied with three more, and which of the four had a
    bar was a matter of spelling. A tie at the top that alone overflows top_n is
    kept whole, there being nothing above it to show.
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


def _tag_counts(tags: set[Tags]) -> dict[str, int]:
    """Count the titles tagged with each of the tags, leaving out untagged and part tags."""
    return {
        tag.value: len(BARKS_TAGGED_TITLES[tag])
        for tag in tags - PART_TAGS
        if BARKS_TAGGED_TITLES.get(tag)
    }
