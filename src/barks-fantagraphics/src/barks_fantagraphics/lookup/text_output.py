"""What ``barks`` prints for a person. Columns are never cut, so that grep finds whole titles."""

from __future__ import annotations

import re
import textwrap
from collections import Counter
from typing import TYPE_CHECKING, Final

from barks_fantagraphics.data_export.values import strip_html_tags

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from .facts import Facts

_TITLE_HEADINGS: Final = (
    "#",
    "Title",
    "Kind",
    "Issue",
    "Published",
    "Submitted",
    "Vol",
    "Pages",
    "Paid",
    "Accepted",
)
_SPLASH_HEADINGS: Final = ("Vol", "Image", "Title", "Issue", "Page", "Splash")

_UNKNOWN: Final = "-"
_GUESS: Final = "?"
_LABEL_WIDTH: Final = 14
_LINE_WIDTH: Final = 100
_PLURALS: Final = {"story": "stories"}


def _count(number: int, noun: str) -> str:
    return f"{number:,} {noun if number == 1 else _PLURALS.get(noun, f'{noun}s')}"


def _get_money(amount: float | None) -> str:
    return _UNKNOWN if amount is None else f"${amount:,.2f}"


def _get_submitted(facts: Facts) -> str:
    return (facts["submitted"] or _UNKNOWN) + (_GUESS if facts["submitted_is_guess"] else "")


def _get_table(headings: Sequence[str], rows: Sequence[Sequence[str]], to_right: set[str]) -> str:
    """Return rows in columns, those of the headings in ``to_right`` lined up on the right."""
    widths = [max(map(len, column)) for column in zip(headings, *rows, strict=True)]
    lines = [
        "  ".join(
            cell.rjust(width) if heading in to_right else cell.ljust(width)
            for heading, cell, width in zip(headings, row, widths, strict=True)
        ).rstrip()
        for row in (headings, *rows)
    ]
    return "\n".join(lines)


def get_titles_text(titles: Sequence[Facts]) -> str:
    """Return a list of titles as a table, with a count of them and their pages under it."""
    rows = [
        [
            str(facts["number"]),
            facts["display_title"],
            facts["kind"],
            facts["issue"] or _UNKNOWN,
            facts["issue_date"] or _UNKNOWN,
            _get_submitted(facts),
            str(facts["volume"] or _UNKNOWN),
            str(facts["pages"] or _UNKNOWN),
            _get_money(facts["payment"]),
            facts["accepted"] or _UNKNOWN,
        ]
        for facts in titles
    ]
    lines = [_get_table(_TITLE_HEADINGS, rows, {"#", "Vol", "Pages", "Paid"}), ""]
    lines.append(_get_total(titles))
    if any(facts["submitted_is_guess"] for facts in titles):
        lines.append(f"{_GUESS} Nobody recorded the date: it is a guess.")
    return "\n".join(lines)


def _get_total(titles: Sequence[Facts]) -> str:
    counts = Counter(facts["kind"] for facts in titles)
    pages: Counter[str] = Counter()
    for facts in titles:
        pages[facts["kind"]] += facts["pages"] or 0
    total = f"{_count(len(titles), 'title')}, {_count(pages.total(), 'page')}"
    if len(counts) == 1:
        return total
    parts = (
        f"{_count(count, kind)} ({_count(pages[kind], 'page')})"
        for kind, count in counts.most_common()
    )
    return f"{total}: {', '.join(parts)}"


def _get_ranges(images: Sequence[str]) -> str:
    """Return scans' numbers with each run of them as one: "041-050, 053"."""
    runs: list[list[str]] = []
    for image in images:
        if runs and int(image) == int(runs[-1][-1]) + 1:
            runs[-1].append(image)
        else:
            runs.append([image])
    return ", ".join(run[0] if len(run) == 1 else f"{run[0]}-{run[-1]}" for run in runs)


