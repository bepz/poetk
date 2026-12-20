from collections.abc import Callable, Iterator
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from poetk_clipboard import tool as tool_module
from poetk_clipboard.entries import Entries, Entry, ToolHotkey
from poetk_clipboard.panel import (
    HOTKEY_HINT,
    SEND_HINT,
    TEXT_HINT,
    WRITE_TEXT,
    EntriesEditor,
)
from poetk_clipboard.tool import (
    ACTION_DELAY_MS,
    NO_HOTKEY_HINT,
    NO_TEXTS,
    Clipboard,
    ClipboardConfig,
)
from PySide6.QtCore import QModelIndex, Qt, qInstallMessageHandler
from pytestqt.qtbot import QtBot

from poetk import Action, OverlayMode, RadialItem, StateFile
from poetk.testing import ToolTester

RESET = ToolHotkey(action="stats.reset", title="Reset")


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


def action_choices(tool: Clipboard) -> list[str]:
    picker = tool.editor.hotkey
    return [picker.itemText(row) for row in range(picker.count())]


def choose_action(tool: Clipboard, text: str) -> None:
    """Choose ``text`` in the list of actions, like the user does."""
    picker = tool.editor.hotkey
    row = picker.findText(text)
    picker.setCurrentIndex(row)
    picker.activated.emit(row)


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
    [frame] = [tester.frame(panel) for panel in tester.panels]
    assert frame.isHidden()

    tester.mode = OverlayMode.INTERACTIVE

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
        tester.config = ClipboardConfig(menu_hotkey="Ctrl+F3")

        tester.hotkeys.press("Ctrl+F3")

        assert clipboard.menu.is_open
        assert clipboard.editor.status.isHidden()
        clipboard.menu.close()

    def test_changed_hotkey_replaces_the_old_one(
        self, tester: ToolTester[Clipboard], clipboard: Clipboard
    ) -> None:
        tester.config = ClipboardConfig(menu_hotkey="Ctrl+F3")
        tester.config = ClipboardConfig(menu_hotkey="Ctrl+F4")
        tester.config = ClipboardConfig(menu_hotkey="Ctrl+F4")

        assert list(tester.hotkeys.handlers) == ["Ctrl+F4"]

        tester.config = ClipboardConfig()
        assert tester.hotkeys.handlers == {}

    def test_unusable_hotkey_is_reported(
        self, tester: ToolTester[Clipboard], clipboard: Clipboard
    ) -> None:
        tester.config = ClipboardConfig(menu_hotkey="Ctrl+Shift+Space")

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


def test_tab_goes_from_the_label_over_the_action_to_the_text(
    tester: ToolTester[Clipboard], clipboard: Clipboard, qtbot: QtBot
) -> None:
    editor = clipboard.editor
    tester.show()
    tester.mode = OverlayMode.INTERACTIVE

    qtbot.waitUntil(lambda: editor.label.y() < editor.text.y())

    editor.label.setFocus()
    qtbot.keyClick(editor.label, Qt.Key.Key_Tab)
    qtbot.waitUntil(lambda: editor.hotkey.hasFocus())
    qtbot.keyClick(editor.hotkey, Qt.Key.Key_Tab)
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
    icons = [panel.icon for panel in tester.panels]

    assert len(icons) == 1
    assert all(icon is not None and icon.is_file() for icon in icons)


class TestToolHotkeys:
    """The hotkeys of other tools, used without pressing their keys."""

    @pytest.fixture
    def runs(self) -> list[str]:
        """The titles of the actions run."""
        return []

    @pytest.fixture
    def stop_stats(
        self, tester: ToolTester[Clipboard], runs: list[str]
    ) -> Callable[[], None]:
        """Let other tools run, and return what stops Session Stats."""
        tester.actions.add(
            Action("timer.finish", "Timer", "Finish", lambda: runs.append("Finish"))
        )
        return tester.actions.add(
            Action("stats.reset", "Stats", "Reset", lambda: runs.append("Reset"))
        )

    @pytest.fixture
    def with_reset(
        self, stop_stats: Callable[[], None], clipboard: Clipboard
    ) -> Clipboard:
        """The Clipboard, with a third entry that resets Session Stats."""
        clipboard.editor.new.click()
        choose_action(clipboard, "  Reset")
        return clipboard

    def test_hotkeys_are_grouped_by_tool(
        self, stop_stats: Callable[[], None], clipboard: Clipboard
    ) -> None:
        assert action_choices(clipboard) == [
            WRITE_TEXT,
            "Stats",
            "  Reset",
            "Timer",
            "  Finish",
        ]
        assert clipboard.editor.hotkey.currentText() == WRITE_TEXT

    def test_chosen_hotkey_is_saved_and_listed(
        self, with_reset: Clipboard, saved: StateFile[Entries]
    ) -> None:
        assert saved.load().entries[-1] == Entry(hotkey=RESET)
        assert menu_labels(with_reset) == ["/hideout", "Trade", "Reset"]
        assert with_reset.editor.list.item(2).toolTip() == HOTKEY_HINT

    def test_item_runs_the_hotkey_without_a_key(
        self,
        with_reset: Clipboard,
        tester: ToolTester[Clipboard],
        runs: list[str],
        keyboard: FakeKeyboard,
        qtbot: QtBot,
    ) -> None:
        assert tester.hotkeys.handlers == {}
        with_reset.menu.open()

        with_reset.menu._window.click(2)

        qtbot.waitUntil(lambda: runs == ["Reset"])
        assert keyboard.written == []

    def test_text_fields_show_only_for_texts(self, with_reset: Clipboard) -> None:
        editor = with_reset.editor
        assert editor.text.isHidden()
        assert editor.send.isHidden()

        editor.list.setCurrentRow(0)
        assert not editor.text.isHidden()
        assert editor.hotkey.currentText() == WRITE_TEXT

        editor.list.setCurrentRow(2)
        assert editor.hotkey.currentText() == "  Reset"

    def test_entry_can_write_a_text_again(
        self, with_reset: Clipboard, saved: StateFile[Entries]
    ) -> None:
        choose_action(with_reset, WRITE_TEXT)

        assert saved.load().entries[-1] == Entry()
        assert not with_reset.editor.text.isHidden()

    def test_hotkey_of_a_stopped_tool_waits_for_it(
        self,
        with_reset: Clipboard,
        stop_stats: Callable[[], None],
        tester: ToolTester[Clipboard],
        saved: StateFile[Entries],
    ) -> None:
        stop_stats()

        assert [item.enabled for item in with_reset.menu.items] == [True, True, False]
        assert with_reset.editor.hotkey.currentText() == "Reset (tool is off)"
        assert saved.load().entries[-1] == Entry(hotkey=RESET)

        tester.actions.add(Action("stats.reset", "Stats", "Reset", lambda: None))

        assert with_reset.menu.items[2].enabled
        assert with_reset.editor.hotkey.currentText() == "  Reset"

    def test_tool_that_stops_after_the_choice_is_left_alone(
        self,
        with_reset: Clipboard,
        stop_stats: Callable[[], None],
        runs: list[str],
        qtbot: QtBot,
    ) -> None:
        with_reset._chosen(with_reset.menu.items[2])

        stop_stats()

        qtbot.wait(2 * ACTION_DELAY_MS)
        assert runs == []
