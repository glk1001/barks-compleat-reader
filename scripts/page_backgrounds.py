"""The art behind each page of the how-to, the censorship fixes and the essay on them.

The how-to's backgrounds are not in the repo: each is a page of extra art already in
a volume's directory of fixes (``Fantagraphics-fixes-and-additions``), named here by
its volume and file. To use other art, or to give a longer how-to another page, edit
the list.

The censorship fixes' backgrounds are made by hand in an image editor, of the panels
the fixes are to, and belong to no volume: they are in the repo, in
``docs/censorship-backgrounds``, as ``page-1.jpg``, ``page-2.jpg``, ... To give a
longer document another page, add the next file.

The essay's (``docs/why-uncensored.md``) are two of the censorship fixes', until it has
art of its own.

``generate_how_to_pages.py``, ``generate_censorship_pages.py`` and
``generate_why_uncensored_pages.py`` lay their pages over them and ``generated_files.py``
records their hashes, so the pages are reported stale when one changes. Kept apart from
the generators so that the record's check need not import WeasyPrint, which only a Linux
machine is sure to have.
"""

from __future__ import annotations

import re
from pathlib import Path

from barks_fantagraphics.comics_consts import BARKS_ROOT_DIR
from barks_fantagraphics.comics_database import ComicsDatabase

# A list has one background per page, in page order: the Fantagraphics volume and the
# file in its fixes' images directory. Each is stretched to the stylesheet's page size.
type Backgrounds = tuple[tuple[int, str], ...]

HOW_TO_BACKGROUNDS: Backgrounds = (
    (7, "244.jpg"),
    (7, "242.jpg"),
    (9, "217.jpg"),
    (7, "243.jpg"),
    (8, "224.jpg"),
    (12, "249.jpg"),  # Scrooge afloat on his money: the page of Dollars and Cents
    (9, "216.jpg"),
    (7, "247.jpg"),
    (8, "248.jpg"),
    (12, "251.jpg"),
    (7, "254.jpg"),  # Donald and the boys with the square eggs
)

CENSORSHIP_BACKGROUNDS_DIR = Path(__file__).resolve().parent.parent / "docs/censorship-backgrounds"

# The first is general censorship. The second has "Deah dey blows!", which the essay's second page
# is about, and Foola Zoola of "Voodoo Hoodoo".
WHY_UNCENSORED_BACKGROUNDS: tuple[Path, ...] = (
    CENSORSHIP_BACKGROUNDS_DIR / "page-1.jpg",
    CENSORSHIP_BACKGROUNDS_DIR.parent / "why-uncensored-backgrounds/page-2.jpg",
)

_NUMBERED = re.compile(r"page-(\d+)\.jpg")


def numbered_backgrounds(directory: Path) -> list[Path]:
    """Return a directory's backgrounds in page order: ``page-1.jpg``, ``page-2.jpg``, ...

    The list runs to the highest number there, so a number left out is named all the
    same: the generator says that file is not found, and the record that it is missing.

    Args:
        directory: Where the backgrounds are (`CENSORSHIP_BACKGROUNDS_DIR`).

    Returns:
        A path for each page from the first to the highest numbered; none if the
        directory holds no such file, or is not there.

    """
    numbers = [
        int(match[1])
        for path in directory.glob("page-*.jpg")
        if (match := _NUMBERED.fullmatch(path.name))
    ]
    return [directory / f"page-{number}.jpg" for number in range(1, max(numbers, default=0) + 1)]


def fixes_root_dir() -> Path:
    """Return the directory holding every volume's fixes, which a machine may lack."""
    return ComicsDatabase(for_building_comics=False).get_fantagraphics_fixes_root_dir()


def background_paths(listed: Backgrounds) -> list[Path]:
    """Return a list's backgrounds on this machine, in page order."""
    database = ComicsDatabase(for_building_comics=False)
    return [
        database.get_fantagraphics_fixes_volume_image_dir(volume) / file_name
        for volume, file_name in listed
    ]


def backgrounds_by_name(listed: Backgrounds) -> dict[str, Path]:
    """Return a list's backgrounds under the names the record gives them.

    A name is the file's path from the Barks root, with forward slashes: the same on
    every machine, wherever its home directory is.
    """
    return {path.relative_to(BARKS_ROOT_DIR).as_posix(): path for path in background_paths(listed)}
