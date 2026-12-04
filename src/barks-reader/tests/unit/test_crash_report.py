"""What the crash popup says (barks_reader.core.crash_report)."""

from __future__ import annotations

import sys
import traceback
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from unittest.mock import patch

import barks_reader.core.crash_report as crash_report_module
import barks_reader.core.system_info as system_info_module
from barks_reader._version import VERSION
from barks_reader.core.crash_report import crash_report
from barks_reader.core.system_info import InfoGroup

if TYPE_CHECKING:
    from types import TracebackType


def test_a_traceback_becomes_the_message_and_the_details() -> None:
    try:
        msg = "boom"
        raise ValueError(msg)  # noqa: TRY301
    except ValueError:
        exc_type, exc_value, exc_traceback = sys.exc_info()
    assert exc_type is not None
    assert exc_value is not None

    with patch.object(crash_report_module, "datetime") as clock:
        clock.now.return_value = datetime(2026, 10, 21, 1, 2, 3, tzinfo=UTC)
        message, details = crash_report(exc_type, exc_value, exc_traceback)

    assert message == "ValueError: boom"
    stack = "".join(traceback.format_exception(exc_value))
    assert details.startswith(f"Full Traceback:\n{stack}\n\nSystem Information:\n")
    assert stack.startswith("Traceback (most recent call last):\n  File ")
    assert stack.endswith("ValueError: boom\n")
    assert f"  - App: Reader version: {VERSION}\n" in details
    assert "  - App: Python: " in details
    clock.now.assert_called_once_with(UTC)  # the time is UTC, whatever the machine's zone
    assert details.endswith("  - Time: 2026-10-21 01:02:03\n")


def test_the_system_section_is_one_line_per_property() -> None:
    groups = (InfoGroup("Operating system", (("System", "Linux 7.0"), ("Architecture", "x86_64"))),)

    with (
        patch.object(crash_report_module, "system_info", return_value=groups) as read,
        patch.object(crash_report_module, "datetime") as clock,
    ):
        clock.now.return_value = datetime(2026, 10, 21, 1, 2, 3, tzinfo=UTC)
        _message, details = crash_report(*_raised())

    # With no folders and no window's probes: the app is failing, and may have neither.
    read.assert_called_once_with()
    assert details.endswith(
        "\n\nSystem Information:\n  - Operating system: System: Linux 7.0\n"
        "  - Operating system: Architecture: x86_64\n"
        "  - Time: 2026-10-21 01:02:03\n"
    )


def _raised() -> tuple[type[BaseException], BaseException, TracebackType | None]:
    try:
        msg = "boom"
        raise ValueError(msg)  # noqa: TRY301
    except ValueError as exc:
        return type(exc), exc, exc.__traceback__


def test_a_failed_probe_does_not_lose_the_report() -> None:
    """The report is built while the app is failing; a probe failing too must not hide it."""
    error = FileNotFoundError(2, "No such file or directory")  # a deleted working folder
    with patch.object(system_info_module.Path, "cwd", side_effect=error):
        message, details = crash_report(*_raised())

    assert message == "ValueError: boom"
    assert f"  - App: Working folder: unknown (FileNotFoundError: {error})\n" in details
    assert f"  - App: Reader version: {VERSION}\n" in details
    assert "  - Time: " in details
