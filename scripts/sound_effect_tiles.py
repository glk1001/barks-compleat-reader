"""Which picture each sound word has on the wall of sound effects, and how it is cut.

The wall (``docs/plans/sound-effects-wall.md``) is one tile for each word Barks lettered as
a noise. This module picks the tiles from the letterings it is handed, and works out the
box each is cut from. It reads no index, no image and no OCR file: that is for
``generate_sound_effect_tiles.py``.

* **A word** is as ``word_cloud_weights.sound_words`` finds it, with a letter drawn out
  three times or more cut to two: BZZZ and BZZZZZZ are both BZZ.
* **Its picture** is its biggest lettering: one where it is lettered once and alone if there
  is one, then one where it is alone but said again, and then one with other words in it.
  ``sound_effect_choices.txt`` overrules that, or leaves a word off the wall.
* **No picture is on the wall twice.** The words with the fewest letterings pick first. One
  that finds all of its own taken has no tile, and is among the ``also`` of the tile that
  has its picture.
"""
# cspell:ignore BZZZ BZZZZZZ

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, NamedTuple, Self

from word_cloud_weights import sound_words

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

CHOICES_FILE: Final = Path(__file__).with_name("sound_effect_choices.txt")
_DROP: Final = "drop"

_DRAWN_OUT: Final = re.compile(r"(.)\1{2,}")

# The page left round the lettering, in the pixels of a page some 2200 wide.
_MARGIN: Final = 28
# A tile's width over its height: a row of the wall is a few tiles and not one or ten.
MIN_ASPECT: Final = 1.0
MAX_ASPECT: Final = 2.1
# How far inside its panel's box a tile stays, clear of the border's line.
_BORDER: Final = 8
# Lettering over more of its panel than this is no better for being bigger still.
_MAX_USEFUL_SHARE: Final = 0.35
# Two tiles of a page with more than this of the smaller in both are one picture.
_SAME_PICTURE_OVERLAP: Final = 0.5
# Lettering with less than this of it in the panel it is said to be in is in some other.
_MIN_SHARE_IN_PANEL: Final = 0.5


class ChoicesError(ValueError):
    """The hand-made choices have a line that cannot be read, or followed."""


class Box(NamedTuple):
    """A rectangle of a page, in its pixels: the second corner is just outside it."""

    x0: int
    y0: int
    x1: int
    y1: int

    @classmethod
    def around(cls, corners: Iterable[Sequence[float]]) -> Self:
        """Return the upright rectangle round some lettering, from the corners the OCR gives it."""
        xs, ys = zip(*((round(x), round(y)) for x, y in corners), strict=True)
        return cls(min(xs), min(ys), max(xs), max(ys))

    @property
    def width(self) -> int:
        """Return how wide it is, or 0 for a box that is inside out."""
        return max(self.x1 - self.x0, 0)

    @property
    def height(self) -> int:
        """Return how tall it is, or 0 for a box that is inside out."""
        return max(self.y1 - self.y0, 0)

    @property
    def area(self) -> int:
        """Return how many pixels are in it."""
        return self.width * self.height

    def overlap(self, other: Box) -> Box:
        """Return what is in both boxes: a box of no area if nothing is."""
        return Box(
            max(self.x0, other.x0),
            max(self.y0, other.y0),
            min(self.x1, other.x1),
            min(self.y1, other.y1),
        )


class Place(NamedTuple):
    """Where a sound effect is: the Fantagraphics volume, the page in it, and the panel."""

    volume: int
    page: str
    panel: int

    def __str__(self) -> str:
        """Return it as the choices file writes it."""
        return f"{self.volume}/{self.page}/{self.panel}"


