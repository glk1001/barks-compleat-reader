"""The hand-picked words of the slang clouds, and the finding of them in a balloon.

``slang_words.txt``, beside this file, is the list: the slang, the exclamations and the
made-up words, each with the forms it is lettered in. It is a text file so that it can be
read and edited as one. This module reads it, and finds its words; how each is weighed is
for ``word_cloud_weights.py``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

SLANG_WORDS_FILE: Final = Path(__file__).with_name("slang_words.txt")
SLANG_SECTION: Final = "slang"
EXCLAMATIONS_SECTION: Final = "exclamations"
MADE_UP_SECTION: Final = "made-up words"
_SECTIONS: Final = (SLANG_SECTION, EXCLAMATIONS_SECTION, MADE_UP_SECTION)
_SHOUTED: Final = "!"  # ends a form that counts only as an exclamation by itself

# What a space in a form may be in a balloon: "OH, BOY", "OH BOY" and "WISE-GUY". A
# hyphen in a form is only a hyphen: "no-good" is not "IT'S NO GOOD".
_BETWEEN_WORDS: Final = r"(?:[,!]*\s+|-)"
# A form is whole words, and no part of a hyphened one or of a stammer: "G-GUY". The
# possessive of one is it: "THAT GUY'S".
_BEFORE: Final = r"(?<![\w'])(?<!\w-)"
_AFTER: Final = r"(?!\w|-\w)"
# An exclamation by itself starts the balloon, or follows a stop or another exclamation,
# and has a "!" or a comma after it, or the balloon's end.
_BEFORE_SHOUTED: Final = r"""(?:(?<=[.!?…—*"♪])|(?<=[.!?…—*"♪]\s)|(?<=\b(?:oh|ah|aw|ow)[,!]\s)|^)"""
_AFTER_SHOUTED: Final = r"(?=!|,|$)"


class SlangWordsError(ValueError):
    """The word list has a line that cannot be read, or a form in two places."""


def _key(form: str) -> str:
    """Return a form, or a match of one, with single spaces for what is between its words."""
    return re.sub(_BETWEEN_WORDS, " ", form)


class WordList:
    """Words to look for in a balloon, each with the forms that are counted as it."""

    def __init__(self, forms_of: Mapping[str, Sequence[str]]) -> None:
        """Make the list.

        Args:
            forms_of: Each word as the clouds show it, with its forms in lower case.

        Raises:
            SlangWordsError: A form is given twice.

        """
        self._word_of: dict[str, str] = {}
        plain: list[str] = []
        shouted: list[str] = []
        for word, forms in forms_of.items():
            for form in forms:
                bare = form.removesuffix(_SHOUTED)
                key = _key(bare)
                if key in self._word_of:
                    msg = f'"{form}" is counted as "{self._word_of[key]}" and as "{word}".'
                    raise SlangWordsError(msg)
                self._word_of[key] = word
                (shouted if form.endswith(_SHOUTED) else plain).append(bare)
        self._pattern = re.compile(
            f"{_BEFORE}(?:{_any_of(plain)}){_AFTER}"
            f"|{_BEFORE_SHOUTED}(?:{_any_of(shouted)}){_AFTER_SHOUTED}"
        )

    @property
    def words(self) -> frozenset[str]:
        """Return the words as the clouds show them."""
        return frozenset(self._word_of.values())

    def find_in(self, text: str) -> list[str]:
        """Return the words of the list in a balloon's text, in order, as often as they are.

        Args:
            text: The balloon's plain text.

        Returns:
            The words, and not the forms they are lettered in: "GUYS" is "guy".

        """
        balloon = text.lower().replace("\u2019", "'")
        return [self._word_of[_key(match[0])] for match in self._pattern.finditer(balloon)]


def _any_of(forms: Iterable[str]) -> str:
    """Return a pattern of any of the forms, the longer of two tried before the shorter."""
    longest_first = sorted(forms, key=lambda form: (-len(form), form))
    if not longest_first:
        return r"(?!)"  # nothing is any of none
    return "|".join(
        _BETWEEN_WORDS.join(re.escape(word) for word in form.split(" ")) for form in longest_first
    )


def read_slang_words(path: Path = SLANG_WORDS_FILE) -> dict[str, dict[str, list[str]]]:
    """Read the word list.

    Args:
        path: The list: see the head of ``slang_words.txt`` for its form.

    Returns:
        For each section, its words, each with its forms in lower case.

    Raises:
        SlangWordsError: A word is before any section, in a section not known or in
            one twice; or a section has none.

    """
    sections: dict[str, dict[str, list[str]]] = {name: {} for name in _SECTIONS}
    section: dict[str, list[str]] | None = None
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if entry.startswith("["):
            section = sections.get(entry.strip("[]"))
            if section is None:
                msg = f"{path.name}, line {number}: no such section as {entry}."
                raise SlangWordsError(msg)
            continue
        word, _colon, forms = entry.partition(":")
        if section is None or word in section:
            where = "in no section" if section is None else "there already"
            msg = f'{path.name}, line {number}: "{word}" is {where}.'
            raise SlangWordsError(msg)
        section[word] = [form.strip().lower() for form in (forms or word).split(",")]
    empty = [name for name, words in sections.items() if not words]
    if empty:
        msg = f"{path.name} has no words in: {', '.join(empty)}."
        raise SlangWordsError(msg)
    return sections
