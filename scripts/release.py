"""Prepare a release of poetk and its built-in tools, under one version.

Run it on a clean ``main``::

    uv run python scripts/release.py [VERSION]

Without ``VERSION``, git-cliff picks it from the commits since the last
release: a breaking change raises the minor version until 1.0.0, a feature
too, and anything else the patch version. The script sets every package of
the workspace to the version, writes ``CHANGELOG.md``, commits both, and tags
the commit as ``v<VERSION>``. Pushing is left to you, as the push starts the
release on GitHub.
"""

import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).parent.parent

_VERSION = re.compile(r"\d+\.\d+\.\d+")


def package_versions(root: Path = ROOT) -> dict[str, str]:
    """The version of each package of the workspace in ``root``, by name."""
    manifests = [root / "pyproject.toml", *sorted(root.glob("tools/*/pyproject.toml"))]
    versions = {}
    for manifest in manifests:
        project = tomllib.loads(manifest.read_text(encoding="utf-8"))["project"]
        versions[project["name"]] = project["version"]
    return versions


def release_version(text: str) -> str:
    """The version ``text`` names, such as ``1.2.3`` for ``v1.2.3``.

    Raises:
        SystemExit: If ``text`` isn't a version of three numbers.
    """
    version = text.strip().removeprefix("v")
    if not _VERSION.fullmatch(version):
        raise SystemExit(f"error: {text!r} isn't a version like 1.2.3.")
    return version


def _run(*command: str) -> str:  # pragma: no cover - runs git, uv and git-cliff
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"error: {' '.join(command)} failed:\n{result.stderr}")
    return result.stdout


def main() -> None:  # pragma: no cover - changes the repository
    """Set the version, write the changelog, commit and tag."""
    if _run("git", "branch", "--show-current").strip() != "main":
        raise SystemExit("error: Release from main.")
    if _run("git", "status", "--porcelain"):
        raise SystemExit("error: Commit or stash your changes first.")
    if len(sys.argv) > 1:
        version = release_version(sys.argv[1])
    else:
        version = release_version(_run("git-cliff", "--bumped-version"))
    tag = f"v{version}"
    for package in package_versions():
        _run("uv", "version", version, "--package", package, "--no-sync")
    _run("git-cliff", "--tag", tag, "--output", "CHANGELOG.md")
    _run("git", "add", "CHANGELOG.md", "uv.lock", "pyproject.toml", "tools")
    _run("git", "commit", "--message", f"chore(release): {version}")
    _run("git", "tag", "--annotate", tag, "--message", f"poetk {version}")
    print(f"Tagged {tag}. Check CHANGELOG.md, then publish it with:")
    print(f"    git push origin main {tag}")


if __name__ == "__main__":  # pragma: no cover - script entry point
    main()
