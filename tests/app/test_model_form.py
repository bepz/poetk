from enum import Enum
from pathlib import Path
from typing import Annotated, override

import pytest
from pydantic import BaseModel, Field
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)
from pytestqt.qtbot import QtBot

from poetk.app.model_form import ModelForm, create_editor
from poetk.hotkeys import Hotkey
from poetk.leagues import LeagueId, LeaguePicker, bundled_leagues
from poetk.options import Editor, EditorContext, Group, Placeholder
from poetk.zones import ZoneId, ZonePicker


class Color(Enum):
    DARK_RED = "dark red"
    GOLD = "gold"


class Options(BaseModel):
    enabled: bool = True
    count: int = Field(default=3, ge=1, le=5, title="How many")
    free_count: int = 0
    opacity: float = Field(default=0.5, ge=0.1, le=1.0)
    free_ratio: float = 2.5
    nickname: str = Field(default="exile", description="Your name.")
    optional_note: str | None = None
    log_path: Path | None = None
    required_path: Path = Path("Client.txt")
    runs_folder: Annotated[Path | None, Placeholder(in_data_dir="runs")] = None
    character: Annotated[str | None, Placeholder("Every character")] = None
    color: Color = Color.GOLD
    colors: set[Color] = Field(default_factory=lambda: {Color.GOLD})
    toggle_hotkey: Hotkey = "Ctrl+F1"
    start_zone: ZoneId = "G1_1"
    finish_zone: ZoneId | None = None
    league: LeagueId = "Standard"
    price_league: LeagueId | None = None
    tags: list[str] = Field(default_factory=lambda: ["a", "b"])
    size: int | str = 1
    finish_hotkey: Hotkey | None = None


SHIFT = Qt.KeyboardModifier.ShiftModifier
ALT = Qt.KeyboardModifier.AltModifier


def press(
    qtbot: QtBot, widget: QWidget, key: Qt.Key, modifiers: Qt.KeyboardModifier
) -> None:
    """Press ``key`` with ``modifiers`` in ``widget``, like recording a hotkey."""
    widget.setFocus()
    qtbot.keyClick(widget, key, modifiers)


def recorder(editor: Editor) -> QKeySequenceEdit:
    """The key recorder of a hotkey editor."""
    edit = editor.widget.findChild(QKeySequenceEdit)
    assert edit is not None
    return edit


def reset(editor: Editor) -> QAction | None:
    """The arrow of a hotkey editor that brings back the default, if it has one."""
    return editor.widget.findChild(QAction, "resetHotkey")


def warning(editor: Editor) -> QLabel:
    """The label of a hotkey editor that warns about blocked keys."""
    label = editor.widget.findChild(QLabel, "hotkeyWarning")
    assert label is not None
    return label


class WindowsShown(QObject):
    """Notes the widgets that show as windows of their own."""

    def __init__(self) -> None:
        super().__init__()
        self.shown: list[QWidget] = []

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            event.type() is QEvent.Type.Show
            and isinstance(watched, QWidget)
            and watched.isWindow()
        ):
            self.shown.append(watched)
        return False


def editor_widget[W](name: str, widget_type: type[W], value: object = None) -> W:
    field = Options.model_fields[name]
    current = getattr(Options(), name) if value is None else value
    widget = create_editor(field, current).widget
    assert isinstance(widget, widget_type)
    return widget


def test_values_round_trip_unchanged(qtbot: QtBot) -> None:
    form = ModelForm(Options, Options())

    assert Options.model_validate(form.values) == Options()


def test_excluded_fields_have_no_editor(qtbot: QtBot) -> None:
    form = ModelForm(Options, Options(), exclude={"tags"})

    assert "tags" not in form.values


def test_a_row_shows_below_its_field(qtbot: QtBot) -> None:
    form = ModelForm(Options, Options())
    layout = form.layout()
    assert isinstance(layout, QFormLayout)
    extra = QLabel("More about the count")

    form.add_row_below("count", extra)

    fields = [
        item.widget()
        for row in range(layout.rowCount())
        if (item := layout.itemAt(row, QFormLayout.ItemRole.FieldRole))
    ]
    assert fields.index(extra) == fields.index(form.editor("count").widget) + 1


def test_labels_use_title_or_field_name(qtbot: QtBot) -> None:
    form = ModelForm(Options, Options())
    labels = [label.text() for label in form.findChildren(QLabel)]

    assert "How many" in labels
    assert "Optional note" in labels


