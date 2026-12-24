#!/usr/bin/env python
# ruff: noqa: T201

"""Cut the tiles of the wall of sound effects, and write the page they are chosen on.

The wall (``docs/plans/sound-effects-wall.md``) has one tile for each sound word. Which
sound effects there are, and in which stories, is the search index's; where each is on its
page is the preliminary OCR's, and what it looks like the restored page's. So this runs
only on a machine with the image pipeline's directories. ``sound_effect_tiles.py`` picks
each word's picture, and ``sound_effect_choices.txt`` has the picks made by hand.

The output directory gets ``index.html``, the wall as a page to open in a browser, and
``images``, the tiles and the other letterings each word could have instead. Pressing a
tile there shows the others. The page gives the lines for the choices file, after which
this is run again.

With ``--wall-file`` it also writes the file the app reads (``core/sound_effects.py``): the
tiles on the wall alone, encrypted as the panels zip's pictures are, so ``.env.runtime``
must have BARKS_ZIPS_KEY. Record it then, with ``generated_files.py --record sound-effects``.

Usage:
    uv run scripts/generate_sound_effect_tiles.py \
        --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" \
        --output-dir build/sound-effects-wall \
        --wall-file "~/opt/barks-reader/Reader Files/Sound Effects.zip"
"""
# cspell:ignore chunksize

from __future__ import annotations

import json
import os
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Final

import typer
from barks_fantagraphics.barks_titles import STR_TITLE_TO_ENUM
from barks_fantagraphics.comic_book_info import ONE_PAGERS
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.panel_boxes import TitlePanelBoxes
from barks_fantagraphics.speech_groupers import PRELIM_ENGINES, get_ocr_prelim_groups_json_file
from barks_fantagraphics.speech_types import SOUND_EFFECT
from barks_fantagraphics.whoosh_search_engine import SearchEngine
from barks_reader.core.sound_effects import (
    TILES_DIR,
    WALL_TABLE,
    SoundEffectTile,
    wall_to_json,
)
from barks_reader.core.speech_statistics import bubbles_from_stored_fields, story_of
from cryptography.fernet import Fernet
from dotenv import load_dotenv
from PIL import Image
from sound_effect_tiles import (
    CHOICES_FILE,
    Box,
    Lettering,
    Place,
    pick_tiles,
    read_choices,
    wall_counts,
    wall_words,
)
from word_cloud_weights import sound_words

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from barks_fantagraphics.panel_boxes import PagePanelBoxes
    from sound_effect_tiles import Tile

REPO_ROOT: Final = Path(__file__).resolve().parent.parent
REVIEW_TEMPLATE: Final = Path(__file__).with_name("sound_effect_review.html")
IMAGES_DIR: Final = "images"
# How many of a word's letterings the review page has to choose from, its tile's included.
MAX_LETTERINGS: Final = 8
# A tile's height in pixels: a row of the wall on a page as tall as a 4K screen.
TILE_HEIGHT: Final = 260
_JPEG_QUALITY: Final = 88
_KEY_VARIABLE: Final = "BARKS_ZIPS_KEY"


def letterings_on_page(
    fields_on_page: Iterable[Mapping[str, str]],
    ocr_groups: Mapping[str, Mapping[str, Any]],
    page: PagePanelBoxes,
) -> list[Lettering]:
    """Return a page's sound effects whose place on it is known.

    Args:
        fields_on_page: The index's stored fields for each of the page's sound effects.
        ocr_groups: The page's speech groups, by id, as the preliminary OCR has them.
        page: The page's panels.

    Returns:
        The effects the OCR still has as the index has them, and that are in a panel of
        the page. An index is some way behind the OCR while that is being corrected.

    """
    letterings = []
    for fields in fields_on_page:
        group = ocr_groups.get(fields["content_id"])
        if group is None or group["type"] != SOUND_EFFECT:
            continue
        if group["ai_text"] != fields["content_raw"]:
            continue
        panel_num = int(group["panel_num"])
        if not 1 <= panel_num <= len(page.panel_boxes):
            continue
        panel = page.panel_boxes[panel_num - 1]
        (bubble,) = bubbles_from_stored_fields([fields])
        lettering = Lettering(
            title=bubble.title,
            story_page=fields["comic_page"],
            place=Place(int(fields["fanta_vol"]), fields["fanta_page"], panel_num),
            group_id=fields["content_id"],
            words=wall_words(bubble.text),
            num_lettered=len(sound_words(bubble.text)),
            box=_box_round(group["text_box"], page),
            panel=Box(panel.x0, panel.y0, panel.x1 + 1, panel.y1 + 1),
        )
        if lettering.words and lettering.is_in_its_panel:
            letterings.append(lettering)
    return letterings


