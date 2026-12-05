"""Tests for where the censorship fixes' backgrounds are found: by name, in page order."""

from __future__ import annotations

from typing import TYPE_CHECKING

from page_backgrounds import CENSORSHIP_BACKGROUNDS_DIR, numbered_backgrounds
from script_test_helpers import write_tree

if TYPE_CHECKING:
    from pathlib import Path


class TestNumberedBackgrounds:
    def test_they_are_in_page_order_not_the_order_of_their_names(self, tmp_path: Path) -> None:
        names = [f"page-{number}.jpg" for number in range(1, 11)]
        root = write_tree(tmp_path / "art", dict.fromkeys(names, b"art"))

        assert numbered_backgrounds(root) == [root / name for name in names]

    def test_a_number_left_out_is_named_all_the_same(self, tmp_path: Path) -> None:
        root = write_tree(tmp_path / "art", {"page-1.jpg": b"art", "page-3.jpg": b"art"})

        found = numbered_backgrounds(root)

        assert found == [root / "page-1.jpg", root / "page-2.jpg", root / "page-3.jpg"]
        assert not found[1].exists()

    def test_other_files_are_not_backgrounds(self, tmp_path: Path) -> None:
        others = {
            "page-2.xcf": b"x",
            "page-two.jpg": b"x",
            "old-page-3.jpg": b"x",
            "notes.txt": b"x",
        }
        root = write_tree(tmp_path / "art", {"page-1.jpg": b"art", **others})

        assert numbered_backgrounds(root) == [root / "page-1.jpg"]

    def test_a_directory_that_is_empty_or_not_there_has_none(self, tmp_path: Path) -> None:
        (tmp_path / "empty").mkdir()

        assert numbered_backgrounds(tmp_path / "empty") == []
        assert numbered_backgrounds(tmp_path / "gone") == []

    def test_the_repo_s_are_there(self) -> None:
        found = numbered_backgrounds(CENSORSHIP_BACKGROUNDS_DIR)

        assert found
        assert all(path.is_file() for path in found)
