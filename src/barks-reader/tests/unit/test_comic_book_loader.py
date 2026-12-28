# ruff: noqa: SLF001

from __future__ import annotations

import contextlib
import queue
import re
import threading
import time
import zipfile
from collections import OrderedDict
from concurrent.futures import CancelledError, ThreadPoolExecutor, wait
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import pytest
from barks_fantagraphics.comics_consts import PageType
from barks_reader.core import comic_book_loader as loader_module
from barks_reader.core import log_markers
from barks_reader.core.archive_page_image_source import ArchivePageImageSource
from barks_reader.core.comic_book_loader import ComicBookLoader
from barks_reader.core.comic_book_loader_platform_settings import (
    get_max_worker_count,
    get_prefetch_tuning,
)
from barks_reader.core.fantagraphics_volumes import (
    DuplicateArchiveFilesError,
    EmptyArchiveError,
    FantagraphicsVolumeArchives,
    MissingArchiveFilesError,
    PageSource,
    PageSourceKind,
    VolumeScanError,
)
from barks_reader.core.log_markers import pattern
from barks_reader.core.testing import FakeScheduler, RecordingCursor

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Generator
    from concurrent.futures import Future

    from barks_reader.core.comic_book_page_info import PageInfo
from barks_reader.core.page_image import PageImage


def _fake_page() -> PageImage:
    """Return a loaded page as the loader keeps it: two RGB pixels."""
    return PageImage(2, 1, "RGB", bytes(6))


class FakePageImageSource:
    """Test double that returns canned bytes with no I/O."""

    def __init__(self, *, delay: float = 0.0, fail: bool = False) -> None:
        self._delay = delay
        self._fail = fail
        self.load_count = 0
        self.opened = False
        self.closed = False

    def open(self) -> None:
        self.opened = True

    def close(self) -> None:
        self.closed = True

    def load_page_image(self, page_info: PageInfo) -> PageImage:  # noqa: ARG002
        """Return fake PNG bytes."""
        if self._delay:
            time.sleep(self._delay)
        if self._fail:
            msg = "Simulated load failure"
            raise FileNotFoundError(msg)
        self.load_count += 1
        return _fake_page()

    @staticmethod
    def get_image_info_str(page_info: PageInfo) -> str:
        """Return a fake description."""
        return f'"fake_image" (from test, page {page_info.page_index})'


# Long enough for a loaded machine: a load here takes milliseconds.
_LOAD_JOIN_TIMEOUT_SECS = 10.0


def _join_load(loader: ComicBookLoader) -> None:
    """Wait for the load thread, if one is running, and fail if it has not ended.

    A join that timed out went unnoticed: the test read on while the thread was still
    writing, and failed on whatever it read, not on the thread.
    """
    if loader._thread is not None:
        _join_thread(loader._thread)


def _join_thread(thread: threading.Thread) -> None:
    """Wait for a load thread a test kept hold of, and fail if it has not ended."""
    thread.join(timeout=_LOAD_JOIN_TIMEOUT_SECS)
    assert not thread.is_alive(), "the load thread is still running"


@pytest.fixture
def mock_sys_file_paths(tmp_path: Path) -> MagicMock:
    """Mock the system file paths helper."""
    mock = MagicMock()
    empty_page = tmp_path / "empty_page.png"
    empty_page.write_bytes(b"fake_empty_page_data")

    mock.get_empty_page_file.return_value = str(empty_page)
    mock.get_barks_reader_fantagraphics_overrides_root_dir.return_value = str(
        tmp_path / "overrides"
    )
    return mock


@pytest.fixture
def mock_reader_settings(mock_sys_file_paths: MagicMock, tmp_path: Path) -> MagicMock:
    """Mock the reader settings."""
    mock = MagicMock()
    mock.sys_file_paths = mock_sys_file_paths
    mock.use_prebuilt_archives = True
    mock.prebuilt_comics_dir = str(tmp_path / "comics")
    mock.fantagraphics_volumes_dir = str(tmp_path / "fanta_volumes")
    return mock


@pytest.fixture
def mock_callbacks() -> dict[str, MagicMock]:
    """Mock the callbacks passed to the loader."""
    return {
        "on_first_image_loaded": MagicMock(),
        "on_all_images_loaded": MagicMock(),
        "on_load_error": MagicMock(),
    }


@pytest.fixture
def fake_scheduler() -> FakeScheduler:
    """Inline scheduler — `schedule_once` callbacks run on the calling thread."""
    return FakeScheduler()


@pytest.fixture
def recording_cursor() -> RecordingCursor:
    """Capture every busy/normal cursor transition for assertions."""
    return RecordingCursor()


@pytest.fixture
def mock_tuning() -> Generator[None]:
    """Patch the prefetch tuning to return simple values."""
    with patch.object(loader_module, get_prefetch_tuning.__name__) as mock_get:
        tuning = MagicMock()
        tuning.get_initial_dynamic_window.return_value = 2
        tuning.get_new_dynamic_window.return_value = (50.0, 2)
        tuning.get_peak_memory_growth_mib.return_value = 12.5
        mock_get.return_value = tuning
        yield


@pytest.fixture
def loader(
    mock_reader_settings: MagicMock,
    mock_callbacks: dict[str, MagicMock],
    fake_scheduler: FakeScheduler,
    recording_cursor: RecordingCursor,
    mock_tuning: None,  # noqa: ARG001
) -> Generator[ComicBookLoader]:
    """Create a ComicBookLoader instance with mocked dependencies."""
    # One worker, for deterministic testing
    with patch.object(loader_module, get_max_worker_count.__name__, return_value=1):
        loader_instance = ComicBookLoader(
            reader_settings=mock_reader_settings,
            on_first_image_loaded=mock_callbacks["on_first_image_loaded"],
            on_all_images_loaded=mock_callbacks["on_all_images_loaded"],
            on_load_error=mock_callbacks["on_load_error"],
            scheduler=fake_scheduler,
            cursor=recording_cursor,
        )
        yield loader_instance
        loader_instance.stop_now()


@pytest.fixture
def in_flight_at_each_wait() -> Generator[queue.Queue[int]]:
    """How many pages the loader has in flight each time it goes to wait on them.

    It waits only once it has submitted all it is going to, so each number is exact
    when it arrives: a page that should not have been let in shows up here, with no
    sleep to hope it would have started by.
    """
    in_flight: queue.Queue[int] = queue.Queue()
    real_wait = loader_module.wait

    def recording_wait(
        futures: Collection[Future[PageImage]], return_when: str
    ) -> tuple[set[Future[PageImage]], set[Future[PageImage]]]:
        in_flight.put(len(futures))
        return real_wait(futures, return_when=return_when)

    with patch.object(loader_module, real_wait.__name__, recording_wait):
        yield in_flight


@pytest.fixture
def page_map_and_order() -> tuple[OrderedDict[str, Any], list[str]]:
    """Create a sample page map and load order."""
    p1 = MagicMock()
    p1.page_index = 0
    p1.dest_page.page_filename = "page_1.png"
    p1.srce_page.page_filename = "page_1.png"
    p1.display_page_num = "p1"
    p1.page_type = PageType.BODY

    p2 = MagicMock()
    p2.page_index = 1
    p2.dest_page.page_filename = "page_2.png"
    p2.srce_page.page_filename = "page_2.png"
    p2.display_page_num = "p2"
    p2.page_type = PageType.BODY

    page_map = OrderedDict([("p1", p1), ("p2", p2)])
    load_order = ["p1", "p2"]
    return page_map, load_order


def test_init(loader: ComicBookLoader, mock_reader_settings: MagicMock) -> None:
    """Test initialization of the loader."""
    assert loader._reader_settings == mock_reader_settings
    assert loader._max_worker_count == 1
    assert loader._empty_page_image == b"fake_empty_page_data"


def test_init_data_prebuilt(
    loader: ComicBookLoader, mock_reader_settings: MagicMock, loguru_sink: list[str]
) -> None:
    """Test init_data when using prebuilt archives."""
    mock_reader_settings.use_prebuilt_archives = True
    loader.init_data()
    assert loader._fanta_volume_archives is None
    # The GUI source tests read which source a boot took from these lines.
    assert log_markers.USING_PREBUILT_ARCHIVES in loguru_sink
    assert log_markers.USING_VOLUME_ARCHIVES not in loguru_sink


def test_init_data_fanta_volumes(
    loader: ComicBookLoader, mock_reader_settings: MagicMock, loguru_sink: list[str]
) -> None:
    """Test init_data when using Fantagraphics volumes."""
    mock_reader_settings.use_prebuilt_archives = False

    with patch.object(loader_module, FantagraphicsVolumeArchives.__name__) as mock_archives:
        loader.init_data()
        mock_archives.assert_called_once()
        mock_archives.return_value.load.assert_called_once()
    assert log_markers.USING_VOLUME_ARCHIVES in loguru_sink
    assert any(re.search(pattern(log_markers.VOLUMES_LOADED), line) for line in loguru_sink)


def test_the_volumes_loaded_line_gives_the_time_taken(
    loader: ComicBookLoader, mock_reader_settings: MagicMock, loguru_sink: list[str]
) -> None:
    mock_reader_settings.use_prebuilt_archives = False

    with (
        patch.object(loader_module, FantagraphicsVolumeArchives.__name__),
        patch.object(loader_module, "Timing") as timing,
    ):
        timing.return_value.get_elapsed_time_with_unit.return_value = "1.5 s"
        loader.init_data()

    assert log_markers.VOLUMES_LOADED.format(elapsed="1.5 s") in loguru_sink


@pytest.mark.parametrize("some_volumes_missing", [False, True])
def test_a_changed_volumes_folder_is_read_again(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
    tmp_path: Path,
    some_volumes_missing: bool,
) -> None:
    """The folder read is remembered, whether or not it was missing volumes."""
    mock_reader_settings.use_prebuilt_archives = False
    mock_reader_settings.fantagraphics_volumes_dir = tmp_path / "first"

    with patch.object(loader_module, FantagraphicsVolumeArchives.__name__) as archives:
        if some_volumes_missing:
            archives.return_value.load.side_effect = MissingArchiveFilesError([1], tmp_path)
        with contextlib.suppress(MissingArchiveFilesError):
            loader.init_data()

        loader._scan_volumes_if_needed()
        assert archives.call_count == 1, "the same folder is not read twice"

        mock_reader_settings.fantagraphics_volumes_dir = tmp_path / "second"
        loader._scan_volumes_if_needed()
        assert archives.call_count == 2  # noqa: PLR2004


def test_init_data_retains_archives_when_volumes_missing(
    loader: ComicBookLoader, mock_reader_settings: MagicMock, tmp_path: Path
) -> None:
    """A missing-volumes load still keeps the (placeholder) archive set.

    load() builds every volume - present ones plus missing placeholders carrying
    their bundled override/extra pages - and then re-raises. The built set must be
    retained so a later resolve reads bundled stories instead of re-init/re-raising.
    """
    from barks_reader.core.fantagraphics_volumes import (  # noqa: PLC0415
        MissingArchiveFilesError,
    )

    mock_reader_settings.use_prebuilt_archives = False

    with patch.object(loader_module, FantagraphicsVolumeArchives.__name__) as mock_archives:
        built = mock_archives.return_value
        built.load.side_effect = MissingArchiveFilesError([1, 2, 3], tmp_path)

        with pytest.raises(MissingArchiveFilesError):
            loader.init_data()

        # The fully-built archive set is retained despite the raise.
        assert loader._fanta_volume_archives is built