def _box_round(corners: Sequence[Sequence[float]], page: PagePanelBoxes) -> Box:
    """Return the upright rectangle round some lettering, none of it off the page."""
    xs = [round(corner[0]) for corner in corners]
    ys = [round(corner[1]) for corner in corners]
    whole_page = Box(0, 0, page.page_width, page.page_height)
    return Box(min(xs), min(ys), max(xs), max(ys)).overlap(whole_page)


def find_letterings(
    comics_database: ComicsDatabase, effects: Iterable[Mapping[str, str]]
) -> list[Lettering]:
    """Return the index's sound effects that a tile can be cut for.

    Args:
        comics_database: Where the volumes' directories are.
        effects: The index's stored fields for each sound effect.

    Returns:
        Those whose restored page, panels and place on it are all to be had.

    """
    on_page: dict[tuple[int, str], list[Mapping[str, str]]] = defaultdict(list)
    for fields in effects:
        on_page[int(fields["fanta_vol"]), fields["fanta_page"]].append(fields)

    panel_boxes = TitlePanelBoxes(comics_database)
    letterings = []
    for (volume, page_num), fields_on_page in sorted(on_page.items()):
        segments_dir = comics_database.get_fantagraphics_panel_segments_volume_dir(volume)
        segments_file = segments_dir / f"{page_num}.json"
        ocr_file = get_ocr_prelim_groups_json_file(
            comics_database, volume, page_num, PRELIM_ENGINES[0]
        )
        page_image = page_image_file(comics_database, volume, page_num)
        if not (segments_file.is_file() and ocr_file.is_file() and page_image.is_file()):
            continue
        letterings += letterings_on_page(
            fields_on_page,
            json.loads(ocr_file.read_text(encoding="utf-8"))["groups"],
            panel_boxes.get_panel_boxes(segments_file, page_num),
        )
    return letterings


def page_image_file(comics_database: ComicsDatabase, volume: int, page: str) -> Path:
    """Return where a volume's restored page is, whether or not it is there."""
    return comics_database.get_fantagraphics_restored_volume_image_dir(volume) / f"{page}.png"


def image_name(lettering: Lettering) -> str:
    """Return the file name of a lettering's tile, which no other lettering has."""
    volume, page, _panel = lettering.place
    return f"{volume:02}-{page}-{lettering.group_id}.jpg"


def cut_tiles(page_image: Path, crops: Mapping[Path, Box]) -> None:
    """Cut one page's tiles.

    Args:
        page_image: The restored page.
        crops: The file to write each tile to, and the box of the page it is cut from.

    """
    with Image.open(page_image) as opened:
        page = opened.convert("RGB")
    for file, crop in crops.items():
        size = (round(TILE_HEIGHT * crop.width / crop.height), TILE_HEIGHT)
        tile = page.crop(crop).resize(size, Image.Resampling.LANCZOS)
        tile.save(file, quality=_JPEG_QUALITY)


def shown_letterings(tile: Tile) -> list[Lettering]:
    """Return what the review page has for a word: its tile's lettering, then the best others."""
    return [tile.lettering, *tile.others][:MAX_LETTERINGS]


def review_page(template: str, tiles: Iterable[Tile], choices: Mapping[str, Place | None]) -> str:
    """Return the page the tiles are chosen on.

    Args:
        template: The page, with WALL_DATA where the wall goes.
        tiles: The wall's tiles, in order.
        choices: The choices the tiles were picked by.

    Returns:
        The page's HTML.

    """
    data = {
        "kept": {word: str(place or "drop") for word, place in choices.items()},
        "tiles": [
            {
                "word": tile.word,
                "count": tile.count,
                "also": tile.also,
                "letterings": [
                    {
                        "place": str(lettering.place),
                        "from": f"{lettering.title}, {story_of(lettering.title).submitted_year}",
                        "image": f"{IMAGES_DIR}/{image_name(lettering)}",
                        "aspect": round(lettering.crop.width / lettering.crop.height, 4),
                    }
                    for lettering in shown_letterings(tile)
                ],
            }
            for tile in tiles
        ],
    }
    # In a script element, only "</script" could end the data early.
    return template.replace(">WALL_DATA<", f">{json.dumps(data).replace('</', '<\\/')}<")


