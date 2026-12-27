#!/usr/bin/env python
# ruff: noqa: T201

"""Find the panels each character is in, and cut the tiles of the wall of characters.

The wall (``docs/plans/character-wall.md``) has one tile for each character with a tag, and
for Donald, Scrooge and the nephews, who have none. Who speaks in which panel is the
preliminary OCR's, which story a page is of the search index's, and what it looks like the
restored page's. So this runs only on a machine with the image pipeline's directories.
``character_tiles.py`` ranks the panels and works out the boxes.

There are three steps:

1. ``--sheets-dir`` writes sheets of the best panels of each character that has no picture
   yet, with a grid of tenths over each, and beside each sheet a text file that says who to
   look for and what they say. Whoever reads them (a person, or Claude) adds a line for each
   character to ``character_tile_boxes.txt``.
2. ``--review-file`` writes the wall as one HTML file, its pictures inside it. Pressing a
   tile there shows the character's other panels, and a frame to move the crop with. The
   page gives the lines for ``character_tile_choices.txt``.
3. With the lines in that file, this is run again.

With ``--wall-file`` it writes the file the app reads (``core/character_wall.py``), its tiles
encrypted as the panels zip's pictures are, so ``.env.runtime`` must have BARKS_ZIPS_KEY.
Record it then, with ``generated_files.py --record characters``. The tiles are cut from the
restored pages at four times their size, which is what makes a small figure sharp. The
other panels on the review page are smaller, and are not.

Usage:
    uv run scripts/generate_character_tiles.py \
        --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" \
        --review-file build/character-wall.html \
        --wall-file "~/opt/barks-reader/Reader Files/Characters.zip"
"""
# cspell:ignore chunksize getbands

from __future__ import annotations

import base64
import io
import json
import os
import re
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Final, NamedTuple

import typer
from barks_fantagraphics.barks_tags import get_tag_titles
from barks_fantagraphics.barks_tags_data import (
    BARKS_HEARD_ONLY,
    BARKS_TAG_GROUPS,
    BARKS_TAGGED_PAGES,
    ONE_OFF_CHARACTER_LETTERS,
)
from barks_fantagraphics.barks_tags_enums import TagGroups, Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM
from barks_fantagraphics.comic_book_info import (
    ONE_PAGERS,
    get_one_pager_fanta_vol_and_page,
    get_one_pager_file,
)
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.panel_boxes import TitlePanelBoxes
from barks_fantagraphics.speech_groupers import PRELIM_ENGINES, get_ocr_prelim_groups_json_file
from barks_fantagraphics.speech_speakers import NON_CHARACTER_SPEAKERS
from barks_fantagraphics.speech_types import BACKGROUND, SOUND_EFFECT, TITLE
from barks_fantagraphics.whoosh_search_engine import SearchEngine
from barks_reader.core.character_wall import CharacterTile
from barks_reader.core.speech_statistics import DONALD, NEPHEWS, SCROOGE, VOICES, story_of
from barks_reader.core.wall_file import TILES_DIR
from character_tiles import (
    BOXES_FILE,
    CHOICES_FILE,
    OWN_PICTURES_DIR,
    WHOLE_PANEL,
    Picture,
    Sighting,
    check_names,
    picture_of,
    ranked,
    read_notes,
    read_own_pictures,
    read_pictures,
    tile_crop,
)
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont
from sound_effect_tiles import Box, ChoicesError, Place
from wall_zip import KEY_VARIABLE, write_wall_file

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from barks_fantagraphics.panel_boxes import PagePanelBoxes

REPO_ROOT: Final = Path(__file__).resolve().parent.parent
REVIEW_TEMPLATE: Final = Path(__file__).with_name("character_tile_review.html")

