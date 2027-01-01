"""The ``barks`` command: what it finds, and what it says when there is nothing to find."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import patch

import pytest
from barks_fantagraphics.barks_payments import BARKS_PAYMENTS
from barks_fantagraphics.barks_tags import BARKS_TAGGED_PAGES, SPLASH_KINDS
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.comic_book_info import (
    BARKS_TITLE_INFO,
    COVERS_SET,
    GUESSED_SUBMITTED_DATES,
    NON_COMIC_TITLES,
    ONE_PAGER_COLLECTION_VOLUME,
    ONE_PAGERS,
    SYNTHETIC_TITLES,
    get_located_one_pagers,
    get_one_pager_collection_slot,
    get_one_pager_fanta_vol_and_page,
)
from barks_fantagraphics.comics_helpers import get_title_from_volume_page, get_volume_and_page
from barks_fantagraphics.data_export.page_tables import PAGES
from barks_fantagraphics.lookup import cli, facts
from typer.testing import CliRunner

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.comics_database import ComicsDatabase
    from click.testing import Result

ANDES = "Lost in the Andes!"
ANDES_VOLUME = 7
ANDES_PAGES = 32
USAGE_ERROR = 2


def run(*args: str) -> Result:
    """Run the command as from a terminal; it is to end by itself, not by a crash."""
    result = CliRunner().invoke(cli.app, list(args))
    assert result.exception is None or isinstance(result.exception, SystemExit), result.exception
    return result


def run_json(*args: str) -> Any:  # noqa: ANN401
    """Run the command for its JSON."""
    result = run(*args, "--json")
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def get_names(titles: list[dict[str, Any]]) -> list[str]:
    return [title["title"] for title in titles]


class TestFind:
    def test_words_in_any_order_find_a_title(self) -> None:
        assert get_names(run_json("find", "andes lost")) == [ANDES]

    def test_an_issue_finds_all_that_is_in_it(self) -> None:
        names = get_names(run_json("find", "FC 223"))
        assert ANDES in names
        assert "Four Color #223 Cover" in names

    def test_a_whole_title_comes_before_others_that_have_its_words(self) -> None:
        for title in BARKS_TITLE_INFO:
            if title.title in SYNTHETIC_TITLES:
                continue
            name = title.get_title_str()
            assert facts.find_titles(name)[0]["title"] == name

    def test_a_misspelling_finds_nothing_and_says_what_is_near(self) -> None:
        result = run("find", "If the Hat Fist")
        assert result.exit_code == 1
        assert 'Did you mean "If the Hat Fits"' in result.stderr
        assert result.stdout == ""

    def test_nonsense_is_near_to_nothing(self) -> None:
        result = run("find", "0000 0000")
        assert result.exit_code == 1
        assert result.stderr == 'No title has "0000 0000".\n'

    def test_finding_nothing_is_still_json(self) -> None:
        result = run("find", "0000 0000", "--json")
        assert result.exit_code == 1
        assert json.loads(result.stdout) == []


class TestTitle:
    def test_what_is_known_of_a_story(self) -> None:
        answer = run_json("title", ANDES)
        payment = BARKS_PAYMENTS[Titles.LOST_IN_THE_ANDES]
        assert answer["kind"] == "story"
        assert answer["issue"] == "FC 223"
        assert answer["volume"] == ANDES_VOLUME
        assert answer["pages"] == len(answer["images"]) == ANDES_PAGES
        assert answer["payment"] == payment.payment
        assert answer["covers"] == ["Four Color #223 Cover"]
        assert {"tag": "square eggs", "role_name": None, "pages": []} in answer["tags"]

    @pytest.mark.parametrize("text", ["lost in the andes", "(Lost in the Andes!)", "andes"])
    def test_it_need_not_be_typed_exactly(self, text: str) -> None:
        assert run_json("title", text)["title"] == ANDES

    def test_a_whole_title_wins_over_the_others_with_its_words(self) -> None:
        for title in Titles:
            if title not in SYNTHETIC_TITLES:
                assert facts.resolve_title(ENUM_TO_STR_TITLE[title]) == title

    def test_words_of_many_titles_are_answered_with_a_list(self) -> None:
        result = run("title", "donald")
        assert result.exit_code == 1
        assert "could be any of" in result.stderr
        assert "\n  Salesman Donald\n" in result.stderr
        assert result.stderr.rstrip().endswith("more")

    def test_an_unknown_title_says_what_is_near(self) -> None:
        result = run("title", "If the Hat Fist")
        assert result.exit_code == 1
        assert '"If the Hat Fits"' in result.stderr

    def test_the_collections_the_reader_makes_are_no_titles(self) -> None:
        for title in SYNTHETIC_TITLES:
            assert run("title", ENUM_TO_STR_TITLE[title]).exit_code == 1

    def test_every_title_can_be_printed(self) -> None:
        for title in Titles:
            if title not in SYNTHETIC_TITLES:
                text = cli.text_output.get_title_text(facts.get_title_facts(title))
                assert text.startswith(BARKS_TITLE_INFO[title].get_display_title())
                assert "None" not in text

    def test_a_cover_says_what_it_illustrates(self) -> None:
        assert "Illustrates   Lost in the Andes!" in run("title", "Four Color #223 Cover").stdout

    def test_a_guessed_date_is_called_a_guess(self) -> None:
        title = next(iter(GUESSED_SUBMITTED_DATES))
        assert "a guess" in run("title", ENUM_TO_STR_TITLE[title]).stdout


class TestPage:
    def test_every_page_of_a_title_is_where_the_builder_finds_it(self, db: ComicsDatabase) -> None:
        name = "The Golden Helmet"
        title = facts.resolve_title(name)
        for page in range(1, facts.get_title_summary(title)["pages"] + 1):
            answer = facts.get_title_page(title, str(page))
            assert (answer["volume"], answer["image"]) == get_volume_and_page(db, name, str(page))
            back = facts.get_volume_page(answer["volume"], int(answer["image"]))
            assert back == answer
            found = get_title_from_volume_page(db, answer["volume"], answer["image"])
            assert found == (name, page)

    def test_a_volumes_page(self) -> None:
        with patch.object(facts, "get_page_image", return_value=None):
            result = run("page", "7", "030")
        assert "Lost in the Andes! [FC 223]" in result.stdout
        assert "17 of 32 (body)" in result.stdout
        assert "not on this machine" in result.stdout

    def test_the_image_is_on_a_line_of_its_own_however_long(self, tmp_path: Path) -> None:
        image = tmp_path / ("a long folder name " * 10) / "030.png"
        with patch.object(facts, "get_page_image", return_value=image):
            assert run("page", "7", "30").stdout.splitlines()[-1] == f"  Image         {image}"

    def test_a_title_alone_is_its_first_page(self) -> None:
        with patch.object(facts, "get_page_image", return_value=None):
            answer = run_json("page", ANDES)
        assert (answer["story_page"], answer["image_file"]) == ("1", None)

    def test_a_cover_and_a_one_pager_have_one_page(self) -> None:
        for title in (Titles.IF_THE_HAT_FITS, facts.resolve_title("Four Color #223 Cover")):
            assert facts.get_title_page(title)["title"] == ENUM_TO_STR_TITLE[title]
            with pytest.raises(facts.NotFoundError, match="has no page 2"):
                facts.get_title_page(title, "2")

    def test_a_page_that_is_no_titles(self) -> None:
        result = run("page", "7", "2")
        assert result.exit_code == 1
        assert result.stderr == "No title has page 002 of volume 7.\n"

    def test_a_title_in_no_volume(self) -> None:
        title = next(title for title in COVERS_SET if not facts.get_title_summary(title)["volume"])
        with pytest.raises(facts.NotFoundError, match="in no Fantagraphics volume"):
            facts.get_title_page(title)

    @pytest.mark.parametrize(
        ("args", "message"),
        [(["7"], "Which page of volume 7?"), (["7", "x"], "Which page"), (["44", "1"], "1 to 31")],
        ids=["no page", "no number", "no such volume"],
    )
    def test_what_cannot_be_a_page_is_refused(self, args: list[str], message: str) -> None:
        result = run("page", *args)
        assert result.exit_code == USAGE_ERROR
        assert message in result.stderr


class FakeDatabase:
    """The two trees of page images, under a folder of the test's own."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def get_fantagraphics_restored_volume_image_dir(self, volume: int) -> Path:
        return self._root / "restored" / str(volume)

    def get_fantagraphics_volume_image_dir(self, volume: int) -> Path:
        return self._root / "scans" / str(volume)