def test_set_comic_and_load_success(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
    mock_callbacks: dict[str, MagicMock],
    loguru_sink: list[str],
) -> None:
    """Test loading via FakePageImageSource — no I/O patches needed."""
    page_map, load_order = page_map_and_order
    source = FakePageImageSource()

    loader.set_comic(source, load_order, page_map, archive_desc="test_comic.cbz")
    _join_load(loader)

    mock_callbacks["on_first_image_loaded"].assert_called_once()
    mock_callbacks["on_all_images_loaded"].assert_called_once()
    mock_callbacks["on_load_error"].assert_not_called()

    assert source.load_count == 2  # noqa: PLR2004
    assert source.opened
    assert len(loader._images) == 2  # noqa: PLR2004
    assert loader._images[0] is not None
    assert loader._images[1] is not None
    assert log_markers.COMIC_IMAGES_LOADED.format(count=2, comic="test_comic.cbz") in loguru_sink


def test_cursor_restored_at_first_page_ready(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
    recording_cursor: RecordingCursor,
) -> None:
    """The busy cursor is released once the first page is readable, not at load end."""
    page_map, load_order = page_map_and_order
    release_last_page = threading.Event()

    class GatedPageImageSource(FakePageImageSource):
        """Blocks every page after the first until the test releases them."""

        def load_page_image(self, page_info: PageInfo) -> PageImage:
            if page_info.page_index > 0:
                release_last_page.wait(timeout=2.0)
            return super().load_page_image(page_info)

    loader.set_comic(GatedPageImageSource(), load_order, page_map, archive_desc="gated.cbz")

    deadline = time.monotonic() + 2.0
    while "normal" not in recording_cursor.states and time.monotonic() < deadline:
        time.sleep(0.01)

    # First page delivered, last page still gated: cursor must already be back to normal.
    assert recording_cursor.states == ["busy", "normal"]

    release_last_page.set()
    _join_load(loader)

    assert recording_cursor.states == ["busy", "normal", "normal"]


class OrderRecordingSource:
    """Records the order pages are loaded, gating one page until released."""

    def __init__(
        self, block_index: int, started: threading.Event, release: threading.Event
    ) -> None:
        self.load_order: list[int] = []
        self._block_index = block_index
        self._started = started
        self._release = release
        self.opened = False

    def open(self) -> None:
        self.opened = True

    def close(self) -> None:
        pass

    def load_page_image(self, page_info: PageInfo) -> PageImage:
        idx = page_info.page_index
        if idx == self._block_index:
            self._started.set()
            self._release.wait(timeout=2.0)
        self.load_order.append(idx)
        return _fake_page()

    @staticmethod
    def get_image_info_str(page_info: PageInfo) -> str:  # noqa: ARG004
        return "fake_image"


def _make_indexed_page_map(count: int) -> tuple[OrderedDict[str, Any], list[str]]:
    """Build a `count`-page map keyed "0".."N-1" with a natural forward load order."""
    page_map: OrderedDict[str, Any] = OrderedDict()
    for i in range(count):
        page = MagicMock()
        page.page_index = i
        page.srce_page.page_filename = f"page_{i}.png"
        page.page_type = PageType.BODY
        page_map[str(i)] = page
    return page_map, [str(i) for i in range(count)]


def test_prioritize_page_loads_navigated_page_before_later_pages(
    loader: ComicBookLoader,
) -> None:
    """A prioritized (navigated-to) page loads ahead of its normal load-order slot.

    With a single worker and a 2-page prefetch window, page 0 is gated while the
    test asks the loader to prioritize page 4. Once page 0 is released, page 4 must
    be fetched before pages 2 and 3, which would otherwise load first.
    """
    page_map, load_order = _make_indexed_page_map(5)
    started = threading.Event()
    release = threading.Event()
    source = OrderRecordingSource(block_index=0, started=started, release=release)

    loader.set_comic(source, load_order, page_map, archive_desc="prioritize.cbz")

    assert started.wait(2.0)  # page 0 is loading -> the initial window has been primed
    loader.prioritize_page("4")
    release.set()

    assert loader._thread is not None
    _join_load(loader)

    order = source.load_order
    assert set(order) == {0, 1, 2, 3, 4}  # every page still loaded exactly once
    assert order.index(4) < order.index(2)
    assert order.index(4) < order.index(3)


def test_the_first_page_loads_alone_before_the_window_opens(
    loader: ComicBookLoader, in_flight_at_each_wait: queue.Queue[int]
) -> None:
    """Nothing else is submitted while the page the reader waits for is in flight.

    Four workers and a window of two: primed all at once, page 1 would load beside
    page 0 and compete with it for the cores. It must wait until page 0 has landed.
    """
    page_map, load_order = _make_indexed_page_map(5)
    started = threading.Event()
    release = threading.Event()
    source = OrderRecordingSource(block_index=0, started=started, release=release)
    loader._max_worker_count = 4

    loader.set_comic(source, load_order, page_map, archive_desc="first.cbz")

    assert started.wait(2.0)  # page 0 is in flight
    assert in_flight_at_each_wait.get(timeout=2.0) == 1
    assert source.load_order == []

    release.set()
    assert loader._thread is not None
    _join_load(loader)

    assert source.load_order[0] == 0
    assert set(source.load_order) == {0, 1, 2, 3, 4}


def test_the_awaited_pair_loads_together_and_alone(
    loader: ComicBookLoader,
    mock_callbacks: dict[str, MagicMock],
    in_flight_at_each_wait: queue.Queue[int],
) -> None:
    """In double-page mode the reader waits on two pages: both go at once, nothing else.

    Four workers and a window of two: the right page used to wait for the left to
    land, then load beside a stranger. Here the left lands while the right is held,
    and no third page is submitted in the meantime.
    """
    page_map, load_order = _make_indexed_page_map(5)
    started = threading.Event()
    release = threading.Event()
    source = OrderRecordingSource(block_index=1, started=started, release=release)
    loader._max_worker_count = 4

    loader.set_comic(source, load_order, page_map, archive_desc="pair.cbz", num_pages_awaited=2)

    assert started.wait(2.0)  # page 1 is in flight
    assert in_flight_at_each_wait.get(timeout=2.0) == 2  # noqa: PLR2004
    # The next wait comes after page 0 has been handled: only its partner is left.
    assert in_flight_at_each_wait.get(timeout=2.0) == 1
    assert source.load_order == [0]
    # The first page's callback does not wait for its pair: the reader polls for both.
    mock_callbacks["on_first_image_loaded"].assert_called_once()

    release.set()
    assert loader._thread is not None
    _join_load(loader)

    assert source.load_order[:2] == [0, 1]
    assert set(source.load_order) == {0, 1, 2, 3, 4}
    mock_callbacks["on_all_images_loaded"].assert_called_once()


def test_a_comic_of_just_the_awaited_pair_loads(
    loader: ComicBookLoader, mock_callbacks: dict[str, MagicMock]
) -> None:
    page_map, load_order = _make_indexed_page_map(2)
    source = FakePageImageSource()

    loader.set_comic(source, load_order, page_map, archive_desc="pair.cbz", num_pages_awaited=2)
    assert loader._thread is not None
    _join_load(loader)

    assert source.load_count == 2  # noqa: PLR2004
    mock_callbacks["on_all_images_loaded"].assert_called_once()


class _HoldingSource(FakePageImageSource):
    """Holds every page after the first until released, counting those held at once."""

    def __init__(self) -> None:
        super().__init__()
        self.release = threading.Event()
        self._held = 0
        self._changed = threading.Condition()

    def load_page_image(self, page_info: PageInfo) -> PageImage:
        if page_info.page_index != 0:
            with self._changed:
                self._held += 1
                self._changed.notify_all()
            self.release.wait(timeout=2.0)
        return super().load_page_image(page_info)

    def wait_until_held(self, count: int) -> bool:
        with self._changed:
            return self._changed.wait_for(lambda: self._held >= count, timeout=1.0)


def test_the_whole_window_opens_once_the_awaited_page_lands(
    loader: ComicBookLoader, mock_callbacks: dict[str, MagicMock]
) -> None:
    """Page 0 landed: the window of two fills at once, not one page per page landed."""
    page_map, load_order = _make_indexed_page_map(5)
    source = _HoldingSource()
    loader._max_worker_count = 4

    loader.set_comic(source, load_order, page_map, archive_desc="window.cbz")
    try:
        assert source.wait_until_held(2)
    finally:
        source.release.set()
    assert loader._thread is not None
    _join_load(loader)

    mock_callbacks["on_all_images_loaded"].assert_called_once()


