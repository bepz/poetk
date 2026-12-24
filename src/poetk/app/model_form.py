"""Editor forms generated from Pydantic models.

Each field gets an editor that matches its type. The field's ``title`` is the
label, its ``description`` the tooltip, and ``ge``/``le`` constraints limit
number inputs. Option types can bring their own editor, see
`poetk.options`. Fields with a group, like hotkeys or those marked with
`Group`, are listed last, under the group's heading, and after them the
fields whose editor makes them a section of their own, whose description is
the tooltip of an info icon beside their heading. An `Enum` is a drop-down
list, a set of an `Enum` a checkbox per member. Fields of unsupported types
are shown read-only.

An empty text or path field shows in gray what it stands for, and means
that: the field's default, or `None` for an optional field, whose
`Placeholder` can say what `None` means.
"""

from collections.abc import Callable, Mapping, Sequence, Set
from dataclasses import replace
from enum import Enum
from pathlib import Path
from typing import Any, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo
from PySide6.QtCore import QSize, Qt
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

from poetk import theme
from poetk.options import (
    Editor,
    EditorContext,
    field_title,
    option_editor,
    option_group,
    placeholder,
    unwrap_optional,
)

INFO_ICON = Path(__file__).parent.parent / "icons" / "info.svg"
"""Shows the description of a section as its tooltip."""

_INFO_SIZE = QSize(14, 14)
_INT_LIMIT = 2**31 - 1
_FLOAT_LIMIT = 1e9


class ModelForm(QWidget):
    """A form with one editor per field of a Pydantic model."""

    def __init__(
        self,
        model: type[BaseModel],
        value: BaseModel,
        exclude: Set[str] = frozenset(),
        on_recording: Callable[[bool], None] = lambda recording: None,
        data_dir: Path | None = None,
        placeholders: Mapping[str, str] | None = None,
    ) -> None:
        """Create editors for the fields of ``model``, filled from ``value``.

        Fields with a group come last, under the group's name.
        ``on_recording`` is called with `True` when a field starts recording
        keys, like a hotkey's, and with `False` when it stops. ``data_dir``
        is the data folder of the tool whose options these are.
        ``placeholders`` tells, by field name, what empty fields stand for
        when only poetk knows it at the time, like a detected file.
        """
        super().__init__()
        self._context = EditorContext(on_recording=on_recording, data_dir=data_dir)
        self._placeholders = placeholders or {}
        self._layout = QFormLayout(self)
        # Lines the labels up with what is around the form, like its heading.
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._editors: dict[str, Editor] = {}
        groups: dict[str | None, list[str]] = {None: []}
        sections: list[str] = []
        for name, field in model.model_fields.items():
            if name in exclude:
                continue
            if (custom := option_editor(field)) is not None and custom.section:
                sections.append(name)
            else:
                groups.setdefault(option_group(field), []).append(name)
        for group, names in groups.items():
            if group is not None:
                self._add_heading(group)
            for name in names:
                field = model.model_fields[name]
                self._add_row(name, field, getattr(value, name))
        for name in sections:
            self._add_section(name, model.model_fields[name], getattr(value, name))

    def _add_row(self, name: str, field: FieldInfo, current: Any) -> None:
        editor = create_editor(
            field, current, self._context, self._placeholders.get(name)
        )
        label = QLabel(field_title(name, field))
        label.setToolTip(field.description or "")
        editor.widget.setToolTip(field.description or "")
        self._layout.addRow(label, editor.widget)
        self._editors[name] = editor

    def _add_section(self, name: str, field: FieldInfo, current: Any) -> None:
        editor = create_editor(field, current, self._context)
        self._add_heading(
            field_title(name, field), editor.buttons, hint=field.description
        )
        self._layout.addRow(editor.widget)
        self._editors[name] = editor

    def _add_heading(
        self, text: str, buttons: Sequence[QWidget] = (), hint: str | None = None
    ) -> None:
        """Add a line and ``text`` as a heading, with ``buttons`` at its right.

        ``hint`` shows as the tooltip of an info icon beside the heading.
        """
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        theme.style(line, _separator_style)
        heading = QLabel(text)
        theme.style_heading(heading)
        self._layout.addRow(line)
        if not buttons and not hint:
            self._layout.addRow(heading)
            return
        row = QHBoxLayout()
        row.addWidget(heading)
        if hint:
            row.addWidget(_info_icon(hint))
        row.addStretch()
        for button in buttons:
            row.addWidget(button)
        self._layout.addRow(row)

    def editor(self, name: str) -> Editor:
        """The editor of the field ``name``."""
        return self._editors[name]

    def add_row_below(self, name: str, widget: QWidget) -> None:
        """Show ``widget`` in a row of its own below the field ``name``."""
        editor = self._editors[name].widget
        row = next(
            row
            for row in range(self._layout.rowCount())
            if (item := self._layout.itemAt(row, QFormLayout.ItemRole.FieldRole))
            and item.widget() is editor
        )
        self._layout.insertRow(row + 1, "", widget)

    @property
    def values(self) -> dict[str, Any]:
        """The current values of all editors, by field name."""
        return {name: editor.value() for name, editor in self._editors.items()}