def row_labels(form: ModelForm) -> list[str]:
    """The texts of the form's labels, top to bottom."""
    layout = form.layout()
    assert isinstance(layout, QFormLayout)
    texts = []
    for row in range(layout.rowCount()):
        for role in (QFormLayout.ItemRole.LabelRole, QFormLayout.ItemRole.SpanningRole):
            item = layout.itemAt(row, role)
            label = None if item is None else item.widget()
            if isinstance(label, QLabel):
                texts.append(label.text())
    return texts


def test_hotkeys_come_last_under_their_own_heading(qtbot: QtBot) -> None:
    form = ModelForm(Options, Options())

    assert row_labels(form)[-3:] == ["Hotkeys", "Toggle hotkey", "Finish hotkey"]


class GroupedOptions(BaseModel):
    show_splits: Annotated[bool, Group("Splits")] = True
    hotkey: Hotkey = "Ctrl+F1"
    name: str = ""
    split_count: Annotated[int, Group("Splits")] = 10


def test_options_of_a_group_come_together_under_its_heading(qtbot: QtBot) -> None:
    form = ModelForm(GroupedOptions, GroupedOptions())

    assert row_labels(form) == [
        "Name",
        "Splits",
        "Show splits",
        "Split count",
        "Hotkeys",
        "Hotkey",
    ]


def test_form_without_hotkeys_has_no_heading(qtbot: QtBot) -> None:
    form = ModelForm(Options, Options(), exclude={"toggle_hotkey", "finish_hotkey"})

    assert "Hotkeys" not in row_labels(form)


def test_description_becomes_tooltip(qtbot: QtBot) -> None:
    form = ModelForm(Options, Options())
    (nickname_label,) = [
        label for label in form.findChildren(QLabel) if label.text() == "Nickname"
    ]

    assert nickname_label.toolTip() == "Your name."


