from dataclasses import dataclass
from pathlib import Path

from .comic_consts import (
    JPG_FILE_EXT,
    JSON_FILE_EXT,
    OUTLINES_SUFFIX,
    OVERALL_BOUNDS_ONLY_SUFFIX,
    PANEL_ORDER_SUFFIX,
    PNG_FILE_EXT,
)


@dataclass(frozen=True, slots=True)
class PanelOverrideFiles:
    """Where one page's hand-made panel overrides go. None of the files need exist.

    Attributes:
        bounded_dir: The "bounded" fixes dir of the volume the page belongs to.
        page_str: The page's number in that volume, zero-padded as in the file names. Not
            always the stem of the image being segmented: a one-pager staged in the "All
            One-Pagers" collection is segmented under its collection page number.

    """

    bounded_dir: Path
    page_str: str

    @property
    def bounds_file(self) -> Path:
        """The "NNN.jpg" that the panels are found in, in place of the page itself."""
        return self.bounded_dir / (self.page_str + JPG_FILE_EXT)

    @property
    def overall_bounds_file(self) -> Path:
        """The "NNN-overall-bounds-only.jpg" that the overall bounds alone come from."""
        return self.bounded_dir / (self.page_str + OVERALL_BOUNDS_ONLY_SUFFIX + JPG_FILE_EXT)

    @property
    def panel_order_file(self) -> Path:
        """The "NNN-panel-order.json" that renumbers the panels."""
        return self.bounded_dir / (self.page_str + PANEL_ORDER_SUFFIX + JSON_FILE_EXT)

    @property
    def outlines_file(self) -> Path:
        """The "NNN-outlines.json" that gives each panel's outline, in place of finding them."""
        return self.bounded_dir / (self.page_str + OUTLINES_SUFFIX + JSON_FILE_EXT)

    @property
    def wrong_bounds_file(self) -> Path:
        """The "NNN.png" that a bounds override must not be."""
        return self.bounded_dir / (self.page_str + PNG_FILE_EXT)
