"""The article generator: markdown to the pages its ini file lists.

WeasyPrint needs system libraries (Pango) that a Windows or macOS machine may not
have, and pypdfium2 is installed on Linux alone (``pyproject.toml``), where the
articles are only ever generated: without either the module is skipped.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from article_pages import Article
from PIL import Image

try:
    import generate_article_pages as generator
except (ImportError, OSError) as error:  # pypdfium2 absent, or WeasyPrint's libraries
    pytest.skip(f"The article generator cannot be imported: {error}", allow_module_level=True)

if TYPE_CHECKING:
    from pathlib import Path

PAGE_SIZE = (200, 300)
RED = (255, 0, 0)
JPEG_DRIFT = 6  # how far a JPEG's pixel may be from the colour it was saved as
PAGE_CSS = (
    "@page { size: 200px 300px; margin: 20px; background: #ff0000; }\n"
    "body { font-size: 12px; }\nh1 { break-before: page; }\n"
)
TWO_PAGES = "One.\n\n# Two\n"


def _article(tmp_path: Path, markdown: str = TWO_PAGES) -> Article:
    md_path = tmp_path / "article.md"
    md_path.write_text(markdown, encoding="utf-8")
    css_path = tmp_path / "style.css"
    css_path.write_text(PAGE_CSS, encoding="utf-8")
    return Article("sample", "Sample - An Article", md_path, css_path, "en-US")


class TestBuildPages:
    def test_each_page_is_written_under_its_listed_name_on_the_stylesheet_s_paper(
        self, tmp_path: Path
    ) -> None:
        out = tmp_path / "out"

        written = generator.build_pages(_article(tmp_path), ["266.jpg", "260.jpg"], out)

        assert written == [out / "266.jpg", out / "260.jpg"]
        for path in written:
            with Image.open(path) as page:
                assert page.size == PAGE_SIZE
                pixel = page.convert("RGB").getpixel((2, 2))
            assert isinstance(pixel, tuple)
            assert all(abs(got - want) <= JPEG_DRIFT for got, want in zip(pixel, RED, strict=True))

    def test_the_directory_s_other_files_are_left_alone(self, tmp_path: Path) -> None:
        out = tmp_path / "out"
        out.mkdir()
        (out / "259.jpg").write_bytes(b"another story's page")

        generator.build_pages(_article(tmp_path), ["266.jpg", "260.jpg"], out)

        assert (out / "259.jpg").read_bytes() == b"another story's page"

    @pytest.mark.parametrize("names", [["266.jpg"], ["266.jpg", "260.jpg", "261.jpg"]])
    def test_more_or_fewer_pages_than_are_listed_is_refused_and_nothing_is_written(
        self, tmp_path: Path, names: list[str]
    ) -> None:
        out = tmp_path / "out"

        with pytest.raises(
            generator.ArticlePagesError, match=f"takes 2 pages .* lists {len(names)}"
        ):
            generator.build_pages(_article(tmp_path), names, out)

        assert not out.exists()


class TestOutputDir:
    def test_with_nothing_said_it_is_the_article_s_own_under_the_scratch_root(
        self, tmp_path: Path
    ) -> None:
        target = generator.output_dir_for(_article(tmp_path), None, install=False)

        assert target == generator.DEFAULT_OUTPUT_ROOT / "sample"

    def test_a_named_directory_is_used(self, tmp_path: Path) -> None:
        named = tmp_path / "named"

        assert generator.output_dir_for(_article(tmp_path), named, install=False) == named

    def test_installing_writes_where_the_comic_build_reads(self, tmp_path: Path) -> None:
        with patch.object(generator, "article_pages_dir", return_value=tmp_path):
            assert generator.output_dir_for(_article(tmp_path), None, install=True) == tmp_path

    def test_installing_where_there_are_no_fixes_is_refused(self, tmp_path: Path) -> None:
        with (
            patch.object(generator, "article_pages_dir", return_value=tmp_path / "gone"),
            pytest.raises(generator.ArticlePagesError, match="not there"),
        ):
            generator.output_dir_for(_article(tmp_path), None, install=True)

    def test_installing_into_a_named_directory_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(generator.ArticlePagesError, match="not both"):
            generator.output_dir_for(_article(tmp_path), tmp_path, install=True)


class TestCommand:
    def test_it_says_what_it_wrote(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with (
            patch.object(generator, "article_named", return_value=_article(tmp_path)),
            patch.object(generator, "article_page_names", return_value=["266.jpg", "260.jpg"]),
        ):
            generator.main("sample", tmp_path / "out")

        out = capsys.readouterr().out.splitlines()
        assert out == [f"Wrote 2 page(s) to {tmp_path / 'out'}:", "  266.jpg", "  260.jpg"]

    def test_a_name_that_is_no_article_s_is_reported_and_exits_1(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(generator.typer.Exit) as exit_info:
            generator.main("nope")

        assert exit_info.value.exit_code == 1
        assert "No such article: nope" in capsys.readouterr().err

    def test_a_refusal_is_reported_and_exits_1(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with (
            patch.object(generator, "article_named", return_value=_article(tmp_path)),
            patch.object(generator, "article_page_names", return_value=["266.jpg"]),
            pytest.raises(generator.typer.Exit) as exit_info,
        ):
            generator.main("sample", tmp_path / "out")

        assert exit_info.value.exit_code == 1
        assert "takes 2 pages" in capsys.readouterr().err

    def test_a_missing_source_is_named_and_exits_1(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        article = _article(tmp_path)
        article.css.unlink()

        with (
            patch.object(generator, "article_named", return_value=article),
            pytest.raises(generator.typer.Exit) as exit_info,
        ):
            generator.main("sample", tmp_path / "out")

        assert exit_info.value.exit_code == 1
        assert f"File not found: {article.css}" in capsys.readouterr().err
