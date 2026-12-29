"""The other two shapes of a quote's lettering: a thought's cloud, and a caption's box.

A quote that is spoken is in a `QuoteBalloon`, and these are that with another ground.
"""

from __future__ import annotations

from math import ceil
from typing import ClassVar

from kivy.graphics import Ellipse, InstructionGroup, PopMatrix, PushMatrix, Rectangle, Translate
from kivy.metrics import dp

from .quote_book_panels import QuoteBalloon

_PUFF_RADIUS = 9  # dp
# The farthest apart the puffs of a cloud's edge are, center to center. Any farther, and the
# dents between them would come in as far as the words.
_PUFF_GAP = 16  # dp
_PUFF_SEGMENTS = 20
# The two bubbles that lead from a cloud to its thinker at the left: each one's center from
# the cloud's lower left corner, and its radius.
_BUBBLES = ((-3, 7, 3.2), (-10, 4, 2.0))  # dp


class CaptionBox(QuoteBalloon):
    """A caption: the words in a square box, of a yellower newsprint."""

    COLOR = (0.80, 0.70, 0.46, 1.0)

    def _draw_the_ground(self) -> None:
        self._balloon = Rectangle()


class ThoughtBalloon(QuoteBalloon):
    """A thought: the words in a cloud, with two bubbles to the left of it."""

    PADDING: ClassVar[tuple[float, float]] = (11, 6)

    def _draw_the_ground(self) -> None:
        # Drawn about its own corner and moved into place, since a list being laid out
        # moves its rows far more often than it changes their size.
        PushMatrix()
        self._place = Translate(0, 0)
        self._cloud = InstructionGroup()
        PopMatrix()
        self._cloud_size: tuple[float, float] | None = None

    def _blow_up(self, *_args: object) -> None:
        self._place.xy = self.pos
        if self._cloud_size == tuple(self.size):
            return
        self._cloud_size = tuple(self.size)
        width, height = self.size
        radius = dp(_PUFF_RADIUS)
        self._cloud.clear()
        self._cloud.add(
            Rectangle(
                pos=(radius, radius),
                size=(max(width - 2 * radius, 0), max(height - 2 * radius, 0)),
            )
        )
        for x, y in puff_centers(width, height, radius, dp(_PUFF_GAP)):
            self._puff(x, y, radius)
        for x, y, bubble_radius in _BUBBLES:
            self._puff(dp(x), dp(y), dp(bubble_radius))

    def _puff(self, x: float, y: float, radius: float) -> None:
        self._cloud.add(
            Ellipse(
                pos=(x - radius, y - radius),
                size=(2 * radius, 2 * radius),
                segments=_PUFF_SEGMENTS,
            )
        )


def puff_centers(
    width: float, height: float, radius: float, gap: float
) -> list[tuple[float, float]]:
    """Return the centers of the round puffs that make a cloud's edge.

    They are evenly spaced along each side, one at every corner, and set in so that none
    is outside the cloud.

    Args:
        width: The cloud's width.
        height: Its height.
        radius: A puff's radius.
        gap: The farthest apart they are to be.

    """
    across = _evenly(radius, max(width - radius, radius), gap)
    up = _evenly(radius, max(height - radius, radius), gap)
    top_and_bottom = [(x, y) for y in (up[0], up[-1]) for x in across]
    return top_and_bottom + [(x, y) for x in (across[0], across[-1]) for y in up[1:-1]]


def _evenly(first: float, last: float, gap: float) -> list[float]:
    steps = max(ceil((last - first) / gap), 1)
    return [first + (last - first) * step / steps for step in range(steps + 1)]
