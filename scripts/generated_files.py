#!/usr/bin/env python3
"""Say when a generated file in Reader Files is older than what it was made from.

Some of the Reader's files are made from sources that live elsewhere: the how-to
pages from ``docs/how-to-use.md``, the introduction page from its markdown and art,
the censorship fixes' pages from ``censorship-fixes.csv``, the essay's on them from its
markdown,
the Statistics screen's word table and word clouds from the search index and the list
of slang in ``slang_words.txt``, the wall of sound effects from the index and the
choices in ``sound_effect_choices.txt``, the wall of characters from the index and the
boxes and choices in ``character_tile_boxes.txt`` and ``character_tile_choices.txt``, the wall
of signs from the index and the list in ``sign_choices.txt``, the wall of splashes from the
list in ``splash_choices.txt``, the wall of silhouettes from the one in
``silhouette_choices.txt``, the wall of irregular panels from the one in
``irregular_choices.txt``, the app's icons from the SVGs in
``assets/reader-icon-sources``, an appendix article's pages from its markdown in
``docs/articles``, the atlas's outlines from Natural Earth's by
``generate_atlas_outlines.py``. Edit a source and nothing redoes the file: the how-to's
pages lacked a button for days after its text gained one, and every check passed.

So each such set is recorded in ``scripts/generated-files.json``, committed: a hash
of every source it was made from and of every file made. The corpus validator
(``validate-barks-reader-files.py``) compares both with what is there now and
reports a set as stale when a source has changed since, or the files are not the
ones recorded.

  uv run scripts/generated_files.py                    # compare; exit 1 when stale
  uv run scripts/generated_files.py --record how-to    # after regenerating: record
  uv run scripts/generated_files.py --record all       # ... every set
  uv run scripts/generated_files.py --list

``--record`` says "these files were made from these sources": run it only after the
set's generator, then commit the record. It is taken on trust; nothing here can redo
a page to prove it.

A document's sources are its markdown, its stylesheet, every image the markdown
shows and every file the stylesheet loads, found by reading them: a picture added
to the text is a source from then on. The search index is one source, hashed whole.

The backgrounds of the how-to and of the censorship fixes (``page_backgrounds.py``)
are sources too. The censorship fixes' are in the repo. The how-to's are in the
Fantagraphics fixes directories: a machine with no such directory cannot say whether
they have changed, so there they are left out of the comparison, and such a machine
cannot record the how-to.

The atlas's outlines are not in Reader Files at all: the file is in the repo, in the
app's own package, and so are its sources: the script that makes it, which names the
hash of each file of Natural Earth it reads, and the module that has the file's form.
Every machine can check it, and the unit tests do.

An article's pages (``article_pages.py``) are not in Reader Files either: they are
written into its volume's directory of fixes, where the comic build reads them. On a
machine with no such directory the pages are left out of the comparison (the sources,
all in the repo, are still compared), and such a machine cannot record the article.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import character_tiles
import irregular_tiles
import sign_tiles
import silhouette_tiles
import splash_tiles
from article_pages import (
    ARTICLES,
    Article,
    article_ini,
    article_page_names,
    article_pages_dir,
)
from barks_fantagraphics.censorship_fixes import CENSORSHIP_FIXES_CSV
from barks_reader.core.irregular_wall import read_irregular_wall
from barks_reader.core.silhouette_wall import read_silhouette_wall
from barks_reader.core.speech_statistics import (
    CLOUD_GLOB,
    PAGE_SPEECH_CHART_FILES,
    SPEECH_CHART_FILES,
)
from barks_reader.core.wall_file import WallFileError
from barks_reader.core.wall_panels import get_segments_file
from dotenv import load_dotenv
from generate_atlas_outlines import OUTLINES_FILE
from page_backgrounds import (
    CENSORSHIP_BACKGROUNDS_DIR,
    HOW_TO_BACKGROUNDS,
    WHY_UNCENSORED_BACKGROUNDS,
    Backgrounds,
    backgrounds_by_name,
    fixes_root_dir,
    numbered_backgrounds,
)
from render_reader_icons import installed_paths, source_paths
from slang_words import SLANG_WORDS_FILE
from sound_effect_tiles import CHOICES_FILE

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from barks_reader.core.wall import WallTile

REPO_ROOT = Path(__file__).resolve().parent.parent
RECORD_PATH = Path(__file__).with_name("generated-files.json")

HOW_TO_MD = REPO_ROOT / "docs" / "how-to-use.md"
HOW_TO_CSS = REPO_ROOT / "scripts" / "how-to-style.css"
INTRO_MD = REPO_ROOT / "docs" / "intro-to-barks-reader.md"
INTRO_CSS = REPO_ROOT / "scripts" / "intro-style.css"
INTRO_BACKGROUND = REPO_ROOT / "docs" / "intro-to-barks-reader-bgnd.png"
CENSORSHIP_CSS = REPO_ROOT / "scripts" / "censorship-style.css"
# The document's words and the shape of its tables are in the code that writes them.
CENSORSHIP_TABLE = REPO_ROOT / "scripts" / "censorship_table.py"
WHY_UNCENSORED_MD = REPO_ROOT / "docs" / "why-uncensored.md"
WHY_UNCENSORED_CSS = REPO_ROOT / "scripts" / "why-uncensored-style.css"
ATLAS_OUTLINES_SCRIPT = REPO_ROOT / "scripts" / "generate_atlas_outlines.py"
ATLAS_OUTLINES_FORM = OUTLINES_FILE.with_suffix(".py")

HOW_TO = "how-to"
INTRODUCTION = "introduction"
CENSORSHIP_FIXES = "censorship-fixes"
WHY_UNCENSORED = "why-uncensored"
WORD_STATISTICS = "word-statistics"
SOUND_EFFECTS = "sound-effects"
CHARACTERS = "characters"
SIGNS = "signs"
SPLASHES = "splashes"
SILHOUETTES = "silhouettes"
IRREGULAR_PANELS = "irregular panels"
ICONS = "icons"
ATLAS_OUTLINES = "atlas-outlines"
INDEX_SOURCE = "the search index"
SILHOUETTE_PANELS = "the silhouettes' panels"
IRREGULAR_OUTLINES = "the irregular panels' outlines"
PANEL_SEGMENTS_DIR_NAME = "Fantagraphics-panel-segments"
MISSING = "missing"
# In place of a hash: this machine has nowhere to look for the source.
UNCHECKED = "not on this machine"

_SHOWN = 5
_CHUNK = 1 << 20
_DESKTOP_LITTER = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})
_MD_IMAGE = re.compile(r"""<img\b[^>]*?\bsrc=["']([^"']+)["']|!\[[^\]]*\]\(([^)\s]+)""")
_CSS_URL = re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)""")
_REMOTE = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)

