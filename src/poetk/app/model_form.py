"""Editor forms generated from Pydantic models.

Each field gets an editor that matches its type. The field's ``title`` is the
label, its ``description`` the tooltip, and ``ge``/``le`` constraints limit
number inputs. `ZoneId` fields get a `ZonePicker`. `Hotkey` fields record a
key combination as the user presses it, and are listed last, under their own
heading. Fields of unsupported types are shown read-only.
"""

from collections.abc import Callable, Set
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from types import NoneType, UnionType
from typing import Annotated, Any, Union, get_args, get_origin, override

from pydantic import BaseModel
from pydantic.fields import FieldInfo
from PySide6.QtGui import QFocusEvent, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)

from poetk.app.hotkey import parse_shortcut
from poetk.config import HotkeyMarker
from poetk.zones import ZoneIdMarker, ZonePicker, bundled_zones

_INT_LIMIT = 2**31 - 1
_FLOAT_LIMIT = 1e9

_F1 = 0x70
_F24 = 0x87
"""The Win32 virtual keys of the function keys."""

HOTKEYS_HEADING = "Hotkeys"
HEADING_STYLE = "color: #c8aa6e; font-weight: bold;"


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
        on_recording: Callable[[bool], None] = lambda recording: None,
    ) -> None:
        """Create editors for the fields of ``model``, filled from ``value``.

        Hotkeys come last, under their own heading. ``on_recording`` is called
        with `True` when a hotkey field starts recording keys, and with
        `False` when it stops.
        """
        super().__init__()
        self._on_recording = on_recording
        self._layout = QFormLayout(self)
        self._editors: dict[str, Editor] = {}
        fields = {
            name: field
            for name, field in model.model_fields.items()
            if name not in exclude
        }
        hotkeys = [name for name, field in fields.items() if is_hotkey(field)]
        for name, field in fields.items():
            if name not in hotkeys:
                self._add_row(name, field, getattr(value, name))
        if hotkeys:
            self._add_heading(HOTKEYS_HEADING)
        for name in hotkeys:
            self._add_row(name, fields[name], getattr(value, name))

    def _add_row(self, name: str, field: FieldInfo, current: Any) -> None:
        editor = create_editor(field, current, on_recording=self._on_recording)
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
    field: FieldInfo,
    current: Any,
    on_recording: Callable[[bool], None] = lambda recording: None,
) -> Editor:
    """Create an editor for ``field``, showing the ``current`` value.

    ``on_recording`` is told when a hotkey editor starts and stops recording.
    """
    annotation, optional = _unwrap_optional(field.annotation)
    if _has_marker(field, annotation, ZoneIdMarker):
        return _zone_picker(current, optional)
    if _has_marker(field, annotation, HotkeyMarker):
        return _hotkey_edit(current, optional, on_recording)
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


def is_hotkey(field: FieldInfo) -> bool:
    """Whether ``field`` holds a `Hotkey`, also as ``Hotkey | None``."""
    annotation, _optional = _unwrap_optional(field.annotation)
    return _has_marker(field, annotation, HotkeyMarker)


def is_usable_hotkey(text: str) -> bool:
    """Whether ``text`` is a shortcut that works as a global hotkey.

    Letters, digits and Space need a modifier, or the hotkey would take the
    key away from the game.
    """
    try:
        shortcut = parse_shortcut(text)
    except ValueError:
        return False
    is_function_key = _F1 <= shortcut.virtual_key <= _F24
    return bool(shortcut.modifiers) or is_function_key


def _has_marker(field: FieldInfo, annotation: Any, marker_type: type) -> bool:
    # Pydantic moves the marker of e.g. `ZoneId` into the field's metadata,
    # but keeps it in the annotation of `ZoneId | None`.
    markers = [*field.metadata]
    if get_origin(annotation) is Annotated:
        markers += annotation.__metadata__
    return any(isinstance(marker, marker_type) for marker in markers)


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


class _HotkeyEdit(QKeySequenceEdit):
    """Records keys while it has the focus, and says so."""

    def __init__(self, current: str, on_recording: Callable[[bool], None]) -> None:
        super().__init__(QKeySequence(current))
        self._on_recording = on_recording

    @override
    def focusInEvent(self, event: QFocusEvent) -> None:
        self._on_recording(True)
        super().focusInEvent(event)

    @override
    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        self._on_recording(False)


def _hotkey_edit(
    current: str | None, optional: bool, on_recording: Callable[[bool], None]
) -> Editor:
    edit = _HotkeyEdit(current or "", on_recording)
    edit.setMaximumSequenceLength(1)
    edit.setClearButtonEnabled(optional)
    accepted = current or ""

    def check() -> None:
        # Keys that can't be a hotkey bring back the hotkey from before.
        nonlocal accepted
        text = _text(edit)
        if (text or not optional) and not is_usable_hotkey(text):
            edit.setKeySequence(QKeySequence(accepted))
        else:
            accepted = text

    edit.editingFinished.connect(check)

    def value() -> str | None:
        text = _text(edit)
        return None if optional and not text else text

    return Editor(edit, value)


def _text(edit: QKeySequenceEdit) -> str:
    return edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)


def _read_only(current: Any) -> Editor:
    label = QLabel(str(current))
    label.setEnabled(False)
    return Editor(label, lambda: current)