# The wall's names for the three with no tag, in the order they open it.
UNTAGGED: Final = {
    "Donald Duck": DONALD.speakers,
    "Uncle Scrooge": SCROOGE.speakers,
    "Huey, Dewey and Louie": NEPHEWS.speakers,
}
# The tags of the character groups that sort stories, and are no character's.
_SORTING_TAGS: Final = frozenset({Tags.GYRO_IN_GG, Tags.GYRO_NOT_IN_GG, Tags.SCROOGE_NOT_IN_US})
# A character in more stories than this has one panel shown from each, and not several of one.
_FEW_STORIES: Final = 3
# How many panels the review page has of a character in few stories, and in many.
_MAX_SHOWN: Final = 8
_MAX_SHOWN_OF_MANY: Final = 24
# How many of them are on the sheets.
_MAX_ON_SHEET: Final = 4
_MAX_ON_SHEET_OF_MANY: Final = 12

# The one-pagers by their page. The index has one under the story it is printed beside.
_ONE_PAGER_AT: Final = {
    (volume, f"{page:03}"): title
    for title in ONE_PAGERS
    for volume, page in [get_one_pager_fanta_vol_and_page(title)]
    if volume and page
}

_WORDLESS_TYPES: Final = frozenset({SOUND_EFFECT, BACKGROUND, TITLE})
_OFF_PANEL: Final = "off-panel"
_PLACING_CUES: Final = frozenset({"balloon-tail", "sole-figure"})

# A tile's height in pixels: a row of the wall on a page as tall as a 4K screen. It is lower
# where there is less of the drawing than that.
TILE_HEIGHT: Final = 400
_TILE_QUALITY: Final = 88

_PANEL_HEIGHT: Final = 340
_PANEL_QUALITY: Final = 62
_SHEET_COLUMNS: Final = 4
_SHEET_ROWS: Final = 4
_CELL: Final = (470, 410)
_CELL_LABEL: Final = 22


@dataclass(frozen=True, slots=True)
class Character:
    """One character of the wall.

    Args:
        name: The tag's name, or that of one of ``UNTAGGED``.
        speakers: The names the OCR has for who is speaking that are this character.
        titles: The stories the character is seen in: empty for one with no tag, who may be
            in any.
        num_stories: How many stories are tagged with the character: 0 for one with no tag.
        marked: The pages of the stories the character is marked on, by story.

    """

    name: str
    speakers: frozenset[str]
    titles: frozenset[str] = frozenset()
    num_stories: int = 0
    marked: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def is_in_many(self) -> bool:
        """Return whether the character is in too many stories to show several panels of one."""
        return not self.titles or len(self.titles) > _FEW_STORIES


@dataclass(frozen=True, slots=True)
class WallTile:
    """One character's place on the wall, and on the review page.

    Args:
        character: The character.
        picture: The panel and the box as cut, or None if there is none.
        proposed: The same as it is without the choice made by hand, if there is one.
        shown: The panels to choose from: the picture's, the proposed one's, and the best others.

    """

    character: Character
    picture: Picture | None
    proposed: Picture | None
    shown: tuple[Sighting, ...]


class CutTile(NamedTuple):
    """A tile as the app has it: a JPEG, and its width over its height."""

    image: bytes
    aspect: float


def wall_characters() -> list[Character]:
    """Return the characters that may have a tile, in the wall's order.

    Returns:
        Donald, Scrooge and the nephews, and then the tagged characters: those in the most
        stories first, and those in as many by the year of the first. One who is only ever
        heard is not there.

    """
    voice_speakers = {voice.name: voice.speakers for voice in VOICES}
    groups = (*ONE_OFF_CHARACTER_LETTERS, TagGroups.SECONDARY_CHARACTERS)
    groups += (TagGroups.PRIMARY_CHARACTERS, TagGroups.PIG_VILLAINS)
    tags = {tag for group in groups for tag in BARKS_TAG_GROUPS[group] if isinstance(tag, Tags)}
    characters = []
    for tag in tags - _SORTING_TAGS:
        all_titles = get_tag_titles(tag)
        seen_in = {title for title in all_titles if (tag, title) not in BARKS_HEARD_ONLY}
        if not seen_in:
            continue
        marked = {
            ENUM_TO_STR_TITLE[title]: tuple(BARKS_TAGGED_PAGES.get((tag, title), ()))
            for title in seen_in
        }
        characters.append(
            Character(
                name=tag.value,
                speakers=voice_speakers.get(tag.value, frozenset({tag.value})),
                titles=frozenset(marked),
                num_stories=len(all_titles),
                marked=marked,
            )
        )
    characters.sort(key=_wall_order)
    return [*(Character(name, speakers) for name, speakers in UNTAGGED.items()), *characters]


