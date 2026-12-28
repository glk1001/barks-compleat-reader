import json
from pathlib import Path
from typing import Any

from loguru import logger
from PIL.Image import Image

from .panel_override_files import PanelOverrideFiles
from .panel_segmentation import (
    KUMIKO_LTR_NUMBERING,
    KumikoPanelSegmentation,
    apply_panel_order_override,
    expand_panels_to_typical_gutter,
    get_min_max_panel_values,
    has_tight_gap,
    order_panel_outlines,
    read_panel_order_override,
    read_panel_outlines,
    sort_panels_in_reading_order,
)
from .pil_image_utils import load_pil_image_for_reading


class BoundingBoxProcessor:
    def __init__(
        self, work_dir: Path, comic_building_dir: Path, no_panel_expansion: bool = False
    ) -> None:
        self._kumiko = KumikoPanelSegmentation(work_dir, comic_building_dir, no_panel_expansion)
        # Asked only about a page whose expanded boxes have closed up.
        self._unexpanded_kumiko = (
            None
            if no_panel_expansion
            else KumikoPanelSegmentation(work_dir, comic_building_dir, no_panel_expansion=True)
        )

    def get_panels_segment_info_from_kumiko(
        self,
        srce_file: Path,
        override_files: PanelOverrideFiles,
    ) -> dict[str, Any]:
        """Find a page's panels, going by its hand-made overrides where it has them.

        A page with an outlines override is not given to kumiko at all: its panels are the
        boxes round its outlines, and the outlines are kept beside them.

        Args:
            srce_file: The page to find the panels of.
            override_files: Where the page's overrides are, if it has any.

        Returns:
            The segment info - kumiko's, or one made from the page's outlines - with the
            panels in reading order and overall bounds added.

        Raises:
            RuntimeError: If there is a bounds override but it is a png, there are both a
                bounds override and an outlines override, or there is an overall bounds
                override with neither.
            ValueError: If the panel order override does not fit the panels found, or the
                outlines override is not a list of outlines.

        """
        logger.debug("Getting panels segment info from kumiko.")

        self._check_override_files(override_files)
        bounds_override_file = override_files.bounds_file
        overall_bounds_override_file = override_files.overall_bounds_file
        outlines_override_file = override_files.outlines_file

        if not overall_bounds_override_file.is_file():
            srce_overall_bounded_image = None
        else:
            logger.warning(
                f'Using overall panels bounds override file "{overall_bounds_override_file}".'
            )
            srce_overall_bounded_image = load_pil_image_for_reading(overall_bounds_override_file)

        panel_order = self.get_panel_order_override(override_files)

        if outlines_override_file.is_file():
            logger.warning(f'Using panel outlines override file "{outlines_override_file}".')
            bounds_segment_info = self._get_segment_info_from_outlines(
                outlines_override_file, srce_file, panel_order
            )
        elif bounds_override_file.is_file():
            logger.warning(f'Using panels bounds override file "{bounds_override_file}".')
            bounds_segment_info = self._get_segment_info(
                load_pil_image_for_reading(bounds_override_file), srce_file, panel_order
            )
        else:
            bounds_segment_info = self._get_segment_info(
                load_pil_image_for_reading(srce_file), srce_file, panel_order
            )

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
        self._loosen_tight_panels(segment_info, srce_bounded_image, srce_file)

        # The panel index is the public panel number, so we own the order - kumiko's is
        # only a heuristic and reads jogged tiers column-wise.
        panels = sort_panels_in_reading_order(segment_info["panels"])
        if panel_order is not None:
            logger.warning(f'Applying panel order override {panel_order} to "{srce_file}".')
            panels = apply_panel_order_override(panels, panel_order)
        segment_info["panels"] = panels

        segment_info["overall_bounds"] = get_min_max_panel_values(segment_info)

        return segment_info

    def _loosen_tight_panels(
        self, segment_info: dict[str, Any], srce_bounded_image: Image, srce_file: Path
    ) -> None:
        """Expand the boxes again, less far, if kumiko's expansion has closed up their gaps."""
        if self._unexpanded_kumiko is None or not has_tight_gap(segment_info["panels"]):
            return

        found = self._unexpanded_kumiko.get_panels_segment_info(srce_bounded_image, srce_file)
        num_panels, num_found = len(segment_info["panels"]), len(found["panels"])
        if num_found != num_panels:
            logger.warning(
                f'The panel boxes of "{srce_file}" are tight, but there are {num_found} of them'
                f" without kumiko's expansion and {num_panels} with it: keeping the {num_panels}."
            )
            return

        logger.info(f'The panel boxes of "{srce_file}" are tight: using its typical gutter.')
        segment_info["panels"] = expand_panels_to_typical_gutter(found["panels"])

    @staticmethod
    def _get_segment_info_from_outlines(
        outlines_file: Path, srce_file: Path, panel_order: list[int] | None = None
    ) -> dict[str, Any]:
        """Return the segment info of a page whose panels are given by an outlines override.

        It has the keys of kumiko's that anything reads, and the outlines.
        """
        panels, outlines = order_panel_outlines(read_panel_outlines(outlines_file), panel_order)
        if panel_order is not None:
            logger.warning(f'Applying panel order override {panel_order} to "{srce_file}".')

        segment_info: dict[str, Any] = {
            "size": list(load_pil_image_for_reading(srce_file).size),
            "numbering": KUMIKO_LTR_NUMBERING,
            "panels": panels,
            "outlines": outlines,
        }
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

        if override_files.bounds_file.is_file() and override_files.outlines_file.is_file():
            # Only one of them could be used, and whoever made the other would not be told.
            msg = (
                f'Cannot have a bounds file "{override_files.bounds_file}"'
                f' AND an outlines file "{override_files.outlines_file}".'
            )
            raise RuntimeError(msg)

        if (
            override_files.overall_bounds_file.is_file()
            and not override_files.bounds_file.is_file()
            and not override_files.outlines_file.is_file()
        ):
            msg = (
                f'Cannot have an overall bounds file "{override_files.overall_bounds_file}"'
                f' AND NOT a bounds file "{override_files.bounds_file}"'
                f' or an outlines file "{override_files.outlines_file}".'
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
