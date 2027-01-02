"""Tests for the validator's layout (10), wiki-join (11), splash (12) and index (13) phases.

Phase 10 runs the reader's own layout builder, so these tests stub only what
reads the data pack (the comics database, the panel-segments adapter and the
page enumeration) and keep the builder real. Phase 11 runs against small
bundles written under ``tmp_path``.
"""

# cspell:ignore CRAAAASH CRAASH

from __future__ import annotations

import io
import json
import os
import time
import zipfile
from configparser import ConfigParser
from dataclasses import replace
from pathlib import Path, PureWindowsPath
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import pytest
import validate_barks_reader_core as core
from barks_fantagraphics.barks_ledger import LedgerChapter, LedgerEntry, SumKind
from barks_fantagraphics.barks_quotes import QuoteBalloon, QuoteEntry, QuoteTheme
from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, STR_TITLE_TO_ENUM, Titles
from barks_fantagraphics.comic_book_info import (
    NON_COMIC_TITLES,
    ONE_PAGERS,
    get_filename_from_title,
    get_located_one_pagers,
    is_covers_collection,
    is_one_pager_collection,
)
from barks_fantagraphics.comics_consts import PageType
from barks_fantagraphics.fanta_comics_info import ALL_FANTA_COMIC_BOOK_INFO
from barks_fantagraphics.page_classes import CleanPage, SrceAndDestPages
from barks_fantagraphics.speech_markup import strip_markup
from barks_fantagraphics.speech_types import DIALOGUE, THOUGHT
from barks_fantagraphics.testing.whoosh_index import build_test_index
from barks_reader.core import speech_statistics
from barks_reader.core.character_wall import CharacterTile
from barks_reader.core.circulation_statistics import (
    CIRCULATION_CHART_FILES,
    PAGE_CIRCULATION_CHART_FILES,
    circulation_series,
)
from barks_reader.core.comic_book_page_info import PageInfo
from barks_reader.core.reader_settings import (
    BARKS_READER_SECTION,
    UNSET_WIKI_BUNDLE_DIR_MARKER,
    USE_LIVE_WIKI_BUNDLE,
    WIKI_BUNDLE_DIR,
    WIKI_BUNDLE_SUBDIR,
)
from barks_reader.core.sign_wall import SignTile
from barks_reader.core.sound_effects import SoundEffectTile
from barks_reader.core.speech_statistics import (
    PAGE_SPEECH_CHART_FILES,
    SPEECH_CHART_FILES,
    bubbles_from_stored_fields,
    speech_series,
)
from barks_reader.core.splash_wall import SplashTile
from barks_reader.core.statistics_series import (
    CHART_DATA_FILE,
    CHART_FILES,
    PAGE_CHART_FILES,
    Series,
    all_series,
    dump_series,
)
from barks_reader.core.system_file_paths import SystemFilePaths
from barks_reader.core.wall_file import WALL_TABLE, table_to_json
from barks_reader.core.wall_panels import get_segments_file
from comic_utils import get_panel_bytes
from PIL import Image
from script_test_helpers import write_tree

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

ANDES = "Lost in the Andes!"
VOLUME_DIR = "vol"


def _only_phase(collector: core.ErrorCollector) -> core.PhaseResult:
    assert len(collector.phases) == 1
    return collector.phases[0]


def _kinds(phase: core.PhaseResult) -> list[str]:
    return [word for msg in phase.errors for word in msg.split() if word.startswith("kind=")]


# ---------------------------------------------------------------------------
# Phase 2
# ---------------------------------------------------------------------------


class TestWallFiles:
    @pytest.fixture(autouse=True)
    def _not_encrypted(self) -> Iterator[None]:
        """Have the pictures of these files stored as they are."""
        with patch.object(get_panel_bytes, "get_decrypted_bytes", side_effect=lambda data: data):
            yield

    @staticmethod
    def _run(file: Path, wall: core.WallFile = core.SOUND_EFFECTS_FILE) -> core.PhaseResult:
        """Check the file, with the panel segments of the tiles' page there."""
        segments_file = get_segments_file(file.parent, _tile())
        segments_file.parent.mkdir(exist_ok=True)
        segments_file.touch()
        phase = core.PhaseResult("System File Paths")
        core._check_wall_file(phase, file, wall, file.parent)  # noqa: SLF001
        return phase

    def test_a_sound_file_passes(self, tmp_path: Path) -> None:
        _write_wall(tmp_path / "wall.zip", [_tile("CRASH"), _tile("POW")])

        phase = self._run(tmp_path / "wall.zip")

        assert phase.errors == []
        assert phase.items_checked == 3  # noqa: PLR2004 - the file and its two tiles

    def test_a_file_that_is_not_there_says_what_makes_it(self, tmp_path: Path) -> None:
        file = tmp_path / "wall.zip"

        assert self._run(file).errors == [
            f"sound_effects_file: missing {file} (run scripts/generate_sound_effect_tiles.py)"
        ]

    def test_a_file_that_cannot_be_read(self, tmp_path: Path) -> None:
        (tmp_path / "wall.zip").write_bytes(b"no zip")

        (error,) = self._run(tmp_path / "wall.zip").errors
        assert "Cannot read the wall" in error

    def test_a_picture_missing_unreadable_or_of_no_word(self, tmp_path: Path) -> None:
        file = tmp_path / "wall.zip"
        tiles = [_tile("CRASH"), _tile("POW")]
        _write_wall(file, tiles, {"tiles/POW.jpg": b"no JPEG", "tiles/ZAP.jpg": b""})

        missing, unreadable, unnamed = self._run(file).errors

        assert missing == "sound_effects_file: no picture tiles/CRASH.jpg for CRASH"
        assert unreadable.startswith("sound_effects_file: cannot read tiles/POW.jpg for POW: ")
        assert unnamed == "sound_effects_file: tiles/ZAP.jpg is the picture of no tile"

    def test_a_picture_of_another_shape_than_the_table_has(self, tmp_path: Path) -> None:
        _write_wall(tmp_path / "wall.zip", [_tile(aspect=1.5)])

        assert self._run(tmp_path / "wall.zip").errors == [
            "sound_effects_file: tiles/CRASH.jpg for CRASH is 40x20, and not of shape 1.5"
        ]

    def test_the_wall_of_characters_is_checked_alike(self, tmp_path: Path) -> None:
        file = tmp_path / "Characters.zip"
        not_there = self._run(file, core.CHARACTERS_FILE)
        _write_wall(file, [_character()])
        sound = self._run(file, core.CHARACTERS_FILE)
        _write_wall(file, [_character()], {})
        no_picture = self._run(file, core.CHARACTERS_FILE)

        assert not_there.errors == [
            f"characters_file: missing {file} (run scripts/generate_character_tiles.py)"
        ]
        assert sound.errors == []
        assert no_picture.errors == ["characters_file: no picture tiles/Zippo.jpg for Zippo"]

    def test_the_wall_of_signs_is_checked_alike(self, tmp_path: Path) -> None:
        file = tmp_path / "Signs and Headlines.zip"
        not_there = self._run(file, core.SIGNS_FILE)
        _write_wall(file, [_sign()])
        sound = self._run(file, core.SIGNS_FILE)

        assert not_there.errors == [
            f"signs_file: missing {file} (run scripts/generate_sign_tiles.py)"
        ]
        assert sound.errors == []

    def test_a_tile_from_a_page_with_no_panel_segments(self, tmp_path: Path) -> None:
        """The app cannot cut its panel, and shows the tile in its place."""
        tile = _tile("POW", fanta_page="042")
        _write_wall(tmp_path / "wall.zip", [_tile("CRASH"), tile])

        assert self._run(tmp_path / "wall.zip").errors == [
            f"sound_effects_file: no panel segments for POW: {get_segments_file(tmp_path, tile)}"
        ]


class TestPhase2SystemFilePaths:
    def test_every_file_the_app_requires_is_checked(self, tmp_path: Path) -> None:
        """The app's own list, not a copy: a copy had missed the eye and contrast icons."""
        sys_paths = SystemFilePaths()
        sys_paths.set_barks_reader_files_dir(tmp_path, check_files=False)
        collector = core.ErrorCollector()

        core.phase2_system_file_paths(collector, sys_paths)

        errors = set(_only_phase(collector).errors)
        for label, path in sys_paths.required_files():
            assert f"{label}: missing file {path}" in errors
        eye_icon = tmp_path / "Various" / "icon-eye-open.png"
        assert f"eye_open_icon_path: missing file {eye_icon}" in errors

    def test_a_file_the_app_does_not_name_in_the_icon_or_various_folder_is_an_error(
        self, tmp_path: Path
    ) -> None:
        sys_paths = SystemFilePaths()
        sys_paths.set_barks_reader_files_dir(tmp_path, check_files=False)
        for _label, path in sys_paths.required_files():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"")
        icons = tmp_path / "Reader Icons" / "ActionBar Icons"
        (icons / "icon-power-orig.png").write_bytes(b"")
        (icons / ".DS_Store").write_bytes(b"")
        (tmp_path / "Various" / "up-arrow.xcf").write_bytes(b"")
        how_to = tmp_path / "Various" / "documents" / "how-to"
        how_to.mkdir(parents=True)
        (how_to / "page-1.jpg").write_bytes(b"")
        (tmp_path / "Reader Icons" / "A Panel-1-1.png").write_bytes(b"")
        phase = core.PhaseResult("System File Paths")

        core._check_no_unnamed_files(phase, sys_paths)  # noqa: SLF001

        assert phase.errors == [
            "action_bar_icons_dir: holds a file the app does not name: icon-power-orig.png",
            "various_files_dir: holds a file the app does not name: up-arrow.xcf",
        ]
        assert phase.items_checked == len(core.NAMED_FILES_ONLY_DIRS)

    def test_a_folder_that_is_not_there_is_left_to_the_missing_directory_check(
        self, tmp_path: Path
    ) -> None:
        sys_paths = SystemFilePaths()
        sys_paths.set_barks_reader_files_dir(tmp_path, check_files=False)
        phase = core.PhaseResult("System File Paths")

        core._check_no_unnamed_files(phase, sys_paths)  # noqa: SLF001

        assert phase.errors == []
        assert phase.items_checked == 0

    def test_the_unnamed_files_check_is_part_of_the_phase(self, tmp_path: Path) -> None:
        sys_paths = SystemFilePaths()
        sys_paths.set_barks_reader_files_dir(tmp_path, check_files=False)
        (tmp_path / "Various").mkdir()
        (tmp_path / "Various" / "white.jpg").write_bytes(b"")
        collector = core.ErrorCollector()

        core.phase2_system_file_paths(collector, sys_paths)

        errors = _only_phase(collector).errors
        assert "various_files_dir: holds a file the app does not name: white.jpg" in errors

    def test_a_stale_generated_set_is_an_error(self, tmp_path: Path) -> None:
        sys_paths = SystemFilePaths()
        sys_paths.set_barks_reader_files_dir(tmp_path, check_files=False)
        phase = core.PhaseResult("System File Paths")

        with (
            patch.object(core.generated_files, "load_record", return_value={"a": {}}) as load,
            patch.object(
                core.generated_files, "stale_reasons", return_value=["how-to is stale: x"]
            ) as stale,
        ):
            core._check_generated_files(phase, sys_paths)  # noqa: SLF001

        assert phase.errors == ["generated files: how-to is stale: x"]
        record, dirs = stale.call_args.args
        assert record == load.return_value
        assert dirs.how_to == sys_paths.get_how_to_doc_dir()
        assert dirs.indexes == sys_paths.get_barks_reader_indexes_dir()

    def test_generated_sets_as_recorded_add_no_error(self, tmp_path: Path) -> None:
        sys_paths = SystemFilePaths()
        sys_paths.set_barks_reader_files_dir(tmp_path, check_files=False)
        phase = core.PhaseResult("System File Paths")

        with patch.object(core.generated_files, "stale_reasons", return_value=[]):
            core._check_generated_files(phase, sys_paths)  # noqa: SLF001

        assert phase.errors == []
        assert phase.items_checked == len(core.generated_files.GENERATED_SETS)


