"""Tests for the record of generated files: its sources, its comparison and its recording."""

from __future__ import annotations

import json
import zipfile
from typing import TYPE_CHECKING
from unittest.mock import patch

import generated_files
import pytest
from barks_fantagraphics.barks_titles import Titles
from barks_reader.core.irregular_wall import IrregularTile
from barks_reader.core.silhouette_wall import SilhouetteTile
from barks_reader.core.wall_file import WALL_TABLE, table_to_json
from barks_reader.core.wall_panels import get_segments_file
from generated_files import (
    GENERATED_SETS,
    INDEX_SOURCE,
    IRREGULAR_OUTLINES,
    SILHOUETTE_PANELS,
    GeneratedSet,
    ReaderDirs,
    background_sources,
    document_sources,
    file_hash,
    folder_hash,
    load_record,
    record_sets,
    stale_reasons,
)
from script_test_helpers import write_tree
from slang_words import SLANG_WORDS_FILE
from sound_effect_tiles import CHOICES_FILE

if TYPE_CHECKING:
    from pathlib import Path

MD = '# Guide\n\n<img class="shot" src="shot.jpg" alt="a shot">\n\n![an icon](icons/dot.png)\n'
CSS = '@font-face { src: url("fonts/script.ttf"); }\nbody { color: black; }\n'
GUIDE = "guide"


_SHAPE = ((0.1, 0.1), (0.4, 0.1), (0.4, 0.3))


def _dirs(root: Path) -> ReaderDirs:
    return ReaderDirs(
        how_to=root / "how-to",
        intro=root / "intro",
        censorship=root / "censorship-fixes",
        why_uncensored=root / "why-uncensored",
        statistics=root / "Statistics",
        sound_effects=root / "Sound Effects.zip",
        characters=root / "Characters.zip",
        signs=root / "Signs and Headlines.zip",
        splashes=root / "On the Wall.zip",
        silhouettes=root / "Silhouettes.zip",
        irregular_panels=root / "Irregular Panels.zip",
        indexes=root / "Indexes",
        reader_files=root,
    )


