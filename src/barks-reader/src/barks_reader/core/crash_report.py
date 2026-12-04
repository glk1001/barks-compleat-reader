"""What the crash popup says: the error in a line, and the traceback with the system. Kivy-free."""

from __future__ import annotations

import traceback
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from .system_info import system_info, system_info_lines

if TYPE_CHECKING:
    from types import TracebackType


def crash_report(
    exc_type: type[BaseException],
    exc_value: BaseException,
    exc_traceback: TracebackType | None,
) -> tuple[str, str]:
    """Return an uncaught exception as the popup's message and its details.

    Args:
        exc_type: The exception's type, as ``sys.excepthook`` gets it.
        exc_value: The exception.
        exc_traceback: Its traceback.

    Returns:
        The brief message, ``"ValueError: boom"``, and the details: the full traceback,
        then the machine's properties (`core.system_info`, without what only a working
        window could say) and the time.

    """
    stack = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))

    message = f"{exc_type.__name__}: {exc_value}"

    # Each property is read on its own there: the report is being built because the app
    # is already failing, and a probe failing too must not lose it.
    system = "".join(f"  - {line}\n" for line in system_info_lines(system_info()))
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    details = f"Full Traceback:\n{stack}\n\nSystem Information:\n{system}  - Time: {now}\n"

    return message, details