type Hashes = dict[str, str]


class _Paths(Protocol):
    """What is asked of the app's `SystemFilePaths`."""

    def get_how_to_doc_dir(self) -> Path: ...
    def get_intro_doc_dir(self) -> Path: ...
    def get_censorship_fixes_doc_dir(self) -> Path: ...
    def get_why_uncensored_doc_dir(self) -> Path: ...
    def get_statistics_dir(self) -> Path: ...
    def get_sound_effects_file(self) -> Path: ...
    def get_characters_file(self) -> Path: ...
    def get_signs_file(self) -> Path: ...
    def get_splashes_file(self) -> Path: ...
    def get_silhouettes_file(self) -> Path: ...
    def get_irregular_panels_file(self) -> Path: ...
    def get_barks_reader_indexes_dir(self) -> Path: ...
    def get_reader_icon_files_dir(self) -> Path: ...


@dataclass(frozen=True, slots=True)
class ReaderDirs:
    """The places in Reader Files the generated sets are in or made from."""

    how_to: Path
    intro: Path
    censorship: Path
    why_uncensored: Path
    statistics: Path
    sound_effects: Path
    characters: Path
    signs: Path
    splashes: Path
    silhouettes: Path
    irregular_panels: Path
    indexes: Path
    reader_files: Path


