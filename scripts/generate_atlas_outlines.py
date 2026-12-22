#!/usr/bin/env python3
"""Make the atlas's outlines from Natural Earth's: the land in triangles, and the lines.

The atlas draws its maps from one file in the app, ``core/atlas_outlines.dat``, whose
form is in ``core/atlas_outlines.py``. This makes that file:

  uv run scripts/generate_atlas_outlines.py            # make the file
  uv run scripts/generate_atlas_outlines.py --check    # exit 1 unless the file holds what it makes

After making it, ``uv run scripts/generated_files.py --record atlas-outlines`` and commit
the record with the file. The file is held to this script and to the module that has its
form: change either and it is stale until both steps are done again.

The sources are six files of Natural Earth (public domain; naturalearthdata.com): the
land, the lakes and the borders between countries, each at 1:110 million for the map
of the world and at 1:50 million for the regions. They are not in the repo. They are
fetched once from the release named in ``RELEASE`` into ``build/atlas-sources``, and
each is held to the hash in ``SOURCES``, so the same outlines are made on any machine.
The file's bytes may still differ from one machine to another, where zlib packs them
otherwise, so ``--check`` compares what the files hold.

What is done to them, for each of the two sets:

- A lake is taken out of the land, so the sea shows through it. The finer set keeps
  only its larger lakes, and of those only the ones wide enough to show water between
  their shores: a narrow one's ink closes over it, and it looks like a read pin.
- The land is cut into triangles by Kivy's ``Tesselator``. It gives every triangle
  three points of its own; here the points are rounded to hundredths of a degree and
  shared, and a triangle that rounding has flattened is dropped. The triangles' area
  is checked against the polygons' they were cut from.
- A coast or a lake's shore becomes a line, less the parts that only run along the
  edge of the map: the antimeridian, where the sources cut Siberia and Antarctica in
  two, and the pole.
- A border becomes a line as it is.

Kivy is imported only to cut the triangles, and then with no window, no log file and
no settings of its own, so this runs on a machine with no display.
"""

# cspell:ignore naturalearthdata

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

from barks_reader.core.atlas_outlines import (
    MAX_RUN_POINTS,
    OUTLINES_FILE,
    UNITS_PER_DEGREE,
    AtlasOutlines,
    OutlinesError,
    OutlineSet,
    TriangleRun,
    indices,
    load_outlines,
    pack_outlines,
    positions,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = REPO_ROOT / "build" / "atlas-sources"

RELEASE = "v5.1.2"
_RELEASE_URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{release}/geojson/{name}"
)
_FETCH_TIMEOUT_SECONDS = 120
_CHUNK = 1 << 20

# Each source and the SHA-256 of its bytes in the release.
SOURCES: dict[str, str] = {
    "ne_110m_land.geojson": "9e0729ee253ca7d7a5c4ae9395fb1902264c5377c52e224d13dd85010e2835d9",
    "ne_110m_lakes.geojson": "eb02ecc86c82004fccbf979058bfabbbd6c2d07968c7844d38eb1c9152d2ffc9",
    "ne_110m_admin_0_boundary_lines_land.geojson": (
        "d42479fd79552cca4eec7f85fcdca717a790d29ff06be7676f1af0568c6d3f7c"
    ),
    "ne_50m_land.geojson": "e874b27a51d146452be360cafb3cc50c86001074a67d534113e6534682f9826b",
    "ne_50m_lakes.geojson": "d350b75978b26fe839b797c2c529b2fb8f47fb3983c03f4964e36d5df9378a52",
    "ne_50m_admin_0_boundary_lines_land.geojson": (
        "2faac4f6b34386f3d21b6e018cf151f241f00e5c936d44dd17d7d9bfb147fa48"
    ),
}


@dataclass(frozen=True, slots=True)
class Detail:
    """One of the two sets: which sources it is made from and which lakes it keeps.

    Attributes:
        scale: The part of the sources' names that says how fine they are.
        least_lake: The smallest lake kept, in square degrees.
        least_lake_width: The narrowest lake kept, by `lake_width`, in degrees.

    """

    scale: str
    least_lake: float
    least_lake_width: float = 0.0


WORLD = Detail("110m", 0.0)
REGIONS = Detail("50m", 0.5, 0.2)

# How far the triangles' area may be from the polygons', as a part of it. Rounding to
# hundredths of a degree moves it by a few parts in a hundred thousand.
_AREA_TOLERANCE = 0.001
# A stretch of coast within this of the antimeridian or the pole at both ends is the
# edge of the map, not a coast.
_EDGE_MARGIN = 0.1
_HALF_TURN = 180.0
_POLE = 90.0

