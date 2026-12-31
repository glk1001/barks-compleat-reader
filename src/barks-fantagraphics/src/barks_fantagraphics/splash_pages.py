"""Find a story's splash pages from the areas of its panels.

A splash panel is laid out as half the page or more, whatever the story's layout: that is
its box. It may give up a corner of that to a small panel, which leaves it L-shaped, and
is still a splash while it covers more than a quarter of the page itself: that is its
outline.

There are three kinds, each a tag. A full splash is uncut, inside the story, or a title
panel that is the whole of page 1. A cut one has given up its corners, however big it is. A
title splash is any other title panel, of page 1.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final, NamedTuple

from comic_utils.panel_segmentation import get_outline_pixel_area, get_panel_outlines

from .barks_tags_enums import Tags

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

# How much of the area a page's panels span a splash's box must cover: half, less the
# gutters, which bring a half-page panel to about 0.49.
# Measured over every story (2026-12-31): off page 1 each splash's box covers at least 0.491,
# and no other panel's more than 0.441, but for the five strips below. On page 1 the title
# panels fall in two groups, up to 0.459 (left out) and from 0.472; those of them judged by eye
# not to be splashes are left out by hand in SPLASH_EXCEPTIONS. Phase 12 of
# validate-barks-reader-files.py fails on any page that crosses the line either way.
SPLASH_MIN_FRACTION: Final = 0.47

# How much of that area the panel itself must cover, for one that is not a rectangle.
# With every volume's outlines drawn (2026-12-31), the panels with a half-page box judged by
# eye to be splashes cover 0.289 up. The five that are not, strips that zigzag or slant
# between other panels, cover 0.242 to 0.278. The gap is a narrow one: a page whose outline
# is drawn again can cross it, and is then for the eye to judge.
SPLASH_MIN_OUTLINE_FRACTION: Final = 0.285

# How much of its own box an uncut splash covers. Of the splashes after page 1 (2026-12-31),
# the ones with a corner cut cover at most 0.851 of theirs, and the others at least 0.993. The
# share of the page is no guide: four cut ones are so big that they still cover about half.
UNCUT_MIN_BOX_SHARE: Final = 0.9

# How much of it a title panel must cover to be a full splash: the whole page. Three cover
# 1.0, and no other more than 0.715.
FULL_PAGE_MIN_FRACTION: Final = 0.9

_TITLE_PAGE: Final = "1"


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


def get_splash_panel(panels: Sequence[PanelFractions]) -> int | None:
    """Return which of a page's panels is its splash.

    Args:
        panels: The page's panels' fractions (see `get_panel_fractions`).

    Returns:
        Its place among them, from 0; the biggest one's where there are several; None for a
        page with no splash.

    """
    splashes = [index for index, panel in enumerate(panels) if _is_splash(panel)]
    return max(splashes, key=lambda index: panels[index].area, default=None)


def get_splash_kind(page: str, panels: Sequence[PanelFractions]) -> Tags | None:
    """Return the kind of splash a page has.

    Args:
        page: The page's number, as the reader numbers it: page 1 has the title panel.
        panels: Its panels' fractions (see `get_panel_fractions`).

    Returns:
        ``Tags.SPLASH_FULL``, ``SPLASH_CUT`` or ``SPLASH_TITLE``; None for a page with no
        splash.

    """
    index = get_splash_panel(panels)
    if index is None:
        return None
    splash = panels[index]
    if page == _TITLE_PAGE:
        return Tags.SPLASH_FULL if splash.area >= FULL_PAGE_MIN_FRACTION else Tags.SPLASH_TITLE
    is_uncut = splash.area >= UNCUT_MIN_BOX_SHARE * splash.box
    return Tags.SPLASH_FULL if is_uncut else Tags.SPLASH_CUT


def _is_splash(panel: PanelFractions) -> bool:
    return panel.box >= SPLASH_MIN_FRACTION and panel.area >= SPLASH_MIN_OUTLINE_FRACTION