@dataclass(frozen=True, slots=True)
class GeneratedSet:
    """One set of generated files: what it is made from, where it is, how to redo it."""

    name: str
    sources: Callable[[ReaderDirs], Hashes]
    outputs: Callable[[ReaderDirs], list[Path]]
    remake: str
    # Whether this machine has the place the files are in. Where it has not, the files
    # are not compared with the record, and the set cannot be recorded.
    outputs_are_here: Callable[[], bool] = lambda: True


def file_hash(path: Path) -> str:
    """Return the sha256 of a file's content."""
    digest = hashlib.sha256()
    with path.open("rb") as opened:
        while chunk := opened.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def is_desktop_litter(path: Path) -> bool:
    """Say whether a file is one a desktop leaves behind (``.DS_Store`` and the like), not data."""
    return path.name in _DESKTOP_LITTER or path.name.startswith("._")


def folder_hash(root: Path) -> str:
    """Return one sha256 over every file under `root`: its relative path and content.

    Desktop litter (``.DS_Store`` and the like) is not data and is left out.
    """
    digest = hashlib.sha256()
    files = sorted(
        (path.relative_to(root).as_posix(), path)
        for path in root.rglob("*")
        if path.is_file() and not is_desktop_litter(path)
    )
    for relative, path in files:
        digest.update(f"{relative}\0{file_hash(path)}\n".encode())
    return digest.hexdigest()


def _name(path: Path) -> str:
    """Name a source as the record does: from the repo's root, with forward slashes."""
    resolved = path.resolve()
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def _referenced(text: str, pattern: re.Pattern[str], base: Path) -> list[Path]:
    found: list[Path] = []
    for match in pattern.finditer(text):
        target = next(group for group in match.groups() if group)
        if not _REMOTE.match(target):
            found.append(base / target.split("#")[0].split("?")[0])
    return found


def document_sources(md: Path, css: Path, *extras: Path) -> Hashes:
    """Hash everything a document's pages are drawn from.

    Args:
        md: The markdown. The images it shows are sources too, found beside it.
        css: The stylesheet. The files it loads (its fonts) are sources too.
        extras: Other files the generator reads (the introduction's background).

    Returns:
        Each source's name and hash. A source that is not there is named with the
        hash ``missing``, so losing one counts as a change.

    """
    files = [md]
    if md.is_file():
        files += _referenced(md.read_text(encoding="utf-8"), _MD_IMAGE, md.parent)
    return _hashes(files) | stylesheet_sources(css, *extras)


def stylesheet_sources(css: Path, *extras: Path) -> Hashes:
    """Hash a stylesheet, the files it loads (its fonts) and any other files named.

    Args:
        css: The stylesheet.
        extras: Other files the generator reads.

    Returns:
        Each source's name and hash; ``missing`` for one that is not there.

    """
    files = [css, *extras]
    if css.is_file():
        files += _referenced(css.read_text(encoding="utf-8"), _CSS_URL, css.parent)
    return _hashes(files)


def _hashes(files: list[Path]) -> Hashes:
    return {_name(path): file_hash(path) if path.is_file() else MISSING for path in files}


def background_sources(backgrounds: dict[str, Path], fixes_root: Path) -> Hashes:
    """Hash a document's backgrounds, which are outside the repo.

    Args:
        backgrounds: Each background's name in the record and its file.
        fixes_root: The directory of fixes they are under, which a machine may lack.

    Returns:
        Each background's name and hash: ``missing`` for one that is not there, and
        `UNCHECKED` for them all on a machine with no such directory.

    """
    if not fixes_root.is_dir():
        return dict.fromkeys(backgrounds, UNCHECKED)
    return {
        name: file_hash(path) if path.is_file() else MISSING for name, path in backgrounds.items()
    }


def _listed_backgrounds(listed: Backgrounds) -> Hashes:
    return background_sources(backgrounds_by_name(listed), fixes_root_dir())


def _how_to_sources(_dirs: ReaderDirs) -> Hashes:
    return document_sources(HOW_TO_MD, HOW_TO_CSS) | _listed_backgrounds(HOW_TO_BACKGROUNDS)


def _censorship_sources(_dirs: ReaderDirs) -> Hashes:
    return stylesheet_sources(
        CENSORSHIP_CSS,
        CENSORSHIP_FIXES_CSV,
        CENSORSHIP_TABLE,
        *numbered_backgrounds(CENSORSHIP_BACKGROUNDS_DIR),
    )