def _wall_order(character: Character) -> tuple[int, tuple[int, int], str]:
    """Return what the tagged characters are sorted by."""
    infos = [story_of(title) for title in character.titles]
    first = min((info.submitted_year, info.submitted_month) for info in infos)
    return -character.num_stories, first, character.name


def sightings_on_page(
    stories: Mapping[str, tuple[str, str]],
    ocr_groups: Mapping[str, Mapping[str, Any]],
    page: PagePanelBoxes,
    volume: int,
) -> dict[str, list[Sighting]]:
    """Return who speaks in the panels of a page, and is drawn there.

    Args:
        stories: The story and its page that each speech group is of, by the group's id, as
            the index has them. A page of one-pagers has several.
        ocr_groups: The page's speech groups, by id, as the preliminary OCR has them.
        page: The page's panels.
        volume: The page's volume.

    Returns:
        For each speaker, the panels, and under "" every panel of the page, for one who is
        only marked on it.

    """
    in_panel: dict[int, list[tuple[str, Mapping[str, Any]]]] = defaultdict(list)
    for group_id, group in ocr_groups.items():
        if group["type"] not in _WORDLESS_TYPES:
            in_panel[int(group["panel_num"])].append((group_id, group))

    page_story = next(iter(stories.values()))
    found: dict[str, list[Sighting]] = defaultdict(list)
    for number, panel in enumerate(page.panel_boxes, start=1):
        groups = in_panel[number]
        title, story_page = next(
            (stories[group_id] for group_id, _group in groups if group_id in stories), page_story
        )
        base = Sighting(
            title=title,
            story_page=story_page,
            place=Place(volume, page.page_num, number),
            panel=Box(panel.x0, panel.y0, panel.x1 + 1, panel.y1 + 1),
            texts=tuple(_box_round(group["text_box"]) for _id, group in groups),
        )
        found[""].append(base)
        seen: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        speakers = set()
        for _group_id, group in groups:
            speaker = group.get("speaker") or ""
            if not speaker or speaker in NON_CHARACTER_SPEAKERS:
                continue
            speakers.add(speaker)
            if _OFF_PANEL not in (group.get("identified_by") or ()):
                seen[speaker].append(group)
        for speaker, said in seen.items():
            cues = {cue for group in said for cue in group.get("identified_by") or ()}
            found[speaker].append(
                Sighting(
                    title=base.title,
                    story_page=base.story_page,
                    place=base.place,
                    panel=base.panel,
                    texts=base.texts,
                    lines=tuple(" ".join((group["ai_text"] or "").split()) for group in said),
                    is_placed=bool(cues & _PLACING_CUES),
                    others=tuple(sorted(speakers - {speaker})),
                )
            )
    return found


def _box_round(corners: Sequence[Sequence[float]]) -> Box:
    """Return the upright rectangle round some lettering."""
    xs = [round(corner[0]) for corner in corners]
    ys = [round(corner[1]) for corner in corners]
    return Box(min(xs), min(ys), max(xs), max(ys))


