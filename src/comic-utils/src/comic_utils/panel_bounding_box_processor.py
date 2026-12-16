import json
from pathlib import Path
from typing import Any

from loguru import logger
from PIL.Image import Image

from .panel_override_files import PanelOverrideFiles
from .panel_segmentation import (
    KumikoPanelSegmentation,
    apply_panel_order_override,
    get_min_max_panel_values,
    read_panel_order_override,
    sort_panels_in_reading_order,
)
from .pil_image_utils import load_pil_image_for_reading


class BoundingBoxProcessor:
    def __init__(
        self, work_dir: Path, comic_building_dir: Path, no_panel_expansion: bool = False
    ) -> None:
        self._kumiko = KumikoPanelSegmentation(work_dir, comic_building_dir, no_panel_expansion)

    def get_panels_segment_info_from_kumiko(
        self,
        srce_file: Path,
        override_files: PanelOverrideFiles,
    ) -> dict[str, Any]:
        """Find a page's panels, going by its hand-made overrides where it has them.

        Args:
            srce_file: The page to find the panels of.
            override_files: Where the page's overrides are, if it has any.

        Returns:
            Kumiko's segment info, with the panels in reading order and overall bounds added.

        Raises:
            RuntimeError: If there is a bounds override but it is a png, or there is an
                overall bounds override without a bounds override.
            ValueError: If the panel order override does not fit the panels found.

        """
        logger.debug("Getting panels segment info from kumiko.")

        self._check_override_files(override_files)
        bounds_override_file = override_files.bounds_file
        overall_bounds_override_file = override_files.overall_bounds_file

        if not bounds_override_file.is_file():
            srce_bounded_image = load_pil_image_for_reading(srce_file)
        else:
            logger.warning(f'Using panels bounds override file "{bounds_override_file}".')
            srce_bounded_image = load_pil_image_for_reading(bounds_override_file)

        if not overall_bounds_override_file.is_file():
            srce_overall_bounded_image = None
        else:
            logger.warning(
                f'Using overall panels bounds override file "{overall_bounds_override_file}".'
            )
            srce_overall_bounded_image = load_pil_image_for_reading(overall_bounds_override_file)

        panel_order = self.get_panel_order_override(override_files)

        bounds_segment_info = self._get_segment_info(srce_bounded_image, srce_file, panel_order)

        if srce_overall_bounded_image:
            overall_bounds_segment_info = self._get_segment_info(
                srce_overall_bounded_image, srce_file
            )
            bounds_segment_info["overall_bounds"] = overall_bounds_segment_info["overall_bounds"]

        return bounds_segment_info

    def _get_segment_info(
        self, srce_bounded_image: Image, srce_file: Path, panel_order: list[int] | None = None
    ) -> dict[str, Any]:
        srce_bounded_image = srce_bounded_image.convert("RGB")

        segment_info = self._kumiko.get_panels_segment_info(srce_bounded_image, srce_file)

        # The panel index is the public panel number, so we own the order - kumiko's is
        # only a heuristic and reads jogged tiers column-wise.
        panels = sort_panels_in_reading_order(segment_info["panels"])
        if panel_order is not None:
            logger.warning(f'Applying panel order override {panel_order} to "{srce_file}".')
            panels = apply_panel_order_override(panels, panel_order)
        segment_info["panels"] = panels

        segment_info["overall_bounds"] = get_min_max_panel_values(segment_info)

        return segment_info

    @staticmethod
    def _check_override_files(override_files: PanelOverrideFiles) -> None:
        if override_files.wrong_bounds_file.is_file():
            msg = (
                "Override panels bounds files should not be .png:"
                f' "{override_files.wrong_bounds_file}".'
            )
            raise RuntimeError(msg)

        if (
            override_files.overall_bounds_file.is_file()
            and not override_files.bounds_file.is_file()
        ):
            msg = (
                f'Cannot have an overall bounds file "{override_files.overall_bounds_file}"'
                f' AND NOT a bounds file "{override_files.bounds_file}".'
            )
            raise RuntimeError(msg)

    @staticmethod
    def get_panel_order_override(override_files: PanelOverrideFiles) -> list[int] | None:
        """Return the page's hand-chosen panel order, or None when there is no override file.

        Args:
            override_files: Where the page's overrides are, if it has any.

        Returns:
            The 1-based panel numbers in the wanted order, or None.

        """
        order_file = override_files.panel_order_file
        if not order_file.is_file():
            return None
        return read_panel_order_override(order_file)

    @staticmethod
    def save_panels_segment_info(segment_info_filename: Path, segment_info: dict[str, Any]) -> None:
        logger.debug(f'Saving panel segment info to "{segment_info_filename}".')

        segment_info_filtered = {k: v for k, v in segment_info.items() if k != "processing_time"}
        with segment_info_filename.open("w") as f:
            json.dump(segment_info_filtered, f, indent=4)
