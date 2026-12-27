"""Which picture each character has on the wall of characters, and how it is cut.

The wall (``docs/plans/character-wall.md``) is one tile for each character Barks drew, cut
round the character. This module ranks the panels a character could be cut from, reads the
two files that say which was taken and with what box, and works out the box that is cut. It
reads no index, no image and no OCR file: that is for ``generate_character_tiles.py``.

* **The proposals** (``character_tile_boxes.txt``) were read off sheets of the ranked panels
  by a vision pass: for each character the best panel, and the box that has to be in the
  tile. Some of the drawing round it is added, clear of the balloons (``tile_crop``).
* **The choices** (``character_tile_choices.txt``) are made by hand and overrule them. Their
  box is cut as it stands. One can also name a picture of the maintainer's own, which is the
  tile in place of anything cut (``read_own_pictures``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, NamedTuple

from barks_fantagraphics.comics_consts import BARKS_ROOT_DIR
from sound_effect_tiles import Box, ChoicesError, Place

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping

BOXES_FILE: Final = Path(__file__).with_name("character_tile_boxes.txt")
CHOICES_FILE: Final = Path(__file__).with_name("character_tile_choices.txt")
# Where the maintainer's own pictures are, beside the volumes' trees.
OWN_PICTURES_DIR: Final = BARKS_ROOT_DIR / "Character Tiles"
_DROP: Final = "drop"
_NOTE: Final = "#"
_LINE: Final = re.compile(
    r"(\d+)/(\d+)/(\d+)(?:\s*@\s*(\d{1,3})\s+(\d{1,3})\s+(\d{1,3})\s+(\d{1,3}))?"
)
_OWN: Final = re.compile(r"(?:(.*\S)\s+with\s+)?([^/\\]+\.(?:png|jpe?g|webp))", re.IGNORECASE)

_WHOLE: Final = 100
# No box is narrower or lower than this many hundredths of its panel.
_MIN_SIDE: Final = 5
# A tile's width over its height: a proposed box is widened, or made taller, to be in these.
MIN_ASPECT: Final = 0.7
MAX_ASPECT: Final = 1.5
# What is added round a proposed box, as a part of its longer side.
_MARGIN: Final = 0.05
# A balloon is this much bigger all round than its words, in the pixels of a page 2200 wide.
_BALLOON: Final = 24
# How far inside its panel's box a tile stays, clear of the border's line.
_BORDER: Final = 8

# A panel with this many pixels is big enough: more is a long shot as often as not.
_BIG_ENOUGH: Final = 700_000
_WIDE: Final = 1.9


class Crop(NamedTuple):
    """The part of a panel a tile is cut from, in hundredths of the panel."""

    left: int
    top: int
    right: int
    foot: int

    def __str__(self) -> str:
        """Return it as the two files write it."""
        return f"{self.left} {self.top} {self.right} {self.foot}"

    def box_in(self, panel: Box) -> Box:
        """Return the rectangle of the page it is, inside the panel's border."""
        inside = _inside(panel)
        return Box(
            panel.x0 + round(self.left * panel.width / _WHOLE),
            panel.y0 + round(self.top * panel.height / _WHOLE),
            panel.x0 + round(self.right * panel.width / _WHOLE),
            panel.y0 + round(self.foot * panel.height / _WHOLE),
        ).overlap(inside)


WHOLE_PANEL: Final = Crop(0, 0, _WHOLE, _WHOLE)


class Picture(NamedTuple):
    """The panel a character's tile is from, and its box: None where none is given."""

    place: Place
    crop: Crop | None = None

    def __str__(self) -> str:
        """Return it as the two files write it."""
        return f"{self.place} @ {self.crop}" if self.crop else str(self.place)


@dataclass(frozen=True, slots=True)
class Sighting:
    """One panel a character may be seen in.

    Args:
        title: The story, as the index names it.
        story_page: The page of the story it is on, as the index numbers it.
        place: Where in the volumes it is.
        panel: The rectangle round the panel.
        texts: The rectangle round each balloon's or caption's words in it.
        lines: What the character says in it: nothing, for a panel of a page the
            character is only marked on.
        is_placed: Whether a balloon's tail, or there being nobody else, says which
            figure is the character.
        others: Who else speaks in it.

    """

    title: str
    story_page: str
    place: Place
    panel: Box
    texts: tuple[Box, ...] = ()
    lines: tuple[str, ...] = ()
    is_placed: bool = False
    others: tuple[str, ...] = ()

    @property
    def score(self) -> float:
        """Return how likely it is to have a good tile: the higher the better."""
        panel = self.panel
        lettered = sum(text.overlap(panel).area for text in self.texts) / max(panel.area, 1)
        score = 3.0 * self.is_placed - 1.5 * len(self.others) - 4 * lettered
        score += 2 * min(panel.area / _BIG_ENOUGH, 1)
        if panel.width > _WIDE * panel.height:
            score -= 2
        return score


