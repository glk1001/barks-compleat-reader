import json
import math
import os
import re
import shutil
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from enum import StrEnum
from itertools import groupby
from operator import itemgetter
from pathlib import Path
from typing import Any

from loguru import logger

from .barks_titles import ENUM_TO_STR_TITLE, Titles
from .comic_book import ComicBook, get_page_str
from .comic_book_info import (
    ONE_PAGERS,
    get_one_pager_fanta_vol_and_page,
    get_one_pager_issue_page,
)
from .comics_consts import RESTORABLE_PAGE_TYPES
from .comics_database import ComicsDatabase
from .ocr_file_paths import get_ocr_prelim_groups_json_filename
from .pages import get_page_num_str, get_srce_and_dest_pages_in_order
from .speech_markup import EMPHASIS_TAGS, same_text_ignoring_markup, strip_markup
from .speech_speakers import SpeakerCall, speaker_call_from_group


class OcrTypes(StrEnum):
    EASYOCR = "easyocr"
    PADDLEOCR = "paddleocr"


OCR_TYPE_DICT = {0: OcrTypes.EASYOCR, 1: OcrTypes.PADDLEOCR}

# The engines whose prelim group files a title's pages are read from. Each page once had a
# hand-corrected file per engine. Every volume has since been reviewed, the two files of a
# page were proved to hold the same reviewed data, and from the prelim repo's
# `two-engines-final` tag the easyocr file is the only one kept. `OcrTypes.PADDLEOCR` still
# names the raw OCR output and the engine-named files of older steps.
PRELIM_ENGINES: tuple[OcrTypes, ...] = (OcrTypes.EASYOCR,)


# The emphasis tags that may sit between a break marker and its line break. The pass
# tags a bold or italic run line by line, so a word broken inside one is stored as
# ``[b]SOME\u00ad[/b]\n[b]BODY[/b]``: the marker is not next to the ``\n`` it belongs to.
_TAGS_THEN_BREAK = r"((?:\[/?(?:" + "|".join(EMPHASIS_TAGS) + r")\])*)\n"
_HYPHEN_BREAK_RE = re.compile("-" + _TAGS_THEN_BREAK)
_SOFT_HYPHEN_BREAK_RE = re.compile("\u00ad" + _TAGS_THEN_BREAK)
_ZERO_WIDTH_SPACE_BREAK_RE = re.compile("\u200b" + _TAGS_THEN_BREAK)


def join_line_breaks(stored_text: str) -> str:
    """Join the line breaks a lettered word was split across, as ``ai_text`` does.

    A hyphen keeps its line's hyphen; a soft hyphen or a zero-width space marked a
    break the word never had, so both go. Markup is left alone: this is the one
    step between the stored text and ``SpeechText.ai_text_markup``, and
    ``strip_markup`` of the result is ``ai_text``, the text the entity tagger reads.

    Emphasis tags between a marker and its line break do not hide the break: they
    are kept and the break is joined across them, so that joining and then stripping
    the markup gives the same text as stripping it and then joining.

    Args:
        stored_text: A group's ``ai_text`` value as read from disk.

    Returns:
        The text with its lettering breaks joined.

    """
    joined = _HYPHEN_BREAK_RE.sub(r"-\1", stored_text)
    joined = _SOFT_HYPHEN_BREAK_RE.sub(r"\1", joined)
    return _ZERO_WIDTH_SPACE_BREAK_RE.sub(r"\1", joined)