# ---------------------------------------------------------------------------
# Phase 10
# ---------------------------------------------------------------------------


def _body_pages(count: int) -> SrceAndDestPages:
    pages = [CleanPage(f"{num:03d}.jpg", PageType.BODY) for num in range(1, count + 1)]
    return SrceAndDestPages(srce_pages=pages, dest_pages=pages)


class TestPhase10Layout:
    @pytest.fixture
    def segments_root(self, tmp_path: Path) -> Path:
        (tmp_path / VOLUME_DIR).mkdir()
        return tmp_path

    @pytest.fixture
    def sys_paths(self, segments_root: Path) -> MagicMock:
        paths = MagicMock()
        paths.get_barks_reader_fantagraphics_panel_segments_root_dir.return_value = segments_root
        return paths

    @pytest.fixture
    def db(self) -> Iterator[MagicMock]:
        comic = MagicMock()
        comic.fanta_info.comic_book_info.title = Titles.LOST_IN_THE_ANDES
        comic.solo_page_keys = set()
        with patch.object(core, "ComicsDatabase") as db_class:
            database = db_class.return_value
            database.get_comic_book.return_value = comic
            database.get_fantagraphics_volume_title.return_value = VOLUME_DIR
            yield database

    @pytest.fixture
    def pages(self) -> Iterator[MagicMock]:
        """Stand in for both page sources: the enumeration and the reader's adapter."""
        pages = _body_pages(2)
        with (
            patch.object(core, "get_srce_and_dest_pages_in_order", return_value=pages),
            patch.object(core, "FantagraphicsPanelSegmentsAdapter") as adapter_class,
        ):
            adapter_class.return_value.get_sorted_pages.return_value = pages
            yield adapter_class.return_value

    @staticmethod
    def _write_segment_files(segments_root: Path, *stems: str) -> None:
        for stem in stems:
            (segments_root / VOLUME_DIR / f"{stem}.json").write_text("{}", encoding="utf-8")

    @staticmethod
    def _run(sys_paths: MagicMock, title: str = ANDES) -> core.PhaseResult:
        collector = core.ErrorCollector()
        core.phase10_layout(collector, sys_paths, core.FantaState(), [title])
        return _only_phase(collector)

    @pytest.mark.usefixtures("db", "pages")
    def test_a_title_with_its_segments_builds_cleanly(
        self, sys_paths: MagicMock, segments_root: Path
    ) -> None:
        self._write_segment_files(segments_root, "001", "002")
        phase = self._run(sys_paths)
        assert phase.errors == []
        assert phase.items_checked == 1

    @pytest.mark.usefixtures("pages")
    def test_the_layouts_built_are_kept_for_phase_12(
        self, sys_paths: MagicMock, segments_root: Path, db: MagicMock
    ) -> None:
        self._write_segment_files(segments_root, "001", "002")
        built = core.phase10_layout(core.ErrorCollector(), sys_paths, core.FantaState(), [ANDES])
        assert built is not None
        assert built.db is db
        assert built.panel_segments_root == segments_root
        comic, layout = built.layouts[ANDES]
        assert comic is db.get_comic_book.return_value
        assert list(layout.page_map) == ["1", "2"]

    @pytest.mark.usefixtures("db")
    def test_a_layout_that_failed_is_not_kept(
        self, sys_paths: MagicMock, segments_root: Path, pages: MagicMock
    ) -> None:
        self._write_segment_files(segments_root, "001", "002")
        pages.get_sorted_pages.side_effect = FileNotFoundError("no such json")
        built = core.phase10_layout(core.ErrorCollector(), sys_paths, core.FantaState(), [ANDES])
        assert built is not None
        assert built.layouts == {}

    def test_without_a_database_there_are_no_layouts(self, sys_paths: MagicMock) -> None:
        with patch.object(core, "ComicsDatabase", side_effect=RuntimeError("no ini")):
            assert core.phase10_layout(core.ErrorCollector(), sys_paths, core.FantaState()) is None

    @pytest.mark.usefixtures("db")
    def test_a_raising_build_is_a_layout_failure(
        self, sys_paths: MagicMock, segments_root: Path, pages: MagicMock
    ) -> None:
        self._write_segment_files(segments_root, "001", "002")
        pages.get_sorted_pages.side_effect = FileNotFoundError("no such json")
        phase = self._run(sys_paths)
        assert _kinds(phase) == ["kind=layout_build_failed"]
        assert "FileNotFoundError: no such json" in phase.errors[0]

    @pytest.mark.usefixtures("db")
    def test_an_empty_page_list_cannot_be_laid_out(
        self, sys_paths: MagicMock, pages: MagicMock
    ) -> None:
        pages.get_sorted_pages.return_value = _body_pages(0)
        with patch.object(core, "get_srce_and_dest_pages_in_order", return_value=_body_pages(0)):
            phase = self._run(sys_paths)
        assert _kinds(phase) == ["kind=layout_build_failed"]

    @pytest.mark.usefixtures("pages")
    def test_a_comic_that_will_not_load_is_reported_once(
        self, sys_paths: MagicMock, db: MagicMock
    ) -> None:
        db.get_comic_book.side_effect = KeyError("bad ini")
        phase = self._run(sys_paths)
        assert _kinds(phase) == ["kind=comic_book_load_failed"]

    @pytest.mark.usefixtures("pages")
    def test_a_one_pager_is_not_a_title_of_its_own(
        self, sys_paths: MagicMock, db: MagicMock
    ) -> None:
        one_pager = ENUM_TO_STR_TITLE[next(iter(ONE_PAGERS))]
        phase = self._run(sys_paths, one_pager)
        assert phase.items_checked == 0
        db.get_comic_book.assert_not_called()

    @pytest.mark.usefixtures("db")
    def test_a_missing_json_skips_the_build_that_would_fail_on_it(
        self, sys_paths: MagicMock, segments_root: Path, pages: MagicMock
    ) -> None:
        self._write_segment_files(segments_root, "001")
        phase = self._run(sys_paths)
        assert _kinds(phase) == ["kind=missing_segments_json"]
        assert "page=002" in phase.errors[0]
        pages.get_sorted_pages.assert_not_called()

    @pytest.mark.usefixtures("db", "pages")
    def test_a_missing_volume_dir_is_one_error(
        self, sys_paths: MagicMock, segments_root: Path
    ) -> None:
        (segments_root / VOLUME_DIR).rmdir()
        phase = self._run(sys_paths)
        assert _kinds(phase) == ["kind=missing_segments_dir"]


def _check_title_files(
    tmp_path: Path, title: Titles, known_missing: frozenset[str] = frozenset()
) -> tuple[core.PhaseResult, core._TitleCounts | None]:
    """Run one title's panel-file check against a panel source rooted at ``tmp_path``."""
    file_paths = MagicMock(barks_panels_are_encrypted=False)
    file_paths.get_file_ext.return_value = ".png"
    file_paths.get_panel_dir.return_value = tmp_path
    phase = core.PhaseResult(name="Per-title Panel Files")
    ctx = core._AuditCtx(panel_source=tmp_path, is_zip=False)  # noqa: SLF001
    counts = core._validate_title_files(  # noqa: SLF001
        phase, file_paths, ctx, ENUM_TO_STR_TITLE[title], known_missing
    )
    return phase, counts


class TestValidateTitleFiles:
    """A title's panel files, against a panel source with none at all."""

    def test_a_story_needs_an_inset_and_a_panel_file(self, tmp_path: Path) -> None:
        phase, _ = _check_title_files(tmp_path, Titles.LOST_IN_THE_ANDES)
        assert _kinds(phase) == ["kind=missing_inset", "kind=no_panel_files"]

    def test_the_all_covers_collection_needs_neither(self, tmp_path: Path) -> None:
        assert _check_title_files(tmp_path, Titles.ALL_COVERS)[0].errors == []


class TestKnownMissingInsets:
    ONE_PAGER = get_located_one_pagers()[0]

    def _listed(self) -> frozenset[str]:
        return frozenset({ENUM_TO_STR_TITLE[self.ONE_PAGER]})

    def test_a_located_one_pager_needs_its_inset(self, tmp_path: Path) -> None:
        phase, _ = _check_title_files(tmp_path, self.ONE_PAGER)
        assert _kinds(phase) == ["kind=missing_inset"]

    def test_listed_it_is_counted_not_failed(self, tmp_path: Path) -> None:
        phase, counts = _check_title_files(tmp_path, self.ONE_PAGER, self._listed())
        assert phase.errors == []
        assert counts is not None
        assert counts.inset_known_missing is True

    def test_listed_with_its_inset_is_stale(self, tmp_path: Path) -> None:
        Image.new("RGB", (4, 4)).save(tmp_path / get_filename_from_title(self.ONE_PAGER, ".png"))
        phase, _ = _check_title_files(tmp_path, self.ONE_PAGER, self._listed())
        assert _kinds(phase) == ["kind=known_missing_inset_present"]

    def test_listed_but_needing_no_inset_is_stale(self, tmp_path: Path) -> None:
        listed = frozenset({ENUM_TO_STR_TITLE[Titles.ALL_COVERS]})
        phase, _ = _check_title_files(tmp_path, Titles.ALL_COVERS, listed)
        assert _kinds(phase) == ["kind=known_missing_inset_not_required"]

    def test_a_line_that_names_no_title_fails(self) -> None:
        collector = core.ErrorCollector()
        core.phase8a_per_title_panel_files(
            collector, [], MagicMock(), titles_filter=[], known_missing_insets=frozenset({"Nope"})
        )
        assert _kinds(_only_phase(collector)) == ["kind=unknown_title"]

    def test_the_file_skips_comments_and_blank_lines(self, tmp_path: Path) -> None:
        path = tmp_path / "known.txt"
        path.write_text("# a comment\n\n  Lost in the Andes!  \nCoffee for Two\n", encoding="utf-8")
        assert core.load_known_missing_insets(path) == {"Lost in the Andes!", "Coffee for Two"}

    def test_no_file_is_an_empty_list(self, tmp_path: Path) -> None:
        assert core.load_known_missing_insets(tmp_path / "absent.txt") == frozenset()

    def test_the_committed_list_names_only_titles(self) -> None:
        listed = core.load_known_missing_insets()
        assert listed
        assert listed <= STR_TITLE_TO_ENUM.keys()


class TestCheckSegmentsJson:
    MEMBER = "images/001.jpg"
    SRCE_TIME = (2024, 6, 1, 12, 0, 0)

    @pytest.fixture
    def volume_zip(self, tmp_path: Path) -> Iterator[zipfile.ZipFile]:
        path = tmp_path / "volume.cbz"
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr(zipfile.ZipInfo(self.MEMBER, date_time=self.SRCE_TIME), b"jpg")
        with zipfile.ZipFile(path) as zf:
            yield zf

    def _check(self, tmp_path: Path, volume_zip: zipfile.ZipFile) -> tuple[bool, core.PhaseResult]:
        phase = core.PhaseResult(name="test")
        present = core._check_segments_json(  # noqa: SLF001
            phase,
            core._Phase10Counts(),  # noqa: SLF001
            ANDES,
            "001",
            tmp_path,
            volume_zip,
            # A Windows path, so that every platform checks the member is named with '/'.
            PureWindowsPath(self.MEMBER),
        )
        return present, phase

    def _write_json(self, tmp_path: Path, offset: float) -> None:
        json_path = tmp_path / "001.json"
        json_path.write_text("{}", encoding="utf-8")
        mtime = time.mktime((*self.SRCE_TIME, 0, 0, -1)) + offset
        os.utime(json_path, (mtime, mtime))

    def test_missing(self, tmp_path: Path, volume_zip: zipfile.ZipFile) -> None:
        present, phase = self._check(tmp_path, volume_zip)
        assert not present
        assert _kinds(phase) == ["kind=missing_segments_json"]

    def test_newer_than_its_page_is_fine(self, tmp_path: Path, volume_zip: zipfile.ZipFile) -> None:
        self._write_json(tmp_path, offset=60)
        present, phase = self._check(tmp_path, volume_zip)
        assert present
        assert phase.errors == []

    def test_older_than_its_page_is_stale(
        self, tmp_path: Path, volume_zip: zipfile.ZipFile
    ) -> None:
        self._write_json(tmp_path, offset=-60)
        present, phase = self._check(tmp_path, volume_zip)
        assert present  # stale, but the reader can still build from it
        assert _kinds(phase) == ["kind=stale_segments_json"]


