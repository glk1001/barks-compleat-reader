"""The panels and the speech in the data export, from small folders made up for the test.

The real ones are outside the repo, on few machines, so no test reads them.
"""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING, Any

import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.comic_book_info import (
    ONE_PAGER_COLLECTION_VOLUME,
    get_one_pager_collection_slot,
)
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.data_export import cli, panel_tables
from barks_fantagraphics.data_export.errors import ExportError
from barks_fantagraphics.data_export.schema import Release
from barks_fantagraphics.data_export.sqlite_file import write_sqlite
from barks_fantagraphics.data_export.tables import get_tables

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.data_export.schema import Table

# A page of "Donald's Posy Patch", and the page of the one-pager "Fashion in Flight".
VOLUME = 5
STORY_IMAGE = "030"
ONE_PAGER_IMAGE = "026"

BOXES = [[100, 200, 500, 400], [700, 200, 201, 401]]
BARKS_WORDS = "WHO PUT THE PEPPER IN THE POSIES?"

FILE_TABLES = ("panels", "panel_tags", "panel_scores", "speech")


def _group(panel: int, y: int, text: str, **others: object) -> dict[str, Any]:
    return {
        "panel_num": panel,
        "text_box": [[100, y], [300, y], [300, y + 50], [100, y + 50]],
        "ai_text": text,
        "type": "dialogue",
        "speaker": "Donald",
        "speaker_confidence": "high",
        "identified_by": ["sole-figure", "balloon-tail"],
        "speaker_reviewed": True,
        **others,
    }