def find_sightings(
    comics_database: ComicsDatabase, stored_fields: Iterable[Mapping[str, str]]
) -> dict[str, list[Sighting]]:
    """Return who speaks in which panels of the stories the index has.

    Args:
        comics_database: Where the volumes' directories are.
        stored_fields: The index's stored fields for each speech group.

    Returns:
        For each speaker the panels, as ``sightings_on_page``, of the pages whose restored
        image, panels and OCR are all to be had.

    """
    stories_on: dict[tuple[int, str], dict[str, tuple[str, str]]] = defaultdict(dict)
    for fields in stored_fields:
        stories = stories_on[int(fields["fanta_vol"]), fields["fanta_page"]]
        stories[fields["content_id"]] = (fields["title"], fields["comic_page"])

    panel_boxes = TitlePanelBoxes(comics_database)
    found: dict[str, list[Sighting]] = defaultdict(list)
    for (volume, page_num), indexed_stories in sorted(stories_on.items()):
        segments_file = _page_file(
            volume,
            page_num,
            comics_database.get_fantagraphics_panel_segments_volume_dir,
            ".json",
        )
        ocr_file = get_ocr_prelim_groups_json_file(
            comics_database, volume, page_num, PRELIM_ENGINES[0]
        )
        page_image = page_image_file(comics_database, volume, page_num)
        if not (segments_file.is_file() and ocr_file.is_file() and page_image.is_file()):
            continue
        stories = indexed_stories
        if one_pager := _ONE_PAGER_AT.get((volume, page_num)):
            stories = dict.fromkeys(stories, (ENUM_TO_STR_TITLE[one_pager], page_num))
        on_page = sightings_on_page(
            stories,
            json.loads(ocr_file.read_text(encoding="utf-8"))["groups"],
            panel_boxes.get_panel_boxes(segments_file, page_num),
            volume,
        )
        for speaker, sightings in on_page.items():
            found[speaker] += sightings
    return found


def page_image_file(comics_database: ComicsDatabase, volume: int, page: str) -> Path:
    """Return where a volume's restored page is, whether or not it is there."""
    get_dir = comics_database.get_fantagraphics_restored_volume_image_dir
    return _page_file(volume, page, get_dir, ".png")


def _page_file(volume: int, page: str, get_dir: Callable[[int], Path], suffix: str) -> Path:
    """Return a page's file in one of the volumes' trees: a one-pager's may be elsewhere."""
    one_pager = _ONE_PAGER_AT.get((volume, page))
    if one_pager is not None:
        return get_one_pager_file(one_pager, get_dir, suffix)
    return get_dir(volume) / f"{page}{suffix}"


def sharp_page_image_file(comics_database: ComicsDatabase, volume: int, page: str) -> Path:
    """Return where a volume's restored page is, four times the size if it has been made so."""
    get_dir = comics_database.get_fantagraphics_restored_upscayled_volume_image_dir
    file = _page_file(volume, page, get_dir, ".png")
    return file if file.is_file() else page_image_file(comics_database, volume, page)


def panels_of(character: Character, found: Mapping[str, Sequence[Sighting]]) -> list[Sighting]:
    """Return the panels a character may be cut from, the best first.

    Args:
        character: The character.
        found: Who speaks in which panels, as ``find_sightings``.

    Returns:
        The panels of the character's stories where the character speaks and is drawn. For
        one who never does, every panel of the pages the character is marked on, or of the
        whole story where none is: a one-pager has no page marked.

    """
    speaking: dict[Place, Sighting] = {}
    for speaker in sorted(character.speakers):
        for one in found.get(speaker, ()):
            if not character.titles or one.title in character.titles:
                speaking.setdefault(one.place, one)
    if speaking:
        return ranked(speaking.values(), one_a_story=character.is_in_many)
    return ranked(
        one
        for one in found.get("", ())
        if one.title in character.titles
        and (one.story_page in character.marked[one.title] or not character.marked[one.title])
    )


def wall_tile(
    character: Character,
    panels: Sequence[Sighting],
    proposal: Picture | None,
    choices: Mapping[str, Picture | None],
    by_place: Mapping[Place, Sighting],
) -> WallTile:
    """Return a character's tile, with the panels it could have instead.

    Args:
        character: The character.
        panels: The panels, as ``panels_of``.
        proposal: The picture proposed, or None if there is none.
        choices: The choices made by hand.
        by_place: Every panel there is.

    Returns:
        The tile.

    Raises:
        ChoicesError: A picture is of a panel there is not.

    """

    def panel_at(place: Place) -> Sighting:
        if place not in by_place:
            msg = f'The picture for "{character.name}" is {place}, and there is no such panel.'
            raise ChoicesError(msg)
        return by_place[place]

    proposed = None
    if proposal is not None:
        own = panel_at(proposal.place)
        crop = tile_crop(proposal.crop, own.panel, own.texts) if proposal.crop else WHOLE_PANEL
        proposed = Picture(proposal.place, crop)
    picture = picture_of(character.name, proposed, choices)

    shown = {one.place: panel_at(one.place) for one in (picture, proposed) if one is not None}
    for one in panels:
        shown.setdefault(one.place, one)
    most = _MAX_SHOWN_OF_MANY if character.is_in_many else _MAX_SHOWN
    return WallTile(character, picture, proposed, tuple(shown.values())[:most])