type Point = tuple[float, float]
type Ring = list[Point]
type Polygon = list[Ring]


class OutlinesBuildError(Exception):
    """The outlines cannot be made."""


def fetch_sources(sources_dir: Path = SOURCES_DIR) -> None:
    """Fetch each source the folder lacks, and hold every one to its hash.

    Args:
        sources_dir: Where the sources are kept; made if it is not there.

    Raises:
        OutlinesBuildError: A source cannot be fetched, or is not the file the hash
            was taken from.

    """
    sources_dir.mkdir(parents=True, exist_ok=True)
    for name, expected in SOURCES.items():
        path = sources_dir / name
        if not path.is_file():
            _fetch(_RELEASE_URL.format(release=RELEASE, name=name), path)
        found = _sha256(path)
        if found != expected:
            msg = (
                f"{path} is not the file of Natural Earth {RELEASE}: its hash is {found}, "
                f"not {expected}. Delete it to fetch it again."
            )
            raise OutlinesBuildError(msg)


def _fetch(url: str, path: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "atlas-outlines"})  # noqa: S310
    partial = path.with_name(path.name + ".part")
    try:
        with (
            urllib.request.urlopen(request, timeout=_FETCH_TIMEOUT_SECONDS) as response,  # noqa: S310
            partial.open("wb") as file,
        ):
            while chunk := response.read(_CHUNK):
                file.write(chunk)
    except (urllib.error.URLError, TimeoutError) as error:
        partial.unlink(missing_ok=True)
        msg = f"{url} cannot be fetched: {error}"
        raise OutlinesBuildError(msg) from error
    partial.replace(path)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def polygons_of(geojson: dict[str, Any]) -> list[Polygon]:
    """Return every polygon of a GeoJSON collection: an outer ring, then its holes."""
    found: list[Polygon] = []
    for kind, coordinates in _geometries(geojson):
        if kind == "Polygon":
            found.append(_polygon(coordinates))
        elif kind == "MultiPolygon":
            found.extend(_polygon(polygon) for polygon in coordinates)
    return found


def lines_of(geojson: dict[str, Any]) -> list[Ring]:
    """Return every line of a GeoJSON collection."""
    found: list[Ring] = []
    for kind, coordinates in _geometries(geojson):
        if kind == "LineString":
            found.append(_points(coordinates))
        elif kind == "MultiLineString":
            found.extend(_points(line) for line in coordinates)
    return found


def _geometries(geojson: dict[str, Any]) -> list[tuple[str, Any]]:
    geometries = (feature["geometry"] for feature in geojson["features"])
    return [(found["type"], found["coordinates"]) for found in geometries if found is not None]


def _polygon(rings: list[Any]) -> Polygon:
    return [_points(ring) for ring in rings]


def _points(coordinates: list[Any]) -> Ring:
    return [(float(point[0]), float(point[1])) for point in coordinates]


def signed_area(ring: Ring) -> float:
    """Return a closed ring's area in square degrees: above zero if it runs anticlockwise."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in pairwise(ring)) / 2


def polygon_area(polygon: Polygon) -> float:
    """Return a polygon's area in square degrees: its outer ring's less its holes'."""
    outer, *holes = (abs(signed_area(ring)) for ring in polygon)
    return outer - sum(holes)


def larger_lakes(lakes: list[Polygon], least: float) -> list[Polygon]:
    """Return the lakes whose outer ring is at least a given area, in square degrees."""
    return [lake for lake in lakes if abs(signed_area(lake[0])) >= least]


def lake_width(lake: Polygon) -> float:
    """Return about how far a lake's middle is from its shores, in degrees.

    Twice its area over the length of all its shores, its islands' too: what a long
    straight channel's half width would be. A lake of many arms is as narrow as they are.
    """
    shores = sum(math.dist(start, end) for ring in lake for start, end in pairwise(ring))
    return 2 * polygon_area(lake) / shores


def wider_lakes(lakes: list[Polygon], least: float) -> list[Polygon]:
    """Return the lakes that are at least a given width, by `lake_width`, in degrees."""
    return [lake for lake in lakes if lake_width(lake) >= least]


def contours(land: list[Polygon], lakes: list[Polygon]) -> list[list[float]]:
    """Return every ring as the cutter wants it, turned to say land or water.

    The cutter fills where the rings around a spot turn anticlockwise more often than
    clockwise. So the land's outer rings and the lakes' islands are turned
    anticlockwise, and the land's holes and the lakes clockwise: a lake takes its
    water out of the land around it and no more, wherever its shore strays.

    Returns:
        For each ring, across then up for each point, with the closing point left off.

    """
    turned: list[list[float]] = []
    for polygons, outer_is_land in ((land, True), (lakes, False)):
        for polygon in polygons:
            for place, ring in enumerate(polygon):
                is_land = outer_is_land if place == 0 else not outer_is_land
                as_wanted = ring if (signed_area(ring) > 0) == is_land else ring[::-1]
                turned.append([value for point in as_wanted[:-1] for value in point])
    return turned


