"""Filling in the pages the tiles of the walls of pictures are chosen on."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from collections.abc import Mapping

# Where a template has its data: all that is in a script element of its own.
_DATA_GOES_HERE: Final = ">WALL_DATA<"


def fill_review_page(template: str, data: Mapping[str, Any]) -> str:
    """Return a review page with its wall in it.

    Args:
        template: The page, with WALL_DATA where the wall goes.
        data: The wall, as the page's own script reads it.

    Returns:
        The page's HTML.

    """
    # In a script element, only "</script" could end the data early.
    return template.replace(_DATA_GOES_HERE, f">{json.dumps(data).replace('</', '<\\/')}<")