@dataclass(frozen=True, slots=True)
class SpeechText:
    """One OCR speech group's text and geometry.

    Three views of the text, and picking the wrong one is the trap this class
    exists to close:

    - ``raw_ai_text`` -- byte-for-byte what is on disk, emphasis markup and soft
      hyphens included.  This is the editable copy; saving writes it back.
    - ``ai_text`` -- **plain text**, with emphasis markup stripped and hyphenated
      line breaks joined.  The default, and what every consumer wants unless it
      is rendering: the search index, the entity tagger, width-fit measurement.
    - ``ai_text_markup`` -- joined like ``ai_text`` but with ``[b]``/``[i]`` tags
      left in, for the reader, which renders Kivy markup natively.

    ``ai_text`` is the stripped one deliberately.  A consumer that has never
    heard of emphasis gets correct text by doing the obvious thing, and only a
    caller that actively wants tags can get them.

    ``speaker`` is the vision pass's speaker call for the group, or ``None``
    where none has been made (whole later volumes, and a few pages in the
    finished ones).  It is read-only through this class: the tools that set
    it write the page JSON directly, and ``save_group`` writes back only
    ``ai_text``.
    """

    group_id: str
    panel_num: int
    raw_ai_text: str
    ai_text: str
    ai_text_markup: str
    type: str
    text_box: list[tuple[int | float, int | float]]
    speaker: SpeakerCall | None = None

    @classmethod
    def from_stored(
        cls,
        group_id: str,
        panel_num: int,
        stored_text: str,
        type_: str,
        text_box: list[tuple[int | float, int | float]],
        speaker: SpeakerCall | None = None,
    ) -> "SpeechText":
        """Build from the text as stored on disk, deriving the other two views.

        The only place the relationship between the three is defined, so that a
        caller cannot construct a group whose ``ai_text`` disagrees with its
        ``ai_text_markup``.

        Args:
            group_id: The group's key in the page JSON.
            panel_num: Panel number, or -1 when unplaced.
            stored_text: The group's ``ai_text`` value as read from disk.
            type_: The group's ``type`` field.
            text_box: The group's four corner points.
            speaker: The group's speaker call, if it has one.

        Returns:
            A ``SpeechText`` with all three text views consistent.

        """
        joined = join_line_breaks(stored_text)
        return cls(
            group_id=group_id,
            panel_num=panel_num,
            raw_ai_text=stored_text,
            ai_text=strip_markup(joined),
            ai_text_markup=joined,
            type=type_,
            text_box=text_box,
            speaker=speaker,
        )

    def with_stored_text(self, stored_text: str) -> "SpeechText":
        """Return a copy carrying new text, with the derived views recomputed.

        The editor rewrites text as the user types.  Using ``dataclasses.replace``
        to set ``raw_ai_text`` alone would leave ``ai_text`` holding the text from
        before the edit, which is the sort of quiet inconsistency the three views
        are meant to prevent.  The speaker call rides along unchanged: an edit
        to the words is not a change of who said them.

        Args:
            stored_text: The new text, in its on-disk form.

        Returns:
            A new ``SpeechText`` with all three views consistent.

        """
        return SpeechText.from_stored(
            group_id=self.group_id,
            panel_num=self.panel_num,
            stored_text=stored_text,
            type_=self.type,
            text_box=self.text_box,
            speaker=self.speaker,
        )


# Vertical bucket size (px) for spatial sorting — bubbles whose min_y values
# fall in the same bucket are treated as the same row and sorted left-to-right.
_Y_BUCKET_PX = 100

# A group's place in its panel's reading order, counted from 1, where a person has had to
# give it one: a caption set half way down the side of its panel is read first, and where
# its box is does not say so. Few groups have it, and it means nothing outside the panel.
ORDER_IN_PANEL_KEY = "order_in_panel"


def move_group_to_panel(group: dict[str, Any], panel_num: int) -> None:
    """Put a group in another panel of its page.

    A place in the reading order that was given by hand is dropped, as it was a place in
    the old panel. A panel that has only been renumbered is not another panel: set
    ``panel_num`` itself for that.

    Args:
        group: One group's JSON dict, changed in place.
        panel_num: The number of the panel it is in now, or -1 for none.

    """
    if panel_num != group.get("panel_num"):
        group.pop(ORDER_IN_PANEL_KEY, None)
    group["panel_num"] = panel_num


