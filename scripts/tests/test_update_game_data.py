import json
from pathlib import Path

import pytest
import update_game_data
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage
from update_game_data import (
    CHECKED_DESCRIPTIONS,
    COPIED,
    TRANSLATIONS,
    UNIQUE_PICTURE_SIZE,
    changes,
    descriptions,
    main,
    update_files,
)


def write_export(folder: Path, version: str = "1.0.0c") -> None:
    """An export of poe-automine with pictures and two languages."""
    for name in COPIED:
        write(folder, name, {"version": version, name: {}})
    write(
        folder,
        "pictures",
        {
            "version": version,
            "pictures": {"Orb": "pictures/Currency/Orb.png"},
            "uniques": {"Bow": ["pictures/Bow.png"], "Ring": ["pictures/Ring.png"]},
        },
    )
    runes = {"Fire": "runeshapes/Fire.png"}
    write(
        folder,
        "runeshapes",
        {"version": version, "tile": "runeshapes/Tile.png", "runes": runes},
    )
    languages = {"English": {"items": {}}, "German": {"items": {"Orb": "Sphäre"}}}
    write(folder, TRANSLATIONS, {"version": version, "languages": languages})
    (folder / "pictures" / "Currency").mkdir(parents=True)
    (folder / "pictures" / "Currency" / "Orb.png").write_bytes(b"png")
    write_picture(folder / "pictures" / "Bow.png", QSize(200, 400))
    write_picture(folder / "pictures" / "Ring.png", QSize(100, 100))
    (folder / "runeshapes").mkdir()
    (folder / "runeshapes" / "Fire.png").write_bytes(b"fire")
    (folder / "runeshapes" / "Tile.png").write_bytes(b"tile")


def write(folder: Path, name: str, content: object) -> None:
    (folder / f"{name}.min.json").write_text(json.dumps(content), encoding="utf-8")


def write_picture(path: Path, size: QSize) -> None:
    image = QImage(size, QImage.Format.Format_ARGB32)
    image.fill(0)
    assert image.save(str(path))


@pytest.fixture
def export(tmp_path: Path) -> Path:
    folder = tmp_path / "export"
    folder.mkdir()
    write_export(folder)
    return folder


def test_files_are_replaced_by_those_of_the_export(
    export: Path, tmp_path: Path
) -> None:
    files = tmp_path / "files"
    files.mkdir()
    (files / "old.json").touch()

    version = update_files(export, files)

    assert version == "1.0.0c"
    assert not (files / "old.json").exists()
    assert json.loads((files / "mods.json").read_bytes())["version"] == "1.0.0c"
    assert (files / "pictures" / "Currency" / "Orb.png").read_bytes() == b"png"


def test_the_pictures_of_runeshapes_are_copied(export: Path, tmp_path: Path) -> None:
    update_files(export, tmp_path / "files")

    runeshapes = tmp_path / "files" / "runeshapes"
    assert (runeshapes / "Fire.png").read_bytes() == b"fire"
    assert (runeshapes / "Tile.png").read_bytes() == b"tile"


def test_large_pictures_of_unique_items_are_shrunk(
    export: Path, tmp_path: Path
) -> None:
    update_files(export, tmp_path / "files")

    pictures = tmp_path / "files" / "pictures"
    size = UNIQUE_PICTURE_SIZE
    assert QImage(str(pictures / "Bow.png")).size() == QSize(size // 2, size)
    assert QImage(str(pictures / "Ring.png")).size() == QSize(100, 100)


def test_a_picture_that_isnt_one_is_refused(export: Path, tmp_path: Path) -> None:
    (export / "pictures" / "Bow.png").write_bytes(b"not a picture")

    with pytest.raises(SystemExit, match=r"Bow\.png isn't a picture"):
        update_files(export, tmp_path / "files")


def test_every_language_gets_its_own_file(export: Path, tmp_path: Path) -> None:
    update_files(export, tmp_path / "files")

    german = tmp_path / "files" / "translations" / "German.json"
    assert json.loads(german.read_bytes()) == {"items": {"Orb": "Sphäre"}}


def test_an_incomplete_export_changes_nothing(export: Path, tmp_path: Path) -> None:
    files = tmp_path / "files"
    update_files(export, files)
    (export / "mods.min.json").unlink()

    with pytest.raises(SystemExit, match=r"mods\.min\.json is missing"):
        update_files(export, files)

    assert (files / "mods.json").exists()


def test_files_of_different_versions_are_refused(export: Path, tmp_path: Path) -> None:
    write(export, "mods", {"version": "1.0.1", "mods": {}})

    with pytest.raises(SystemExit, match=r"1\.0\.0c, 1\.0\.1"):
        update_files(export, tmp_path / "files")


def test_changes_name_what_rules_have_to_be_checked() -> None:
    checked = {"Same": "a", "Changed": "b", "Gone": "c"}

    assert changes(checked, {"Same": "a", "Changed": "B", "New": "d"}) == [
        "changed: Changed: B",
        "new: New: d",
        "gone: Gone",
    ]


def test_rules_were_checked_with_the_shipped_descriptions() -> None:
    """If this fails, check the rules as described in the script."""
    checked = json.loads(CHECKED_DESCRIPTIONS.read_bytes())

    assert changes(checked, descriptions()) == []


def test_main_updates_and_lists_the_changed_descriptions(
    export: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    checked = tmp_path / "checked.json"
    checked.write_text('{"Gone": "Nothing"}', encoding="utf-8")
    monkeypatch.setattr(update_game_data, "FILES", tmp_path / "files")
    monkeypatch.setattr(update_game_data, "CHECKED_DESCRIPTIONS", checked)

    main([str(export)])

    output = capsys.readouterr().out
    assert "version 1.0.0c" in output
    assert "gone: Gone" in output


def test_main_confirms_the_rules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checked = tmp_path / "checked.json"
    monkeypatch.setattr(update_game_data, "CHECKED_DESCRIPTIONS", checked)

    main(["--rules-checked"])

    orb = "Metadata/Items/Currency/CurrencyAddModToRare"
    text = json.loads(checked.read_bytes())[orb]
    assert "Rare item" in text
    assert "left click a rare item to apply it" in text
