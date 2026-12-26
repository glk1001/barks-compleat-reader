"""What a story's row says of the characters it is listed under: a role, or heard only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_tags import BARKS_HEARD_ONLY, BARKS_ROLE_NAMES

if TYPE_CHECKING:
    from collections.abc import Sequence

    from barks_fantagraphics.barks_tags import Tags
    from barks_fantagraphics.barks_titles import Titles

HEARD_ONLY: Final = "heard only"


def _notes_of(tag: Tags, title: Titles) -> list[str]:
    notes = []
    if (tag, title) in BARKS_ROLE_NAMES:
        notes.append(f"as {BARKS_ROLE_NAMES[tag, title]}")
    if (tag, title) in BARKS_HEARD_ONLY:
        notes.append(HEARD_ONLY)
    return notes


def story_note(tags: Sequence[Tags], title: Titles) -> str:
    """Return what a story's row says of the characters it is listed under.

    A character may go by another name in the story, a role (Black Pete is Foxy Pete
    in *Frozen Gold*), or be heard in it but drawn nowhere (Daisy on the telephone
    in *Singapore Joe*).

    Args:
        tags: The tags the story is listed under: one for a tag's list, or those picked.
        title: The story.

    Returns:
        For the one tag, "as Foxy Pete", "heard only", or both, comma-separated; with
        several, each such tag's name before its notes, "Daisy Duck heard only",
        semicolon-separated; else "".

    """
    if len(tags) == 1:
        return ", ".join(_notes_of(tags[0], title))
    return "; ".join(
        f"{tag.value} {', '.join(notes)}" for tag in tags if (notes := _notes_of(tag, title))
    )
