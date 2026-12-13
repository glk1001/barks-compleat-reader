"""Tests for the atlas's outlines: their form, and the file the app ships."""

# cspell:ignore typecode

from __future__ import annotations

import zlib
from itertools import pairwise
from typing import TYPE_CHECKING

import pytest
from barks_reader.core import atlas_outlines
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
    unpack_outlines,
)

if TYPE_CHECKING:
    from array import array
    from pathlib import Path

FORM = b"barks atlas outlines 1\n"

# A square of land, ten degrees a side, as two triangles; the far corners of the
# globe are in it to show that a position's whole range survives the file.
SQUARE = TriangleRun(
    positions([0, 0, 1000, 0, 1000, 1000, 0, 1000, -18000, -9000, 18000, 9000]),
    indices([0, 1, 2, 0, 2, 3, 3, 4, 5]),
)
COAST = positions([0, 0, 1000, 0, 1000, 1000, 0, 1000, 0, 0])
BORDER = positions([500, 0, 500, 1000])


def _set(*runs: TriangleRun, coasts: int = 1, borders: int = 1) -> OutlineSet:
    return OutlineSet(tuple(runs), (COAST,) * coasts, (BORDER,) * borders)


def _outlines() -> AtlasOutlines:
    return AtlasOutlines(_set(SQUARE), _set(SQUARE, SQUARE, coasts=2, borders=0))


def _body(data: bytes) -> bytes:
    return zlib.decompress(data[len(FORM) :])


def _file_of(body: bytes) -> bytes:
    return FORM + zlib.compress(body)


class TestTheForm:
    def test_what_is_packed_is_what_is_unpacked(self) -> None:
        outlines = _outlines()

        assert unpack_outlines(pack_outlines(outlines)) == outlines

    def test_the_file_opens_with_a_line_naming_the_form_and_its_version(self) -> None:
        assert pack_outlines(_outlines()).startswith(FORM)

    def test_the_same_outlines_always_pack_to_the_same_bytes(self) -> None:
        assert pack_outlines(_outlines()) == pack_outlines(_outlines())

    def test_the_numbers_are_little_endian_whatever_the_machine(self) -> None:
        body = _body(pack_outlines(AtlasOutlines(_set(SQUARE), _set())))

        # One run, of six points and three triangles; its first point is at 0, 0 and its
        # second ten degrees east: 1000 is e8 03 with the small end first.
        assert body[:12] == bytes([1, 0, 0, 0, 6, 0, 0, 0, 3, 0, 0, 0])
        assert body[12:18] == bytes([0, 0, 0, 0, 0xE8, 0x03])

    def test_a_set_with_nothing_in_it_packs_and_unpacks(self) -> None:
        empty = AtlasOutlines(OutlineSet((), (), ()), OutlineSet((), (), ()))

        assert unpack_outlines(pack_outlines(empty)) == empty

    def test_positions_and_triangles_come_back_as_the_kinds_they_went_in(self) -> None:
        found = unpack_outlines(pack_outlines(_outlines())).world

        assert found.land[0].points.typecode == SQUARE.points.typecode == "h"
        assert found.land[0].triangles.typecode == SQUARE.triangles.typecode == "H"
        assert found.coasts[0].typecode == "h"

    def test_a_position_is_a_hundredth_of_a_degree(self) -> None:
        assert UNITS_PER_DEGREE == 100  # noqa: PLR2004