def test_prioritize_page_is_noop_when_page_already_loaded(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    """Prioritizing an already-loaded page enqueues nothing."""
    page_map, load_order = page_map_and_order
    source = FakePageImageSource()

    loader.set_comic(source, load_order, page_map, archive_desc="test.cbz")
    _join_load(loader)

    assert loader._load.priority_keys.empty()
    loader.prioritize_page("p1")  # already loaded
    assert loader._load.priority_keys.empty()


def test_prioritize_page_is_noop_with_no_comic(loader: ComicBookLoader) -> None:
    loader.prioritize_page("1")

    assert loader._load.priority_keys.empty()


def test_prioritize_page_is_noop_after_the_comic_closes(
    loader: ComicBookLoader, page_map_and_order: tuple[OrderedDict[str, Any], list[str]]
) -> None:
    _run_load(loader, page_map_and_order, FakePageImageSource())
    loader.close_comic()

    loader.prioritize_page("p1")

    assert loader._load.priority_keys.empty()


def test_prioritize_page_ignores_a_page_not_in_the_comic(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    """A name off the map (the page manager's "" for an index off the comic) enqueues nothing."""
    page_map, load_order = page_map_and_order
    loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="test.cbz")
    _join_load(loader)

    loader.prioritize_page("")
    assert loader._load.priority_keys.empty()


def test_stop_now(loader: ComicBookLoader) -> None:
    """Test stopping the loader thread."""
    stop_event = threading.Event()

    def dummy_worker() -> None:
        while not loader._load.stop and not stop_event.is_set():
            pass

    t = threading.Thread(target=dummy_worker)
    loader._thread = t
    t.start()

    loader.stop_now()

    assert loader._load.stop is True
    assert not t.is_alive()

    stop_event.set()
    t.join()


def test_close_comic_calls_source_close(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    """Test that close_comic calls close() on the image source."""
    page_map, load_order = page_map_and_order
    source = FakePageImageSource()

    loader.set_comic(source, load_order, page_map, archive_desc="test.cbz")
    _join_load(loader)

    loader.close_comic()

    assert source.closed


class _StopGatedPageImageSource(FakePageImageSource):
    """A source whose loads finish only once the loader has been told to stop.

    The first load announces itself on ``started``, so a test can stop the loader
    while that load is in flight and the next page is queued behind the one worker.
    """

    def __init__(self, loader: ComicBookLoader) -> None:
        super().__init__()
        self._loader = loader
        self.started = threading.Event()

    def load_page_image(self, page_info: PageInfo) -> PageImage:
        self.started.set()
        deadline = time.monotonic() + 5.0
        while not self._loader._load.stop and time.monotonic() < deadline:
            time.sleep(0.001)
        return super().load_page_image(page_info)


def test_stop_cancels_the_loads_not_yet_started(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    """One worker, two pages: stopped during the first load, the second never loads."""
    page_map, load_order = page_map_and_order
    source = _StopGatedPageImageSource(loader)

    loader.set_comic(source, load_order, page_map, archive_desc="slow.cbz")
    assert source.started.wait(timeout=5.0)

    loader.stop_now()

    assert loader._thread is None
    assert source.load_count == 1


def test_get_image_info_str_delegates_to_source(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    """Test that get_image_info_str delegates to the image source."""
    page_map, load_order = page_map_and_order
    source = FakePageImageSource()

    loader.set_comic(source, load_order, page_map, archive_desc="test.cbz")
    _join_load(loader)

    info_str = loader.get_image_info_str("p1")
    assert "fake_image" in info_str


# ---------------------------------------------------------------------------
# resolve_archive_for_comic + _get_prebuilt_comic_path + double-page composite
# ---------------------------------------------------------------------------


def _make_fanta_info(
    *,
    title: str = "Adventure Down Under",
    chrono: int = 42,
    issue: str = "WDC 100",
    volume: str = "FANTA_07",
) -> MagicMock:
    """Build a FantaComicBookInfo stub with the fields read by the loader."""
    info = MagicMock()
    info.comic_book_info.get_title_str.return_value = title
    info.comic_book_info.title = title
    info.fanta_chronological_number = chrono
    info.get_short_issue_title.return_value = issue
    info.fantagraphics_volume = volume
    return info


def _make_page_map(
    *, page_filename: str = "258.jpg", page_type: PageType = PageType.BODY
) -> OrderedDict[str, MagicMock]:
    """Build a one-page page_map with the fields the resolve gate reads."""
    page_info = MagicMock()
    page_info.srce_page.page_filename = page_filename
    page_info.page_type = page_type
    return OrderedDict({"1": page_info})


def test_resolve_archive_for_comic_returns_prebuilt_when_setting_enabled(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
    tmp_path: Path,
) -> None:
    """Prebuilt branch: returns the on-disk cbz path and None for the volume archive."""
    mock_reader_settings.use_prebuilt_archives = True
    comics_dir = tmp_path / "comics"
    comics_dir.mkdir()
    mock_reader_settings.prebuilt_comics_dir = str(comics_dir)

    fanta_info = _make_fanta_info(title="Lost in the Andes", chrono=77, issue="FC 223")
    expected_stem = "077 Lost in the Andes [FC 223]"
    expected_path = comics_dir / f"{expected_stem}.cbz"
    expected_path.write_bytes(b"PK\x03\x04")  # minimal cbz placeholder

    archive_path, archive = loader.resolve_archive_for_comic(
        fanta_info, _make_page_map(), use_fantagraphics_overrides=True
    )
    assert archive_path == expected_path
    assert archive is None


def test_resolve_archive_for_comic_returns_fanta_volume_when_not_prebuilt(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
) -> None:
    """Non-prebuilt branch: returns the fanta volume archive without overrides."""
    mock_reader_settings.use_prebuilt_archives = False
    fake_archive = MagicMock()
    fake_archive.is_missing = False
    fake_archive.has_overrides.return_value = False
    fake_archive.archive_filename = "/fake/path/07.cbz"

    fanta_volume_archives = MagicMock()
    fanta_volume_archives.get_fantagraphics_archive.return_value = fake_archive
    loader._fanta_volume_archives = fanta_volume_archives

    fanta_info = _make_fanta_info(volume="FANTA_07")

    archive_path, returned = loader.resolve_archive_for_comic(
        fanta_info, _make_page_map(), use_fantagraphics_overrides=True
    )
    fanta_volume_archives.get_fantagraphics_archive.assert_called_once_with(7)
    assert archive_path == "/fake/path/07.cbz"
    assert returned is fake_archive


def test_resolve_archive_for_comic_raises_when_missing_volume_page_needs_archive(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
) -> None:
    """A missing volume raises MissingVolumeError when a page needs the real archive."""
    from barks_fantagraphics.barks_titles import Titles  # noqa: PLC0415
    from barks_reader.core.fantagraphics_volumes import MissingVolumeError  # noqa: PLC0415

    mock_reader_settings.use_prebuilt_archives = False
    fake_archive = MagicMock()
    fake_archive.is_missing = True
    page_map = _make_page_map()
    needy_page = page_map["1"]

    # This page needs the volume, and it is missing; any other answer is bundled.
    def page_source_for(page_info: object, *, use_overrides: bool) -> PageSource:  # noqa: ARG001
        kind = PageSourceKind.ARCHIVE if page_info is needy_page else PageSourceKind.OVERRIDE
        return PageSource(kind, None)

    fake_archive.page_source_for.side_effect = page_source_for

    fanta_volume_archives = MagicMock()
    fanta_volume_archives.get_fantagraphics_archive.return_value = fake_archive
    loader._fanta_volume_archives = fanta_volume_archives

    fanta_info = _make_fanta_info(volume="FANTA_12")
    fanta_info.comic_book_info.title = Titles.LOST_IN_THE_ANDES

    with pytest.raises(MissingVolumeError):
        loader.resolve_archive_for_comic(fanta_info, page_map, use_fantagraphics_overrides=True)


def test_resolve_archive_for_comic_judges_the_pages_by_the_overrides_setting(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
) -> None:
    """The setting the image source will read the pages with decides what is bundled."""
    mock_reader_settings.use_prebuilt_archives = False
    fake_archive = MagicMock()
    fake_archive.is_missing = True
    fake_archive.page_source_for.return_value = PageSource(PageSourceKind.OVERRIDE, Path("258.png"))
    fake_archive.has_overrides.return_value = False
    fake_archive.archive_filename = "/fake/path/12-MISSING.cbz"
    fanta_volume_archives = MagicMock()
    fanta_volume_archives.get_fantagraphics_archive.return_value = fake_archive
    loader._fanta_volume_archives = fanta_volume_archives

    loader.resolve_archive_for_comic(
        _make_fanta_info(volume="FANTA_12"), _make_page_map(), use_fantagraphics_overrides=False
    )

    for page_check in fake_archive.page_source_for.call_args_list:
        assert page_check.kwargs == {"use_overrides": False}
    assert fake_archive.page_source_for.call_count == len(_make_page_map())


def test_resolve_archive_for_comic_allows_missing_volume_when_all_pages_bundled(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
) -> None:
    """A missing volume is readable when every page is bundled (extra/override/title)."""
    mock_reader_settings.use_prebuilt_archives = False
    fake_archive = MagicMock()
    fake_archive.is_missing = True
    fake_archive.page_source_for.return_value = PageSource(PageSourceKind.OVERRIDE, Path("258.png"))
    fake_archive.has_overrides.return_value = False
    fake_archive.archive_filename = "/fake/path/12-MISSING.cbz"

    fanta_volume_archives = MagicMock()
    fanta_volume_archives.get_fantagraphics_archive.return_value = fake_archive
    loader._fanta_volume_archives = fanta_volume_archives

    fanta_info = _make_fanta_info(volume="FANTA_12")

    archive_path, returned = loader.resolve_archive_for_comic(
        fanta_info, _make_page_map(), use_fantagraphics_overrides=True
    )
    assert archive_path == "/fake/path/12-MISSING.cbz"
    assert returned is fake_archive


def test_get_prebuilt_comic_path_raises_when_file_missing(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
    tmp_path: Path,
) -> None:
    """No file on disk → FileNotFoundError."""
    mock_reader_settings.prebuilt_comics_dir = str(tmp_path / "nonexistent")
    fanta_info = _make_fanta_info()

    with pytest.raises(FileNotFoundError, match="Could not find comic file"):
        loader._get_prebuilt_comic_path(fanta_info)


def test_resolve_archive_for_comic_reads_the_volumes_first_when_not_yet_read(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
) -> None:
    mock_reader_settings.use_prebuilt_archives = False
    fake_archive = MagicMock(is_missing=False, archive_filename="/fake/path/07.cbz")
    fake_archive.has_overrides.return_value = False
    volumes = MagicMock()
    volumes.get_fantagraphics_archive.return_value = fake_archive
    loader._fanta_volume_archives = None

    def read_volumes() -> None:
        loader._fanta_volume_archives = volumes

    with patch.object(loader, "init_data", side_effect=read_volumes) as init_data:
        _, returned = loader.resolve_archive_for_comic(
            _make_fanta_info(), _make_page_map(), use_fantagraphics_overrides=True
        )
    init_data.assert_called_once_with()
    assert returned is fake_archive


def test_a_volume_is_had_outside_a_comic_scanned_only_if_it_was_not_before(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
) -> None:
    mock_reader_settings.use_prebuilt_archives = False
    volumes = MagicMock()
    loader._fanta_volume_archives = None

    def read_volumes() -> None:
        loader._fanta_volume_archives = volumes

    with patch.object(loader, "init_data", side_effect=read_volumes) as init_data:
        for _ in range(2):
            got = loader.get_volume_archive(7)
            assert got is volumes.get_fantagraphics_archive.return_value
    init_data.assert_called_once_with()
    volumes.get_fantagraphics_archive.assert_called_with(7)


def test_a_failed_scan_is_not_done_again_for_a_wall_but_is_for_a_comic(
    loader: ComicBookLoader, mock_reader_settings: MagicMock, tmp_path: Path
) -> None:
    """A wall asks at every tile. A comic opened may be the reader's look at a mended folder."""
    mock_reader_settings.use_prebuilt_archives = False
    mock_reader_settings.fantagraphics_volumes_dir = tmp_path / "bad"
    loader._fanta_volume_archives = None

    def ask_for_a_volume() -> None:
        with pytest.raises(VolumeScanError, match="two of volume 7"):
            loader.get_volume_archive(7)

    with patch.object(loader, "init_data", side_effect=RuntimeError("two of volume 7")) as scan:
        for _ in range(3):
            ask_for_a_volume()
        scan.assert_called_once_with()

        scan.reset_mock()
        with pytest.raises(VolumeScanError, match="two of volume 7"):
            loader.resolve_archive_for_comic(
                _make_fanta_info(), _make_page_map(), use_fantagraphics_overrides=True
            )
        scan.assert_called_once_with()

        scan.reset_mock()
        mock_reader_settings.fantagraphics_volumes_dir = tmp_path / "other"
        ask_for_a_volume()
        scan.assert_called_once_with()


def test_two_who_want_the_volumes_at_once_have_one_scan(
    loader: ComicBookLoader, mock_reader_settings: MagicMock
) -> None:
    mock_reader_settings.use_prebuilt_archives = False
    loader._fanta_volume_archives = None
    volumes = MagicMock()
    scanning, go_on = threading.Event(), threading.Event()

    def read_volumes() -> None:
        scanning.set()
        assert go_on.wait(10)
        loader._fanta_volume_archives = volumes

    with (
        patch.object(loader, "init_data", side_effect=read_volumes) as scan,
        ThreadPoolExecutor(2) as pool,
    ):
        first = pool.submit(loader.get_volume_archive, 7)
        assert scanning.wait(10)
        second = pool.submit(loader.get_volume_archive, 8)
        # Without a lock the second would be in a scan of its own by now.
        assert not wait([second], timeout=0.2).done
        go_on.set()
        assert first.result(10) is second.result(10)
    scan.assert_called_once_with()


def test_with_prebuilt_comics_no_volume_is_had_and_none_scanned(
    loader: ComicBookLoader,
    mock_reader_settings: MagicMock,
) -> None:
    mock_reader_settings.use_prebuilt_archives = True
    with patch.object(loader, "init_data") as init_data:
        assert loader.get_volume_archive(7) is None
    init_data.assert_not_called()


def test_a_new_comic_stops_the_one_still_loading(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    page_map, load_order = page_map_and_order
    still_loading = MagicMock()
    still_loading.is_alive.return_value = True
    loader._thread = still_loading
    with (
        patch.object(loader, "stop_now") as stop_now,
        patch.object(loader, "_start_loading_thread"),
    ):
        loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="next.cbz")
    stop_now.assert_called_once_with()


def test_waiting_on_a_page_with_no_comic_open_finds_it_not_loaded(loader: ComicBookLoader) -> None:
    """Regression: an empty page list read as "every page loaded".

    The list was laid out by the loader thread, so a page turn arriving before it
    ran was told the page was ready, and the render then tripped on the empty list.
    """
    assert loader.wait_load_event(0, timeout=0.0) is False


def test_set_comic_lays_out_the_page_slots_before_the_thread_runs(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    """The slots exist, and read as not loaded, from the moment set_comic returns."""
    page_map, load_order = page_map_and_order
    with patch.object(loader, "_start_loading_thread"):
        loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="t.cbz")

    assert loader._images == [None, None]
    assert [loader.wait_load_event(i, timeout=0.0) for i in range(2)] == [False, False]


def test_a_new_comic_replaces_the_old_one_s_page_slots(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    """Without a close in between, the next comic's readiness must not be the last one's."""
    _run_load(loader, page_map_and_order)
    assert all(entry is not None for entry in loader._images)

    three_pages, three_order = _make_indexed_page_map(3)
    with patch.object(loader, "_start_loading_thread"):
        loader.set_comic(FakePageImageSource(), three_order, three_pages, archive_desc="next.cbz")

    assert loader._images == [None, None, None]
    assert loader.wait_load_event(0, timeout=0.0) is False


def test_waiting_on_a_loaded_page_goes_by_its_load_event(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    page_map, load_order = page_map_and_order
    loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="test.cbz")
    assert loader._thread is not None
    _join_load(loader)  # the thread lays out the pages, then loads them
    assert loader.wait_load_event(1, timeout=0.0) is True
    loader._image_loaded_events[1].clear()
    assert loader.wait_load_event(1, timeout=0.0) is False


def test_waiting_on_a_page_past_the_last_is_rejected(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
) -> None:
    page_map, load_order = page_map_and_order
    loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="test.cbz")
    assert loader._thread is not None
    _join_load(loader)

    with pytest.raises(AssertionError):
        loader.wait_load_event(len(page_map), timeout=0.0)


def test_a_loading_thread_that_will_not_stop_is_reported(
    loader: ComicBookLoader, loguru_sink: list[str]
) -> None:
    stuck = MagicMock()
    stuck.is_alive.return_value = True
    loader._thread = stuck
    loader.stop_now()
    stuck.join.assert_called_once_with(timeout=2.0)
    assert "Image loading thread did not terminate in time." in loguru_sink
    assert loader._thread is None


def test_get_double_page_image_ready_for_reading_composes_two_pages(
    loader: ComicBookLoader,
) -> None:
    """Compose two loaded pages into one wider landscape page, each on its own side."""
    from PIL import Image  # noqa: PLC0415

    # Stub the loader's image cache directly.
    loader._images = [
        PageImage.from_pil(Image.new("RGB", (50, 80), (255, 0, 0))),
        PageImage.from_pil(Image.new("RGB", (50, 80), (0, 255, 0))),
    ]

    spread = loader.get_double_page_image_ready_for_reading(0, 1)

    assert (spread.width, spread.height, spread.mode) == (100, 80, "RGB")
    out_image = spread.to_pil()
    assert out_image.getpixel((10, 40)) == (255, 0, 0)
    assert out_image.getpixel((60, 40)) == (0, 255, 0)


class TestOverrideArchiveOpening:
    """The override zip opens with the rest on the loader thread, inside its error handling."""

    def test_resolving_does_not_touch_the_override_zip(
        self, loader: ComicBookLoader, mock_reader_settings: MagicMock, tmp_path: Path
    ) -> None:
        """Regression: it opened on the UI thread, where a bad zip took the app down."""
        mock_reader_settings.use_prebuilt_archives = False
        fake_archive = MagicMock()
        fake_archive.is_missing = False
        fake_archive.has_overrides.return_value = True
        fake_archive.override_archive_filename = tmp_path / "not-there.zip"
        fake_archive.archive_filename = tmp_path / "07.cbz"

        archives = MagicMock()
        archives.get_fantagraphics_archive.return_value = fake_archive
        loader._fanta_volume_archives = archives

        # Would raise FileNotFoundError if it opened the zip.
        loader.resolve_archive_for_comic(
            _make_fanta_info(volume="FANTA_07"), _make_page_map(), use_fantagraphics_overrides=True
        )

    def test_a_corrupt_override_zip_reports_a_load_error(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
        tmp_path: Path,
    ) -> None:
        override_zip = tmp_path / "07-overrides.zip"
        override_zip.write_bytes(b"not a zip")
        fake_archive = MagicMock()
        fake_archive.is_missing = False
        fake_archive.has_overrides.return_value = True
        fake_archive.override_archive_filename = override_zip
        source = ArchivePageImageSource(
            archive_path=tmp_path / "07.cbz",
            fanta_volume_archive=fake_archive,
            comic_book_image_builder=None,
            empty_page_image=b"",
            use_fantagraphics_overrides=True,
            max_width=100,
            max_height=100,
        )

        # The failed load's close and report are the UI thread's to run, as in the app.
        loader._scheduler = _DeferringScheduler()
        _run_load(loader, page_map_and_order, source)

        mock_callbacks["on_load_error"].assert_called_once_with()
        mock_callbacks["on_all_images_loaded"].assert_not_called()


class TestLoaderInitialState:
    def test_a_fresh_loader_holds_no_comic(self, loader: ComicBookLoader) -> None:
        """Nothing is loaded until `set_comic`, and loading is *not* pre-stopped."""
        assert loader._load.stop is False
        assert loader._current_comic_desc == ""
        assert loader._image_source is None
        assert loader._images == []
        assert loader._load.image_load_order == []
        assert loader._page_map == OrderedDict()
        assert loader._load.priority_keys.empty()
        assert loader._fanta_volume_archives is None

    def test_closing_without_a_comic_is_a_no_op(self, loader: ComicBookLoader) -> None:
        loader.close_comic()

        assert loader._current_comic_desc == ""
        assert loader._load.stop is False


class TestCachedImageAccess:
    def test_the_loaded_page_is_handed_out_as_it_is(self, loader: ComicBookLoader) -> None:
        """The same page object every time: a page shown twice is not copied or decoded."""
        page = _fake_page()
        loader._images = [page]

        assert loader.get_image_ready_for_reading(0) is page
        assert loader.get_image_ready_for_reading(0) is page

    def test_an_out_of_range_page_index_is_rejected(self, loader: ComicBookLoader) -> None:
        """The bound is exclusive: index == len is one past the last page."""
        loader._images = [_fake_page()]

        with pytest.raises(AssertionError):
            loader.get_image_ready_for_reading(1)


# ---------------------------------------------------------------------------
# Retained-image memory arithmetic
# ---------------------------------------------------------------------------


class TestRetainedImageStats:
    """The unit conversions behind the `[mem]` log line.

    Split out of the logging so the numbers are assertable without pinning the
    wording. A wrong divisor here makes the memory report quietly lie.
    """

    @staticmethod
    def _with_page_sizes(loader: ComicBookLoader, *sizes: int) -> None:
        # One byte a pixel, so a page's memory is its width.
        loader._images = [PageImage(size, 1, "L", b"\0" * size) for size in sizes]

    def test_totals_are_mebibytes_and_averages_are_kibibytes(self, loader: ComicBookLoader) -> None:
        # 1 MiB and 3 MiB: total 4 MiB, average 2 MiB (2048 KiB), max 3 MiB (3072 KiB).
        self._with_page_sizes(loader, 1024 * 1024, 3 * 1024 * 1024)

        with patch.object(loader_module, "process_rss_mib", return_value=500.0):
            stats = loader._retained_image_stats(rss_before_mib=200.0)

        assert stats == loader_module.RetainedImageStats(
            loaded=2,
            total_mib=4.0,
            avg_kib=2048.0,
            max_kib=3072.0,
            rss_now_mib=500.0,
            rss_growth_mib=300.0,
        )

    def test_unloaded_pages_are_excluded_from_every_figure(self, loader: ComicBookLoader) -> None:
        """A stopped load leaves `None` holes; they are not zero-size pages."""
        self._with_page_sizes(loader, 2 * 1024 * 1024)
        loader._images.append(None)

        with patch.object(loader_module, "process_rss_mib", return_value=10.0):
            stats = loader._retained_image_stats(rss_before_mib=10.0)

        assert stats.loaded == 1
        assert stats.total_mib == 2.0  # noqa: PLR2004
        assert stats.avg_kib == 2048.0  # noqa: PLR2004

    def test_an_empty_cache_reports_zeroes_rather_than_dividing_by_zero(
        self, loader: ComicBookLoader
    ) -> None:
        loader._images = []

        with patch.object(loader_module, "process_rss_mib", return_value=64.0):
            stats = loader._retained_image_stats(rss_before_mib=64.0)

        assert stats.loaded == 0
        assert stats.total_mib == 0.0
        assert stats.avg_kib == 0.0
        assert stats.max_kib == 0.0
        assert stats.rss_growth_mib == 0.0

    def test_rss_growth_is_a_difference_not_a_sum(self, loader: ComicBookLoader) -> None:
        """Growth must go negative when the process shrank during the load."""
        loader._images = []

        with patch.object(loader_module, "process_rss_mib", return_value=80.0):
            stats = loader._retained_image_stats(rss_before_mib=100.0)

        assert stats.rss_growth_mib == -20.0  # noqa: PLR2004

    def test_the_log_line_reports_the_measured_stats(self, loader: ComicBookLoader) -> None:
        """`_log_retained_image_memory` is now only formatting."""
        sentinel = loader_module.RetainedImageStats(
            loaded=3, total_mib=1.0, avg_kib=2.0, max_kib=3.0, rss_now_mib=4.0, rss_growth_mib=5.0
        )

        with patch.object(
            ComicBookLoader, "_retained_image_stats", return_value=sentinel
        ) as measure:
            loader._log_retained_image_memory(rss_before_mib=42.0)

        measure.assert_called_once_with(42.0)


# ---------------------------------------------------------------------------
# The load-error handler matrix
# ---------------------------------------------------------------------------


class _DeferringScheduler:
    """A scheduler that holds its one-shots for the test to run, as the Kivy Clock would."""

    def __init__(self) -> None:
        self.pending: list[Callable[[], None]] = []

    def schedule_once(self, callback: Callable[[], None], timeout_secs: float = 0) -> MagicMock:  # noqa: ARG002
        self.pending.append(callback)
        return MagicMock()

    def schedule_interval(self, callback: Callable[[], None], period_secs: float) -> MagicMock:  # noqa: ARG002
        return MagicMock()

    def run_pending(self) -> None:
        pending, self.pending = self.pending, []
        for callback in pending:
            callback()


def _run_load(
    loader: ComicBookLoader,
    page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
    source: Any = None,  # noqa: ANN401
) -> None:
    """Drive one full `set_comic` load to completion.

    With a deferring scheduler, the one-shots the loader thread handed over (a failed
    load's close and report) then run here, on the UI thread's behalf.
    """
    page_map, load_order = page_map_and_order
    loader.set_comic(source or FakePageImageSource(), load_order, page_map, archive_desc="t.cbz")
    assert loader._thread is not None
    _join_load(loader)
    if isinstance(loader._scheduler, _DeferringScheduler):
        loader._scheduler.run_pending()


class ExplodingOpenSource(FakePageImageSource):
    """A source whose `open()` fails, as a missing or truncated archive would."""

    def __init__(self, error: Exception) -> None:
        super().__init__()
        self._error = error

    def open(self) -> None:
        raise self._error


class TestLoadErrorReporting:
    """Every failure path must reach `on_load_error`, but for one expected during a stop."""

    @pytest.fixture
    def fake_scheduler(self) -> _DeferringScheduler:
        """Hold the one-shots: a failed load closes and reports on the UI thread, not its own."""
        return _DeferringScheduler()

    def test_a_page_that_cannot_be_read_is_reported(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        _run_load(loader, page_map_and_order, FakePageImageSource(fail=True))

        mock_callbacks["on_load_error"].assert_called_once_with()

    @pytest.mark.parametrize(
        "error",
        [FileNotFoundError("no such archive"), zipfile.BadZipFile("truncated")],
        ids=["missing-archive", "corrupt-archive"],
    )
    def test_an_archive_that_cannot_be_opened_is_reported(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
        error: Exception,
    ) -> None:
        """Regression: opening happens inside the try, so the thread cannot die silently.

        `image_source.open()` is where the archive is first touched. It used to sit
        outside the guarded block, so a missing or truncated volume raised straight
        out of the loader thread: no callback, no dialog, just a comic stuck loading.
        """
        _run_load(loader, page_map_and_order, ExplodingOpenSource(error))

        mock_callbacks["on_load_error"].assert_called_once_with()
        mock_callbacks["on_all_images_loaded"].assert_not_called()

    @pytest.mark.parametrize(
        "error",
        [
            FileNotFoundError("gone"),
            zipfile.BadZipFile("bad"),
            KeyError("p1"),
            IndexError("out of range"),
        ],
        ids=["file-not-found", "bad-zip", "key-error", "index-error"],
    )
    def test_each_handled_error_reports_a_genuine_failure(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
        error: Exception,
    ) -> None:
        with patch.object(ComicBookLoader, "_load_pages", side_effect=error):
            _run_load(loader, page_map_and_order)

        mock_callbacks["on_load_error"].assert_called_once_with()
        mock_callbacks["on_all_images_loaded"].assert_not_called()

    def test_an_index_error_during_a_stop_is_not_a_failure(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        """Tearing down mid-load races the indexing; that is expected, not a failure."""

        def raise_after_stop(_load: object) -> int:
            loader._load.stop = True
            msg = "list index out of range"
            raise IndexError(msg)

        with patch.object(ComicBookLoader, "_load_pages", side_effect=raise_after_stop):
            _run_load(loader, page_map_and_order)

        mock_callbacks["on_load_error"].assert_not_called()

    def test_an_unexpected_error_is_reported_as_a_failure(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        """The catch-all branch reads the traceback; it must not itself blow up."""
        with patch.object(ComicBookLoader, "_load_pages", side_effect=RuntimeError("boom")):
            _run_load(loader, page_map_and_order)

        mock_callbacks["on_load_error"].assert_called_once_with()

    def test_a_successful_load_reports_no_error(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        _run_load(loader, page_map_and_order)

        mock_callbacks["on_load_error"].assert_not_called()
        mock_callbacks["on_all_images_loaded"].assert_called_once()

    def test_a_finished_load_returns_the_workers_freed_memory(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
    ) -> None:
        """The decode buffers are freed by then; glibc keeps them unless trimmed."""
        with patch.object(loader_module, "release_freed_memory") as release:
            _run_load(loader, page_map_and_order)

        release.assert_called_once_with()

    def test_closing_the_comic_returns_the_dropped_pages_memory(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
    ) -> None:
        _run_load(loader, page_map_and_order)

        with patch.object(loader_module, "release_freed_memory") as release:
            loader.close_comic()

        release.assert_called_once_with()

    def test_a_stopped_load_reports_neither_completion_nor_error(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        """Stopping is not a failure — and the all-loaded callback must not fire."""

        def stop_then_report_partial(_load: object) -> int:
            loader._load.stop = True
            return 1

        with patch.object(ComicBookLoader, "_load_pages", side_effect=stop_then_report_partial):
            _run_load(loader, page_map_and_order)

        mock_callbacks["on_all_images_loaded"].assert_not_called()
        mock_callbacks["on_load_error"].assert_not_called()

    def test_reporting_an_error_closes_the_comic(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        source = FakePageImageSource()

        with patch.object(ComicBookLoader, "_load_pages", side_effect=RuntimeError("boom")):
            _run_load(loader, page_map_and_order, source)

        assert source.closed
        assert loader._load.stop is True
        assert loader._current_comic_desc == ""
        mock_callbacks["on_load_error"].assert_called_once_with()


class TestLoadErrorClose:
    """A failed load is closed and reported on the UI thread, and only if still current.

    Regression: the loader thread closed the comic itself, clearing the page lists
    under the UI thread's page poll (an IndexError in a Clock callback), and the
    report of a comic since replaced closed the new one instead.
    """

    @pytest.fixture
    def deferring_loader(
        self,
        mock_reader_settings: MagicMock,
        mock_callbacks: dict[str, MagicMock],
        recording_cursor: RecordingCursor,
        mock_tuning: None,  # noqa: ARG002
    ) -> Generator[tuple[ComicBookLoader, _DeferringScheduler]]:
        scheduler = _DeferringScheduler()
        with patch.object(loader_module, get_max_worker_count.__name__, return_value=1):
            loader = ComicBookLoader(
                reader_settings=mock_reader_settings,
                on_first_image_loaded=mock_callbacks["on_first_image_loaded"],
                on_all_images_loaded=mock_callbacks["on_all_images_loaded"],
                on_load_error=mock_callbacks["on_load_error"],
                scheduler=scheduler,
                cursor=recording_cursor,
            )
            yield loader, scheduler
            loader.stop_now()

    @staticmethod
    def _fail_a_load(
        loader: ComicBookLoader, page_map_and_order: tuple[OrderedDict[str, Any], list[str]]
    ) -> FakePageImageSource:
        source = FakePageImageSource(fail=True)
        page_map, load_order = page_map_and_order
        loader.set_comic(source, load_order, page_map, archive_desc="failing.cbz")
        thread = loader._thread
        assert thread is not None
        _join_thread(thread)
        return source

    def test_the_close_and_the_report_wait_for_the_ui_thread(
        self,
        deferring_loader: tuple[ComicBookLoader, _DeferringScheduler],
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        loader, scheduler = deferring_loader
        source = self._fail_a_load(loader, page_map_and_order)

        # The thread has finished, but it touched nothing the UI thread reads.
        assert not source.closed
        assert loader._current_comic_desc == "failing.cbz"
        assert len(loader._images) == 2  # noqa: PLR2004
        mock_callbacks["on_load_error"].assert_not_called()
        assert loader._load.stop is True

        scheduler.run_pending()

        assert source.closed
        assert loader._current_comic_desc == ""
        assert loader._images == []
        assert loader._thread is None
        mock_callbacks["on_load_error"].assert_called_once_with()

    def test_the_error_of_a_comic_since_replaced_is_dropped(
        self,
        deferring_loader: tuple[ComicBookLoader, _DeferringScheduler],
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        loader, scheduler = deferring_loader
        self._fail_a_load(loader, page_map_and_order)

        # The next comic is opened before the Clock has run the failed one's close.
        next_source = FakePageImageSource()
        page_map, load_order = page_map_and_order
        loader.set_comic(next_source, load_order, page_map, archive_desc="next.cbz")
        thread = loader._thread
        assert thread is not None  # the finished thread was let go: the load started
        _join_thread(thread)

        scheduler.run_pending()

        assert not next_source.closed
        assert loader._current_comic_desc == "next.cbz"
        mock_callbacks["on_load_error"].assert_not_called()
        assert "Dropped the load error of a comic since superseded or closed." in loguru_sink

    def test_the_error_of_a_comic_closed_then_replaced_is_dropped(
        self,
        deferring_loader: tuple[ComicBookLoader, _DeferringScheduler],
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        """A close and an open between the error and its report are two new comics.

        Counted the other way, the close would undo the open's count and the stale
        report would close the comic now open.
        """
        loader, scheduler = deferring_loader
        self._fail_a_load(loader, page_map_and_order)

        loader.close_comic()
        next_source = FakePageImageSource()
        page_map, load_order = page_map_and_order
        loader.set_comic(next_source, load_order, page_map, archive_desc="next.cbz")
        assert loader._thread is not None
        _join_load(loader)
        scheduler.run_pending()

        assert not next_source.closed
        assert loader._current_comic_desc == "next.cbz"
        mock_callbacks["on_load_error"].assert_not_called()

    def test_the_error_of_a_comic_since_closed_is_dropped(
        self,
        deferring_loader: tuple[ComicBookLoader, _DeferringScheduler],
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        """The reader closed first: a report now would raise for a comic already gone."""
        loader, scheduler = deferring_loader
        self._fail_a_load(loader, page_map_and_order)

        loader.close_comic()
        scheduler.run_pending()

        mock_callbacks["on_load_error"].assert_not_called()


# ---------------------------------------------------------------------------
# The prefetch window and its submission bookkeeping
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def _a_fixed_window(size: int) -> Generator[None]:
    """Hold the prefetch window at `size` pages, whatever this machine's memory says."""
    with patch.object(loader_module, get_prefetch_tuning.__name__) as get_tuning:
        tuning = get_tuning.return_value
        tuning.get_initial_dynamic_window.return_value = size
        tuning.get_new_dynamic_window.return_value = (50.0, size)
        tuning.get_peak_memory_growth_mib.return_value = 0.0
        yield


class TestPrefetchWindow:
    """`_load_pages` keeps a sliding window of in-flight page loads."""

    def test_the_tuning_is_asked_for_this_load_s_workers_and_page_count(
        self, loader: ComicBookLoader
    ) -> None:
        page_map, load_order = _make_indexed_page_map(4)

        with patch.object(loader_module, get_prefetch_tuning.__name__) as get_tuning:
            tuning = get_tuning.return_value
            tuning.get_initial_dynamic_window.return_value = 2
            tuning.get_new_dynamic_window.return_value = (50.0, 2)
            tuning.get_peak_memory_growth_mib.return_value = 1.0

            loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="t.cbz")
            assert loader._thread is not None
            _join_load(loader)

        # One worker (patched to 1 in the fixture), four pages.
        get_tuning.assert_called_once_with(1, 4)
        # The window is re-read each round, seeded with the window in force.
        assert tuning.get_new_dynamic_window.call_args_list[0].args == (2,)

    def test_the_worker_count_never_exceeds_the_page_count(self, loader: ComicBookLoader) -> None:
        """A two-page comic must not spin up the full pool."""
        loader._max_worker_count = 8

        assert loader.get_worker_count_for_pages(2) == 2  # noqa: PLR2004
        assert loader.get_worker_count_for_pages(20) == 8  # noqa: PLR2004

    def test_every_page_is_submitted_exactly_once(self, loader: ComicBookLoader) -> None:
        """The `submitted` set is what stops a refill re-fetching a queued page."""
        page_map, load_order = _make_indexed_page_map(6)
        source = FakePageImageSource()

        loader.set_comic(source, load_order, page_map, archive_desc="t.cbz")
        assert loader._thread is not None
        _join_load(loader)

        assert source.load_count == 6  # noqa: PLR2004
        assert all(entry is not None for entry in loader._images)

    def test_the_window_caps_how_many_loads_are_in_flight(
        self, loader: ComicBookLoader, in_flight_at_each_wait: queue.Queue[int]
    ) -> None:
        """With a window of 2 and workers to spare, exactly 2 pages load at once."""
        page_map, load_order = _make_indexed_page_map(5)
        # Page 0 goes alone; the rest cannot finish unless they have company, so a
        # window that let in only one at a time would break the barrier and the load.
        together = threading.Barrier(2, timeout=5.0)

        class TwoAtATimeSource(FakePageImageSource):
            def load_page_image(self, page_info: PageInfo) -> PageImage:
                if page_info.page_index > 0:
                    together.wait()
                return _fake_page()

        # More workers than the window, so the window is the binding constraint.
        loader._max_worker_count = 4
        loader.set_comic(TwoAtATimeSource(), load_order, page_map, archive_desc="t.cbz")
        assert loader._thread is not None
        _join_load(loader)

        assert not together.broken
        assert max(in_flight_at_each_wait.queue) == 2  # noqa: PLR2004
        assert all(entry is not None for entry in loader._images)

    def test_a_page_is_delivered_while_a_slower_one_is_still_loading(
        self, loader: ComicBookLoader
    ) -> None:
        """Each page is handed over as it lands, not once the whole window has."""
        page_map, load_order = _make_indexed_page_map(2)
        release = threading.Event()

        class SlowSecondPage(FakePageImageSource):
            def load_page_image(self, page_info: PageInfo) -> PageImage:
                if page_info.page_index == 1:
                    release.wait(timeout=5.0)
                return _fake_page()

        loader._max_worker_count = 2
        loader.set_comic(SlowSecondPage(), load_order, page_map, archive_desc="t.cbz")
        try:
            assert loader._image_loaded_events[0].wait(2.0)
            assert not loader._image_loaded_events[1].is_set()
        finally:
            release.set()
        assert loader._thread is not None
        _join_load(loader)
        assert loader._image_loaded_events[1].is_set()

    def test_the_first_page_callback_fires_once_for_the_first_page_only(
        self, loader: ComicBookLoader, mock_callbacks: dict[str, MagicMock]
    ) -> None:
        """Three pages: a mis-aimed comparison would fire it for the other two."""
        page_map, load_order = _make_indexed_page_map(3)

        loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="t.cbz")
        assert loader._thread is not None
        _join_load(loader)

        mock_callbacks["on_first_image_loaded"].assert_called_once()

    def test_a_priority_request_for_a_loaded_page_is_dropped_not_refetched(
        self, loader: ComicBookLoader
    ) -> None:
        """A stale queue entry must be skipped without re-submitting the page."""
        page_map, load_order = _make_indexed_page_map(4)
        started = threading.Event()
        release = threading.Event()
        source = OrderRecordingSource(block_index=0, started=started, release=release)

        loader.set_comic(source, load_order, page_map, archive_desc="t.cbz")
        assert started.wait(2.0)
        # Queue the page that is *currently* being loaded, plus a later one.
        loader.prioritize_page("0")
        loader.prioritize_page("3")
        release.set()

        assert loader._thread is not None
        _join_load(loader)

        # Page 0 is not fetched twice, and every page still arrives exactly once.
        assert sorted(source.load_order) == [0, 1, 2, 3]

    def test_a_page_pulled_forward_is_skipped_when_the_normal_order_reaches_it(
        self, loader: ComicBookLoader
    ) -> None:
        """Skipping a already-submitted key must not abandon the rest of the order.

        Prioritizing a *middle* page is what exposes this: the normal load order
        later walks onto that page, has to step over it, and must keep going to the
        pages behind it. Stopping there instead would strand them unloaded.
        """
        page_map, load_order = _make_indexed_page_map(6)
        started = threading.Event()
        release = threading.Event()
        source = OrderRecordingSource(block_index=0, started=started, release=release)

        loader.set_comic(source, load_order, page_map, archive_desc="t.cbz")
        assert started.wait(2.0)
        loader.prioritize_page("2")
        release.set()

        assert loader._thread is not None
        _join_load(loader)

        assert sorted(source.load_order) == [0, 1, 2, 3, 4, 5]
        assert all(entry is not None for entry in loader._images)

    def test_a_stale_priority_entry_does_not_discard_the_ones_behind_it(
        self, loader: ComicBookLoader
    ) -> None:
        """The drain loop skips spent entries; it must not stop at the first one.

        The user can navigate back onto a page that is already being fetched. That
        request is dropped, but any genuinely new request queued behind it still has
        to be honoured.
        """
        page_map, load_order = _make_indexed_page_map(6)
        started = threading.Event()
        release = threading.Event()
        source = OrderRecordingSource(block_index=0, started=started, release=release)

        loader.set_comic(source, load_order, page_map, archive_desc="t.cbz")
        assert started.wait(2.0)
        loader.prioritize_page("0")  # already in flight - a spent entry
        loader.prioritize_page("5")  # queued behind it, and genuinely new
        release.set()

        assert loader._thread is not None
        _join_load(loader)

        order = source.load_order
        assert sorted(order) == [0, 1, 2, 3, 4, 5]
        # The live request behind the spent one still jumped the queue.
        assert order.index(5) < order.index(4)

    def test_with_one_page_in_flight_a_page_pulled_forward_still_lets_the_rest_load(
        self, loader: ComicBookLoader
    ) -> None:
        """With nothing else in flight, stopping at the skipped page would end the load.

        The machine's own window keeps other pages in flight, which would hide a stop
        there: they come back, and the order is walked on from where it left off.
        """
        page_map, load_order = _make_indexed_page_map(6)
        started = threading.Event()
        release = threading.Event()
        source = OrderRecordingSource(block_index=0, started=started, release=release)

        with _a_fixed_window(1):
            loader.set_comic(source, load_order, page_map, archive_desc="t.cbz")
            assert started.wait(2.0)
            loader.prioritize_page("2")
            release.set()
            assert loader._thread is not None
            _join_load(loader)

        assert source.load_order == [0, 2, 1, 3, 4, 5]

    def test_with_one_page_in_flight_the_live_request_behind_a_spent_one_goes_next(
        self, loader: ComicBookLoader
    ) -> None:
        """The spent entry is skipped for the next request, not for the next page in order."""
        page_map, load_order = _make_indexed_page_map(6)
        started = threading.Event()
        release = threading.Event()
        source = OrderRecordingSource(block_index=0, started=started, release=release)

        with _a_fixed_window(1):
            loader.set_comic(source, load_order, page_map, archive_desc="t.cbz")
            assert started.wait(2.0)
            loader.prioritize_page("0")  # already in flight - a spent entry
            loader.prioritize_page("5")
            release.set()
            assert loader._thread is not None
            _join_load(loader)

        assert source.load_order == [0, 5, 1, 2, 3, 4]

    def test_a_failed_page_cancels_the_pages_still_queued_behind_it(
        self, loader: ComicBookLoader, mock_callbacks: dict[str, MagicMock]
    ) -> None:
        """Nothing is read for a comic that has already failed.

        One worker, a window of three: page 1 fails while 2 and 3 wait their turn.
        Page 2 holds its worker until the shutdown starts, so page 3 is still queued
        when the shutdown is asked to cancel it.
        """
        page_map, load_order = _make_indexed_page_map(4)
        shutting_down = threading.Event()

        class FailingSecondPageSource(FakePageImageSource):
            def __init__(self) -> None:
                super().__init__()
                self.loaded: list[int] = []

            def load_page_image(self, page_info: PageInfo) -> PageImage:
                if page_info.page_index == 1:
                    msg = "Simulated unreadable page"
                    raise RuntimeError(msg)
                if page_info.page_index == 2:  # noqa: PLR2004
                    shutting_down.wait(timeout=5.0)
                self.loaded.append(page_info.page_index)
                return super().load_page_image(page_info)

        class ShutdownSignallingExecutor(ThreadPoolExecutor):
            def shutdown(self, wait: bool = True, *, cancel_futures: bool = False) -> None:
                shutting_down.set()
                super().shutdown(wait=wait, cancel_futures=cancel_futures)

        source = FailingSecondPageSource()
        # The failed load's close and report are handed to the UI thread: held here.
        scheduler = _DeferringScheduler()
        loader._scheduler = scheduler
        with (
            _a_fixed_window(3),
            patch.object(loader_module, "ThreadPoolExecutor", ShutdownSignallingExecutor),
        ):
            loader.set_comic(source, load_order, page_map, archive_desc="t.cbz")
            assert loader._thread is not None
            _join_load(loader)
        scheduler.run_pending()

        assert 3 not in source.loaded  # noqa: PLR2004
        assert source.loaded[0] == 0
        assert mock_callbacks["on_load_error"].call_count == 1

    def test_stopping_mid_load_leaves_the_remaining_pages_unloaded(
        self, loader: ComicBookLoader, mock_callbacks: dict[str, MagicMock]
    ) -> None:
        """The stop check runs before each delivery, so later pages never land."""
        page_map, load_order = _make_indexed_page_map(6)
        first_done = threading.Event()

        class StopAfterFirstSource(FakePageImageSource):
            def load_page_image(self, page_info: PageInfo) -> PageImage:
                result = super().load_page_image(page_info)
                if page_info.page_index == 0:
                    first_done.set()
                else:
                    # Held until the stop, not for a time the test must then beat.
                    deadline = time.monotonic() + _LOAD_JOIN_TIMEOUT_SECS
                    while not loader._load.stop and time.monotonic() < deadline:
                        time.sleep(0.001)
                return result

        loader.set_comic(StopAfterFirstSource(), load_order, page_map, archive_desc="t.cbz")
        assert first_done.wait(_LOAD_JOIN_TIMEOUT_SECS)
        loader.stop_now()

        # The first page may have landed before the stop; none after it can have.
        assert loader._images[1:] == [None] * 5
        mock_callbacks["on_all_images_loaded"].assert_not_called()


# ---------------------------------------------------------------------------
# Lifecycle: thread creation, stop, close
# ---------------------------------------------------------------------------


class TestLoaderLifecycle:
    def test_the_loading_thread_is_a_daemon(
        self, loader: ComicBookLoader, page_map_and_order: tuple[OrderedDict[str, Any], list[str]]
    ) -> None:
        """A non-daemon loader thread would keep the app alive after the window closes."""
        page_map, load_order = page_map_and_order

        loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="t.cbz")
        thread = loader._thread
        assert thread is not None

        assert thread.daemon is True
        _join_thread(thread)

    def test_a_second_load_does_not_start_a_rival_thread(self, loader: ComicBookLoader) -> None:
        """`_start_loading_thread` is a no-op while a load is already running."""
        page_map, load_order = _make_indexed_page_map(3)
        started = threading.Event()
        release = threading.Event()
        source = OrderRecordingSource(block_index=0, started=started, release=release)

        loader.set_comic(source, load_order, page_map, archive_desc="t.cbz")
        assert started.wait(2.0)
        running = loader._thread

        loader._start_loading_thread()

        assert loader._thread is running
        release.set()
        assert running is not None
        _join_thread(running)

    def test_stop_now_waits_a_bounded_time_for_the_thread(self, loader: ComicBookLoader) -> None:
        """An unbounded join would hang the UI thread on a wedged loader."""
        thread = MagicMock()
        # Alive for the guard, dead once joined - so no "did not terminate" error.
        thread.is_alive.side_effect = [True, False]
        loader._thread = thread

        loader.stop_now()

        thread.join.assert_called_once_with(timeout=2.0)

    def test_stop_now_clears_the_thread_and_restores_the_cursor(
        self, loader: ComicBookLoader, recording_cursor: RecordingCursor
    ) -> None:
        thread = MagicMock()
        thread.is_alive.return_value = False
        loader._thread = thread

        loader.stop_now()

        assert loader._thread is None
        assert recording_cursor.states[-1] == "normal"

    def test_stop_now_is_idempotent(self, loader: ComicBookLoader, loguru_sink: list[str]) -> None:
        """Already stopped, with no thread left, a second stop does nothing at all."""
        loader.stop_now()
        loguru_sink.clear()

        loader.stop_now()

        assert loguru_sink == []
        assert loader._load.stop is True

    def test_a_thread_still_alive_after_a_stop_is_joined(self, loader: ComicBookLoader) -> None:
        """Regression: the loader thread stops itself on a load error, with its stop flag raised.

        A stop that returned early on the flag never joined that thread, and the next
        comic's load was refused as "already in progress" with no error reported.
        """
        loader._load.stop = True
        thread = MagicMock()
        thread.is_alive.side_effect = [True, False]
        loader._thread = thread

        loader.stop_now()

        thread.join.assert_called_once_with(timeout=2.0)
        assert loader._thread is None

    def test_set_comic_clears_a_previous_stop(
        self, loader: ComicBookLoader, page_map_and_order: tuple[OrderedDict[str, Any], list[str]]
    ) -> None:
        """Reusing the loader after a stop must actually re-enable loading."""
        page_map, load_order = page_map_and_order
        loader.stop_now()
        assert loader._load.stop is True

        loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="second.cbz")
        assert loader._thread is not None
        _join_load(loader)

        assert loader._load.stop is False
        assert all(entry is not None for entry in loader._images)

    def test_close_comic_resets_the_description_to_empty(
        self, loader: ComicBookLoader, page_map_and_order: tuple[OrderedDict[str, Any], list[str]]
    ) -> None:
        """A second close must short-circuit rather than re-run the teardown."""
        page_map, load_order = page_map_and_order
        source = FakePageImageSource()
        loader.set_comic(source, load_order, page_map, archive_desc="t.cbz")
        assert loader._thread is not None
        _join_load(loader)

        loader.close_comic()

        assert loader._current_comic_desc == ""
        assert loader._image_source is None
        assert loader._images == []
        assert loader._image_loaded_events == []


class TestInitDataWiring:
    def test_the_volume_archives_are_built_from_settings_and_bundled_overrides(
        self,
        loader: ComicBookLoader,
        mock_reader_settings: MagicMock,
        mock_sys_file_paths: MagicMock,
    ) -> None:
        """Three positional arguments that are easy to transpose and never asserted."""
        mock_reader_settings.use_prebuilt_archives = False

        with patch.object(loader_module, FantagraphicsVolumeArchives.__name__) as archives:
            loader.init_data()

        archives.assert_called_once_with(
            mock_reader_settings.fantagraphics_volumes_dir,
            mock_sys_file_paths.get_barks_reader_fantagraphics_overrides_root_dir.return_value,
            loader_module.ALL_FANTA_VOLUMES,
        )
        assert loader._fanta_volume_archives is archives.return_value

    def test_every_fantagraphics_volume_is_requested(self) -> None:
        """The reader loads the whole run; a short list would hide later volumes."""
        from barks_fantagraphics.fanta_comics_info import (  # noqa: PLC0415
            FIRST_VOLUME_NUMBER,
            LAST_VOLUME_NUMBER,
        )

        assert loader_module.ALL_FANTA_VOLUMES[0] == FIRST_VOLUME_NUMBER
        assert loader_module.ALL_FANTA_VOLUMES[-1] == LAST_VOLUME_NUMBER
        assert len(loader_module.ALL_FANTA_VOLUMES) == (
            LAST_VOLUME_NUMBER - FIRST_VOLUME_NUMBER + 1
        )


class TestMissingVolumeErrorContents:
    def test_the_error_names_the_volume_and_the_title(
        self, loader: ComicBookLoader, mock_reader_settings: MagicMock
    ) -> None:
        """The dialog is built from these two fields, so they must be the real ones."""
        from barks_fantagraphics.barks_titles import Titles  # noqa: PLC0415
        from barks_fantagraphics.fanta_comics_info import (  # noqa: PLC0415
            get_fanta_volume_from_str,
        )
        from barks_reader.core.fantagraphics_volumes import MissingVolumeError  # noqa: PLC0415

        mock_reader_settings.use_prebuilt_archives = False
        fake_archive = MagicMock()
        fake_archive.is_missing = True
        fake_archive.page_source_for.return_value = PageSource(PageSourceKind.ARCHIVE, None)

        archives = MagicMock()
        archives.get_fantagraphics_archive.return_value = fake_archive
        loader._fanta_volume_archives = archives

        fanta_info = _make_fanta_info(volume="FANTA_12")
        fanta_info.comic_book_info.title = Titles.LOST_IN_THE_ANDES

        with pytest.raises(MissingVolumeError) as excinfo:
            loader.resolve_archive_for_comic(
                fanta_info, _make_page_map(), use_fantagraphics_overrides=True
            )

        assert excinfo.value.missing_vol == get_fanta_volume_from_str("FANTA_12")
        assert excinfo.value.title == Titles.LOST_IN_THE_ANDES


class TestDoublePageCompositing:
    def test_the_composite_is_built_from_the_pages_own_pixels(
        self, loader: ComicBookLoader
    ) -> None:
        """The spread is composed per turn from the loaded pixels, with no decode first."""
        from PIL import Image  # noqa: PLC0415

        loader._images = [PageImage(2, 1, "RGB", bytes(6)), PageImage(2, 1, "RGB", bytes(6))]
        composite = Image.new("RGB", (4, 1), (7, 8, 9))

        with patch.object(
            loader_module, "build_double_page_image", return_value=composite
        ) as compose:
            spread = loader.get_double_page_image_ready_for_reading(0, 1)

        left, right = compose.call_args.args
        assert (left.size, left.mode, left.tobytes()) == ((2, 1), "RGB", bytes(6))
        assert (right.size, right.tobytes()) == ((2, 1), bytes(6))
        assert spread == PageImage.from_pil(composite)


class PageCancellingSource(FakePageImageSource):
    """A source whose load of one page is cancelled, as an executor shutdown would."""

    def __init__(self, cancelled_index: int) -> None:
        super().__init__()
        self._cancelled_index = cancelled_index

    def load_page_image(self, page_info: PageInfo) -> PageImage:
        if page_info.page_index == self._cancelled_index:
            msg = "cancelled"
            raise CancelledError(msg)
        return super().load_page_image(page_info)


class TestPrefetchLoop:
    """The background loop's rarer ways out: a smaller window, a cancel, a stop."""

    def test_a_window_that_shrinks_mid_load_still_loads_every_page(
        self,
        loader: ComicBookLoader,
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        """Memory pressure narrows the window: new loads wait for room, none are lost."""
        tuning = MagicMock()
        tuning.get_initial_dynamic_window.return_value = 2
        tuning.get_new_dynamic_window.return_value = (900.0, 1)
        tuning.get_peak_memory_growth_mib.return_value = 12.5
        source = FakePageImageSource()

        with patch.object(loader_module, get_prefetch_tuning.__name__, return_value=tuning):
            _run_load(loader, _make_indexed_page_map(4), source)

        assert source.load_count == 4  # noqa: PLR2004
        mock_callbacks["on_all_images_loaded"].assert_called_once()
        mock_callbacks["on_load_error"].assert_not_called()

    def test_the_pool_holds_the_worker_count_for_the_comic(self, loader: ComicBookLoader) -> None:
        """Python's default pool (up to 32 threads) would ignore the chosen count."""
        sizes: list[int | None] = []

        class _RecordingPool(ThreadPoolExecutor):
            def __init__(self, max_workers: int | None = None, **kwargs: Any) -> None:  # noqa: ANN401
                sizes.append(max_workers)
                super().__init__(max_workers=max_workers, **kwargs)

        with patch.object(loader_module, "ThreadPoolExecutor", _RecordingPool):
            _run_load(loader, _make_indexed_page_map(3), FakePageImageSource())

        assert sizes == [loader.get_worker_count_for_pages(3)]

    def test_a_page_cancelled_without_a_stop_fails_the_load(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        # The failed load's close and report are the UI thread's to run, as in the app.
        loader._scheduler = _DeferringScheduler()
        _run_load(loader, page_map_and_order, PageCancellingSource(cancelled_index=1))

        assert "Page 1 cancelled." in loguru_sink
        mock_callbacks["on_all_images_loaded"].assert_not_called()
        mock_callbacks["on_load_error"].assert_called_once_with()

    def test_a_stop_as_the_first_page_shows_loads_no_more(
        self,
        loader: ComicBookLoader,
        mock_callbacks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        """Closing the comic the moment it becomes readable: nothing more is fetched."""

        def close_on_first_page() -> None:
            loader._load.stop = True

        mock_callbacks["on_first_image_loaded"].side_effect = close_on_first_page
        source = FakePageImageSource()
        tuning = MagicMock()
        tuning.get_initial_dynamic_window.return_value = 1
        tuning.get_new_dynamic_window.return_value = (50.0, 1)
        tuning.get_peak_memory_growth_mib.return_value = 12.5

        with patch.object(loader_module, get_prefetch_tuning.__name__, return_value=tuning):
            _run_load(loader, _make_indexed_page_map(3), source)

        assert source.load_count == 1
        mock_callbacks["on_first_image_loaded"].assert_called_once()
        mock_callbacks["on_all_images_loaded"].assert_not_called()
        assert any(
            m.startswith("Image loading stopped before all images loaded.") for m in loguru_sink
        )


class _GatedSource(FakePageImageSource):
    """A source whose every page waits for the test, then gives this source's own page."""

    def __init__(self, *, error: Exception | None = None) -> None:
        super().__init__()
        self.page = _fake_page()
        self.entered = threading.Event()
        self.release = threading.Event()
        self._error = error

    def load_page_image(self, page_info: PageInfo) -> PageImage:  # noqa: ARG002
        self.entered.set()
        self.release.wait(timeout=5.0)
        if self._error is not None:
            raise self._error
        return self.page


class TestAThreadThatOutlivesItsStop:
    """A decode slower than the join leaves the old thread running beside the next comic's.

    Regression: every load shared one stop flag and read the loader's current comic, so
    opening the next comic cleared the flag and brought the old thread back to life.
    """

    @pytest.fixture(autouse=True)
    def _short_join(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(loader_module, "_LOADER_JOIN_TIMEOUT_SECS", 0.05)

    @staticmethod
    def _open_over_a_stuck_load(
        loader: ComicBookLoader, old: _GatedSource, new: _GatedSource
    ) -> tuple[threading.Thread, threading.Thread]:
        """Open *new* while *old*'s page is still decoding, past the join's patience."""
        page_map, load_order = _make_indexed_page_map(3)
        loader.set_comic(old, load_order, page_map, archive_desc="old.cbz")
        assert old.entered.wait(2.0)
        old_thread = loader._thread
        assert old_thread is not None

        loader.set_comic(new, load_order, page_map, archive_desc="new.cbz")
        assert new.entered.wait(2.0)
        new_thread = loader._thread
        assert new_thread is not None
        assert new_thread is not old_thread
        assert old_thread.is_alive()
        return old_thread, new_thread

    def test_its_pages_never_reach_the_next_comic(
        self,
        loader: ComicBookLoader,
        mock_callbacks: dict[str, MagicMock],
        recording_cursor: RecordingCursor,
    ) -> None:
        old, new = _GatedSource(), _GatedSource()
        old_thread, new_thread = self._open_over_a_stuck_load(loader, old, new)

        old.release.set()
        _join_thread(old_thread)
        # The next comic is still loading: the old thread leaving must not say otherwise.
        assert recording_cursor.states[-1] == "busy"

        new.release.set()
        _join_thread(new_thread)

        assert [page is new.page for page in loader._images] == [True, True, True]
        mock_callbacks["on_first_image_loaded"].assert_called_once_with()
        mock_callbacks["on_all_images_loaded"].assert_called_once_with()
        mock_callbacks["on_load_error"].assert_not_called()

    def test_a_source_that_finishes_opening_after_the_close_is_closed_again(
        self, loader: ComicBookLoader
    ) -> None:
        """The close found nothing to close yet, so the thread must not leave it open."""

        class SlowToOpenSource(FakePageImageSource):
            def __init__(self) -> None:
                super().__init__()
                self.entered = threading.Event()
                self.release = threading.Event()
                self.holds_a_file = False

            def open(self) -> None:
                self.entered.set()
                self.release.wait(timeout=5.0)
                self.holds_a_file = True

            def close(self) -> None:
                self.holds_a_file = False

        source = SlowToOpenSource()
        page_map, load_order = _make_indexed_page_map(2)
        loader.set_comic(source, load_order, page_map, archive_desc="slow.cbz")
        assert source.entered.wait(2.0)
        thread = loader._thread
        assert thread is not None

        loader.close_comic()
        source.release.set()
        _join_thread(thread)

        assert source.holds_a_file is False
        assert source.load_count == 0  # and it did not go on to load the closed comic

    def test_its_failure_does_not_close_the_next_comic(
        self,
        loader: ComicBookLoader,
        mock_callbacks: dict[str, MagicMock],
    ) -> None:
        old = _GatedSource(error=zipfile.BadZipFile("truncated"))
        new = _GatedSource()
        old_thread, new_thread = self._open_over_a_stuck_load(loader, old, new)

        old.release.set()
        _join_thread(old_thread)

        mock_callbacks["on_load_error"].assert_not_called()
        assert loader._current_comic_desc == "new.cbz"

        new.release.set()
        _join_thread(new_thread)
        assert [page is new.page for page in loader._images] == [True, True, True]
        mock_callbacks["on_all_images_loaded"].assert_called_once_with()


def test_a_regrown_window_fills_at_once(loader: ComicBookLoader) -> None:
    """Regression: one submit per landed page left in-flight loads stuck at their lowest."""
    page_map, load_order = _make_indexed_page_map(5)
    # Down to one for page 1, then back up to three for pages 2 to 4.
    windows = iter([1, 3])
    barrier = threading.Barrier(3)
    lock = threading.Lock()
    in_flight = 0
    peak = 0

    class BarrierSource(FakePageImageSource):
        def load_page_image(self, page_info: PageInfo) -> PageImage:
            nonlocal in_flight, peak
            if page_info.page_index >= 2:  # noqa: PLR2004
                with lock:
                    in_flight += 1
                    peak = max(peak, in_flight)
                with contextlib.suppress(threading.BrokenBarrierError):
                    barrier.wait(timeout=1.0)
                with lock:
                    in_flight -= 1
            return _fake_page()

    loader._max_worker_count = 3
    with patch.object(loader_module, get_prefetch_tuning.__name__) as get_tuning:
        tuning = get_tuning.return_value
        tuning.get_initial_dynamic_window.return_value = 2
        tuning.get_new_dynamic_window.side_effect = lambda _window: (50.0, next(windows, 3))
        tuning.get_peak_memory_growth_mib.return_value = 1.0

        loader.set_comic(BarrierSource(), load_order, page_map, archive_desc="t.cbz")
        assert loader._thread is not None
        _join_load(loader)

    assert peak == 3  # noqa: PLR2004
    assert all(page is not None for page in loader._images)


class _FailingPageSource(FakePageImageSource):
    """A source that opens, then fails every page with the error it was given."""

    def __init__(self, error: Exception) -> None:
        super().__init__()
        self._error = error

    def load_page_image(self, page_info: PageInfo) -> PageImage:  # noqa: ARG002
        raise self._error


class TestAFailedPageKeepsItsErrorType:
    """Regression: a worker's error was rewrapped as CancelledError and lost its handler."""

    @pytest.fixture
    def fake_scheduler(self) -> _DeferringScheduler:
        return _DeferringScheduler()

    @pytest.mark.parametrize(
        ("error", "logged"),
        [
            (FileNotFoundError("gone"), 'Comic file not found: "t.cbz".'),
            (zipfile.BadZipFile("bad"), 'Bad zip file: "t.cbz".'),
            (KeyError("p1"), 'A page is missing from its archive or page map in "t.cbz".'),
        ],
        ids=["file-not-found", "bad-zip", "key-error"],
    )
    def test_the_typed_handler_reports_it(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
        loguru_sink: list[str],
        error: Exception,
        logged: str,
    ) -> None:
        _run_load(loader, page_map_and_order, _FailingPageSource(error))

        # A logged exception's record goes on to hold its traceback.
        assert any(line.startswith(logged) for line in loguru_sink)
        assert "Error loading page 0." in loguru_sink
        mock_callbacks["on_load_error"].assert_called_once_with()

    def test_the_catch_all_names_the_failing_code_not_the_rewrap(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        loguru_sink: list[str],
    ) -> None:
        _run_load(loader, page_map_and_order, _FailingPageSource(ValueError("bad pixels")))

        reports = [line for line in loguru_sink if line.startswith("Error loading comic at")]
        assert len(reports) == 1
        assert 'in "load_page_image"' in reports[0]


class TestAStaleCallbackIsDropped:
    """Regression: a callback posted just before a close ran on the closed or next comic."""

    @pytest.fixture
    def fake_scheduler(self) -> _DeferringScheduler:
        return _DeferringScheduler()

    def test_the_first_page_and_all_loaded_after_a_close_say_nothing(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
        fake_scheduler: _DeferringScheduler,
    ) -> None:
        page_map, load_order = page_map_and_order
        loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="t.cbz")
        assert loader._thread is not None
        _join_load(loader)
        assert len(fake_scheduler.pending) == 2  # noqa: PLR2004

        loader.close_comic()
        fake_scheduler.run_pending()

        mock_callbacks["on_first_image_loaded"].assert_not_called()
        mock_callbacks["on_all_images_loaded"].assert_not_called()

    def test_the_old_comics_callbacks_do_not_speak_for_the_next(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
        fake_scheduler: _DeferringScheduler,
    ) -> None:
        page_map, load_order = page_map_and_order
        _ = fake_scheduler
        loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="old.cbz")
        assert loader._thread is not None
        _join_load(loader)
        stale = list(fake_scheduler.pending)
        fake_scheduler.pending.clear()

        loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="new.cbz")
        _join_load(loader)
        for callback in stale:
            callback()

        mock_callbacks["on_first_image_loaded"].assert_not_called()
        mock_callbacks["on_all_images_loaded"].assert_not_called()

        fake_scheduler.run_pending()
        mock_callbacks["on_first_image_loaded"].assert_called_once_with()
        mock_callbacks["on_all_images_loaded"].assert_called_once_with()


class TestTheSourceIsClosed:
    def test_a_new_comic_closes_the_source_it_replaces(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
    ) -> None:
        """Regression: only a close closed it, leaving the zips to the garbage collector."""
        page_map, load_order = page_map_and_order
        old, new = FakePageImageSource(), FakePageImageSource()
        loader.set_comic(old, load_order, page_map, archive_desc="old.cbz")
        assert loader._thread is not None
        _join_load(loader)

        loader.set_comic(new, load_order, page_map, archive_desc="new.cbz")
        _join_load(loader)

        assert old.closed
        assert not new.closed

    def test_a_comic_set_with_no_description_still_closes(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
    ) -> None:
        """Regression: the log description doubled as the "a comic is open" flag."""
        page_map, load_order = page_map_and_order
        source = FakePageImageSource()
        loader.set_comic(source, load_order, page_map)
        assert loader._thread is not None
        _join_load(loader)

        loader.close_comic()

        assert source.closed
        assert loader._images == []


class TestLazyVolumeLoading:
    """Resolving with prebuilt comics turned off since boot scans the volumes then and there."""

    @staticmethod
    def _archives_with_nothing_missing() -> MagicMock:
        fake_archive = MagicMock()
        fake_archive.is_missing = False
        fake_archive.has_overrides.return_value = False
        archives = MagicMock()
        archives.get_fantagraphics_archive.return_value = fake_archive
        return archives

    def test_a_partial_library_does_not_stop_a_title_it_holds(
        self, loader: ComicBookLoader, mock_reader_settings: MagicMock, tmp_path: Path
    ) -> None:
        """Regression: MissingArchiveFilesError escaped the UI thread uncaught."""
        mock_reader_settings.use_prebuilt_archives = False
        archives = self._archives_with_nothing_missing()

        def load_with_a_volume_missing() -> None:
            loader._fanta_volume_archives = archives
            raise MissingArchiveFilesError([5], tmp_path)

        with patch.object(loader, "init_data", side_effect=load_with_a_volume_missing):
            _, volume = loader.resolve_archive_for_comic(
                _make_fanta_info(volume="FANTA_07"),
                _make_page_map(),
                use_fantagraphics_overrides=True,
            )

        assert volume is archives.get_fantagraphics_archive.return_value

    @pytest.mark.parametrize(
        "error",
        [
            DuplicateArchiveFilesError([5], Path("/volumes")),
            EmptyArchiveError(Path("/volumes/05.cbz")),
            RuntimeError("bad volume"),
        ],
        ids=["duplicate", "empty", "other"],
    )
    def test_any_other_scan_failure_says_the_scan_failed(
        self, loader: ComicBookLoader, mock_reader_settings: MagicMock, error: Exception
    ) -> None:
        """Regression: these reached the UI thread as whatever the scan happened to raise."""
        mock_reader_settings.use_prebuilt_archives = False
        with (
            patch.object(loader, "init_data", side_effect=error),
            pytest.raises(VolumeScanError, match=re.escape(str(error))),
        ):
            loader.resolve_archive_for_comic(
                _make_fanta_info(volume="FANTA_07"),
                _make_page_map(),
                use_fantagraphics_overrides=True,
            )

    def test_a_changed_volumes_folder_is_scanned_again(
        self, loader: ComicBookLoader, mock_reader_settings: MagicMock, tmp_path: Path
    ) -> None:
        """Regression: the settings' new folder was ignored until the app restarted."""
        mock_reader_settings.use_prebuilt_archives = False
        mock_reader_settings.fantagraphics_volumes_dir = tmp_path / "old"
        archives = self._archives_with_nothing_missing()
        with patch.object(
            loader_module, "FantagraphicsVolumeArchives", return_value=archives
        ) as made:
            loader.init_data()
            mock_reader_settings.fantagraphics_volumes_dir = tmp_path / "new"
            loader.resolve_archive_for_comic(
                _make_fanta_info(volume="FANTA_07"),
                _make_page_map(),
                use_fantagraphics_overrides=True,
            )

        assert [call.args[0] for call in made.call_args_list] == [
            tmp_path / "old",
            tmp_path / "new",
        ]

    def test_the_same_folder_is_not_scanned_twice(
        self, loader: ComicBookLoader, mock_reader_settings: MagicMock, tmp_path: Path
    ) -> None:
        mock_reader_settings.use_prebuilt_archives = False
        mock_reader_settings.fantagraphics_volumes_dir = tmp_path / "volumes"
        archives = self._archives_with_nothing_missing()
        with patch.object(
            loader_module, "FantagraphicsVolumeArchives", return_value=archives
        ) as made:
            loader.init_data()
            loader.resolve_archive_for_comic(
                _make_fanta_info(volume="FANTA_07"),
                _make_page_map(),
                use_fantagraphics_overrides=True,
            )

        made.assert_called_once()


class TestFailuresBeforeThePagesLoad:
    @pytest.fixture
    def fake_scheduler(self) -> _DeferringScheduler:
        return _DeferringScheduler()

    @pytest.mark.parametrize("failing", ["process_rss_mib", "set_busy"])
    def test_a_failure_starting_the_load_is_reported(
        self,
        loader: ComicBookLoader,
        page_map_and_order: tuple[OrderedDict[str, Any], list[str]],
        mock_callbacks: dict[str, MagicMock],
        failing: str,
    ) -> None:
        """Regression: they ran outside the try, so the thread died with no error callback."""
        target = loader_module if failing == "process_rss_mib" else RecordingCursor
        with patch.object(target, failing, side_effect=PermissionError("denied")):
            _run_load(loader, page_map_and_order)

        mock_callbacks["on_load_error"].assert_called_once()


def test_a_stop_landing_with_a_finished_page_drops_that_page(
    loader: ComicBookLoader,
    mock_callbacks: dict[str, MagicMock],
    loguru_sink: list[str],
) -> None:
    """The stop arrives between the page finishing and the loader handing it over."""
    page_map, load_order = _make_indexed_page_map(3)
    real_wait = loader_module.wait

    def stopping_wait(
        futures: Collection[Future[PageImage]], return_when: str
    ) -> tuple[set[Future[PageImage]], set[Future[PageImage]]]:
        finished = real_wait(futures, return_when=return_when)
        loader._load.stop = True
        return finished

    with patch.object(loader_module, real_wait.__name__, stopping_wait):
        loader.set_comic(FakePageImageSource(), load_order, page_map, archive_desc="t.cbz")
        assert loader._thread is not None
        _join_load(loader)

    assert "Stop flag set while handling page index 0." in loguru_sink
    assert loader._images == [None, None, None]
    mock_callbacks["on_first_image_loaded"].assert_not_called()
    mock_callbacks["on_all_images_loaded"].assert_not_called()
    mock_callbacks["on_load_error"].assert_not_called()


def test_a_page_landing_beside_a_failed_one_is_not_lost_to_the_report(
    loader: ComicBookLoader,
    mock_callbacks: dict[str, MagicMock],
) -> None:
    """Several workers: two pages done in one wait, the first failing, still one report."""
    loader._scheduler = _DeferringScheduler()
    page_map, load_order = _make_indexed_page_map(4)
    barrier = threading.Barrier(2)

    class TwoAtOnceSource(FakePageImageSource):
        def load_page_image(self, page_info: PageInfo) -> PageImage:
            if page_info.page_index in {1, 2}:
                barrier.wait(timeout=2.0)
            if page_info.page_index == 2:  # noqa: PLR2004
                msg = "gone"
                raise FileNotFoundError(msg)
            return _fake_page()

    loader._max_worker_count = 2
    _run_load(loader, (page_map, load_order), TwoAtOnceSource())

    mock_callbacks["on_load_error"].assert_called_once()
    mock_callbacks["on_all_images_loaded"].assert_not_called()
