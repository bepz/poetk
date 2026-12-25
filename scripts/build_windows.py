"""Build poetk for Windows: a folder with ``poetk.exe``.

Builds with PyInstaller, which only builds for the system it runs on, so this
runs on Windows::

    uv run python scripts/build_windows.py

It writes ``dist/poetk/``, which CI packs with Velopack into the installer
and the portable zip. The built-in tools are found through their entry
points, like poetk itself finds them. Then it starts the built ``poetk.exe``,
with its own data folder and without showing anything, and checks that
every tool started. Next to ``poetk.exe`` go poetk's license and the licenses
of the software it bundles.
"""

import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from importlib.metadata import (
    Distribution,
    EntryPoint,
    distribution,
    entry_points,
    version,
)
from pathlib import Path

ROOT = Path(__file__).parent.parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
APP_ICON = ROOT / "src" / "poetk" / "app" / "icon.svg"
LICENSES = Path(__file__).parent / "licenses"

FONTS = ROOT / "src" / "poetk" / "fonts"

BUNDLED_FONTS = {"JetBrains Mono": "2.305"}
"""The fonts poetk brings along, with their versions. Each one's license is
``OFL-<name without spaces>.txt`` next to it."""

WEIGHTS_NOTICE = """\
How likely mods are, in poetk/game_data/files/weights.json in the _internal
folder, was measured by Krakenbul and the Prohibited Library Discord, and comes
from poe2db (https://poe2db.tw/us/weightings). The file is matched to the ids
of the game's mods. It is under this license, which doesn't allow commercial
use:

  https://creativecommons.org/licenses/by-nc-sa/3.0/
"""

QT_DISTRIBUTIONS = frozenset({"pyside6-essentials", "shiboken6"})
"""Qt for Python, which comes with Qt and is used under the LGPLv3."""

QT_NOTICE = """\
Qt and Qt for Python (PySide6 and Shiboken6) are used under the GNU Lesser
General Public License version 3, whose text follows, after which comes the
GNU General Public License version 3 that it builds on. poetk loads their
libraries, the Qt6*, pyside6* and shiboken6* files in the _internal folder,
at runtime, so you can replace them with your own build of the same version.

Their source code:
  Qt:             https://download.qt.io/official_releases/qt/
  Qt for Python:  https://download.qt.io/official_releases/QtForPython/
"""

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
        if tool.dist is None:
            raise SystemExit(f"error: The tool {tool.name} has no distribution.")
        bundled.append(
            BundledTool(tool.name, tool.dist.name, tool.module.split(".")[0])
        )
    return bundled


def missing_tools(log: str, tools: Sequence[BundledTool]) -> list[str]:
    """The ids of ``tools`` that poetk's ``log`` doesn't say started."""
    return [tool.id for tool in tools if f"Tool '{tool.id}' started." not in log]


def _canonical(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def runtime_distributions(names: Iterable[str]) -> list[Distribution]:
    """The distributions ``names`` need to run, themselves included, by name."""
    found: dict[str, Distribution] = {}
    pending = list(names)
    while pending:
        name = _canonical(pending.pop())
        if name in found:
            continue
        found[name] = distribution(name)
        for requirement in found[name].requires or []:
            if "extra ==" not in requirement:
                pending.append(re.split(r"[\s;<>=!~\[(]", requirement)[0])
    return [found[name] for name in sorted(found)]


def _license_texts(bundled: Distribution) -> list[str]:
    """The license files that ``bundled`` comes with, but Qt's commercial one.

    For a distribution that comes without, ``scripts/licenses/<name>.txt``.
    """
    texts = []
    for name in bundled.metadata.get_all("License-File") or []:
        if name.startswith("LicenseRef-Qt-Commercial"):
            continue
        text = bundled.read_text(f"licenses/{name}") or bundled.read_text(name)
        if text:
            texts.append(text)
    supplied = LICENSES / f"{_canonical(bundled.metadata['Name'])}.txt"
    if not texts and supplied.exists():
        texts.append(supplied.read_text(encoding="utf-8"))
    return texts


def _section(title: str, terms: str, text: str) -> str:
    rule = "=" * 79
    return f"{rule}\n{title}\nLicense: {terms}\n{rule}\n\n{text.strip()}\n\n"


def third_party_notices(
    distributions: Iterable[Distribution], own: Iterable[str], python_license: str
) -> str:
    """The licenses of Python and of the ``distributions`` that aren't ``own``.

    Raises:
        SystemExit: If a distribution comes without its license, as poetk may
            then not be allowed to pass it on.
    """
    own = {_canonical(name) for name in own}
    notices = [
        "poetk bundles the following software, each under its own license.\n\n",
        _section(f"Python {platform.python_version()}", "PSF-2.0", python_license),
    ]
    for bundled in distributions:
        name = _canonical(bundled.metadata["Name"])
        if name in own or name in QT_DISTRIBUTIONS:
            continue
        texts = _license_texts(bundled)
        if not texts:
            raise SystemExit(f"error: {name} comes without its license text.")
        metadata = bundled.metadata
        terms = metadata.get("License-Expression") or metadata.get(
            "License", "see below"
        )
        notices.append(_section(f"{name} {bundled.version}", terms, "\n\n".join(texts)))
    qt = "\n".join(
        [
            QT_NOTICE,
            (LICENSES / "LGPL-3.0.txt").read_text(encoding="utf-8"),
            (LICENSES / "GPL-3.0.txt").read_text(encoding="utf-8"),
        ]
    )
    notices.append(_section(f"Qt {version('pyside6-essentials')}", "LGPL-3.0", qt))
    for font, font_version in BUNDLED_FONTS.items():
        license_file = FONTS / f"OFL-{font.replace(' ', '')}.txt"
        license_text = license_file.read_text(encoding="utf-8")
        notices.append(_section(f"{font} {font_version}", "OFL-1.1", license_text))
    notices.append(_section("Weights of mods", "CC-BY-NC-SA-3.0", WEIGHTS_NOTICE))
    return "".join(notices)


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
        # The game's data, leagues.json, the icons and the font; the version on
        # the About page.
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


def _write_licenses(
    folder: Path, tools: Sequence[BundledTool]
) -> None:  # pragma: no cover - reads the Python installation that builds
    """Put poetk's license and the bundled software's licenses into ``folder``."""
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if not python_license.exists():
        raise SystemExit(f"error: Python's license {python_license} is missing.")
    own = ["poetk", *(tool.distribution for tool in tools)]
    notices = third_party_notices(
        runtime_distributions(own),
        own,
        python_license.read_text(encoding="utf-8"),
    )
    shutil.copyfile(ROOT / "LICENSE", folder / "LICENSE.txt")
    (folder / "THIRD-PARTY-NOTICES.txt").write_text(notices, encoding="utf-8")


def main() -> None:  # pragma: no cover - builds with PyInstaller, on Windows
    """Build poetk into ``dist/poetk/``."""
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
    _write_licenses(DIST / "poetk", tools)
    names = ", ".join(tool.package for tool in tools)
    print(f"Built {DIST / 'poetk'} with {names}.")


if __name__ == "__main__":  # pragma: no cover - script entry point
    main()
