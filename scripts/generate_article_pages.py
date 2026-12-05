#!/usr/bin/env python
# ruff: noqa: T201

"""Generate the pages of an appendix article from its markdown in ``docs/articles``.

Usage:
    uv run scripts/generate_article_pages.py rich-tommaso
    uv run scripts/generate_article_pages.py rich-tommaso --install

The markdown is laid out as the how-to's pages are (``generate_how_to_pages.py``,
whose renderer this uses) and each page written as a JPEG of the stylesheet's page
size: the finished pages, with no word-processor or image-editor step. The stylesheet
draws the paper too, so there is no art to lay the text over.

The pages are named as the article's ini file in ``data/story-titles`` lists them
(``266.jpg``, then ``260.jpg`` to ``265.jpg``): the text's first page is the first
listed. The text must take exactly as many pages as are listed; more or fewer is an
error and nothing is written. Change the text, the stylesheet or the ini's list.

The default output directory is ``docs/article-pages/NAME`` (gitignored), to look at.
``--install`` writes into the volume's directory of fixes instead, over the pages
there, which is where the comic build reads them. After that, rebuild the article's
comic, then ``uv run scripts/generated_files.py --record NAME`` and commit the record:
the corpus validator reports the pages as stale from the moment the markdown, the
stylesheet or a picture changes until that is done.

All styling lives in the article's stylesheet (``scripts/rich-tommaso-style.css``).
The articles there are, and how to add one: ``scripts/article_pages.py``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from article_pages import (
    ARTICLES,
    Article,
    article_named,
    article_page_names,
    article_pages_dir,
)
from generate_how_to_pages import render_page_images

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_ROOT = REPO_ROOT / "docs" / "article-pages"

_JPEG_QUALITY = 92


class ArticlePagesError(Exception):
    """The article cannot be made into its pages."""


def build_pages(article: Article, page_names: list[str], output_dir: Path) -> list[Path]:
    """Render an article's markdown to one finished JPEG per page, named as listed.

    Args:
        article: The article: its markdown (whose directory is the base URL, so the
            pictures beside it resolve), its stylesheet and its language.
        page_names: The file name of each page, in reading order.
        output_dir: Directory to write the pages into (created if absent). Its other
            files are left alone.

    Returns:
        The written paths, in reading order.

    Raises:
        ArticlePagesError: If the text does not take exactly as many pages as there
            are names. Nothing is written.

    """
    pages = render_page_images(article.md, article.css, article.language)
    if len(pages) != len(page_names):
        msg = (
            f"The text takes {len(pages)} pages and the article's ini file lists"
            f" {len(page_names)} ({', '.join(page_names)}): change the text, the"
            " stylesheet or the list."
        )
        raise ArticlePagesError(msg)

    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, page in zip(page_names, pages, strict=True):
        out_path = output_dir / name
        # The stylesheet paints the whole page, so nothing shows through to drop.
        page.convert("RGB").save(out_path, quality=_JPEG_QUALITY)
        written.append(out_path)
    return written


def output_dir_for(article: Article, output_dir: Path | None, *, install: bool) -> Path:
    """Return where an article's pages are to be written.

    Args:
        article: The article.
        output_dir: A directory named on the command line, if one was.
        install: Whether to write over the pages the comic build reads.

    Returns:
        The named directory, else the volume's directory of fixes when installing,
        else the article's own directory under ``docs/article-pages``.

    Raises:
        ArticlePagesError: If both a directory and ``install`` are given, or the
            directory of fixes to install into is not on this machine.

    """
    if install and output_dir is not None:
        msg = "Give --output-dir or --install, not both."
        raise ArticlePagesError(msg)
    if output_dir is not None:
        return output_dir
    if not install:
        return DEFAULT_OUTPUT_ROOT / article.name
    pages_dir = article_pages_dir(article)
    if not pages_dir.is_dir():
        msg = f'The directory to install into is not there: "{pages_dir}".'
        raise ArticlePagesError(msg)
    return pages_dir


app = typer.Typer(add_completion=False)


@app.command()
def main(
    name: Annotated[
        str, typer.Argument(help=f"The article: {', '.join(a.name for a in ARTICLES)}.")
    ],
    output_dir: Annotated[
        Path | None,
        typer.Option(help="Directory to write the pages into, in place of the default."),
    ] = None,
    install: Annotated[
        bool,
        typer.Option("--install", help="Write over the pages in the volume's fixes directory."),
    ] = False,
) -> None:
    """Generate an article's pages from its markdown, as JPEGs."""
    try:
        article = article_named(name)
    except KeyError as error:
        typer.echo(error.args[0], err=True)
        raise typer.Exit(1) from error
    for path in (article.md, article.css):
        if not path.is_file():
            typer.echo(f"File not found: {path}", err=True)
            raise typer.Exit(1)

    try:
        target = output_dir_for(article, output_dir, install=install)
        written = build_pages(article, article_page_names(article), target)
    except ArticlePagesError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error
    print(f"Wrote {len(written)} page(s) to {target}:")
    for path in written:
        print(f"  {path.name}")


if __name__ == "__main__":
    app()