def _info_icon(hint: str) -> QLabel:
    """An info icon that shows ``hint`` as its tooltip."""
    icon = QLabel()
    icon.setToolTip(hint)
    icon.setCursor(Qt.CursorShape.WhatsThisCursor)
    theme.follow(
        icon, lambda _colors: icon.setPixmap(theme.icon(INFO_ICON).pixmap(_INFO_SIZE))
    )
    return icon


def _separator_style(colors: theme.Theme) -> str:
    return f"color: {theme.translucent(colors.accent, 100)};"


def create_editor(
    field: FieldInfo,
    current: Any,
    context: EditorContext | None = None,
    placeholder_text: str | None = None,
) -> Editor:
    """Create an editor for ``field``, showing the ``current`` value.

    Types that bring their own editor get it, see `poetk.options`. An empty
    text or path field shows ``placeholder_text`` in gray, if given, instead
    of what the field says it stands for.
    """
    annotation, optional = unwrap_optional(field.annotation)
    default = (
        None if field.is_required() else field.get_default(call_default_factory=True)
    )
    context = replace(context or EditorContext(), default=default)
    custom = option_editor(field)
    if custom is not None:
        return custom.create(current, optional, context)
    if annotation is bool:
        return _checkbox(current)
    if annotation is int:
        return _int_spinbox(field, current)
    if annotation is float:
        return _float_spinbox(field, current)
    empty = None if optional else default
    gray = (
        _placeholder_text(field, empty, context)
        if placeholder_text is None
        else placeholder_text
    )
    if annotation is str:
        return _line_edit(current, empty or "", optional, gray)
    if annotation is Path:
        return _path_edit(current, empty or Path(), optional, gray)
    if _is_enum(annotation):
        return _combobox(annotation, current)
    if get_origin(annotation) is set and _is_enum(
        member_type := get_args(annotation)[0]
    ):
        return _checkboxes(member_type, current)
    return _read_only(current)


def _is_enum(annotation: Any) -> bool:
    return isinstance(annotation, type) and issubclass(annotation, Enum)


def _placeholder_text(field: FieldInfo, empty: Any, context: EditorContext) -> str:
    """What an empty field shows in gray: what it stands for."""
    given = placeholder(field)
    if given is not None:
        return given.text_for(context.data_dir)
    return "" if empty is None else str(empty)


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


def _line_edit(current: str | None, default: str, optional: bool, gray: str) -> Editor:
    line_edit = QLineEdit(current or "")
    line_edit.setPlaceholderText(gray)

    def value() -> str | None:
        text = line_edit.text()
        if text:
            return text
        return None if optional else default

    return Editor(line_edit, value)


def _path_edit(
    current: Path | None, default: Path, optional: bool, gray: str
) -> Editor:
    line_edit = QLineEdit(str(current) if current else "")
    line_edit.setPlaceholderText(gray)
    browse = QPushButton("Browse...")

    def choose_file() -> None:
        start = line_edit.text() or line_edit.placeholderText()
        path, _ = QFileDialog.getOpenFileName(browse, "Choose file", start)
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
        if text:
            return Path(text)
        return None if optional else default

    return Editor(widget, value)


def _combobox(enum: type[Enum], current: Enum) -> Editor:
    combobox = QComboBox()
    for member in enum:
        combobox.addItem(_label(member), member)
    combobox.setCurrentIndex(list(enum).index(current))
    return Editor(combobox, combobox.currentData)


def _checkboxes(enum: type[Enum], current: Set[Enum]) -> Editor:
    widget = QWidget()
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    checkboxes: dict[Enum, QCheckBox] = {}
    for member in enum:
        checkbox = QCheckBox(_label(member))
        checkbox.setChecked(member in current)
        layout.addWidget(checkbox)
        checkboxes[member] = checkbox
    layout.addStretch()

    def value() -> set[Enum]:
        return {member for member, box in checkboxes.items() if box.isChecked()}

    return Editor(widget, value)


def _label(member: Enum) -> str:
    """How the options name ``member``, like *Dark red* for ``DARK_RED``."""
    return member.name.replace("_", " ").capitalize()


def _read_only(current: Any) -> Editor:
    label = QLabel(str(current))
    label.setEnabled(False)
    return Editor(label, lambda: current)