class TestEditors:
    def test_bool_is_a_checkbox(self, qtbot: QtBot) -> None:
        assert editor_widget("enabled", QCheckBox).isChecked()

    def test_int_respects_bounds(self, qtbot: QtBot) -> None:
        spinbox = editor_widget("count", QSpinBox)

        assert (spinbox.minimum(), spinbox.maximum(), spinbox.value()) == (1, 5, 3)

    def test_unbounded_int_allows_large_values(self, qtbot: QtBot) -> None:
        spinbox = editor_widget("free_count", QSpinBox)

        assert spinbox.minimum() < -1_000_000 < 1_000_000 < spinbox.maximum()

    def test_float_respects_bounds(self, qtbot: QtBot) -> None:
        spinbox = editor_widget("opacity", QDoubleSpinBox)

        assert (spinbox.minimum(), spinbox.maximum()) == (0.1, 1.0)

    def test_unbounded_float_allows_large_values(self, qtbot: QtBot) -> None:
        spinbox = editor_widget("free_ratio", QDoubleSpinBox)

        assert spinbox.minimum() < -1_000_000 < 1_000_000 < spinbox.maximum()

    def test_empty_optional_text_is_none(self, qtbot: QtBot) -> None:
        field = Options.model_fields["optional_note"]

        assert create_editor(field, None).value() is None

    def test_empty_text_shows_and_means_the_default(self, qtbot: QtBot) -> None:
        field = Options.model_fields["nickname"]
        editor = create_editor(field, "Monk")
        editor_line_edit = editor.widget
        assert isinstance(editor_line_edit, QLineEdit)

        editor_line_edit.clear()

        assert editor_line_edit.placeholderText() == "exile"
        assert editor.value() == "exile"

    def test_empty_optional_text_shows_nothing(self, qtbot: QtBot) -> None:
        line_edit = create_editor(Options.model_fields["optional_note"], None).widget
        assert isinstance(line_edit, QLineEdit)

        assert line_edit.placeholderText() == ""

    def test_placeholder_says_what_empty_means(self, qtbot: QtBot) -> None:
        line_edit = create_editor(Options.model_fields["character"], None).widget
        assert isinstance(line_edit, QLineEdit)

        assert line_edit.placeholderText() == "Every character"

    @pytest.mark.parametrize(
        ("data_dir", "shown"),
        [(Path("C:/data/sample"), str(Path("C:/data/sample/runs"))), (None, "")],
    )
    def test_placeholder_in_the_data_folder_shows_the_path(
        self, qtbot: QtBot, data_dir: Path | None, shown: str
    ) -> None:
        field = Options.model_fields["runs_folder"]
        editor = create_editor(field, None, EditorContext(data_dir=data_dir))
        line_edit = editor.widget.findChild(QLineEdit)
        assert line_edit is not None

        assert line_edit.placeholderText() == shown
        assert editor.value() is None

    def test_empty_required_path_shows_and_means_the_default(
        self, qtbot: QtBot
    ) -> None:
        editor = create_editor(Options.model_fields["required_path"], None)
        line_edit = editor.widget.findChild(QLineEdit)
        assert line_edit is not None

        assert line_edit.placeholderText() == "Client.txt"
        assert editor.value() == Path("Client.txt")

    def test_browse_starts_at_what_an_empty_field_stands_for(
        self, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        starts: list[str] = []

        def choose(parent: object, caption: str, start: str) -> tuple[str, str]:
            starts.append(start)
            return "", ""

        monkeypatch.setattr(QFileDialog, "getOpenFileName", choose)
        context = EditorContext(data_dir=Path("C:/data/sample"))
        editor = create_editor(Options.model_fields["runs_folder"], None, context)
        browse = editor.widget.findChild(QPushButton)
        assert browse is not None

        browse.click()

        assert starts == [str(Path("C:/data/sample/runs"))]

    def test_path_is_text_with_browse_button(self, qtbot: QtBot) -> None:
        field = Options.model_fields["required_path"]
        editor = create_editor(field, Path("C:/Client.txt"))

        assert editor.widget.findChild(QPushButton) is not None
        assert editor.value() == Path("C:/Client.txt")

    def test_empty_optional_path_is_none(self, qtbot: QtBot) -> None:
        field = Options.model_fields["log_path"]

        assert create_editor(field, None).value() is None

    def test_browse_fills_in_chosen_file(
        self, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            QFileDialog, "getOpenFileName", lambda *_: ("C:/logs/Client.txt", "")
        )
        editor = create_editor(Options.model_fields["log_path"], None)
        browse = editor.widget.findChild(QPushButton)
        assert browse is not None

        browse.click()

        assert editor.value() == Path("C:/logs/Client.txt")

    def test_cancelled_browse_keeps_path(
        self, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *_: ("", ""))
        editor = create_editor(Options.model_fields["log_path"], Path("old.txt"))
        browse = editor.widget.findChild(QPushButton)
        assert browse is not None

        browse.click()

        assert editor.value() == Path("old.txt")

    def test_enum_is_a_combobox(self, qtbot: QtBot) -> None:
        combobox = editor_widget("color", QComboBox)
        items = [combobox.itemText(index) for index in range(combobox.count())]

        assert items == ["Dark red", "Gold"]
        assert combobox.currentData() is Color.GOLD

    def test_set_of_enum_is_a_checkbox_per_member(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["colors"], {Color.GOLD})
        checkboxes = editor.widget.findChildren(QCheckBox)

        assert [checkbox.text() for checkbox in checkboxes] == ["Dark red", "Gold"]
        assert [checkbox.isChecked() for checkbox in checkboxes] == [False, True]

        checkboxes[0].setChecked(True)

        assert editor.value() == {Color.DARK_RED, Color.GOLD}

    def test_zone_is_chosen_by_name(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["start_zone"], "G1_1")
        picker = editor.widget
        assert isinstance(picker, ZonePicker)
        assert picker.currentText() == "The Riverbank"

        picker.zone = "G1_2"

        assert editor.value() == "G1_2"

    def test_optional_zone_can_be_none(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["finish_zone"], None)
        picker = editor.widget
        assert isinstance(picker, ZonePicker)
        assert picker.currentText() == "None"
        assert editor.value() is None

        picker.zone = "G_Endgame_Town"

        assert editor.value() == "G_Endgame_Town"

    def test_league_is_chosen_by_name(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["league"], "Standard")
        picker = editor.widget
        assert isinstance(picker, LeaguePicker)
        assert picker.currentText() == "Standard"

        picker.league = "Hardcore"

        assert editor.value() == "Hardcore"

    @pytest.mark.parametrize("league", [None, bundled_leagues().current.id])
    def test_optional_league_can_be_the_current_one(
        self, qtbot: QtBot, league: str | None
    ) -> None:
        editor = create_editor(Options.model_fields["price_league"], league)
        picker = editor.widget
        assert isinstance(picker, LeaguePicker)
        assert picker.currentText() == f"{bundled_leagues().current.name} (current)"
        assert picker.count() == len(bundled_leagues().leagues)
        assert editor.value() is None

        picker.league = "Standard"

        assert editor.value() == "Standard"

    def test_hotkey_is_recorded_from_the_keyboard(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["toggle_hotkey"], "Ctrl+F1")

        press(qtbot, recorder(editor), Qt.Key.Key_K, SHIFT | ALT)

        assert editor.value() == "Alt+Shift+K"
        assert warning(editor).isHidden()

    def test_unsupported_key_keeps_the_one_before(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["toggle_hotkey"], "Ctrl+F1")

        press(
            qtbot,
            recorder(editor),
            Qt.Key.Key_Home,
            Qt.KeyboardModifier.ControlModifier,
        )

        assert editor.value() == "Ctrl+F1"

    @pytest.mark.parametrize(
        ("key", "text"),
        [(Qt.Key.Key_S, "S"), (Qt.Key.Key_Space, "Space")],
    )
    def test_plain_key_is_a_hotkey_with_a_warning(
        self, qtbot: QtBot, key: Qt.Key, text: str
    ) -> None:
        editor = create_editor(Options.model_fields["toggle_hotkey"], "Ctrl+F1")

        press(qtbot, recorder(editor), key, Qt.KeyboardModifier.NoModifier)

        assert editor.value() == text
        assert not warning(editor).isHidden()
        assert warning(editor).text() == (
            f"{text} alone won't reach the game while poetk runs."
        )

    def test_saved_plain_key_warns_right_away(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["finish_hotkey"], "S")

        assert not warning(editor).isHidden()

    def test_the_warning_shows_no_window_of_its_own(
        self, qtbot: QtBot, qapp: QApplication
    ) -> None:
        # Shown before it's in the editor, the warning would briefly be a
        # window: it takes the foreground from the game, hiding the overlay.
        windows = WindowsShown()
        qapp.installEventFilter(windows)

        create_editor(Options.model_fields["finish_hotkey"], "S")

        qapp.removeEventFilter(windows)
        assert windows.shown == []

    def test_function_key_alone_is_a_hotkey(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["toggle_hotkey"], "Ctrl+F1")

        press(qtbot, recorder(editor), Qt.Key.Key_F8, Qt.KeyboardModifier.NoModifier)

        assert editor.value() == "F8"
        assert warning(editor).isHidden()

    def test_hotkey_says_while_it_records(self, qtbot: QtBot) -> None:
        recording: list[bool] = []
        form = ModelForm(Options, Options(), on_recording=recording.append)
        qtbot.addWidget(form)
        form.show()
        qtbot.waitExposed(form)
        hotkey = form.findChild(QKeySequenceEdit)
        other = form.findChild(QLineEdit)
        assert hotkey is not None
        assert other is not None

        hotkey.setFocus()
        qtbot.waitUntil(lambda: recording == [True])
        other.setFocus()
        qtbot.waitUntil(lambda: recording == [True, False])

    def test_optional_hotkey_can_be_cleared(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["finish_hotkey"], "Ctrl+F2")
        widget = recorder(editor)
        assert widget.isClearButtonEnabled()

        widget.clear()
        widget.editingFinished.emit()

        assert editor.value() is None

    def test_changed_hotkey_can_be_reset_to_its_default(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["toggle_hotkey"], "S")
        arrow = reset(editor)
        assert arrow is not None
        assert arrow.isVisible()
        assert arrow.text() == "Reset to Ctrl+F1"

        arrow.trigger()

        assert editor.value() == "Ctrl+F1"
        assert not arrow.isVisible()
        assert warning(editor).isHidden()

    def test_reset_shows_once_the_hotkey_changes(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["toggle_hotkey"], "Ctrl+F1")
        arrow = reset(editor)
        assert arrow is not None
        assert not arrow.isVisible()

        press(qtbot, recorder(editor), Qt.Key.Key_F8, Qt.KeyboardModifier.NoModifier)

        assert arrow.isVisible()

    def test_hotkey_without_a_default_has_no_reset(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["finish_hotkey"], "Ctrl+F2")

        assert reset(editor) is None

    def test_required_hotkey_cant_be_cleared(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["toggle_hotkey"], "Ctrl+F1")
        widget = recorder(editor)
        assert not widget.isClearButtonEnabled()

        widget.clear()
        widget.editingFinished.emit()

        assert editor.value() == "Ctrl+F1"

    def test_unsupported_type_is_read_only(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["tags"], ["a", "b"])

        assert not editor.widget.isEnabled()
        assert editor.value() == ["a", "b"]

    def test_union_of_several_types_is_read_only(self, qtbot: QtBot) -> None:
        editor = create_editor(Options.model_fields["size"], 1)

        assert not editor.widget.isEnabled()
