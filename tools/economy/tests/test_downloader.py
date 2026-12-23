from collections.abc import Iterator
from pathlib import Path

import pytest
from poetk_economy.downloader import Downloader
from pytestqt.qtbot import QtBot

from poetk.testing import FakeNinja


@pytest.fixture
def downloader(qapp: object, tmp_path: Path) -> Iterator[Downloader]:
    downloader = Downloader(tmp_path)
    yield downloader
    downloader.close()


def test_calls_back_with_what_it_downloaded(
    downloader: Downloader, qtbot: QtBot
) -> None:
    downloaded: list[bytes] = []
    with FakeNinja() as server:
        server.files["/notes.txt"] = b"Divine Orbs"

        downloader.get(f"{server.url}/notes.txt", downloaded.append, print)
        qtbot.waitUntil(lambda: downloaded != [])

    assert downloaded == [b"Divine Orbs"]
