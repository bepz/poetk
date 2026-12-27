import subprocess
from pathlib import Path

import pytest
from release import ROOT, package_versions, release_version

AUTHOR = ["-c", "user.name=Exile", "-c", "user.email=exile@example.com"]


def git(repository: Path, *arguments: str) -> None:
    subprocess.run(
        ["git", *AUTHOR, *arguments],
        cwd=repository,
        check=True,
        capture_output=True,
    )


def next_version(tmp_path: Path, last_release: str, commit: str) -> str:
    """The version git-cliff picks for ``commit`` after ``last_release``."""
    git(tmp_path, "init", "--quiet")
    git(tmp_path, "commit", "--allow-empty", "--message", "feat: first")
    git(tmp_path, "tag", last_release)
    git(tmp_path, "commit", "--allow-empty", "--message", commit)
    result = subprocess.run(
        ["git-cliff", "--config", str(ROOT / "cliff.toml"), "--bumped-version"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


@pytest.mark.parametrize(
    ("last_release", "commit", "expected"),
    [
        ("v0.1.0", "feat(notes)!: change everything", "v0.2.0"),
        ("v0.1.0", "feat(notes): add a feature", "v0.2.0"),
        ("v0.1.0", "fix(notes): fix a bug", "v0.1.1"),
        ("v0.1.0", "feat(internal): add a script", "v0.1.0"),
        ("v1.2.0", "feat(notes)!: change everything", "v2.0.0"),
    ],
)
def test_the_commits_since_a_release_decide_the_next_version(
    tmp_path: Path, last_release: str, commit: str, expected: str
) -> None:
    assert next_version(tmp_path, last_release, commit) == expected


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