# ---------------------------------------------------------------------------
# Phase 11
# ---------------------------------------------------------------------------


def _write_bundle(bundle: Path, pages: dict[str, str | None]) -> Path:
    """Write a bundle root and story pages: relative path under stories -> title (None: none)."""
    files = {"index.md": "---\ntitle: Index\n---\n"}
    for rel, title in pages.items():
        frontmatter = f'title: "{title}"' if title is not None else "type: concept"
        files[f"concept/stories/{rel}"] = f"---\n{frontmatter}\n---\n\nBody.\n"
    return write_tree(bundle, files)


def _run_wiki(
    bundle: Path | None, titles: list[str] | None = None, *, strict: bool = False
) -> core.PhaseResult:
    collector = core.ErrorCollector()
    core.phase11_wiki(collector, bundle, titles, strict=strict)
    return _only_phase(collector)


def _gyro_title() -> Titles:
    return next(
        title
        for title, info in ALL_FANTA_COMIC_BOOK_INFO.items()
        if info.series_name == "Gyro Gearloose"
    )


class TestPhase11Wiki:
    def test_a_joined_page(self, tmp_path: Path) -> None:
        bundle = _write_bundle(tmp_path, {"donald-duck-adventures/lost-in-the-andes.md": ANDES})
        phase = _run_wiki(bundle, [ANDES])
        assert phase.errors == []
        assert "1 joined" in phase.summary_extra

    def test_a_page_in_a_directory_the_reader_does_not_look_in(self, tmp_path: Path) -> None:
        bundle = _write_bundle(tmp_path, {"misc/lost-in-the-andes.md": ANDES})
        phase = _run_wiki(bundle, [ANDES])
        assert _kinds(phase) == ["kind=wiki_page_unreachable"]
        assert "looked_in=donald-duck-adventures" in phase.errors[0]

    def test_a_non_canonical_title_on_a_story_slug(self, tmp_path: Path) -> None:
        bundle = _write_bundle(
            tmp_path, {"donald-duck-adventures/lost-in-the-andes.md": "Lost In The Andes!"}
        )
        phase = _run_wiki(bundle, [ANDES])
        assert _kinds(phase) == ["kind=story_page_title_mismatch"]
        assert f"expected={ANDES!r}" in phase.errors[0]

    def test_a_non_corpus_story_is_only_counted(self, tmp_path: Path) -> None:
        bundle = _write_bundle(tmp_path, {"non-disney/a-western-tale.md": "A Western Tale"})
        phase = _run_wiki(bundle, [ANDES])
        assert phase.errors == []
        assert "1 outside-corpus" in phase.summary_extra

    def test_a_page_that_is_not_utf8_is_its_own_error(self, tmp_path: Path) -> None:
        """A page the reader cannot decode is reported, and the other pages still join."""
        bundle = _write_bundle(tmp_path, {"donald-duck-adventures/lost-in-the-andes.md": ANDES})
        bad = bundle / "concept" / "stories" / "misc" / "latin-1.md"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_bytes(b"---\ntitle: Caf\xe9\n---\n")
        phase = _run_wiki(bundle, [ANDES])
        assert _kinds(phase) == ["kind=story_page_unreadable"]
        assert "Page:concept/stories/misc/latin-1.md" in phase.errors[0]
        assert "1 joined" in phase.summary_extra

    def test_a_page_with_no_title(self, tmp_path: Path) -> None:
        bundle = _write_bundle(tmp_path, {"misc/untitled.md": None})
        phase = _run_wiki(bundle)
        assert _kinds(phase) == ["kind=story_page_no_title"]

    def test_a_title_the_reader_does_not_carry_is_skipped(self, tmp_path: Path) -> None:
        title = next(t for t in Titles if t not in ALL_FANTA_COMIC_BOOK_INFO)
        bundle = _write_bundle(tmp_path, {"misc/elsewhere.md": ENUM_TO_STR_TITLE[title]})
        phase = _run_wiki(bundle, [ANDES])
        assert phase.errors == []
        assert "1 not-in-reader" in phase.summary_extra

    def test_a_story_filed_in_both_candidate_directories(self, tmp_path: Path) -> None:
        title = _gyro_title()
        title_str = ENUM_TO_STR_TITLE[title]
        slug = core.story_slug(title_str)
        bundle = _write_bundle(
            tmp_path,
            {f"gyro-gearloose-stories/{slug}.md": title_str, f"misc/{slug}.md": title_str},
        )
        phase = _run_wiki(bundle, [title_str])
        assert _kinds(phase) == ["kind=duplicate_wiki_page"]

    def test_an_unwritten_page_is_counted_by_default(self, tmp_path: Path) -> None:
        phase = _run_wiki(_write_bundle(tmp_path, {}), [ANDES])
        assert phase.errors == []
        assert "1 unwritten" in phase.summary_extra

    def test_an_unwritten_page_fails_when_strict(self, tmp_path: Path) -> None:
        phase = _run_wiki(_write_bundle(tmp_path, {}), [ANDES], strict=True)
        assert _kinds(phase) == ["kind=missing_wiki_page"]
        assert "slug=lost-in-the-andes" in phase.errors[0]

    def test_no_bundle(self) -> None:
        assert _run_wiki(None).errors == ["Wiki: missing_bundle"]


class TestResolveWikiBundleDir:
    @staticmethod
    def _cfg_info(tmp_path: Path, **settings: str) -> MagicMock:
        config = ConfigParser()
        config[BARKS_READER_SECTION] = settings
        ini = tmp_path / "barks-reader.ini"
        with ini.open("w") as f:
            config.write(f)
        cfg_info = MagicMock()
        cfg_info.app_config_path = ini
        return cfg_info

    def test_an_explicit_bundle_wins(self, tmp_path: Path) -> None:
        bundle = _write_bundle(tmp_path / "explicit", {})
        cfg_info = self._cfg_info(tmp_path, **{USE_LIVE_WIKI_BUNDLE: "1"})
        assert core.resolve_wiki_bundle_dir(cfg_info, tmp_path, bundle) == bundle

    def test_the_live_bundle_when_switched_on(self, tmp_path: Path) -> None:
        bundle = _write_bundle(tmp_path / "live", {})
        cfg_info = self._cfg_info(
            tmp_path, **{USE_LIVE_WIKI_BUNDLE: "1", WIKI_BUNDLE_DIR: str(bundle)}
        )
        assert core.resolve_wiki_bundle_dir(cfg_info, tmp_path, None) == bundle

    def test_the_live_bundle_unset(self, tmp_path: Path) -> None:
        cfg_info = self._cfg_info(
            tmp_path,
            **{USE_LIVE_WIKI_BUNDLE: "1", WIKI_BUNDLE_DIR: UNSET_WIKI_BUNDLE_DIR_MARKER},
        )
        assert core.resolve_wiki_bundle_dir(cfg_info, tmp_path, None) is None

    def test_the_reader_files_copy_by_default(self, tmp_path: Path) -> None:
        bundle = _write_bundle(tmp_path / WIKI_BUNDLE_SUBDIR, {})
        cfg_info = self._cfg_info(tmp_path)
        assert core.resolve_wiki_bundle_dir(cfg_info, tmp_path, None) == bundle

    def test_a_directory_without_an_index_is_not_a_bundle(self, tmp_path: Path) -> None:
        (tmp_path / WIKI_BUNDLE_SUBDIR).mkdir()
        cfg_info = self._cfg_info(tmp_path, **{USE_LIVE_WIKI_BUNDLE: "0"})
        assert core.resolve_wiki_bundle_dir(cfg_info, tmp_path, None) is None


# ---------------------------------------------------------------------------
# Phase 12
# ---------------------------------------------------------------------------

_NORMAL_PAGE = [[0, 0, 100, 100]] * 8
_SPLASH_PAGE = [[0, 0, 400, 100], *[[0, 0, 100, 100]] * 4]


def _write_segments(segments_dir: Path, stem: str, panels: list[list[int]]) -> None:
    segments = {"overall_bounds": [0, 0, 800, 100], "panels": panels}
    (segments_dir / f"{stem}.json").write_text(json.dumps(segments), encoding="utf-8")


class TestFindTitleSplashes:
    @staticmethod
    def _find(tmp_path: Path, page_types: list[PageType]) -> dict[str, Tags]:
        page_map = {
            str(num): PageInfo(
                num - 1,
                str(num),
                page_type,
                CleanPage(f"{num:03d}.jpg", page_type),
                CleanPage(f"{num:03d}.jpg", page_type),
            )
            for num, page_type in enumerate(page_types, 1)
        }
        db = MagicMock()
        db.get_fantagraphics_volume_title.return_value = VOLUME_DIR
        layout = MagicMock()
        layout.page_map = page_map
        return core.find_title_splashes(db, MagicMock(), layout, tmp_path)

    def test_a_splash_is_found_by_its_page_number(self, tmp_path: Path) -> None:
        (tmp_path / VOLUME_DIR).mkdir()
        for stem, panels in (("001", _NORMAL_PAGE), ("002", _NORMAL_PAGE), ("003", _SPLASH_PAGE)):
            _write_segments(tmp_path / VOLUME_DIR, stem, panels)
        assert self._find(tmp_path, [PageType.BODY] * 3) == {"3": Tags.SPLASH_FULL}

    def test_page_1_can_be_a_splash(self, tmp_path: Path) -> None:
        (tmp_path / VOLUME_DIR).mkdir()
        for stem, panels in (("001", _SPLASH_PAGE), ("002", _NORMAL_PAGE), ("003", _NORMAL_PAGE)):
            _write_segments(tmp_path / VOLUME_DIR, stem, panels)
        assert self._find(tmp_path, [PageType.BODY] * 3) == {"1": Tags.SPLASH_TITLE}

    def test_only_body_pages_are_read(self, tmp_path: Path) -> None:
        # The back-matter page has no JSON: reading it would raise.
        (tmp_path / VOLUME_DIR).mkdir()
        for stem, panels in (("001", _NORMAL_PAGE), ("002", _SPLASH_PAGE)):
            _write_segments(tmp_path / VOLUME_DIR, stem, panels)
        assert self._find(tmp_path, [PageType.BODY, PageType.BODY, PageType.BACK_MATTER]) == {
            "2": Tags.SPLASH_FULL
        }


_SPLASH_STORY = Titles.LOST_IN_THE_ANDES
_OTHER_STORY = Titles.VOODOO_HOODOO


def _built_layouts(*title_strs: str) -> core.BuiltLayouts:
    """Stand in for Phase 10's layouts: each story's comic carries its title."""
    built = core.BuiltLayouts(MagicMock(), Path("segments"))
    for title_str in title_strs:
        comic = MagicMock()
        comic.title_str = title_str
        built.layouts[title_str] = (comic, MagicMock())
    return built