def _get_order_in_panel(group: dict) -> float:
    """Return the place a group was given in its panel, or infinity if it has none."""
    order = group.get(ORDER_IN_PANEL_KEY)
    if order is None:
        return math.inf
    if not isinstance(order, int) or isinstance(order, bool) or order < 1:
        msg = f"OCR group's {ORDER_IN_PANEL_KEY} must be a whole number from 1: {group}"
        raise ValueError(msg)
    return order


def _group_sort_key(group: dict) -> tuple[int, float, float, float]:
    """Sort key for OCR groups: (panel_num, order_in_panel, bucketed_y, min_x).

    panel_num -1 sorts last. The groups of a panel that were given a place in it come
    first, in that order, and the rest follow by position.
    """
    panel_num = int(group.get("panel_num", -1))
    text_box = group.get("text_box", [])
    if not text_box:
        msg = f"OCR group has empty text_box: {group}"
        raise ValueError(msg)
    min_y = min(p[1] for p in text_box)
    min_x = min(p[0] for p in text_box)
    sort_panel = panel_num if panel_num >= 0 else 999
    bucket_y = round(min_y / _Y_BUCKET_PX) * _Y_BUCKET_PX
    return sort_panel, _get_order_in_panel(group), bucket_y, min_x


@dataclass(frozen=True, slots=True)
class SpeechPageGroup:
    fanta_vol: int
    title: Titles
    ocr_index: OcrTypes
    fanta_page: str
    comic_page: str
    speech_groups: dict[str, SpeechText]
    speech_page_json: dict[str, Any]
    ocr_prelim_groups_json_file: Path

    def get_panel_groups(self) -> dict[int, list[SpeechText]]:
        """Return the page's speech groups by panel number, leaving out those in no panel."""
        # Sort by panel_num is required for groupby
        items = sorted(
            (s for s in self.speech_groups.values() if s.panel_num != -1),
            key=lambda s: s.panel_num,
        )
        return {k: list(g) for k, g in groupby(items, key=lambda s: s.panel_num)}

    def has_group_changed(self) -> bool:
        """Return whether any group's text differs from the text loaded."""
        return _has_speech_page_group_changed(self)

    def groups_with_text_changes(self) -> list[str]:
        """Group ids whose *plain text* differs from disk, ignoring emphasis edits.

        ``has_group_changed`` answers "is there anything to save", and must stay
        sensitive to markup or an emphasis edit would be silently dropped.  This
        answers the different question "did the words change", which is what the
        correction-rate measurement counts.  Re-running the vision pass and
        changing only which words are bold must not register as a text
        correction against the 1.5% baseline.

        Returns:
            The ids of groups whose stripped text differs from what is on disk.

        """
        return _groups_with_text_changes(self)

    def save_group(self, to_file: Path | None = None, backup_file: Path | None = None) -> bool:
        """Write the groups' texts back to the prelim file, if any has changed.

        Args:
            to_file: The file to write, or None for the file loaded.
            backup_file: Where to copy the old file first, or None for no copy.

        Returns:
            Whether anything was written.

        """
        return _save_speech_page_group(self, to_file, backup_file)

    def save_json(self, to_file: Path | None = None, backup_file: Path | None = None) -> None:
        """Write the page's JSON to the prelim file as it stands.

        Args:
            to_file: The file to write, or None for the file loaded.
            backup_file: Where to copy the old file first, or None for no copy.

        """
        _save_speech_page_group_json(self, to_file, backup_file)

    def renumber_groups(self) -> bool:
        """Sort groups by panel_num then spatial position, and renumber sequentially.

        Groups are sorted by (panel_num, min_y, min_x) so that both OCR engines
        produce the same ordering for the same page.  Groups with panel_num == -1
        sort last.  A group with an ``order_in_panel`` goes by that instead, ahead
        of the groups of its panel that have none.

        ``speech_groups`` is rekeyed to the new ids in the same step.  It used
        to be left behind under the old ids, and ``save_group()`` — which looks
        up the page JSON by ``speech_groups``' keys — would then write one
        group's text over another's, or KeyError on ids the renumber had
        retired.

        Returns True if ordering or numbering changed.
        """
        groups = self.speech_page_json.get("groups", {})
        old_items = list(groups.items())
        sorted_items = sorted(old_items, key=lambda kv: _group_sort_key(kv[1]))
        renumbered = {str(i): value for i, (_, value) in enumerate(sorted_items)}

        expected_keys = [str(i) for i in range(len(groups))]
        old_keys = list(groups.keys())
        old_values = [v for _, v in old_items]
        new_values = [v for _, v in sorted_items]
        if old_keys == expected_keys and old_values == new_values:
            return False

        # speech_groups is a subset of the JSON groups (page numbers are
        # excluded at load), so walk the JSON order and carry over what exists.
        rekeyed: dict[str, SpeechText] = {}
        for i, (old_id, _) in enumerate(sorted_items):
            speech_text = self.speech_groups.get(old_id)
            if speech_text is not None:
                rekeyed[str(i)] = replace(speech_text, group_id=str(i))
        if len(rekeyed) != len(self.speech_groups):
            msg = "speech_groups holds ids not present in the page JSON; cannot renumber."
            raise ValueError(msg)

        # The dataclass is frozen, so the field cannot be rebound — but the
        # dict can be rebuilt in place. The two views must move together.
        self.speech_groups.clear()
        self.speech_groups.update(rekeyed)

        self.speech_page_json["groups"] = renumbered
        return True


