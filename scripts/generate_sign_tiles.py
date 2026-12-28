#!/usr/bin/env python
# ruff: noqa: T201

"""Cut the tiles of the wall of signs and headlines, and write the page they are chosen on.

The wall (``docs/plans/sign-wall.md``) has one tile for each line of ``sign_choices.txt``. Which
signs there are, and in which stories, is the search index's; where each is on its page is the
preliminary OCR's, and what it looks like the restored page's. So this runs only on a machine
with the image pipeline's directories. ``sign_tiles.py`` finds each line's sign, and works out
its box.

``--review-file`` writes the wall as one HTML file, its pictures inside it. Pressing a tile
there shows its panel, with a frame to move the crop with, and any other panel that has the same
words. A sign that was left off can be asked for. The page gives the whole of the choices
file's lines back, after which this is run again.

``--wall-file`` writes the wall as the app reads it (``core/sign_wall.py``): its table, and the
tiles, encrypted with ``BARKS_ZIPS_KEY``.

Usage:
    uv run scripts/generate_sign_tiles.py \
        --indexes-dir "~/opt/barks-reader/Reader Files/Indexes" \
        --review-file build/sign-wall.html \
        --wall-file "~/opt/barks-reader/Reader Files/Signs and Headlines.zip"
"""

from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Final

import typer
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM
from barks_fantagraphics.comic_book_info import ONE_PAGERS
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.panel_boxes import TitlePanelBoxes
from barks_fantagraphics.speech_groupers import PRELIM_ENGINES, get_ocr_prelim_groups_json_file
from barks_fantagraphics.speech_types import BACKGROUND
from barks_fantagraphics.whoosh_search_engine import SearchEngine
from barks_reader.core.sign_wall import SIGN_KINDS, SignTile
from barks_reader.core.speech_statistics import bubbles_from_stored_fields, story_of
from barks_reader.core.wall_file import TILES_DIR
from dotenv import load_dotenv
from sign_tiles import CHOICES_FILE, PickedSign, Sign, left_off, pick_signs, read_signs
from sound_effect_tiles import Box, Place
from wall_crops import Picture
from wall_cutting import (
    cut_from_pages,
    cut_in_page,
    encode_panels,
    one_pager_at,
    page_file,
    page_image_file,
)
from wall_review_page import fill_review_page
from wall_zip import KEY_VARIABLE, write_wall_file

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from barks_fantagraphics.panel_boxes import PagePanelBoxes
    from wall_cutting import CutTile

REPO_ROOT: Final = Path(__file__).resolve().parent.parent
REVIEW_TEMPLATE: Final = Path(__file__).with_name("wall_tile_review.html")
# How many panels the review page has of a sign, its tile's included.
_MAX_SHOWN: Final = 8
_MIN_SHARE_IN_PANEL: Final = 0.5


def signs_on_page(
    fields_on_page: Iterable[Mapping[str, str]],
    ocr_groups: Mapping[str, Mapping[str, Any]],
    page: PagePanelBoxes,
) -> list[Sign]:
    """Return a page's signs whose place on it is known.

    Args:
        fields_on_page: The index's stored fields for each of the page's signs.
        ocr_groups: The page's speech groups, by id, as the preliminary OCR has them.
        page: The page's panels.

    Returns:
        The signs the OCR still has as the index has them, and that are in a panel of the
        page. An index is some way behind the OCR while that is corrected, so the panel is the
        OCR's, and a sign is known by its words: a correction beside it changes its number.

    """
    by_words: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for group in ocr_groups.values():
        if group["type"] == BACKGROUND:
            by_words[group["ai_text"]].append(group)
    whole_page = Box(0, 0, page.page_width, page.page_height)
    signs = []
    for fields in fields_on_page:
        lettered_so = by_words[fields["content_raw"]]
        if not lettered_so:
            continue
        group = lettered_so.pop(0)
        panel_num = int(group["panel_num"])
        if not 1 <= panel_num <= len(page.panel_boxes):
            continue
        around = page.panel_boxes[panel_num - 1]
        panel = Box(around.x0, around.y0, around.x1 + 1, around.y1 + 1)
        box = Box.around(group["text_box"]).overlap(whole_page)
        if not box.area or box.overlap(panel).area < _MIN_SHARE_IN_PANEL * box.area:
            continue
        volume = int(fields["fanta_vol"])
        one_pager = one_pager_at(volume, fields["fanta_page"])
        (bubble,) = bubbles_from_stored_fields([fields])
        signs.append(
            Sign(
                words=bubble.text,
                title=ENUM_TO_STR_TITLE[one_pager] if one_pager else bubble.title,
                story_page=fields["comic_page"],
                place=Place(volume, fields["fanta_page"], panel_num),
                box=box,
                panel=panel,
            )
        )
    return signs