@dataclass(frozen=True, slots=True)
class Lettering:
    """One sound effect, as drawn on its page.

    Args:
        title: The story, as the index names it.
        story_page: The page of the story it is on, as the index numbers it.
        place: Where in the volumes it is.
        group_id: The speech group's id on the page: with the page, one effect's own name.
        words: Its words: see ``wall_words``.
        num_lettered: How many words it has with each counted as often as it is lettered:
            RAP! RAP! RAP! is three.
        box: The rectangle round the lettering.
        panel: The rectangle round its panel.

    """

    title: str
    story_page: str
    place: Place
    group_id: str
    words: tuple[str, ...]
    num_lettered: int
    box: Box
    panel: Box

    @property
    def is_in_its_panel(self) -> bool:
        """Return whether the lettering is where its panel is, for the most part."""
        return self.box.overlap(self.panel).area >= _MIN_SHARE_IN_PANEL * max(self.box.area, 1)

    @property
    def crop(self) -> Box:
        """Return the rectangle its tile is cut from."""
        return crop_box(self.box, self.panel)

    def is_same_picture_as(self, other: Lettering) -> bool:
        """Return whether its tile and another's would show the same bit of the same page."""
        if self.place[:2] != other.place[:2]:
            return False
        shared = self.crop.overlap(other.crop).area
        return shared > _SAME_PICTURE_OVERLAP * min(self.crop.area, other.crop.area)


@dataclass(frozen=True, slots=True)
class Tile:
    """One word's place on the wall.

    Args:
        word: The word.
        count: How many sound effects of the index it is in.
        lettering: The one whose picture it has.
        others: The word's other letterings, the best first.
        also: The words with no tile of their own, whose picture this is as well.

    """

    word: str
    count: int
    lettering: Lettering
    others: tuple[Lettering, ...]
    also: tuple[str, ...] = ()


def wall_words(text: str) -> tuple[str, ...]:
    """Return a sound effect's words as the wall has them, each once.

    Args:
        text: The effect's words, plain.

    Returns:
        Its words, in capitals, with no letter more than twice running.

    """
    return tuple(dict.fromkeys(_DRAWN_OUT.sub(r"\1\1", word) for word in sound_words(text)))


def wall_counts(texts: Iterable[str]) -> Counter[str]:
    """Count the sound effects each of the wall's words is in.

    Args:
        texts: Each sound effect's words, plain.

    Returns:
        Each word, with the number of effects it is in.

    """
    counts: Counter[str] = Counter()
    for text in texts:
        counts.update(wall_words(text))
    return counts


def crop_box(lettering: Box, panel: Box) -> Box:
    """Return the box a tile is cut from: the lettering, and some of the drawing round it.

    The box is widened, or made taller, to a tile's shape and then moved to be inside the
    panel, and cut to it if it is too big. Lettering that breaks out of its panel is
    kept whole.

    Args:
        lettering: The rectangle round the lettering.
        panel: The rectangle round its panel.

    Returns:
        The box, which always has all of the lettering in it.

    """
    inside = Box(
        min(panel.x0 + _BORDER, lettering.x0),
        min(panel.y0 + _BORDER, lettering.y0),
        max(panel.x1 - _BORDER, lettering.x1),
        max(panel.y1 - _BORDER, lettering.y1),
    )
    width = lettering.width + 2 * _MARGIN
    height = lettering.height + 2 * _MARGIN
    aspect = min(max(width / height, MIN_ASPECT), MAX_ASPECT)
    width = max(width, round(height * aspect))
    height = max(height, round(width / aspect))
    x0, x1 = _span(lettering.x0, lettering.x1, width, inside.x0, inside.x1)
    y0, y1 = _span(lettering.y0, lettering.y1, height, inside.y0, inside.y1)
    return Box(x0, y0, x1, y1)


def _span(start: int, end: int, length: int, lowest: int, highest: int) -> tuple[int, int]:
    """Return a stretch of ``length`` centred on another, moved and cut to be in bounds."""
    length = min(length, highest - lowest)
    first = (start + end - length) // 2
    first = min(max(first, lowest), highest - length)
    return first, first + length


