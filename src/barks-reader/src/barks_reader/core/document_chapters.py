"""Document chapters found on disk: a folder of document folders, one tree node each.

A many-part document, such as the illustrated history, is a folder holding one folder of page
images per part (``illustrated-history/03-learning-the-medium/page-001.png``, ...). Each part
folder names itself in a ``document.json`` beside its pages, ``{"title": "Learning the
Medium"}``, so a new part needs no code change. The barks-wiki illustrated history writes
these folders (``barks-wiki/scripts/history_reader.py``).

The parts come in folder-name order. A folder with no page images is left out, and so, with
a warning, is one that cannot be listed; one with no readable ``document.json`` is titled by
its folder name, with a warning. A missing root, or one that cannot be listed, means no
parts: the folder is optional, so it is not among the reader's required directories.

The parts read as one book: a page turn past a part's last page opens the next part, and
one back from its first page the part before (``adjacent_chapter``, which the document
reader asks).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from loguru import logger

from . import log_markers

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

PAGE_IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png"})
DOCUMENT_INFO_FILE = "document.json"

_NUMBER_IN_NAME = re.compile(r"([0-9]+)")


@dataclass(frozen=True, slots=True)
class DocumentChapter:
    """One part of a many-part document: its folder of pages and its title."""

    doc_dir: Path
    title: str


def has_page_images(doc_dir: Path) -> bool:
    """Return whether a folder holds at least one page image.

    Args:
        doc_dir: The folder.

    Returns:
        True if any file in it has a page-image extension.

    """
    return any(p.suffix.lower() in PAGE_IMAGE_EXTENSIONS for p in doc_dir.iterdir())


def list_document_pages(doc_dir: Path) -> list[Path]:
    """Return a document folder's page images, in the order of their numbers.

    Going by the letters alone would put ``page-10.jpg`` before ``page-2.jpg``.

    Args:
        doc_dir: The folder.

    Returns:
        The page images; none when the folder is missing or cannot be listed, which
        is logged rather than raised (the caller is a press on the document's row).

    """
    try:
        return sorted(
            (p for p in doc_dir.iterdir() if p.suffix.lower() in PAGE_IMAGE_EXTENSIONS),
            key=_page_order,
        )
    except OSError as e:
        logger.warning(log_markers.DOCUMENT_FOLDER_UNREADABLE.format(path=doc_dir, error=e))
        return []


def find_document_chapters(root: Path) -> list[DocumentChapter]:
    """Return the parts of a many-part document, in folder-name order.

    Args:
        root: The folder holding one folder per part.

    Returns:
        The parts; none when the root does not exist.

    """
    if not root.is_dir():
        return []
    try:
        doc_dirs = sorted(p for p in root.iterdir() if p.is_dir())
    except OSError as e:
        logger.warning(log_markers.DOCUMENT_FOLDER_UNREADABLE.format(path=root, error=e))
        return []
    chapters = []
    for doc_dir in doc_dirs:
        try:
            has_pages = has_page_images(doc_dir)
        except OSError as e:
            logger.warning(log_markers.DOCUMENT_FOLDER_UNREADABLE.format(path=doc_dir, error=e))
            continue
        if not has_pages:
            logger.debug(log_markers.DOCUMENT_CHAPTER_NO_PAGES.format(path=doc_dir))
            continue
        chapters.append(DocumentChapter(doc_dir, _chapter_title(doc_dir)))
    return chapters


def adjacent_chapter(
    chapters: Sequence[DocumentChapter], doc_dir: Path, step: int
) -> DocumentChapter | None:
    """Return the part `step` places on from the one in `doc_dir`, if there is one.

    Args:
        chapters: The document's parts, in reading order.
        doc_dir: The folder of the part to step from.
        step: How many parts on: 1 for the next, -1 for the one before.

    Returns:
        The part, or None when `doc_dir` is not one of the parts or the step leaves them.

    """
    index = next((i for i, c in enumerate(chapters) if c.doc_dir == doc_dir), None)
    if index is None or not 0 <= index + step < len(chapters):
        return None
    return chapters[index + step]


def _page_order(page: Path) -> tuple[list[str | int], str]:
    # Split on a captured pattern, the numbers are always the odd parts: so two names are
    # compared text with text and number with number.
    parts = _NUMBER_IN_NAME.split(page.name)
    return [int(part) if i % 2 else part for i, part in enumerate(parts)], page.name


def _chapter_title(doc_dir: Path) -> str:
    info_path = doc_dir / DOCUMENT_INFO_FILE
    try:
        title = json.loads(info_path.read_text(encoding="utf-8"))["title"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        logger.warning(log_markers.DOCUMENT_CHAPTER_UNTITLED.format(path=info_path, error=e))
        return doc_dir.name
    if not isinstance(title, str) or not title.strip():
        logger.warning(
            log_markers.DOCUMENT_CHAPTER_UNTITLED.format(path=info_path, error="no title")
        )
        return doc_dir.name
    return title.strip()
