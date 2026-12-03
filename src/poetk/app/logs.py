"""Where poetk logs: a file next to its options, and the console if it has one.

Built as a Windows app, poetk has no console, so the file is the only place
that shows what went wrong.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

LOG_FILE_NAME = "poetk.log"

MAX_LOG_BYTES = 1_000_000
"""How large the log grows before it starts over; the last two are kept."""

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def setup_logging(path: Path) -> None:
    """Log to the file at ``path``, and to the console if there is one.

    Errors nothing catches are logged too, instead of only printed.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [
        RotatingFileHandler(
            path, maxBytes=MAX_LOG_BYTES, backupCount=2, encoding="utf-8"
        )
    ]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.INFO, format=LOG_FORMAT, handlers=handlers, force=True
    )
    sys.excepthook = _log_uncaught


def _log_uncaught(
    kind: type[BaseException],
    error: BaseException,
    traceback: TracebackType | None,
) -> None:
    logging.getLogger("poetk").critical(
        "Uncaught error", exc_info=(kind, error, traceback)
    )
