"""Turn the modules' values into cells: an unknown is empty, and no enum number gets out."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from enum import Enum

_KIVY_TO_HTML = {
    "[b]": "<b>",
    "[/b]": "</b>",
    "[i]": "<i>",
    "[/i]": "</i>",
    "&bl;": "[",
    "&br;": "]",
    "&amp;": "&",
}
_KIVY_MARKUP = re.compile("|".join(map(re.escape, _KIVY_TO_HTML)))
_HTML_TAG = re.compile(r"<[^>]+>")


def get_partial_date(year: int, month: int = -1, day: int = -1) -> str | None:
    """Return a date as far as it is known, in a form that sorts by time.

    Args:
        year: The year, or less than 1 where it is not known.
        month: The month, likewise.
        day: The day, likewise.

    Returns:
        "1942-10-21", "1950-11" or "1947"; None when not even the year is known.

    """
    if year < 1:
        return None
    if month < 1:
        return f"{year:04d}"
    if day < 1:
        return f"{year:04d}-{month:02d}"
    return f"{year:04d}-{month:02d}-{day:02d}"


def get_words(member: Enum) -> str:
    """Return an enum member's name in words: "art only" for ``ART_ONLY``."""
    return member.name.replace("_", " ").lower()


def get_html_from_kivy_markup(text: str) -> str:
    """Return text in the Reader's markup with HTML tags and plain square brackets."""
    return _KIVY_MARKUP.sub(lambda match: _KIVY_TO_HTML[match[0]], text)


def strip_html_tags(text: str) -> str:
    """Return text without its HTML tags."""
    return _HTML_TAG.sub("", text)
