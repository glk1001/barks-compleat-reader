"""The data export: each table has all of its source, by keys that are titles.

The tables are read back from a SQLite file written once, so what is tested is what someone
who opens the file gets.
"""

from __future__ import annotations

import csv
import inspect
import json
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from typing import TYPE_CHECKING, Any

import pytest
from barks_fantagraphics import comic_book_info
from barks_fantagraphics.barks_bibliography import BIBLIOGRAPHY, TITLE_TO_BIB_ENTRY
from barks_fantagraphics.barks_covers import BARKS_COVERS
from barks_fantagraphics.barks_extra_info import BARKS_EXTRA_INFO
from barks_fantagraphics.barks_ledger import BARKS_LEDGER
from barks_fantagraphics.barks_payments import BARKS_PAYMENTS
from barks_fantagraphics.barks_quotes import BARKS_QUOTES
from barks_fantagraphics.barks_tags_data import (
    BARKS_HEARD_ONLY,
    BARKS_PLACE_CAPTIONS,
    BARKS_PLACE_PARENTS,
    BARKS_PLACE_POSITIONS,
    BARKS_PLACE_STORY_POSITIONS,
    BARKS_ROLE_NAMES,
    BARKS_TAG_CATEGORIES,
    BARKS_TAG_GROUPS,
    BARKS_TAGGED_PAGES,
    BARKS_TAGGED_TITLES,
)
from barks_fantagraphics.barks_tags_enums import TagGroups, Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.censorship_fixes import read_censorship_fixes
from barks_fantagraphics.comic_book_info import (
    BARKS_TITLE_INFO,
    GUESSED_SUBMITTED_DATES,
    NON_COMIC_TITLES,
    SYNTHETIC_TITLES,
)
from barks_fantagraphics.comic_issues import Issues
from barks_fantagraphics.data_export import cli
from barks_fantagraphics.data_export.errors import ExportError
from barks_fantagraphics.data_export.issue_keys import (
    NEVER_IN_THEIR_ISSUE,
    get_issue_of_each_title,
)
from barks_fantagraphics.data_export.schema import (
    Column,
    Reference,
    Release,
    Rights,
    Row,
    SqlType,
    Table,
)
from barks_fantagraphics.data_export.sqlite_file import write_sqlite
from barks_fantagraphics.data_export.tables import WHOLE_TABLE, get_tables
from barks_fantagraphics.data_export.tag_tables import LEFT_OUT_TAGS
from barks_fantagraphics.data_export.title_tables import NEVER_SUBMITTED
from barks_fantagraphics.data_export.values import (
    get_html_from_kivy_markup,
    get_partial_date,
)
from barks_fantagraphics.fanta_comics_info import ALL_FANTA_COMIC_BOOK_INFO, FANTA_SOURCE_COMICS

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

TABLES = get_tables(Release.PRIVATE)  # Every one, whole.
PUBLIC_TABLES = get_tables(Release.PUBLIC)
PRIVATE_FILE = cli.SQLITE_FILES[Release.PRIVATE]
PUBLIC_FILE = cli.SQLITE_FILES[Release.PUBLIC]

# Anders And & Co 47 and Uncle Scrooge Adventures 21, with the two Pied Pipers of Duckburg.
NUM_ISSUES_NOT_IN_BIBLIOGRAPHY = 2

# The pages Barks drew, the articles' and the covers, as far as they are located. Count the
# `BODY`, `FRONT_MATTER` and `BACK_MATTER` lines of the ini files, and then the one-pagers and
# covers with a location that no ini file has.
NUM_PAGES = 5926