@dataclass(frozen=True, slots=True)
class MissingPrelimPage:
    """A page/engine whose prelim OCR JSON file does not exist."""

    fanta_page: str
    ocr_index: OcrTypes
    json_file: Path


@dataclass(frozen=True, slots=True)
class SpeechGroups:
    _comics_database: ComicsDatabase
    # Each story's volume and page map, once worked out: an index build asks for a
    # story's twice (is a one-pager's page in it, then its bubbles), and each asking
    # opens the comic book. Kept for this object's life, so one made before a
    # story's pages change does not see the change.
    _story_pages: dict[Titles, tuple[int, dict[str, str]]] = field(
        default_factory=dict, init=False, repr=False, compare=False
    )

    def get_titles_with_speech(self, volumes: list[int]) -> list[tuple[str, Titles]]:
        """Return every title whose speech is read on its own in ``volumes``.

        These are the volumes' stories, and the located one-pagers in them that no
        story has as a page. A one-pager a story carries is read as that story's
        page, so its bubbles belong to the story; one that no story carries has
        only its page in its home volume, and is listed here under its own title
        so that its bubbles are not left out. No page is read under two of the
        titles returned.

        Args:
            volumes: The Fantagraphics volumes.

        Returns:
            ``(title string, title)`` pairs, sorted by title string.

        """
        stories = [
            (title_str, fanta_info.comic_book_info.title)
            for title_str, fanta_info in (
                self._comics_database.get_configured_titles_in_fantagraphics_volumes(
                    volumes, exclude_non_comics=True
                )
            )
        ]
        one_pagers = [
            (ENUM_TO_STR_TITLE[title], title)
            for title in self._one_pagers_no_story_carries(
                volumes, [title for _title_str, title in stories]
            )
        ]

        return sorted(stories + one_pagers, key=itemgetter(0))

    def _one_pagers_no_story_carries(
        self, volumes: list[int], stories: list[Titles]
    ) -> list[Titles]:
        """Return the located one-pagers in ``volumes`` whose page is in no story's page map."""
        title_at: dict[tuple[int, str], Titles] = {}
        for title in ONE_PAGERS:
            located = self._one_pager_volume_and_pages(title)
            if located is None:
                continue
            volume, srce_to_dest = located
            if volume in volumes:
                for srce_page in srce_to_dest:
                    title_at[(volume, srce_page)] = title

        # Only a story of a one-pager's own volume can carry its page.
        volumes_to_read = {volume for volume, _page in title_at}
        for story in stories:
            volume = self._comics_database.get_fanta_volume_int_for(story)
            if volume not in volumes_to_read:
                continue
            _volume, srce_to_dest = self._story_volume_and_pages(story)
            for srce_page in srce_to_dest:
                title_at.pop((volume, srce_page), None)

        return list(title_at.values())

    # TODO: Have a way to get with/with json and ocr file.
    def get_speech_page_groups(
        self, title: Titles, *, skip_missing: bool = False
    ) -> list[SpeechPageGroup]:
        """Load every page of a title, once per engine in ``PRELIM_ENGINES``.

        Args:
            title: The title to load.
            skip_missing: When True, a page whose prelim OCR JSON file does not
                exist is warned about and left out instead of aborting the whole
                title. Only an absent file is tolerated — an unreadable or
                malformed one still raises. Default False so that a gap in the
                OCR data stays loud for callers that cannot survive one, such as
                the search-index builders.

        Returns:
            The loaded page groups, in page order.

        """
        # The volume the files were looked for in, not one asked for again: a
        # one-pager's is where it was located, whatever its series says.
        volume, _srce_to_dest = self._volume_and_pages(title)

        speech_page_groups: list[SpeechPageGroup] = []
        for srce_page, dest_page, ocr_index, json_file in self._iter_prelim_pages(title):
            if skip_missing and not json_file.is_file():
                logger.warning(f'No prelim OCR file - skipping page: "{json_file}".')
                continue
            speech_page_groups.append(
                get_speech_page_group(
                    self._comics_database, volume, title, ocr_index, srce_page, dest_page
                )
            )

        return speech_page_groups

    def get_missing_prelim_pages(self, title: Titles) -> list[MissingPrelimPage]:
        """Return the title's pages that have no prelim OCR JSON file.

        These are gaps in the OCR data rather than pages to be ignored: pages
        excluded by ``_get_srce_page_to_dest_page_map`` never appear here.

        Args:
            title: The title to check.

        Returns:
            One entry per missing page and engine in ``PRELIM_ENGINES``, in page order.

        """
        return [
            MissingPrelimPage(srce_page, ocr_index, json_file)
            for srce_page, _dest_page, ocr_index, json_file in self._iter_prelim_pages(title)
            if not json_file.is_file()
        ]

    def _iter_prelim_pages(self, title: Titles) -> Iterator[tuple[str, str, OcrTypes, Path]]:
        """Yield (srce_page, dest_page, ocr_index, prelim_json_file) for a title.

        Only the engines in ``PRELIM_ENGINES``: no other engine's prelim file is read,
        or reported missing, whatever is on disk.
        """
        volume, srce_to_dest = self._volume_and_pages(title)

        for srce_page, dest_page in srce_to_dest.items():
            for ocr_index in PRELIM_ENGINES:
                json_file = get_ocr_prelim_groups_json_file(
                    self._comics_database, volume, srce_page, ocr_index
                )
                yield srce_page, dest_page, ocr_index, json_file

    def _volume_and_pages(self, title: Titles) -> tuple[int, dict[str, str]]:
        """Return the volume a title's pages are read from and its srce->dest page map.

        The one answer to where a title's prelim OCR files are: what looks for a
        file and what reads it both ask here, so they cannot name two volumes.
        """
        located = self._one_pager_volume_and_pages(title)
        return located if located is not None else self._story_volume_and_pages(title)

    def _story_volume_and_pages(self, story: Titles) -> tuple[int, dict[str, str]]:
        """Return a story's volume and its srce->dest page map, worked out once."""
        if story not in self._story_pages:
            volume = self._comics_database.get_fanta_volume_int_for(story)
            comic = self._comics_database.get_comic_book_for(story)
            self._story_pages[story] = (volume, self._get_srce_page_to_dest_page_map(comic))
        return self._story_pages[story]

    @staticmethod
    def _one_pager_volume_and_pages(title: Titles) -> tuple[int, dict[str, str]] | None:
        """Return a located one-pager's volume and its single srce->dest page map.

        One-pagers have no ``.ini``, so ``get_comic_book_for`` cannot resolve them
        and the ordinary route raises ``TitleNotFoundError`` -- which is why a
        one-pager could not be prepped at all. Nothing here needs a ``ComicBook``:
        ``ONE_PAGER_LOCATIONS`` already holds the host volume and page, and the
        prelim OCR path is built from volume and page alone.

        Returns None for anything that is not a *located* one-pager, so every other
        title -- and the errors an unlocated one raises -- is unchanged.
        """
        volume, fanta_page = get_one_pager_fanta_vol_and_page(title)
        if volume is None or fanta_page is None:
            return None

        srce_page = get_page_str(fanta_page)
        # `comic_page` means the page within the originally published comic
        # everywhere else, and for a one-pager that is its issue page. Where that
        # is not recorded, fall back to the Fantagraphics page rather than invent
        # a number.
        issue_page = get_one_pager_issue_page(title)
        dest_page = get_page_str(issue_page) if issue_page is not None else srce_page
        return volume, {srce_page: dest_page}

    @staticmethod
    def _get_srce_page_to_dest_page_map(comic: ComicBook) -> dict[str, str]:
        srce_dest_map = {}

        # Deliberately the geometry-free variant. This wants the page mapping
        # and nothing else, and `get_sorted_srce_and_dest_pages_with_dimensions`
        # would first demand a panel-segments file for every page, no older than its image.
        # The one-pager skip below discards all 133 pages of the synthetic
        # "All One-Pagers" collection -- whose pages have no segments file, and
        # should not -- but it only runs *after* the page list is built, so
        # loading the geometry here failed the whole title before the skip
        # could reach it.
        srce_and_dest_pages = get_srce_and_dest_pages_in_order(comic, get_full_paths=True)
        for srce, dest in zip(
            srce_and_dest_pages.srce_pages, srce_and_dest_pages.dest_pages, strict=True
        ):
            if srce.page_type not in RESTORABLE_PAGE_TYPES:
                continue
            srce_page = Path(srce.page_filename).stem
            # A one-pager reprinted from another volume: its source image is a
            # symlink to that volume's page, which is where the OCR lives. Never
            # OCR work here, so not a gap either.
            if comic.get_srce_original_fixes_story_file(srce_page).is_symlink():
                continue
            srce_dest_map[srce_page] = get_page_num_str(dest)

        return srce_dest_map


