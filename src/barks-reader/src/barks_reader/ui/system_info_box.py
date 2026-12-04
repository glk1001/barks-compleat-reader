"""The System Info box: the machine's properties (``core.system_info``), group by group.

Also where what only Kivy knows is read (the window, the pixel density, OpenGL), for the
box and for the boot log alike.
"""

import os
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

import kivy
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.graphics.opengl import (  # ty: ignore[import-not-found]  (Cython, no stub)
    GL_MAX_TEXTURE_SIZE,
    GL_RENDERER,
    GL_VENDOR,
    GL_VERSION,
    glGetIntegerv,
    glGetString,
)
from kivy.metrics import Metrics, dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from loguru import logger

from barks_reader.core import data_pack, log_markers, system_info
from barks_reader.core.comic_book_loader import ALL_FANTA_VOLUMES
from barks_reader.core.config_info import app_log_path_under
from barks_reader.core.fantagraphics_volumes import FantagraphicsVolumeArchives
from barks_reader.core.popup_frame import PopupSize
from barks_reader.core.reader_palette import theme
from barks_reader.core.reader_settings import ReaderSettings
from barks_reader.core.system_info import InfoGroup, ProbeRow

from .kivy_standalone_show_message import show_standalone_popup
from .popup_frame import popup_fonts

SYSTEM_INFO_POPUP_TITLE = "System Info"
# How much of the box's width the labels take; the values wrap in the rest.
LABEL_WIDTH_SHARE = 0.34
ROW_GAP = dp(4)
GROUP_GAP = dp(12)
# Each section is a panel of its own: darker than the card's scrim, so its small text
# reads over the art, and with an edge that says where one section ends.
SECTION_PANEL = (0.0, 0.0, 0.0, 0.5)
SECTION_PADDING = (dp(14), dp(10))
SECTION_RADIUS = dp(8)
RULE_HEIGHT = dp(1)
SCROLL_BAR_WIDTH = dp(12)
SCROLL_BAR_GAP = dp(8)
RULE_ALPHA = 0.55


def gather_system_info(reader_settings: ReaderSettings) -> tuple[InfoGroup, ...]:
    """Return the machine's properties, with the window's and OpenGL's, read now.

    Args:
        reader_settings: Where the app's folders are, for the Storage group.

    """
    return system_info.system_info(
        paths=storage_paths(reader_settings), extra=kivy_probes(reader_settings)
    )


def storage_paths(reader_settings: ReaderSettings) -> dict[str, Callable[[], Path]]:
    """Return how to read each folder the Storage group lists, by label.

    Args:
        reader_settings: Where the app's folders are.

    """
    return {
        "Reader Files": lambda: reader_settings.reader_files_dir,
        "Fantagraphics volumes": lambda: reader_settings.fantagraphics_volumes_dir,
        "Config folder": lambda: _kivy_home().parent,
    }


def _kivy_home() -> Path:
    """Return Kivy's config folder, which ``core.config_info`` set before Kivy's import."""
    return Path(os.environ["KIVY_HOME"])


def kivy_probes(reader_settings: ReaderSettings) -> Mapping[str, Sequence[ProbeRow]]:
    """Return the probes only the UI can read, by `core.system_info` group title.

    The window's and OpenGL's, and what the reader's settings say: the data pack and
    the Fantagraphics volumes there are files for.

    Args:
        reader_settings: Where the Reader Files and Fantagraphics folders are.

    """
    return {
        system_info.APP: [
            ("Kivy", lambda: kivy.__version__),
            ("Data pack", lambda: _data_pack_text(reader_settings)),
            ("Log file", _log_file),
        ],
        system_info.COMICS: [
            ("Comic source", lambda: _comics_source(reader_settings)),
            ("Source folder", lambda: _comics_source_dir(reader_settings)),
            (
                "Volumes found",
                lambda: system_info.volumes_found_text(
                    _found_volumes(reader_settings), ALL_FANTA_VOLUMES
                ),
            ),
            (
                "Volumes missing",
                lambda: system_info.volumes_missing_text(
                    _found_volumes(reader_settings), ALL_FANTA_VOLUMES
                ),
            ),
        ],
        system_info.DISPLAY: [
            ("Window size", lambda: f"{Window.width}x{Window.height}"),
            ("Window position", lambda: f"{Window.left},{Window.top}"),
            ("Fullscreen", lambda: "yes" if Window.fullscreen else "no"),
            ("Kivy dpi", lambda: round(Metrics.dpi)),
            ("Kivy density", lambda: Metrics.density),
            ("Kivy font scale", lambda: Metrics.fontscale),
        ],
        system_info.GRAPHICS: [
            ("OpenGL vendor", lambda: _gl_text(GL_VENDOR)),
            ("OpenGL renderer", lambda: _gl_text(GL_RENDERER)),
            ("OpenGL version", lambda: _gl_text(GL_VERSION)),
            ("Largest texture", lambda: f"{glGetIntegerv(GL_MAX_TEXTURE_SIZE)[0]} pixels"),
        ],
    }