def ranked(sightings: Iterable[Sighting], *, one_a_story: bool = False) -> list[Sighting]:
    """Return the panels a character may be cut from, the best first.

    Args:
        sightings: The panels, each once.
        one_a_story: Whether to have only the best of each story, for a character in many.

    Returns:
        Those the character speaks in by their score. Those of a page the character is only
        marked on come after, as they are on the page: which has them is not known.

    """
    best = sorted(
        sightings, key=lambda one: (not one.lines, -one.score * bool(one.lines), one.place)
    )
    if not one_a_story:
        return best
    of_story: dict[str, Sighting] = {}
    for one in best:
        of_story.setdefault(one.title, one)
    return list(of_story.values())


def read_pictures(text: str) -> dict[str, Picture | None]:
    """Read the proposals, or the choices made by hand: they are written alike.

    Args:
        text: The file's text.

    Returns:
        Each character of it, with the picture, or None for one with no tile. One that has
        only a picture of the maintainer's own is not there: its panel is the proposed one.

    Raises:
        ChoicesError: A line is not a name, "=", and a picture or "drop", a box is too
            small or not in its panel, or a name is there twice.

    """
    pictures: dict[str, Picture | None] = {}
    names = set()
    for number, entry in _entries(text):
        name, _, value = (part.strip() for part in entry.partition("="))
        own = _OWN.fullmatch(value)
        panel = own[1] if own else value
        found = _LINE.fullmatch(panel or "")
        if not name or not (found or value == _DROP or (own and panel is None)):
            msg = (
                f'Line {number} is not "NAME = volume/page/panel", with or without '
                f'"@ left top right foot" and "with picture.png", "NAME = picture.png" or '
                f'"NAME = drop": "{entry}".'
            )
            raise ChoicesError(msg)
        if name in names:
            msg = f'Line {number} is a second one for "{name}".'
            raise ChoicesError(msg)
        names.add(name)
        if found:
            pictures[name] = _picture(found, number)
        elif value == _DROP:
            pictures[name] = None
    return pictures


def read_own_pictures(text: str) -> dict[str, str]:
    """Return the characters whose tile is a picture of the maintainer's own.

    Args:
        text: The text of a file that ``read_pictures`` reads.

    Returns:
        Each, and the name of the picture in ``OWN_PICTURES_DIR``.

    """
    own = {}
    for _number, entry in _entries(text):
        name, _, value = (part.strip() for part in entry.partition("="))
        if found := _OWN.fullmatch(value):
            own[name] = found[2]
    return own


def _entries(text: str) -> Iterator[tuple[int, str]]:
    """Yield the lines that say something, by their number and with no note."""
    for number, line in enumerate(text.splitlines(), start=1):
        if entry := line.partition(_NOTE)[0].strip():
            yield number, entry


def read_notes(text: str) -> dict[str, str]:
    """Return the doubts about the pictures of a file: what follows a "#" on a line.

    Args:
        text: The text of a file that ``read_pictures`` reads.

    Returns:
        Each character with a doubt, and the doubt.

    """
    notes = {}
    for line in text.splitlines():
        entry, _, note = line.partition(_NOTE)
        if entry.strip() and note.strip():
            notes[entry.partition("=")[0].strip()] = note.strip()
    return notes


def _picture(found: re.Match[str], number: int) -> Picture:
    """Return the picture of a line, whose box has to be a box."""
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


def check_names(pictures: Mapping[str, object], names: Iterable[str], file: Path) -> None:
    """Check that every name of a file is a character of the wall.

    Args:
        pictures: What the file has, by name.
        names: The wall's characters.
        file: The file, to name it.

    Raises:
        ChoicesError: A name is of no character.

    """
    if strangers := sorted(set(pictures) - set(names)):
        msg = f"{file.name} has names that are no character's: {', '.join(strangers)}."
        raise ChoicesError(msg)