def get_ocr_prelim_groups_json_file(
    comics_database: ComicsDatabase, volume: int, srce_page: str, ocr_index: OcrTypes
) -> Path:
    """Return the path of one page/engine's prelim OCR groups JSON file.

    Args:
        comics_database: The comics database, used to locate the volume's dir.
        volume: The Fantagraphics volume number.
        srce_page: The source page number, e.g. "078".
        ocr_index: Which OCR engine's file to name.

    Returns:
        The file's path, whether or not it exists.

    """
    ocr_prelim_dir = comics_database.get_fantagraphics_restored_ocr_prelim_volume_dir(volume)
    return ocr_prelim_dir / get_ocr_prelim_groups_json_filename(srce_page, ocr_index)


def get_speech_page_group(
    comics_database: ComicsDatabase,
    volume: int,
    title: Titles,
    ocr_index: OcrTypes,
    srce_page: str,
    dest_page: str,
) -> SpeechPageGroup:
    """Load one page's speech groups, as one OCR engine read them.

    Args:
        comics_database: The comics database, which knows where the prelim files are.
        volume: The Fantagraphics volume the page is in.
        title: The title the page belongs to.
        ocr_index: The OCR engine.
        srce_page: The page's number in the volume.
        dest_page: The page's number in the comic.

    Returns:
        The page's groups, with the JSON and the file they were loaded from.

    """
    ocr_prelim_groups_json_file = get_ocr_prelim_groups_json_file(
        comics_database, volume, srce_page, ocr_index
    )
    speech_groups, speech_groups_json = _get_speech_text_list(ocr_prelim_groups_json_file)

    return SpeechPageGroup(
        fanta_vol=volume,
        title=title,
        ocr_index=ocr_index,
        fanta_page=srce_page,
        comic_page=dest_page,
        speech_groups=speech_groups,
        speech_page_json=speech_groups_json,
        ocr_prelim_groups_json_file=ocr_prelim_groups_json_file,
    )


