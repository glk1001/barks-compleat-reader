# ruff: noqa: T201
"""Find every story's splash pages from its panel boxes, and print them as tag data.

A splash panel is laid out as half the page or more, a corner of it perhaps given up to
a small panel (barks_fantagraphics.splash_pages), page 1 included. The pages are read
from the reader data pack's Fantagraphics panel-segments JSONs, the ones Phase 12 checks,
and numbered as the reader numbers them.

Prints, for the tag of each kind of splash (full, cut and title), its list for
BARKS_TAGGED_TITLES and its BARKS_TAGGED_PAGES entries, ready to paste into
barks_tags_data.py, less the pages its SPLASH_EXCEPTIONS leaves out (listed after them,
with each exception that no longer applies), then a cross-check against the
two other sources: the ini files' "= SPLASH" pages and the Barks panels Splash
folder (from the reader's settings, PNG panels). Those mostly hold Fantagraphics
back-matter reproductions, so they confirm a title, not a page; a Splash-folder
image from a body page should be on a splash page.

Phase 12 of validate-barks-reader-files.py checks the pasted data nightly.

Run via ``uv run scripts/find-splash-pages.py``.
"""

from __future__ import annotations

from configparser import ConfigParser
from pathlib import Path
from typing import TYPE_CHECKING

import typer
from barks_fantagraphics.barks_tags import BARKS_TAG_PARTS, Tags
from barks_fantagraphics.barks_tags_data import SPLASH_EXCEPTIONS
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM, Titles
from barks_fantagraphics.comic_book import get_num_splashes
from barks_fantagraphics.comics_consts import PageType
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_reader.core.config_info import ConfigInfo  # make sure this is before any kivy imports
from barks_reader.core.reader_file_paths import PanelDirNames
from barks_reader.core.reader_settings import ReaderSettings
from barks_reader.core.system_file_paths import SystemFilePaths
from loguru import logger
from validate_barks_reader_core import (
    find_title_splashes,
    get_expected_splash_pages,
    get_splash_story_titles,
    get_stale_splash_exception_pages,
    make_layout_builder,
)

if TYPE_CHECKING:
    from barks_reader.core.comic_book_page_info import ComicLayoutBuilder

app = typer.Typer()


def _get_reader_settings() -> ReaderSettings:
    """Return the reader's settings, from its config."""
    config_info = ConfigInfo()
    config = ConfigParser()
    config.read(config_info.app_config_path)
    reader_settings = ReaderSettings()
    reader_settings.set_config(config, config_info.app_config_path, config_info.app_data_dir)
    return reader_settings


def _get_panel_segments_root(reader_settings: ReaderSettings) -> Path:
    """Return the data pack's panel-segments root, as validate-barks-reader-files.py finds it."""
    sys_paths = SystemFilePaths()
    sys_paths.set_barks_reader_files_dir(reader_settings.reader_files_dir, check_files=False)
    return sys_paths.get_barks_reader_fantagraphics_panel_segments_root_dir()


def _get_splash_dir(reader_settings: ReaderSettings) -> Path:
    """Return the Splash folder of the reader's PNG Barks panels."""
    reader_settings.force_barks_panels_dir(use_png_images=True)
    splash_dir = reader_settings.file_paths.get_panel_dir(PanelDirNames.SPLASH)
    assert isinstance(splash_dir, Path), "PNG panels are a directory, not a zip."
    return splash_dir


def _print_tag_data(kind: Tags, splash_pages: dict[Titles, list[str]]) -> None:
    print(f"    Tags.{kind.name}: [")
    for title in sorted(splash_pages):
        print(f"        Titles.{title.name},")
    print("    ],")
    print()
    # BARKS_TAGGED_PAGES lists each tag's titles alphabetically.
    for title in sorted(splash_pages, key=lambda t: t.name):
        pages = ", ".join(f'"{page}"' for page in splash_pages[title])
        print(f"    (Tags.{kind.name}, Titles.{title.name}): [{pages}],")
    print()
    num_pages = sum(map(len, splash_pages.values()))
    print(f"# {kind.value}: {len(splash_pages)} stories, {num_pages} pages.")
    print()


