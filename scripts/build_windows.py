"""Build poetk for Windows: a folder with ``poetk.exe``, zipped.

Builds with PyInstaller, which only builds for the system it runs on, so this
runs on Windows::

    uv run python scripts/build_windows.py

It writes ``dist/poetk/`` and ``dist/poetk-<version>-windows.zip``. The
built-in tools are found through their entry points, like poetk itself finds
them; the example tool is left out. Then it starts the built ``poetk.exe``,
with its own data folder and without showing anything, and checks that every
tool started.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from importlib.metadata import EntryPoint, entry_points, version
from pathlib import Path

ROOT = Path(__file__).parent.parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
APP_ICON = ROOT / "src" / "poetk" / "app" / "icon.svg"

LEFT_OUT = frozenset({"example"})
"""Ids of tools that only show how to write a tool."""

LAUNCHER = "from poetk.app import main\n\nmain()\n"

SMOKE_TEST_SECONDS = 60
"""How long the built poetk may take to start all tools."""


@dataclass(frozen=True)
class BundledTool:
    """A tool to put into the build: its id, distribution and package."""

    id: str
    distribution: str
    package: str


def tools_to_bundle(tools: Iterable[EntryPoint]) -> list[BundledTool]:
    """The tools of ``tools`` to bundle, by their entry points.

    Raises:
        SystemExit: If a tool's entry point has no distribution, so its
            metadata, which poetk finds tools by, can't be bundled.
    """
    bundled = []
    for tool in sorted(tools, key=lambda entry: entry.name):
        if tool.name in LEFT_OUT:
            continue
        if tool.dist is None:
            raise SystemExit(f"error: The tool {tool.name} has no distribution.")
        bundled.append(
            BundledTool(tool.name, tool.dist.name, tool.module.split(".")[0])
        )
    return bundled


def missing_tools(log: str, tools: Sequence[BundledTool]) -> list[str]:
    """The ids of ``tools`` that poetk's ``log`` doesn't say started."""
    return [tool.id for tool in tools if f"Tool '{tool.id}' started." not in log]


def pyinstaller_arguments(
    tools: Sequence[BundledTool], icon: Path, launcher: Path
) -> list[str]:
    """What to tell PyInstaller to build poetk with ``tools``."""
    arguments = [
        str(launcher),
        "--name=poetk",
        "--windowed",
        "--noconfirm",
        "--clean",
        f"--icon={icon}",
        f"--distpath={DIST}",
        f"--workpath={BUILD / 'pyinstaller'}",
        f"--specpath={BUILD}",
        # zones.json and the icons; the version on the About page.
        "--collect-data=poetk",
        "--copy-metadata=poetk",
    ]
    for tool in tools:
        # Tools are imported through entry points, which PyInstaller can't
        # follow, and found through their metadata.
        arguments += [
            f"--collect-submodules={tool.package}",
            f"--collect-data={tool.package}",
            f"--copy-metadata={tool.distribution}",
        ]
    return arguments


def _icon(path: Path) -> None:  # pragma: no cover - renders with Qt
    """Render poetk's SVG icon as an ``.ico`` for the executable."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    _app = QGuiApplication.instance() or QGuiApplication([])
    image = QImage(256, 256, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    QSvgRenderer(str(APP_ICON)).render(painter)
    painter.end()
    if not image.save(str(path)):  # Qt writes ICO for the .ico suffix.
        raise SystemExit(f"error: Can't write the icon {path}.")


def _smoke_test(
    exe: Path, tools: Sequence[BundledTool]
) -> None:  # pragma: no cover - runs the build
    """Start ``exe`` until every tool started, with a data folder of its own."""
    with tempfile.TemporaryDirectory() as appdata:
        environment = {**os.environ, "APPDATA": appdata, "QT_QPA_PLATFORM": "offscreen"}
        log = Path(appdata) / "poetk" / "poetk.log"
        process = subprocess.Popen([exe], env=environment)
        try:
            deadline = time.monotonic() + SMOKE_TEST_SECONDS
            missing = [tool.id for tool in tools]
            while missing and process.poll() is None and time.monotonic() < deadline:
                time.sleep(1)
                text = log.read_text(encoding="utf-8") if log.exists() else ""
                missing = missing_tools(text, tools)
        finally:
            process.kill()
            process.wait()
        text = log.read_text(encoding="utf-8") if log.exists() else "(no log)"
    if missing:
        raise SystemExit(
            f"error: The built poetk didn't start {', '.join(missing)}. "
            f"Its log:\n{text}"
        )


def main() -> None:  # pragma: no cover - builds with PyInstaller, on Windows
    """Build poetk and zip it."""
    if sys.platform != "win32":
        raise SystemExit(
            "error: PyInstaller builds for the system it runs on; build poetk "
            "for Windows on Windows."
        )
    import PyInstaller.__main__

    tools = tools_to_bundle(entry_points(group="poetk.tools"))
    BUILD.mkdir(exist_ok=True)
    launcher = BUILD / "poetk_launcher.py"
    launcher.write_text(LAUNCHER, encoding="utf-8")
    icon = BUILD / "poetk.ico"
    _icon(icon)
    PyInstaller.__main__.run(pyinstaller_arguments(tools, icon, launcher))
    _smoke_test(DIST / "poetk" / "poetk.exe", tools)
    archive = DIST / f"poetk-{version('poetk')}-windows"
    shutil.make_archive(str(archive), "zip", DIST, "poetk")
    names = ", ".join(tool.package for tool in tools)
    print(f"Built {archive}.zip with {names}.")


if __name__ == "__main__":  # pragma: no cover - script entry point
    main()
