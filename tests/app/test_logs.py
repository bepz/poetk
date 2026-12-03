import logging
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from poetk.app.logs import setup_logging


@pytest.fixture(autouse=True)
def restore_logging(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Give the other tests their logging and exception hook back."""
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    for handler in root.handlers:
        handler.close()
    root.handlers[:] = handlers
    root.setLevel(level)


def test_logs_to_the_file_and_the_console(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "poetk" / "poetk.log"

    setup_logging(path)
    logging.getLogger("poetk.test").info("Tools started.")

    assert "INFO poetk.test: Tools started." in path.read_text(encoding="utf-8")
    assert "Tools started." in capsys.readouterr().err


def test_without_a_console_logs_only_to_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "stderr", None)

    setup_logging(tmp_path / "poetk.log")

    assert [type(handler).__name__ for handler in logging.getLogger().handlers] == [
        "RotatingFileHandler"
    ]


def test_uncaught_errors_are_logged(tmp_path: Path) -> None:
    path = tmp_path / "poetk.log"
    setup_logging(path)

    try:
        raise ValueError("broken tool")
    except ValueError as error:
        sys.excepthook(type(error), error, error.__traceback__)

    logged = path.read_text(encoding="utf-8")
    assert "CRITICAL poetk: Uncaught error" in logged
    assert "ValueError: broken tool" in logged