# How many rows each table must have, counted from its source and not from the export.
EXPECTED_COUNTS = {
    "issues": sum(len(series.issues) for series in BIBLIOGRAPHY) + NUM_ISSUES_NOT_IN_BIBLIOGRAPHY,
    "titles": len(Titles) - len(SYNTHETIC_TITLES),
    "covers": len(BARKS_COVERS),
    "bibliography": sum(len(issue.entries) for series in BIBLIOGRAPHY for issue in series.issues),
    "payments": len(BARKS_PAYMENTS),
    "volumes": len(FANTA_SOURCE_COMICS),
    "volume_titles": len(ALL_FANTA_COMIC_BOOK_INFO) - len(SYNTHETIC_TITLES),
    "pages": NUM_PAGES,
    "tags": len(Tags) - len(LEFT_OUT_TAGS),
    "tag_headings": (
        sum(map(len, BARKS_TAG_CATEGORIES.values()))
        + sum(map(len, BARKS_TAG_GROUPS.values()))
        # "My Picks" is in the favourites. The other left out, "splash pages", is in nothing.
        - 1
    ),
    "title_tags": sum(
        len(titles) for tag, titles in BARKS_TAGGED_TITLES.items() if tag not in LEFT_OUT_TAGS
    ),
    "page_tags": sum(
        len(pages) for (tag, _), pages in BARKS_TAGGED_PAGES.items() if tag not in LEFT_OUT_TAGS
    ),
    "places": len(BARKS_PLACE_PARENTS),
    "quotes": sum(map(len, BARKS_QUOTES.values())),
    "quote_balloons": sum(
        len(entry.balloons) for entries in BARKS_QUOTES.values() for entry in entries
    ),
    "ledger": sum(map(len, BARKS_LEDGER.values())),
    "extra_info": len(BARKS_EXTRA_INFO),
    "censorship_fixes": len(read_censorship_fixes()),
    "sources": len(TABLES)
    + sum(column.rights is not None for table in TABLES for column in table.columns),
}

every_table = pytest.mark.parametrize("table", TABLES, ids=lambda table: table.name)


@pytest.fixture(scope="module")
def exported(tmp_path_factory: pytest.TempPathFactory) -> Path:
    file = tmp_path_factory.mktemp("export") / "barks-data.sqlite"
    write_sqlite(TABLES, file)
    return file


@pytest.fixture(scope="module")
def data(exported: Path) -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(exported)) as connection:
        connection.row_factory = sqlite3.Row
        yield connection


def _get_column(data: sqlite3.Connection, query: str) -> list[Any]:
    return [row[0] for row in data.execute(query)]


def _get_row(data: sqlite3.Connection, table: str, title: Titles) -> sqlite3.Row:
    query = f"SELECT * FROM {table} WHERE title = ?"  # noqa: S608
    return data.execute(query, (ENUM_TO_STR_TITLE[title],)).fetchone()


class TestEveryTable:
    def test_each_is_counted(self) -> None:
        assert list(EXPECTED_COUNTS) == [table.name for table in TABLES]

    @every_table
    def test_it_has_all_of_its_source(self, data: sqlite3.Connection, table: Table) -> None:
        assert _get_column(data, f"SELECT count(*) FROM {table.name}") == [  # noqa: S608
            EXPECTED_COUNTS[table.name]
        ]

    @every_table
    def test_every_title_key_is_a_title(self, data: sqlite3.Connection, table: Table) -> None:
        canonical = set(ENUM_TO_STR_TITLE)
        for column in {"title", "illustrates"} & {column.name for column in table.columns}:
            keys = set(_get_column(data, f"SELECT {column} FROM {table.name}"))  # noqa: S608
            assert keys - {None} <= canonical

    @every_table
    def test_an_unknown_is_empty_and_not_a_marker(
        self, data: sqlite3.Connection, table: Table
    ) -> None:
        for row in data.execute(f"SELECT * FROM {table.name}"):  # noqa: S608
            cells = dict(row)
            for name in ("latitude", "longitude"):  # South and west are less than zero.
                cells.pop(name, None)
            assert not {-1, "-1", "", "unknown"} & set(cells.values())

    @every_table
    def test_sqlite_numbers_no_rows(self, data: sqlite3.Connection, table: Table) -> None:
        # Such a number would be the place of a title in the Titles enum.
        with pytest.raises(sqlite3.OperationalError, match="no such column: rowid"):
            data.execute(f"SELECT rowid FROM {table.name}")  # noqa: S608

    @every_table
    def test_the_file_says_what_each_column_holds(
        self, data: sqlite3.Connection, table: Table
    ) -> None:
        (sql,) = _get_column(data, f"SELECT sql FROM sqlite_master WHERE name = '{table.name}'")  # noqa: S608
        for about in (table.about, *(column.about for column in table.columns)):
            assert f"-- {about}\n" in sql

    def test_the_references_hold(self, data: sqlite3.Connection) -> None:
        assert _get_column(data, "PRAGMA foreign_key_check") == []