class _AppPaths:
    """The app's own paths, as `dirs_from` asks for them, under one folder."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def get_how_to_doc_dir(self) -> Path:
        return self._root / "how-to"

    def get_intro_doc_dir(self) -> Path:
        return self._root / "intro"

    def get_censorship_fixes_doc_dir(self) -> Path:
        return self._root / "censorship-fixes"

    def get_why_uncensored_doc_dir(self) -> Path:
        return self._root / "why-uncensored"

    def get_statistics_dir(self) -> Path:
        return self._root / "Statistics"

    def get_sound_effects_file(self) -> Path:
        return self._root / "Sound Effects.zip"

    def get_characters_file(self) -> Path:
        return self._root / "Characters.zip"

    def get_signs_file(self) -> Path:
        return self._root / "Signs and Headlines.zip"

    def get_splashes_file(self) -> Path:
        return self._root / "On the Wall.zip"

    def get_silhouettes_file(self) -> Path:
        return self._root / "Silhouettes.zip"

    def get_irregular_panels_file(self) -> Path:
        return self._root / "Irregular Panels.zip"

    def get_barks_reader_indexes_dir(self) -> Path:
        return self._root / "Indexes"

    def get_reader_icon_files_dir(self) -> Path:
        return self._root / "Reader Files" / "Reader Icons"


@pytest.fixture
def source_dir(tmp_path: Path) -> Path:
    return write_tree(
        tmp_path / "src",
        {
            "guide.md": MD,
            "style.css": CSS,
            "shot.jpg": b"shot",
            "icons/dot.png": b"dot",
            "fonts/script.ttf": b"font",
        },
    )


@pytest.fixture
def dirs(tmp_path: Path) -> ReaderDirs:
    write_tree(tmp_path / "reader", {"how-to/page-1.jpg": b"one", "how-to/page-2.jpg": b"two"})
    return _dirs(tmp_path / "reader")


@pytest.fixture
def guide(source_dir: Path) -> tuple[GeneratedSet, ...]:
    return (
        GeneratedSet(
            GUIDE,
            lambda _dirs: document_sources(source_dir / "guide.md", source_dir / "style.css"),
            lambda dirs: sorted(dirs.how_to.glob("page-*")),
            "the generator",
        ),
    )


class TestDocumentSources:
    def test_the_markdown_s_images_and_the_stylesheet_s_files_are_sources(
        self, source_dir: Path
    ) -> None:
        found = document_sources(source_dir / "guide.md", source_dir / "style.css")

        assert {name.rsplit("/", 1)[-1] for name in found} == {
            "guide.md",
            "style.css",
            "shot.jpg",
            "dot.png",
            "script.ttf",
        }

    def test_an_extra_file_is_a_source(self, source_dir: Path) -> None:
        art = source_dir / "art.png"
        art.write_bytes(b"art")

        found = document_sources(source_dir / "guide.md", source_dir / "style.css", art)

        assert art.as_posix() in found

    def test_a_source_that_is_gone_is_named_missing(self, source_dir: Path) -> None:
        (source_dir / "shot.jpg").unlink()

        found = document_sources(source_dir / "guide.md", source_dir / "style.css")

        assert found[(source_dir / "shot.jpg").as_posix()] == "missing"

    def test_a_remote_image_is_no_file_to_hash(self, source_dir: Path) -> None:
        (source_dir / "guide.md").write_text(
            '<img src="https://example.com/a.png">\n', encoding="utf-8"
        )

        found = document_sources(source_dir / "guide.md", source_dir / "style.css")

        assert not any("example.com" in name for name in found)

    def test_a_source_in_the_repo_is_named_from_its_root(self) -> None:
        found = document_sources(generated_files.HOW_TO_MD, generated_files.HOW_TO_CSS)

        assert "docs/how-to-use.md" in found
        assert "scripts/how-to-style.css" in found
        assert "missing" not in found.values()


class TestBackgroundSources:
    def test_each_is_hashed_under_its_name_and_one_that_is_gone_is_missing(
        self, tmp_path: Path
    ) -> None:
        fixes = write_tree(tmp_path / "fixes", {"Vol 7/images/244.jpg": b"art"})
        backgrounds = {
            "fixes/Vol 7/images/244.jpg": fixes / "Vol 7/images/244.jpg",
            "fixes/Vol 7/images/245.jpg": fixes / "Vol 7/images/245.jpg",
        }

        found = background_sources(backgrounds, fixes)

        assert found == {
            "fixes/Vol 7/images/244.jpg": generated_files.file_hash(fixes / "Vol 7/images/244.jpg"),
            "fixes/Vol 7/images/245.jpg": generated_files.MISSING,
        }

    def test_a_machine_with_no_fixes_directory_checks_none(self, tmp_path: Path) -> None:
        backgrounds = {"fixes/Vol 7/images/244.jpg": tmp_path / "fixes/Vol 7/images/244.jpg"}

        found = background_sources(backgrounds, tmp_path / "fixes")

        assert found == {"fixes/Vol 7/images/244.jpg": generated_files.UNCHECKED}

    def test_the_how_to_s_are_among_its_sources_named_from_the_barks_root(self) -> None:
        by_name = {generated.name: generated for generated in GENERATED_SETS}

        found = by_name[generated_files.HOW_TO].sources(_dirs(generated_files.REPO_ROOT))

        assert "docs/how-to-use.md" in found
        backgrounds = [name for name in found if name.endswith("/images/244.jpg")]
        assert len(backgrounds) == 1
        assert backgrounds[0].startswith("Fantagraphics-fixes-and-additions/Carl Barks Vol. 7 ")

    def test_the_censorship_fixes_are_in_the_repo_and_hashed_on_every_machine(self) -> None:
        by_name = {generated.name: generated for generated in GENERATED_SETS}

        found = by_name[generated_files.CENSORSHIP_FIXES].sources(_dirs(generated_files.REPO_ROOT))

        assert "scripts/censorship-style.css" in found
        assert "docs/censorship-backgrounds/page-1.jpg" in found
        assert generated_files.MISSING not in found.values()
        assert generated_files.UNCHECKED not in found.values()


class TestFolderHash:
    def test_a_changed_added_or_renamed_file_changes_it(self, tmp_path: Path) -> None:
        root = write_tree(tmp_path / "Indexes", {"a.seg": b"aaaa", "sub/b.json": b"b"})
        hashes = {folder_hash(root)}

        (root / "a.seg").write_bytes(b"bbbb")
        hashes.add(folder_hash(root))
        (root / "c.json").write_bytes(b"c")
        hashes.add(folder_hash(root))
        (root / "c.json").rename(root / "d.json")
        hashes.add(folder_hash(root))

        assert len(hashes) == 4  # noqa: PLR2004

    def test_what_a_desktop_leaves_does_not_count(self, tmp_path: Path) -> None:
        root = write_tree(tmp_path / "Indexes", {"a.seg": b"a"})
        before = folder_hash(root)

        write_tree(root, {".DS_Store": b"x", "Thumbs.db": b"x", "._a.seg": b"x"})

        assert folder_hash(root) == before


class TestStaleReasons:
    def test_a_set_as_recorded_is_not_stale(
        self, tmp_path: Path, dirs: ReaderDirs, guide: tuple[GeneratedSet, ...]
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, guide)

        assert stale_reasons(load_record(record_path), dirs, guide) == []

    def test_a_set_never_recorded_is_said(
        self, dirs: ReaderDirs, guide: tuple[GeneratedSet, ...]
    ) -> None:
        (reason,) = stale_reasons({}, dirs, guide)

        assert reason.startswith(f"{GUIDE}: not in generated-files.json")
        assert f"--record {GUIDE}" in reason

    @pytest.mark.parametrize("edited", ["guide.md", "style.css", "shot.jpg", "fonts/script.ttf"])
    def test_an_edited_source_makes_it_stale_and_is_named(
        self,
        tmp_path: Path,
        source_dir: Path,
        dirs: ReaderDirs,
        guide: tuple[GeneratedSet, ...],
        edited: str,
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, guide)

        with (source_dir / edited).open("ab") as opened:
            opened.write(b" more")

        (reason,) = stale_reasons(load_record(record_path), dirs, guide)
        assert f"{GUIDE} is stale" in reason
        assert edited in reason
        assert "the generator" in reason

    def test_an_image_added_to_the_text_makes_it_stale(
        self, tmp_path: Path, source_dir: Path, dirs: ReaderDirs, guide: tuple[GeneratedSet, ...]
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, guide)
        (source_dir / "new.jpg").write_bytes(b"new")
        (source_dir / "guide.md").write_text(MD + '<img src="new.jpg">\n', encoding="utf-8")

        (reason,) = stale_reasons(load_record(record_path), dirs, guide)

        assert "new.jpg" in reason

    def test_files_that_are_not_the_ones_recorded_are_said(
        self, tmp_path: Path, dirs: ReaderDirs, guide: tuple[GeneratedSet, ...]
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, guide)
        (dirs.how_to / "page-2.jpg").write_bytes(b"another")
        (dirs.how_to / "page-3.jpg").write_bytes(b"three")

        (reason,) = stale_reasons(load_record(record_path), dirs, guide)

        assert "its files are not the ones recorded: page-2.jpg, page-3.jpg" in reason

    def test_many_changes_are_counted_past_the_first_few(
        self, tmp_path: Path, dirs: ReaderDirs, guide: tuple[GeneratedSet, ...]
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, guide)
        for number in range(3, 11):
            (dirs.how_to / f"page-{number}.jpg").write_bytes(b"x")

        (reason,) = stale_reasons(load_record(record_path), dirs, guide)

        assert reason.count("page-") == 5  # noqa: PLR2004
        assert "and 3 more" in reason


class TestSourcesThisMachineCannotSee:
    """A background is `UNCHECKED` where there is no fixes directory to look in."""

    @staticmethod
    def _guide(source_dir: Path, art: str) -> tuple[GeneratedSet, ...]:
        return (
            GeneratedSet(
                GUIDE,
                lambda _dirs: {
                    **document_sources(source_dir / "guide.md", source_dir / "style.css"),
                    "fixes/art.jpg": art,
                },
                lambda dirs: sorted(dirs.how_to.glob("page-*")),
                "the generator",
            ),
        )

    def test_one_is_left_out_of_the_comparison(
        self, tmp_path: Path, source_dir: Path, dirs: ReaderDirs
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, self._guide(source_dir, "a-hash"))
        elsewhere = self._guide(source_dir, generated_files.UNCHECKED)

        assert stale_reasons(load_record(record_path), dirs, elsewhere) == []

    def test_the_sources_it_can_see_are_still_compared(
        self, tmp_path: Path, source_dir: Path, dirs: ReaderDirs
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, self._guide(source_dir, "a-hash"))
        (source_dir / "guide.md").write_text("# Edited\n", encoding="utf-8")
        elsewhere = self._guide(source_dir, generated_files.UNCHECKED)

        (reason,) = stale_reasons(load_record(record_path), dirs, elsewhere)

        assert "changed since it was made: " in reason
        assert "guide.md" in reason
        assert "fixes/art.jpg" not in reason

    def test_a_changed_one_is_stale_where_it_can_be_seen(
        self, tmp_path: Path, source_dir: Path, dirs: ReaderDirs
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, self._guide(source_dir, "a-hash"))

        (reason,) = stale_reasons(
            load_record(record_path), dirs, self._guide(source_dir, "another-hash")
        )

        assert reason.startswith(f"{GUIDE} is stale: changed since it was made: fixes/art.jpg")

    def test_such_a_machine_cannot_record_the_set(
        self, tmp_path: Path, source_dir: Path, dirs: ReaderDirs
    ) -> None:
        record_path = tmp_path / "record.json"
        elsewhere = self._guide(source_dir, generated_files.UNCHECKED)

        with pytest.raises(ValueError, match="lacks some of its sources"):
            record_sets([GUIDE], dirs, record_path, elsewhere)

        assert not record_path.exists()


class TestFilesThisMachineHasNoPlaceFor:
    """An article's pages are in a directory of fixes, which a machine may lack."""

    @staticmethod
    def _guide(source_dir: Path, *, here: bool) -> tuple[GeneratedSet, ...]:
        return (
            GeneratedSet(
                GUIDE,
                lambda _dirs: document_sources(source_dir / "guide.md", source_dir / "style.css"),
                lambda dirs: sorted(dirs.how_to.glob("page-*")) if here else [],
                "the generator",
                lambda: here,
            ),
        )

    def test_they_are_left_out_of_the_comparison(
        self, tmp_path: Path, source_dir: Path, dirs: ReaderDirs
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, self._guide(source_dir, here=True))
        elsewhere = self._guide(source_dir, here=False)

        assert stale_reasons(load_record(record_path), dirs, elsewhere) == []

    def test_the_sources_are_still_compared(
        self, tmp_path: Path, source_dir: Path, dirs: ReaderDirs
    ) -> None:
        record_path = tmp_path / "record.json"
        record_sets([GUIDE], dirs, record_path, self._guide(source_dir, here=True))
        (source_dir / "guide.md").write_text("# Edited\n", encoding="utf-8")

        (reason,) = stale_reasons(
            load_record(record_path), dirs, self._guide(source_dir, here=False)
        )

        assert "changed since it was made: " in reason

    def test_such_a_machine_cannot_record_the_set(
        self, tmp_path: Path, source_dir: Path, dirs: ReaderDirs
    ) -> None:
        record_path = tmp_path / "record.json"

        with pytest.raises(ValueError, match="lacks the place its files are in"):
            record_sets([GUIDE], dirs, record_path, self._guide(source_dir, here=False))

        assert not record_path.exists()