def _pages(folder: Path) -> list[Path]:
    return sorted(path for path in folder.glob("page-*") if path.is_file())


def _word_statistics_files(folder: Path) -> list[Path]:
    """Return the Statistics images made from the search index: speech charts and clouds."""
    charts = [*SPEECH_CHART_FILES.values(), *PAGE_SPEECH_CHART_FILES.values()]
    return sorted(
        [
            *(folder / chart for chart in charts if (folder / chart).is_file()),
            *folder.glob(CLOUD_GLOB),
        ]
    )


def _icon_sources(_dirs: ReaderDirs) -> Hashes:
    return {_name(path): file_hash(path) if path.is_file() else MISSING for path in source_paths()}


def _installed_icons(dirs: ReaderDirs) -> list[Path]:
    return sorted(path for path in installed_paths(dirs.reader_files) if path.is_file())


def _atlas_outlines(_dirs: ReaderDirs) -> list[Path]:
    return [OUTLINES_FILE] if OUTLINES_FILE.is_file() else []


def _article_set(article: Article) -> GeneratedSet:
    def outputs(_dirs: ReaderDirs) -> list[Path]:
        pages_dir = article_pages_dir(article)
        pages = [pages_dir / name for name in article_page_names(article)]
        return [page for page in pages if page.is_file()]

    return GeneratedSet(
        article.name,
        lambda _dirs: document_sources(article.md, article.css, article_ini(article)),
        outputs,
        f"scripts/generate_article_pages.py {article.name} --install, and rebuild its comic",
        lambda: article_pages_dir(article).is_dir(),
    )


def _index_source(dirs: ReaderDirs) -> Hashes:
    return {INDEX_SOURCE: folder_hash(dirs.indexes) if dirs.indexes.is_dir() else MISSING}


def _word_statistics_sources(dirs: ReaderDirs) -> Hashes:
    return _index_source(dirs) | _hashes([SLANG_WORDS_FILE])


def _sound_effects_file(dirs: ReaderDirs) -> list[Path]:
    return [dirs.sound_effects] if dirs.sound_effects.is_file() else []


def _characters_file(dirs: ReaderDirs) -> list[Path]:
    return [dirs.characters] if dirs.characters.is_file() else []


def _signs_file(dirs: ReaderDirs) -> list[Path]:
    return [dirs.signs] if dirs.signs.is_file() else []


def _splashes_file(dirs: ReaderDirs) -> list[Path]:
    return [dirs.splashes] if dirs.splashes.is_file() else []


def _silhouettes_file(dirs: ReaderDirs) -> list[Path]:
    return [dirs.silhouettes] if dirs.silhouettes.is_file() else []


def _panels_digest(tiles: Iterable[WallTile], dirs: ReaderDirs, *, with_outlines: bool) -> str:
    """Hash where each tile's panel is now on its page, and what outline it has there.

    A page whose panels are found again may number them anew, and a tile would then be of
    another panel than it opens.
    """
    segments_dir = dirs.reader_files / PANEL_SEGMENTS_DIR_NAME
    found = []
    for tile in tiles:
        file = get_segments_file(segments_dir, tile)
        segments = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
        this_one = slice(tile.panel - 1, tile.panel)
        of_tile = [tile.name, *segments.get("panels", [])[this_one]]
        if with_outlines:
            of_tile += (segments.get("outlines") or [])[this_one]
        found.append(of_tile)
    return hashlib.sha256(json.dumps(found).encode()).hexdigest()


def _silhouettes_sources(dirs: ReaderDirs) -> Hashes:
    """Hash the picks, and where each tile's panel is now on its page."""
    picks = _hashes([silhouette_tiles.CHOICES_FILE])
    try:
        tiles = read_silhouette_wall(dirs.silhouettes)
    except WallFileError:
        return picks | {SILHOUETTE_PANELS: MISSING}
    return picks | {SILHOUETTE_PANELS: _panels_digest(tiles, dirs, with_outlines=False)}


def _irregular_panels_file(dirs: ReaderDirs) -> list[Path]:
    return [dirs.irregular_panels] if dirs.irregular_panels.is_file() else []