class TestSources:
    def test_every_table_is_marked(self, data: sqlite3.Connection) -> None:
        query = f"SELECT table_name FROM sources WHERE column_name = '{WHOLE_TABLE}'"  # noqa: S608
        assert set(_get_column(data, query)) == {table.name for table in TABLES}

    def test_what_is_private_says_why_and_what_is_public_does_not(
        self, data: sqlite3.Connection
    ) -> None:
        for row in data.execute("SELECT * FROM sources"):
            assert row["release"] in {"public", "private"}
            assert (row["why"] is not None) == (row["release"] == "private"), dict(row)

    def test_what_is_not_cleared_is_private(self, data: sqlite3.Connection) -> None:
        # Spelled out, so that nothing becomes public by a slip. Move an entry only when it
        # is known that it may be released.
        private = {
            f"{row['table_name']}.{row['column_name']}"
            for row in data.execute("SELECT * FROM sources WHERE release = 'private'")
        }
        assert private == {
            "bibliography.correction_note",
            "bibliography.description",
            "bibliography.heading",
            "bibliography.notes",
            "censorship_fixes.change_from",
            "censorship_fixes.change_to",
            "covers.description",
            "extra_info.*",
            "issues.notes",
            "ledger.*",
            "page_tags.*",
            "pages.printed_page",
            "payments.*",
            "quote_balloons.*",
            "quotes.*",
            "title_tags.*",
        }