class TestRecordSets:
    def test_recording_one_set_leaves_the_others_as_they_were(
        self, tmp_path: Path, dirs: ReaderDirs, guide: tuple[GeneratedSet, ...]
    ) -> None:
        record_path = tmp_path / "record.json"
        record_path.write_text(json.dumps({"other": {"sources": {}, "outputs": {}}}))

        assert record_sets([GUIDE], dirs, record_path, guide) == [GUIDE]

        record = load_record(record_path)
        assert set(record) == {GUIDE, "other"}
        assert set(record[GUIDE]["outputs"]) == {"page-1.jpg", "page-2.jpg"}

    def test_all_records_every_set(
        self, tmp_path: Path, dirs: ReaderDirs, guide: tuple[GeneratedSet, ...]
    ) -> None:
        assert record_sets(["all"], dirs, tmp_path / "record.json", guide) == [GUIDE]

    def test_a_name_that_is_no_set_is_refused(
        self, tmp_path: Path, dirs: ReaderDirs, guide: tuple[GeneratedSet, ...]
    ) -> None:
        with pytest.raises(ValueError, match="No such generated set: nope"):
            record_sets(["nope"], dirs, tmp_path / "record.json", guide)

    def test_a_set_with_no_files_is_not_recorded(
        self, tmp_path: Path, guide: tuple[GeneratedSet, ...]
    ) -> None:
        record_path = tmp_path / "record.json"

        with pytest.raises(ValueError, match="no generated files found"):
            record_sets([GUIDE], _dirs(tmp_path / "empty"), record_path, guide)

        assert not record_path.exists()

    def test_no_record_file_records_nothing(self, tmp_path: Path) -> None:
        assert load_record(tmp_path / "gone.json") == {}


