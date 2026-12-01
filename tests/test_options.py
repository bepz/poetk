from typing import Annotated, Any

from pydantic import BaseModel
from PySide6.QtWidgets import QFormLayout, QLabel, QLineEdit
from pytestqt.qtbot import QtBot

from poetk.app.model_form import ModelForm, create_editor
from poetk.options import Editor, EditorContext, OptionEditor, option_editor


class ShoutEditor(OptionEditor):
    """Edits text that is saved in capitals."""

    group = "Loud"

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        line_edit = QLineEdit(current or "")
        return Editor(line_edit, lambda: line_edit.text().upper())


Shout = Annotated[str, ShoutEditor()]


class Options(BaseModel):
    greeting: Shout = "hello"
    name: str = "Exile"
    farewell: Shout | None = None


def test_types_bring_their_editor(qtbot: QtBot) -> None:
    editor = create_editor(Options.model_fields["greeting"], "hello")
    assert isinstance(editor.widget, QLineEdit)

    editor.widget.setText("welcome")

    assert editor.value() == "WELCOME"


def test_optional_types_bring_their_editor_too() -> None:
    assert isinstance(option_editor(Options.model_fields["farewell"]), ShoutEditor)
    assert option_editor(Options.model_fields["name"]) is None


def test_grouped_options_come_last_under_their_heading(qtbot: QtBot) -> None:
    form = ModelForm(Options, Options())
    layout = form.layout()
    assert isinstance(layout, QFormLayout)

    labels = [
        widget.text()
        for row in range(layout.rowCount())
        for role in (QFormLayout.ItemRole.LabelRole, QFormLayout.ItemRole.SpanningRole)
        if (item := layout.itemAt(row, role)) is not None
        and isinstance(widget := item.widget(), QLabel)
    ]

    assert labels == ["Name", "Loud", "Greeting", "Farewell"]
    assert form.values()["greeting"] == "HELLO"


def test_context_ignores_recording_by_default() -> None:
    EditorContext().on_recording(True)