class TestPhase12SplashTags:
    @staticmethod
    def _run(
        found: dict[Titles, list[str] | Exception],
        tagged: dict[Titles, list[str]],
        titles_filter: list[str] | None = None,
        story_titles: list[Titles] | None = None,
        exceptions: dict[Titles, list[str]] | None = None,
        tagged_kind: Tags = Tags.SPLASH_FULL,
    ) -> core.PhaseResult:
        def find(_db: object, comic: MagicMock, _layout: object, _root: Path) -> dict[str, Tags]:
            result = found.get(STR_TITLE_TO_ENUM[comic.title_str], [])
            if isinstance(result, Exception):
                raise result
            return dict.fromkeys(result, Tags.SPLASH_FULL)

        stories = [ENUM_TO_STR_TITLE[t] for t in (story_titles or list(found))]
        built = _built_layouts(*stories)
        collector = core.ErrorCollector()
        with (
            patch.object(core, "get_splash_story_titles", return_value=stories),
            patch.object(core, "find_title_splashes", side_effect=find),
            patch.object(core, "BARKS_TAGGED_TITLES", {core.Tags.SPLASH: list(tagged)}),
            patch.object(
                core,
                "BARKS_TAGGED_PAGES",
                {
                    (tag, title): pages
                    for title, pages in tagged.items()
                    for tag in (Tags.SPLASH, tagged_kind)
                },
            ),
            patch.object(core, "SPLASH_EXCEPTIONS", exceptions or {}),
        ):
            core.phase12_splash_tags(collector, built, titles_filter)
        return _only_phase(collector)

    def test_tags_that_agree_with_the_panels_pass(self) -> None:
        found: dict[Titles, list[str] | Exception] = {_SPLASH_STORY: ["7", "20"], _OTHER_STORY: []}
        phase = self._run(found, {_SPLASH_STORY: ["7", "20"]})
        assert phase.errors == []
        assert phase.items_checked == len(found)

    def test_an_untagged_splash(self) -> None:
        phase = self._run({_SPLASH_STORY: ["7"]}, {})
        assert _kinds(phase) == ["kind=splash_untagged"]
        assert "pages=7" in phase.errors[0]

    def test_a_tag_on_a_story_with_no_splash(self) -> None:
        phase = self._run({_SPLASH_STORY: []}, {_SPLASH_STORY: ["7"]})
        assert _kinds(phase) == ["kind=splash_tagged_without_splash"]

    def test_tagged_pages_that_differ(self) -> None:
        phase = self._run({_SPLASH_STORY: ["7", "20"]}, {_SPLASH_STORY: ["7"]})
        assert _kinds(phase) == ["kind=splash_pages_differ"]
        assert "found=7,20 tagged=7" in phase.errors[0]

    def test_a_page_tagged_as_another_kind_of_splash(self) -> None:
        phase = self._run(
            {_SPLASH_STORY: ["7"]}, {_SPLASH_STORY: ["7"]}, tagged_kind=Tags.SPLASH_CUT
        )
        assert _kinds(phase) == ["kind=splash_kind_differs"]
        assert "page=7 found=SPLASH_FULL tagged=SPLASH_CUT" in phase.errors[0]

    def test_a_story_whose_pages_cannot_be_read_is_unchecked(self) -> None:
        phase = self._run({_SPLASH_STORY: FileNotFoundError("no json")}, {_SPLASH_STORY: ["7"]})
        assert _kinds(phase) == ["kind=splash_unchecked"]

    def test_a_story_phase_10_could_not_lay_out_is_unchecked(self) -> None:
        collector = core.ErrorCollector()
        with patch.object(core, "get_splash_story_titles", return_value=[ANDES]):
            core.phase12_splash_tags(collector, _built_layouts(), [ANDES])
        phase = _only_phase(collector)
        assert _kinds(phase) == ["kind=splash_unchecked"]
        assert "no layout from Phase 10" in phase.errors[0]

    def test_without_phase_10s_layouts_nothing_is_checked(self) -> None:
        collector = core.ErrorCollector()
        core.phase12_splash_tags(collector, None)
        phase = _only_phase(collector)
        assert phase.errors == ["unchecked: Phase 10 built no layouts (no comics database)"]
        assert phase.items_checked == 0

    def test_a_tagged_title_that_is_no_story_checked(self) -> None:
        one_pager = next(iter(ONE_PAGERS))
        phase = self._run(
            {_SPLASH_STORY: ["7"]},
            {_SPLASH_STORY: ["7"], one_pager: []},
            story_titles=[_SPLASH_STORY],
        )
        assert _kinds(phase) == ["kind=splash_tagged_not_a_story"]

    def test_a_title_filter_judges_only_its_titles(self) -> None:
        phase = self._run(
            {_SPLASH_STORY: ["7"]},
            {_SPLASH_STORY: ["7"], _OTHER_STORY: ["3"]},
            titles_filter=[ENUM_TO_STR_TITLE[_SPLASH_STORY]],
        )
        assert phase.errors == []

    def test_an_excepted_title_may_go_untagged(self) -> None:
        phase = self._run({_SPLASH_STORY: ["1", "7"]}, {}, exceptions={_SPLASH_STORY: []})
        assert phase.errors == []
        assert "1 excepted" in phase.summary_extra

    def test_an_excepted_title_may_not_be_tagged(self) -> None:
        phase = self._run(
            {_SPLASH_STORY: ["1", "7"]},
            {_SPLASH_STORY: ["1", "7"]},
            exceptions={_SPLASH_STORY: []},
        )
        assert _kinds(phase) == ["kind=splash_tagged_without_splash"]

    def test_an_excepted_page_is_left_out_of_the_tag(self) -> None:
        found: dict[Titles, list[str] | Exception] = {_SPLASH_STORY: ["1", "7"]}
        exceptions = {_SPLASH_STORY: ["1"]}
        assert self._run(found, {_SPLASH_STORY: ["7"]}, exceptions=exceptions).errors == []
        phase = self._run(found, {_SPLASH_STORY: ["1", "7"]}, exceptions=exceptions)
        assert _kinds(phase) == ["kind=splash_pages_differ"]
        assert "found=7 tagged=1,7" in phase.errors[0]

    def test_an_exception_for_a_page_that_is_no_splash_is_stale(self) -> None:
        phase = self._run(
            {_SPLASH_STORY: ["7"]}, {_SPLASH_STORY: ["7"]}, exceptions={_SPLASH_STORY: ["1"]}
        )
        assert _kinds(phase) == ["kind=splash_exception_stale"]
        assert "pages=1" in phase.errors[0]

    def test_an_exception_for_a_story_with_no_splash_is_stale(self) -> None:
        phase = self._run({_SPLASH_STORY: []}, {}, exceptions={_SPLASH_STORY: []})
        assert _kinds(phase) == ["kind=splash_exception_stale"]

    def test_an_exception_that_is_no_story_checked(self) -> None:
        one_pager = next(iter(ONE_PAGERS))
        phase = self._run(
            {_SPLASH_STORY: ["7"]},
            {_SPLASH_STORY: ["7"]},
            story_titles=[_SPLASH_STORY],
            exceptions={one_pager: []},
        )
        assert _kinds(phase) == ["kind=splash_exception_not_a_story"]


class TestGetExpectedSplashPages:
    def test_a_title_without_exceptions_keeps_its_pages(self) -> None:
        with patch.object(core, "SPLASH_EXCEPTIONS", {}):
            assert core.get_expected_splash_pages(_SPLASH_STORY, ["1", "7"]) == ["1", "7"]

    def test_an_excepted_title_keeps_none(self) -> None:
        with patch.object(core, "SPLASH_EXCEPTIONS", {_SPLASH_STORY: []}):
            assert core.get_expected_splash_pages(_SPLASH_STORY, ["1", "7"]) == []

    def test_excepted_pages_are_left_out(self) -> None:
        with patch.object(core, "SPLASH_EXCEPTIONS", {_SPLASH_STORY: ["1"]}):
            assert core.get_expected_splash_pages(_SPLASH_STORY, ["1", "7"]) == ["7"]


class TestGetStaleSplashExceptionPages:
    @staticmethod
    def _stale(found: list[str], exceptions: dict[Titles, list[str]]) -> list[str] | None:
        with patch.object(core, "SPLASH_EXCEPTIONS", exceptions):
            return core.get_stale_splash_exception_pages(_SPLASH_STORY, found)

    def test_a_title_without_an_exception_has_nothing_stale(self) -> None:
        assert self._stale([], {}) is None

    def test_an_exception_whose_pages_are_still_splashes_holds(self) -> None:
        assert self._stale(["1", "7"], {_SPLASH_STORY: ["1"]}) is None

    def test_a_whole_title_exception_holds_while_there_is_a_splash(self) -> None:
        assert self._stale(["7"], {_SPLASH_STORY: []}) is None

    def test_exempt_pages_no_longer_splashes_are_stale(self) -> None:
        assert self._stale(["7"], {_SPLASH_STORY: ["1", "7", "9"]}) == ["1", "9"]

    def test_with_no_splash_at_all_the_whole_exception_is_stale(self) -> None:
        assert self._stale([], {_SPLASH_STORY: ["1"]}) == []
        assert self._stale([], {_SPLASH_STORY: []}) == []


class TestGetSplashStoryTitles:
    def test_articles_and_collections_are_left_out(self) -> None:
        titles = {STR_TITLE_TO_ENUM[t] for t in core.get_splash_story_titles()}
        assert _SPLASH_STORY in titles
        assert not titles & set(NON_COMIC_TITLES)
        assert not titles & set(ONE_PAGERS)
        assert not any(is_one_pager_collection(t) or is_covers_collection(t) for t in titles)


# ---------------------------------------------------------------------------
# Phase 13
# ---------------------------------------------------------------------------

_OTHER = ENUM_TO_STR_TITLE[_OTHER_STORY]
_ANDES_VOLUME = 7
_STORIES = [(ANDES, _ANDES_VOLUME), (_OTHER, 8)]
_ONE_PAGER = ENUM_TO_STR_TITLE[Titles.NEST_EGG_COLLECTOR]
_DUK_DUK = "QWAK QWAKS ARE A VOODOO CULT OF THE [b]DUK DUK[/b] TRIBE"


def _bubble(
    title: str,
    page: str,
    group: str,
    text: str,
    speaker: str = "",
    *,
    kind: str = "dialogue",
    **entities: str,
) -> dict[str, str]:
    """Return a stored bubble, its entities given by type: ``person="Duk Duk,Qwak Qwaks"``.

    ``kind`` is its lettering's type: "dialogue", "sound_effect", or "" for an index
    built before the type was stored.
    """
    doc = {
        "title": title,
        "fanta_vol": "7",
        "fanta_page": page,
        "comic_page": "1",
        "content_id": group,
        "panel_num": "1",
        "speaker": speaker,
        "type": kind,
        "unstemmed": strip_markup(text).lower(),
        "content_raw": text,
    }
    doc.update({f"entities_{entity_type}": names for entity_type, names in entities.items()})
    return doc


def _index(
    tmp_path: Path,
    docs: list[dict[str, str]],
    volumes: str = "[7]",
    terms: dict[str, list[str]] | None = None,
    speakers: dict[str, int] | None = None,
) -> MagicMock:
    """Write an index and its sidecars under ``tmp_path`` and return the sys paths to it.

    Unless given, the term and speaker sidecars say what the bubbles store, as a
    build's do; ``volumes`` is the raw text of the volumes file, "" for none.
    """
    folder = tmp_path / "Indexes"
    folder.mkdir(parents=True)
    build_test_index(folder, docs)
    if volumes:
        (folder / core.INDEX_VOLUMES_FILE).write_text(volumes, encoding="utf-8")
    if terms is None:
        terms = {}
        for doc in docs:
            for key, names in doc.items():
                if key.startswith("entities_") and names:
                    terms.setdefault(key.removeprefix("entities_"), []).extend(names.split(","))
    for entity_type, names in terms.items():
        (folder / f"entities-{entity_type}-terms.json").write_text(
            json.dumps(sorted(set(names))), encoding="utf-8"
        )
    if speakers is None:
        speakers = {}
        for doc in docs:
            if doc["speaker"]:
                speakers[doc["speaker"]] = speakers.get(doc["speaker"], 0) + 1
    (folder / "speakers.json").write_text(json.dumps(speakers), encoding="utf-8")
    sys_paths = MagicMock()
    sys_paths.get_barks_reader_indexes_dir.return_value = folder
    # Not there until a test draws the charts: see _with_speech_charts.
    sys_paths.get_statistics_dir.return_value = tmp_path / "Statistics"
    sys_paths.get_sound_effects_file.return_value = tmp_path / "Sound Effects.zip"
    sys_paths.get_characters_file.return_value = tmp_path / "Characters.zip"
    sys_paths.get_signs_file.return_value = tmp_path / "Signs and Headlines.zip"
    sys_paths.get_splashes_file.return_value = tmp_path / "On the Wall.zip"
    sys_paths.get_silhouettes_file.return_value = tmp_path / "Silhouettes.zip"
    sys_paths.get_irregular_panels_file.return_value = tmp_path / "Irregular Panels.zip"
    return sys_paths