class TestTheSetsThereAre:
    def test_the_word_statistics_are_made_from_the_index_and_found_by_name(
        self, tmp_path: Path
    ) -> None:
        root = write_tree(
            tmp_path / "reader",
            {
                "Indexes/a.seg": b"a",
                "Statistics/talk_by_year.png": b"1",
                "Statistics/talk_by_year-page.png": b"2",
                "Statistics/cloud_donald.png": b"3",
                "Statistics/cloud_donald-page.png": b"4",
                "Statistics/stories_per_year.png": b"a corpus chart, checked elsewhere",
                "Statistics/chart-data.json": b"the charts' numbers, checked elsewhere",
                "Statistics/most_frequent.png": b"an image the screen no longer shows",
            },
        )
        words = next(s for s in GENERATED_SETS if s.name == generated_files.WORD_STATISTICS)

        found = generated_files.current(words, _dirs(root))

        assert found["sources"] == {
            INDEX_SOURCE: folder_hash(root / "Indexes"),
            "scripts/slang_words.txt": file_hash(SLANG_WORDS_FILE),
        }
        assert set(found["outputs"]) == {
            "talk_by_year.png",
            "talk_by_year-page.png",
            "cloud_donald.png",
            "cloud_donald-page.png",
        }

    def test_an_index_that_is_not_there_is_a_missing_source(self, tmp_path: Path) -> None:
        words = next(s for s in GENERATED_SETS if s.name == generated_files.WORD_STATISTICS)

        assert words.sources(_dirs(tmp_path))[INDEX_SOURCE] == "missing"

    def test_the_sound_effects_are_made_from_the_index_and_the_choices(
        self, tmp_path: Path
    ) -> None:
        root = write_tree(tmp_path / "reader", {"Indexes/a.seg": b"a"})
        (effects,) = [s for s in GENERATED_SETS if s.name == generated_files.SOUND_EFFECTS]

        assert effects.outputs(_dirs(root)) == []
        write_tree(root, {"Sound Effects.zip": b"the wall"})

        found = generated_files.current(effects, _dirs(root))
        assert found["sources"] == {
            INDEX_SOURCE: folder_hash(root / "Indexes"),
            "scripts/sound_effect_choices.txt": file_hash(CHOICES_FILE),
        }
        assert list(found["outputs"]) == ["Sound Effects.zip"]

    def test_the_characters_are_made_from_the_index_the_boxes_and_the_choices(
        self, tmp_path: Path
    ) -> None:
        root = write_tree(tmp_path / "reader", {"Indexes/a.seg": b"a"})
        (characters,) = [s for s in GENERATED_SETS if s.name == generated_files.CHARACTERS]

        assert characters.outputs(_dirs(root)) == []
        write_tree(root, {"Characters.zip": b"the wall"})

        found = generated_files.current(characters, _dirs(root))
        assert {
            INDEX_SOURCE,
            "scripts/character_tile_boxes.txt",
            "scripts/character_tile_choices.txt",
        } <= found["sources"].keys()
        assert list(found["outputs"]) == ["Characters.zip"]

    def test_the_signs_are_made_from_the_index_and_their_list(self, tmp_path: Path) -> None:
        root = write_tree(tmp_path / "reader", {"Indexes/a.seg": b"a"})
        (signs,) = [s for s in GENERATED_SETS if s.name == generated_files.SIGNS]

        assert signs.outputs(_dirs(root)) == []
        write_tree(root, {"Signs and Headlines.zip": b"the wall"})

        found = generated_files.current(signs, _dirs(root))
        assert found["sources"].keys() == {INDEX_SOURCE, "scripts/sign_choices.txt"}
        assert list(found["outputs"]) == ["Signs and Headlines.zip"]

    def test_the_splashes_are_made_from_their_list(self, tmp_path: Path) -> None:
        root = write_tree(tmp_path / "reader", {"Indexes/a.seg": b"a"})
        (splashes,) = [s for s in GENERATED_SETS if s.name == generated_files.SPLASHES]

        assert splashes.outputs(_dirs(root)) == []
        write_tree(root, {"On the Wall.zip": b"the wall"})

        found = generated_files.current(splashes, _dirs(root))
        assert found["sources"].keys() == {"scripts/splash_choices.txt"}
        assert list(found["outputs"]) == ["On the Wall.zip"]

    def test_the_silhouettes_are_made_from_their_list_and_the_panels_they_are(
        self, tmp_path: Path
    ) -> None:
        root = write_tree(tmp_path / "reader", {"Indexes/a.seg": b"a"})
        (silhouettes,) = [s for s in GENERATED_SETS if s.name == generated_files.SILHOUETTES]
        sources = {"scripts/silhouette_choices.txt", SILHOUETTE_PANELS}

        found = generated_files.current(silhouettes, _dirs(root))
        assert found["sources"].keys() == sources
        assert found["sources"][SILHOUETTE_PANELS] == generated_files.MISSING
        assert found["outputs"] == {}

        tile = SilhouetteTile(
            Titles.FORBIDIUM_MONEY_BIN_THE, "6", "Classic", 22, "056", 2, "tiles/001.jpg", 1.2
        )
        with zipfile.ZipFile(root / "Silhouettes.zip", "w") as wall:
            wall.writestr(WALL_TABLE, table_to_json([tile]))
        segments_file = get_segments_file(root / "Fantagraphics-panel-segments", tile)

        def panels_hash(*panels: list[int]) -> str:
            segments_file.parent.mkdir(parents=True, exist_ok=True)
            segments_file.write_text(json.dumps({"panels": panels}), encoding="utf-8")
            return generated_files.current(silhouettes, _dirs(root))["sources"][SILHOUETTE_PANELS]

        one, two, three = [0, 0, 9, 9], [10, 0, 9, 9], [20, 0, 9, 9]
        as_made = panels_hash(one, two)
        # Another panel of the page is no matter of the wall's; one numbered anew is.
        assert panels_hash(three, two) == as_made
        assert len({as_made, panels_hash(two, one), panels_hash(one)}) == 3  # noqa: PLR2004
        assert list(generated_files.current(silhouettes, _dirs(root))["outputs"]) == [
            "Silhouettes.zip"
        ]

    def test_the_irregular_panels_are_made_from_their_list_and_their_outlines(
        self, tmp_path: Path
    ) -> None:
        root = write_tree(tmp_path / "reader", {"Indexes/a.seg": b"a"})
        (irregular_panels,) = [
            s for s in GENERATED_SETS if s.name == generated_files.IRREGULAR_PANELS
        ]
        sources = {
            "scripts/irregular_choices.txt",
            "scripts/irregular_round_shapes.json",
            IRREGULAR_OUTLINES,
        }

        found = generated_files.current(irregular_panels, _dirs(root))
        assert found["sources"].keys() == sources
        assert found["sources"][IRREGULAR_OUTLINES] == generated_files.MISSING
        assert found["outputs"] == {}

        tile = IrregularTile(
            Titles.FORBIDIUM_MONEY_BIN_THE,
            "6",
            "Zigzag",
            22,
            "056",
            2,
            "tiles/001.jpg",
            1.2,
            _SHAPE,
        )
        with zipfile.ZipFile(root / "Irregular Panels.zip", "w") as wall:
            wall.writestr(WALL_TABLE, table_to_json([tile]))
        segments_file = get_segments_file(root / "Fantagraphics-panel-segments", tile)

        def outlines_hash(*outlines: list[list[int]]) -> str:
            segments_file.parent.mkdir(parents=True, exist_ok=True)
            segments = {"panels": [[0, 0, 9, 9]] * len(outlines), "outlines": outlines}
            segments_file.write_text(json.dumps(segments), encoding="utf-8")
            found = generated_files.current(irregular_panels, _dirs(root))
            return found["sources"][IRREGULAR_OUTLINES]

        one, two, three = [[0, 0], [9, 0], [9, 9]], [[0, 0], [9, 9], [0, 9]], [[0, 0]]
        as_made = outlines_hash(one, two)
        # Another panel of the page is no matter of the wall's; one drawn anew is.
        assert outlines_hash(three, two) == as_made
        assert len({as_made, outlines_hash(two, one), outlines_hash(one)}) == 3  # noqa: PLR2004
        assert list(generated_files.current(irregular_panels, _dirs(root))["outputs"]) == [
            "Irregular Panels.zip"
        ]

    def test_a_picture_of_the_maintainer_s_own_is_a_source_where_there_is_a_folder_of_them(
        self, tmp_path: Path
    ) -> None:
        own = generated_files.own_picture_sources
        choices = "Zippo = zippo.png\nSharky = 9/1/1 with gone.jpg\nAnnie = 19/094/6"
        folder = tmp_path / "Character Tiles"
        names = ["Character Tiles/gone.jpg", "Character Tiles/zippo.png"]
        assert own(choices, folder) == dict.fromkeys(names, generated_files.UNCHECKED)

        write_tree(folder, {"zippo.png": b"z"})
        found = own(choices, folder)
        assert found == {
            "Character Tiles/gone.jpg": "missing",
            "Character Tiles/zippo.png": file_hash(folder / "zippo.png"),
        }

    def test_the_documents_pages_are_their_folders_page_files(self, tmp_path: Path) -> None:
        root = write_tree(
            tmp_path / "reader",
            {"how-to/page-1.jpg": b"1", "how-to/notes.txt": b"x", "intro/page-1.jpg": b"1"},
        )
        by_name = {s.name: s for s in GENERATED_SETS}

        how_to = by_name[generated_files.HOW_TO].outputs(_dirs(root))
        intro = by_name[generated_files.INTRODUCTION].outputs(_dirs(root))

        assert [path.name for path in how_to] == ["page-1.jpg"]
        assert [path.parent.name for path in intro] == ["intro"]

    def test_the_icons_are_made_from_their_sources_and_found_where_the_app_reads_them(
        self, tmp_path: Path
    ) -> None:
        root = write_tree(
            tmp_path,
            {
                "Reader Icons/ActionBar Icons/icon-power.png": b"power",
                "Reader Icons/ActionBar Icons/icon-next-orig.png": b"not an icon the app reads",
                "Various/icon-eye-open.png": b"eye",
                "Various/empty-page.jpg": b"not an icon",
            },
        )
        by_name = {generated.name: generated for generated in GENERATED_SETS}
        icons = by_name[generated_files.ICONS]

        found = generated_files.current(icons, _dirs(root))

        assert set(found["outputs"]) == {"icon-power.png", "icon-eye-open.png"}
        assert "assets/reader-icon-sources/icon-power.svg" in found["sources"]
        assert generated_files.MISSING not in found["sources"].values()

    def test_the_atlas_outlines_are_in_the_repo_with_the_two_files_they_are_made_from(
        self, tmp_path: Path
    ) -> None:
        by_name = {generated.name: generated for generated in GENERATED_SETS}
        outlines = by_name[generated_files.ATLAS_OUTLINES]

        found = generated_files.current(outlines, _dirs(tmp_path))

        assert list(found["outputs"]) == ["atlas_outlines.dat"]
        assert sorted(found["sources"]) == [
            "scripts/generate_atlas_outlines.py",
            "src/barks-reader/src/barks_reader/core/atlas_outlines.py",
        ]
        assert generated_files.MISSING not in found["sources"].values()

    def test_the_atlas_outlines_in_the_repo_are_the_ones_recorded(self, tmp_path: Path) -> None:
        # Every other set is in Reader Files and is checked by the corpus validator, where
        # the data is. This one is whole in the repo, so a change to its script or its
        # form that is not followed by making and recording it fails here, on any machine.
        by_name = {generated.name: generated for generated in GENERATED_SETS}
        outlines = by_name[generated_files.ATLAS_OUTLINES]

        assert stale_reasons(load_record(), _dirs(tmp_path), (outlines,)) == []

    def test_outlines_that_are_not_there_are_no_file_to_record(self, tmp_path: Path) -> None:
        by_name = {generated.name: generated for generated in GENERATED_SETS}
        outlines = by_name[generated_files.ATLAS_OUTLINES]

        with patch.object(generated_files, "OUTLINES_FILE", tmp_path / "none.dat"):
            assert outlines.outputs(_dirs(tmp_path)) == []

    def test_the_reader_files_folder_is_the_one_the_icons_folder_is_in(
        self, tmp_path: Path
    ) -> None:
        assert (
            generated_files.dirs_from(_AppPaths(tmp_path)).reader_files == tmp_path / "Reader Files"
        )

    def test_the_censorship_fixes_are_made_from_the_csv_the_table_s_code_and_the_stylesheet(
        self, tmp_path: Path
    ) -> None:
        (fixes,) = [s for s in GENERATED_SETS if s.name == generated_files.CENSORSHIP_FIXES]
        dirs = _dirs(write_tree(tmp_path, {"censorship-fixes/page-1.jpg": b"one"}))

        sources = fixes.sources(dirs)

        assert "src/barks-fantagraphics/data/censorship-fixes.csv" in sources
        assert "scripts/censorship_table.py" in sources
        assert "scripts/censorship-style.css" in sources
        assert any(name.endswith("Carl Barks Script.ttf") for name in sources)
        assert generated_files.MISSING not in sources.values()
        assert fixes.outputs(dirs) == [tmp_path / "censorship-fixes" / "page-1.jpg"]

    def test_the_essay_is_made_from_its_text_the_stylesheet_and_two_backgrounds(
        self, tmp_path: Path
    ) -> None:
        (essay,) = [s for s in GENERATED_SETS if s.name == generated_files.WHY_UNCENSORED]
        dirs = _dirs(write_tree(tmp_path, {"why-uncensored/page-1.jpg": b"one"}))

        sources = essay.sources(dirs)

        assert "docs/why-uncensored.md" in sources
        assert "scripts/why-uncensored-style.css" in sources
        assert "docs/why-uncensored-backgrounds/page-2.jpg" in sources
        assert generated_files.MISSING not in sources.values()
        assert essay.outputs(dirs) == [tmp_path / "why-uncensored" / "page-1.jpg"]

    def test_an_article_is_made_from_its_text_and_ini_and_found_among_its_volume_s_fixes(
        self, tmp_path: Path
    ) -> None:
        article = generated_files.ARTICLES[0]
        (article_set,) = [s for s in GENERATED_SETS if s.name == article.name]
        write_tree(tmp_path, {"266.jpg": b"intro", "260.jpg": b"one", "259.jpg": b"not its"})

        with (
            patch.object(generated_files, "article_pages_dir", return_value=tmp_path),
            patch.object(
                generated_files,
                "article_page_names",
                return_value=["266.jpg", "260.jpg", "261.jpg"],
            ),
        ):
            outputs = article_set.outputs(_dirs(tmp_path))
            here = article_set.outputs_are_here()
        sources = article_set.sources(_dirs(tmp_path))

        assert outputs == [tmp_path / "266.jpg", tmp_path / "260.jpg"]
        assert here
        assert "docs/articles/rich-tommaso-on-coloring-barks.md" in sources
        assert "docs/articles/rich-tommaso-portrait.jpg" in sources
        assert "scripts/rich-tommaso-style.css" in sources
        assert any(name.endswith("Rich Tommaso - On Coloring Barks.ini") for name in sources)
        assert generated_files.MISSING not in sources.values()

    def test_an_article_s_files_are_not_here_on_a_machine_with_no_fixes(
        self, tmp_path: Path
    ) -> None:
        (article_set,) = [s for s in GENERATED_SETS if s.name == generated_files.ARTICLES[0].name]

        with patch.object(generated_files, "article_pages_dir", return_value=tmp_path / "gone"):
            assert not article_set.outputs_are_here()

    def test_every_set_committed_as_recorded_names_sources_that_exist(self) -> None:
        """A record made on one machine must be checkable on another: no absolute paths."""
        for name, entry in load_record().items():
            for source in entry["sources"]:
                assert not source.startswith("/"), f"{name}: {source}"


