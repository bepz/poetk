from pytestqt.qtbot import QtBot

from poetk.app.tray import TrayIcon


def test_quit_action_calls_handler(qtbot: QtBot) -> None:
    quits: list[None] = []
    tray = TrayIcon(on_quit=lambda: quits.append(None))

    tray.quit_action.trigger()

    assert quits == [None]
    assert tray.toolTip() == "poetk"


def test_shows_poetk_icon(qtbot: QtBot) -> None:
    tray = TrayIcon(on_quit=lambda: None)

    assert not tray.icon().pixmap(16, 16).isNull()