class TestImage:
    @staticmethod
    def find(root: Path, page: facts.Facts) -> Path | None:
        return facts.get_page_image(cast("ComicsDatabase", FakeDatabase(root)), page)

    @staticmethod
    def make(file: Path) -> Path:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch()
        return file

    def test_the_restored_page_comes_before_the_scan(self, tmp_path: Path) -> None:
        page = facts.get_volume_page(7, 30)
        assert self.find(tmp_path, page) is None
        scan = self.make(tmp_path / "scans" / "7" / "030.jpg")
        assert self.find(tmp_path, page) == scan
        restored = self.make(tmp_path / "restored" / "7" / "030.png")
        assert self.find(tmp_path, page) == restored

    def test_a_one_pager_restored_only_in_the_collection_is_found_there(
        self, tmp_path: Path
    ) -> None:
        title = get_located_one_pagers()[0]
        volume, page_num = get_one_pager_fanta_vol_and_page(title)
        assert volume is not None
        assert page_num is not None
        slot = get_one_pager_collection_slot(title)
        volume_dir = tmp_path / "restored" / str(ONE_PAGER_COLLECTION_VOLUME)
        restored = self.make(volume_dir / f"{slot:03d}.png")
        assert self.find(tmp_path, facts.get_volume_page(volume, page_num)) == restored

    def test_it_is_opened_and_left_open(self, tmp_path: Path) -> None:
        image = self.make(tmp_path / "030.png")
        with (
            patch.object(facts, "get_page_image", return_value=image),
            patch.object(cli.shutil, "which", side_effect=lambda name: f"/bin/{name}"),
            patch.object(cli.subprocess, "Popen") as popen,
        ):
            assert run("page", "7", "30", "--open").exit_code == 0
        assert popen.call_args.args[0] == ["/bin/loupe", str(image)]

    @pytest.mark.parametrize(
        ("has_image", "message"), [(False, "no image"), (True, "Nothing to open it with")]
    )
    def test_it_says_why_it_opens_nothing(
        self, tmp_path: Path, has_image: bool, message: str
    ) -> None:
        image = self.make(tmp_path / "030.png") if has_image else None
        with (
            patch.object(facts, "get_page_image", return_value=image),
            patch.object(cli.shutil, "which", return_value=None),
            patch.object(cli.subprocess, "Popen") as popen,
        ):
            result = run("page", "7", "30", "--open")
        assert result.exit_code == 1
        assert message in result.stderr
        popen.assert_not_called()