def _irregular_panels_sources(dirs: ReaderDirs) -> Hashes:
    """Hash the picks, the round ones' shapes, and where each tile's panel and outline are now."""
    picks = _hashes([irregular_tiles.CHOICES_FILE, irregular_tiles.ROUND_SHAPES_FILE])
    try:
        tiles = read_irregular_wall(dirs.irregular_panels)
    except WallFileError:
        return picks | {IRREGULAR_OUTLINES: MISSING}
    return picks | {IRREGULAR_OUTLINES: _panels_digest(tiles, dirs, with_outlines=True)}


def own_picture_sources(choices: str, pictures_dir: Path) -> Hashes:
    """Hash the maintainer's own pictures on the wall of characters, which are outside the repo.

    Args:
        choices: The text of the choices file, which names them.
        pictures_dir: The folder they are in, which a machine may lack.

    Returns:
        Each picture's name and hash, as ``background_sources``.

    """
    names = sorted(set(character_tiles.read_own_pictures(choices).values()))
    pictures = {f"{pictures_dir.name}/{name}": pictures_dir / name for name in names}
    return background_sources(pictures, pictures_dir)


def _characters_sources(dirs: ReaderDirs) -> Hashes:
    files = [character_tiles.BOXES_FILE, character_tiles.CHOICES_FILE]
    choices = character_tiles.CHOICES_FILE.read_text(encoding="utf-8")
    own = own_picture_sources(choices, character_tiles.OWN_PICTURES_DIR)
    return _index_source(dirs) | _hashes(files) | own


GENERATED_SETS: tuple[GeneratedSet, ...] = (
    GeneratedSet(
        HOW_TO,
        _how_to_sources,
        lambda dirs: _pages(dirs.how_to),
        "scripts/generate_how_to_pages.py --output-dir <the how-to's folder>",
    ),
    GeneratedSet(
        INTRODUCTION,
        lambda _dirs: document_sources(INTRO_MD, INTRO_CSS, INTRO_BACKGROUND),
        lambda dirs: _pages(dirs.intro),
        "scripts/generate_intro_page.py --output-dir <the introduction's folder>",
    ),
    GeneratedSet(
        CENSORSHIP_FIXES,
        _censorship_sources,
        lambda dirs: _pages(dirs.censorship),
        "scripts/generate_censorship_pages.py --output-dir <the censorship fixes' folder>",
    ),
    GeneratedSet(
        WHY_UNCENSORED,
        lambda _dirs: document_sources(
            WHY_UNCENSORED_MD, WHY_UNCENSORED_CSS, *WHY_UNCENSORED_BACKGROUNDS
        ),
        lambda dirs: _pages(dirs.why_uncensored),
        "scripts/generate_why_uncensored_pages.py --output-dir <the essay's folder>",
    ),
    GeneratedSet(
        WORD_STATISTICS,
        _word_statistics_sources,
        lambda dirs: _word_statistics_files(dirs.statistics),
        "scripts/generate_stats_images.py --output-dir <the statistics folder> --indexes-dir",
    ),
    # The letterings are cut from the restored pages by the OCR's boxes, which only the main
    # PC has: a correction there reaches the wall with the next index.
    GeneratedSet(
        SOUND_EFFECTS,
        lambda dirs: _index_source(dirs) | _hashes([CHOICES_FILE]),
        _sound_effects_file,
        "scripts/generate_sound_effect_tiles.py --indexes-dir <the indexes folder>"
        " --output-dir build/sound-effects-wall --wall-file <the sound effects' zip>",
    ),
    GeneratedSet(
        CHARACTERS,
        _characters_sources,
        _characters_file,
        "scripts/generate_character_tiles.py --indexes-dir <the indexes folder>"
        " --wall-file <the characters' zip>",
    ),
    GeneratedSet(
        SIGNS,
        lambda dirs: _index_source(dirs) | _hashes([sign_tiles.CHOICES_FILE]),
        _signs_file,
        "scripts/generate_sign_tiles.py --indexes-dir <the indexes folder>"
        " --wall-file <the signs' zip>",
    ),
    # Its panels are the panel segments', which the validator holds the wall to itself.
    GeneratedSet(
        SPLASHES,
        lambda _dirs: _hashes([splash_tiles.CHOICES_FILE]),
        _splashes_file,
        "scripts/generate_splash_tiles.py --segments-dir <the panel segments folder>"
        " --wall-file <the splashes' zip>",
    ),
    GeneratedSet(
        SILHOUETTES,
        _silhouettes_sources,
        _silhouettes_file,
        "scripts/generate_silhouette_tiles.py --segments-dir <the panel segments folder>"
        " --wall-file <the silhouettes' zip>",
    ),
    GeneratedSet(
        IRREGULAR_PANELS,
        _irregular_panels_sources,
        _irregular_panels_file,
        "scripts/generate_irregular_tiles.py --segments-dir <the panel segments folder>"
        " --wall-file <the irregular panels' zip>",
    ),
    GeneratedSet(
        ICONS,
        _icon_sources,
        _installed_icons,
        "scripts/render_reader_icons.py, then the how-to's pages, which show them",
    ),
    GeneratedSet(
        ATLAS_OUTLINES,
        lambda _dirs: _hashes([ATLAS_OUTLINES_SCRIPT, ATLAS_OUTLINES_FORM]),
        _atlas_outlines,
        "scripts/generate_atlas_outlines.py",
    ),
    *(_article_set(article) for article in ARTICLES),
)


