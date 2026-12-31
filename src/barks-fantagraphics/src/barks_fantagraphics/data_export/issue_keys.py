"""The key of each comic book issue: "WDCS 31", "FC 223", "Our Gang Comics 8".

The bibliography lists every issue but two, so the keys are made from it. A title's own
`ComicBookInfo` will not do for all of them: six covers are of comics with no member of
`Issues`, and have the placeholder "EX" there.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_bibliography import (
    BIBLIOGRAPHY,
    TITLE_TO_BIB_ENTRY,
    BibIssue,
    BibSeries,
)
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_book_info import (
    BARKS_TITLE_INFO,
    NON_COMIC_TITLES,
    SYNTHETIC_TITLES,
)
from barks_fantagraphics.comic_issues import ISSUE_NAME, SHORT_ISSUE_NAME, Issues

if TYPE_CHECKING:
    from collections.abc import Iterator

# Stories rejected by Western. Their `ComicBookInfo` names an issue (WDCS 64 and 215) that
# they were never in.
NEVER_IN_THEIR_ISSUE: Final = frozenset({Titles.SILENT_NIGHT, Titles.MILKMAN_THE})

# The comics with no member of `Issues`, by their heading in the bibliography. "Uncle Scrooge
# and Donald Duck" has one there, `Issues.USA`, but that is Uncle Scrooge Adventures.
_SERIES_WITH_NO_CODE: Final[dict[str, str]] = {
    "DAISY AND DONALD (Gold Key)": "Daisy and Donald",
    "DONALD DUCK ALBUM (Gold Key)": "Donald Duck Album",
    "GYRO GEARLOOSE (Dell)": "Gyro Gearloose",
    "MERRY CHRISTMAS (Dell)": "Merry Christmas",
    "NEW FUNNIES (Dell)": "New Funnies",
    "OUR GANG COMICS (Dell)": "Our Gang Comics",
    "TOM AND JERRY SUMMER FUN (Dell)": "Tom and Jerry Summer Fun (Dell)",
    "TOM AND JERRY SUMMER FUN (Gold Key)": "Tom and Jerry Summer Fun (Gold Key)",
    "TOM AND JERRY WINTER CARNIVAL (Dell)": "Tom and Jerry Winter Carnival",
    "UNCLE DONALD AND HIS NEPHEWS FAMILY FUN (Dell)": "Uncle Donald and His Nephews Family Fun",
    "UNCLE SCROOGE AND DONALD DUCK (Gold Key)": "Uncle Scrooge and Donald Duck",
}

# What the Reader numbers the giveaways that had no number printed on them. The Firestone
# giveaways go by the last two figures of the year.
_NUMBERS_OF_UNNUMBERED: Final[dict[Issues, int]] = {Issues.MC: 4, Issues.KI: 2}


@dataclass(frozen=True, slots=True)
class IssueKey:
    """An issue's key and what it is made of.

    Attributes:
        key: The key: "WDCS 31".
        series: The full name of the comic: "Comics and Stories".
        number: Its number, or None where none was printed on it.

    """

    key: str
    series: str
    number: int | None


def _get_bibliography_key(series: BibSeries, issue: BibIssue) -> IssueKey:
    if issue.issue_name is None or issue.issue_name == Issues.USA:
        name = _SERIES_WITH_NO_CODE[series.h1_name]
        return IssueKey(f"{name} {issue.issue_number}", name, issue.issue_number)

    code, name = SHORT_ISSUE_NAME[issue.issue_name], ISSUE_NAME[issue.issue_name]
    if issue.issue_number >= 0:
        return IssueKey(f"{code} {issue.issue_number}", name, issue.issue_number)
    if issue.issue_name == Issues.FG:
        return IssueKey(f"{code} {issue.issue_year % 100}", name, None)
    return IssueKey(f"{code} {_NUMBERS_OF_UNNUMBERED[issue.issue_name]}", name, None)


def iter_bibliography_issues() -> Iterator[tuple[IssueKey, BibIssue]]:
    """Yield each issue the bibliography lists, and its key."""
    for series in BIBLIOGRAPHY:
        for issue in series.issues:
            yield _get_bibliography_key(series, issue), issue


def get_unlisted_issue(title: Titles) -> IssueKey | None:
    """Return the issue a title was first printed in, if the bibliography does not list it.

    Args:
        title: The title.

    Returns:
        The issue: later than Barrier's book, for the two versions of the Pied Piper story.
        None for a title the bibliography has, one that is no comic, and a rejected story.

    """
    if (
        title in TITLE_TO_BIB_ENTRY
        or title in NEVER_IN_THEIR_ISSUE
        or title in NON_COMIC_TITLES
        or title in SYNTHETIC_TITLES
    ):
        return None
    info = BARKS_TITLE_INFO[title]
    return IssueKey(info.get_short_issue_title(), info.get_issue_name(), info.issue_number)


def get_issue_of_each_title() -> dict[Titles, str]:
    """Return the key of the issue each title was first printed in, for those with one."""
    keys = {
        entry.title: key.key
        for key, issue in iter_bibliography_issues()
        for entry in issue.entries
        if entry.title is not None
    }
    for title in Titles:
        if (unlisted := get_unlisted_issue(title)) is not None:
            keys[title] = unlisted.key
    return keys