def _get_labelled(pairs: Iterator[tuple[str, str]]) -> str:
    """Return facts one to a line, each after its label; those with none are left out."""
    return "\n".join(
        textwrap.fill(
            text,
            _LINE_WIDTH,
            initial_indent=f"  {label:<{_LABEL_WIDTH}}",
            subsequent_indent=" " * (_LABEL_WIDTH + 2),
            break_long_words=False,
            break_on_hyphens=False,
        )
        for label, text in pairs
        if text
    )


def _get_tag_text(tag: Facts) -> str:
    role = f" as {tag['role_name']}" if tag["role_name"] else ""
    pages = f" (p. {', '.join(tag['pages'])})" if tag["pages"] else ""
    return f"{tag['tag']}{role}{pages}"


def _iter_title_lines(facts: Facts) -> Iterator[tuple[str, str]]:
    whose = "" if facts["is_barks_title"] else ", with a title others gave it"
    yield "Kind", f"{facts['kind']}{whose if facts['kind'] != 'cover' else ''}"
    yield "Illustrates", facts["illustrates"] or ""
    if facts["issue"]:
        issue = ", ".join(filter(None, (facts["issue_series"], facts["issue_date"])))
        yield "Issue", f"{facts['issue']} ({issue})"
    if facts["submitted"]:
        guess = ", a guess: nobody recorded it" if facts["submitted_is_guess"] else ""
        yield "Submitted", f"{facts['submitted']}{guess}"
    yield "Barks's part", facts["barks_role"] or ""
    if facts["payment"] is not None:
        pages = _count(facts["payment_pages"], "page")
        accepted = f", accepted {facts['accepted']}" if facts["accepted"] else ""
        yield "Paid", f"{_get_money(facts['payment'])} for {pages}{accepted}"
    if facts["volume"]:
        yield "Volume", f"{facts['volume']}, {facts['volume_name']}"
        yield "Pages", f"{len(facts['images'])}: {_get_ranges(facts['images'])}"
    else:
        yield "Volume", "in none"
    yield "Series", facts["series"] or ""
    yield "Colorist", facts["colorist"] or ""
    yield "Covers", ", ".join(facts["covers"])
    yield "Tags", "; ".join(map(_get_tag_text, facts["tags"]))
    yield "Note", re.sub(r"\s+", " ", strip_html_tags(facts["note"] or ""))


def get_title_text(facts: Facts) -> str:
    """Return what is known of a title, a line for each fact."""
    return f"{facts['display_title']}\n{_get_labelled(_iter_title_lines(facts))}"


def _iter_page_lines(page: Facts) -> Iterator[tuple[str, str]]:
    issue = f" [{page['issue']}]" if page["issue"] else ""
    yield "Title", f"{page['display_title']}{issue}"
    if page["story_page"]:
        yield "Page", f"{page['story_page']} of {page['title_pages']} ({page['type']})"
    else:
        yield "Page", page["type"]
    yield "In the issue", f"page {page['issue_page']}" if page["issue_page"] else ""
    yield "Printed page", page["printed_page"] or ""


def get_page_text(page: Facts, image_file: str | None) -> str:
    """Return what is known of a page, a line for each fact."""
    heading = f"Volume {page['volume']}, page {page['image']}"
    # Never broken over two lines, so that it can be copied.
    image = f"  {'Image':<{_LABEL_WIDTH}}{image_file or 'not on this machine'}"
    return f"{heading}\n{_get_labelled(_iter_page_lines(page))}\n{image}"


def get_splashes_text(splashes: Sequence[Facts]) -> str:
    """Return splash pages as a table, with a count of them under it."""
    rows = [
        [
            str(page["volume"]),
            page["image"],
            page["display_title"],
            page["issue"] or _UNKNOWN,
            page["story_page"],
            page["splash"],
        ]
        for page in splashes
    ]
    table = _get_table(_SPLASH_HEADINGS, rows, {"Vol", "Page"})
    titles = len({page["title"] for page in splashes})
    return f"{table}\n\n{_count(len(splashes), 'splash page')} in {_count(titles, 'title')}"