def _comics_source(reader_settings: ReaderSettings) -> str:
    if reader_settings.use_prebuilt_archives:
        return "prebuilt comics"
    return "the Fantagraphics volumes"


def _comics_source_dir(reader_settings: ReaderSettings) -> Path:
    """Return the folder the comic source is in: the prebuilt comics' or the volumes'."""
    if reader_settings.use_prebuilt_archives:
        return reader_settings.prebuilt_comics_dir
    return reader_settings.fantagraphics_volumes_dir


def _found_volumes(reader_settings: ReaderSettings) -> list[int]:
    """Return the Fantagraphics volumes with a file in their folder, as it is now."""
    archives = FantagraphicsVolumeArchives(
        reader_settings.fantagraphics_volumes_dir,
        reader_settings.sys_file_paths.get_barks_reader_fantagraphics_overrides_root_dir(),
        ALL_FANTA_VOLUMES,
    )
    return archives.get_found_volumes()


def _data_pack_text(reader_settings: ReaderSettings) -> str:
    installed = data_pack.read_installed(reader_settings.reader_files_dir)
    # The About box's line without its lead, which is the row's label here.
    return "not versioned" if installed is None else installed.display().removeprefix("Data pack ")


def _log_file() -> Path:
    return app_log_path_under(_kivy_home())


def _gl_text(name: int) -> str:
    value = glGetString(name)
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else str(value)


class SystemInfoContent(BoxLayout):
    """The box's body: the groups in a scroll view, which Up and Down scroll.

    `show_standalone_popup` gives a body with a ``scroll_view`` those keys.
    """

    def __init__(self, groups: Sequence[InfoGroup], **kwargs: object) -> None:
        """Build the body.

        Args:
            groups: The machine's properties (`gather_system_info`).
            **kwargs: The box layout's own.

        """
        super().__init__(orientation="vertical", padding=("16dp", "14dp"), **kwargs)
        column = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            spacing=GROUP_GAP,
            padding=(0, 0, SCROLL_BAR_WIDTH + SCROLL_BAR_GAP, 0),  # the bar's own lane
        )
        column.bind(minimum_height=column.setter("height"))
        for group in groups:
            column.add_widget(_group_widget(group))

        # The app's scroll-pane look (as the settings panel's), but the handle as plain
        # idle as when moving: most of the box is below its foot, and a faint handle
        # left that unsaid.
        self.scroll_view = ScrollView(
            do_scroll_x=False,
            scroll_type=["bars", "content"],
            always_overscroll=False,
            effect_cls="ScrollEffect",
            bar_width=SCROLL_BAR_WIDTH,
            bar_color=list(theme().scrollbar),
            bar_inactive_color=list(theme().scrollbar),
        )
        self.scroll_view.add_widget(column)
        self.add_widget(self.scroll_view)