def cut_into_triangles(rings: list[list[float]]) -> list[float]:
    """Cut the land the rings enclose into triangles, with Kivy's cutter.

    Args:
        rings: What `contours` returns.

    Returns:
        Six numbers to a triangle: across then up for each of its three points.

    Raises:
        OutlinesBuildError: The cutter gave up.

    """
    for name in ("KIVY_NO_ARGS", "KIVY_NO_CONSOLELOG", "KIVY_NO_FILELOG", "KIVY_NO_CONFIG"):
        os.environ.setdefault(name, "1")
    from kivy.graphics.tesselator import (  # noqa: PLC0415  # ty: ignore[import-not-found]
        TYPE_POLYGONS,
        WINDING_POSITIVE,
        Tesselator,
    )

    cutter = Tesselator()
    for ring in rings:
        cutter.add_contour(ring)
    if not cutter.tesselate(WINDING_POSITIVE, TYPE_POLYGONS, 3):
        msg = "Kivy's Tesselator could not cut the land into triangles."
        raise OutlinesBuildError(msg)
    triangles: list[float] = []
    for vertices, places in cutter.meshes:
        # A vertex is four numbers: across, up, and two for a texture, not wanted.
        for place in places:
            triangles.extend(vertices[place * 4 : place * 4 + 2])
    return triangles


def rounded(value: float) -> int:
    """Return degrees as whole hundredths of a degree."""
    return round(value * UNITS_PER_DEGREE)


def shared_runs(triangles: list[float], most_points: int = MAX_RUN_POINTS) -> list[TriangleRun]:
    """Round triangles to the outlines' positions and share the points they have in common.

    A triangle whose points rounding has brought onto one line has no area left and is
    dropped. A new run is begun when the next triangle would take one past the points
    a run may have.

    Args:
        triangles: Six numbers to a triangle, as `cut_into_triangles` returns.
        most_points: The most points in a run; the form's own limit, unless a test
            wants short runs.

    """
    runs: list[TriangleRun] = []
    places: dict[tuple[int, int], int] = {}
    points: list[int] = []
    named: list[int] = []

    def end_run() -> None:
        if named:
            runs.append(TriangleRun(positions(points), indices(named)))

    for at in range(0, len(triangles), 6):
        corners = [
            (rounded(triangles[at + side]), rounded(triangles[at + side + 1])) for side in (0, 2, 4)
        ]
        if not _triangle_area(corners):
            continue
        if len(places) + sum(corner not in places for corner in set(corners)) > most_points:
            end_run()
            places, points, named = {}, [], []
        for corner in corners:
            if corner not in places:
                places[corner] = len(places)
                points.extend(corner)
            named.append(places[corner])
    end_run()
    return runs


def _triangle_area(corners: list[tuple[int, int]]) -> float:
    (ax, ay), (bx, by), (cx, cy) = corners
    return abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2


def runs_area(runs: list[TriangleRun]) -> float:
    """Return the area of every triangle in the runs, in square degrees."""
    total = 0.0
    for run in runs:
        points = list(zip(run.points[0::2], run.points[1::2], strict=True))
        named = run.triangles
        for at in range(0, len(named), 3):
            total += _triangle_area([points[named[at + side]] for side in range(3)])
    return total / UNITS_PER_DEGREE**2


def coast_lines(polygons: list[Polygon]) -> list[list[int]]:
    """Return the polygons' rings as lines, less the stretches along the map's edge.

    Returns:
        For each line, longitude then latitude of each point in hundredths of a degree.

    """
    lines: list[list[int]] = []
    for polygon in polygons:
        for ring in polygon:
            stretch: Ring = []
            for start, end in pairwise(ring):
                if _is_map_edge(start, end):
                    _add_line(lines, stretch)
                    stretch = []
                else:
                    if not stretch:
                        stretch.append(start)
                    stretch.append(end)
            _add_line(lines, stretch)
    return lines


def border_lines(borders: list[Ring]) -> list[list[int]]:
    """Return borders as lines in the outlines' positions."""
    lines: list[list[int]] = []
    for border in borders:
        _add_line(lines, border)
    return lines


