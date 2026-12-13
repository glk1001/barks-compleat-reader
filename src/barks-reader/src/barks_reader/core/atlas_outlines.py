"""The atlas's outlines: the land as triangles, the coasts and the borders as lines.

The atlas draws a comic-book map: flat land on a dotted sea, with a heavy ink line
along every coast. Its outlines are Natural Earth's, cut into triangles ahead of time
by ``scripts/generate_atlas_outlines.py`` and kept in the file beside this module, so
that the app only reads and draws them: cutting a polygon into triangles uses a part
of Kivy the packaged app has never needed.

There are two sets in the file. The world is drawn from the coarse one; a region is
drawn from the finer one, which at world size would be a speckle of islands.

A position is a longitude and a latitude in hundredths of a degree, about a kilometer,
as two 16-bit integers. The land is in runs of triangles: each run has its own points
and indexes them with 16-bit numbers, three to a triangle, so no run has more points
than such a number can name. A lake is a hole in the land. A coast (a lake's shore is
one too) and a border are lines: runs of points.

The file is a line of text that names the form and its version, and then the rest
through zlib. In the rest every number is little-endian, and each set, the world's
first, is:

- the number of runs; then for each run its number of points, its number of
  triangles, its points and its triangles;
- the number of coasts, the number of points in each, and all their points;
- the borders, as the coasts are.

Counts are 32-bit. The form is written and read here and nowhere else, so the script
that makes the file cannot drift from the app that reads it.
"""

from __future__ import annotations

import struct
import zlib
from array import array
from dataclasses import dataclass
from pathlib import Path

OUTLINES_FILE = Path(__file__).with_suffix(".dat")

UNITS_PER_DEGREE = 100
# The most points a run of triangles may have: what a 16-bit index can tell apart,
# less one, which is also the most Kivy puts in one mesh.
MAX_RUN_POINTS = 65_535

_FORM = b"barks atlas outlines 1\n"
_COUNT = struct.Struct("<I")
_POSITION_CODE = "h"
_INDEX_CODE = "H"
_COUNT_CODE = "I"
_LEAST_LINE_POINTS = 2
_ZLIB_LEVEL = 9


class OutlinesError(Exception):
    """The outlines are not in the form this module reads and writes."""


@dataclass(frozen=True, slots=True)
class TriangleRun:
    """Some of the land's triangles, with the points they share.

    Attributes:
        points: Longitude then latitude of each point, in hundredths of a degree.
        triangles: Three numbers to a triangle, each the place of a point in `points`.

    """

    points: array[int]
    triangles: array[int]


@dataclass(frozen=True, slots=True)
class OutlineSet:
    """The outlines at one level of detail.

    Attributes:
        land: The land less its lakes, as triangles.
        coasts: The sea's coasts and the lakes' shores: for each line, longitude then
            latitude of each of its points, in hundredths of a degree.
        borders: The borders between countries, as the coasts are.

    """

    land: tuple[TriangleRun, ...]
    coasts: tuple[array[int], ...]
    borders: tuple[array[int], ...]


@dataclass(frozen=True, slots=True)
class AtlasOutlines:
    """Both sets of outlines.

    Attributes:
        world: The coarse set, for the map of the world.
        regions: The finer set, for the map of a region.

    """

    world: OutlineSet
    regions: OutlineSet


def positions(values: list[int]) -> array[int]:
    """Return positions in the form the outlines keep them.

    Args:
        values: Longitude then latitude of each point, in hundredths of a degree.

    """
    return array(_POSITION_CODE, values)


def indices(values: list[int]) -> array[int]:
    """Return a run's triangles in the form the outlines keep them.

    Args:
        values: Three numbers to a triangle, each the place of one of the run's points.

    """
    return array(_INDEX_CODE, values)


def load_outlines(path: Path = OUTLINES_FILE) -> AtlasOutlines:
    """Read the outlines from their file.

    Args:
        path: The file; the one the app ships unless a test names another.

    Raises:
        OutlinesError: The file is not there, or is not in the form `pack_outlines`
            writes.

    """
    try:
        data = path.read_bytes()
    except OSError as error:
        msg = f"The atlas's outlines cannot be read: {error}"
        raise OutlinesError(msg) from error
    return unpack_outlines(data)


