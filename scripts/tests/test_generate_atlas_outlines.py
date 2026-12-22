"""Tests for the script that makes the atlas's outlines from Natural Earth's."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import urllib.error
import zlib
from io import BytesIO
from itertools import pairwise
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import generate_atlas_outlines
import pytest
from barks_reader.core.atlas_outlines import load_outlines
from generate_atlas_outlines import (
    REGIONS,
    WORLD,
    Detail,
    OutlinesBuildError,
    border_lines,
    build_outlines,
    build_set,
    coast_lines,
    contours,
    describe,
    fetch_sources,
    lake_width,
    larger_lakes,
    lines_of,
    main,
    polygon_area,
    polygons_of,
    rounded,
    runs_area,
    shared_runs,
    signed_area,
    wider_lakes,
)
from script_test_helpers import write_tree

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

type Ring = list[tuple[float, float]]


def _square(west: float, south: float, side: float) -> Ring:
    """Return a closed square, anticlockwise from its south-west corner."""
    east, north = west + side, south + side
    return [(west, south), (east, south), (east, north), (west, north), (west, south)]


LAND = _square(0, 0, 10)
LAKE = _square(2, 2, 2)
ISLAND = _square(2.5, 2.5, 1)


def _collection(*geometries: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "geometry": geometry} for geometry in geometries],
    }


def _polygons(*polygons: list[Ring]) -> dict[str, Any]:
    return _collection(*({"type": "Polygon", "coordinates": polygon} for polygon in polygons))


def _fan(rings: list[list[float]]) -> list[float]:
    """Stand in for Kivy's cutter: cut the first ring into a fan, and take it for convex."""
    ring = rings[0]
    corners = list(zip(ring[0::2], ring[1::2], strict=True))
    triangles: list[float] = []
    for second, third in pairwise(corners[1:]):
        triangles += [*corners[0], *second, *third]
    return triangles


def _sources(root: Path, lakes: tuple[list[Ring], ...] = ()) -> Path:
    """Write six small sources: a square of land ten degrees a side, and a border across it."""
    border = _collection({"type": "LineString", "coordinates": [[5, 0], [5, 10]]})
    files = {}
    for scale in ("110m", "50m"):
        files[f"ne_{scale}_land.geojson"] = json.dumps(_polygons([LAND]))
        files[f"ne_{scale}_lakes.geojson"] = json.dumps(_polygons(*lakes))
        files[f"ne_{scale}_admin_0_boundary_lines_land.geojson"] = json.dumps(border)
    return write_tree(root, files)


def _hashes_of(folder: Path) -> dict[str, str]:
    return {
        name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
        for name in generate_atlas_outlines.SOURCES
    }


@pytest.fixture
def sources(tmp_path: Path) -> Iterator[Path]:
    """Six small sources, with the script's hashes set to theirs and its cutter a stand-in."""
    folder = _sources(tmp_path / "sources")
    with (
        patch.object(generate_atlas_outlines, "SOURCES", _hashes_of(folder)),
        patch.object(generate_atlas_outlines, "cut_into_triangles", _fan),
    ):
        yield folder


class TestReadingTheSources:
    def test_a_polygon_is_its_outer_ring_and_then_its_holes(self) -> None:
        found = polygons_of(_polygons([LAND, LAKE]))

        assert found == [[LAND, LAKE]]

    def test_a_multipolygon_is_each_of_its_polygons(self) -> None:
        many = {"type": "MultiPolygon", "coordinates": [[LAND], [LAKE, ISLAND]]}

        assert polygons_of(_collection(many)) == [[LAND], [LAKE, ISLAND]]

    def test_a_line_and_each_line_of_a_multiline(self) -> None:
        one = {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}
        many = {"type": "MultiLineString", "coordinates": [[[2, 2], [3, 3]], [[4, 4], [5, 5]]]}

        assert lines_of(_collection(one, many)) == [
            [(0.0, 0.0), (1.0, 1.0)],
            [(2.0, 2.0), (3.0, 3.0)],
            [(4.0, 4.0), (5.0, 5.0)],
        ]

    def test_a_feature_with_no_geometry_and_one_of_another_kind_are_passed_over(self) -> None:
        point = {"type": "Point", "coordinates": [1, 2]}
        line = {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}
        collection = _collection(None, point, line, {"type": "Polygon", "coordinates": [LAND]})

        assert polygons_of(collection) == [[LAND]]
        assert lines_of(collection) == [[(0.0, 0.0), (1.0, 1.0)]]

    def test_a_height_after_a_position_is_left_off(self) -> None:
        line = {"type": "LineString", "coordinates": [[0, 0, 150], [1, 1, 200]]}

        assert lines_of(_collection(line)) == [[(0.0, 0.0), (1.0, 1.0)]]


