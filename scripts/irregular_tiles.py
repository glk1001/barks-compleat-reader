"""The picks for the wall of irregular panels, and the shapes its tiles are cut to.

``generate_irregular_tiles.py`` makes the wall of them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from barks_reader.core.irregular_wall import IRREGULAR_KINDS
from barks_reader.core.panel_trim import BORDER_WIDTH
from barks_reader.core.wall_shapes import grown
from comic_utils.panel_segmentation import get_panel_outlines
from panel_choices import PanelChoice, read_panel_choices
from sound_effect_tiles import ChoicesError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from barks_reader.core.wall_shapes import Shape
    from whole_panels import PickedPanel

CHOICES_FILE: Final = Path(__file__).with_name("irregular_choices.txt")
# The round panels' shapes, in the pixels of their pages' panel segments, by the volume, its page
# and the panel: "5/008/3". Drawn once, by what the paper round the circle does not reach, and
# looked at each by each (docs/plans/irregular-panels-wall.md).
ROUND_SHAPES_FILE: Final = Path(__file__).with_name("irregular_round_shapes.json")

_DECIMALS: Final = 5


def read_irregular_choices(text: str) -> list[PanelChoice]:
    """Return the picks of the choices file, in its order, as ``read_panel_choices``."""
    return read_panel_choices(text, IRREGULAR_KINDS, "irregular panel")


def read_round_shapes(text: str) -> dict[str, Shape]:
    """Return the shapes of the shapes file, by the panel each is of."""
    return {name: tuple((x, y) for x, y in corners) for name, corners in json.loads(text).items()}


def shape_name(picked: PickedPanel) -> str:
    """Return what the shapes file calls a panel: "5/008/3"."""
    return f"{picked.volume}/{picked.fanta_page}/{picked.panel}"


def panel_shape(
    picked: PickedPanel, segments: Mapping[str, Any], round_shapes: Mapping[str, Shape]
) -> Shape:
    """Return the shape of a panel, as parts of its page.

    It is the round shapes', as drawn; or the outline that the page's panel segments have, less
    the border, as the app trims a panel.

    Args:
        picked: The panel.
        segments: Its page's panel-segments JSON.
        round_shapes: The shapes, as ``read_round_shapes``.

    Raises:
        ChoicesError: The panel has neither.

    """
    shape = round_shapes.get(shape_name(picked))
    if shape is None:
        outline = get_panel_outlines(segments)[picked.panel - 1]
        if outline is None:
            msg = f"There is no shape for the panel {shape_name(picked)}."
            raise ChoicesError(msg)
        shape = grown(tuple((x, y) for x, y in outline), -BORDER_WIDTH)
    width, height = segments["size"]
    return tuple((round(x / width, _DECIMALS), round(y / height, _DECIMALS)) for x, y in shape)