def tile_from(picture: Image.Image) -> CutTile:
    """Return a picture as a tile, no bigger than it was."""
    if "A" in picture.getbands() or "transparency" in picture.info:
        whole = picture.convert("RGBA")
        picture = Image.alpha_composite(Image.new("RGBA", whole.size, "white"), whole)
    picture = picture.convert("RGB")
    if picture.height > TILE_HEIGHT:
        width = max(round(TILE_HEIGHT * picture.width / picture.height), 1)
        picture = picture.resize((width, TILE_HEIGHT), Image.Resampling.LANCZOS)
    data = io.BytesIO()
    picture.save(data, "JPEG", quality=_TILE_QUALITY)
    return CutTile(data.getvalue(), round(picture.width / picture.height, 4))


def cut_from_page(
    page_image: Path, sharp_image: Path, boxes: Mapping[str, Box]
) -> dict[str, CutTile]:
    """Cut one page's tiles.

    Args:
        page_image: The restored page, whose pixels the boxes are in.
        sharp_image: The same page at another size, to cut from.
        boxes: The rectangle of each character on it.

    Returns:
        Each character's tile.

    """
    # An upscaled page has more pixels than Pillow takes for a safe picture's.
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(page_image) as opened:
        width, height = opened.size
    with Image.open(sharp_image) as page:
        across, down = page.width / width, page.height / height
        return {
            name: tile_from(
                page.crop(
                    (
                        round(box.x0 * across),
                        round(box.y0 * down),
                        round(box.x1 * across),
                        round(box.y1 * down),
                    )
                )
            )
            for name, box in boxes.items()
        }


def own_tile(name: str, tile: WallTile, file_name: str, pictures_dir: Path) -> CutTile:
    """Return a tile made of a picture of the maintainer's own.

    Args:
        name: The character.
        tile: The character's place, which has to have a panel: that is what it opens.
        file_name: The picture's name.
        pictures_dir: The folder it is in.

    Returns:
        The tile.

    Raises:
        ChoicesError: The picture is not there, or the character has no panel.

    """
    file = pictures_dir / file_name
    if not file.is_file():
        msg = f'The picture for "{name}" is not there: {file}.'
        raise ChoicesError(msg)
    if tile.picture is None:
        msg = (
            f'"{name}" has a picture, {file_name}, and no panel to open the story at: '
            f'give it as "{name} = volume/page/panel with {file_name}".'
        )
        raise ChoicesError(msg)
    with Image.open(file) as picture:
        return tile_from(picture)


