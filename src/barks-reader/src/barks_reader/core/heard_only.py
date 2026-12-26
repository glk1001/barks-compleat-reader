"""What a story's row says when a character it is listed under is heard in it, not drawn."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from barks_fantagraphics.barks_tags import BARKS_HEARD_ONLY

if TYPE_CHECKING:
    from collections.abc import Sequence

    from barks_fantagraphics.barks_tags import Tags
    from barks_fantagraphics.barks_titles import Titles

HEARD_ONLY: Final = "heard only"


def heard_only_note(tags: Sequence[Tags], title: Titles) -> str:
    """Return what a story's row says of the characters it is listed under that are only heard.

    Daisy on the telephone in *Singapore Joe* is tagged, but drawn nowhere in it.

    Args:
        tags: The tags the story is listed under: one for a tag's list, or those picked.
        title: The story.

    Returns:
        "heard only" when the one tag is heard only in the story; with several, the
        names of those heard only, "heard only: Daisy Duck"; else "".

    """
    heard = [tag for tag in tags if (tag, title) in BARKS_HEARD_ONLY]
    if not heard:
        return ""
    if len(tags) == 1:
        return HEARD_ONLY
    return f"{HEARD_ONLY}: {', '.join(tag.value for tag in heard)}"
