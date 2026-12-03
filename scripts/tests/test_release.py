from pathlib import Path

import pytest
from release import package_versions, release_version


def test_poetk_and_its_tools_share_one_version() -> None:
    versions = package_versions()

    assert "poetk" in versions
    assert "poetk-notes" in versions
    assert len(set(versions.values())) == 1, versions


def test_versions_are_read_from_each_package(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "poetk"\nversion = "0.2.0"\n', encoding="utf-8"
    )
    tool = tmp_path / "tools" / "notes"
    tool.mkdir(parents=True)
    (tool / "pyproject.toml").write_text(
        '[project]\nname = "poetk-notes"\nversion = "0.1.0"\n', encoding="utf-8"
    )

    assert package_versions(tmp_path) == {"poetk": "0.2.0", "poetk-notes": "0.1.0"}


@pytest.mark.parametrize(
    ("text", "version"), [("0.2.0", "0.2.0"), ("v1.10.3\n", "1.10.3")]
)
def test_release_version_drops_the_tags_v(text: str, version: str) -> None:
    assert release_version(text) == version


@pytest.mark.parametrize("text", ["1.0", "v1.0.0-rc1", "next"])
def test_release_version_wants_three_numbers(text: str) -> None:
    with pytest.raises(SystemExit, match="isn't a version"):
        release_version(text)
