"""Loading the pictures of a wall, a screenful at a time. Kivy-free.

A wall is some eighteen pages long, so only the pictures near the reader are wanted, and
which those are changes with every step. One worker thread loads them in the order they were
last asked for; asking again replaces what is still waiting, so a reader who scrolls fast
does not wait for what went by.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from threading import Lock, Thread
from typing import TYPE_CHECKING

from loguru import logger
from PIL import Image

from .image_pipeline import convert_mode
from .panel_image_loader import load_panel_pil
from .wall_shapes import cut_to_shape

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path

    from .ports import Scheduler
    from .wall_shapes import Shape


@dataclass(frozen=True, slots=True)
class WantedPicture:
    """A tile's picture, and the size it is to be drawn.

    Attributes:
        index: The tile's place on the wall.
        image: The picture's name in the wall's file.
        size: Its width and height on the screen, in pixels.
        shape: The shape it is to be cut to, if any.

    """

    index: int
    image: str
    size: tuple[int, int]
    shape: Shape | None = None


type PictureCallback = Callable[[WantedPicture, Image.Image | None], None]


class WallPictureLoader:
    """Loads tiles' pictures off the UI thread, and hands each back on it.

    Args:
        scheduler: Carries each picture back to the UI thread.
        on_loaded: Called there with each picture, in RGBA and no bigger than it is drawn;
            None in its place when it could not be read.

    """

    def __init__(self, scheduler: Scheduler, on_loaded: PictureCallback) -> None:
        self._scheduler = scheduler
        self._on_loaded = on_loaded
        self._lock = Lock()  # over the two below, which the worker shares
        self._waiting: list[WantedPicture] = []
        self._is_working = False

    def want(self, file: Path, pictures: Iterable[WantedPicture]) -> None:
        """Load these pictures, the first one first, and none asked for before and not begun.

        Args:
            file: The wall's file.
            pictures: The pictures.

        """
        with self._lock:
            self._waiting = list(pictures)[::-1]  # the next one is popped off the end
            if self._is_working or not self._waiting:
                return
            self._is_working = True
        Thread(target=self._work, args=(file,), daemon=True).start()

    def cancel(self) -> None:
        """Load no more than the one now being loaded."""
        with self._lock:
            self._waiting = []

    def _next(self) -> WantedPicture | None:
        """Take the next picture; with none left the worker is done, and a new one is needed."""
        with self._lock:
            if self._waiting:
                return self._waiting.pop()
            self._is_working = False
            return None

    def _work(self, file: Path) -> None:
        opened: zipfile.ZipFile | None = None
        try:
            while (wanted := self._next()) is not None:
                picture = None
                try:
                    opened = opened or zipfile.ZipFile(file)
                    picture = _load(opened, wanted)
                except Exception:  # noqa: BLE001
                    logger.exception(f'Error loading the wall\'s picture "{wanted.image}":')
                self._hand_back(wanted, picture)
        finally:
            if opened is not None:
                opened.close()

    def _hand_back(self, wanted: WantedPicture, picture: Image.Image | None) -> None:
        self._scheduler.schedule_once(lambda: self._on_loaded(wanted, picture))


def _load(opened: zipfile.ZipFile, wanted: WantedPicture) -> Image.Image:
    # The wall's pictures are encrypted, as the panels zip's are.
    picture = load_panel_pil(zipfile.Path(opened, wanted.image))
    if wanted.size[1] < picture.height:
        # Made to the size it is drawn, it is sharper than one the graphics card shrinks.
        picture = picture.resize(wanted.size, Image.Resampling.LANCZOS)
    if wanted.shape is not None:
        return cut_to_shape(picture, wanted.shape)
    return convert_mode(picture, "RGBA")
