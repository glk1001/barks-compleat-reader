"""Which signs are on the wall of signs and headlines, and how each is cut.

The wall (``docs/plans/sign-wall.md``) is one tile for each line of ``sign_choices.txt``, which
is chosen by hand and is the whole wall. This module reads that file, finds each line's sign
among those it is handed, and works out the box that is cut. It reads no index, no image and
no OCR file: that is for ``generate_sign_tiles.py``.

A line's box is cut as it stands. One with no box has the lettering's own, with some of the
drawing round it, as a sound effect's tile has.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from barks_reader.core.sign_wall import SIGN_KINDS
from sound_effect_tiles import Box, ChoicesError, Place, crop_box
from wall_crops import Crop, Picture, read_picture

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

CHOICES_FILE: Final = Path(__file__).with_name("sign_choices.txt")

_HEADING: Final = re.compile(r"\[(.+)\]")
# The words may have a "#" or an "=" in them, so a line is read from its end.
_LINE: Final = re.compile(r"(.*\S)\s+=\s+([\d/@ ]*\d)\s*(?:#\s*(.*))?")
_WORD: Final = re.compile(r"[A-Z0-9$¢']+")


@dataclass(frozen=True, slots=True)
class Sign:
    """Some lettering in a scene, as drawn on its page.

    Args:
        words: Its words, as the index has them, on one line.
        title: The story, as the index names it.
        story_page: The page of the story it is on, as the index numbers it.
        place: Where in the volumes it is.
        box: The rectangle round the lettering.
        panel: The rectangle round its panel.

    """

    words: str
    title: str
    story_page: str
    place: Place
    box: Box
    panel: Box

    @property
    def cut_box(self) -> Box:
        """Return the rectangle of the page it is cut with, unless a line has a box.

        All of the lettering is in it, even what is on the panel's border or breaks out of it.
        """
        return crop_box(self.box, self.panel)

    @property
    def crop(self) -> Crop:
        """Return the part of its panel that ``cut_box`` is, for a line to start from."""
        return Crop.of(self.cut_box, self.panel)

    @property
    def key(self) -> str:
        """Return its words with no capitals or points: alike for two that say the same."""
        return " ".join(_WORD.findall(self.words.upper()))


@dataclass(frozen=True, slots=True)
class SignLine:
    """One line of the choices file.

    Args:
        words: The sign's words.
        kind: The heading it is under.
        picture: Its panel, and its box if it has one.
        note: What is to be said of its picture: "" for nothing.

    """

    words: str
    kind: str
    picture: Picture
    note: str = ""


@dataclass(frozen=True, slots=True)
class PickedSign:
    """One sign's place on the wall, and on the review page.

    Args:
        line: Its line.
        sign: The sign.
        others: The same words lettered in other panels, the biggest first.

    """

    line: SignLine
    sign: Sign
    others: tuple[Sign, ...]

    @property
    def crop(self) -> Crop:
        """Return the part of the panel it is, as the review page's frame has it."""
        return self.line.picture.crop or self.sign.crop

    @property
    def cut_box(self) -> Box:
        """Return the rectangle of the page that is cut."""
        crop = self.line.picture.crop
        return crop.box_in(self.sign.panel) if crop else self.sign.cut_box


def read_signs(text: str) -> list[SignLine]:
    """Read the choices file.

    Args:
        text: Its text.

    Returns:
        The lines, in order.

    Raises:
        ChoicesError: A line is not a sign's words, "=", and a panel with or without a box, or
            it is under no heading, or its words are there twice, or a heading is not one of
            the wall's kinds.

    """
    lines: dict[str, SignLine] = {}
    kind = ""
    for number, line in enumerate(text.splitlines(), start=1):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if heading := _HEADING.fullmatch(entry):
            kind = heading[1]
            if kind not in SIGN_KINDS:
                msg = f'Line {number} is not one of the kinds of sign: "{entry}".'
                raise ChoicesError(msg)
            continue
        found = _LINE.fullmatch(entry)
        picture = read_picture(found[2], number) if found else None
        if found is None or picture is None:
            msg = (
                f'Line {number} is not "WORDS = volume/page/panel", with or without '
                f'"@ left top right foot": "{entry}".'
            )
            raise ChoicesError(msg)
        if not kind:
            msg = f'Line {number} is under no "[heading]": "{entry}".'
            raise ChoicesError(msg)
        if found[1] in lines:
            msg = f'Line {number} is a second one for "{found[1]}".'
            raise ChoicesError(msg)
        lines[found[1]] = SignLine(found[1], kind, picture, found[3] or "")
    return list(lines.values())


def pick_signs(lines: Iterable[SignLine], signs: Iterable[Sign]) -> list[PickedSign]:
    """Find the sign of every line.

    Args:
        lines: The lines, as ``read_signs``.
        signs: Every sign there is a picture of.

    Returns:
        The tiles, in the lines' order.

    Raises:
        ChoicesError: Lines are of signs that are not lettered where they say. All of them are
            named, as one correction of the OCR may lose several.

    """
    alike: dict[str, list[Sign]] = defaultdict(list)
    at: dict[tuple[str, Place], Sign] = {}
    for sign in sorted(signs, key=lambda sign: (-sign.box.area, sign.place)):
        alike[sign.key].append(sign)
        at.setdefault((sign.words, sign.place), sign)

    tiles = []
    lost = []
    for line in lines:
        sign = at.get((line.words, line.picture.place))
        if sign is None:
            lost.append(f'"{line.words}" is not lettered at {line.picture.place}')
            continue
        tiles.append(PickedSign(line, sign, _elsewhere(sign, alike[sign.key])))
    if lost:
        raise ChoicesError("; ".join(lost) + ".")
    return tiles


def _elsewhere(sign: Sign, alike: Iterable[Sign]) -> tuple[Sign, ...]:
    """Return the signs of the same words in other panels, one for each panel."""
    by_place: dict[Place, Sign] = {}
    for other in alike:
        # The choices file knows a sign by its words, so one with other points is no choice.
        if other.place != sign.place and other.words == sign.words:
            by_place.setdefault(other.place, other)
    return tuple(by_place.values())


def left_off(signs: Iterable[Sign], tiles: Sequence[PickedSign]) -> list[Sign]:
    """Return the signs that are not on the wall, for one to be asked for.

    Args:
        signs: Every sign there is a picture of.
        tiles: The wall's tiles.

    Returns:
        The biggest lettering of each, the longest signs first. One that says the same as a
        tile is not there.

    """
    on_wall = {tile.sign.key for tile in tiles}
    biggest: Mapping[str, Sign] = {
        sign.key: sign for sign in sorted(signs, key=lambda sign: sign.box.area)
    }
    return sorted(
        (sign for key, sign in biggest.items() if key and key not in on_wall),
        key=lambda sign: (-len(sign.key.split()), sign.key),
    )