def find_signs(
    comics_database: ComicsDatabase, stored_fields: Iterable[Mapping[str, str]]
) -> list[Sign]:
    """Return the index's signs that a tile can be cut for.

    Args:
        comics_database: Where the volumes' directories are.
        stored_fields: The index's stored fields for each sign.

    Returns:
        Those whose restored page, panels and place on it are all to be had.

    """
    on_page: dict[tuple[int, str], list[Mapping[str, str]]] = defaultdict(list)
    for fields in stored_fields:
        on_page[int(fields["fanta_vol"]), fields["fanta_page"]].append(fields)

    panel_boxes = TitlePanelBoxes(comics_database)
    get_segments_dir = comics_database.get_fantagraphics_panel_segments_volume_dir
    signs = []
    for (volume, page_num), fields_on_page in sorted(on_page.items()):
        segments_file = page_file(volume, page_num, get_segments_dir, ".json")
        ocr_file = get_ocr_prelim_groups_json_file(
            comics_database, volume, page_num, PRELIM_ENGINES[0]
        )
        page_image = page_image_file(comics_database, volume, page_num)
        if not (segments_file.is_file() and ocr_file.is_file() and page_image.is_file()):
            continue
        signs += signs_on_page(
            fields_on_page,
            json.loads(ocr_file.read_text(encoding="utf-8"))["groups"],
            panel_boxes.get_panel_boxes(segments_file, page_num),
        )
    return signs


def shown_signs(tile: PickedSign) -> list[Sign]:
    """Return what the review page has for a sign: its tile's panel, then the best others."""
    return [tile.sign, *tile.others][:_MAX_SHOWN]


def cut_tiles(comics_database: ComicsDatabase, tiles: Iterable[PickedSign]) -> dict[str, CutTile]:
    """Return the tile of every sign, by its words."""
    on_page: dict[tuple[int, str], dict[str, Box]] = defaultdict(dict)
    for tile in tiles:
        on_page[tile.sign.place[:2]][tile.line.words] = tile.crop.box_in(tile.sign.panel)
    return cut_from_pages(comics_database, on_page)


def wall_table(tiles: Iterable[PickedSign], cuts: Mapping[str, CutTile]) -> list[SignTile]:
    """Return the wall's tiles as the app reads them.

    Args:
        tiles: The wall's tiles.
        cuts: The tiles as cut, by their words.

    Returns:
        A row for each, by the year of its story, a year's stories in the order Barks drew them.
        A one-pager has no page to open it at.

    """

    def drawn(tile: PickedSign) -> tuple[int, int, Place]:
        # The titles are numbered as the stories were submitted.
        title = STR_TITLE_TO_ENUM[tile.sign.title]
        return story_of(tile.sign.title).submitted_year, title, tile.sign.place

    rows = []
    for number, tile in enumerate(sorted(tiles, key=drawn), start=1):
        title, place = STR_TITLE_TO_ENUM[tile.sign.title], tile.sign.place
        rows.append(
            SignTile(
                name=tile.line.words,
                kind=tile.line.kind,
                title=title,
                page=None if title in ONE_PAGERS else tile.sign.story_page,
                volume=place.volume,
                fanta_page=place.page,
                panel=place.panel,
                image=f"{TILES_DIR}/{number:03}.jpg",
                aspect=cuts[tile.line.words].aspect,
            )
        )
    return rows


def _said_to_be_from(sign: Sign) -> str:
    return f"{sign.title}, {story_of(sign.title).submitted_year}"


