"""Reading the picks for the wall of silhouettes, which ``generate_silhouette_tiles.py`` cuts."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from barks_reader.core.silhouette_wall import SILHOUETTE_KINDS
from panel_choices import PanelChoice, read_panel_choices

CHOICES_FILE: Final = Path(__file__).with_name("silhouette_choices.txt")


def read_silhouette_choices(text: str) -> list[PanelChoice]:
    """Return the picks of the choices file, in its order, as ``read_panel_choices``."""
    return read_panel_choices(text, SILHOUETTE_KINDS, "silhouette")