class TestList:
    def test_all_of_them(self) -> None:
        assert len(run_json("list")) == len(Titles) - len(SYNTHETIC_TITLES)

    def test_every_page_is_counted_once(self) -> None:
        assert sum(title["pages"] or 0 for title in run_json("list")) == len(PAGES.get_rows())

    def test_by_year_in_the_order_they_were_handed_in(self) -> None:
        titles = run_json("list", "--year", "1949-1950")
        dates = [title["submitted"] for title in titles]
        assert {date[:4] for date in dates} == {"1949", "1950"}
        assert dates == sorted(dates)

    def test_by_volume(self) -> None:
        assert {title["volume"] for title in run_json("list", "--volume", "7,9")} == {7, 9}

    def test_by_kind(self) -> None:
        assert len(run_json("list", "--kind", "one-pager")) == len(ONE_PAGERS)
        both = run_json("list", "--kind", "one-pager", "--kind", "article")
        assert len(both) == len(ONE_PAGERS) + len(NON_COMIC_TITLES)

    def test_a_title_must_have_every_tag(self) -> None:
        in_peru = get_names(run_json("list", "--tag", "peru"))
        assert ANDES in in_peru
        with_eggs = get_names(run_json("list", "--tag", "Peru", "--tag", "square eggs"))
        assert ANDES in with_eggs
        assert set(with_eggs) < set(in_peru)

    def test_nothing_is_all_of_that(self) -> None:
        result = run("list", "--year", "1900")
        assert result.exit_code == 0
        assert result.stdout == "No title is all of that.\n"
        assert run_json("list", "--year", "1900") == []

    def test_an_unknown_tag_says_what_is_near(self) -> None:
        result = run("list", "--tag", "square egg")
        assert result.exit_code == 1
        assert 'Did you mean "square eggs"' in result.stderr
        assert '"square eggs"' in run("list", "--tag", "sqare egs").stderr  # cspell:disable-line

    @pytest.mark.parametrize(
        ("option", "value", "message"),
        [
            ("--year", "soon", "--year takes numbers"),
            ("--volume", "x", "--volume takes numbers"),
            ("--volume", "30-32", "no volume 32"),
            ("--kind", "poem", "--kind is one of"),
        ],
    )
    def test_what_it_cannot_use_is_refused(self, option: str, value: str, message: str) -> None:
        result = run("list", option, value)
        assert result.exit_code == USAGE_ERROR
        assert message in result.stderr

    def test_the_count_under_the_table(self) -> None:
        lines = run("list", "--volume", "7").stdout.splitlines()
        assert lines[0].split()[:3] == ["#", "Title", "Kind"]
        assert lines[-1].startswith("28 titles, 222 pages: 13 stories (194 pages), ")
        assert run("find", ANDES).stdout.splitlines()[-1] == "1 title, 32 pages"