def _group_widget(group: InfoGroup) -> Widget:
    """Return a group: its title, then a row a property, the label beside its value."""
    font_size = popup_fonts().text
    box = BoxLayout(
        orientation="vertical", size_hint_y=None, spacing=ROW_GAP, padding=SECTION_PADDING
    )
    box.bind(minimum_height=box.setter("height"))
    _draw_behind(box, SECTION_PANEL, radius=SECTION_RADIUS)
    title = _text(group.title, list(theme().app_title), font_size, bold=True)
    title.bind(texture_size=_fit_height_to_text)
    box.add_widget(title)
    box.add_widget(_title_rule())

    grid = GridLayout(cols=2, size_hint_y=None, spacing=(dp(12), ROW_GAP))
    grid.bind(minimum_height=grid.setter("height"))
    for label, value in group.rows:
        name_cell, value_cell = _top_aligned_row(
            _text(label, list(theme().text_display), font_size),
            _text(value, list(theme().text_secondary), font_size),
        )
        grid.add_widget(name_cell)
        grid.add_widget(value_cell)
    box.add_widget(grid)
    return box


def _title_rule() -> Widget:
    """Return the line under a section's title: the title's gold, thinned."""
    rule = Widget(size_hint_y=None, height=RULE_HEIGHT)
    _draw_behind(rule, (*theme().app_title[:3], RULE_ALPHA), radius=0)
    return rule


def _draw_behind(
    widget: Widget, color: tuple[float, float, float, float], *, radius: float
) -> None:
    """Fill `widget` with `color`, behind what it holds, wherever it is laid out."""
    canvas = widget.canvas
    assert canvas is not None  # typed optional; every widget has one
    with canvas.before:
        Color(*color)
        fill = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])

    def follow(*_args: object) -> None:
        fill.pos = widget.pos
        fill.size = widget.size

    widget.bind(pos=follow, size=follow)


def _text(text: str, color: list[float], font_size: float, *, bold: bool = False) -> Label:
    """Return a left-aligned label wrapped to its width, its height for the caller to fit.

    Not markup: a value is whatever the machine says (a path, a device's name), brackets
    and all.
    """
    label = Label(
        text=text,
        color=color,
        bold=bold,
        font_size=font_size,
        halign="left",
        valign="top",
        size_hint_y=None,
    )
    label.bind(width=_wrap_text_to_width)
    return label


def _top_aligned_row(name: Label, value: Label) -> tuple[AnchorLayout, AnchorLayout]:
    """Return a row's two labels, each in a cell as tall as the taller text, at its top.

    A grid puts a label shorter than its row at the row's foot: a label beside a value
    of three lines was level with the value's last.
    """
    name_cell = AnchorLayout(anchor_y="top", size_hint=(LABEL_WIDTH_SHARE, None))
    value_cell = AnchorLayout(anchor_y="top", size_hint_y=None)

    def fit(*_args: object) -> None:
        height = max(name.texture_size[1], value.texture_size[1])
        name_cell.height = height
        value_cell.height = height

    for label, cell in ((name, name_cell), (value, value_cell)):
        label.bind(texture_size=_fit_height_to_text)
        label.bind(texture_size=fit)
        cell.add_widget(label)
    return name_cell, value_cell


def _wrap_text_to_width(label: Label, width: float) -> None:
    label.text_size = (width, None)


def _fit_height_to_text(label: Widget, texture_size: tuple[float, float]) -> None:
    label.height = texture_size[1]


def show_system_info_box(
    groups: Sequence[InfoGroup],
    background_path: Path,
    on_dismiss: Callable[[], None] | None = None,
) -> None:
    """Show the System Info box.

    Args:
        groups: The machine's properties (`gather_system_info`).
        background_path: Its background picture.
        on_dismiss: Called once the box has closed, after its dismissal is logged.

    """
    logger.debug(log_markers.SYSTEM_INFO_BOX_OPENED)
    show_standalone_popup(
        title=SYSTEM_INFO_POPUP_TITLE,
        content=SystemInfoContent(groups),
        size=PopupSize.LARGE,
        background_image_file=background_path,
        on_dismiss=lambda: _dismissed(on_dismiss),
    )


def _dismissed(on_dismiss: Callable[[], None] | None) -> None:
    logger.debug(log_markers.SYSTEM_INFO_BOX_DISMISSED)
    if on_dismiss is not None:
        on_dismiss()