class TestWhatPackingRefuses:
    @pytest.mark.parametrize(
        ("run", "complaint"),
        [
            (TriangleRun(positions([0, 0, 5]), indices([])), "not whole positions"),
            (TriangleRun(positions([0, 0, 5, 5]), indices([0, 1])), "not whole triangles"),
            (TriangleRun(positions([0, 0, 5, 5, 9, 0]), indices([0, 1, 3])), "names point 3"),
            (
                TriangleRun(positions([0, 0] * (MAX_RUN_POINTS + 1)), indices([])),
                f"{MAX_RUN_POINTS + 1} points",
            ),
        ],
    )
    def test_a_run_that_cannot_be_drawn(self, run: TriangleRun, complaint: str) -> None:
        with pytest.raises(OutlinesError, match=complaint):
            pack_outlines(AtlasOutlines(_set(run), _set()))

    def test_a_run_may_have_as_many_points_as_its_triangles_can_name(self) -> None:
        full = TriangleRun(positions([0, 0] * MAX_RUN_POINTS), indices([0, 1, MAX_RUN_POINTS - 1]))

        found = unpack_outlines(pack_outlines(AtlasOutlines(_set(full), _set())))

        assert found.world.land[0] == full

    @pytest.mark.parametrize("line", [[], [0, 0], [0, 0, 5], [0, 0, 5, 5, 9]])
    def test_a_line_of_less_than_two_whole_positions(self, line: list[int]) -> None:
        coasts = OutlineSet((), (positions(line),), ())
        borders = OutlineSet((), (), (positions(line),))

        with pytest.raises(OutlinesError, match="two whole positions"):
            pack_outlines(AtlasOutlines(coasts, _set()))
        with pytest.raises(OutlinesError, match="two whole positions"):
            pack_outlines(AtlasOutlines(_set(), borders))


class TestWhatUnpackingRefuses:
    def test_another_form(self) -> None:
        with pytest.raises(OutlinesError, match="does not read"):
            unpack_outlines(b"barks atlas outlines 2\n" + pack_outlines(_outlines())[len(FORM) :])

    def test_no_bytes_at_all(self) -> None:
        with pytest.raises(OutlinesError, match="does not read"):
            unpack_outlines(b"")

    def test_a_damaged_file(self) -> None:
        with pytest.raises(OutlinesError, match="damaged"):
            unpack_outlines(FORM + b"not zlib at all")

    @pytest.mark.parametrize("kept", [0, 3, 4, 11, 20, -1])
    def test_a_file_cut_short(self, kept: int) -> None:
        body = _body(pack_outlines(_outlines()))

        with pytest.raises(OutlinesError, match="cut short"):
            unpack_outlines(_file_of(body[:kept]))

    def test_something_after_the_end(self) -> None:
        body = _body(pack_outlines(_outlines()))

        with pytest.raises(OutlinesError, match="after their end"):
            unpack_outlines(_file_of(body + b"\0"))

    def test_a_triangle_naming_a_point_its_run_has_not_got(self) -> None:
        run = TriangleRun(positions([0, 0, 5, 5, 9, 0]), indices([0, 1, 2]))
        body = bytearray(_body(pack_outlines(AtlasOutlines(_set(run), _set()))))
        # The run's triangles follow its three counts and its six coordinates.
        triangles_at = 12 + 6 * 2
        body[triangles_at] = 3

        with pytest.raises(OutlinesError, match="names point 3 of a run of 3"):
            unpack_outlines(_file_of(bytes(body)))


class TestLoading:
    def test_a_file_is_read_whole(self, tmp_path: Path) -> None:
        path = tmp_path / "outlines.dat"
        path.write_bytes(pack_outlines(_outlines()))

        assert load_outlines(path) == _outlines()

    def test_a_file_that_is_not_there(self, tmp_path: Path) -> None:
        with pytest.raises(OutlinesError, match="cannot be read"):
            load_outlines(tmp_path / "none.dat")


def _triangles(outline_set: OutlineSet) -> list[tuple[int, int, int, int, int, int]]:
    found = []
    for run in outline_set.land:
        points, named = run.points, run.triangles
        for at in range(0, len(named), 3):
            a, b, c = named[at] * 2, named[at + 1] * 2, named[at + 2] * 2
            found.append(
                (points[a], points[a + 1], points[b], points[b + 1], points[c], points[c + 1])
            )
    return found


def _area(triangles: list[tuple[int, int, int, int, int, int]]) -> float:
    """Return the triangles' area in square degrees."""
    doubled = sum(
        abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) for ax, ay, bx, by, cx, cy in triangles
    )
    return doubled / 2 / UNITS_PER_DEGREE**2


def _is_land(
    triangles: list[tuple[int, int, int, int, int, int]], longitude: float, latitude: float
) -> bool:
    x, y = longitude * UNITS_PER_DEGREE, latitude * UNITS_PER_DEGREE
    for ax, ay, bx, by, cx, cy in triangles:
        one = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        two = (cx - bx) * (y - by) - (cy - by) * (x - bx)
        three = (ax - cx) * (y - cy) - (ay - cy) * (x - cx)
        if (one >= 0 and two >= 0 and three >= 0) or (one <= 0 and two <= 0 and three <= 0):
            return True
    return False


