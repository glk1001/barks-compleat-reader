"""The machine's properties, in groups (barks_reader.core.system_info)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING
from unittest.mock import patch

import barks_reader.core.system_info as system_info_module
import pytest
from barks_reader._version import VERSION
from barks_reader.core import log_markers
from barks_reader.core.screen_metrics import ScreenInfo
from barks_reader.core.system_info import (
    APP,
    DISPLAY,
    GRAPHICS,
    GROUP_ORDER,
    STORAGE,
    InfoGroup,
    cpu_name,
    filesystem_type,
    input_device_names,
    log_system_info,
    monitor_text,
    storage_text,
    system_info,
    system_info_lines,
    touchscreen_text,
    volumes_found_text,
    volumes_missing_text,
)

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class _Partition:
    mountpoint: str
    fstype: str


def _rows(groups: tuple[InfoGroup, ...], title: str) -> dict[str, str]:
    return dict(next(group for group in groups if group.title == title).rows)


def _screen(**changes: int | bool) -> ScreenInfo:
    values: dict[str, int | bool] = {
        "display": 0,
        "monitor_x": 0,
        "monitor_y": 0,
        "width_pixels": 1920,
        "height_pixels": 1080,
        "width_mm": 527,
        "height_mm": 296,
        "width_in": 21,
        "height_in": 12,
        "dpi": 93,
        "is_primary": True,
    }
    return ScreenInfo(**(values | changes))  # ty: ignore[invalid-argument-type]


class TestTheGroups:
    def test_they_come_in_the_one_order_with_the_app_first(self) -> None:
        titles = [group.title for group in system_info()]

        assert titles == [title for title in GROUP_ORDER if title in titles]
        assert titles[0] == APP
        assert _rows(system_info(), APP)["Reader version"] == VERSION

    def test_without_folders_or_a_window_there_is_no_storage_and_no_graphics(self) -> None:
        titles = [group.title for group in system_info()]

        assert STORAGE not in titles
        assert GRAPHICS not in titles

    def test_a_callers_probes_follow_the_groups_own(self) -> None:
        groups = system_info(
            extra={APP: [("Kivy", lambda: "2.3.1")], GRAPHICS: [("GL", lambda: 4)]}
        )

        assert "Kivy" in _rows(groups, APP)
        assert _rows(groups, GRAPHICS) == {"GL": "4"}

    def test_the_apps_rows_are_its_versions_then_its_folders_whoever_read_them(self) -> None:
        extra = {
            APP: [
                ("Kivy", lambda: "2.3.2"),
                ("Data pack", lambda: "6"),
                ("Log file", lambda: "/logs/app.log"),
                ("Something new", lambda: "x"),
            ]
        }

        assert list(_rows(system_info(extra=extra), APP)) == [
            "Reader version",
            "Build",
            "Python",
            "Kivy",
            "Data pack",
            "Working folder",
            "Log file",
            "Something new",
        ]

    def test_a_probe_with_nothing_to_say_has_no_row(self) -> None:
        groups = system_info(extra={GRAPHICS: [("Here", lambda: "x"), ("Not here", lambda: None)]})

        assert _rows(groups, GRAPHICS) == {"Here": "x"}

    def test_a_group_whose_probes_all_say_nothing_is_left_out(self) -> None:
        groups = system_info(extra={GRAPHICS: [("Not here", lambda: None)]})

        assert GRAPHICS not in [group.title for group in groups]

    def test_a_failed_probe_says_why_and_loses_no_other_row(self) -> None:
        def failing() -> object:
            msg = "no context"
            raise RuntimeError(msg)

        groups = system_info(
            extra={GRAPHICS: [("Vendor", failing), ("Renderer", lambda: "llvmpipe")]}
        )

        assert _rows(groups, GRAPHICS) == {
            "Vendor": "unknown (RuntimeError: no context)",
            "Renderer": "llvmpipe",
        }

    def test_each_monitor_has_a_row(self) -> None:
        screens = [_screen(), _screen(display=1, monitor_x=1920, is_primary=False)]
        with patch.object(system_info_module.SCREEN_METRICS, "SCREEN_INFO", screens):
            rows = _rows(system_info(), DISPLAY)

        assert rows["Monitors"] == "2"
        assert rows["Monitor 1"] == "1920x1080 at 0,0, primary, 527x296 mm, 93 dpi"
        assert rows["Monitor 2"] == "1920x1080 at 1920,0, 527x296 mm, 93 dpi"

    def test_a_folder_is_read_in_its_row_so_a_bad_setting_costs_only_that_row(
        self, tmp_path: Path
    ) -> None:
        def unreadable() -> Path:
            msg = "fanta_dir"
            raise KeyError(msg)

        groups = system_info(paths={"Good": lambda: tmp_path, "Bad": unreadable})

        rows = _rows(groups, STORAGE)
        assert rows["Good"].startswith(f"{tmp_path} (")
        assert rows["Bad"] == "unknown (KeyError: 'fanta_dir')"


class TestTheVolumes:
    WANTED = range(1, 32)

    def test_those_found_are_spans_and_a_count_of_those_wanted(self) -> None:
        found = [*range(1, 11), 13, *range(15, 32)]

        assert volumes_found_text(found, self.WANTED) == "1-10,13,15-31 (28 of 31)"
        assert volumes_missing_text(found, self.WANTED) == "11-12,14"

    def test_all_of_them_leaves_none_missing(self) -> None:
        assert volumes_found_text(self.WANTED, self.WANTED) == "1-31 (31 of 31)"
        assert volumes_missing_text(self.WANTED, self.WANTED) == "none"

    def test_none_of_them_says_none(self) -> None:
        assert volumes_found_text([], self.WANTED) == "none (0 of 31)"
        assert volumes_missing_text([], self.WANTED) == "1-31"


class TestAMonitorInALine:
    def test_one_of_unknown_physical_size_says_so(self) -> None:
        info = _screen(width_mm=0, height_mm=0, dpi=0, is_primary=False)

        assert monitor_text(info) == "1920x1080 at 0,0, physical size unknown"


class TestTheTouchscreen:
    def test_linux_names_the_devices_sysfs_has(self, tmp_path: Path) -> None:
        name_file = tmp_path / "event7" / "device" / "name"
        name_file.parent.mkdir(parents=True)
        name_file.write_text("Wacom HID 5319 Finger\n", encoding="utf-8")
        devices = ["/dev/input/event7", "/dev/input/event9"]  # the second has no name file
        with patch.object(system_info_module, "find_touchscreen_devices", return_value=devices):
            text = touchscreen_text("Linux", tmp_path)

        assert text == "yes (Wacom HID 5319 Finger, event9)"

    def test_linux_with_none_says_no(self, tmp_path: Path) -> None:
        assert touchscreen_text("Linux", tmp_path) == "no"

    @pytest.mark.parametrize(("touches", "text"), [(10, "yes (10 touch points)"), (0, "no")])
    def test_windows_asks_for_its_touch_points(self, touches: int, text: str) -> None:
        with patch.object(system_info_module, "windows_touch_points", return_value=touches):
            assert touchscreen_text("Windows") == text

    def test_another_system_says_it_is_not_detected_there(self) -> None:
        assert touchscreen_text("Darwin") == "not detected on Darwin"


class TestTheInputDevices:
    def test_each_name_once_in_the_kernels_order(self, tmp_path: Path) -> None:
        devices = tmp_path / "devices"
        devices.write_text(
            'I: Bus=0019\nN: Name="Power Button"\nH: Handlers=kbd event0\n\n'
            'N: Name="AT Translated Set 2 keyboard"\n\n'
            'N: Name="Power Button"\n\nN: Name=""\n',
            encoding="utf-8",
        )

        assert input_device_names(devices) == ["Power Button", "AT Translated Set 2 keyboard"]

    def test_none_where_the_kernel_has_no_list(self, tmp_path: Path) -> None:
        assert input_device_names(tmp_path / "missing") == []


class TestTheProcessor:
    def test_linux_gives_the_kernels_model_name(self, tmp_path: Path) -> None:
        cpu_info = tmp_path / "cpuinfo"
        cpu_info.write_text(
            "processor\t: 0\nmodel name\t: 12th Gen Intel(R) Core(TM) i5-1240P\n", encoding="utf-8"
        )

        assert cpu_name(cpu_info) == "12th Gen Intel(R) Core(TM) i5-1240P"

    def test_elsewhere_it_is_pythons_name_for_it(self, tmp_path: Path) -> None:
        with patch.object(system_info_module.platform, "processor", return_value="Apple M2"):
            assert cpu_name(tmp_path / "missing") == "Apple M2"


class TestStorage:
    def test_the_filesystem_is_the_deepest_mount_points(self, tmp_path: Path) -> None:
        inner = tmp_path / "mnt"
        partitions = [
            _Partition(str(tmp_path.anchor), "ext4"),
            _Partition(str(inner), "nfs4"),
            _Partition(str(tmp_path / "elsewhere"), "vfat"),
        ]

        assert filesystem_type(inner / "Books", partitions) == "nfs4"
        assert filesystem_type(inner, partitions) == "nfs4"
        assert filesystem_type(tmp_path / "other", partitions) == "ext4"

    def test_no_mount_point_holding_the_folder_gives_no_type(self, tmp_path: Path) -> None:
        assert filesystem_type(tmp_path, [_Partition(str(tmp_path / "x"), "ext4")]) == ""

    def test_of_two_mounted_at_one_point_it_is_the_later(self, tmp_path: Path) -> None:
        """An automatic mount's placeholder is listed first, then what it mounted there."""
        partitions = [_Partition(str(tmp_path), "auto"), _Partition(str(tmp_path), "nfs4")]

        assert filesystem_type(tmp_path / "Books", partitions) == "nfs4"

    def test_a_folder_in_a_line(self, tmp_path: Path) -> None:
        usage = type("Usage", (), {"free": 3 * 1024**3, "total": 8 * 1024**3})()
        with (
            patch.object(system_info_module.psutil, "disk_usage", return_value=usage),
            patch.object(
                system_info_module.psutil,
                "disk_partitions",
                return_value=[_Partition(str(tmp_path), "ext4")],
            ),
        ):
            text = storage_text(tmp_path)

        assert text == f"{tmp_path} (3.0 GiB free of 8.0 GiB, ext4 filesystem)"


class TestAsText:
    GROUPS = (
        InfoGroup("Display", (("Monitors", "1"), ("Monitor 1", "1920x1080 at 0,0"))),
        InfoGroup("Input", (("Touchscreen", "no"),)),
    )

    def test_a_line_a_row_led_by_its_group(self) -> None:
        assert system_info_lines(self.GROUPS) == [
            "Display: Monitors: 1",
            "Display: Monitor 1: 1920x1080 at 0,0",
            "Input: Touchscreen: no",
        ]

    def test_the_log_has_each_row_and_then_their_count(self, loguru_sink: list[str]) -> None:
        log_system_info(self.GROUPS)

        assert loguru_sink == [
            log_markers.SYSTEM_INFO_ROW.format(row="Display: Monitors: 1"),
            log_markers.SYSTEM_INFO_ROW.format(row="Display: Monitor 1: 1920x1080 at 0,0"),
            log_markers.SYSTEM_INFO_ROW.format(row="Input: Touchscreen: no"),
            log_markers.SYSTEM_INFO_LOGGED.format(count=3),
        ]
