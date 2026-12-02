from collections.abc import Iterator
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from poetk_clipboard import tool as tool_module
from poetk_clipboard.entries import Entries, Entry
from poetk_clipboard.panel import SEND_HINT, TEXT_HINT, EntriesEditor
from poetk_clipboard.tool import NO_HOTKEY_HINT, NO_TEXTS, Clipboard, ClipboardConfig
from PySide6.QtCore import QModelIndex, Qt, qInstallMessageHandler
from pytestqt.qtbot import QtBot

from poetk import OverlayMode, RadialItem
from poetk.testing import StateFile, ToolTester


class FakeKeyboard:
    """Records what the tool writes instead of pressing keys."""

    def __init__(self) -> None:
        self.written: list[tuple[str, bool]] = []

    def write(self, text: str, *, send: bool = False) -> None:
        self.written.append((text, send))


@pytest.fixture(autouse=True)
def keyboard(monkeypatch: pytest.MonkeyPatch) -> FakeKeyboard:
    keyboard = FakeKeyboard()
    monkeypatch.setattr(tool_module, "Keyboard", lambda: keyboard)
    return keyboard


@pytest.fixture
def tester(qapp: object, tmp_path: Path) -> Iterator[ToolTester[Clipboard]]:
    tester = ToolTester(Clipboard, tmp_path, tool_id="clipboard")
    yield tester
    tester.stop()


@pytest.fixture
def saved(tester: ToolTester[Clipboard]) -> StateFile[Entries]:
    return StateFile(tester.data_dir / "state.json", Entries)


@pytest.fixture
def clipboard(tester: ToolTester[Clipboard], saved: StateFile[Entries]) -> Clipboard:
    saved.save(
        Entries(
            entries=[
                Entry(text="/hideout", send=True),
                Entry(text="Hi, want to trade?", label="Trade"),
            ]
        )
    )
    return tester.start()


def menu_labels(tool: Clipboard) -> list[str]:
    return [item.label for item in tool.menu.items]


def test_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="clipboard")

    assert entry_point.load() is Clipboard


def test_menu_lists_the_saved_texts(clipboard: Clipboard) -> None:
    assert menu_labels(clipboard) == ["/hideout", "Trade"]
    assert [entry.title for entry in clipboard.editor.entries] == ["/hideout", "Trade"]


def test_without_texts_the_menu_says_so(tester: ToolTester[Clipboard]) -> None:
    tool = tester.start()

    [item] = tool.menu.items
    assert item.label == NO_TEXTS
    assert not item.enabled


def test_choosing_a_text_writes_it(
    clipboard: Clipboard, keyboard: FakeKeyboard
) -> None:
    for item in clipboard.menu.items:
        clipboard._chosen(item)

    assert keyboard.written == [("/hideout", True), ("Hi, want to trade?", False)]


def test_panel_shows_in_interactive_mode_only(
    tester: ToolTester[Clipboard], clipboard: Clipboard
) -> None:
    [frame] = [panel.frame for panel in tester.overlay.panels]
    assert frame.isHidden()

    tester.set_mode(OverlayMode.INTERACTIVE)

    assert not frame.isHidden()


class TestEditing:
    def test_new_text_is_saved_and_listed(
        self, clipboard: Clipboard, saved: StateFile[Entries]
    ) -> None:
        editor = clipboard.editor

        editor.new.click()
        editor.text.setText("/kick Friend")
        editor.text.textEdited.emit("/kick Friend")
        editor.label.textEdited.emit("Kick")
        editor.send.click()

        assert saved.load().entries[-1] == Entry(
            text="/kick Friend", label="Kick", send=True
        )
        assert menu_labels(clipboard) == ["/hideout", "Trade", "Kick"]
        assert editor.list.item(2).text() == "Kick"

    def test_empty_texts_stay_out_of_the_menu(self, clipboard: Clipboard) -> None:
        clipboard.editor.new.click()

        assert menu_labels(clipboard) == ["/hideout", "Trade"]
        assert clipboard.editor.list.item(2).text() == "(empty)"

    def test_selecting_a_text_shows_it(self, clipboard: Clipboard) -> None:
        editor = clipboard.editor

        editor.list.setCurrentRow(1)

        assert editor.text.text() == "Hi, want to trade?"
        assert editor.label.text() == "Trade"
        assert not editor.send.isChecked()

    def test_delete_removes_the_selected_text(
        self, clipboard: Clipboard, saved: StateFile[Entries]
    ) -> None:
        editor = clipboard.editor
        editor.list.setCurrentRow(0)

        editor.delete.click()
        editor.delete.click()

        assert saved.load().entries == []
        assert menu_labels(clipboard) == [NO_TEXTS]
        assert not editor.delete.isEnabled()
        assert not editor.text.isEnabled()

    def test_dragging_reorders_the_texts(
        self, clipboard: Clipboard, saved: StateFile[Entries]
    ) -> None:
        model = clipboard.editor.list.model()

        model.moveRow(QModelIndex(), 1, QModelIndex(), 0)

        assert [entry.title for entry in saved.load().entries] == ["Trade", "/hideout"]
        assert menu_labels(clipboard) == ["Trade", "/hideout"]