def ranked(word: str, letterings: Iterable[Lettering]) -> list[Lettering]:
    """Return a word's letterings, the best for its tile first, and one for each panel.

    Args:
        word: The word.
        letterings: The sound effects it is in.

    Returns:
        Those of the word once and alone, those of it alone but said again, and those with
        other words, and the biggest first of each.
        A panel that has the word in two effects is there for the better of them.

    """

    def rank(lettering: Lettering) -> tuple[bool, bool, float, Place, str]:
        size = min(lettering.box.area, _MAX_USEFUL_SHARE * lettering.panel.area)
        with_others = lettering.words != (word,)
        said_again = lettering.num_lettered > 1
        return with_others, said_again, -size, lettering.place, lettering.group_id

    best: dict[Place, Lettering] = {}
    for lettering in sorted(letterings, key=rank):
        best.setdefault(lettering.place, lettering)
    return list(best.values())


def read_choices(text: str) -> dict[str, Place | None]:
    """Read the choices made by hand.

    Args:
        text: The choices file's text.

    Returns:
        Each word of it, with the place of its picture, or None for a word to be dropped.

    Raises:
        ChoicesError: A line is not a word, "=", and a place or "drop", or a word is
            there twice.

    """
    choices: dict[str, Place | None] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        word, equals, value = (part.strip() for part in entry.partition("="))
        place = re.fullmatch(r"(\d+)/(\d+)/(\d+)", value)
        if not (word and equals and (place or value == _DROP)):
            msg = f'Line {number} is not "WORD = volume/page/panel" or "WORD = drop": "{entry}".'
            raise ChoicesError(msg)
        if word in choices:
            msg = f'Line {number} is a second choice for "{word}".'
            raise ChoicesError(msg)
        choices[word] = Place(int(place[1]), place[2], int(place[3])) if place else None
    return choices


def pick_tiles(
    letterings: Sequence[Lettering],
    counts: Mapping[str, int],
    choices: Mapping[str, Place | None],
) -> list[Tile]:
    """Pick the wall's tiles.

    Args:
        letterings: Every sound effect there is a picture of.
        counts: How many sound effects of the index each word is in, as ``wall_counts``.
        choices: The choices made by hand, as ``read_choices``.

    Returns:
        The tiles, the most used word first, and by the alphabet for words used alike.

    Raises:
        ChoicesError: A choice is of a word that has no lettering, or of a place where the
            word is not lettered.

    """
    letterings_of: dict[str, list[Lettering]] = defaultdict(list)
    for lettering in letterings:
        for word in lettering.words:
            letterings_of[word].append(lettering)
    ranked_of = {word: ranked(word, found) for word, found in letterings_of.items()}

    picked = _chosen(ranked_of, choices)
    also: dict[str, list[str]] = defaultdict(list)
    word_on_page: dict[tuple[int, str], list[str]] = defaultdict(list)
    for word, lettering in picked.items():
        word_on_page[lettering.place[:2]].append(word)

    def holder(lettering: Lettering) -> str | None:
        for word in word_on_page[lettering.place[:2]]:
            if picked[word].is_same_picture_as(lettering):
                return word
        return None

    to_pick = [word for word in ranked_of if word not in choices]
    for word in sorted(to_pick, key=lambda word: (len(ranked_of[word]), word)):
        holders = []
        for lettering in ranked_of[word]:
            held_by = holder(lettering)
            if held_by is None:
                picked[word] = lettering
                word_on_page[lettering.place[:2]].append(word)
                break
            holders.append(held_by)
        else:
            also[holders[0]].append(word)

    return [
        Tile(
            word,
            counts[word],
            picked[word],
            tuple(other for other in ranked_of[word] if other != picked[word]),
            tuple(also[word]),
        )
        for word in sorted(picked, key=lambda word: (-counts[word], word))
    ]


def _chosen(
    ranked_of: Mapping[str, Sequence[Lettering]], choices: Mapping[str, Place | None]
) -> dict[str, Lettering]:
    """Return the lettering of each word whose place was chosen by hand."""
    chosen: dict[str, Lettering] = {}
    for word, place in choices.items():
        if word not in ranked_of:
            msg = f'There is a choice for "{word}", which is lettered nowhere.'
            raise ChoicesError(msg)
        if place is None:
            continue
        found = [lettering for lettering in ranked_of[word] if lettering.place == place]
        if not found:
            msg = f'The choice for "{word}" is {place}, where it is not lettered.'
            raise ChoicesError(msg)
        chosen[word] = found[0]
    return chosen
