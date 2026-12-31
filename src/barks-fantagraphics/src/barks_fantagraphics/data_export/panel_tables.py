"""The tables of panels: their boxes, what is in them, and how likely a model thought it.

What someone looked at and settled is in `panel_tags`, and a model's scores are in
`panel_scores`, so that a guess is never taken for a fact.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from barks_fantagraphics.comics_consts import BARKS_ROOT_DIR
from barks_fantagraphics.comics_database import ComicsDatabase
from barks_fantagraphics.panel_boxes import PanelBox, TitlePanelBoxes

from .errors import ExportError
from .page_files import iter_page_files, read_json
from .page_tables import IMAGE, PAGE_REFERENCE, VOLUME
from .schema import Column, Reference, Release, Rights, Row, SqlType, Table

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

# `barks-ocr-panel-tags` and `barks-ocr-panel-things` in barks-ocr write it.
PANEL_TAGS_DIR: Final = BARKS_ROOT_DIR / "Fantagraphics-restored-panel-tags"

# The model scored every panel for every thing, over a million times, and nearly all of the
# lower scores are for things that are not there.
LOWEST_SCORE: Final = 0.1

# Enough for a tenth of a pixel.
_FRACTION_DIGITS: Final = 5

# Who gave a label, by what the tag files call them. A "folder" is of panels picked out by hand.
_LABELLED_BY: Final = {"human": "a person", "folder": "a person", "claude": "a model"}

PANEL: Final = Column("panel", "The panel's number on the page, from 1", SqlType.INTEGER)
PANEL_REFERENCE: Final = Reference(("volume", "image", "panel"), "panels")


def _get_share_of_box(box: PanelBox) -> float:
    """Return how much of its box a panel fills, by the area inside its outline."""
    if box.outline is None:
        return 1.0
    next_points = (*box.outline[1:], box.outline[0])
    twice_area = sum(
        x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(box.outline, next_points, strict=True)
    )
    # An outline is drawn on the outermost pixels, so it is a pixel less each way than the box.
    return round(min(abs(twice_area) / 2 / ((box.w - 1) * (box.h - 1)), 1.0), 2)


def _get_panel_rows() -> list[Row]:
    comics_database = ComicsDatabase(for_building_comics=False)
    reader = TitlePanelBoxes(comics_database)
    rows: list[Row] = []
    for volume, image, file in iter_page_files(
        "panels", comics_database.get_fantagraphics_panel_segments_volume_dir, ".json"
    ):
        page = reader.get_panel_boxes(file, image)
        rows.extend(
            {
                "volume": volume,
                "image": image,
                "panel": box.panel_num,
                "x": box.x0,
                "y": box.y0,
                "width": box.w,
                "height": box.h,
                "x_fraction": round(box.x0 / page.page_width, _FRACTION_DIGITS),
                "y_fraction": round(box.y0 / page.page_height, _FRACTION_DIGITS),
                "width_fraction": round(box.w / page.page_width, _FRACTION_DIGITS),
                "height_fraction": round(box.h / page.page_height, _FRACTION_DIGITS),
                "share_of_box": _get_share_of_box(box),
            }
            for box in page.panel_boxes
        )
    return rows


def _get_tags_volume_dir(volume: int) -> Path:
    return PANEL_TAGS_DIR / ComicsDatabase.get_fantagraphics_volume_title(volume)


def _iter_tagged_panels() -> Iterator[tuple[Row, dict[str, Any]]]:
    """Yield each tagged panel's key and its tags.

    The tags have the box they were made for, which must still be the panel's: after a page's
    panels are renumbered, they would be some other panel's.
    """
    boxes = {
        (row["volume"], row["image"], row["panel"]): [
            row["x"],
            row["y"],
            row["width"],
            row["height"],
        ]
        for row in _get_panel_rows()
    }
    for volume, image, file in iter_page_files("panel tags", _get_tags_volume_dir, ".json"):
        for panel in read_json(file)["panels"]:
            number = panel["index"]
            if boxes.get((volume, image, number)) != panel["box"]:
                msg = f'Panel {number} is not where it was when it was tagged in "{file}".'
                raise ExportError(msg)
            yield {"volume": volume, "image": image, "panel": number}, panel["tags"]


def _get_panel_tag_rows() -> list[Row]:
    rows: list[Row] = []
    for key, tags in _iter_tagged_panels():
        silhouette = tags.get("silhouette", {})
        if silhouette.get("label") is not None:
            rows.append(
                {
                    **key,
                    "tag": "silhouette",
                    "label": silhouette["label"],
                    "labelled_by": _LABELLED_BY[silhouette["source"]],
                }
            )
        rows.extend(
            # Only the review page writes these, for the person at it.
            {**key, "tag": tag, "label": label, "labelled_by": "a person"}
            for tag, label in tags.get("things", {}).get("labels", {}).items()
        )
    return rows


def _get_panel_score_rows() -> list[Row]:
    rows: list[Row] = []
    for key, tags in _iter_tagged_panels():
        silhouette = tags.get("silhouette", {})
        things = tags.get("things", {})
        scores = [("silhouette", silhouette.get("jev_score"), silhouette.get("jev_model"))]
        scores += [
            (tag, score, things["jev_model"]) for tag, score in things.get("jev", {}).items()
        ]
        rows.extend(
            {**key, "tag": tag, "score": score, "model": model}
            for tag, score, model in scores
            if score is not None and score >= LOWEST_SCORE
        )
    return rows


PANELS: Final = Table(
    name="panels",
    about="A panel of a page, as the box round it on our scan",
    columns=(
        VOLUME,
        IMAGE,
        PANEL,
        Column("x", "Its left edge, in pixels", SqlType.INTEGER),
        Column("y", "Its top edge, in pixels from the top of the page", SqlType.INTEGER),
        Column("width", "In pixels", SqlType.INTEGER),
        Column("height", "In pixels", SqlType.INTEGER),
        Column("x_fraction", "Its left edge, as a fraction of the page's width", SqlType.REAL),
        Column("y_fraction", "Its top edge, as a fraction of the page's height", SqlType.REAL),
        Column("width_fraction", "As a fraction of the page's width", SqlType.REAL),
        Column("height_fraction", "As a fraction of the page's height", SqlType.REAL),
        Column(
            "share_of_box",
            "How much of the box the panel fills: 1, or less for a slanted or L-shaped one",
            SqlType.REAL,
        ),
    ),
    key=("volume", "image", "panel"),
    rights=Rights(
        source="Fantagraphics-restored-panel-segments, found by program and corrected by hand",
        credit="",
        rights="Our own work",
        release=Release.PUBLIC,
    ),
    get_rows=_get_panel_rows,
    references=(PAGE_REFERENCE,),
)

PANEL_TAGS: Final = Table(
    name="panel_tags",
    about="Whether a panel shows a thing, where someone has looked; most have not been looked at",
    columns=(
        VOLUME,
        IMAGE,
        PANEL,
        Column("tag", "The thing: car, gun, silhouette; these are not the tags of `tags`"),
        Column("label", "yes, no or unsure"),
        Column("labelled_by", "a person or a model"),
    ),
    key=("volume", "image", "panel", "tag"),
    rights=Rights(
        source="Fantagraphics-restored-panel-tags: our own review, panel by panel",
        credit="",
        rights="Our own work",
        release=Release.PUBLIC,
    ),
    get_rows=_get_panel_tag_rows,
    references=(PANEL_REFERENCE,),
)

PANEL_SCORES: Final = Table(
    name="panel_scores",
    about=(
        f"How likely a model thought it that a panel shows a thing: a guess, from {LOWEST_SCORE}; "
        "a lower one is left out"
    ),
    columns=(
        VOLUME,
        IMAGE,
        PANEL,
        Column("tag", "The thing, as in panel_tags"),
        Column(
            "score",
            "From 0 to 1; each thing has its own score at which to believe it",
            SqlType.REAL,
        ),
        Column("model", "The model, with its version"),
    ),
    key=("volume", "image", "panel", "tag"),
    rights=Rights(
        source="Fantagraphics-restored-panel-tags: the answers of TypeSafe's Jev",
        credit="TypeSafe",
        rights="A model's answers to our own questions",
        release=Release.PRIVATE,
        why="The terms of the model are to be read",
    ),
    get_rows=_get_panel_score_rows,
    references=(PANEL_REFERENCE,),
)
