"""Tests for loading the pictures of a wall."""
# ruff: noqa: PLR2004

from __future__ import annotations

import zipfile
from threading import Event, Thread
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from barks_reader.core import wall_pictures as pictures_module
from barks_reader.core.testing.fakes import FakeScheduler
from barks_reader.core.wall_pictures import WallPictureLoader, WantedPicture
from PIL import Image

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

_SIZE = (60, 40)
_WAIT_SECS = 10


def _wanted(index: int, size: tuple[int, int] = (30, 20)) -> WantedPicture:
    return WantedPicture(index, f"tiles/{index}.jpg", size)


@pytest.fixture
def wall_file(tmp_path: Path) -> Path:
    file = tmp_path / "wall.zip"
    with zipfile.ZipFile(file, "w") as opened:
        opened.writestr("tiles/0.jpg", b"")
    return file


class _Loading:
    """A loader whose pictures are made up, and what it handed back."""

    def __init__(self, file: Path) -> None:
        self.file = file
        self.got: list[tuple[int, Image.Image | None]] = []
        self.read: list[str] = []
        self.before_each: Callable[[], None] = lambda: None
        self.workers: list[Thread] = []
        self.loader = WallPictureLoader(
            FakeScheduler(), lambda wanted, picture: self.got.append((wanted.index, picture))
        )

    def read_picture(self, path: zipfile.Path) -> Image.Image:
        self.before_each()
        self.read.append(path.name)
        if path.name == "13.jpg":
            msg = "bad picture"
            raise OSError(msg)
        return Image.new("RGB", _SIZE)

    def start_thread(self, **kwargs: object) -> Thread:
        worker = Thread(**kwargs)  # ty: ignore[invalid-argument-type]
        self.workers.append(worker)
        return worker

    def want(self, *indexes: int) -> None:
        self.loader.want(self.file, [_wanted(index) for index in indexes])

    def finish(self) -> None:
        for worker in self.workers:
            worker.join(_WAIT_SECS)
            assert not worker.is_alive()


@pytest.fixture
def loading(wall_file: Path) -> Iterator[_Loading]:
    made = _Loading(wall_file)
    with (
        patch.object(pictures_module, "load_panel_pil", side_effect=made.read_picture),
        patch.object(pictures_module, "Thread", side_effect=made.start_thread),
    ):
        yield made
        made.finish()


def test_each_picture_wanted_is_handed_back_the_first_one_first(loading: _Loading) -> None:
    loading.want(4, 2, 9)
    loading.finish()
    assert [index for index, _ in loading.got] == [4, 2, 9]


def test_a_picture_is_made_the_size_it_is_drawn_in_rgba(loading: _Loading) -> None:
    loading.want(1)
    loading.finish()
    _, picture = loading.got[0]
    assert picture is not None
    assert picture.size == (30, 20)
    assert picture.mode == "RGBA"


def test_a_picture_drawn_bigger_than_it_is_is_left_to_the_graphics_card(
    loading: _Loading,
) -> None:
    loading.loader.want(loading.file, [_wanted(1, (120, 80))])
    loading.finish()
    _, picture = loading.got[0]
    assert picture is not None
    assert picture.size == _SIZE


def test_a_picture_that_cannot_be_read_is_handed_back_as_none_and_the_rest_follow(
    loading: _Loading, loguru_sink: list[str]
) -> None:
    loading.want(13, 2)
    loading.finish()
    assert loading.got[0] == (13, None)
    assert loading.got[1][0] == 2
    assert any("tiles/13.jpg" in line for line in loguru_sink)


def test_a_wall_file_that_is_gone_hands_back_none_for_each(
    loading: _Loading, tmp_path: Path
) -> None:
    loading.loader.want(tmp_path / "gone.zip", [_wanted(1), _wanted(2)])
    loading.finish()
    assert loading.got == [(1, None), (2, None)]


class TestWhileOneIsLoading:
    @pytest.fixture
    def held(self, loading: _Loading) -> tuple[_Loading, Event]:
        """Return a loader held on its first picture, and what lets it go on."""
        begun, go_on = Event(), Event()

        def hold() -> None:
            begun.set()
            assert go_on.wait(_WAIT_SECS)

        loading.before_each = hold
        loading.want(1, 2, 3)
        assert begun.wait(_WAIT_SECS)
        return loading, go_on

    def test_asking_again_replaces_what_is_still_waiting(
        self, held: tuple[_Loading, Event]
    ) -> None:
        loading, go_on = held
        loading.want(7, 8)
        go_on.set()
        loading.finish()
        assert [index for index, _ in loading.got] == [1, 7, 8]
        assert len(loading.workers) == 1

    def test_a_cancel_leaves_only_the_one_being_loaded(self, held: tuple[_Loading, Event]) -> None:
        loading, go_on = held
        loading.loader.cancel()
        go_on.set()
        loading.finish()
        assert [index for index, _ in loading.got] == [1]


def test_wanting_more_after_all_are_done_starts_again(loading: _Loading) -> None:
    loading.want(1)
    loading.finish()
    loading.want(2)
    loading.finish()
    assert [index for index, _ in loading.got] == [1, 2]
    assert len(loading.workers) == 2


def test_wanting_nothing_starts_no_worker(loading: _Loading) -> None:
    loading.want()
    assert loading.workers == []


def test_a_picture_with_a_shape_is_cut_to_it(loading: _Loading) -> None:
    upper_left = ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))
    loading.loader.want(loading.file, [WantedPicture(1, "tiles/1.jpg", (30, 20), upper_left)])
    loading.finish()
    ((_, picture),) = loading.got
    assert picture is not None
    assert picture.size == (30, 20)
    assert picture.getpixel((2, 2)) == (0, 0, 0, 255)
    assert picture.getpixel((27, 17)) == (0, 0, 0, 0)