@pytest.fixture(scope="module")
def output_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Both files of a whole export, with their JSON and CSV."""
    folder = tmp_path_factory.mktemp("output")
    assert cli.main(["export", "--output", str(folder)]) == 0
    return folder


class TestThePublicFile:
    def test_it_has_only_what_is_marked_public(self) -> None:
        for table in PUBLIC_TABLES:
            rights = [table.rights, *(column.rights for column in table.columns if column.rights)]
            assert {each.release for each in rights} == {Release.PUBLIC}
        private = {table.name for table in TABLES if table.rights.release == Release.PRIVATE}
        assert {table.name for table in PUBLIC_TABLES} == {table.name for table in TABLES} - private

    def test_no_private_text_is_in_any_public_file(
        self, output_dir: Path, data: sqlite3.Connection
    ) -> None:
        """Look for the words themselves, wherever they might have got in."""
        all_titles = "\n".join(ENUM_TO_STR_TITLE)
        texts = [
            text
            for table, column in (
                ("bibliography", "description"),
                ("bibliography", "notes"),
                ("bibliography", "correction_note"),
                ("censorship_fixes", "change_from"),
                ("censorship_fixes", "change_to"),
                ("covers", "description"),
                ("extra_info", "note"),
                ("issues", "notes"),
                ("ledger", "quote"),
                ("quote_balloons", "text"),
                ("quotes", "setting"),
                ("sources", "why"),
                ("title_tags", "caption"),
            )
            for text in _get_column(data, f"SELECT DISTINCT {column} FROM {table}")  # noqa: S608
            # A short one could be anywhere, and a caption can be a part of the story's title.
            if text is not None and len(text) >= 15 and text not in all_titles  # noqa: PLR2004
        ]
        assert len(texts) > 3000  # noqa: PLR2004
        files = [path for path in (output_dir / "public").rglob("*") if path.is_file()]
        assert {path.suffix for path in files} == {".sqlite", ".json", ".csv"}
        contents = b"\n".join(path.read_bytes() for path in files)
        assert [text for text in texts if text.encode() in contents] == []

    def test_its_keys_and_references_hold(self, output_dir: Path) -> None:
        with closing(sqlite3.connect(output_dir / PUBLIC_FILE)) as public:
            assert _get_column(public, "PRAGMA foreign_key_check") == []
            names = _get_column(public, "SELECT name FROM sqlite_master WHERE type = 'table'")
            assert set(names) == {table.name for table in PUBLIC_TABLES}

    def test_its_sources_are_of_its_own_tables(self, output_dir: Path) -> None:
        with closing(sqlite3.connect(output_dir / PUBLIC_FILE)) as public:
            rows = public.execute("SELECT table_name, column_name, release FROM sources").fetchall()
        assert set(rows) == {(table.name, WHOLE_TABLE, "public") for table in PUBLIC_TABLES}


class TestJsonAndCsv:
    @pytest.mark.parametrize("release", list(Release))
    def test_they_say_what_the_sqlite_file_does(self, output_dir: Path, release: Release) -> None:
        file = output_dir / cli.SQLITE_FILES[release]
        tables = get_tables(release)
        for folder in ("json", "csv"):
            names = {path.name for path in (file.parent / folder).iterdir()}
            assert names == {f"{table.name}.{folder}" for table in tables}

        with closing(sqlite3.connect(file)) as connection:
            connection.row_factory = sqlite3.Row
            for table in tables:
                query = f"SELECT * FROM {table.name} ORDER BY {', '.join(table.key)}"  # noqa: S608
                rows = [dict(row) for row in connection.execute(query)]
                json_file = file.parent / "json" / f"{table.name}.json"
                assert json.loads(json_file.read_text(encoding="utf-8")) == rows
                csv_file = file.parent / "csv" / f"{table.name}.csv"
                with csv_file.open(encoding="utf-8", newline="") as stream:
                    assert list(csv.DictReader(stream)) == [
                        {name: "" if cell is None else str(cell) for name, cell in row.items()}
                        for row in rows
                    ]


class TestTitles:
    def test_the_collections_are_left_out(self, data: sqlite3.Connection) -> None:
        for title in SYNTHETIC_TITLES:
            assert _get_row(data, "titles", title) is None

    def test_an_article_has_no_date_issue_or_role(self, data: sqlite3.Connection) -> None:
        for title in NON_COMIC_TITLES:
            row = _get_row(data, "titles", title)
            assert row["kind"] == "article"
            assert (row["submitted"], row["issue"], row["barks_role"]) == (None, None, None)

    def test_a_story_never_submitted_has_no_date(self, data: sqlite3.Connection) -> None:
        for title in NEVER_SUBMITTED:
            assert _get_row(data, "titles", title)["submitted"] is None

    def test_a_rejected_story_has_a_date_and_no_issue(self, data: sqlite3.Connection) -> None:
        for title in NEVER_IN_THEIR_ISSUE:
            assert title not in TITLE_TO_BIB_ENTRY
            row = _get_row(data, "titles", title)
            assert row["issue"] is None
            assert row["submitted"] is not None

    def test_dates_are_as_exact_as_they_are_known(self, data: sqlite3.Connection) -> None:
        dates = _get_column(
            data,
            "SELECT submitted FROM titles UNION ALL SELECT date FROM issues"
            " UNION ALL SELECT submitted FROM bibliography UNION ALL SELECT accepted FROM payments",
        )
        for date in filter(None, dates):
            assert re.fullmatch(r"(19|20)\d\d(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?", date)

    def test_the_guessed_dates_are_those_the_comments_call_guesses(
        self, data: sqlite3.Connection
    ) -> None:
        source = inspect.getsource(comic_book_info)
        commented = re.findall(
            r"^ *#.*\bguess\b.*\n *ComicBookInfo\(Titles\.(\w+)", source, re.MULTILINE
        )
        assert {title.name for title in GUESSED_SUBMITTED_DATES} == set(commented)
        guessed = _get_column(data, "SELECT title FROM titles WHERE submitted_is_guess")
        assert set(guessed) == {ENUM_TO_STR_TITLE[title] for title in GUESSED_SUBMITTED_DATES}

    @pytest.mark.parametrize(
        ("title", "role"),
        [
            (Titles.LOST_IN_THE_ANDES, "all"),
            (Titles.PIED_PIPER_OF_DUCKBURG, "script only"),
            (Titles.COMICS_AND_STORIES_350_COVER, "art only"),
            # Marked only in the cover's own data: the bibliography's three marks lack it.
            (Titles.COMICS_AND_STORIES_405_COVER, "idea and pencil rough"),
        ],
    )
    def test_the_role_is_barks_part_of_it(
        self, data: sqlite3.Connection, title: Titles, role: str
    ) -> None:
        assert _get_row(data, "titles", title)["barks_role"] == role


class TestIssues:
    def test_a_title_is_in_the_issue_our_own_data_gives(self) -> None:
        # But for the covers of comics with no member of Issues, which it calls "EX".
        different = {
            title.name: key
            for title, key in get_issue_of_each_title().items()
            if BARKS_TITLE_INFO[title].get_short_issue_title() != key
        }
        assert different == {
            "MERRY_CHRISTMAS_39_COVER": "Merry Christmas 39",
            "UNCLE_DONALD_AND_HIS_NEPHEWS_FAMILY_FUN_1_COVER": (
                "Uncle Donald and His Nephews Family Fun 1"
            ),
            "GYRO_GEARLOOSE_1_COVER": "Gyro Gearloose 1",
            "DONALD_DUCK_ALBUM_1_COVER": "Donald Duck Album 1",
            "DONALD_DUCK_ALBUM_1_BACK_COVER": "Donald Duck Album 1",
            "DAISY_AND_DONALD_25_COVER": "Daisy and Donald 25",
        }
        assert {BARKS_TITLE_INFO[Titles[name]].issue_name for name in different} == {Issues.EXTRAS}

    def test_the_covers_date_is_the_issues(self, data: sqlite3.Connection) -> None:
        query = "SELECT issue, date FROM issues WHERE issue IN ('FC 1095', 'FC 1184')"
        assert dict(tuple(row) for row in data.execute(query)) == {
            "FC 1095": "1960-03",
            "FC 1184": "1961-05",
        }

    def test_no_issue_takes_barriers_year_for_a_range_over_the_new_year(
        self, data: sqlite3.Connection
    ) -> None:
        # The bibliography module has December 1954 for "Dec.-Feb. 1954".
        ranges = {
            row["issue"]: (row["date"], int(row["date_as_printed"][-4:]))
            for row in data.execute("SELECT * FROM issues")
            if re.match(r"(Nov|Dec)\.-(Jan|Feb)\. \d{4}$", row["date_as_printed"] or "")
        }
        assert ranges["US 4"] == ("1953-12", 1954)
        for date, printed_year in ranges.values():
            assert int(date[:4]) == printed_year - 1


class TestPayments:
    def test_an_unknown_amount_has_no_date_either(self, data: sqlite3.Connection) -> None:
        unknown = sum(info.payment < 0 for info in BARKS_PAYMENTS.values())
        query = "SELECT count(*) FROM payments WHERE amount IS NULL"
        assert unknown > 0
        assert _get_column(data, query) == [unknown]
        assert _get_column(data, f"{query} AND accepted IS NULL") == [unknown]

    def test_the_sum_is_right(self, data: sqlite3.Connection) -> None:
        known = [info.payment for info in BARKS_PAYMENTS.values() if info.payment >= 0]
        assert _get_column(data, "SELECT sum(amount) FROM payments") == [pytest.approx(sum(known))]
        assert _get_column(data, "SELECT min(amount) > 0 FROM payments") == [1]


class TestVolumes:
    def test_the_names_do_not_say_who_made_the_scans(self, data: sqlite3.Connection) -> None:
        names = _get_column(data, "SELECT name FROM volumes ORDER BY volume")
        assert names[:2] == ["Finds Pirate Gold", "Frozen Gold"]
        assert not [name for name in names if "(" in name or "Carl Barks" in name]


class TestPages:
    @pytest.mark.parametrize(
        ("volume", "image", "expected"),
        [
            (5, "030", ("Donald's Posy Patch", "body", None)),
            (5, "026", ("Fashion in Flight", "one-pager", 2)),
        ],
    )
    def test_a_page_is_of_one_title(
        self,
        data: sqlite3.Connection,
        volume: int,
        image: str,
        expected: tuple[str, str, int | None],
    ) -> None:
        query = "SELECT title, type, issue_page FROM pages WHERE volume = ? AND image = ?"
        assert tuple(data.execute(query, (volume, image)).fetchone()) == expected

    def test_a_page_of_a_story_is_there_once(self, data: sqlite3.Connection) -> None:
        query = """SELECT title, story_page FROM pages WHERE story_page IS NOT NULL
                   GROUP BY title, story_page HAVING count(*) > 1"""
        assert data.execute(query).fetchall() == []

    def test_only_a_story_has_story_pages(self, data: sqlite3.Connection) -> None:
        query = "SELECT DISTINCT type FROM pages WHERE story_page IS NULL"
        assert set(_get_column(data, query)) == {"one-pager", "cover"}

    @pytest.mark.parametrize("table", ["page_tags", "quote_balloons", "ledger"])
    def test_a_page_given_elsewhere_is_one_of_the_story(
        self, data: sqlite3.Connection, table: str
    ) -> None:
        # A story in no volume yet, such as House of Haunts, has no pages here.
        query = f"""SELECT title, page FROM {table} WHERE page IS NOT NULL
                    AND title IN (SELECT title FROM pages)
                    EXCEPT SELECT title, story_page FROM pages"""  # noqa: S608
        assert data.execute(query).fetchall() == []


class TestTagsAndPlaces:
    def test_a_place_that_only_contains_another_is_derived(self, data: sqlite3.Connection) -> None:
        query = "SELECT tag, is_derived FROM title_tags JOIN places USING (tag) WHERE title = ?"
        title = ENUM_TO_STR_TITLE[Titles.MYSTERY_OF_THE_SWAMP]
        assert dict(tuple(row) for row in data.execute(query, (title,))) == {
            "Everglades": 0,
            "Florida": 1,
            "USA": 1,
        }

    def test_a_page_is_derived_where_its_tag_is(self, data: sqlite3.Connection) -> None:
        query = """SELECT count(*) FROM page_tags JOIN title_tags USING (title, tag)
                   WHERE page_tags.is_derived != title_tags.is_derived"""
        assert _get_column(data, query) == [0]

    def test_a_region_is_a_group_of_places(self, data: sqlite3.Connection) -> None:
        regions = set(_get_column(data, "SELECT region FROM places"))
        assert "South America" in regions
        assert regions <= {group.value for group in TagGroups}

    def test_what_is_known_of_a_story_and_tag_is_all_there(self, data: sqlite3.Connection) -> None:
        counts = data.execute(
            "SELECT count(role_name), sum(heard_only), count(caption), count(latitude),"
            " count(longitude) FROM title_tags"
        ).fetchone()
        spots = len(BARKS_PLACE_STORY_POSITIONS)
        assert tuple(counts) == (
            len(BARKS_ROLE_NAMES),
            len(BARKS_HEARD_ONLY),
            len(BARKS_PLACE_CAPTIONS),
            spots,
            spots,
        )
        assert _get_column(data, "SELECT count(latitude) FROM places") == [
            len(BARKS_PLACE_POSITIONS)
        ]

    def test_it_answers_the_question_the_plan_asks(self, data: sqlite3.Connection) -> None:
        """The stories set in South America sent in before 1950, and what each was paid."""
        query = """
            SELECT DISTINCT title, amount FROM titles
            JOIN title_tags USING (title) JOIN places USING (tag) JOIN payments USING (title)
            WHERE region = 'South America' AND submitted < '1950' ORDER BY submitted
        """
        assert [tuple(row) for row in data.execute(query)] == [
            ("Volcano Valley", 690.0),
            ("Lost in the Andes!", 800.0),
        ]


class TestValues:
    @pytest.mark.parametrize(
        ("parts", "date"),
        [
            ((1942, 10, 21), "1942-10-21"),
            ((1950, 11, -1), "1950-11"),
            ((1950, 11), "1950-11"),
            ((1947, -1, -1), "1947"),
            ((1947,), "1947"),
            ((-1, -1, -1), None),
        ],
    )
    def test_a_date_stops_where_it_is_not_known(
        self, parts: tuple[int, ...], date: str | None
    ) -> None:
        assert get_partial_date(*parts) == date

    def test_the_readers_markup_is_made_html(self) -> None:
        text = "[b][i]Daisy[/i][/b] &bl;WDCS 31&br; &amp; more"
        assert get_html_from_kivy_markup(text) == "<b><i>Daisy</i></b> [WDCS 31] & more"

    def test_no_note_keeps_any_of_the_readers_markup(self, data: sqlite3.Connection) -> None:
        for note in _get_column(data, "SELECT note FROM extra_info"):
            assert not re.search(r"\[/?[bi]\]|&\w+;", note)


_RIGHTS = Rights(source="", credit="", rights="", release=Release.PUBLIC)


def _make_table(rows: list[Row], *, name: str = "ducks", refers_to: str | None = None) -> Table:
    return Table(
        name=name,
        about="A duck",
        columns=(Column("duck", "Its name"), Column("age", "In years", SqlType.INTEGER)),
        key=("duck",),
        rights=_RIGHTS,
        get_rows=lambda: rows,
        references=(Reference(("duck",), refers_to),) if refers_to else (),
    )


class TestWriteSqlite:
    def test_the_same_data_makes_the_same_file(self, exported: Path, tmp_path: Path) -> None:
        again = tmp_path / "again.sqlite"
        write_sqlite(TABLES, again)
        assert again.read_bytes() == exported.read_bytes()

    @pytest.mark.parametrize(
        ("rows", "message"),
        [
            ([{"duck": "Donald"}], "has the columns"),
            ([{"age": 1, "duck": "Huey"}, {"age": 2, "duck": "Huey"}], "UNIQUE"),
            ([{"duck": "Donald", "age": None}], "NOT NULL"),
            ([{"duck": "Donald", "age": "old"}], "cannot store TEXT"),
        ],
    )
    def test_rows_that_break_a_rule_leave_the_old_file(
        self, tmp_path: Path, rows: list[Row], message: str
    ) -> None:
        file = tmp_path / "ducks.sqlite"
        write_sqlite([_make_table([{"duck": "Donald", "age": 1}])], file)
        before = file.read_bytes()
        with pytest.raises(ExportError, match=message):
            write_sqlite([_make_table(rows)], file)
        assert file.read_bytes() == before
        assert list(tmp_path.iterdir()) == [file]

    def test_a_key_of_nothing_in_the_other_table_is_an_error(self, tmp_path: Path) -> None:
        ducks = _make_table([{"duck": "Donald", "age": 1}])
        others = _make_table([{"duck": "Daisy", "age": 1}], name="others", refers_to="ducks")
        with pytest.raises(ExportError, match="FOREIGN KEY"):
            write_sqlite([ducks, others], tmp_path / "ducks.sqlite")


class TestCommand:
    @pytest.fixture(autouse=True)
    def _outside_any_hook(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # A git hook sets these, and the `git init` of a test would then be of this repo.
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            monkeypatch.delenv(name, raising=False)

    def test_it_writes_both_files_and_says_what_is_in_them(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert cli.main(["export", "--output", str(tmp_path / "new" / "folder")]) == 0
        assert (tmp_path / "new" / "folder" / PRIVATE_FILE).is_file()
        assert (tmp_path / "new" / "folder" / PUBLIC_FILE).is_file()
        lines = [line.split() for line in capsys.readouterr().out.splitlines()]
        assert [f"{EXPECTED_COUNTS['title_tags']:,}", "-", "title_tags"] in lines
        assert ["952", "952", "titles"] in lines

    def test_a_table_that_was_public_does_not_stay_in_the_public_folder(
        self, tmp_path: Path
    ) -> None:
        old = tmp_path / "public" / "csv" / "payments.csv"
        old.parent.mkdir(parents=True)
        old.write_text("title,amount\n", encoding="utf-8")
        assert cli.main(["export", "--output", str(tmp_path)]) == 0
        assert not old.exists()

    def test_a_file_that_is_not_the_exports_stops_it(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        own = tmp_path / "public" / "json" / "my-notes.json"
        own.parent.mkdir(parents=True)
        own.write_text("{}", encoding="utf-8")
        assert cli.main(["export", "--output", str(tmp_path)]) == 1
        assert "my-notes.json" in capsys.readouterr().err
        assert [path for path in tmp_path.rglob("*") if path.is_file()] == [own]

    def test_it_refuses_a_folder_git_would_track(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)  # noqa: S603, S607
        (tmp_path / ".gitignore").write_text("build/\n", encoding="utf-8")
        assert cli.main(["export", "--output", str(tmp_path / "data")]) == 1
        assert "Git would track" in capsys.readouterr().err
        assert not (tmp_path / "data").exists()
        assert cli.main(["export", "--output", str(tmp_path / "build" / "data")]) == 0

    def test_run_by_a_git_hook_it_still_asks_about_its_own_folder(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        hooks_repo, other = tmp_path / "repo", tmp_path / "other"
        subprocess.run(["git", "init", "-q", str(hooks_repo)], check=True)  # noqa: S603, S607
        monkeypatch.setenv("GIT_DIR", str(hooks_repo / ".git"))
        assert cli.main(["export", "--output", str(other)]) == 0
        assert cli.main(["export", "--output", str(hooks_repo / "data")]) == 1

    def test_it_needs_no_git(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        def fail(*_args: object, **_kwargs: object) -> None:
            raise FileNotFoundError

        monkeypatch.setattr(cli.subprocess, "run", fail)
        assert cli.main(["export", "--output", str(tmp_path)]) == 0

    def test_it_runs_from_the_repo_alone(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """With an empty home folder, there is no ~/Books to read."""
        home = tmp_path / "home"
        home.mkdir()
        for name in ("HOME", "USERPROFILE"):
            monkeypatch.setenv(name, str(home))
        code = "import sys; from barks_fantagraphics.data_export.cli import main; sys.exit(main())"
        output = tmp_path / "output"
        subprocess.run(  # noqa: S603
            [sys.executable, "-c", code, "export", "--output", str(output)], check=True
        )
        assert (output / PRIVATE_FILE).is_file()
        assert list(home.iterdir()) == []