def _get_speech_text_list(
    ocr_prelim_groups_json_file: Path,
) -> tuple[dict[str, SpeechText], dict[str, Any]]:
    try:
        ocr_prelim_group = json.loads(ocr_prelim_groups_json_file.read_text())
    except Exception as e:
        msg = f'Error reading ocr_prelim_groups: "{ocr_prelim_groups_json_file}". Exception: {e}'
        raise ValueError(msg) from e

    speech_groups = {}
    for group_id, group in ocr_prelim_group["groups"].items():
        if _is_page_number(group):
            continue

        speech_groups[group_id] = SpeechText.from_stored(
            group_id=group_id,
            panel_num=group["panel_num"],
            stored_text=group["ai_text"],
            type_=group["type"],
            text_box=group["text_box"],
            speaker=speaker_call_from_group(group),
        )

    return speech_groups, ocr_prelim_group


def _is_page_number(group: dict[str, Any]) -> bool:
    notes = group.get("notes")
    return int(group["panel_num"]) == -1 and bool(notes) and "page number" in notes.lower()


def _has_speech_page_group_changed(speech_page_group: SpeechPageGroup) -> bool:
    stored = speech_page_group.speech_page_json["groups"]
    return any(
        speech_text.raw_ai_text != stored[group_id]["ai_text"]
        for group_id, speech_text in speech_page_group.speech_groups.items()
    )