def _tile(word: str = "CRASH", **changes: Any) -> SoundEffectTile:  # noqa: ANN401
    """Return a tile whose picture is where ``_bubble`` has its bubbles, on page 041."""
    title = STR_TITLE_TO_ENUM[ANDES]
    image = f"tiles/{word}.jpg"
    tile = SoundEffectTile(word, 1, (), title, "1", 7, "041", 1, image, aspect=2.0)
    return replace(tile, **changes)


def _character(name: str = "Zippo", **changes: Any) -> CharacterTile:  # noqa: ANN401
    """Return a tile whose picture is from where ``_bubble`` has its bubbles, on page 041."""
    title = STR_TITLE_TO_ENUM[ANDES]
    tile = CharacterTile(name, 1, title, "1", 7, "041", 1, f"tiles/{name}.jpg", aspect=2.0)
    return replace(tile, **changes)


def _sign(name: str = "KEEP OUT!", **changes: Any) -> SignTile:  # noqa: ANN401
    """Return a tile whose picture is from where ``_bubble`` has its bubbles, on page 041."""
    title = STR_TITLE_TO_ENUM[ANDES]
    tile = SignTile(name, "For sale", title, "1", 7, "041", 1, "tiles/001.jpg", aspect=2.0)
    return replace(tile, **changes)


def _write_wall(
    file: Path,
    tiles: Sequence[SoundEffectTile | CharacterTile | SignTile | SplashTile],
    pictures: dict[str, bytes] | None = None,
) -> None:
    """Write the wall's file, with a picture twice as wide as it is tall for each tile."""
    picture = io.BytesIO()
    Image.new("RGB", (40, 20), "red").save(picture, "JPEG")
    if pictures is None:
        pictures = {tile.image: picture.getvalue() for tile in tiles}
    file.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr(WALL_TABLE, table_to_json(tiles))
        for name, content in pictures.items():
            archive.writestr(name, content)


def _with_speech_charts(sys_paths: MagicMock, docs: list[dict[str, str]]) -> Path:
    """Write the charts' sidecar as the generator would from ``docs``; return its path."""
    statistics_dir = sys_paths.get_statistics_dir.return_value
    statistics_dir.mkdir()
    sidecar = statistics_dir / CHART_DATA_FILE
    series = [*all_series(), *speech_series(bubbles_from_stored_fields(docs))]
    sidecar.write_text(dump_series(series), encoding="utf-8")
    return sidecar


def _run_index_phase(
    sys_paths: MagicMock,
    stories: list[tuple[str, int]] | None = None,
    titles_filter: list[str] | None = None,
    one_pagers: list[tuple[str, int, str]] | None = None,
    ledger: Sequence[LedgerEntry] = (),
    quotes: Sequence[QuoteEntry] = (),
) -> core.PhaseResult:
    """Run the phase over an index, with only the stories, one-pagers and tables of quotes given."""

    def story_titles(titles_filter: list[str] | None = None) -> list[tuple[str, int]]:
        return [
            (title, volume)
            for title, volume in (stories or _STORIES)
            if titles_filter is None or title in titles_filter
        ]

    collector = core.ErrorCollector()
    with (
        patch.object(core, "get_index_story_titles", side_effect=story_titles),
        patch.object(core, "get_index_one_pagers", return_value=one_pagers or []),
        patch.object(core, "BARKS_LEDGER", {LedgerChapter.PRICES: tuple(ledger)}),
        patch.object(core, "BARKS_QUOTES", {QuoteTheme.ROGUES: tuple(quotes)}),
    ):
        core.phase13_search_index(collector, sys_paths, titles_filter)
    return _only_phase(collector)