def _is_map_edge(start: Point, end: Point) -> bool:
    for axis, limit in ((0, _HALF_TURN), (1, _POLE)):
        inside = limit - _EDGE_MARGIN
        if min(start[axis], end[axis]) > inside or max(start[axis], end[axis]) < -inside:
            return True
    return False


def _add_line(lines: list[list[int]], points: Ring) -> None:
    """Add a line in the outlines' positions, unless rounding leaves it under two points."""
    line: list[int] = []
    for point in points:
        position = [rounded(point[0]), rounded(point[1])]
        if line[-2:] != position:
            line.extend(position)
    if len(line) > 2:  # noqa: PLR2004
        lines.append(line)


def build_set(detail: Detail, sources_dir: Path) -> OutlineSet:
    """Make one set of outlines from its three sources.

    Args:
        detail: Which set.
        sources_dir: The folder `fetch_sources` filled.

    Raises:
        OutlinesBuildError: The triangles do not cover the land they were cut from.

    """
    land = polygons_of(_source(sources_dir, f"ne_{detail.scale}_land.geojson"))
    lakes = wider_lakes(
        larger_lakes(
            polygons_of(_source(sources_dir, f"ne_{detail.scale}_lakes.geojson")),
            detail.least_lake,
        ),
        detail.least_lake_width,
    )
    borders = lines_of(
        _source(sources_dir, f"ne_{detail.scale}_admin_0_boundary_lines_land.geojson")
    )
    runs = shared_runs(cut_into_triangles(contours(land, lakes)))
    wanted = sum(map(polygon_area, land)) - sum(map(polygon_area, lakes))
    found = runs_area(runs)
    if abs(found - wanted) > _AREA_TOLERANCE * wanted:
        msg = (
            f"The {detail.scale} triangles cover {found:.1f} square degrees; "
            f"the land less its lakes is {wanted:.1f}."
        )
        raise OutlinesBuildError(msg)
    return OutlineSet(
        tuple(runs),
        tuple(positions(line) for line in coast_lines([*land, *lakes])),
        tuple(positions(line) for line in border_lines(borders)),
    )


def _source(sources_dir: Path, name: str) -> dict[str, Any]:
    return json.loads((sources_dir / name).read_text(encoding="utf-8"))


def build_outlines(sources_dir: Path = SOURCES_DIR) -> AtlasOutlines:
    """Make both sets of outlines from the sources in a folder."""
    return AtlasOutlines(build_set(WORLD, sources_dir), build_set(REGIONS, sources_dir))


def describe(outlines: AtlasOutlines) -> list[str]:
    """Return a line for each set, saying how much is in it."""
    lines: list[str] = []
    for name, outline_set in (("world", outlines.world), ("regions", outlines.regions)):
        triangles = sum(len(run.triangles) // 3 for run in outline_set.land)
        points = sum(len(run.points) // 2 for run in outline_set.land)
        coast = sum(len(line) // 2 for line in outline_set.coasts)
        border = sum(len(line) // 2 for line in outline_set.borders)
        lines.append(
            f"{name}: {triangles} triangles on {points} points in {len(outline_set.land)} run(s); "
            f"{len(outline_set.coasts)} coasts of {coast} points; "
            f"{len(outline_set.borders)} borders of {border} points"
        )
    return lines


def _holds(path: Path, outlines: AtlasOutlines) -> bool:
    """Say whether a file holds these outlines, however its bytes are packed."""
    try:
        return load_outlines(path) == outlines
    except OutlinesError:
        return False


def main(argv: list[str] | None = None) -> int:
    """Make the outlines' file, or check it; return the exit status."""
    parser = argparse.ArgumentParser(description="Make the atlas's outlines from Natural Earth.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="write nothing: exit 1 unless the file holds the outlines this would make",
    )
    parser.add_argument(
        "--sources-dir",
        type=Path,
        default=SOURCES_DIR,
        help="where the sources are kept, and fetched to if not there (default: %(default)s)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTLINES_FILE,
        help="the file to make or check (default: the app's own)",
    )
    args = parser.parse_args(argv)

    try:
        fetch_sources(args.sources_dir)
        outlines = build_outlines(args.sources_dir)
    except OutlinesBuildError as error:
        print(error, file=sys.stderr)  # noqa: T201
        return 1
    for line in describe(outlines):
        print(line)  # noqa: T201

    if args.check:
        if not _holds(args.output, outlines):
            print(f"{args.output} does not hold the outlines this makes.", file=sys.stderr)  # noqa: T201
            return 1
        print(f"{args.output} holds the outlines this makes.")  # noqa: T201
        return 0
    packed = pack_outlines(outlines)
    args.output.write_bytes(packed)
    print(f"Wrote {len(packed)} bytes to {args.output}.")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
