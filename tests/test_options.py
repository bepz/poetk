from typing import Annotated, Any

from pydantic import BaseModel, Field
from PySide6.QtWidgets import QFormLayout, QLabel, QLineEdit, QPushButton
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


class WordsEditor(OptionEditor):
    """Edits a list of words as a section, with a button to clear it."""

    section = True

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        line_edit = QLineEdit(" ".join(current))
        clear = QPushButton("Clear")
        clear.clicked.connect(line_edit.clear)
        return Editor(line_edit, lambda: line_edit.text().split(), buttons=[clear])


class Lists(BaseModel):
    words: Annotated[list[str], WordsEditor()] = Field(
        default=["two", "words"], description="Words to say."
    )
    name: str = "Exile"
    more_words: Annotated[list[str], WordsEditor()] = []


def form_texts(form: ModelForm) -> list[str]:
    """The labels and headings of ``form``, top to bottom."""
    return [label.text() for label in form.findChildren(QLabel) if label.text()]


def hints(form: ModelForm) -> list[str]:
    """The tooltips of the info icons of ``form``, top to bottom."""
    labels = form.findChildren(QLabel)
    return [label.toolTip() for label in labels if label.pixmap().width() > 0]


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
    assert form.values["greeting"] == "HELLO"


def test_context_ignores_recording_by_default() -> None:
    EditorContext().on_recording(True)


def test_sections_come_last_with_a_heading(qtbot: QtBot) -> None:
    form = ModelForm(Lists, Lists())
    qtbot.addWidget(form)

    assert form_texts(form) == ["Name", "Words", "More words"]
    assert form.values["words"] == ["two", "words"]


def test_sections_show_their_description_on_an_info_icon(qtbot: QtBot) -> None:
    form = ModelForm(Lists, Lists())
    qtbot.addWidget(form)

    assert hints(form) == ["Words to say."]


def test_sections_show_their_buttons_beside_their_heading(qtbot: QtBot) -> None:
    form = ModelForm(Lists, Lists())
    qtbot.addWidget(form)
    clear, _clear_more = form.findChildren(QPushButton)

    clear.click()

    assert form.values["words"] == []