def picture_of(
    name: str, proposed: Picture | None, choices: Mapping[str, Picture | None]
) -> Picture | None:
    """Return the picture a character's tile is cut from.

    Args:
        name: The character.
        proposed: The proposed one, with the box as it is cut (``tile_crop``), if there is one.
        choices: The choices made by hand, as ``read_pictures``.

    Returns:
        The picture, or None for no tile. A panel chosen with no box has the proposed box if
        that is of the same panel, and is cut whole if not.

    """
    if name not in choices:
        return proposed
    choice = choices[name]
    if choice is None or choice.crop is not None:
        return choice
    if proposed is not None and proposed.place == choice.place:
        return proposed
    return Picture(choice.place, WHOLE_PANEL)


def tile_crop(crop: Crop, panel: Box, texts: Iterable[Box]) -> Crop:
    """Return a proposed box as it is cut: with a margin, and of a tile's shape.

    Args:
        crop: The box that has to be in the tile.
        panel: The rectangle round its panel.
        texts: The rectangle round each balloon's or caption's words.

    Returns:
        The box, grown on each side as far as the nearest balloon and no further than the
        panel. A box too narrow or too low for a tile grows toward the balloons if it
        has to.

    """
    inside = _inside(panel)
    balloons = [
        Box(text.x0 - _BALLOON, text.y0 - _BALLOON, text.x1 + _BALLOON, text.y1 + _BALLOON)
        for text in texts
    ]
    box = crop.box_in(panel)
    margin = round(_MARGIN * max(box.width, box.height))
    for side in range(4):
        box = _grown(box, side, margin, inside, balloons)

    for clear_of in (balloons, []):
        for sides, short in (
            ((0, 2), round(MIN_ASPECT * box.height) - box.width),
            ((1, 3), round(box.width / MAX_ASPECT) - box.height),
        ):
            box = _stretched(box, sides, short, inside, clear_of)

    return Crop(
        round((box.x0 - panel.x0) * _WHOLE / panel.width),
        round((box.y0 - panel.y0) * _WHOLE / panel.height),
        round((box.x1 - panel.x0) * _WHOLE / panel.width),
        round((box.y1 - panel.y0) * _WHOLE / panel.height),
    )


def _inside(panel: Box) -> Box:
    """Return a panel's rectangle without its border."""
    return Box(panel.x0 + _BORDER, panel.y0 + _BORDER, panel.x1 - _BORDER, panel.y1 - _BORDER)


def _stretched(
    box: Box, sides: tuple[int, int], short: int, inside: Box, clear_of: Iterable[Box]
) -> Box:
    """Return a box grown by ``short`` over two opposite sides, evenly if there is room."""
    if short <= 0:
        return box
    clear_of = list(clear_of)
    size = _length(box, sides)
    first, second = sides
    box = _grown(box, first, short // 2, inside, clear_of)
    box = _grown(box, second, short - (_length(box, sides) - size), inside, clear_of)
    return _grown(box, first, short - (_length(box, sides) - size), inside, clear_of)


def _length(box: Box, sides: tuple[int, int]) -> int:
    """Return how far apart two opposite sides of a box are."""
    return box[sides[1]] - box[sides[0]]


def _grown(box: Box, side: int, amount: int, inside: Box, clear_of: Iterable[Box]) -> Box:
    """Return a box with one side moved out, and stopped by a bound or by what is in the way.

    Args:
        box: The box.
        side: Which side: 0 to 3, as a ``Box`` has them.
        amount: How far to move it.
        inside: What the box has to stay in.
        clear_of: What it is to stop at. One the side is in already does not stop it.

    Returns:
        The box, never smaller.

    """
    if amount <= 0:
        return box
    is_first = side < 2  # noqa: PLR2004 - the left or the top, that move down in number
    edge = box[side]
    if is_first:
        moved = max(edge - amount, min(inside[side], edge))
    else:
        moved = min(edge + amount, max(inside[side], edge))
    added = Box(
        *(edge if i == (side + 2) % 4 else moved if i == side else box[i] for i in range(4))
    )
    for other in clear_of:
        if not other.overlap(added).area:
            continue
        near = other[(side + 2) % 4]
        if is_first and near <= edge:
            moved = max(moved, near)
        elif not is_first and near >= edge:
            moved = min(moved, near)
    return Box(*(moved if i == side else box[i] for i in range(4)))
