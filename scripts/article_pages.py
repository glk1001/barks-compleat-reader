"""The appendix articles whose pages are generated, and where each page goes.

An article the Reader shows as a comic (``NON_COMIC_TITLES``) is built from pages in
its volume's directory of fixes (``Fantagraphics-fixes-and-additions``), which its ini
file in ``data/story-titles`` lists. For the articles named here those pages are made
from markdown in ``docs/articles`` by ``generate_article_pages.py``, and
``generated_files.py`` records them, so they are reported stale when the text changes.

The ini's ``[pages]`` is the one list of an article's pages: the text's first page is
written as the first page listed and so on, and a text that takes more or fewer pages
than are listed is an error, never another file. Kept apart from the generator so that
the record's check need not import WeasyPrint, which only a Linux machine is sure to
have.

To generate another article, write its markdown and stylesheet and add it to
``ARTICLES``.
"""

from __future__ import annotations

from configparser import ConfigParser
from dataclasses import dataclass
from pathlib import Path

from barks_fantagraphics.comics_database import ComicsDatabase

REPO_ROOT = Path(__file__).resolve().parent.parent
_ARTICLES_DIR = REPO_ROOT / "docs" / "articles"
_SCRIPTS_DIR = REPO_ROOT / "scripts"
_PAGE_EXTENSION = ".jpg"
# The other keys of an ini's [pages] section.
_NOT_PAGES = frozenset({"solo_pages"})


@dataclass(frozen=True, slots=True)
class Article:
    """One generated article: its name here, its story title, and what it is made from."""

    name: str
    story_title: str
    md: Path
    css: Path
    language: str  # decides where the words are hyphenated


ARTICLES: tuple[Article, ...] = (
    Article(
        "rich-tommaso",
        "Rich Tommaso - On Coloring Barks",
        _ARTICLES_DIR / "rich-tommaso-on-coloring-barks.md",
        _SCRIPTS_DIR / "rich-tommaso-style.css",
        "en-US",
    ),
)


def article_named(name: str) -> Article:
    """Return the article of this name.

    Raises:
        KeyError: There is no such article; the message names the ones there are.

    """
    for article in ARTICLES:
        if article.name == name:
            return article
    msg = f"No such article: {name} (there are: {', '.join(a.name for a in ARTICLES)})."
    raise KeyError(msg)


def page_numbers(ini_text: str) -> list[str]:
    """Return the pages an ini's ``[pages]`` section lists, in its order.

    Args:
        ini_text: The content of a story's ini file.

    Returns:
        Each page's number as written (``266``), a range (``260-265``) opened out.

    """
    config = ConfigParser()
    config.read_string(ini_text)
    numbers: list[str] = []
    for key in config["pages"]:
        if key in _NOT_PAGES:
            continue
        first, _, last = key.partition("-")
        if not last:
            numbers.append(first)
            continue
        numbers += [f"{number:0{len(first)}d}" for number in range(int(first), int(last) + 1)]
    return numbers


def article_ini(article: Article) -> Path:
    """Return the article's ini file, which lists its pages."""
    return ComicsDatabase(for_building_comics=False).get_ini_file(article.story_title)


def article_pages_dir(article: Article) -> Path:
    """Return the directory the article's pages are in, which a machine may lack."""
    database = ComicsDatabase(for_building_comics=False)
    volume = database.get_fanta_volume_int(article.story_title)
    return database.get_fantagraphics_fixes_volume_image_dir(volume)


def article_page_names(article: Article) -> list[str]:
    """Return the file name of each of the article's pages, in reading order."""
    ini_text = article_ini(article).read_text(encoding="utf-8")
    return [number + _PAGE_EXTENSION for number in page_numbers(ini_text)]