class Books:
    """Stands in for the folders under ~/Books/Carl Barks."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.groups = {
            "7": _group(1, 500, f"[b]{BARKS_WORDS[:7]}[/b]{BARKS_WORDS[7:]}"),
            "3": _group(1, 200, "MY POOR POS\u00ad\nIES! &bl;SOB&br;", type_reviewed=True),
            "9": _group(
                2, 300, "BANG!", type="sound_effect", speaker="unknown", identified_by=None
            ),
        }
        self.tags: list[dict[str, Any]] = [
            {
                "index": 1,
                "box": BOXES[0],
                "tags": {
                    "silhouette": {
                        "label": "no",
                        "source": "claude",
                        "jev_score": 0.7,
                        "jev_model": "jev-1",
                    },
                    "things": {
                        "jev_model": "jev-2",
                        "jev": {"car": 0.05, "gun": 0.1},
                        "labels": {"car": "yes"},
                    },
                },
            },
            {"index": 2, "box": BOXES[1], "tags": {}},
        ]
        self.write()

    def get_volume_dir(self, what: str, volume: int) -> Path:
        return self.folder / what / ComicsDatabase.get_fantagraphics_volume_title(volume)

    def write_file(self, what: str, volume: int, name: str, content: object) -> None:
        file = self.get_volume_dir(what, volume) / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(content), encoding="utf-8")

    def write_panels(self, volume: int, image: str, **others: object) -> None:
        content = {
            "size": [1000, 2000],
            "panels": BOXES,
            "overall_bounds": [100, 200, 900, 600],
            **others,
        }
        self.write_file("panels", volume, f"{image}.json", content)

    def write(self) -> None:
        # The second panel is a triangle, half of its box.
        x, y, width, height = BOXES[1]
        triangle = [[x, y], [x + width - 1, y], [x, y + height - 1]]
        x, y, width, height = BOXES[0]
        square = [
            [x, y],
            [x + width - 1, y],
            [x + width - 1, y + height - 1],
            [x, y + height - 1],
        ]
        self.write_panels(VOLUME, STORY_IMAGE, outlines=[square, triangle])
        self.write_file("tags", VOLUME, f"{STORY_IMAGE}.json", {"panels": self.tags})
        self.write_speech(STORY_IMAGE)

    def write_speech(self, image: str) -> None:
        name = f"{image}-easyocr-gemini-prelim-groups.json"
        self.write_file("speech", VOLUME, name, {"groups": self.groups})


@pytest.fixture
def books(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Books:
    books = Books(tmp_path / "books")
    monkeypatch.setattr(
        ComicsDatabase,
        "get_fantagraphics_panel_segments_volume_dir",
        lambda _self, volume: books.get_volume_dir("panels", volume),
    )
    monkeypatch.setattr(
        ComicsDatabase,
        "get_fantagraphics_restored_ocr_prelim_volume_dir",
        lambda _self, volume: books.get_volume_dir("speech", volume),
    )
    monkeypatch.setattr(panel_tables, "PANEL_TAGS_DIR", books.folder / "tags")
    return books


def _write(folder: Path) -> Path:
    """Write the tables from the folders, and those they refer to, and return the file."""
    file = folder / "speech.sqlite"
    names = {"issues", "titles", "volumes", "pages", *FILE_TABLES}
    tables = get_tables(Release.PRIVATE, with_speech=True)
    write_sqlite([table for table in tables if table.name in names], file)
    return file


def _read(file: Path, table: str) -> list[dict[str, str | int | float | None]]:
    with closing(sqlite3.connect(file)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute(f"SELECT * FROM {table}")]  # noqa: S608


@pytest.fixture
def file(books: Books, tmp_path: Path) -> Path:
    assert books.folder.is_dir()
    return _write(tmp_path)


class TestSpeech:
    def test_it_is_in_the_order_it_is_read(self, file: Path) -> None:
        rows = _read(file, "speech")
        assert [(row["panel"], row["balloon_number"], row["group_id"]) for row in rows] == [
            (1, 1, "3"),
            (1, 2, "7"),
            (2, 1, "9"),
        ]

    def test_the_words_are_plain_and_the_marked_ones_are_html(self, file: Path) -> None:
        first, second, _ = _read(file, "speech")
        assert first["text"] == "MY POOR POSIES! [SOB]"
        assert second["text"] == BARKS_WORDS
        assert second["marked_text"] == "<b>WHO PUT</b> THE PEPPER IN THE POSIES?"

    def test_who_says_it_and_how_we_know(self, file: Path) -> None:
        first, _, last = _read(file, "speech")
        names = ("type", "speaker", "identified_by", "speaker_reviewed", "type_reviewed")
        assert [first[name] for name in names] == [
            "dialogue",
            "Donald",
            "balloon-tail, sole-figure",
            1,
            1,
        ]
        assert [last[name] for name in names] == ["sound effect", None, None, 1, 0]

    def test_a_group_in_no_panel_stops_the_export(self, books: Books, tmp_path: Path) -> None:
        books.groups["9"]["panel_num"] = -1
        books.write()
        with pytest.raises(ExportError, match=re.escape("Group 9 is in no panel")):
            _write(tmp_path)

    def test_a_group_in_a_panel_the_page_has_not_stops_the_export(
        self, books: Books, tmp_path: Path
    ) -> None:
        books.groups["9"]["panel_num"] = 3
        books.write()
        with pytest.raises(ExportError, match=re.escape("FOREIGN KEY")):
            _write(tmp_path)


class TestPanels:
    def test_the_box_is_in_pixels_and_in_fractions(self, file: Path) -> None:
        first, second = _read(file, "panels")
        assert first == {
            "volume": VOLUME,
            "image": STORY_IMAGE,
            "panel": 1,
            "x": 100,
            "y": 200,
            "width": 500,
            "height": 400,
            "x_fraction": 0.1,
            "y_fraction": 0.1,
            "width_fraction": 0.5,
            "height_fraction": 0.2,
            "share_of_box": 1.0,
        }
        assert second["share_of_box"] == 0.5  # noqa: PLR2004

    def test_a_page_with_no_outlines_is_all_boxes(self, books: Books, tmp_path: Path) -> None:
        books.write_panels(VOLUME, STORY_IMAGE)
        assert {row["share_of_box"] for row in _read(_write(tmp_path), "panels")} == {1.0}

    @pytest.mark.parametrize("has_its_own", [False, True])
    def test_a_one_pager_in_the_collection_is_under_its_own_page(
        self, books: Books, tmp_path: Path, *, has_its_own: bool
    ) -> None:
        slot = get_one_pager_collection_slot(Titles.FASHION_IN_FLIGHT)
        books.write_panels(ONE_PAGER_COLLECTION_VOLUME, str(slot), panels=BOXES[:1])
        if has_its_own:
            books.write_panels(VOLUME, ONE_PAGER_IMAGE)
        images = [row["image"] for row in _read(_write(tmp_path), "panels")]
        assert images.count(ONE_PAGER_IMAGE) == (2 if has_its_own else 1)
        assert len(images) == images.count(ONE_PAGER_IMAGE) + len(BOXES)


class TestPanelTags:
    def test_what_was_settled_says_by_whom(self, file: Path) -> None:
        assert [
            (row["panel"], row["tag"], row["label"], row["labelled_by"])
            for row in _read(file, "panel_tags")
        ] == [(1, "car", "yes", "a person"), (1, "silhouette", "no", "a model")]

    def test_a_guess_is_only_in_the_scores(self, file: Path) -> None:
        # The car's is too low to keep.
        assert [
            (row["panel"], row["tag"], row["score"], row["model"])
            for row in _read(file, "panel_scores")
        ] == [(1, "gun", 0.1, "jev-2"), (1, "silhouette", 0.7, "jev-1")]

    def test_a_panel_that_has_moved_since_stops_the_export(
        self, books: Books, tmp_path: Path
    ) -> None:
        books.tags[1]["box"] = [700, 200, 201, 300]
        books.write()
        with pytest.raises(ExportError, match=re.escape("Panel 2 is not where it was")):
            _write(tmp_path)


class TestTheFiles:
    def test_a_page_of_no_title_stops_the_export(self, books: Books, tmp_path: Path) -> None:
        books.write_speech("999")
        with pytest.raises(ExportError, match=re.escape("No title has page 999 of volume 5")):
            _write(tmp_path)

    @pytest.mark.parametrize("what", ["panels", "tags", "speech"])
    def test_no_files_at_all_stops_the_export(
        self, books: Books, tmp_path: Path, what: str
    ) -> None:
        (books.folder / what).rename(books.folder / "elsewhere")
        with pytest.raises(ExportError, match=re.escape("There are no files of")):
            _write(tmp_path)

    def test_a_broken_file_is_named(self, books: Books, tmp_path: Path) -> None:
        name = f"{STORY_IMAGE}-easyocr-gemini-prelim-groups.json"
        broken = books.get_volume_dir("speech", VOLUME) / name
        broken.write_text("{", encoding="utf-8")
        with pytest.raises(ExportError, match=re.escape(f'Cannot read "{broken}"')):
            _write(tmp_path)


class TestWhatIsReleased:
    @pytest.fixture
    def output(self, books: Books, tmp_path: Path) -> Path:
        assert books.folder.is_dir()
        folder = tmp_path / "output"
        assert cli.main(["export", "--with-speech", "--output", str(folder)]) == 0
        return folder

    def test_the_words_and_the_scores_are_not(self, output: Path) -> None:
        public = {table.name: table for table in get_tables(Release.PUBLIC, with_speech=True)}
        assert set(FILE_TABLES) - set(public) == {"panel_scores"}
        private = {column.name for column in _get_table("speech").columns} - {
            column.name for column in public["speech"].columns
        }
        assert private == {"text", "marked_text", "group_id"}

        files = [path for path in (output / "public").rglob("*") if path.is_file()]
        contents = b"\n".join(path.read_bytes() for path in files)
        assert b"balloon-tail" in contents
        assert BARKS_WORDS.encode() not in contents
        assert b"PEPPER" not in contents

    def test_a_later_export_without_them_leaves_none_behind(self, output: Path) -> None:
        assert (output / "private" / "csv" / "speech.csv").is_file()
        assert cli.main(["export", "--output", str(output)]) == 0
        assert not [path for name in FILE_TABLES for path in output.rglob(f"{name}.*")]
        with pytest.raises(sqlite3.OperationalError, match="no such table"):
            _read(output / cli.SQLITE_FILES[Release.PRIVATE], "speech")

    def test_every_column_says_what_it_holds(self) -> None:
        for name in FILE_TABLES:
            table = _get_table(name)
            assert table.about
            assert all(column.about for column in table.columns)


def _get_table(name: str) -> Table:
    (table,) = (
        table for table in get_tables(Release.PRIVATE, with_speech=True) if table.name == name
    )
    return table
