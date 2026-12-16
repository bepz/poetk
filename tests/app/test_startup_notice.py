from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLabel, QWidget
from pytestqt.qtbot import QtBot

from poetk import theme
from poetk.app.startup_notice import SHOW_MS, SHOW_MS_PER_PROBLEM, StartupNotice
from poetk.overlay import Overlay
from poetk.theme import ThemeName

PROBLEM = "The game's client log was not found."


def texts(notice: StartupNotice) -> list[str]:
    return [label.text() for label in notice.findChildren(QLabel)]


def test_says_poetk_is_ready_and_how_to_use_it(overlay: Overlay) -> None:
    notice = StartupNotice("Ctrl+Shift+Space", [])

    assert texts(notice) == [
        "poetk",
        "Is ready and running in the background",
        "Ctrl",
        "+",
        "Shift",
        "+",
        "Space",
        "opens the overlay",
    ]


def test_shows_each_key_of_the_shortcut_as_a_key(overlay: Overlay) -> None:
    notice = StartupNotice("Ctrl+Shift+Space", [])

    keys = notice.findChildren(QLabel, "key")

    assert [key.text() for key in keys] == ["Ctrl", "Shift", "Space"]


def test_keeps_the_name_lowercase(overlay: Overlay) -> None:
    notice = StartupNotice("F2", [])

    (title, *rest) = notice.findChildren(QLabel)

    assert title.font().capitalization() == QFont.Capitalization.MixedCase
    assert rest[0].font().capitalization() == QFont.Capitalization.SmallCaps


def test_lists_the_problems(overlay: Overlay) -> None:
    notice = StartupNotice("F2", [PROBLEM, "The saved options are invalid."])

    assert texts(notice)[-2:] == [PROBLEM, "The saved options are invalid."]


def test_marks_each_problem_with_a_sign(overlay: Overlay) -> None:
    notice = StartupNotice("F2", [PROBLEM, "The saved options are invalid."])

    signs = notice.findChildren(QWidget, "sign")

    assert len(signs) == 2
    assert all(not sign.grab().isNull() for sign in signs)


def test_has_room_for_every_line_of_a_long_problem(qtbot: QtBot) -> None:
    long_problem = f"{PROBLEM} Set the path to Client.txt in the options."
    notice = StartupNotice("F2", [long_problem])
    qtbot.addWidget(notice)

    notice.resize(1920, 1080)
    notice.show()

    for label in notice.banner.card.findChildren(QLabel):
        needed = (
            label.heightForWidth(label.width())
            if label.wordWrap()
            else label.sizeHint().height()
        )
        assert label.height() >= needed, label.text()


def test_is_only_as_wide_as_its_text_needs(qtbot: QtBot) -> None:
    notice = StartupNotice("Ctrl+Shift+Space", [PROBLEM])
    qtbot.addWidget(notice)

    notice.resize(2560, 1440)
    notice.show()

    assert notice.banner.width() == notice.banner.sizeHint().width()


def test_puts_the_sign_right_before_its_problem(qtbot: QtBot) -> None:
    notice = StartupNotice("F2", [PROBLEM])
    qtbot.addWidget(notice)

    notice.resize(2560, 1440)
    notice.show()

    (sign,) = notice.findChildren(QWidget, "sign")
    (problem,) = notice.findChildren(QLabel, "problem")
    (message,) = notice.findChildren(QLabel, "message")
    assert sign.x() == message.x()
    assert problem.x() - sign.geometry().right() <= 10


def test_stays_longer_for_each_problem(overlay: Overlay) -> None:
    plain = StartupNotice("F2", [])
    with_problems = StartupNotice("F2", [PROBLEM, PROBLEM])

    added = with_problems.animation.totalDuration() - plain.animation.totalDuration()

    assert plain.animation.totalDuration() > SHOW_MS
    assert added == 2 * SHOW_MS_PER_PROBLEM


def test_shows_on_the_overlay_and_lets_clicks_through(overlay: Overlay) -> None:
    notice = StartupNotice("F2", [])

    notice.show_on(overlay)

    assert overlay.layers == [notice]
    assert notice.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


def test_is_removed_once_it_faded_out(overlay: Overlay) -> None:
    notice = StartupNotice("F2", [])
    notice.show_on(overlay)

    notice.animation.setCurrentTime(notice.animation.totalDuration())

    assert overlay.layers == []


def test_follows_the_theme(overlay: Overlay) -> None:
    notice = StartupNotice("F2", [])
    azure = theme.THEMES[ThemeName.AZURE]

    theme._set_current(azure)

    assert azure.accent in notice.banner.card.styleSheet()
    assert not notice.banner.emblem.grab().isNull()
