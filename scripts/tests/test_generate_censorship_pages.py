"""The censorship-fixes generator: the CSV to page images over their backgrounds.

WeasyPrint needs system libraries (Pango) that a Windows or macOS machine may not
have, and pypdfium2 is installed on Linux alone (``pyproject.toml``), where the
document is only ever generated: without either the module is skipped.
"""

from __future__ import annotations

import csv
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from barks_fantagraphics.censorship_fixes import CENSORSHIP_FIXES_HEADER, read_censorship_fixes
from censorship_table import document_html, table_sections
from PIL import Image

try:
    import generate_censorship_pages as generator
except (ImportError, OSError) as error:  # pypdfium2 absent, or WeasyPrint's libraries
    pytest.skip(f"The generator cannot be imported: {error}", allow_module_level=True)

if TYPE_CHECKING:
    from pathlib import Path

PAGE_SIZE = (400, 300)
# A page this small holds the title, a heading and a few rows; the rest run over.
PAGE_CSS = (
    "@page { size: 400px 300px; margin: 10px; }\nbody { font-size: 10px; margin: 0; }\n"
    "h1, h2, p { font-size: 10px; margin: 0; }\ntable { width: 100%; }\n"
    "td { padding: 2px; }\ntr { break-inside: avoid; }\n"
    "tr.page-start { break-before: page; }\nsection.new-page { break-before: page; }\n"
)
ROWS = 40


def _csv(tmp_path: Path, rows: int = ROWS, errors: int = 0) -> Path:
    """Write a CSV of `rows` censorship fixes on one page of one story, then `errors` errors."""
    path = tmp_path / "fixes.csv"
    with path.open("w", newline="", encoding="utf-8") as opened:
        writer = csv.writer(opened, quoting=csv.QUOTE_ALL)
        writer.writerow(CENSORSHIP_FIXES_HEADER)
        for number in range(rows + errors):
            kind = "censorship" if number < rows else "error"
            writer.writerow(
                ["7", "033", "20", "20", str(number + 1), "Lost in the Andes!", kind, "from", "to"]
            )
    return path


def _css(tmp_path: Path) -> Path:
    path = tmp_path / "style.css"
    path.write_text(PAGE_CSS, encoding="utf-8")
    return path


def _background(tmp_path: Path) -> Path:
    path = tmp_path / "background.png"
    Image.new("RGB", PAGE_SIZE, (0, 0, 255)).save(path)
    return path


class TestLayOutPages:
    def test_every_page_starts_with_a_row_marked_to_be_written_in_full(
        self, tmp_path: Path
    ) -> None:
        sections = table_sections(read_censorship_fixes(_csv(tmp_path)))

        document, page_starts = generator.lay_out_pages(sections, _css(tmp_path))

        assert len(document.pages) > 2  # noqa: PLR2004
        assert len(page_starts) == len(document.pages) - 1
        assert page_starts == sorted(page_starts)
        html = document_html(sections, page_starts)
        for start in page_starts:
            assert f'<tr id="row-{start}" class="page-start"><td class="volume">7</td>' in html

    def test_a_table_that_starts_a_page_is_not_counted_as_a_break_within_one(
        self, tmp_path: Path
    ) -> None:
        sections = table_sections(read_censorship_fixes(_csv(tmp_path, rows=2, errors=2)))

        document, page_starts = generator.lay_out_pages(sections, _css(tmp_path))

        assert len(document.pages) == 2  # noqa: PLR2004
        assert page_starts == []


class TestBuildPages:
    def test_each_page_is_a_jpeg_of_the_page_size_over_its_background(self, tmp_path: Path) -> None:
        background = _background(tmp_path)
        out = tmp_path / "out"

        written = generator.build_pages(
            _csv(tmp_path, rows=2, errors=2), _css(tmp_path), [background, background], out
        )

        assert written == [out / "page-1.jpg", out / "page-2.jpg"]
        for path in written:
            with Image.open(path) as page:
                assert page.size == PAGE_SIZE
                red, green, blue = page.convert("RGB").getpixel((395, 295))  # ty: ignore[not-iterable]
            assert (red, green) < (10, 10)
            assert blue > 240  # noqa: PLR2004

    def test_more_pages_than_backgrounds_is_refused(self, tmp_path: Path) -> None:
        refusal = "takes 2 pages and there are 1 backgrounds: add the next page-N.jpg to docs/"
        with pytest.raises(generator.HowToPagesError, match=refusal):
            generator.build_pages(
                _csv(tmp_path, rows=2, errors=2),
                _css(tmp_path),
                [_background(tmp_path)],
                tmp_path / "out",
            )

        assert not (tmp_path / "out").exists()


class TestCommand:
    def test_it_says_what_it_wrote(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        out = tmp_path / "out"

        generator.main(_csv(tmp_path, rows=2), _css(tmp_path), out, [_background(tmp_path)])

        assert capsys.readouterr().out.splitlines() == [
            f"Wrote 1 page(s) to {out}:",
            "  page-1.jpg",
        ]

    def test_with_no_background_named_the_repo_s_are_used(self, tmp_path: Path) -> None:
        csv_path, css_path = _csv(tmp_path, rows=2), _css(tmp_path)
        in_repo = [_background(tmp_path)]

        with (
            patch.object(generator, "numbered_backgrounds", return_value=in_repo) as numbered,
            patch.object(generator, "build_pages", return_value=[]) as build,
        ):
            generator.main(csv_path, css_path, tmp_path / "out")

        numbered.assert_called_once_with(generator.CENSORSHIP_BACKGROUNDS_DIR)
        build.assert_called_once_with(csv_path, css_path, in_repo, tmp_path / "out")

    def test_a_missing_stylesheet_is_named_and_exits_1(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(generator.typer.Exit) as exit_info:
            generator.main(_csv(tmp_path), tmp_path / "gone.css", tmp_path / "out")

        assert exit_info.value.exit_code == 1
        assert "CSS file not found" in capsys.readouterr().err

    def test_a_csv_that_cannot_be_read_is_reported_and_exits_1(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(generator.typer.Exit) as exit_info:
            generator.main(tmp_path / "gone.csv", _css(tmp_path), tmp_path / "out")

        assert exit_info.value.exit_code == 1
        assert capsys.readouterr().err.strip()