class TestPhase13SearchIndex:
    def test_a_sound_index_passes(self, tmp_path: Path) -> None:
        docs = [
            _bubble(ANDES, "041", "0", _DUK_DUK, "Donald", person="Duk Duk,Qwak Qwaks"),
            _bubble(ANDES, "041", "1", "SQUARE EGGS!", "Donald"),
        ]
        phase = _run_index_phase(_index(tmp_path, docs))
        assert phase.errors == []
        assert phase.items_checked == len(docs)
        assert phase.summary_extra == "(1 volumes, 1 titles, 0 titles with a name no bubble says)"

    def test_a_name_its_bubble_does_not_say(self, tmp_path: Path) -> None:
        """One error per title, counting its bubbles and naming the first."""
        docs = [
            _bubble(ANDES, "041", "0", _DUK_DUK, person="Duk Duk"),
            _bubble(ANDES, "041", "1", "AT LAST, SOMETHING EASY!", person="Pulpbugle"),
            _bubble(ANDES, "042", "3", "SQUARE EGGS!", location="Duckburg"),
        ]
        phase = _run_index_phase(_index(tmp_path, docs))
        assert _kinds(phase) == ["kind=index_entity_not_in_bubble"]
        assert phase.errors[0].startswith(f"Title:{ANDES} ")
        assert 'bubbles=2 first=page 041 group 1 person "Pulpbugle"' in phase.errors[0]
        assert "1 titles with a name no bubble says" in phase.summary_extra

    def test_a_name_read_through_markup_and_a_lettering_break(self, tmp_path: Path) -> None:
        """The tagger saw ai_text: breaks joined, markup gone, so the check reads the same."""
        docs = [
            _bubble(
                ANDES,
                "041",
                "0",
                "GO TO [b]DUCK[/b]\u00ad\nBURG, DUK\nDUK!",
                location="Duckburg",
                person="Duk Duk",
            )
        ]
        assert _run_index_phase(_index(tmp_path, docs)).errors == []

    def test_a_story_of_an_indexed_volume_with_no_bubble_is_missing(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", "SQUARE EGGS!")]
        phase = _run_index_phase(_index(tmp_path, docs), stories=[(ANDES, 7), (_OTHER, 7)])
        assert _kinds(phase) == ["kind=index_title_missing"]
        assert phase.errors[0] == f"Title:{_OTHER} kind=index_title_missing volume=7"

    def test_a_story_of_a_volume_not_yet_indexed_is_not_required(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", "SQUARE EGGS!")]
        assert _run_index_phase(_index(tmp_path, docs), stories=_STORIES).errors == []

    def test_an_indexed_title_that_is_no_story(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", "EGGS!"), _bubble("Not a Story", "001", "0", "HI!")]
        phase = _run_index_phase(_index(tmp_path, docs))
        assert phase.errors == ["Title:Not a Story kind=index_title_not_a_story"]
        # A subset of titles cannot say what else the index should hold.
        assert _run_index_phase(_index(tmp_path / "f", docs), titles_filter=[ANDES]).errors == []

    def test_a_one_pager_no_story_has_is_indexed_under_its_own_title(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", "EGGS!"), _bubble(_ONE_PAGER, "112", "0", "MONEY!")]
        phase = _run_index_phase(_index(tmp_path, docs), one_pagers=[(_ONE_PAGER, 7, "112")])
        assert phase.errors == []

    def test_a_one_pager_a_story_has_is_indexed_under_the_story(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", "EGGS!"), _bubble(ANDES, "112", "0", "MONEY!")]
        phase = _run_index_phase(_index(tmp_path, docs), one_pagers=[(_ONE_PAGER, 7, "112")])
        assert phase.errors == []

    def test_a_one_pager_with_no_bubble_on_its_page_is_missing(self, tmp_path: Path) -> None:
        """Under no title: the page number alone, on another volume's page, is not it."""
        docs = [_bubble(ANDES, "041", "0", "EGGS!"), _bubble(ANDES, "112", "0", "MONEY!")]
        one_pagers = [(_ONE_PAGER, 7, "113"), ("Another One-Pager", 8, "112")]
        sys_paths = _index(tmp_path, docs, volumes="[7, 8]")
        phase = _run_index_phase(sys_paths, stories=[(ANDES, 7)], one_pagers=one_pagers)
        assert phase.errors == [
            f"Title:{_ONE_PAGER} kind=index_one_pager_missing volume=7 page=113",
            "Title:Another One-Pager kind=index_one_pager_missing volume=8 page=112",
        ]
        # A subset of titles cannot say what else the index should hold.
        filtered = _run_index_phase(sys_paths, titles_filter=[ANDES], one_pagers=one_pagers)
        assert filtered.errors == []

    def test_a_one_pager_of_a_volume_not_yet_indexed_is_not_required(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", "EGGS!")]
        phase = _run_index_phase(_index(tmp_path, docs), one_pagers=[(_ONE_PAGER, 28, "112")])
        assert phase.errors == []

    def test_a_one_pager_under_its_own_title_and_under_a_story_is_found_twice(
        self, tmp_path: Path
    ) -> None:
        """A stale index: the page is the story's, and the one-pager's own title has it too."""
        docs = [
            _bubble(ANDES, "041", "0", "EGGS!"),
            _bubble(ANDES, "112", "0", "MONEY!"),
            _bubble(_ONE_PAGER, "112", "0", "MONEY!"),
        ]
        sys_paths = _index(tmp_path, docs)
        phase = _run_index_phase(sys_paths, one_pagers=[(_ONE_PAGER, 7, "112")])
        assert phase.errors == [
            (
                f"Title:{_ONE_PAGER} kind=index_one_pager_under_two_titles volume=7 page=112"
                f' also="{ANDES}"'
            )
        ]
        # A subset of titles cannot say what else the index should hold.
        filtered = _run_index_phase(
            sys_paths, titles_filter=[ANDES], one_pagers=[(_ONE_PAGER, 7, "112")]
        )
        assert filtered.errors == []

    def test_two_stories_with_bubbles_on_a_one_pagers_page_are_not_its_business(
        self, tmp_path: Path
    ) -> None:
        """The one-pager is under neither title of its own: nothing of it is found twice."""
        docs = [_bubble(ANDES, "112", "0", "MONEY!"), _bubble(_OTHER, "112", "1", "EGGS!")]
        sys_paths = _index(tmp_path, docs, volumes="[7, 8]")
        phase = _run_index_phase(sys_paths, one_pagers=[(_ONE_PAGER, 7, "112")])
        assert phase.errors == []

    def test_a_one_pagers_own_title_has_bubbles_on_its_page_alone(self, tmp_path: Path) -> None:
        docs = [
            _bubble(ANDES, "041", "0", "EGGS!"),
            _bubble(_ONE_PAGER, "112", "0", "MONEY!"),
            _bubble(_ONE_PAGER, "114", "0", "MORE MONEY!"),
            _bubble(_ONE_PAGER, "113", "0", "AND MORE!"),
        ]
        phase = _run_index_phase(_index(tmp_path, docs), one_pagers=[(_ONE_PAGER, 7, "112")])
        assert phase.errors == [
            (
                f"Title:{_ONE_PAGER} kind=index_one_pager_on_another_page volume=7 page=112"
                " pages=2 first=volume 7 page 113"
            )
        ]

    def test_a_one_pager_indexed_only_on_another_page_is_on_it_and_missing(
        self, tmp_path: Path
    ) -> None:
        """Even one of a volume the index does not claim is held to its own page."""
        docs = [_bubble(ANDES, "041", "0", "EGGS!"), _bubble(_ONE_PAGER, "113", "0", "MONEY!")]
        one_pagers = [(_ONE_PAGER, 7, "112"), ("Another One-Pager", 28, "112")]
        docs.append(_bubble("Another One-Pager", "200", "0", "QUACK!"))
        phase = _run_index_phase(_index(tmp_path, docs), one_pagers=one_pagers)
        assert phase.errors == [
            (
                f"Title:{_ONE_PAGER} kind=index_one_pager_on_another_page volume=7 page=112"
                " pages=1 first=volume 7 page 113"
            ),
            f"Title:{_ONE_PAGER} kind=index_one_pager_missing volume=7 page=112",
            (
                "Title:Another One-Pager kind=index_one_pager_on_another_page volume=28 page=112"
                " pages=1 first=volume 7 page 200"
            ),
        ]

    def test_a_wordless_one_pager_need_have_no_bubble(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", "EGGS!")]
        sys_paths = _index(tmp_path, docs)
        one_pagers = [(_ONE_PAGER, 7, "112")]
        assert _run_index_phase(sys_paths, one_pagers=one_pagers).errors == [
            f"Title:{_ONE_PAGER} kind=index_one_pager_missing volume=7 page=112"
        ]
        wordless = frozenset({Titles.NEST_EGG_COLLECTOR})
        with patch.object(core, "WORDLESS_ONE_PAGERS", wordless):
            assert _run_index_phase(sys_paths, one_pagers=one_pagers).errors == []

    def test_only_a_located_one_pager_is_listed_as_wordless(self) -> None:
        """Only a located one-pager's page is asked for, so no other needs excusing."""
        assert set(get_located_one_pagers()) >= core.WORDLESS_ONE_PAGERS

    @pytest.mark.parametrize(
        ("volumes", "kind"),
        [
            pytest.param("", "index_volumes_missing", id="no file"),
            pytest.param("nonsense", "index_volumes_unreadable", id="not JSON"),
            pytest.param("[]", "index_volumes_bad", id="an empty list"),
            pytest.param("[0]", "index_volumes_bad", id="no such volume"),
            pytest.param('["7"]', "index_volumes_bad", id="a volume as text"),
            pytest.param("7", "index_volumes_bad", id="not a list"),
        ],
    )
    def test_a_volumes_file_that_cannot_be_used_is_the_one_error(
        self, tmp_path: Path, volumes: str, kind: str
    ) -> None:
        """Without a volume list no story is required, so only the list is reported."""
        docs = [_bubble(ANDES, "041", "0", "EGGS!")]

        phase = _run_index_phase(_index(tmp_path, docs, volumes=volumes))

        assert _kinds(phase) == [f"kind={kind}"]
        assert len(phase.errors) == 1

    def test_sidecars_that_disagree_with_the_bubbles(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", _DUK_DUK, "Donald", person="Duk Duk,Qwak Qwaks")]
        sys_paths = _index(
            tmp_path, docs, terms={"person": ["Duk Duk", "Gyro"]}, speakers={"Donald": 2}
        )
        phase = _run_index_phase(sys_paths)
        assert _kinds(phase) == ["kind=index_entity_terms_differ", "kind=index_speakers_differ"]
        assert "type=person unlisted=['Qwak Qwaks'] extra=['Gyro']" in phase.errors[0]
        assert "speakers=['Donald'] count=1" in phase.errors[1]
        # Whole-index data: a subset of titles cannot judge it.
        assert _run_index_phase(sys_paths, titles_filter=[ANDES]).errors == []

    _SPEECH_DOCS = (
        _bubble(ANDES, "041", "0", _DUK_DUK, "Donald"),
        _bubble(ANDES, "041", "1", "SQUARE EGGS!", "Huey"),
        _bubble(ANDES, "042", "2", "CRASH!", kind="sound_effect"),
    )

    @staticmethod
    def _ledger_entry(
        title: str = ANDES, page: str | None = "1", quote: str = "TWENTY-TWO CENTS IN DUCKBURG!"
    ) -> LedgerEntry:
        title_enum = STR_TITLE_TO_ENUM[title]
        return LedgerEntry(title_enum, page, "Donald", quote, "an egg", SumKind.CONVERT, 0.22)

    def _egg_entry(self) -> LedgerEntry:
        return self._ledger_entry(quote="SQUARE EGGS!")

    @pytest.mark.parametrize("page", ["1", None])
    def test_a_ledger_quote_is_read_through_markup_and_lettering_breaks(
        self, tmp_path: Path, page: str | None
    ) -> None:
        """The quote is a part of the bubble, and a one-pager's entry gives no page."""
        text = "GEE! [b]TWENTY-\nTWO[/b] CENTS\nIN DUCK\u00ad\nBURG! WOW!"
        docs = [_bubble(ANDES, "041", "0", text, "Donald")]
        assert (
            _run_index_phase(_index(tmp_path, docs), ledger=[self._ledger_entry(page=page)]).errors
            == []
        )

    def test_a_ledger_quote_its_page_does_not_say(self, tmp_path: Path) -> None:
        """A corrected word, and a quote on another page, which is named."""
        docs = [
            _bubble(ANDES, "041", "0", "TWENTY-THREE CENTS IN DUCKBURG!", "Donald"),
            _bubble(ANDES, "042", "0", "SQUARE EGGS!", "Donald") | {"comic_page": "2"},
        ]
        entries = [self._ledger_entry(), self._ledger_entry(quote="SQUARE EGGS!")]
        assert _run_index_phase(_index(tmp_path, docs), ledger=entries).errors == [
            (
                f"Title:{ANDES} kind=ledger_quote_not_on_page page=1 other_pages=[]"
                ' quote="TWENTY-TWO CENTS IN DUCKBURG!"'
            ),
            (
                f"Title:{ANDES} kind=ledger_quote_not_on_page page=1 other_pages=['2']"
                ' quote="SQUARE EGGS!"'
            ),
        ]

    def test_a_ledger_quote_said_by_somebody_else(self, tmp_path: Path) -> None:
        """One bubble by the right speaker is enough, though another says the same words."""
        quote = "TWENTY-TWO CENTS IN DUCKBURG!"
        docs = [_bubble(ANDES, "041", "0", quote, "Scrooge")]
        assert _run_index_phase(
            _index(tmp_path / "one", docs), ledger=[self._ledger_entry()]
        ).errors == [
            (
                f"Title:{ANDES} kind=ledger_speaker_differs page=1"
                f' ledger="Donald" index=[\'Scrooge\'] quote="{quote}"'
            )
        ]
        docs.append(_bubble(ANDES, "041", "1", quote, "Donald"))
        assert (
            _run_index_phase(_index(tmp_path / "two", docs), ledger=[self._ledger_entry()]).errors
            == []
        )

    def test_a_ledger_story_with_no_bubble_or_not_asked_for_is_not_judged(
        self, tmp_path: Path
    ) -> None:
        docs = [_bubble(ANDES, "041", "0", "SQUARE EGGS!", "Donald")]
        unindexed = [self._ledger_entry(title=_OTHER)]
        sys_paths = _index(tmp_path, docs)
        assert _run_index_phase(sys_paths, ledger=unindexed).errors == []
        unasked = [self._ledger_entry(quote="ROUND EGGS!")]
        filtered = _run_index_phase(sys_paths, titles_filter=[_OTHER], ledger=unasked)
        assert filtered.errors == []
        assert len(_run_index_phase(sys_paths, ledger=unasked).errors) == 1

    def test_a_one_pagers_quote_is_found_on_its_page_in_a_story(self, tmp_path: Path) -> None:
        """The index has it as a page of the story, so its own title has no bubble there."""
        docs = [
            _bubble(ANDES, "041", "0", "SQUARE EGGS!", "Donald"),
            _bubble(ANDES, "042", "0", "HALF A CUP!", "Scrooge") | {"comic_page": "2"},
        ]
        sys_paths = _index(tmp_path, docs)
        one_pagers = [(_OTHER, 7, "042")]

        def errors(*entries: LedgerEntry) -> list[str]:
            return _run_index_phase(sys_paths, one_pagers=one_pagers, ledger=entries).errors

        of_the_one_pager = self._ledger_entry(title=_OTHER, page=None, quote="HALF A CUP!")
        assert errors(replace(of_the_one_pager, speaker="Scrooge"), self._egg_entry()) == []
        assert errors(of_the_one_pager) == [
            (
                f"Title:{_OTHER} kind=ledger_speaker_differs page=None"
                ' ledger="Donald" index=[\'Scrooge\'] quote="HALF A CUP!"'
            )
        ]

    def test_a_one_pagers_quote_given_to_the_story_is_an_error_that_names_the_one_pager(
        self, tmp_path: Path
    ) -> None:
        docs = [
            _bubble(ANDES, "041", "0", "SQUARE EGGS!", "Donald"),
            _bubble(ANDES, "042", "0", "HALF A CUP!", "Donald") | {"comic_page": "2"},
        ]
        entries = [self._egg_entry(), self._ledger_entry(page="2", quote="HALF A CUP!")]
        phase = _run_index_phase(
            _index(tmp_path, docs), one_pagers=[(_OTHER, 7, "042")], ledger=entries
        )
        assert phase.errors == [
            (
                f"Title:{ANDES} kind=ledger_quote_not_on_page page=2 other_pages=[]"
                f" one_pagers=['{_OTHER}'] quote=\"HALF A CUP!\""
            )
        ]

    def test_every_balloon_of_a_quotable_entry_is_checked_on_its_own_page(
        self, tmp_path: Path
    ) -> None:
        """A balloon over the page gives its page, and one that does not has the entry's."""
        docs = [
            _bubble(ANDES, "041", "0", "SQUARE EGGS!", "Donald"),
            _bubble(ANDES, "042", "0", "OH, BOY!", "Huey", kind="thought") | {"comic_page": "2"},
        ]
        sys_paths = _index(tmp_path, docs)

        def errors(*balloons: QuoteBalloon) -> list[str]:
            entry = QuoteEntry(STR_TITLE_TO_ENUM[ANDES], "1", "in the Andes", balloons)
            return _run_index_phase(sys_paths, quotes=[entry]).errors

        eggs = QuoteBalloon("Donald", "SQUARE EGGS!")
        oh_boy = QuoteBalloon("Huey", "OH, BOY!", THOUGHT, page="2")
        assert errors(eggs, oh_boy) == []
        assert errors(replace(eggs, speaker="Dewey"), replace(oh_boy, page=None)) == [
            (
                f"Title:{ANDES} kind=quotes_speaker_differs page=1"
                ' quotes="Dewey" index=[\'Donald\'] quote="SQUARE EGGS!"'
            ),
            (
                f"Title:{ANDES} kind=quotes_quote_not_on_page page=1 other_pages=['2']"
                ' quote="OH, BOY!"'
            ),
        ]
        assert errors(replace(oh_boy, type=DIALOGUE)) == [
            (
                f"Title:{ANDES} kind=quotes_type_differs page=2"
                ' quotes="dialogue" index=[\'thought\'] quote="OH, BOY!"'
            )
        ]

    def test_a_quotes_type_is_not_judged_by_an_index_that_has_none(self, tmp_path: Path) -> None:
        """The speech charts' check says the index is too old: not every quote as well."""
        docs = [_bubble(ANDES, "041", "0", "SQUARE EGGS!", "Donald", kind="")]
        balloon = QuoteBalloon("Donald", "SQUARE EGGS!", THOUGHT)
        entry = QuoteEntry(STR_TITLE_TO_ENUM[ANDES], "1", "in the Andes", (balloon,))
        assert _run_index_phase(_index(tmp_path, docs), quotes=[entry]).errors == []

    def test_speech_charts_drawn_from_this_index_are_current(self, tmp_path: Path) -> None:
        docs = list(self._SPEECH_DOCS)
        sys_paths = _index(tmp_path, docs)
        _with_speech_charts(sys_paths, docs)

        assert _run_index_phase(sys_paths).errors == []

    def test_speech_charts_drawn_from_another_index_are_stale(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # One story is no whole year, and the by-year charts would have none.
        monkeypatch.setattr(speech_statistics, "MAX_SHARE_OF_PAGES_MISSING", 1.0)
        docs = list(self._SPEECH_DOCS)
        sys_paths = _index(tmp_path, docs)
        # Drawn before Huey's balloon was indexed: the nephews had no words.
        _with_speech_charts(sys_paths, [docs[0], docs[2]])

        phase = _run_index_phase(sys_paths)

        assert set(_kinds(phase)) == {"kind=stale_speech_chart"}
        stale = [msg.split("file=")[1].split(":")[0] for msg in phase.errors]
        assert {"talk_by_year.png", "words_by_speaker.png"} <= set(stale)
        # A chart the balloon changes nothing of is not called stale: no story here
        # is long enough to be ranked, with the balloon or without.
        assert "talkiest_stories.png" not in stale
        assert all("rerun scripts/generate_stats_images.py" in msg for msg in phase.errors)

    def test_a_sidecar_from_before_the_speech_charts_is_stale(self, tmp_path: Path) -> None:
        docs = list(self._SPEECH_DOCS)
        sys_paths = _index(tmp_path, docs)
        sidecar = _with_speech_charts(sys_paths, docs)
        sidecar.write_text(dump_series(all_series()), encoding="utf-8")

        assert len(_kinds(_run_index_phase(sys_paths))) == len(SPEECH_CHART_FILES)

    def test_an_index_built_before_the_types_cannot_be_counted(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", "SQUARE EGGS!", "Donald", kind="")]
        sys_paths = _index(tmp_path, docs)
        _with_speech_charts(sys_paths, list(self._SPEECH_DOCS))

        phase = _run_index_phase(sys_paths)

        assert _kinds(phase) == ["kind=speech_charts_unchecked"]
        assert "have no known type" in phase.errors[0]
        assert "Rebuild the index." in phase.errors[0]

    def test_speech_under_a_title_that_is_no_story_cannot_be_counted(self, tmp_path: Path) -> None:
        docs = [_bubble(ANDES, "041", "0", "EGGS!"), _bubble("Not a Story", "001", "0", "HI!")]
        sys_paths = _index(tmp_path, docs)
        _with_speech_charts(sys_paths, docs[:1])

        phase = _run_index_phase(sys_paths)

        assert _kinds(phase) == ["kind=index_title_not_a_story", "kind=speech_charts_unchecked"]
        assert 'speech under "Not a Story", which is not a story' in phase.errors[1]

    def test_with_no_sidecar_the_speech_charts_are_left_to_the_statistics_check(
        self, tmp_path: Path
    ) -> None:
        # Phase 2 says the sidecar is missing; an untyped index is then not said twice.
        docs = [_bubble(ANDES, "041", "0", "SQUARE EGGS!", "Donald", kind="")]

        assert _run_index_phase(_index(tmp_path, docs)).errors == []

    def test_a_title_filter_leaves_the_speech_charts_alone(self, tmp_path: Path) -> None:
        # Whole-index data: a subset of titles cannot judge it.
        docs = list(self._SPEECH_DOCS)
        sys_paths = _index(tmp_path, docs)
        _with_speech_charts(sys_paths, docs[:1])

        assert _run_index_phase(sys_paths, titles_filter=[ANDES]).errors == []

    _NOISES = (
        _bubble(ANDES, "041", "0", "CRASH! TINKLE!", kind="sound_effect"),
        _bubble(ANDES, "042", "1", "CRAAAASH!", kind="sound_effect"),
        # Said and not lettered: no sound effect.
        _bubble(ANDES, "041", "2", "CRASH?", "Donald"),
    )

    def _noises(self, tmp_path: Path, *tiles: SoundEffectTile) -> MagicMock:
        sys_paths = _index(tmp_path, list(self._NOISES))
        _write_wall(sys_paths.get_sound_effects_file(), tiles)
        return sys_paths

    def test_a_wall_made_from_this_index_is_current(self, tmp_path: Path) -> None:
        tiles = [_tile(also=("TINKLE",)), _tile("CRAASH", fanta_page="042", page=None)]

        assert _run_index_phase(self._noises(tmp_path, *tiles)).errors == []

    @pytest.mark.parametrize(
        "changes",
        [
            {"fanta_page": "042"},
            {"volume": 8},
            {"page": "2"},
            {"title": STR_TITLE_TO_ENUM[_OTHER]},
            {"also": ("BOOM",)},
        ],
        ids=lambda changes: next(iter(changes)),
    )
    def test_a_word_that_is_not_where_its_tile_is_from(
        self, tmp_path: Path, changes: dict[str, Any]
    ) -> None:
        phase = _run_index_phase(self._noises(tmp_path, _tile(), _tile(**changes)))

        assert _kinds(phase) == ["kind=sound_effect_not_on_page"]
        assert "tiles=1 first=CRASH" in phase.errors[0]
        assert "rerun scripts/generate_sound_effect_tiles.py" in phase.errors[0]

    def test_a_word_lettered_more_often_since_the_wall_was_made(self, tmp_path: Path) -> None:
        phase = _run_index_phase(self._noises(tmp_path, _tile(count=3), _tile("TINKLE")))

        assert _kinds(phase) == ["kind=stale_sound_effect_counts"]
        assert "words=1 first=CRASH wall=3 index=1" in phase.errors[0]

    def test_a_title_filter_leaves_the_wall_alone(self, tmp_path: Path) -> None:
        sys_paths = self._noises(tmp_path, _tile(count=3, volume=8))

        assert _run_index_phase(sys_paths, titles_filter=[ANDES]).errors == []

    def test_a_title_filter_judges_only_its_titles_bubbles(self, tmp_path: Path) -> None:
        docs = [
            _bubble(ANDES, "041", "0", "EGGS!"),
            _bubble(_OTHER, "090", "0", "VOODOO!", person="Pulpbugle"),
        ]
        phase = _run_index_phase(_index(tmp_path, docs), titles_filter=[ANDES])
        assert phase.errors == []
        assert phase.items_checked == 1

    def test_without_a_usable_index_nothing_is_checked(self, tmp_path: Path) -> None:
        sys_paths = MagicMock()
        sys_paths.get_barks_reader_indexes_dir.return_value = tmp_path
        phase = _run_index_phase(sys_paths)
        assert len(phase.errors) == 1
        assert phase.errors[0].startswith(f'unchecked: no usable search index in "{tmp_path}"')
        assert phase.items_checked == 0


class TestGetIndexOnePagers:
    def test_the_located_one_pagers_with_their_pages_as_the_index_stores_them(self) -> None:
        one_pagers = core.get_index_one_pagers()
        assert [title for title, _volume, _page in one_pagers] == [
            ENUM_TO_STR_TITLE[title] for title in get_located_one_pagers()
        ]
        assert (_ONE_PAGER, 28, "112") in one_pagers
        assert ("If the Hat Fits", 5, "123") in one_pagers


class TestGetIndexStoryTitles:
    def test_the_splash_stories_with_their_volumes(self) -> None:
        stories = core.get_index_story_titles()
        assert [title for title, _volume in stories] == core.get_splash_story_titles()
        assert all(isinstance(volume, int) for _title, volume in stories)
        assert dict(stories)[ANDES] == _ANDES_VOLUME


class TestStatisticsDir:
    """Phase 2's Statistics check: every image present, every corpus chart current."""

    _CLOUDS = ("cloud_donald.png", "cloud_sound_effects.png", "cloud_1951-55.png")

    @classmethod
    def _complete(cls, path: Path) -> Path:
        for filename in [
            *CHART_FILES.values(),
            *PAGE_CHART_FILES.values(),
            *SPEECH_CHART_FILES.values(),
            *PAGE_SPEECH_CHART_FILES.values(),
            *CIRCULATION_CHART_FILES.values(),
            *PAGE_CIRCULATION_CHART_FILES.values(),
        ]:
            (path / filename).write_bytes(b"png")
        for cloud in cls._CLOUDS:
            (path / cloud).write_bytes(b"png")
            (path / cloud.replace(".png", "-page.png")).write_bytes(b"png")
        cls._write_sidecar(path, cls._every_series())
        return path

    @staticmethod
    def _every_series() -> list[Series]:
        """Return the series this phase checks: the corpus charts' and the circulation charts'."""
        return [*all_series(), *circulation_series()]

    @staticmethod
    def _write_sidecar(path: Path, series: list[Series]) -> None:
        (path / CHART_DATA_FILE).write_text(dump_series(series), encoding="utf-8")

    @staticmethod
    def _run(path: Path) -> core.PhaseResult:
        phase = core.PhaseResult(name="test")
        core._check_statistics_dir(phase, path)  # noqa: SLF001
        return phase

    def test_a_complete_current_folder_passes(self, tmp_path: Path) -> None:
        phase = self._run(self._complete(tmp_path))
        assert phase.errors == []
        assert phase.items_checked > len(CHART_FILES)

    def test_a_missing_chart_is_named(self, tmp_path: Path) -> None:
        self._complete(tmp_path)
        (tmp_path / "pages_per_year.png").unlink()
        phase = self._run(tmp_path)
        assert [e for e in phase.errors if "missing" in e and "pages_per_year.png" in e]

    def test_a_missing_page_shaped_chart_is_named(self, tmp_path: Path) -> None:
        self._complete(tmp_path)
        (tmp_path / "pages_per_year-page.png").unlink()
        phase = self._run(tmp_path)
        assert len(phase.errors) == 1
        assert "missing" in phase.errors[0]
        assert "pages_per_year-page.png" in phase.errors[0]

    @pytest.mark.parametrize("filename", ["talk_by_year.png", "talkiest_stories-page.png"])
    def test_a_missing_speech_chart_is_named(self, tmp_path: Path, filename: str) -> None:
        self._complete(tmp_path)
        (tmp_path / filename).unlink()
        phase = self._run(tmp_path)
        assert phase.errors == [f"statistics_dir: missing {tmp_path / filename}"]

    def test_no_word_cloud_is_an_error(self, tmp_path: Path) -> None:
        self._complete(tmp_path)
        for cloud in tmp_path.glob("cloud_*.png"):
            cloud.unlink()
        phase = self._run(tmp_path)
        assert len(phase.errors) == 1
        assert "no cloud_*.png" in phase.errors[0]

    def test_not_every_cloud_there_can_be_is_asked_for(self, tmp_path: Path) -> None:
        # An era the index has no story of has no cloud: one cloud is a folder of clouds.
        self._complete(tmp_path)
        for cloud in self._CLOUDS[1:]:
            (tmp_path / cloud).unlink()
            (tmp_path / cloud.replace(".png", "-page.png")).unlink()
        assert self._run(tmp_path).errors == []

    def test_a_cloud_drawn_wide_alone_is_missing_its_page_shaped_drawing(
        self, tmp_path: Path
    ) -> None:
        self._complete(tmp_path)
        (tmp_path / "cloud_donald-page.png").unlink()
        phase = self._run(tmp_path)
        assert phase.errors == [f"statistics_dir: missing {tmp_path / 'cloud_donald-page.png'}"]

    def test_a_page_shaped_cloud_alone_is_the_drawing_of_no_cloud(self, tmp_path: Path) -> None:
        self._complete(tmp_path)
        (tmp_path / "cloud_donald.png").unlink()
        phase = self._run(tmp_path)
        assert len(phase.errors) == 1
        assert (
            "cloud_donald-page.png is the page-shaped drawing of no word cloud" in (phase.errors[0])
        )

    def test_a_cloud_the_screen_has_no_row_for_is_named(self, tmp_path: Path) -> None:
        # The screen lists the clouds by name: one of another name is never shown.
        self._complete(tmp_path)
        (tmp_path / "cloud_1943-46.png").write_bytes(b"png")
        (tmp_path / "cloud_1943-46-page.png").write_bytes(b"png")
        phase = self._run(tmp_path)
        assert len(phase.errors) == 1
        assert (
            "cloud_1943-46.png is a word cloud the Statistics screen does not list"
            in (phase.errors[0])
        )

    def test_a_missing_sidecar_says_to_run_the_generator(self, tmp_path: Path) -> None:
        self._complete(tmp_path)
        (tmp_path / CHART_DATA_FILE).unlink()
        phase = self._run(tmp_path)
        assert len(phase.errors) == 1
        assert "generate_stats_images" in phase.errors[0]

    def test_a_chart_drawn_from_old_numbers_is_stale(self, tmp_path: Path) -> None:
        self._complete(tmp_path)
        stale = [
            Series(s.name, s.labels, (*s.values[:-1], s.values[-1] + 1))
            if s.name == "stories_per_year"
            else s
            for s in self._every_series()
        ]
        self._write_sidecar(tmp_path, stale)
        phase = self._run(tmp_path)
        assert len(phase.errors) == 1
        assert "stories_per_year.png is stale" in phase.errors[0]

    def test_a_sidecar_missing_a_chart_is_stale(self, tmp_path: Path) -> None:
        self._complete(tmp_path)
        fewer = [s for s in self._every_series() if s.name != "top_locations"]
        self._write_sidecar(tmp_path, fewer)
        phase = self._run(tmp_path)
        assert [e for e in phase.errors if "top_locations.png is stale" in e]

    def test_a_missing_circulation_chart_is_named(self, tmp_path: Path) -> None:
        self._complete(tmp_path)
        (tmp_path / "copies_an_issue-page.png").unlink()
        phase = self._run(tmp_path)
        assert len(phase.errors) == 1
        assert "missing" in phase.errors[0]
        assert "copies_an_issue-page.png" in phase.errors[0]

    def test_a_circulation_chart_drawn_before_a_figure_changed_is_stale(
        self, tmp_path: Path
    ) -> None:
        # The table of figures is edited by hand: a chart drawn from the old ones says so.
        self._complete(tmp_path)
        drawn = [
            Series(s.name, s.labels, (*s.values[:-1], s.values[-1] + 1), s.parts)
            if s.name == "copies_an_issue"
            else s
            for s in self._every_series()
        ]
        self._write_sidecar(tmp_path, drawn)
        phase = self._run(tmp_path)
        assert len(phase.errors) == 1
        assert "copies_an_issue.png is stale" in phase.errors[0]

    def test_a_sidecar_from_before_the_circulation_charts_is_stale(self, tmp_path: Path) -> None:
        self._complete(tmp_path)
        self._write_sidecar(tmp_path, all_series())
        phase = self._run(tmp_path)
        assert sorted(error.split(":")[1].split()[0] for error in phase.errors) == sorted(
            CIRCULATION_CHART_FILES.values()
        )

    def test_a_missing_folder_is_one_error(self, tmp_path: Path) -> None:
        phase = self._run(tmp_path / "gone")
        assert len(phase.errors) == 1


class TestScanOverrideArchives:
    def test_each_stray_override_entry_is_an_error(self, tmp_path: Path) -> None:
        override_root = tmp_path / "overrides"
        override_root.mkdir()
        good = override_root / "01-x.cbz"
        good.touch()
        (override_root / "__MACOSX").mkdir()
        (override_root / "notes.txt").touch()
        archives_mgr = core.FantagraphicsVolumeArchives(tmp_path / "library", override_root, [1])
        phase = core.PhaseResult(name="test")

        found = core._scan_override_archives(phase, archives_mgr)  # noqa: SLF001

        assert found == {1: good}
        assert phase.errors == [
            f'override directory holds an unexpected entry: "{override_root / "__MACOSX"}"',
            f'override directory holds an unexpected entry: "{override_root / "notes.txt"}"',
        ]

    def test_an_override_archive_without_an_extension_is_an_error(self, tmp_path: Path) -> None:
        override_root = tmp_path / "overrides"
        override_root.mkdir()
        bare = override_root / "18 - Donald Duck - The Lost Peg Leg Mine"
        bare.touch()
        archives_mgr = core.FantagraphicsVolumeArchives(tmp_path / "library", override_root, [18])
        phase = core.PhaseResult(name="test")

        found = core._scan_override_archives(phase, archives_mgr)  # noqa: SLF001

        assert found == {18: bare}  # still used, as the app uses it
        assert phase.errors == [f'override archive has no ".cbz" or ".zip" extension: "{bare}"']


class TestTheWallOfCharacters:
    """The wall is held to the index and to the tags: here Zippo's, Sharky's and Donald's."""

    _HAT = STR_TITLE_TO_ENUM["If the Hat Fits"]
    _CHARACTERS = (
        core.Character("Donald Duck", frozenset({"Donald"})),
        core.Character("Zippo", frozenset({"Zippo"}), frozenset({ANDES}), 1),
        core.Character("Sharky", frozenset({"Sharky"}), frozenset({ANDES}), 1),
    )

    def _run(
        self, tmp_path: Path, *tiles: CharacterTile, choices: str = "", volumes: str = "[7]"
    ) -> list[str]:
        sys_paths = _index(tmp_path, [_bubble(ANDES, "041", "0", "HI!", "Donald")], volumes)
        _write_wall(sys_paths.get_characters_file(), tiles)
        (tmp_path / "boxes.txt").write_text("Zippo = 7/041/1", encoding="utf-8")
        (tmp_path / "choices.txt").write_text(choices, encoding="utf-8")
        with (
            patch.object(core, "wall_characters", return_value=list(self._CHARACTERS)),
            patch.object(core, "BOXES_FILE", tmp_path / "boxes.txt"),
            patch.object(core, "CHOICES_FILE", tmp_path / "choices.txt"),
        ):
            return [error for error in _run_index_phase(sys_paths).errors if "character" in error]

    def _wall(self, **changes: Any) -> list[CharacterTile]:  # noqa: ANN401
        """Return a tile for each, with Zippo's changed."""
        donald = _character("Donald Duck", stories=0)
        return [donald, _character("Zippo", **changes), _character("Sharky")]

    def test_a_wall_made_from_this_index_and_these_tags_is_current(self, tmp_path: Path) -> None:
        assert self._run(tmp_path, *self._wall()) == []

    @pytest.mark.parametrize(
        "changes",
        [{"fanta_page": "042"}, {"volume": 8}, {"page": "2"}, {"page": None}],
        ids=str,
    )
    def test_a_picture_from_a_page_that_is_not_the_story_s(
        self, tmp_path: Path, changes: dict[str, Any]
    ) -> None:
        (error,) = self._run(tmp_path, *self._wall(**changes))
        assert f"Title:{ANDES} kind=character_not_on_page tiles=1" in error
        assert 'first="Zippo"' in error

    def test_a_one_pager_is_held_to_its_own_page(self, tmp_path: Path) -> None:
        volume, page = core.get_one_pager_fanta_vol_and_page(self._HAT)
        donald, *others = self._wall()
        fanta_page = f"{page:03}"
        changes = {"title": self._HAT, "volume": volume, "fanta_page": fanta_page, "page": None}
        assert self._run(tmp_path / "a", replace(donald, **changes), *others) == []

        changes["fanta_page"] = "001"
        (error,) = self._run(tmp_path / "b", replace(donald, **changes), *others)
        assert "kind=character_not_on_page" in error

    def test_a_tag_that_is_no_longer_so(self, tmp_path: Path) -> None:
        gone = _character("Magica De Spell")
        (error,) = self._run(tmp_path, *self._wall(stories=2), gone)
        assert "kind=character_not_tagged_so tiles=2" in error
        assert 'first="Zippo" stories=2' in error

    def test_a_tag_with_no_tile_is_said(self, tmp_path: Path) -> None:
        (error,) = self._run(tmp_path, *self._wall()[:2])
        assert error.startswith('kind=character_without_a_tile characters=1 first="Sharky"')

    def test_one_that_is_dropped_is_not(self, tmp_path: Path) -> None:
        assert self._run(tmp_path, *self._wall()[:2], choices="Sharky = drop") == []

    def test_nor_is_one_whose_story_is_in_a_volume_the_index_has_not_got(
        self, tmp_path: Path
    ) -> None:
        errors = self._run(tmp_path, self._wall()[0], volumes="[8]")
        assert not any("without_a_tile" in error for error in errors)

    def test_nor_is_one_whose_story_is_in_no_volume_yet(self, tmp_path: Path) -> None:
        unpublished = core.ENUM_TO_STR_TITLE[core.Titles.MCDUCK_OF_ARABIA]
        assert core.Titles.MCDUCK_OF_ARABIA not in core.ALL_FANTA_COMIC_BOOK_INFO
        hassan = core.Character("Hassan", frozenset({"Hassan"}), frozenset({unpublished}), 1)
        with patch.object(type(self), "_CHARACTERS", (*self._CHARACTERS, hassan)):
            assert self._run(tmp_path, *self._wall()) == []


class TestTheWallOfSplashes:
    """Each tile is held to its page's splash panel: here the second of two."""

    _TILE = SplashTile(core.Titles.FORBIDIUM_MONEY_BIN_THE, "6", 22, "056", 2, "tiles/001.jpg", 1.2)

    def _run(self, tmp_path: Path, *tiles: SplashTile, has_segments: bool = True) -> list[str]:
        file = tmp_path / "On the Wall.zip"
        if tiles:
            _write_wall(file, tiles)
        if has_segments:
            segments_file = get_segments_file(tmp_path, self._TILE)
            segments_file.parent.mkdir()
            segments = {
                "overall_bounds": [0, 0, 99, 199],
                "panels": [[0, 0, 100, 60], [0, 62, 100, 138]],
            }
            segments_file.write_text(json.dumps(segments), encoding="utf-8")
        phase = core.PhaseResult("System File Paths")
        core._check_splash_panels(phase, file, tmp_path)  # noqa: SLF001
        return phase.errors

    def test_a_tile_of_the_splash_is_current(self, tmp_path: Path) -> None:
        assert self._run(tmp_path, self._TILE) == []

    def test_a_tile_of_another_panel_is_said(self, tmp_path: Path) -> None:
        (error,) = self._run(tmp_path, self._TILE, replace(self._TILE, panel=1))
        assert error == (
            "splashes_file: panel 1 is not the splash of The Forbidium Money Bin, page 6"
            " (rerun scripts/generate_splash_tiles.py)"
        )

    def test_what_the_wall_s_own_check_has_said_is_not_said_again(self, tmp_path: Path) -> None:
        assert self._run(tmp_path, has_segments=False) == []
        assert self._run(tmp_path, self._TILE, has_segments=False) == []


class TestTheWallOfSigns:
    """The wall is held to the index: here with one sign, on page 041."""

    @staticmethod
    def _run(tmp_path: Path, *tiles: SignTile) -> list[str]:
        docs = [
            _bubble(ANDES, "041", "0", "KEEP\nOUT!", kind="background"),
            _bubble(ANDES, "041", "1", "GO AWAY!", "Donald"),
        ]
        sys_paths = _index(tmp_path, docs)
        _write_wall(sys_paths.get_signs_file(), tiles)
        return [error for error in _run_index_phase(sys_paths).errors if "sign_" in error]

    def test_a_wall_whose_signs_are_on_their_pages_is_current(self, tmp_path: Path) -> None:
        assert self._run(tmp_path, _sign(), _sign(panel=2)) == []

    @pytest.mark.parametrize(
        "changes",
        [
            {"name": "KEEP IN!"},
            {"name": "GO AWAY!"},
            {"fanta_page": "042"},
            {"volume": 8},
            {"page": "2"},
            {"page": None},
        ],
        ids=str,
    )
    def test_a_sign_that_is_not_on_its_page(self, tmp_path: Path, changes: dict[str, Any]) -> None:
        gone = _sign(**changes)
        (error,) = self._run(tmp_path, _sign(), gone)
        assert f"Title:{ANDES} kind=sign_not_on_page tiles=1" in error
        assert f'first="{gone.name}"' in error