class TestAreas:
    def test_a_ring_running_anticlockwise_has_an_area_above_zero(self) -> None:
        assert signed_area(LAND) == pytest.approx(100)
        assert signed_area(LAND[::-1]) == pytest.approx(-100)

    def test_a_polygon_is_its_outer_ring_less_its_holes_whichever_way_they_run(self) -> None:
        assert polygon_area([LAND, LAKE]) == pytest.approx(96)
        assert polygon_area([LAND[::-1], LAKE[::-1]]) == pytest.approx(96)

    def test_a_lake_is_kept_from_the_least_area_up(self) -> None:
        small, exact, large = [_square(0, 0, 0.5)], [_square(0, 0, 1)], [_square(0, 0, 2)]

        assert larger_lakes([small, exact, large], 1.0) == [exact, large]
        assert larger_lakes([small, exact[::-1], large], 0.0) == [small, exact[::-1], large]

    def test_a_lake_is_measured_by_its_outer_ring_whichever_way_it_runs(self) -> None:
        clockwise = [LAKE[::-1]]

        assert larger_lakes([clockwise], 4.0) == [clockwise]

    def test_a_lake_is_as_wide_as_its_area_over_half_its_shores(self) -> None:
        channel = [[(0.0, 0.0), (99.0, 0.0), (99.0, 1.0), (0.0, 1.0), (0.0, 0.0)]]

        assert lake_width([_square(0, 0, 2)]) == pytest.approx(1.0)
        assert lake_width(channel) == pytest.approx(0.99)
        # An island takes from the water and adds a shore.
        assert lake_width([_square(0, 0, 4), _square(1, 1, 2)]) == pytest.approx(1.0)

    def test_a_lake_is_kept_from_the_least_width_up(self) -> None:
        narrow, exact, wide = [_square(0, 0, 1)], [_square(0, 0, 2)], [_square(0, 0, 3)]

        assert wider_lakes([narrow, exact, wide], 1.0) == [exact, wide]


def _turns(land: list[list[Ring]], lakes: list[list[Ring]]) -> list[float]:
    """Return each contour's signed area: above zero adds land, below takes it away."""
    areas = []
    for ring in contours(land, lakes):
        points = list(zip(ring[0::2], ring[1::2], strict=True))
        areas.append(signed_area([*points, points[0]]))
    return areas


class TestTurningTheRings:
    def test_land_adds_and_its_holes_take_away(self) -> None:
        assert _turns([[LAND, LAKE]], []) == pytest.approx([100, -4])

    def test_a_lake_takes_away_and_its_islands_add(self) -> None:
        assert _turns([[LAND]], [[LAKE, ISLAND]]) == pytest.approx([100, -4, 1])

    def test_the_sources_own_direction_does_not_matter(self) -> None:
        backwards = _turns([[LAND[::-1], LAKE[::-1]]], [[LAKE[::-1], ISLAND[::-1]]])

        assert backwards == pytest.approx([100, -4, -4, 1])

    def test_a_ring_is_given_without_its_closing_point(self) -> None:
        (ring,) = contours([[LAND]], [])

        assert ring == [0, 0, 10, 0, 10, 10, 0, 10]


# Run in an interpreter of its own: Kivy reads its settings from the environment once,
# when first imported, and this test must not be what first imports it for the rest.
_CUT = """
import json, sys
from generate_atlas_outlines import contours, cut_into_triangles
land, lakes = json.loads(sys.argv[1])
triangles = cut_into_triangles(contours(land, lakes))
print(json.dumps(triangles))
"""


def _cut(land: list[list[Ring]], lakes: list[list[Ring]]) -> list[float]:
    done = subprocess.run(  # noqa: S603 (this interpreter, a fixed program)
        [sys.executable, "-c", _CUT, json.dumps([land, lakes])],
        capture_output=True,
        text=True,
        check=True,
        cwd=generate_atlas_outlines.REPO_ROOT / "scripts",
    )
    return json.loads(done.stdout.splitlines()[-1])