def wall_table(tiles: Iterable[Tile]) -> list[SoundEffectTile]:
    """Return the wall's tiles as the app reads them.

    Args:
        tiles: The wall's tiles, in order.

    Returns:
        A row for each. A one-pager has no page to open it at: what the index has for one
        is its page in the issue or the volume.

    """
    rows = []
    for tile in tiles:
        lettering = tile.lettering
        title = STR_TITLE_TO_ENUM[lettering.title]
        rows.append(
            SoundEffectTile(
                word=tile.word,
                count=tile.count,
                also=tile.also,
                title=title,
                page=None if title in ONE_PAGERS else lettering.story_page,
                volume=lettering.place.volume,
                fanta_page=lettering.place.page,
                panel=lettering.place.panel,
                image=f"{TILES_DIR}/{image_name(lettering)}",
                aspect=round(lettering.crop.width / lettering.crop.height, 4),
            )
        )
    return rows


def write_wall_file(
    wall_file: Path, table: Sequence[SoundEffectTile], images_dir: Path, key: str
) -> None:
    """Write the file the app reads the wall from, its pictures encrypted.

    Args:
        wall_file: The file. One already there is replaced only when the new one is whole.
        table: The tiles, in order.
        images_dir: The directory their pictures were cut to.
        key: The key the panels zip's pictures are encrypted with.

    """
    fernet = Fernet(key)
    part = wall_file.with_suffix(".part")
    # An encrypted picture is base64, a third longer than it was: deflating takes that off.
    with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(WALL_TABLE, wall_to_json(table))
        # Two words may have been given one picture by hand.
        for image in sorted({tile.image for tile in table}):
            picture = (images_dir / Path(image).name).read_bytes()
            archive.writestr(image, fernet.encrypt(picture))
    part.replace(wall_file)


def main(
    indexes_dir: Annotated[
        Path, typer.Option(help="The Barks Reader's Indexes directory: which effects there are.")
    ],
    output_dir: Annotated[
        Path, typer.Option(help="Directory for the page and its images (created if absent).")
    ],
    wall_file: Annotated[
        Path | None, typer.Option(help="Write the wall the app reads to this file as well.")
    ] = None,
) -> None:
    """Cut the tiles of the wall of sound effects, and write the page they are chosen on."""
    # A quoted "~/..." reaches us unexpanded; without this it becomes a folder named "~" here.
    output_dir = output_dir.expanduser()
    effects = [
        fields
        for fields in SearchEngine(indexes_dir.expanduser()).iter_all_stored_fields()
        if fields["type"] == SOUND_EFFECT
    ]
    counts = wall_counts(bubble.text for bubble in bubbles_from_stored_fields(effects))
    choices = read_choices(CHOICES_FILE.read_text(encoding="utf-8"))

    comics_database = ComicsDatabase()
    letterings = find_letterings(comics_database, effects)
    tiles = pick_tiles(letterings, counts, choices)

    images_dir = output_dir / IMAGES_DIR
    images_dir.mkdir(parents=True, exist_ok=True)
    crops: dict[Path, dict[Path, Box]] = defaultdict(dict)
    for tile in tiles:
        for lettering in shown_letterings(tile):
            page_image = page_image_file(comics_database, *lettering.place[:2])
            crops[page_image][images_dir / image_name(lettering)] = lettering.crop
    # Half the processors: the decoding is most of the work, and a page is some 20 MB.
    with ProcessPoolExecutor(max_workers=max((os.cpu_count() or 2) // 2, 1)) as pool:
        list(pool.map(cut_tiles, crops.keys(), crops.values(), chunksize=8))

    page = review_page(REVIEW_TEMPLATE.read_text(encoding="utf-8"), tiles, choices)
    review_file = output_dir / "index.html"
    review_file.write_text(page, encoding="utf-8")

    pictured = {word for lettering in letterings for word in lettering.words}
    without_picture = sorted(set(counts) - pictured)
    sharing = sum(len(tile.also) for tile in tiles)
    print(f"{len(effects):,} sound effects, {len(letterings):,} of them with a picture.")
    print(f"{len(counts)} words: {len(tiles)} tiles, and {sharing} words on another's tile.")
    print(f"No picture for {len(without_picture)}: {', '.join(without_picture) or 'none'}.")
    print(f"Wrote {review_file}")

    if wall_file is not None:
        load_dotenv(REPO_ROOT / ".env.runtime")
        wall_file = wall_file.expanduser()
        write_wall_file(wall_file, wall_table(tiles), images_dir, os.environ[_KEY_VARIABLE])
        print(f"Wrote {wall_file}: {wall_file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    typer.run(main)
