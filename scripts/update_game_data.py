"""Update the game's data that poetk ships, from an export of poe-automine.

Run it after a patch of the game, once poe-automine wrote its minified files::

    uv run python scripts/update_game_data.py ../poe-automine/data

It replaces ``src/poetk/game_data/files/``. The rules of what can be used on
which item are written by hand for the descriptions of currency, essences and
omens, and the directions of currency, so it lists those that are new or
changed. Check their rules in ``src/poetk/game_data/_usage.py``, then confirm
that with::

    uv run python scripts/update_game_data.py --rules-checked

Until then, a test fails. Commit the files to ship them.
"""

import argparse
import json
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from poetk import game_data

ROOT = Path(__file__).parent.parent
FILES = ROOT / "src" / "poetk" / "game_data" / "files"
CHECKED_DESCRIPTIONS = ROOT / "tests" / "game_data" / "checked_descriptions.json"
"""The descriptions that the rules were checked with, by the item's id."""

COPIED = (
    "base_items",
    "mods",
    "essences",
    "crafting",
    "augments",
    "exchange",
    "stats",
    "pictures",
    "runeshapes",
    "weights",
)
TRANSLATIONS = "translations"

UNIQUE_PICTURE_SIZE = 108
"""How wide and high the pictures of unique items are at most: as those of
currency. The game's are up to five times as high, and take 33 MB."""


def _write(path: Path, content: Any) -> None:
    text = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def update_files(export: Path, files: Path) -> str:
    """Replace ``files`` with the content of ``export``.

    Every language gets a file of its own, as tools rarely need several.

    Returns:
        The version of the game that the files are from.

    Raises:
        SystemExit: If a file is missing, or they are from different versions.
    """
    contents = {}
    for name in (*COPIED, TRANSLATIONS):
        path = export / f"{name}.min.json"
        if not path.exists():
            raise SystemExit(f"error: {path} is missing. Export it with --minified.")
        contents[name] = json.loads(path.read_bytes())
    versions = {content["version"] for content in contents.values()}
    if len(versions) > 1:
        names = ", ".join(sorted(versions))
        raise SystemExit(f"error: The files are from different versions: {names}.")

    if files.exists():
        shutil.rmtree(files)
    for language, content in contents.pop(TRANSLATIONS)["languages"].items():
        _write(files / TRANSLATIONS / f"{language}.json", content)
    for name, content in contents.items():
        _write(files / f"{name}.json", content)
    for picture in _pictures(contents):
        (files / picture).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(export / picture, files / picture)
    for paths in contents["pictures"]["uniques"].values():
        for picture in paths:
            _copy_smaller(export / picture, files / picture)
    return versions.pop()


def _copy_smaller(source: Path, target: Path) -> None:
    """Copy a picture, shrunk to `UNIQUE_PICTURE_SIZE` if it's larger."""
    image = QImage(str(source))
    if max(image.width(), image.height()) > UNIQUE_PICTURE_SIZE:
        image = image.scaled(
            UNIQUE_PICTURE_SIZE,
            UNIQUE_PICTURE_SIZE,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(target)):
        raise SystemExit(f"error: {source} isn't a picture.")


def _pictures(contents: Mapping[str, Any]) -> set[str]:
    """The paths of the pictures to copy as they are, from their folder."""
    runeshapes = contents["runeshapes"]
    return {
        *contents["pictures"]["pictures"].values(),
        runeshapes["tile"],
        *runeshapes["runes"].values(),
    }


def descriptions() -> dict[str, str]:
    """What the game says that currency, essences and omens do, by their id.

    For currency, this includes its directions, as they often say on what it is
    used.
    """
    described = (game_data.essences(), game_data.omens())
    return {
        key: f"{used.description}\n{used.directions}"
        for key, used in game_data.currency().items()
    } | {key: used.description for group in described for key, used in group.items()}


def changes(checked: Mapping[str, str], current: Mapping[str, str]) -> Sequence[str]:
    """What differs between the ``checked`` and the ``current`` descriptions."""
    return [
        *(
            f"{'changed' if key in checked else 'new'}: {key}: {text}"
            for key, text in current.items()
            if checked.get(key) != text
        ),
        *(f"gone: {key}" for key in checked if key not in current),
    ]


def main(arguments: Sequence[str] | None = None) -> None:
    """Update the files, or confirm that the rules fit them."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("export", nargs="?", type=Path, help="poe-automine's data/")
    source.add_argument("--rules-checked", action="store_true")
    options = parser.parse_args(arguments)
    if options.rules_checked:
        text = json.dumps(descriptions(), ensure_ascii=False, indent=2)
        CHECKED_DESCRIPTIONS.write_text(text + "\n", encoding="utf-8", newline="\n")
        print("Confirmed that the rules fit the descriptions.")
        return
    version = update_files(options.export, FILES)
    print(f"Updated the game's data to version {version}.")
    checked = json.loads(CHECKED_DESCRIPTIONS.read_bytes())
    for change in changes(checked, descriptions()):
        print(change)


if __name__ == "__main__":
    main()
