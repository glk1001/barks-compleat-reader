"""What a capture of the app window looks like, in numbers: enough to tell a blank render.

The suite clicks nothing by pixel and never compares a capture to a reference;
a screenshot is only asked whether anything was drawn. A window that is one
flat colour, or nearly so, is a render that failed while the log went on as
usual - the one failure the log cannot see.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from PIL import Image

if TYPE_CHECKING:
    from pathlib import Path

# Sample every Nth pixel in each direction: statistics, not a comparison, so a
# 782x1225 window needs no more than a few thousand samples.
SAMPLE_STEP = 4

# What counts as blank. Calibrated on the final frame of all 62 tests on
# 2026-09-22 (headless, 900x1300): the most common colour covered 3% to 26% of
# the window and the samples held 4,600 to 25,000 distinct colours. A flat or
# two-tone frame is 100% and a handful; these sit far from both.
BLANK_DOMINANT_FRACTION = 0.9
BLANK_MIN_COLOURS = 64

# A blank page's one colour: the reader's empty page and a prebuilt comic's blank pages
# alike. A window that shows it was drawn, though with the bar hidden the page and its
# black margins are all there is. It is a share of the window, not its most common colour,
# as a wide full screen is mostly margin (a page is about a quarter of a 21:9 one).
BLANK_PAGE_COLOUR = (247, 239, 226)
BLANK_PAGE_COLOUR_TOLERANCE = 4  # in each channel: a renderer may round it differently
BLANK_PAGE_MIN_FRACTION = 0.2


@dataclass(frozen=True)
class RenderStats:
    """How much of a window is its most common colour, and how many colours it has.

    `blank_page_fraction` is how much of it is the colour of a comic's blank page.
    """

    dominant_fraction: float
    distinct_colours: int
    samples: int
    blank_page_fraction: float


def image_size(capture: Path) -> tuple[int, int]:
    """Return a PNG's width and height."""
    with Image.open(capture) as image:
        return image.size


def render_stats(capture: Path, window: tuple[int, int, int, int]) -> RenderStats:
    """Return the colour statistics of the app window's part of a capture.

    Args:
        capture: The PNG the probe captured: the whole nested screen on Linux, the
            window's drawable area alone on Windows (``gui_probe.py``).
        window: The app window's ``(width, height, x, y)`` on the screen.

    """
    width, height, left, top = window
    with Image.open(capture) as image:
        # A capture the window's size is the window: cropping it at the window's
        # screen position would judge a strip of it padded out with black, which
        # failed drawn frames on Windows.
        if image.size == (width, height):
            left = top = 0
        region = image.convert("RGB").crop((left, top, left + width, top + height))
        pixels = [
            region.getpixel((x, y))
            for y in range(0, region.height, SAMPLE_STEP)
            for x in range(0, region.width, SAMPLE_STEP)
        ]
    if not pixels:
        return RenderStats(
            dominant_fraction=1.0, distinct_colours=0, samples=0, blank_page_fraction=0.0
        )
    counts: dict[object, int] = {}
    for pixel in pixels:
        counts[pixel] = counts.get(pixel, 0) + 1
    return RenderStats(
        dominant_fraction=max(counts.values()) / len(pixels),
        distinct_colours=len(counts),
        samples=len(pixels),
        blank_page_fraction=sum(
            count for colour, count in counts.items() if _is_blank_page_colour(colour)
        )
        / len(pixels),
    )


def _is_blank_page_colour(colour: object) -> bool:
    return isinstance(colour, tuple) and all(
        abs(channel - page) <= BLANK_PAGE_COLOUR_TOLERANCE
        for channel, page in zip(colour, BLANK_PAGE_COLOUR, strict=True)
    )


def looks_blank(stats: RenderStats, *, blank_page: bool = False) -> bool:
    """Return whether a window with these statistics was not really drawn.

    With `blank_page`, the reader shows a blank page, which covers most of the window
    in its one colour. The window is drawn if its bar and controls give it colours (a soak
    on the Windows VM ended on one on 2026-10-16, its colour 92% of the window), or, with
    the bar hidden, if the page itself is there to see (a Linux soak, 2026-12-23).
    """
    if blank_page:
        return (
            stats.distinct_colours < BLANK_MIN_COLOURS
            and stats.blank_page_fraction < BLANK_PAGE_MIN_FRACTION
        )
    return (
        stats.dominant_fraction > BLANK_DOMINANT_FRACTION
        or stats.distinct_colours < BLANK_MIN_COLOURS
    )