def review_page(
    template: str,
    tiles: Sequence[PickedSign],
    images: Mapping[Place, str],
    cuts: Mapping[str, CutTile],
    others: Iterable[Sign],
) -> str:
    """Return the page the signs are chosen on.

    Args:
        template: The page, with WALL_DATA where the wall goes.
        tiles: The wall's tiles, in order.
        images: The panels' pictures, as ``encode_panels``.
        cuts: The tiles as the app has them, by their words.
        others: The signs left off, as ``left_off``.

    Returns:
        The page's HTML.

    """
    data = {
        "wall": {
            "title": "Signs and Headlines",
            "noun": "sign",
            "store": "sign-wall",
            "file": f"scripts/{CHOICES_FILE.name}",
            "kinds": SIGN_KINDS,
        },
        "kept": {tile.line.words: str(tile.line.picture) for tile in tiles},
        "images": {str(place): image for place, image in images.items()},
        "tiles": [
            {
                "name": tile.line.words,
                "kind": tile.line.kind,
                "picture": str(Picture(tile.sign.place, tile.crop)),
                "proposed": str(Picture(tile.sign.place, tile.sign.crop)),
                "note": tile.line.note,
                "cut": cut_in_page(cuts[tile.line.words]),
                "panels": [
                    {
                        "place": str(sign.place),
                        "from": _said_to_be_from(sign),
                        "aspect": round(sign.panel.width / sign.panel.height, 4),
                        "crop": list(sign.crop),
                    }
                    for sign in shown_signs(tile)
                ],
            }
            for tile in tiles
        ],
        "others": [
            {"name": sign.words, "place": str(sign.place), "from": _said_to_be_from(sign)}
            for sign in others
        ],
    }
    return fill_review_page(template, data)


def main(
    indexes_dir: Annotated[
        Path, typer.Option(help="The Barks Reader's Indexes directory: which signs there are.")
    ],
    review_file: Annotated[
        Path | None, typer.Option(help="Write the page the signs are chosen on to this file.")
    ] = None,
    wall_file: Annotated[
        Path | None, typer.Option(help="Write the wall the app reads to this file.")
    ] = None,
) -> None:
    """Find the signs, and cut the wall's tiles from their panels."""
    # A quoted "~/..." reaches us unexpanded; without this it becomes a folder named "~" here.
    stored = SearchEngine(indexes_dir.expanduser()).iter_all_stored_fields()
    in_scene = [fields for fields in stored if fields["type"] == BACKGROUND]
    comics_database = ComicsDatabase()
    signs = find_signs(comics_database, in_scene)
    tiles = pick_signs(read_signs(CHOICES_FILE.read_text(encoding="utf-8")), signs)
    others = left_off(signs, tiles)
    stories = len({tile.sign.title for tile in tiles})
    print(f"{len(in_scene):,} signs in the index, {len(signs):,} of them with a picture.")
    print(f"{len(tiles)} on the wall, from {stories} stories, and {len(others):,} left off.")

    if review_file is None and wall_file is None:
        return
    cuts = cut_tiles(comics_database, tiles)
    if review_file is not None:
        shown = {sign.place: sign.panel for tile in tiles for sign in shown_signs(tile)}
        page = review_page(
            REVIEW_TEMPLATE.read_text(encoding="utf-8"),
            tiles,
            encode_panels(comics_database, shown),
            cuts,
            others,
        )
        review_file = review_file.expanduser()
        review_file.parent.mkdir(parents=True, exist_ok=True)
        review_file.write_text(page, encoding="utf-8")
        print(f"Wrote {review_file}: {review_file.stat().st_size / 1e6:.0f} MB")
    if wall_file is not None:
        load_dotenv(REPO_ROOT / ".env.runtime")
        wall_file = wall_file.expanduser()
        table = wall_table(tiles, cuts)
        pictures = {tile.image: cuts[tile.name].image for tile in table}
        write_wall_file(wall_file, table, pictures.__getitem__, os.environ[KEY_VARIABLE])
        print(f"Wrote {wall_file}: {wall_file.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    typer.run(main)
