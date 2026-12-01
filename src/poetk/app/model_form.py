"""Editor forms generated from Pydantic models.

Each field gets an editor that matches its type. The field's ``title`` is the
label, its ``description`` the tooltip, and ``ge``/``le`` constraints limit
number inputs. Option types can bring their own editor, see
`poetk.options`; those with a group, like hotkeys, are listed last, under
the group's heading. Fields of unsupported types are shown read-only.
"""

from collections.abc import Callable, Set
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from pydantic.fields import FieldInfo
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)

from poetk.options import Editor, EditorContext, option_editor, unwrap_optional

_INT_LIMIT = 2**31 - 1
_FLOAT_LIMIT = 1e9

HEADING_STYLE = "color: #c8aa6e; font-weight: bold;"


class ModelForm(QWidget):
    """A form with one editor per field of a Pydantic model."""

    def __init__(
        self,
        model: type[BaseModel],
        value: BaseModel,
        exclude: Set[str] = frozenset(),
        on_recording: Callable[[bool], None] = lambda recording: None,
    ) -> None:
        """Create editors for the fields of ``model``, filled from ``value``.

        Fields whose editor has a group come last, under the group's name.
        ``on_recording`` is called with `True` when a field starts recording
        keys, like a hotkey's, and with `False` when it stops.
        """
        super().__init__()
        self._context = EditorContext(on_recording=on_recording)
        self._layout = QFormLayout(self)
        self._editors: dict[str, Editor] = {}
        groups: dict[str | None, list[str]] = {None: []}
        for name, field in model.model_fields.items():
            if name not in exclude:
                editor = option_editor(field)
                group = editor.group if editor is not None else None
                groups.setdefault(group, []).append(name)
        for group, names in groups.items():
            if group is not None:
                self._add_heading(group)
            for name in names:
                field = model.model_fields[name]
                self._add_row(name, field, getattr(value, name))

    def _add_row(self, name: str, field: FieldInfo, current: Any) -> None:
        editor = create_editor(field, current, self._context)
        label = QLabel(field.title or name.replace("_", " ").capitalize())
        label.setToolTip(field.description or "")
        editor.widget.setToolTip(field.description or "")
        self._layout.addRow(label, editor.widget)
        self._editors[name] = editor

    def _add_heading(self, text: str) -> None:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: rgba(200, 170, 110, 100);")
        heading = QLabel(text)
        heading.setStyleSheet(HEADING_STYLE)
        self._layout.addRow(line)
        self._layout.addRow(heading)

    def values(self) -> dict[str, Any]:
        """The current values of all editors, by field name."""
        return {name: editor.value() for name, editor in self._editors.items()}


def create_editor(
    field: FieldInfo, current: Any, context: EditorContext | None = None
) -> Editor:
    """Create an editor for ``field``, showing the ``current`` value.

    Types that bring their own editor get it, see `poetk.options`.
    """
    annotation, optional = unwrap_optional(field.annotation)
    custom = option_editor(field)
    if custom is not None:
        return custom.create(current, optional, context or EditorContext())
    if annotation is bool:
        return _checkbox(current)
    if annotation is int:
        return _int_spinbox(field, current)
    if annotation is float:
        return _float_spinbox(field, current)
    if annotation is str:
        return _line_edit(current, optional)
    if annotation is Path:
        return _path_edit(current, optional)
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return _combobox(annotation, current)
    return _read_only(current)


def _bounds(field: FieldInfo) -> tuple[float | None, float | None]:
    lower = upper = None
    for constraint in field.metadata:
        lower = getattr(constraint, "ge", lower)
        upper = getattr(constraint, "le", upper)
    return lower, upper


def _checkbox(current: bool) -> Editor:
    checkbox = QCheckBox()
    checkbox.setChecked(current)
    return Editor(checkbox, checkbox.isChecked)


def _int_spinbox(field: FieldInfo, current: int) -> Editor:
    lower, upper = _bounds(field)
    spinbox = QSpinBox()
    spinbox.setRange(
        int(lower) if lower is not None else -_INT_LIMIT,
        int(upper) if upper is not None else _INT_LIMIT,
    )
    spinbox.setValue(current)
    return Editor(spinbox, spinbox.value)


def _float_spinbox(field: FieldInfo, current: float) -> Editor:
    lower, upper = _bounds(field)
    spinbox = QDoubleSpinBox()
    spinbox.setDecimals(2)
    spinbox.setSingleStep(0.05)
    spinbox.setRange(
        lower if lower is not None else -_FLOAT_LIMIT,
        upper if upper is not None else _FLOAT_LIMIT,
    )
    spinbox.setValue(current)
    return Editor(spinbox, spinbox.value)


def _line_edit(current: str | None, optional: bool) -> Editor:
    line_edit = QLineEdit(current or "")

    def value() -> str | None:
        text = line_edit.text()
        return None if optional and not text else text

    return Editor(line_edit, value)


def _path_edit(current: Path | None, optional: bool) -> Editor:
    line_edit = QLineEdit(str(current) if current else "")
    browse = QPushButton("Browse...")

    def choose_file() -> None:
        path, _ = QFileDialog.getOpenFileName(browse, "Choose file", line_edit.text())
        if path:
            line_edit.setText(path)

    browse.clicked.connect(choose_file)

    widget = QWidget()
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(line_edit)
    layout.addWidget(browse)

    def value() -> Path | None:
        text = line_edit.text()
        return None if optional and not text else Path(text)

    return Editor(widget, value)


def _combobox(enum: type[Enum], current: Enum) -> Editor:
    combobox = QComboBox()
    for member in enum:
        combobox.addItem(member.name.replace("_", " ").capitalize(), member)
    combobox.setCurrentIndex(list(enum).index(current))
    return Editor(combobox, combobox.currentData)


def _read_only(current: Any) -> Editor:
    label = QLabel(str(current))
    label.setEnabled(False)
    return Editor(label, lambda: current)
