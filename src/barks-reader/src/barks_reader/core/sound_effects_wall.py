"""How the tiles of the wall of sound effects are laid, and where each key goes. Kivy-free.

The tiles are laid in their own order in rows, like courses of brick: the tiles of a row are
one height and the row exactly fills the wall's width. So the rows differ a little in height,
and which tiles share a row is chosen to keep them as near one height as can be. Everything
is in whole pixels, so that a picture made to its tile's size is drawn as it is.

| Key | What it does |
|---|---|
| Left, Right | the tile before or after, running on from the end of one row to the next |
| Up, Down | the row above or below, at the tile under the place the reader set out from |
| Return | open the story of the tile in focus |
| Escape | to the bar |

A tap on a tile puts the focus on it, and a tap on the one in focus opens its story. The
cursor only says what happened (`Outcome`); the screen draws it.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass
from enum import Enum, auto
from itertools import accumulate
from typing import TYPE_CHECKING, Final

from .keys import (
    KEY_DOWN,
    KEY_ENTER,
    KEY_LEFT,
    KEY_NUMPAD_ENTER,
    KEY_RIGHT,
    KEY_UP,
    is_escape_key,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

# How many rows' height the wall is wide: the height rows are kept near. At this a comic
# page has some 38 tiles.
_ROW_HEIGHTS_ACROSS: Final = 6.1
# A row this much lower than that is no row to consider, nor is any longer one.
_LOWEST_ROW: Final = 0.4

_STEPS: Final = {KEY_LEFT: -1, KEY_RIGHT: 1}
_ROW_STEPS: Final = {KEY_UP: -1, KEY_DOWN: 1}


@dataclass(frozen=True, slots=True)
class TileBox:
    """Where a tile is on the wall, in pixels from the wall's top left corner."""

    left: int
    top: int
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class WallRow:
    """One row: the tiles from `first` up to but not including `end`."""

    first: int
    end: int
    top: int
    height: int


@dataclass(frozen=True, slots=True)
class WallLayout:
    """The wall laid out at one width.

    Attributes:
        width: Its width in pixels.
        height: Its height, from the top of the first row to the foot of the last.
        boxes: Where each tile is, in the tiles' order.
        rows: The rows, from the top.

    """

    width: int
    height: int
    boxes: tuple[TileBox, ...]
    rows: tuple[WallRow, ...]

    def row_of(self, index: int) -> int:
        """Return which row a tile is in."""
        return bisect_right(self.rows, index, key=lambda row: row.first) - 1

    def rows_between(self, top: float, foot: float) -> range:
        """Return the rows any part of which is between two heights.

        Args:
            top: The upper one, in pixels down from the top of the wall.
            foot: The lower one.

        """
        first = bisect_right(self.rows, top, key=lambda row: row.top + row.height)
        end = bisect_right(self.rows, foot, key=lambda row: row.top)
        return range(first, max(first, end))

    def tiles_in(self, rows: range) -> range:
        """Return the tiles of some rows that follow each other."""
        if not rows:
            return range(0)
        return range(self.rows[rows[0]].first, self.rows[rows[-1]].end)


def lay_the_wall(aspects: Sequence[float], width: int, gap: int) -> WallLayout:
    """Lay the tiles in rows that each fill the width.

    Args:
        aspects: Each tile's width over its height, in the order the wall shows them.
        width: How wide the wall is, in pixels.
        gap: The pixels between one tile and the next, and between rows.

    Returns:
        The wall. With no tiles it has no rows and no height.

    """
    boxes: list[TileBox] = []
    rows: list[WallRow] = []
    top = 0
    for first, end in _rows_of(aspects, width, gap):
        in_row = aspects[first:end]
        height = max(round(_row_height(sum(in_row), end - first, width, gap)), 1)
        # Each edge is rounded, and not each width, so that the last tile ends at the edge.
        for_tiles = width - gap * (end - first - 1)
        edges = [round(for_tiles * so_far / sum(in_row)) for so_far in accumulate(in_row)]
        for place, (start, stop) in enumerate(zip([0, *edges[:-1]], edges, strict=True)):
            boxes.append(TileBox(start + place * gap, top, stop - start, height))
        rows.append(WallRow(first, end, top, height))
        top += height + gap
    return WallLayout(width, max(top - gap, 0), tuple(boxes), tuple(rows))