def cut_tiles(
    comics_database: ComicsDatabase,
    tiles: Iterable[WallTile],
    by_place: Mapping[Place, Sighting],
    own: Mapping[str, str],
    pictures_dir: Path,
) -> dict[str, CutTile]:
    """Return the tile of every character that has one, by name.

    Args:
        comics_database: Where the volumes' directories are.
        tiles: The wall's tiles.
        by_place: Every panel there is.
        own: The names of the maintainer's own pictures, as ``read_own_pictures``.
        pictures_dir: The folder they are in.

    """
    cuts = {}
    on_page: dict[tuple[int, str], dict[str, Box]] = defaultdict(dict)
    for tile in tiles:
        name = tile.character.name
        if name in own:
            cuts[name] = own_tile(name, tile, own[name], pictures_dir)
        elif tile.picture is not None:
            crop = tile.picture.crop or WHOLE_PANEL
            box = crop.box_in(by_place[tile.picture.place].panel)
            on_page[tile.picture.place[:2]][name] = box
    page_images = [page_image_file(comics_database, *place) for place in on_page]
    sharp_images = [sharp_page_image_file(comics_database, *place) for place in on_page]
    # Half the processors: the decoding is most of the work, and a page is some 300 MB then.
    with ProcessPoolExecutor(max_workers=max((os.cpu_count() or 2) // 2, 1)) as pool:
        for on_one in pool.map(cut_from_page, page_images, sharp_images, on_page.values()):
            cuts |= on_one
    return cuts


def image_name(name: str) -> str:
    """Return the name a character's tile has in the wall's file, which no other has."""
    return f"{TILES_DIR}/{re.sub(r'\W+', '-', name.lower()).strip('-')}.jpg"


def wall_table(
    tiles: Iterable[WallTile], by_place: Mapping[Place, Sighting], cuts: Mapping[str, CutTile]
) -> list[CharacterTile]:
    """Return the wall's tiles as the app reads them.

    Args:
        tiles: The wall's tiles, in order.
        by_place: Every panel there is.
        cuts: The tiles as cut, by name.

    Returns:
        A row for each character that has a tile. A one-pager has no page to open it at.

    """
    rows = []
    for tile in tiles:
        if tile.picture is None:
            continue
        name, place = tile.character.name, tile.picture.place
        title = STR_TITLE_TO_ENUM[by_place[place].title]
        rows.append(
            CharacterTile(
                name=name,
                stories=tile.character.num_stories,
                title=title,
                page=None if title in ONE_PAGERS else by_place[place].story_page,
                volume=place.volume,
                fanta_page=place.page,
                panel=place.panel,
                image=image_name(name),
                aspect=cuts[name].aspect,
            )
        )
    return rows


def encoded_panels(page_image: Path, panels: Mapping[Place, Box]) -> dict[Place, str]:
    """Return a page's panels as pictures that go inside an HTML page.

    Args:
        page_image: The restored page.
        panels: The panels to have, and the rectangle of each.

    Returns:
        Each, as a data URI.

    """
    with Image.open(page_image) as opened:
        page = opened.convert("RGB")
    encoded = {}
    for place, box in panels.items():
        size = (round(_PANEL_HEIGHT * box.width / box.height), _PANEL_HEIGHT)
        picture = page.crop(box).resize(size, Image.Resampling.LANCZOS)
        data = io.BytesIO()
        picture.save(data, "WEBP", quality=_PANEL_QUALITY)
        encoded[place] = "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode()
    return encoded


def encode_shown(comics_database: ComicsDatabase, tiles: Iterable[WallTile]) -> dict[Place, str]:
    """Return every panel the review page shows, as ``encoded_panels``."""
    on_page: dict[Path, dict[Place, Box]] = defaultdict(dict)
    for tile in tiles:
        for one in tile.shown:
            on_page[page_image_file(comics_database, *one.place[:2])][one.place] = one.panel
    # Half the processors: the decoding is most of the work, and a page is some 20 MB.
    with ProcessPoolExecutor(max_workers=max((os.cpu_count() or 2) // 2, 1)) as pool:
        pages = pool.map(encoded_panels, on_page.keys(), on_page.values(), chunksize=8)
        return {place: data for page in pages for place, data in page.items()}


def review_page(
    template: str,
    tiles: Iterable[WallTile],
    choices: Mapping[str, Picture | None],
    images: Mapping[Place, str],
    notes: Mapping[str, str],
    cuts: Mapping[str, CutTile],
    own: Mapping[str, str],
) -> str:
    """Return the page the tiles are chosen on.

    Args:
        template: The page, with WALL_DATA where the wall goes.
        tiles: The wall's tiles, in order.
        choices: The choices the tiles were picked by.
        images: The panels' pictures, as ``encode_shown``.
        notes: The doubts about the proposed pictures, as ``read_notes``.
        cuts: The tiles as the app has them, by name.
        own: The names of the maintainer's own pictures, as ``read_own_pictures``.

    Returns:
        The page's HTML.

    """
    kept = {name: str(picture or "drop") for name, picture in choices.items()}
    kept |= {
        name: f"{kept[name]} with {file_name}" if name in kept else file_name
        for name, file_name in own.items()
    }
    data = {
        "kept": kept,
        "images": {str(place): image for place, image in images.items()},
        "tiles": [
            {
                "name": tile.character.name,
                "stories": tile.character.num_stories,
                "picture": str(tile.picture) if tile.picture else None,
                "proposed": str(tile.proposed) if tile.proposed else None,
                "note": notes.get(tile.character.name, ""),
                "own": own.get(tile.character.name, ""),
                "cut": _cut_in_page(cuts.get(tile.character.name)),
                "panels": [
                    {
                        "place": str(one.place),
                        "from": f"{one.title}, {story_of(one.title).submitted_year}",
                        "aspect": round(one.panel.width / one.panel.height, 4),
                    }
                    for one in tile.shown
                ],
            }
            for tile in tiles
        ],
    }
    # In a script element, only "</script" could end the data early.
    return template.replace(">WALL_DATA<", f">{json.dumps(data).replace('</', '<\\/')}<")


def _cut_in_page(cut: CutTile | None) -> dict[str, Any] | None:
    """Return a tile as the review page has it, inside the page."""
    if cut is None:
        return None
    image = "data:image/jpeg;base64," + base64.b64encode(cut.image).decode()
    return {"image": image, "aspect": cut.aspect}


def write_sheets(
    sheets_dir: Path,
    wanted: Sequence[tuple[Character, Sequence[Sighting]]],
    comics_database: ComicsDatabase,
) -> int:
    """Write the sheets a character's best panel and its box are read off.

    Args:
        sheets_dir: The directory to write them to.
        wanted: The characters with no picture, and the panels of each, as ``panels_of``.
        comics_database: Where the volumes' directories are.

    Returns:
        How many sheets there are.

    """
    sheets_dir.mkdir(parents=True, exist_ok=True)
    size = _SHEET_COLUMNS * _SHEET_ROWS
    sheets: list[list[tuple[Character, Sighting]]] = [[]]
    for character, panels in wanted:
        most = _MAX_ON_SHEET
        if character.is_in_many or not panels[0].lines:
            most = _MAX_ON_SHEET_OF_MANY
        cells = [(character, one) for one in panels[:most]]
        if len(sheets[-1]) + len(cells) > size:
            sheets.append([])
        sheets[-1] += cells
    names = [f"sheet-{number:03}" for number in range(1, len(sheets) + 1)]
    for name, cells in zip(names, sheets, strict=True):
        (sheets_dir / f"{name}.txt").write_text(sheet_text(cells), encoding="utf-8")
    jobs = [
        [(page_image_file(comics_database, *one.place[:2]), one) for _character, one in cells]
        for cells in sheets
    ]
    with ProcessPoolExecutor(max_workers=max((os.cpu_count() or 2) // 2, 1)) as pool:
        list(pool.map(draw_sheet, [sheets_dir / f"{name}.png" for name in names], jobs))
    return len(sheets)


def sheet_text(cells: Sequence[tuple[Character, Sighting]]) -> str:
    """Return what is to be known of a sheet's panels: who to find, and what they say."""
    lines = []
    name = ""
    for number, (character, one) in enumerate(cells, start=1):
        if character.name != name:
            name = character.name
            lines.append(f"\n{name}")
        said = " / ".join(one.lines) or "(says nothing: may or may not be in this panel)"
        others = f"  [also speaking: {', '.join(one.others)}]" if one.others else ""
        lines.append(f"  {number}: {one.place} ({one.title}) {said}{others}")
    return "\n".join(lines).lstrip() + "\n"


def draw_sheet(file: Path, cells: Sequence[tuple[Path, Sighting]]) -> None:
    """Draw one sheet: the panels in rows, a grid of tenths over each.

    Args:
        file: The image to write.
        cells: Each panel, with its page's image.

    """
    font = ImageFont.load_default(16)
    width, height = _CELL
    rows = -(-len(cells) // _SHEET_COLUMNS)
    sheet = Image.new("RGB", (_SHEET_COLUMNS * width, rows * height), "white")
    draw = ImageDraw.Draw(sheet)
    for number, (page_image, one) in enumerate(cells):
        with Image.open(page_image) as opened:
            panel = opened.convert("RGB").crop(one.panel)
        panel.thumbnail((width - 8, height - _CELL_LABEL - 6), Image.Resampling.LANCZOS)
        grid = ImageDraw.Draw(panel)
        for tenth in range(1, 10):
            colour = "#ff00ff" if tenth == 5 else "#00c8ff"  # noqa: PLR2004 - the middle
            x, y = panel.width * tenth / 10, panel.height * tenth / 10
            grid.line([(x, 0), (x, panel.height)], fill=colour)
            grid.line([(0, y), (panel.width, y)], fill=colour)
        x, y = number % _SHEET_COLUMNS * width, number // _SHEET_COLUMNS * height
        draw.text((x + 2, y), f"{number + 1}: {one.place}", font=font, fill="black")
        sheet.paste(panel, (x, y + _CELL_LABEL))
    sheet.save(file)


def main(
    indexes_dir: Annotated[
        Path, typer.Option(help="The Barks Reader's Indexes directory: which page is which story.")
    ],
    review_file: Annotated[
        Path | None, typer.Option(help="Write the page the tiles are chosen on to this file.")
    ] = None,
    sheets_dir: Annotated[
        Path | None,
        typer.Option(help="Write sheets of panels for the characters with no picture yet."),
    ] = None,
    wall_file: Annotated[
        Path | None, typer.Option(help="Write the wall the app reads to this file.")
    ] = None,
) -> None:
    """Find the panels each character is in, and cut the wall's tiles from them."""
    # A quoted "~/..." reaches us unexpanded; without this it becomes a folder named "~" here.
    comics_database = ComicsDatabase()
    found = find_sightings(
        comics_database, SearchEngine(indexes_dir.expanduser()).iter_all_stored_fields()
    )
    characters = wall_characters()
    names = [character.name for character in characters]
    boxes_text = BOXES_FILE.read_text(encoding="utf-8")
    proposals = read_pictures(boxes_text)
    choices_text = CHOICES_FILE.read_text(encoding="utf-8")
    choices, own = read_pictures(choices_text), read_own_pictures(choices_text)
    check_names(proposals, names, BOXES_FILE)
    check_names({**choices, **own}, names, CHOICES_FILE)

    by_place = {one.place: one for one in found[""]}
    panels = {character.name: panels_of(character, found) for character in characters}
    tiles = [
        wall_tile(
            character,
            panels[character.name],
            proposals.get(character.name),
            choices,
            by_place,
        )
        for character in characters
    ]
    no_panels = [tile.character.name for tile in tiles if not tile.shown]
    waiting = [
        tile.character
        for tile in tiles
        if tile.shown and tile.character.name not in {**proposals, **choices}
    ]
    pictured = sum(tile.picture is not None for tile in tiles)
    print(f"{len(tiles)} characters, {pictured} with a picture, {len(waiting)} waiting for one.")
    print(f"No panel for {len(no_panels)}: {', '.join(no_panels) or 'none'}.")

    if sheets_dir is not None:
        wanted = [(character, panels[character.name]) for character in waiting]
        num_sheets = write_sheets(sheets_dir.expanduser(), wanted, comics_database)
        print(f"Wrote {num_sheets} sheets to {sheets_dir}")
    if review_file is None and wall_file is None:
        return
    cuts = cut_tiles(comics_database, tiles, by_place, own, OWN_PICTURES_DIR)
    if review_file is not None:
        review_file = review_file.expanduser()
        review_file.parent.mkdir(parents=True, exist_ok=True)
        page = review_page(
            REVIEW_TEMPLATE.read_text(encoding="utf-8"),
            tiles,
            choices,
            encode_shown(comics_database, tiles),
            read_notes(boxes_text),
            cuts,
            own,
        )
        review_file.write_text(page, encoding="utf-8")
        print(f"Wrote {review_file}: {review_file.stat().st_size / 1e6:.0f} MB")
    if wall_file is not None:
        load_dotenv(REPO_ROOT / ".env.runtime")
        wall_file = wall_file.expanduser()
        pictures = {image_name(name): cut.image for name, cut in cuts.items()}
        table = wall_table(tiles, by_place, cuts)
        write_wall_file(wall_file, table, pictures.__getitem__, os.environ[KEY_VARIABLE])
        print(f"Wrote {wall_file}: {wall_file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    typer.run(main)