def pack_outlines(outlines: AtlasOutlines) -> bytes:
    """Return the outlines as the bytes of their file.

    On one machine the same outlines always give the same bytes. Another machine's
    zlib may pack them otherwise (Windows' does), so two files are compared by what
    they hold (`unpack_outlines`), and only the file in the repo is held to a hash.

    Raises:
        OutlinesError: A run has too many points for its triangles to name them, a
            triangle names a point its run has not got, or a list is not whole
            positions, whole triangles or a line of two points at least.

    """
    parts: list[bytes] = []
    for outline_set in (outlines.world, outlines.regions):
        parts.append(_COUNT.pack(len(outline_set.land)))
        for run in outline_set.land:
            _check_run(run)
            parts.append(_COUNT.pack(len(run.points) // 2))
            parts.append(_COUNT.pack(len(run.triangles) // 3))
            parts.append(_packed(_POSITION_CODE, run.points))
            parts.append(_packed(_INDEX_CODE, run.triangles))
        for lines in (outline_set.coasts, outline_set.borders):
            for line in lines:
                _check_line(line)
            parts.append(_COUNT.pack(len(lines)))
            parts.append(_packed(_COUNT_CODE, [len(line) // 2 for line in lines]))
            parts.extend(_packed(_POSITION_CODE, line) for line in lines)
    return _FORM + zlib.compress(b"".join(parts), _ZLIB_LEVEL)


def unpack_outlines(data: bytes) -> AtlasOutlines:
    """Return the outlines that the bytes of a file hold.

    Raises:
        OutlinesError: The bytes are not what `pack_outlines` writes: another form or
            version, cut short, with something after the end, or with a triangle that
            names a point its run has not got.

    """
    if not data.startswith(_FORM):
        msg = "The atlas's outlines are in a form this version of the app does not read."
        raise OutlinesError(msg)
    try:
        reader = _Reader(zlib.decompress(data[len(_FORM) :]))
    except zlib.error as error:
        msg = f"The atlas's outlines are damaged: {error}"
        raise OutlinesError(msg) from error
    world = _read_set(reader)
    regions = _read_set(reader)
    reader.expect_the_end()
    return AtlasOutlines(world, regions)


def _packed(code: str, values: array[int] | list[int]) -> bytes:
    return struct.pack(f"<{len(values)}{code}", *values)


def _check_run(run: TriangleRun) -> None:
    point_count, odd = divmod(len(run.points), 2)
    if odd:
        msg = "A run's points are not whole positions."
        raise OutlinesError(msg)
    if point_count > MAX_RUN_POINTS:
        msg = f"A run has {point_count} points: its triangles can name {MAX_RUN_POINTS}."
        raise OutlinesError(msg)
    if len(run.triangles) % 3:
        msg = "A run's triangles are not whole triangles."
        raise OutlinesError(msg)
    _check_triangles(run.triangles, point_count)


def _check_triangles(triangles: array[int], point_count: int) -> None:
    if triangles and max(triangles) >= point_count:
        msg = f"A triangle names point {max(triangles)} of a run of {point_count}."
        raise OutlinesError(msg)


def _check_line(line: array[int]) -> None:
    if len(line) % 2 or len(line) < _LEAST_LINE_POINTS * 2:
        msg = "A line is not two whole positions at least."
        raise OutlinesError(msg)


class _Reader:
    """The unpacked bytes of a file, read from the front."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        self._at = 0

    def count(self) -> int:
        return self.numbers(_COUNT_CODE, 1)[0]

    def numbers(self, code: str, count: int) -> array[int]:
        form = struct.Struct(f"<{count}{code}")
        if self._at + form.size > len(self._data):
            msg = "The atlas's outlines are cut short."
            raise OutlinesError(msg)
        values = array(code, form.unpack_from(self._data, self._at))
        self._at += form.size
        return values

    def expect_the_end(self) -> None:
        if self._at != len(self._data):
            msg = "The atlas's outlines have something after their end."
            raise OutlinesError(msg)


def _read_set(reader: _Reader) -> OutlineSet:
    land: list[TriangleRun] = []
    for _ in range(reader.count()):
        point_count = reader.count()
        triangle_count = reader.count()
        points = reader.numbers(_POSITION_CODE, point_count * 2)
        triangles = reader.numbers(_INDEX_CODE, triangle_count * 3)
        _check_triangles(triangles, point_count)
        land.append(TriangleRun(points, triangles))
    return OutlineSet(tuple(land), _read_lines(reader), _read_lines(reader))


def _read_lines(reader: _Reader) -> tuple[array[int], ...]:
    lengths = reader.numbers(_COUNT_CODE, reader.count())
    return tuple(reader.numbers(_POSITION_CODE, length * 2) for length in lengths)