def _groups_with_text_changes(speech_page_group: SpeechPageGroup) -> list[str]:
    stored = speech_page_group.speech_page_json["groups"]
    return [
        group_id
        for group_id, speech_text in speech_page_group.speech_groups.items()
        if not same_text_ignoring_markup(speech_text.raw_ai_text, stored[group_id]["ai_text"])
    ]


def _save_speech_page_group(
    speech_page_group: SpeechPageGroup,
    to_file: Path | None,
    backup_file: Path | None,
) -> bool:
    speech_page_json = speech_page_group.speech_page_json

    # Only `ai_text` is written back, and into the group dict as loaded, so
    # every other key on disk -- the speaker call and its review bookkeeping
    # among them -- survives untouched. `SpeechText.speaker` is read-only here.
    need_to_save = False
    for group_id, speech_text in speech_page_group.speech_groups.items():
        if speech_text.raw_ai_text != speech_page_json["groups"][group_id]["ai_text"]:
            need_to_save = True
            speech_page_json["groups"][group_id]["ai_text"] = speech_text.raw_ai_text

    if need_to_save:
        _save_speech_page_group_json(speech_page_group, to_file, backup_file)

    return need_to_save


def _save_speech_page_group_json(
    speech_page_group: SpeechPageGroup,
    to_file: Path | None,
    backup_file: Path | None,
) -> None:
    speech_page_json = speech_page_group.speech_page_json

    if to_file is None:
        to_file = speech_page_group.ocr_prelim_groups_json_file
    assert to_file is not None
    if backup_file and to_file.is_file():
        # Copy rather than rename. A rename cannot cross a filesystem boundary,
        # and the backup directory may well be on another disk — it is a symlink
        # to the 2 TB drive here, which made every editor save raise
        # "Invalid cross-device link". Copying is also safer in its own right:
        # the original stays in place until the new content is written, whereas
        # a rename moves it away first and loses it if the write then fails.
        backup_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(to_file, backup_file)

    # Written beside the file and swapped in whole: opening the file itself for
    # writing empties it first, so a crash, a full disk or a value json cannot
    # write would leave the page's groups and speaker calls lost or cut short.
    temp_file = to_file.with_name(f".{to_file.name}.{os.getpid()}.saving")
    try:
        with temp_file.open("w") as f:
            json.dump(speech_page_json, f, indent=4)
            f.flush()
            os.fsync(f.fileno())
        temp_file.replace(to_file)
    except BaseException:
        temp_file.unlink(missing_ok=True)
        raise