def _line_points(lines: tuple[array[int], ...]) -> int:
    return sum(len(line) // 2 for line in lines)


@pytest.fixture(scope="module")
def shipped() -> AtlasOutlines:
    return load_outlines()


class TestTheShippedFile:
    def test_it_is_beside_the_module_under_a_name_the_build_takes_for_data(self) -> None:
        # The standalone build's packer leaves a .bin out of a package's data files.
        assert OUTLINES_FILE.with_suffix(".py").samefile(atlas_outlines.__file__)
        assert OUTLINES_FILE.suffix == ".dat"

    def test_packed_again_it_holds_what_it_held(self, shipped: AtlasOutlines) -> None:
        # Not the same bytes on every machine: Windows' zlib packs them otherwise.
        assert _body(pack_outlines(shipped)) == _body(OUTLINES_FILE.read_bytes())

    def test_the_regions_are_finer_than_the_world(self, shipped: AtlasOutlines) -> None:
        world, regions = shipped.world, shipped.regions

        assert 4_000 < len(_triangles(world)) < 8_000  # noqa: PLR2004
        assert 40_000 < len(_triangles(regions)) < 90_000  # noqa: PLR2004
        assert _line_points(regions.coasts) > 10 * _line_points(world.coasts)
        assert _line_points(regions.borders) > 5 * _line_points(world.borders)

    def test_both_sets_cover_the_same_land(self, shipped: AtlasOutlines) -> None:
        # Flat square degrees, Antarctica's width and all: a measure of the file, not
        # of the Earth. The finer set leaves its small lakes as land.
        world, regions = _area(_triangles(shipped.world)), _area(_triangles(shipped.regions))

        assert 21_000 < world < 21_800  # noqa: PLR2004
        assert regions == pytest.approx(world, rel=0.01)

    @pytest.mark.parametrize(
        ("place", "longitude", "latitude", "is_land"),
        [
            ("the middle of Australia", 134.0, -25.0, True),
            ("Kansas", -98.0, 38.5, True),
            ("the Sahara", 10.0, 23.0, True),
            ("Antarctica", 60.0, -80.0, True),
            ("Siberia, east of the antimeridian's cut", 179.0, 67.5, True),
            ("the Pacific", -140.0, 0.0, False),
            ("the Atlantic", -35.0, 30.0, False),
            ("the North Pole", 0.0, 89.5, False),
            ("Lake Superior", -87.5, 47.7, False),
            ("the Caspian Sea", 51.0, 42.0, False),
            ("Lake Victoria", 33.0, -1.0, False),
        ],
    )
    def test_land_is_land_and_water_is_not(
        self, shipped: AtlasOutlines, place: str, longitude: float, latitude: float, is_land: bool
    ) -> None:
        for outline_set in (shipped.world, shipped.regions):
            assert _is_land(_triangles(outline_set), longitude, latitude) is is_land, place

    def test_every_position_is_on_the_globe(self, shipped: AtlasOutlines) -> None:
        for outline_set in (shipped.world, shipped.regions):
            lists = [run.points for run in outline_set.land]
            lists += [*outline_set.coasts, *outline_set.borders]
            for points in lists:
                assert max(map(abs, points[0::2])) <= 180 * UNITS_PER_DEGREE
                assert max(map(abs, points[1::2])) <= 90 * UNITS_PER_DEGREE

    def test_no_coast_runs_along_the_antimeridian(self, shipped: AtlasOutlines) -> None:
        # The sources cut Siberia, Fiji and Antarctica in two there: the cut is the edge
        # of the world's map, and in the South Seas' map it is no coast at all.
        edge = 180 * UNITS_PER_DEGREE
        for outline_set in (shipped.world, shipped.regions):
            for coast in outline_set.coasts:
                longitudes = coast[0::2]
                along = [
                    abs(start) == edge and abs(end) == edge for start, end in pairwise(longitudes)
                ]
                assert not any(along)
