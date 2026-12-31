"""The shape of `BARKS_EXTRA_INFO`: a note for a title, in the markup the reader shows.

The reader's own tests render every note; these hold what this package can say of them
without the reader, so the table is guarded where it lives. The rest are of the text file
the notes are read from.
"""

from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING

import pytest
from barks_fantagraphics.barks_extra_info import BARKS_EXTRA_INFO, read_extra_info
from barks_fantagraphics.barks_titles import Titles

if TYPE_CHECKING:
    from pathlib import Path

_TAG = re.compile(r"\[(/?)([bi])\]")


def test_there_are_notes() -> None:
    # Guards the parametrize source below against collecting nothing.
    assert BARKS_EXTRA_INFO


def test_every_key_is_a_title() -> None:
    assert [key for key in BARKS_EXTRA_INFO if not isinstance(key, Titles)] == []


@pytest.mark.parametrize("title", list(BARKS_EXTRA_INFO), ids=lambda t: t.name)
def test_a_note_is_text_with_no_stray_space_around_it(title: Titles) -> None:
    note = BARKS_EXTRA_INFO[title]
    assert note
    assert note == note.strip()


@pytest.mark.parametrize("title", list(BARKS_EXTRA_INFO), ids=lambda t: t.name)
def test_a_note_closes_each_bold_and_italic_it_opens(title: Titles) -> None:
    is_open = {"b": False, "i": False}
    for closing, tag in _TAG.findall(BARKS_EXTRA_INFO[title]):
        # An opening tag must find its kind closed, and a closing tag find it open.
        assert is_open[tag] is bool(closing), f"[{closing}{tag}] out of turn"
        is_open[tag] = not closing
    assert is_open == {"b": False, "i": False}


def test_the_notes_are_as_they_were_in_python() -> None:
    """The move to the text file changed nothing: not a note, nor their order.

    The digest is of the table as it was when it was Python. Delete this test with the first
    change to a note: it has then done its work.
    """
    notes = [(title.name, note) for title, note in BARKS_EXTRA_INFO.items()]
    digest = hashlib.sha256(repr(notes).encode()).hexdigest()
    assert digest == "7cceb0f3dae12aec29c375f99987cd14db960fed23d359276b404562fe479587"


def _write(tmp_path: Path, text: str) -> Path:
    file = tmp_path / "notes.md"
    file.write_text(text, encoding="utf-8")
    return file


def test_paragraphs_and_line_breaks_are_kept_and_comments_are_not(tmp_path: Path) -> None:
    file = _write(
        tmp_path,
        """<!-- How to write one. -->

# The Victory Garden

One.
Still one.

<!-- Left out. -->

#2 was his first <!-- this stays -->

# Good Deeds
Two.
""",
    )
    assert list(read_extra_info(file).items()) == [
        (
            Titles.VICTORY_GARDEN_THE,
            "One.\nStill one.\n\n#2 was his first <!-- this stays -->",
        ),
        (Titles.GOOD_DEEDS, "Two."),
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("# Good Deeds\n\nA note.\n\n# Good Deed\n", 'line 5: "Good Deed" is not a title'),
        ("# Good Deeds\n\nA.\n\n# Good Deeds\n\nB.\n", "line 5: .* already has a note, at line 1"),
        ("# Good Deeds\n\n<!-- To do. -->\n", "line 1: this title has no note"),
        ("\nA note.\n\n# Good Deeds\n", "line 2: there is text before the first title"),
    ],
)
def test_a_mistake_in_the_file_names_its_line(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        read_extra_info(_write(tmp_path, text))