def _print_exceptions(found_pages: dict[Titles, list[str]]) -> None:
    """Print what SPLASH_EXCEPTIONS leaves out, and each exception that no longer applies."""
    print(f"# {len(SPLASH_EXCEPTIONS)} exception(s).")
    for title in sorted(SPLASH_EXCEPTIONS):
        exempt = SPLASH_EXCEPTIONS[title]
        left_out = ", ".join(exempt) if exempt else "whole title"
        stale = get_stale_splash_exception_pages(title, found_pages.get(title, []))
        note = "" if stale is None else f" - STALE: {', '.join(stale) or 'no splash pages'}"
        print(f"#   {ENUM_TO_STR_TITLE[title]}: {left_out}{note}")


def _cross_check(
    db: ComicsDatabase,
    builder: ComicLayoutBuilder,
    splash_pages: dict[Titles, list[str]],
    splash_dir: Path,
) -> list[str]:
    """Return each way the ini files and the Splash folder disagree with the panel boxes."""
    disagreements = [
        f'ini: "{title_str}" has a SPLASH page but no splash found.'
        for title_str in get_splash_story_titles()
        if get_num_splashes(db.get_comic_book(title_str))
        and STR_TITLE_TO_ENUM[title_str] not in splash_pages
    ]

    for title_dir in sorted(d for d in splash_dir.iterdir() if d.is_dir()):
        title = STR_TITLE_TO_ENUM.get(title_dir.name)
        if title is None:
            disagreements.append(f'Splash folder: "{title_dir.name}" is no title.')
            continue
        if title not in splash_pages:
            disagreements.append(f'Splash folder: "{title_dir.name}" but no splash found.')
            continue
        body_pages = {
            Path(page.srce_page.page_filename).stem: page.display_page_num
            for page in builder.build(db.get_comic_book(title_dir.name)).page_map.values()
            if page.page_type == PageType.BODY
        }
        for image in sorted(f for f in title_dir.iterdir() if f.is_file()):
            page = body_pages.get(image.stem.split("-")[0])
            if page is not None and page not in splash_pages[title]:
                disagreements.append(
                    f'Splash folder: "{title_dir.name}/{image.name}" is page {page},'
                    f" not a splash page ({', '.join(splash_pages[title])})."
                )
    return disagreements


@app.command(help="Find every story's splash pages and print them as tag data.")
def main() -> None:
    """Find every story's splash pages and print them as tag data, then cross-check them.

    Prints the data of each kind of splash's tag less SPLASH_EXCEPTIONS' pages, each exception and
    whether it still applies, and each way the ini files and the Splash folder
    disagree with the panel boxes.
    """
    logger.remove()
    db = ComicsDatabase(for_building_comics=False)
    reader_settings = _get_reader_settings()
    panel_segments_root = _get_panel_segments_root(reader_settings)
    builder = make_layout_builder(db, panel_segments_root)

    found_kinds: dict[Titles, dict[str, Tags]] = {}
    for title_str in get_splash_story_titles():
        comic = db.get_comic_book(title_str)
        splashes = find_title_splashes(db, comic, builder.build(comic), panel_segments_root)
        if splashes:
            found_kinds[STR_TITLE_TO_ENUM[title_str]] = splashes
    found_pages = {title: list(splashes) for title, splashes in found_kinds.items()}
    splash_pages = {
        title: expected
        for title, pages in found_pages.items()
        if (expected := get_expected_splash_pages(title, pages))
    }

    for kind in sorted(BARKS_TAG_PARTS[Tags.SPLASH], key=lambda tag: tag.name):
        pages_of_kind = {
            title: pages_in_title
            for title, pages in splash_pages.items()
            if (pages_in_title := [p for p in pages if found_kinds[title][p] is kind])
        }
        _print_tag_data(kind, pages_of_kind)

    print(f"# {len(splash_pages)} stories, {sum(map(len, splash_pages.values()))} splash pages.")
    _print_exceptions(found_pages)
    disagreements = _cross_check(db, builder, found_pages, _get_splash_dir(reader_settings))
    print(f"# Cross-check: {len(disagreements)} disagreement(s).")
    for disagreement in disagreements:
        print(f"#   {disagreement}")


if __name__ == "__main__":
    app()
