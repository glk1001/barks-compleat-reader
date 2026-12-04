"""The System Info box: what only Kivy can read, and the box's two log lines."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from barks_reader.core import log_markers, system_info
from barks_reader.core.popup_frame import PopupSize
from barks_reader.core.system_info import InfoGroup
from barks_reader.ui import system_info_box

GROUPS = (InfoGroup("Display", (("Monitors", "1"),)),)


def _settings(tmp_path: Path) -> MagicMock:
    return MagicMock(
        reader_files_dir=tmp_path / "Reader Files",
        fantagraphics_volumes_dir=tmp_path / "Fanta",
        prebuilt_comics_dir=tmp_path / "Prebuilt",
    )


class TestWhatOnlyTheUiCanRead:
    def test_its_probes_are_for_the_app_the_display_and_the_graphics(self, tmp_path: Path) -> None:
        probes = system_info_box.kivy_probes(_settings(tmp_path))

        assert list(probes) == [
            system_info.APP,
            system_info.COMICS,
            system_info.DISPLAY,
            system_info.GRAPHICS,
        ]
        assert [label for label, _read in probes[system_info.GRAPHICS]] == [
            "OpenGL vendor",
            "OpenGL renderer",
            "OpenGL version",
            "Largest texture",
        ]

    def test_the_window_is_read_when_the_probe_is_not_before(self, tmp_path: Path) -> None:
        probes = dict(system_info_box.kivy_probes(_settings(tmp_path))[system_info.DISPLAY])
        with patch.object(
            system_info_box, "Window", MagicMock(width=900, height=1300, left=7, top=9)
        ):
            assert probes["Window size"]() == "900x1300"
            assert probes["Window position"]() == "7,9"

    @pytest.mark.parametrize(
        ("raw", "text"), [(b"Mesa Intel(R) Graphics", "Mesa Intel(R) Graphics"), (None, "None")]
    )
    def test_the_bytes_opengl_gives_become_text(self, raw: bytes | None, text: str) -> None:
        with patch.object(system_info_box, "glGetString", return_value=raw):
            assert system_info_box._gl_text(0) == text  # noqa: SLF001

    def test_the_log_file_and_config_folder_come_from_the_kivy_home(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("KIVY_HOME", str(tmp_path / "config" / "kivy"))
        app = dict(system_info_box.kivy_probes(_settings(tmp_path))[system_info.APP])
        paths = system_info_box.storage_paths(_settings(tmp_path))

        assert app["Log file"]() == tmp_path / "config" / "kivy" / "logs" / "barks-reader.log"
        assert paths["Config folder"]() == tmp_path / "config"
        assert paths["Reader Files"]() == tmp_path / "Reader Files"
        assert paths["Fantagraphics volumes"]() == tmp_path / "Fanta"

    def test_the_data_pack_is_its_version_and_date_or_not_versioned(self, tmp_path: Path) -> None:
        app = dict(system_info_box.kivy_probes(_settings(tmp_path))[system_info.APP])
        installed = MagicMock()
        installed.display.return_value = "Data pack 6 (29 Oct 2026)"
        with patch.object(system_info_box.data_pack, "read_installed", return_value=installed):
            assert app["Data pack"]() == "6 (29 Oct 2026)"
        with patch.object(system_info_box.data_pack, "read_installed", return_value=None):
            assert app["Data pack"]() == "not versioned"

    def test_the_volumes_are_those_with_a_file_in_the_folder_now(self, tmp_path: Path) -> None:
        settings = _settings(tmp_path)
        settings.use_prebuilt_archives = False
        fanta = tmp_path / "Fanta"
        fanta.mkdir()
        for volume in (*range(1, 11), 13, *range(15, 32)):
            (fanta / f"{volume:02d} - Carl Barks Vol. {volume}.cbz").touch()
        comics = dict(system_info_box.kivy_probes(settings)[system_info.COMICS])

        assert comics["Comic source"]() == "the Fantagraphics volumes"
        assert comics["Source folder"]() == fanta
        assert comics["Volumes found"]() == "1-10,13,15-31 (28 of 31)"
        assert comics["Volumes missing"]() == "11-12,14"

        (fanta / "12 - Carl Barks Vol. 12.cbz").touch()  # read when asked, not before
        assert comics["Volumes missing"]() == "11,14"

    def test_prebuilt_comics_are_said_to_be_what_is_read(self, tmp_path: Path) -> None:
        settings = _settings(tmp_path)
        settings.use_prebuilt_archives = True
        comics = dict(system_info_box.kivy_probes(settings)[system_info.COMICS])

        assert comics["Comic source"]() == "prebuilt comics"
        assert comics["Source folder"]() == tmp_path / "Prebuilt"
        assert comics["Volumes found"]() == "none (0 of 31)"  # no such folder

    def test_gathering_hands_the_folders_and_the_probes_to_the_core(self, tmp_path: Path) -> None:
        settings = _settings(tmp_path)
        with patch.object(system_info_box.system_info, "system_info", return_value=GROUPS) as read:
            assert system_info_box.gather_system_info(settings) == GROUPS

        assert list(read.call_args.kwargs["paths"]) == [
            "Reader Files",
            "Fantagraphics volumes",
            "Config folder",
        ]
        assert system_info.GRAPHICS in read.call_args.kwargs["extra"]


class TestTheBox:
    def test_it_logs_opening_and_dismissal_and_then_calls_back(
        self, loguru_sink: list[str]
    ) -> None:
        seen: list[str] = []
        with (
            patch.object(system_info_box, "SystemInfoContent") as content,
            patch.object(system_info_box, "show_standalone_popup") as show,
        ):
            system_info_box.show_system_info_box(
                GROUPS, Path("/art/about.png"), on_dismiss=lambda: seen.append(loguru_sink[-1])
            )
        assert log_markers.SYSTEM_INFO_BOX_OPENED in loguru_sink
        content.assert_called_once_with(GROUPS)
        # No buttons, so a close X, which Escape lands on first (the frame's rule).
        assert "buttons" not in show.call_args.kwargs
        assert show.call_args.kwargs["size"] is PopupSize.LARGE

        show.call_args.kwargs["on_dismiss"]()

        assert seen == [log_markers.SYSTEM_INFO_BOX_DISMISSED]

    def test_closed_with_nothing_to_follow_it_only_logs(self, loguru_sink: list[str]) -> None:
        with (
            patch.object(system_info_box, "SystemInfoContent"),
            patch.object(system_info_box, "show_standalone_popup") as show,
        ):
            system_info_box.show_system_info_box(GROUPS, Path("/art/about.png"))
            show.call_args.kwargs["on_dismiss"]()

        assert loguru_sink[-1] == log_markers.SYSTEM_INFO_BOX_DISMISSED

    def test_its_body_has_a_scroll_view_for_the_keys_and_a_row_a_property(self) -> None:
        groups = (
            InfoGroup("Display", (("Monitors", "1"), ("Monitor 1", "1920x1080 at 0,0"))),
            InfoGroup("Input", (("Touchscreen", "yes ([Wacom] Finger)"),)),
        )
        with patch.object(system_info_box, "theme") as theme:
            theme.return_value = MagicMock(
                text_display=(1, 1, 0, 1),
                app_title=(1, 0.8, 0, 1),
                text_secondary=(1, 1, 1, 1),
                scrollbar=(0.8, 0.7, 0.5, 0.9),
            )
            body = system_info_box.SystemInfoContent(groups)

        # `show_standalone_popup` gives Up and Down to a body's `scroll_view`.
        assert body.scroll_view.parent is body
        # Its handle can be dragged, and is as plain idle as moving: it is what says
        # there is more below.
        assert body.scroll_view.scroll_type == ["bars", "content"]
        assert body.scroll_view.bar_inactive_color == body.scroll_view.bar_color
        assert body.scroll_view.bar_color[3] == 0.9  # noqa: PLR2004
        texts = [w.text for w in body.walk() if isinstance(w, system_info_box.Label)]
        assert texts == [
            "Display",
            "Monitors",
            "1",
            "Monitor 1",
            "1920x1080 at 0,0",
            "Input",
            "Touchscreen",
            "yes ([Wacom] Finger)",  # as the machine says it: not markup
        ]
        assert not any(w.markup for w in body.walk() if isinstance(w, system_info_box.Label))

    def test_each_section_is_a_dark_panel_that_follows_its_box_with_a_rule_under_its_title(
        self,
    ) -> None:
        """Small text over the art needs the darker panel, and a section an edge."""
        with patch.object(system_info_box, "theme") as theme:
            theme.return_value = MagicMock(
                text_display=(1, 1, 0, 1), app_title=(1, 0.8, 0, 1), text_secondary=(1, 1, 1, 1)
            )
            section = system_info_box._group_widget(GROUPS[0])  # noqa: SLF001

        assert section.canvas is not None
        colour, panel = (
            i
            for i in section.canvas.before.children
            if isinstance(i, (system_info_box.Color, system_info_box.RoundedRectangle))
        )
        assert tuple(colour.rgba) == system_info_box.SECTION_PANEL
        section.pos = (40, 300)
        section.size = (600, 120)
        assert (tuple(panel.pos), tuple(panel.size)) == ((40, 300), (600, 120))

        # Top to bottom: the title, its rule, the rows.
        title, rule, _rows = reversed(section.children)
        assert title.text == "Display"
        assert rule.height == system_info_box.RULE_HEIGHT

    def test_a_rows_cells_are_as_tall_as_the_taller_text_with_each_label_at_the_top(self) -> None:
        """A grid puts a label shorter than its row at the row's foot."""
        name = system_info_box.Label(size_hint_y=None)
        value = system_info_box.Label(size_hint_y=None)
        name_cell, value_cell = system_info_box._top_aligned_row(name, value)  # noqa: SLF001

        name.texture_size = (80, 20)
        value.texture_size = (300, 60)  # three lines

        assert (name_cell.height, value_cell.height) == (60, 60)
        assert (name.height, value.height) == (20, 60)
        assert (name_cell.anchor_y, value_cell.anchor_y) == ("top", "top")