def current(generated: GeneratedSet, dirs: ReaderDirs) -> dict[str, Hashes]:
    """Hash a set's sources and files as they are now, in the record's shape."""
    return {
        "sources": generated.sources(dirs),
        "outputs": {path.name: file_hash(path) for path in generated.outputs(dirs)},
    }


def _differing(recorded: Hashes, found: Hashes) -> str:
    """Name what differs between two sets of hashes, a few names at most."""
    names = sorted(
        name for name in recorded.keys() | found.keys() if recorded.get(name) != found.get(name)
    )
    shown = ", ".join(names[:_SHOWN])
    return shown if len(names) <= _SHOWN else f"{shown} and {len(names) - _SHOWN} more"


def _without(hashes: Hashes, names: set[str]) -> Hashes:
    return {name: value for name, value in hashes.items() if name not in names}


def stale_reasons(
    record: dict[str, dict[str, Hashes]],
    dirs: ReaderDirs,
    sets: tuple[GeneratedSet, ...] = GENERATED_SETS,
) -> list[str]:
    """Compare every set with the record; return a line for each thing that is stale.

    Args:
        record: The committed record (`load_record`).
        dirs: This machine's Reader Files folders.
        sets: The sets to check.

    Returns:
        One line per stale set and cause, naming what changed and how to redo it;
        empty when every set is as recorded.

    """
    reasons: list[str] = []
    for generated in sets:
        redo = (
            f"redo it ({generated.remake}), then"
            f" uv run scripts/generated_files.py --record {generated.name}"
        )
        recorded = record.get(generated.name)
        if recorded is None:
            reasons.append(f"{generated.name}: not in {RECORD_PATH.name}; {redo}")
            continue
        found = current(generated, dirs)
        unchecked = {name for name, value in found["sources"].items() if value == UNCHECKED}
        found_sources = _without(found["sources"], unchecked)
        recorded_sources = _without(recorded.get("sources", {}), unchecked)
        if found_sources != recorded_sources:
            changed = _differing(recorded_sources, found_sources)
            reasons.append(
                f"{generated.name} is stale: changed since it was made: {changed}; {redo}"
            )
        if generated.outputs_are_here() and found["outputs"] != recorded.get("outputs"):
            changed = _differing(recorded.get("outputs", {}), found["outputs"])
            reasons.append(
                f"{generated.name}: its files are not the ones recorded: {changed}; {redo}"
            )
    return reasons


