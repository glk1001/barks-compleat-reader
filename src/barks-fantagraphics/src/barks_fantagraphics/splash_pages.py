"""Find a story's splash pages from the areas of its panels.

A splash panel is laid out as half the page or more, whatever the story's layout: that is
its box. It may give up a corner of that to a small panel, which leaves it L-shaped, and
is still a splash while it covers a third of the page itself: that is its outline.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final, NamedTuple

from comic_utils.panel_segmentation import get_outline_pixel_area, get_panel_outlines

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

# How much of the area a page's panels span a splash's box must cover: half, less the
# gutters, which bring a half-page panel to about 0.49.
# Measured over every story (2026-10-23): off page 1 each splash covers at least 0.493
# and no other panel more than 0.353. On page 1 the title panels fall in two groups,
# 0.40 to 0.459 (left out) and half-page ones from 0.472 up; those of them judged by eye
# not to be splashes are left out by hand in SPLASH_EXCEPTIONS. Phase 12 of
# validate-barks-reader-files.py fails on any page that crosses the line either way.
SPLASH_MIN_FRACTION: Final = 0.47

# How much of that area the panel itself must cover, for one that is not a rectangle.
# Of the 12 pages with a half-page box round a smaller panel (2026-12-23), the ten judged
# by eye to be splashes cover 0.352 to 0.410, a corner cut out of them; the other two, a
# zigzag strip and a slanted one between other panels, 0.278 and 0.242.
SPLASH_MIN_OUTLINE_FRACTION: Final = 1 / 3


class PanelFractions(NamedTuple):
    """How much of the area its page's panels span a panel covers.

    Attributes:
        area: What the panel covers itself: its outline's area where it has one.
        box: What the box round it covers. A slanted or L-shaped panel's takes in parts
            of the panels beside it; a rectangular panel's is the same as its area.

    """

    area: float
    box: float


def get_panel_fractions(segments: Mapping[str, Any]) -> list[PanelFractions]:
    """Return each panel's area and box as fractions of the area its page's panels span.

    Args:
        segments: A page's panel-segments JSON: "panels" as [x, y, width, height]
            boxes, "overall_bounds" as inclusive [x0, y0, x1, y1] pixel coordinates,
            and for a page that has them "outlines", one list of points per panel.

    Returns:
        One entry per panel, in the JSON's order; empty for a page with no panels.

    """
    x0, y0, x1, y1 = segments["overall_bounds"]
    page_area = (x1 - x0 + 1) * (y1 - y0 + 1)
    if page_area <= 0:
        return []
    return [
        PanelFractions(
            area=(width * height if outline is None else get_outline_pixel_area(outline))
            / page_area,
            box=width * height / page_area,
        )
        for (_x, _y, width, height), outline in zip(
            segments["panels"], get_panel_outlines(segments), strict=True
        )
    ]


def get_splash_pages(pages: Mapping[str, Sequence[PanelFractions]]) -> list[str]:
    """Return the pages that have a splash panel.

    Args:
        pages: Each page's number and its panels' fractions (see
            `get_panel_fractions`), in page order.

    Returns:
        The splash pages' numbers, in page order.

    """
    return [page for page, panels in pages.items() if any(map(_is_splash, panels))]


def _is_splash(panel: PanelFractions) -> bool:
    return panel.box >= SPLASH_MIN_FRACTION and panel.area >= SPLASH_MIN_OUTLINE_FRACTION