class TestHotkey:
    def test_without_hotkey_the_panel_says_how_to_open_the_menu(
        self, clipboard: Clipboard
    ) -> None:
        assert clipboard.editor.status.text() == NO_HOTKEY_HINT

    def test_hotkey_opens_the_menu(
        self, tester: ToolTester[Clipboard], clipboard: Clipboard, qtbot: QtBot
    ) -> None:
        tester.config.update(ClipboardConfig(menu_hotkey="Ctrl+F3"))

        tester.hotkeys.press("Ctrl+F3")

        assert clipboard.menu.is_open
        assert clipboard.editor.status.isHidden()
        clipboard.menu.close()

    def test_changed_hotkey_replaces_the_old_one(
        self, tester: ToolTester[Clipboard], clipboard: Clipboard
    ) -> None:
        tester.config.update(ClipboardConfig(menu_hotkey="Ctrl+F3"))
        tester.config.update(ClipboardConfig(menu_hotkey="Ctrl+F4"))
        tester.config.update(ClipboardConfig(menu_hotkey="Ctrl+F4"))

        assert list(tester.hotkeys.handlers) == ["Ctrl+F4"]

        tester.config.update(ClipboardConfig())
        assert tester.hotkeys.handlers == {}

    def test_unusable_hotkey_is_reported(
        self, tester: ToolTester[Clipboard], clipboard: Clipboard
    ) -> None:
        tester.config.update(ClipboardConfig(menu_hotkey="Ctrl+Shift+Space"))

        assert clipboard.editor.status.text() == (
            "Open menu hotkey: The shortcut 'Ctrl+Shift+Space' is already in use."
        )


def test_chosen_item_from_the_menu_is_written(
    clipboard: Clipboard, keyboard: FakeKeyboard, qtbot: QtBot
) -> None:
    clipboard.menu.open()
    window = clipboard.menu._window

    window.click(0)

    assert keyboard.written == [("/hideout", True)]
    assert not clipboard.menu.is_open


def test_radial_items_carry_their_entry(clipboard: Clipboard) -> None:
    first: RadialItem = clipboard.menu.items[0]

    assert first.value == Entry(text="/hideout", send=True)


def test_drag_is_on(clipboard: Clipboard) -> None:
    mode = clipboard.editor.list.dragDropMode()

    assert mode is clipboard.editor.list.DragDropMode.InternalMove
    assert Qt.ItemFlag.ItemIsDragEnabled in clipboard.editor.list.item(0).flags()


def test_icons_tell_sending_texts_apart(clipboard: Clipboard) -> None:
    editor = clipboard.editor
    sending, plain = editor.list.item(0), editor.list.item(1)

    assert sending.toolTip() == SEND_HINT
    assert plain.toolTip() == TEXT_HINT
    assert sending.icon().cacheKey() != plain.icon().cacheKey()
    assert not sending.icon().isNull()

    editor.list.setCurrentRow(1)
    editor.send.click()

    assert editor.list.item(1).toolTip() == SEND_HINT


def test_label_comes_before_the_text(
    tester: ToolTester[Clipboard], clipboard: Clipboard, qtbot: QtBot
) -> None:
    editor = clipboard.editor
    tester.overlay.show()
    tester.set_mode(OverlayMode.INTERACTIVE)
    qtbot.waitExposed(tester.overlay.window)

    qtbot.waitUntil(lambda: editor.label.y() < editor.text.y())

    editor.label.setFocus()
    qtbot.keyClick(editor.label, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.text.hasFocus())


def test_editor_sets_up_without_qt_warnings(qapp: object) -> None:
    messages: list[str] = []
    previous = qInstallMessageHandler(
        lambda mode, context, message: messages.append(message)
    )
    try:
        EntriesEditor()
    finally:
        qInstallMessageHandler(previous)

    assert messages == []


def test_panels_have_their_icons(
    clipboard: Clipboard, tester: ToolTester[Clipboard]
) -> None:
    icons = [panel.icon for panel in tester.overlay.panels]

    assert len(icons) == 1
    assert all(icon is not None and icon.is_file() for icon in icons)