def load_record(path: Path = RECORD_PATH) -> dict[str, dict[str, Hashes]]:
    """Read the committed record; an absent one records nothing."""
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def record_sets(
    names: list[str],
    dirs: ReaderDirs,
    path: Path = RECORD_PATH,
    sets: tuple[GeneratedSet, ...] = GENERATED_SETS,
) -> list[str]:
    """Record the named sets as they are now, leaving the others as they were.

    Args:
        names: The sets to record, or ``all``.
        dirs: This machine's Reader Files folders.
        path: The record to rewrite.
        sets: The sets there are.

    Returns:
        The names recorded.

    Raises:
        ValueError: A name is not a set's, a set has no files to record, or this
            machine cannot see one of a set's sources or has not the place its files
            are in.

    """
    by_name = {generated.name: generated for generated in sets}
    chosen = list(by_name) if "all" in names else names
    unknown = [name for name in chosen if name not in by_name]
    if unknown:
        msg = f"No such generated set: {', '.join(unknown)} (there are: {', '.join(by_name)})."
        raise ValueError(msg)

    record = load_record(path)
    for name in chosen:
        if not by_name[name].outputs_are_here():
            msg = (
                f"{name}: this machine lacks the place its files are in, so it cannot"
                " be recorded here."
            )
            raise ValueError(msg)
        found = current(by_name[name], dirs)
        if not found["outputs"]:
            msg = f"{name}: no generated files found to record."
            raise ValueError(msg)
        if UNCHECKED in found["sources"].values():
            msg = f"{name}: this machine lacks some of its sources, so it cannot be recorded here."
            raise ValueError(msg)
        record[name] = found
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return chosen


def reader_dirs() -> ReaderDirs:
    """Find this machine's Reader Files folders through its own settings."""
    load_dotenv(REPO_ROOT / ".env.runtime")
    # After the env is loaded: config_info reads BARKS_READER_* when it is constructed.
    from barks_reader.core.config_info import ConfigInfo  # noqa: PLC0415
    from barks_reader.core.reader_settings import READER_FILES_DIR  # noqa: PLC0415
    from barks_reader.core.system_file_paths import SystemFilePaths  # noqa: PLC0415

    sys_paths = SystemFilePaths()
    sys_paths.set_barks_reader_files_dir(
        ConfigInfo().app_data_dir / READER_FILES_DIR, check_files=False
    )
    return dirs_from(sys_paths)


def dirs_from(sys_paths: _Paths) -> ReaderDirs:
    """Take the folders from the app's own paths (a `SystemFilePaths`)."""
    return ReaderDirs(
        how_to=sys_paths.get_how_to_doc_dir(),
        intro=sys_paths.get_intro_doc_dir(),
        censorship=sys_paths.get_censorship_fixes_doc_dir(),
        why_uncensored=sys_paths.get_why_uncensored_doc_dir(),
        statistics=sys_paths.get_statistics_dir(),
        sound_effects=sys_paths.get_sound_effects_file(),
        characters=sys_paths.get_characters_file(),
        signs=sys_paths.get_signs_file(),
        splashes=sys_paths.get_splashes_file(),
        silhouettes=sys_paths.get_silhouettes_file(),
        irregular_panels=sys_paths.get_irregular_panels_file(),
        indexes=sys_paths.get_barks_reader_indexes_dir(),
        # The icons' folder is directly in Reader Files, which has no getter of its own.
        reader_files=sys_paths.get_reader_icon_files_dir().parent,
    )


def main(argv: list[str] | None = None) -> int:
    """Compare the generated sets with the record, or record them; return the exit status."""
    parser = argparse.ArgumentParser(description="Check the Reader's generated files are current.")
    parser.add_argument("--record", nargs="+", metavar="SET", help="record these sets, or 'all'")
    parser.add_argument("--list", action="store_true", help="name the sets and stop")
    args = parser.parse_args(argv)

    if args.list:
        for generated in GENERATED_SETS:
            print(f"{generated.name}: {generated.remake}")  # noqa: T201
        return 0

    dirs = reader_dirs()
    if args.record:
        try:
            recorded = record_sets(args.record, dirs)
        except ValueError as error:
            print(error, file=sys.stderr)  # noqa: T201
            return 1
        print(f"Recorded {', '.join(recorded)} in {RECORD_PATH.name}: commit it.")  # noqa: T201
        return 0

    reasons = stale_reasons(load_record(), dirs)
    for reason in reasons:
        print(reason)  # noqa: T201
    if not reasons:
        print(f"All {len(GENERATED_SETS)} generated sets are as recorded.")  # noqa: T201
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main())