class TestSplashes:
    def test_every_tagged_page_is_found_once(self) -> None:
        tagged = {
            (ENUM_TO_STR_TITLE[title], page)
            for (tag, title), pages in BARKS_TAGGED_PAGES.items()
            if tag in SPLASH_KINDS
            for page in pages
        }
        found = [(page["title"], page["story_page"]) for page in run_json("splashes")]
        assert set(found) == tagged
        assert len(found) == len(tagged)

    def test_by_title_and_by_volume(self) -> None:
        [splash] = run_json("splashes", "--title", ANDES)
        assert (splash["image"], splash["story_page"], splash["splash"]) == ("030", "17", "full")
        pages = run_json("splashes", "--volume", "7-8")
        places = [(page["volume"], page["image"]) for page in pages]
        assert places == sorted(places)
        assert {volume for volume, _image in places} == {7, 8}

    def test_as_a_table(self) -> None:
        lines = run("splashes", "--title", ANDES).stdout.splitlines()
        assert lines[1].split() == "7 030 Lost in the Andes! FC 223 17 full".split()  # noqa: SIM905
        assert lines[-1] == "1 splash page in 1 title"

    def test_where_there_are_none(self) -> None:
        result = run("splashes", "--title", "The Victory Garden")
        assert result.stdout == "There are no splash pages there.\n"


def test_its_log_is_kept_quiet() -> None:
    with patch.object(cli, "app") as app, patch.object(cli, "logger") as logger:
        cli.main()
    logger.disable.assert_called_once_with("barks_fantagraphics")
    app.assert_called_once_with()