class TestMain:
    def test_list_names_the_sets(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert generated_files.main(["--list"]) == 0

        out = capsys.readouterr().out
        assert [line.split(":")[0] for line in out.splitlines()] == [s.name for s in GENERATED_SETS]

    def test_a_stale_set_is_printed_and_fails(
        self, dirs: ReaderDirs, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with (
            patch.object(generated_files, "reader_dirs", return_value=dirs),
            patch.object(generated_files, "load_record", return_value={}),
        ):
            assert generated_files.main([]) == 1

        assert "not in generated-files.json" in capsys.readouterr().out

    def test_nothing_stale_passes(
        self, dirs: ReaderDirs, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with (
            patch.object(generated_files, "reader_dirs", return_value=dirs),
            patch.object(generated_files, "stale_reasons", return_value=[]),
        ):
            assert generated_files.main([]) == 0

        assert "are as recorded" in capsys.readouterr().out

    def test_record_reports_a_bad_name_and_fails(
        self, dirs: ReaderDirs, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with patch.object(generated_files, "reader_dirs", return_value=dirs):
            assert generated_files.main(["--record", "nope"]) == 1

        assert "No such generated set" in capsys.readouterr().err

    def test_record_writes_and_says_to_commit(
        self, tmp_path: Path, dirs: ReaderDirs, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with (
            patch.object(generated_files, "reader_dirs", return_value=dirs),
            patch.object(generated_files, "record_sets", return_value=["how-to"]) as record,
        ):
            assert generated_files.main(["--record", "how-to"]) == 0

        record.assert_called_once_with(["how-to"], dirs)
        assert "commit it" in capsys.readouterr().out
        assert not (tmp_path / "generated-files.json").exists()
