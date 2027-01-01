"""The ``barks`` command."""

from __future__ import annotations

import json
import shutil
import subprocess
from contextlib import contextmanager
from typing import TYPE_CHECKING, Annotated, Any, Final

import typer
from intspan import intspan
from loguru import logger

from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.fanta_comics_info import FIRST_VOLUME_NUMBER, LAST_VOLUME_NUMBER

from . import facts, text_output

if TYPE_CHECKING:
    from collections.abc import Generator

# Each opens an image and leaves it open. The first that is installed is used.
_VIEWERS: Final = ("loupe", "xdg-open")

app = typer.Typer(
    help="Look up Barks's titles and their pages.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
)

JsonOption = Annotated[bool, typer.Option("--json", help="Print JSON, for a program to read.")]
VolumeOption = Annotated[
    str, typer.Option("--volume", help='Only what is in these volumes: "7" or "7-9,12".')
]


def _print_json(answer: object) -> None:
    typer.echo(json.dumps(answer, ensure_ascii=False, indent=2))


@contextmanager
def _saying_what_is_not_found() -> Generator[None]:
    try:
        yield
    except facts.NotFoundError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error


def _get_numbers(option: str, text: str) -> list[int]:
    try:
        return list(intspan(text))
    except ValueError as error:
        msg = f'{option} takes numbers such as "7" or "7-9,12", not "{text}".'
        raise typer.BadParameter(msg) from error


def _check_volumes(volumes: list[int]) -> list[int]:
    for volume in volumes:
        if not FIRST_VOLUME_NUMBER <= volume <= LAST_VOLUME_NUMBER:
            known = f"{FIRST_VOLUME_NUMBER} to {LAST_VOLUME_NUMBER}"
            msg = f"There is no volume {volume}: they are {known}."
            raise typer.BadParameter(msg)
    return volumes


@app.command()
def find(
    text: Annotated[
        str, typer.Argument(help='Words of a title, an issue such as "CS 104", or "covers".')
    ],
    as_json: JsonOption = False,
) -> None:
    """List the titles a text finds, as the Reader's title search does."""
    titles = facts.find_titles(text)
    if as_json:
        _print_json(titles)
    if not titles:
        message = facts.get_not_found_message(
            f'No title has "{text}".', facts.get_near_titles(text)
        )
        typer.echo(message, err=True)
        raise typer.Exit(1)
    if not as_json:
        typer.echo(text_output.get_titles_text(titles))


@app.command()
def title(
    title_text: Annotated[
        str, typer.Argument(metavar="TITLE", help="The title, or words that only it has.")
    ],
    as_json: JsonOption = False,
) -> None:
    """Say what is known of a title."""
    with _saying_what_is_not_found():
        answer = facts.get_title_facts(facts.resolve_title(title_text))
    if as_json:
        _print_json(answer)
    else:
        typer.echo(text_output.get_title_text(answer))


def _get_page(where: str, page: str | None) -> dict[str, Any]:
    if not where.isdecimal():
        return facts.get_title_page(facts.resolve_title(where), page or "1")
    [volume] = _check_volumes([int(where)])
    if page is None or not page.isdecimal():
        msg = f"Which page of volume {volume}? Give the number of its scan."
        raise typer.BadParameter(msg)
    return facts.get_volume_page(volume, int(page))


def _open_image(image_file: str | None) -> None:
    if image_file is None:
        typer.echo("There is no image of it on this machine to open.", err=True)
        raise typer.Exit(1)
    viewer = next(filter(None, map(shutil.which, _VIEWERS)), None)
    if viewer is None:
        typer.echo(f"Nothing to open it with: none of {', '.join(_VIEWERS)} is here.", err=True)
        raise typer.Exit(1)
    subprocess.Popen(  # noqa: S603
        [viewer, image_file],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


@app.command()
def page(
    where: Annotated[
        str, typer.Argument(metavar="VOLUME|TITLE", help="A volume's number, or a title.")
    ],
    page_text: Annotated[
        str | None,
        typer.Argument(
            metavar="PAGE",
            help="The scan's number in the volume, or the title's page (its first if left out).",
        ),
    ] = None,
    open_it: Annotated[bool, typer.Option("--open", help="Show it in the image viewer.")] = False,
    as_json: JsonOption = False,
) -> None:
    """Say which page of which title a volume's page is, or where a title's page is."""
    with _saying_what_is_not_found():
        answer = _get_page(where, page_text)
    file = facts.get_page_image(ComicsDatabase(for_building_comics=False), answer)
    image_file = None if file is None else str(file)
    if as_json:
        _print_json(answer | {"image_file": image_file})
    else:
        typer.echo(text_output.get_page_text(answer, image_file))
    if open_it:
        _open_image(image_file)


@app.command("list")
def list_command(
    year: Annotated[
        str, typer.Option(help='Only what Barks handed in in these years: "1949" or "1949-1951".')
    ] = "",
    volume: VolumeOption = "",
    tag: Annotated[
        list[str] | None, typer.Option(help="Only what has this tag. Give it again for another.")
    ] = None,
    kind: Annotated[
        list[str] | None,
        typer.Option(help=f"Only this kind: {', '.join(facts.KINDS)}. Give it again for another."),
    ] = None,
    as_json: JsonOption = False,
) -> None:
    """List the titles of some years, volumes or tags, in the order Barks handed them in."""
    for name in kind or ():
        if name not in facts.KINDS:
            msg = f'--kind is one of {", ".join(facts.KINDS)}, not "{name}".'
            raise typer.BadParameter(msg)
    with _saying_what_is_not_found():
        titles = facts.list_titles(
            years=_get_numbers("--year", year),
            volumes=_check_volumes(_get_numbers("--volume", volume)),
            tags=tag or (),
            kinds=kind or (),
        )
    if as_json:
        _print_json(titles)
    elif titles:
        typer.echo(text_output.get_titles_text(titles))
    else:
        typer.echo("No title is all of that.")


@app.command()
def splashes(
    volume: VolumeOption = "",
    title_text: Annotated[str, typer.Option("--title", help="Only the pages of this title.")] = "",
    as_json: JsonOption = False,
) -> None:
    """List the splash pages, by volume and page."""
    volumes = _check_volumes(_get_numbers("--volume", volume))
    with _saying_what_is_not_found():
        only_title = facts.resolve_title(title_text) if title_text else None
    pages = facts.list_splashes(volumes=volumes, title=only_title)
    if as_json:
        _print_json(pages)
    elif pages:
        typer.echo(text_output.get_splashes_text(pages))
    else:
        typer.echo("There are no splash pages there.")


def main() -> None:
    """Run the command."""
    # It logs each story it looks up, many times over.
    logger.disable("barks_fantagraphics")
    app()
