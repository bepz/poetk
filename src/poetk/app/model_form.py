"""Editor forms generated from Pydantic models.

Each field gets an editor that matches its type. The field's ``title`` is the
label, its ``description`` the tooltip, and ``ge``/``le`` constraints limit
number inputs. `ZoneId` fields get a `ZonePicker`. Fields of unsupported
types are shown read-only.
"""

from collections.abc import Callable, Set
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from types import NoneType, UnionType
from typing import Annotated, Any, Union, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)

from poetk.zones import ZoneIdMarker, ZonePicker, bundled_zones

_INT_LIMIT = 2**31 - 1
_FLOAT_LIMIT = 1e9


@dataclass(frozen=True)
class Editor:
    """A widget that edits one field, and how to read its value."""

    widget: QWidget
    value: Callable[[], Any]


class ModelForm(QWidget):
    """A form with one editor per field of a Pydantic model."""

    def __init__(
        self,
        model: type[BaseModel],
        value: BaseModel,
        exclude: Set[str] = frozenset(),
    ) -> None:
        """Create editors for the fields of ``model``, filled from ``value``."""
        super().__init__()
        layout = QFormLayout(self)
        self._editors: dict[str, Editor] = {}
        for name, field in model.model_fields.items():
            if name in exclude:
                continue
            editor = create_editor(field, getattr(value, name))
            label = QLabel(field.title or name.replace("_", " ").capitalize())
            label.setToolTip(field.description or "")
            editor.widget.setToolTip(field.description or "")
            layout.addRow(label, editor.widget)
            self._editors[name] = editor

    def values(self) -> dict[str, Any]:
        """The current values of all editors, by field name."""
        return {name: editor.value() for name, editor in self._editors.items()}


def create_editor(field: FieldInfo, current: Any) -> Editor:
    """Create an editor for ``field``, showing the ``current`` value."""
    annotation, optional = _unwrap_optional(field.annotation)
    if _is_zone_id(field, annotation):
        return _zone_picker(current, optional)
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


def _unwrap_optional(annotation: Any) -> tuple[Any, bool]:
    """Turn ``X | None`` into ``(X, True)`` and anything else into ``(it, False)``."""
    if get_origin(annotation) in (Union, UnionType):
        args = [arg for arg in get_args(annotation) if arg is not NoneType]
        if len(args) == 1:
            return args[0], True
    return annotation, False


def _is_zone_id(field: FieldInfo, annotation: Any) -> bool:
    # Pydantic moves the marker of `ZoneId` into the field's metadata, but
    # keeps it in the annotation of `ZoneId | None`.
    markers = [*field.metadata]
    if get_origin(annotation) is Annotated:
        markers += annotation.__metadata__
    return any(isinstance(marker, ZoneIdMarker) for marker in markers)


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


def _zone_picker(current: str | None, optional: bool) -> Editor:
    picker = ZonePicker(bundled_zones())
    if optional:
        picker.insertItem(0, "None", "")
    picker.set_zone(current or "")

    def value() -> str | None:
        zone = picker.zone()
        return None if optional and not zone else zone

    return Editor(picker, value)


def _read_only(current: Any) -> Editor:
    label = QLabel(str(current))
    label.setEnabled(False)
    return Editor(label, lambda: current)
