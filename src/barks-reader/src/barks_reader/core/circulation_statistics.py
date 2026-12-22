"""The numbers behind the Statistics screen's circulation charts: how many copies.

Two charts of the comic books Barks's stories were printed in, 1942 to 1966: the
rise of *Walt Disney's Comics and Stories* to three million copies an issue and its
fall, and the two titles' sales after the price went from ten cents to fifteen.

Unlike every other chart, nothing here is worked out from the corpus. The figures
are a small table, copied from the pages of the sibling ``barks-wiki`` that gather
them (``okf/concept/glossary/walt-disney-comics-and-stories.md``,
``uncle-scrooge-comic.md`` and ``donald-duck-comic.md``), where each has its source
and the sources' disagreements are set out. A figure that changes there is changed
here by hand.

Two kinds of figure are kept apart, and never joined in one line:

* **Copies printed** (``PRINTED``) of one issue: the copies Western paid Disney a
  royalty on, from the royalty records in Michael Barrier's *Funnybooks* and from
  George Sherman of Disney's publications department, interviewed in 1968. These
  are all there is before 1960, and there is none at all for 1954 to 1959.
* **Copies sold** (``SOLD``): the average paid circulation of an issue over a year,
  from the Statement of Ownership the publisher filed each autumn, as John Jackson
  Miller's Comichron lists them. The statements carry no figure before 1960. A
  year is the year filed, and covers the twelve months before.

Where the sources disagree the wiki's own tables are followed: the peak is
Sherman's 3,038,000 of September 1953 (and not 3,115,000 a year earlier), and
*Uncle Scrooge* sold 853,928 in 1961 (Barrier prints 835,928).

Like ``statistics_series``, this module only holds the numbers: a chart is a PNG
that ``scripts/generate_stats_images.py`` draws from them, with a ``Series`` of each
in the ``chart-data.json`` sidecar. It is Kivy-free.
"""

# cspell:ignore Comichron

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from .statistics_series import Part, Series, page_chart_file

PRINTED: Final = "printed"
SOLD: Final = "sold"

# Where a figure is from, as the charts' credit line names it.
BARRIER: Final = "Michael Barrier, Funnybooks"
SHERMAN: Final = "George Sherman, 1968"
STATEMENTS: Final = "the publisher's filed statements, from Comichron"
SOURCES: Final = (BARRIER, SHERMAN, STATEMENTS)

_MONTHS_IN_A_YEAR: Final = 12
_MID_YEAR: Final = 0.5


@dataclass(frozen=True, slots=True)
class Figure:
    """One count of copies, as a source gives it.

    Attributes:
        year: The issue's year, or the year a statement was filed.
        month: The issue's month; None for a figure of a year and of no one issue.
        copies: The count.
        source: One of SOURCES.
        about: The source gives a round figure or an inexact date ("around a
            million", "a year later"), and no count.
        over: The source says only that the count was more than this.

    """

    year: int
    month: int | None
    copies: int
    source: str
    about: bool = False
    over: bool = False

    @property
    def label(self) -> str:
        """Return the figure's date as a series labels it: "1953-09", or "1960"."""
        return f"{self.year}" if self.month is None else f"{self.year}-{self.month:02d}"

    @property
    def when(self) -> float:
        """Return where the figure is along the years: its month, or the year's middle."""
        if self.month is None:
            return self.year + _MID_YEAR
        return self.year + (self.month - 1) / _MONTHS_IN_A_YEAR


@dataclass(frozen=True, slots=True)
class Line:
    """One title's figures of one kind: a line of a chart, and a part of its series."""

    name: str
    kind: str
    figures: tuple[Figure, ...]


WDCS_PRINTED: Final = Line(
    "Walt Disney's Comics, printed",
    PRINTED,
    (
        # The first issue of a million: a threshold, and no count.
        Figure(1942, 9, 1_000_000, SHERMAN, about=True),
        Figure(1944, 12, 1_300_000, SHERMAN),
        # "More than two million copies ... every month", of no one issue.
        Figure(1947, None, 2_000_000, BARRIER, about=True, over=True),
        Figure(1950, 8, 2_875_000, BARRIER),  # the year's highest
        Figure(1950, 11, 2_500_000, BARRIER),  # and its lowest
        Figure(1951, 8, 2_800_000, SHERMAN),
        Figure(1952, 9, 2_850_000, SHERMAN),
        Figure(1953, 9, 3_038_000, SHERMAN),  # the peak
        Figure(1960, 10, 1_375_000, BARRIER),
        # "A year later", with no month given, and the price now fifteen cents.
        Figure(1961, 10, 900_000, BARRIER, about=True),
        Figure(1962, 10, 461_000, BARRIER),
    ),
)

