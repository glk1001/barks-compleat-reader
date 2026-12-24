"""Loading a wallpaper once picked, and logging it, for the screens that hang one."""

from __future__ import annotations

from typing import TYPE_CHECKING

from comic_utils.timing import Timing
from loguru import logger

from barks_reader.core import log_markers

if TYPE_CHECKING:
    from collections.abc import Callable

    from kivy.core.image import Texture

    from barks_reader.core.image_selector import ImageInfo

    from .panel_texture_loader import PanelTextureLoader


def load_wallpaper(
    picked: ImageInfo,
    name: str,
    loader: PanelTextureLoader,
    markers: tuple[str, str],
    put_up: Callable[[Texture | None], None],
) -> None:
    """Load a picture off the UI thread and put it up. No picture, or a bad one, changes nothing.

    Args:
        picked: The picture.
        name: What it was picked for, as the log names it.
        loader: Loads it. A load already on its way there is overtaken by this one, and
            never delivered.
        markers: The log lines for the picture picked and the picture up.
        put_up: Called on the UI thread with the picture's texture.

    """
    filename = picked.filename
    if filename is None:
        return
    picked_line, up_line = markers
    logger.debug(
        picked_line.format(
            name=name,
            image=filename.name,
            title="" if picked.from_title is None else picked.from_title.name,
        )
    )
    timing = Timing()

    def loaded(texture: Texture | None, error: Exception | None) -> None:
        if error is not None:
            # Raised here, on the Kivy clock, one bad picture would end the app: the
            # wallpaper already up stays.
            logger.error(log_markers.IMAGE_LOAD_FAILED.format(filename=filename, error=error))
            return
        put_up(texture)
        logger.debug(
            up_line.format(
                name=name, image=filename.name, elapsed=timing.get_elapsed_time_with_unit()
            )
        )

    loader.load_texture(filename, loaded)
