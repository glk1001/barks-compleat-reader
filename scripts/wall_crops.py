"""Where a wall's tile is cut from: a panel, and a box in hundredths of it.

The files of the walls of characters and of signs, made by hand, say it alike::

    9/152/8 @ 8 5 58 76

That is the volume, the page and the panel, and the left, top, right and foot of the box. In
hundredths, a box holds for a page scanned at another size. What follows a "#" is a note.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final, NamedTuple, Self

from sound_effect_tiles import Box, ChoicesError, Place

if TYPE_CHECKING:
    from collections.abc import Iterator

_NOTE: Final = "#"
_PICTURE: Final = re.compile(
    r"(\d+)/(\d+)/(\d+)(?:\s*@\s*(\d{1,3})\s+(\d{1,3})\s+(\d{1,3})\s+(\d{1,3}))?"
)
_WHOLE: Final = 100
# No box is narrower or lower than this many hundredths of its panel.
_MIN_SIDE: Final = 5
# How far inside its panel's box a tile stays, clear of the border's line.
_BORDER: Final = 8


class Crop(NamedTuple):
    """The part of a panel a tile is cut from, in hundredths of the panel."""

    left: int
    top: int
    right: int
    foot: int

    def __str__(self) -> str:
        """Return it as the walls' files write it."""
        return f"{self.left} {self.top} {self.right} {self.foot}"

    @classmethod
    def of(cls, box: Box, panel: Box) -> Self:
        """Return the part of a panel that a rectangle of the page is.

        What breaks out of the panel is left off, as no line of the walls' files can say it.
        """
        box = box.overlap(panel)
        return cls(
            round((box.x0 - panel.x0) * _WHOLE / panel.width),
            round((box.y0 - panel.y0) * _WHOLE / panel.height),
            round((box.x1 - panel.x0) * _WHOLE / panel.width),
            round((box.y1 - panel.y0) * _WHOLE / panel.height),
        )

    def box_in(self, panel: Box) -> Box:
        """Return the rectangle of the page it is, inside the panel's border."""
        return Box(
            panel.x0 + round(self.left * panel.width / _WHOLE),
            panel.y0 + round(self.top * panel.height / _WHOLE),
            panel.x0 + round(self.right * panel.width / _WHOLE),
            panel.y0 + round(self.foot * panel.height / _WHOLE),
        ).overlap(inside_border(panel))


WHOLE_PANEL: Final = Crop(0, 0, _WHOLE, _WHOLE)


class Picture(NamedTuple):
    """The panel a tile is from, and its box: None where none is given."""

    place: Place
    crop: Crop | None = None

    def __str__(self) -> str:
        """Return it as the walls' files write it."""
        return f"{self.place} @ {self.crop}" if self.crop else str(self.place)


def inside_border(panel: Box) -> Box:
    """Return a panel's rectangle without its border."""
    return Box(panel.x0 + _BORDER, panel.y0 + _BORDER, panel.x1 - _BORDER, panel.y1 - _BORDER)


def read_picture(text: str, number: int) -> Picture | None:
    """Read a panel, with or without a box.

    Args:
        text: What a line has for its picture.
        number: The line's number, to name it.

    Returns:
        The picture, or None if the text is something else.

    Raises:
        ChoicesError: The box is too small, or not in its panel.

    """
    found = _PICTURE.fullmatch(text)
    if found is None:
        return None
    place = Place(int(found[1]), found[2], int(found[3]))
    if found[4] is None:
        return Picture(place)
    crop = Crop(*(int(found[part]) for part in range(4, 8)))
    is_wide = crop.left + _MIN_SIDE <= crop.right <= _WHOLE
    is_tall = crop.top + _MIN_SIDE <= crop.foot <= _WHOLE
    if not (is_wide and is_tall):
        msg = f"Line {number} has a box that is too small, or not in its panel: {crop}."
        raise ChoicesError(msg)
    return Picture(place, crop)


def entries(text: str) -> Iterator[tuple[int, str, str]]:
    """Yield the lines of a file that say something.

    Args:
        text: The file's text.

    Yields:
        Each line's number, what it says, and its note: "" for none.

    """
    for number, line in enumerate(text.splitlines(), start=1):
        entry, _, note = line.partition(_NOTE)
        if entry.strip():
            yield number, entry.strip(), note.strip()