WDCS_SOLD: Final = Line(
    "Walt Disney's Comics, sold",
    SOLD,
    (
        Figure(1960, None, 1_004_901, STATEMENTS),
        # No figure is listed for the statements of 1961 and 1962.
        Figure(1963, None, 446_000, STATEMENTS),
        Figure(1964, None, 456_425, STATEMENTS),
        Figure(1965, None, 410_209, STATEMENTS),
        Figure(1966, None, 346_250, STATEMENTS),
    ),
)

# The Donald Duck one-shots of the Four Color series, which Barks drew the lead
# stories of: nos. 9, 29, 62 and 108, whose print runs "hovered around a million
# copies of each issue", no. 147 (Volcano Valley), and the issues of 1951.
DONALD_DUCK_PRINTED: Final = Line(
    "Donald Duck one-shots, printed",
    PRINTED,
    (
        Figure(1942, 10, 1_000_000, BARRIER, about=True),
        Figure(1943, 9, 1_000_000, BARRIER, about=True),
        Figure(1945, 1, 1_000_000, BARRIER, about=True),
        Figure(1946, 4, 1_000_000, BARRIER, about=True),
        Figure(1947, 5, 1_200_000, BARRIER, over=True),
        # "Well above two million copies per issue", of no one issue.
        Figure(1951, None, 2_000_000, BARRIER, about=True, over=True),
    ),
)

UNCLE_SCROOGE_SOLD: Final = Line(
    "Uncle Scrooge, sold",
    SOLD,
    (
        Figure(1960, None, 1_040_543, STATEMENTS),
        Figure(1961, None, 853_928, STATEMENTS),
        # The statement of 1962 gave the subscription copies alone.
        Figure(1963, None, 299_155, STATEMENTS),
        Figure(1964, None, 336_380, STATEMENTS),
        Figure(1965, None, 330_925, STATEMENTS),
        Figure(1966, None, 297_516, STATEMENTS),
    ),
)

# The same statements' average copies printed of an issue: what a print run was to
# the copies sold of it, which the earlier years' figures do not say.
UNCLE_SCROOGE_PRINTED: Final = Line(
    "Uncle Scrooge, printed",
    PRINTED,
    (
        Figure(1963, None, 428_900, STATEMENTS),
        Figure(1964, None, 502_759, STATEMENTS),
        Figure(1965, None, 550_762, STATEMENTS),
        Figure(1966, None, 491_530, STATEMENTS),
    ),
)

# The price of a Dell comic went from ten cents to fifteen with the issues of
# December 1960, and the charts mark it.
PRICE_RISE: Final = (1960, 12)

# Series name -> the lines of its chart, in the order they are drawn and listed.
CIRCULATION_CHARTS: Final[dict[str, tuple[Line, ...]]] = {
    "copies_an_issue": (WDCS_PRINTED, WDCS_SOLD, DONALD_DUCK_PRINTED),
    "copies_after_the_price_rise": (WDCS_SOLD, UNCLE_SCROOGE_SOLD, UNCLE_SCROOGE_PRINTED),
}
# Series name -> the years its chart shows, first and last.
CIRCULATION_SPANS: Final[dict[str, tuple[int, int]]] = {
    "copies_an_issue": (1942, 1966),
    "copies_after_the_price_rise": (1960, 1966),
}

# Series name -> the PNG the Statistics screen shows for it, and its page-shaped one.
CIRCULATION_CHART_FILES: Final[dict[str, str]] = {
    name: f"{name}.png" for name in CIRCULATION_CHARTS
}
PAGE_CIRCULATION_CHART_FILES: Final[dict[str, str]] = {
    name: page_chart_file(filename) for name, filename in CIRCULATION_CHART_FILES.items()
}

# The Circulation list of the Statistics screen: each chart's label and file.
CIRCULATION_ITEMS: Final[list[tuple[str, str]]] = [
    ("Copies an Issue", CIRCULATION_CHART_FILES["copies_an_issue"]),
    ("After the Price Rise", CIRCULATION_CHART_FILES["copies_after_the_price_rise"]),
]


def series_of(name: str) -> Series:
    """Return one circulation chart's figures as a series, for the charts' sidecar.

    A label is a figure's date ("1953-09", or "1960" for a figure of the year), in
    the order of the dates; a part is one line's copies at each, None where it has
    no figure. The series' own values are the most copies any line has at a label.

    Args:
        name: One of CIRCULATION_CHARTS.

    Returns:
        The series.

    """
    lines = CIRCULATION_CHARTS[name]
    dates = {figure.label: figure.when for line in lines for figure in line.figures}
    labels = tuple(sorted(dates, key=lambda label: (dates[label], label)))
    parts = []
    for line in lines:
        copies = {figure.label: figure.copies for figure in line.figures}
        parts.append(Part(line.name, tuple(copies.get(label) for label in labels)))
    values = tuple(
        max(value for part in parts if (value := part.values[index]) is not None)
        for index in range(len(labels))
    )
    return Series(name, labels, values, tuple(parts))


def circulation_series() -> list[Series]:
    """Return every circulation chart's series, in the order the screen lists them."""
    return [series_of(name) for name in CIRCULATION_CHARTS]