def _cut_area(triangles: list[float]) -> float:
    total = 0.0
    for at in range(0, len(triangles), 6):
        ax, ay, bx, by, cx, cy = triangles[at : at + 6]
        total += abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2
    return total


class TestCuttingWithKivy:
    def test_land_is_cut_into_triangles_that_cover_it(self) -> None:
        triangles = _cut([[LAND]], [])

        assert len(triangles) == 2 * 6
        assert _cut_area(triangles) == pytest.approx(100)

    def test_a_lake_is_a_hole_and_its_island_is_land(self) -> None:
        assert _cut_area(_cut([[LAND]], [[LAKE]])) == pytest.approx(96)
        assert _cut_area(_cut([[LAND]], [[LAKE, ISLAND]])) == pytest.approx(97)

    def test_a_lake_that_strays_past_the_coast_takes_only_what_is_land(self) -> None:
        # Half of it lies off the western coast: that half is neither land nor a hole.
        straying = _square(-1, 4, 2)

        assert _cut_area(_cut([[LAND]], [[straying]])) == pytest.approx(98)

    def test_lands_that_overlap_are_land_where_they_do(self) -> None:
        assert _cut_area(_cut([[LAND], [_square(5, 5, 10)]], [])) == pytest.approx(175)


class TestSharingPoints:
    def test_positions_are_whole_hundredths_of_a_degree(self) -> None:
        assert [rounded(value) for value in (1.234, -1.236, 180.0, -90.0, 0.004)] == [
            123,
            -124,
            18000,
            -9000,
            0,
        ]

    def test_triangles_that_meet_share_their_points(self) -> None:
        (run,) = shared_runs(_fan(contours([[LAND]], [])))

        assert list(run.points) == [0, 0, 1000, 0, 1000, 1000, 0, 1000]
        assert list(run.triangles) == [0, 1, 2, 0, 2, 3]

    def test_a_triangle_that_rounding_flattens_is_dropped(self) -> None:
        sliver = [0, 0, 10, 0, 5, 0.004]
        line = [0, 0, 5, 5, 10, 10]
        whole = [0, 0, 10, 0, 10, 10]

        (run,) = shared_runs([*sliver, *line, *whole])

        assert list(run.triangles) == [0, 1, 2]
        assert runs_area([run]) == pytest.approx(50)

    def test_nothing_but_flattened_triangles_is_no_run_at_all(self) -> None:
        assert shared_runs([0, 0, 0.001, 0, 0, 0.001]) == []
        assert shared_runs([]) == []

    def test_a_new_run_is_begun_before_one_has_too_many_points(self) -> None:
        strip = [_square(west, 0, 1) for west in range(4)]
        triangles = [value for square in strip for value in _fan(contours([[square]], []))]

        runs = shared_runs(triangles, most_points=6)

        # Four squares side by side are ten points; six to a run is two squares each.
        assert [len(run.points) // 2 for run in runs] == [6, 6]
        assert [len(run.triangles) // 3 for run in runs] == [4, 4]
        assert all(max(run.triangles) < len(run.points) // 2 for run in runs)
        assert runs_area(runs) == pytest.approx(4)

    def test_a_run_may_be_exactly_full(self) -> None:
        triangles = _fan(contours([[LAND]], []))

        (run,) = shared_runs(triangles, most_points=4)

        assert len(run.points) // 2 == 4  # noqa: PLR2004


class TestLines:
    def test_a_coast_is_each_ring_of_each_polygon_closed(self) -> None:
        assert coast_lines([[LAND, LAKE]]) == [
            [0, 0, 1000, 0, 1000, 1000, 0, 1000, 0, 0],
            [200, 200, 400, 200, 400, 400, 200, 400, 200, 200],
        ]

    def test_a_stretch_along_the_antimeridian_is_the_maps_edge_and_no_coast(self) -> None:
        siberia = [(170.0, 60.0), (180.0, 60.0), (180.0, 70.0), (170.0, 70.0), (170.0, 60.0)]
        alaska = [(-180.0, 60.0), (-170.0, 60.0), (-170.0, 70.0), (-180.0, 70.0), (-180.0, 60.0)]

        assert coast_lines([[siberia]]) == [
            [17000, 6000, 18000, 6000],
            [18000, 7000, 17000, 7000, 17000, 6000],
        ]
        assert coast_lines([[alaska]]) == [[-18000, 6000, -17000, 6000, -17000, 7000, -18000, 7000]]

    def test_a_stretch_along_a_pole_is_no_coast(self) -> None:
        antarctica = [(-180.0, -90.0), (180.0, -90.0), (180.0, -80.0), (-180.0, -80.0)]

        assert coast_lines([[[*antarctica, antarctica[0]]]]) == [[18000, -8000, -18000, -8000]]

    def test_a_coast_that_only_touches_the_edge_is_kept_whole(self) -> None:
        cape = [(170.0, 60.0), (180.0, 65.0), (170.0, 70.0), (170.0, 60.0)]

        assert coast_lines([[cape]]) == [[17000, 6000, 18000, 6500, 17000, 7000, 17000, 6000]]

    def test_points_that_rounding_brings_together_are_one(self) -> None:
        border = [(0.0, 0.0), (0.001, 0.001), (5.0, 5.0), (5.004, 5.0), (9.0, 9.0)]

        assert border_lines([border]) == [[0, 0, 500, 500, 900, 900]]

    def test_a_line_rounding_leaves_under_two_points_is_dropped(self) -> None:
        speck = [(1.0, 1.0), (1.001, 1.001)]
        islet = [_square(3, 3, 0.001)]

        assert border_lines([speck, [(0.0, 0.0), (1.0, 0.0)]]) == [[0, 0, 100, 0]]
        assert coast_lines([islet]) == []


class TestBuilding:
    def test_a_set_is_the_land_less_its_lakes_with_its_coasts_and_borders(
        self, tmp_path: Path
    ) -> None:
        folder = _sources(tmp_path, lakes=([LAKE],))
        cut: list[list[list[float]]] = []

        def cutter(rings: list[list[float]]) -> list[float]:
            cut.append(rings)
            # Stand in for the cutter with the right area: the land less a strip of four.
            return _fan([[0, 0, 9.6, 0, 9.6, 10, 0, 10]])

        with patch.object(generate_atlas_outlines, "cut_into_triangles", cutter):
            found = build_set(Detail("50m", 0.0), folder)

        assert len(cut[0]) == 2  # noqa: PLR2004
        assert runs_area(list(found.land)) == pytest.approx(96)
        assert [list(line) for line in found.coasts] == coast_lines([[LAND], [LAKE]])
        assert [list(line) for line in found.borders] == [[500, 0, 500, 1000]]

    def test_a_lake_under_the_sets_least_is_left_as_land(self, tmp_path: Path) -> None:
        folder = _sources(tmp_path, lakes=([LAKE],))

        with patch.object(generate_atlas_outlines, "cut_into_triangles", _fan):
            found = build_set(Detail("50m", 4.5), folder)

        assert runs_area(list(found.land)) == pytest.approx(100)
        assert len(found.coasts) == 1

    def test_a_lake_narrower_than_the_sets_least_is_left_as_land(self, tmp_path: Path) -> None:
        folder = _sources(tmp_path, lakes=([LAKE],))

        with patch.object(generate_atlas_outlines, "cut_into_triangles", _fan):
            found = build_set(Detail("50m", 0.0, 1.1), folder)

        assert runs_area(list(found.land)) == pytest.approx(100)
        assert len(found.coasts) == 1

    def test_triangles_that_do_not_cover_the_land_stop_the_build(self, tmp_path: Path) -> None:
        folder = _sources(tmp_path, lakes=([LAKE],))

        # The stand-in cuts the land alone and never sees the lake: four degrees too many.
        with (
            patch.object(generate_atlas_outlines, "cut_into_triangles", _fan),
            pytest.raises(OutlinesBuildError, match=r"50m triangles cover 100\.0 .* is 96\.0"),
        ):
            build_set(Detail("50m", 0.0), folder)

    def test_the_world_is_the_coarse_sources_and_the_regions_the_finer(self) -> None:
        assert (WORLD.scale, REGIONS.scale) == ("110m", "50m")
        assert WORLD.least_lake == 0
        assert REGIONS.least_lake == pytest.approx(0.5)
        assert WORLD.least_lake_width == 0
        assert REGIONS.least_lake_width == pytest.approx(0.2)

    def test_both_sets_are_built_each_from_its_own_sources(self, sources: Path) -> None:
        wider = _polygons([_square(0, 0, 20)])
        (sources / "ne_50m_land.geojson").write_text(json.dumps(wider), encoding="utf-8")

        found = build_outlines(sources)

        assert runs_area(list(found.world.land)) == pytest.approx(100)
        assert runs_area(list(found.regions.land)) == pytest.approx(400)

    def test_each_set_is_described_in_a_line(self, sources: Path) -> None:
        assert describe(build_outlines(sources)) == [
            (
                "world: 2 triangles on 4 points in 1 run(s); 1 coasts of 5 points;"
                " 1 borders of 2 points"
            ),
            (
                "regions: 2 triangles on 4 points in 1 run(s); 1 coasts of 5 points;"
                " 1 borders of 2 points"
            ),
        ]


def _response(content: bytes) -> MagicMock:
    response = MagicMock()
    response.__enter__.return_value = BytesIO(content)
    return response


class TestFetching:
    def test_a_source_that_is_there_and_right_is_not_fetched(self, sources: Path) -> None:
        with patch.object(generate_atlas_outlines.urllib.request, "urlopen") as urlopen:
            fetch_sources(sources)

        urlopen.assert_not_called()

    def test_a_source_that_is_not_there_is_fetched_from_the_named_release(
        self, sources: Path
    ) -> None:
        name = "ne_50m_lakes.geojson"
        content = (sources / name).read_bytes()
        (sources / name).unlink()

        with patch.object(
            generate_atlas_outlines.urllib.request, "urlopen", return_value=_response(content)
        ) as urlopen:
            fetch_sources(sources)

        (request,), kwargs = urlopen.call_args
        assert request.full_url == (
            "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
            f"{generate_atlas_outlines.RELEASE}/geojson/{name}"
        )
        assert request.get_header("User-agent") == "atlas-outlines"
        assert kwargs["timeout"] > 0
        assert (sources / name).read_bytes() == content
        assert sorted(path.name for path in sources.iterdir()) == sorted(
            generate_atlas_outlines.SOURCES
        )

    def test_the_folder_is_made_if_it_is_not_there(self, sources: Path, tmp_path: Path) -> None:
        contents = {name: (sources / name).read_bytes() for name in generate_atlas_outlines.SOURCES}
        fresh = tmp_path / "not" / "yet"

        with patch.object(
            generate_atlas_outlines.urllib.request,
            "urlopen",
            side_effect=lambda request, **_kwargs: _response(
                contents[request.full_url.rsplit("/", 1)[1]]
            ),
        ):
            fetch_sources(fresh)

        assert _hashes_of(fresh) == generate_atlas_outlines.SOURCES

    def test_a_source_that_is_not_the_releases_file_stops_the_build(self, sources: Path) -> None:
        changed = sources / "ne_110m_land.geojson"
        changed.write_text("{}", encoding="utf-8")

        with pytest.raises(OutlinesBuildError, match=r"ne_110m_land\.geojson is not the file"):
            fetch_sources(sources)

    def test_a_fetched_file_is_held_to_its_hash_too(self, sources: Path) -> None:
        (sources / "ne_110m_land.geojson").unlink()

        with (
            patch.object(
                generate_atlas_outlines.urllib.request,
                "urlopen",
                return_value=_response(b"<html>not found</html>"),
            ),
            pytest.raises(OutlinesBuildError, match="Delete it to fetch it again"),
        ):
            fetch_sources(sources)

    @pytest.mark.parametrize("failure", [urllib.error.URLError("no route"), TimeoutError("slow")])
    def test_a_fetch_that_fails_says_so_and_leaves_nothing_behind(
        self, sources: Path, failure: Exception
    ) -> None:
        (sources / "ne_110m_land.geojson").unlink()

        with (
            patch.object(generate_atlas_outlines.urllib.request, "urlopen", side_effect=failure),
            pytest.raises(OutlinesBuildError, match="cannot be fetched"),
        ):
            fetch_sources(sources)

        assert not list(sources.glob("ne_110m_land*"))

    def test_a_fetch_cut_off_part_way_leaves_no_file_to_be_taken_for_whole(
        self, sources: Path
    ) -> None:
        (sources / "ne_110m_land.geojson").unlink()
        response = MagicMock()
        response.__enter__.return_value.read.side_effect = [b"half", TimeoutError("stalled")]

        with (
            patch.object(generate_atlas_outlines.urllib.request, "urlopen", return_value=response),
            pytest.raises(OutlinesBuildError, match="cannot be fetched"),
        ):
            fetch_sources(sources)

        assert not list(sources.glob("ne_110m_land*"))


class TestMain:
    def test_the_file_is_made_and_can_be_read(
        self, sources: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        output = tmp_path / "outlines.dat"

        status = main(["--sources-dir", str(sources), "--output", str(output)])

        out = capsys.readouterr().out
        assert status == 0
        assert load_outlines(output) == build_outlines(sources)
        assert "world: 2 triangles" in out
        assert f"Wrote {output.stat().st_size} bytes to {output}." in out

    def test_a_check_of_the_file_just_made_passes_and_writes_nothing(
        self, sources: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        output = tmp_path / "outlines.dat"
        main(["--sources-dir", str(sources), "--output", str(output)])
        made = output.stat().st_mtime_ns

        status = main(["--sources-dir", str(sources), "--output", str(output), "--check"])

        assert status == 0
        assert "holds the outlines this makes" in capsys.readouterr().out
        assert output.stat().st_mtime_ns == made

    def test_a_check_passes_on_the_same_outlines_packed_by_another_zlib(
        self, sources: Path, tmp_path: Path
    ) -> None:
        output = tmp_path / "outlines.dat"
        main(["--sources-dir", str(sources), "--output", str(output)])
        form, _, packed = output.read_bytes().partition(b"\n")
        elsewhere = form + b"\n" + zlib.compress(zlib.decompress(packed), 1)
        assert elsewhere != output.read_bytes()
        output.write_bytes(elsewhere)

        assert main(["--sources-dir", str(sources), "--output", str(output), "--check"]) == 0

    def test_a_check_fails_on_another_file_and_leaves_it_alone(
        self, sources: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        output = tmp_path / "outlines.dat"
        output.write_bytes(b"older")

        status = main(["--sources-dir", str(sources), "--output", str(output), "--check"])

        assert status == 1
        assert "does not hold the outlines this makes" in capsys.readouterr().err
        assert output.read_bytes() == b"older"

    def test_a_check_fails_on_a_file_of_other_outlines(self, sources: Path, tmp_path: Path) -> None:
        output = tmp_path / "outlines.dat"
        main(["--sources-dir", str(sources), "--output", str(output)])
        wider = _polygons([_square(0, 0, 20)])
        (sources / "ne_50m_land.geojson").write_text(json.dumps(wider), encoding="utf-8")

        with patch.object(generate_atlas_outlines, "SOURCES", _hashes_of(sources)):
            status = main(["--sources-dir", str(sources), "--output", str(output), "--check"])

        assert status == 1

    def test_a_check_fails_when_there_is_no_file(self, sources: Path, tmp_path: Path) -> None:
        output = tmp_path / "outlines.dat"

        assert main(["--sources-dir", str(sources), "--output", str(output), "--check"]) == 1
        assert not output.exists()

    def test_a_build_that_cannot_be_done_says_why_and_writes_nothing(
        self, sources: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (sources / "ne_50m_land.geojson").write_text("{}", encoding="utf-8")
        output = tmp_path / "outlines.dat"

        status = main(["--sources-dir", str(sources), "--output", str(output)])

        assert status == 1
        assert "ne_50m_land.geojson is not the file" in capsys.readouterr().err
        assert not output.exists()

    def test_by_default_it_makes_the_apps_own_file_from_the_build_folder(self) -> None:
        with (
            patch.object(generate_atlas_outlines, "fetch_sources") as fetch,
            patch.object(generate_atlas_outlines, "build_outlines") as build,
            patch.object(generate_atlas_outlines, "pack_outlines", return_value=b"packed"),
            patch.object(generate_atlas_outlines, "describe", return_value=[]),
            patch.object(generate_atlas_outlines.Path, "write_bytes", autospec=True) as write,
        ):
            assert main([]) == 0

        folder = generate_atlas_outlines.REPO_ROOT / "build" / "atlas-sources"
        fetch.assert_called_once_with(folder)
        build.assert_called_once_with(folder)
        write.assert_called_once_with(generate_atlas_outlines.OUTLINES_FILE, b"packed")


class TestTheSourcesNamed:
    def test_there_are_three_for_each_set(self) -> None:
        assert sorted(generate_atlas_outlines.SOURCES) == sorted(
            f"ne_{detail.scale}_{what}.geojson"
            for detail in (WORLD, REGIONS)
            for what in ("land", "lakes", "admin_0_boundary_lines_land")
        )

    def test_each_is_held_to_a_whole_sha256(self) -> None:
        for expected in generate_atlas_outlines.SOURCES.values():
            assert len(expected) == 64  # noqa: PLR2004
            assert set(expected) <= set("0123456789abcdef")