def _row_height(aspects_sum: float, tiles: int, width: int, gap: int) -> float:
    return (width - gap * (tiles - 1)) / aspects_sum


def _rows_of(aspects: Sequence[float], width: int, gap: int) -> list[tuple[int, int]]:
    """Return the first and end of each row, for rows as near one height as can be.

    Filling each row in turn leaves the last with what is left over, a tile or two drawn
    huge; so the rows are chosen together.
    """
    wanted = width / _ROW_HEIGHTS_ACROSS
    # For the tiles before each one: how far their rows are from the height wanted, all
    # told, and where the last of those rows starts.
    best: list[tuple[float, int]] = [(0.0, 0)] + [(math.inf, 0)] * len(aspects)
    for first in range(len(aspects)):
        aspects_sum = 0.0
        for end in range(first + 1, len(aspects) + 1):
            aspects_sum += aspects[end - 1]
            height = _row_height(aspects_sum, end - first, width, gap)
            if height < wanted * _LOWEST_ROW and end > first + 1:
                break
            cost = best[first][0] + math.log(max(height, 1) / wanted) ** 2
            if cost < best[end][0]:
                best[end] = (cost, first)
    rows = []
    end = len(aspects)
    while end > 0:
        first = best[end][1]
        rows.append((first, end))
        end = first
    return rows[::-1]


class Outcome(Enum):
    """What a key or a tap did.

    `NOTHING`: nothing; the key has no use where the reader is.
    `TILE`: the focus moved to another tile.
    `OPEN_STORY`: the reader chose the tile in focus.
    `TO_THE_BAR`: Escape: the keys go to the bar.
    """

    NOTHING = auto()
    TILE = auto()
    OPEN_STORY = auto()
    TO_THE_BAR = auto()


class WallCursor:
    """The tile in focus, and what a key does from there.

    Up and Down keep to the place across the wall the reader set out from, as a text
    editor's cursor does, so that Down and then Up is the tile it was. Left, Right or a
    tap sets a new one.

    Args:
        layout: The wall as laid, with at least one tile.
        index: The tile to start on.

    """

    def __init__(self, layout: WallLayout, index: int = 0) -> None:
        self._layout = layout
        self._index = index
        self._across: float | None = None

    @property
    def index(self) -> int:
        """Which tile has the focus."""
        return self._index

    def press(self, key: int) -> Outcome:
        """Do what a key does where the reader is.

        Args:
            key: The key's code.

        Returns:
            What it did.

        """
        if is_escape_key(key):
            return Outcome.TO_THE_BAR
        if key in (KEY_ENTER, KEY_NUMPAD_ENTER):
            return Outcome.OPEN_STORY
        if key in _ROW_STEPS:
            return self._step_rows(_ROW_STEPS[key])
        there = self._index + _STEPS.get(key, 0)
        if there == self._index or not 0 <= there < len(self._layout.boxes):
            return Outcome.NOTHING
        return self._go_to(there)

    def choose(self, index: int) -> Outcome:
        """Do what a tap on a tile does.

        Args:
            index: Which tile.

        Returns:
            `OPEN_STORY` for the tile in focus; else `TILE`, and it has the focus.

        """
        return Outcome.OPEN_STORY if index == self._index else self._go_to(index)

    def _go_to(self, index: int) -> Outcome:
        self._index = index
        self._across = None
        return Outcome.TILE

    def _step_rows(self, step: int) -> Outcome:
        layout = self._layout
        there = layout.row_of(self._index) + step
        if not 0 <= there < len(layout.rows):
            return Outcome.NOTHING
        if self._across is None:
            box = layout.boxes[self._index]
            self._across = box.left + box.width / 2
        row = layout.rows[there]
        # The last tile to start at or before the place: the one there, or left of the gap.
        self._index = (
            bisect_right(layout.boxes, self._across, row.first, row.end, key=lambda box: box.left)
            - 1
        )
        return Outcome.TILE
