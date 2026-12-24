"""How the options show an option type: editors for the fields of tool options.

The options give each field of a tool's options model an editor that fits
its type. poetk's own option types, like `ZoneId` and `Hotkey`, bring their
editor in their metadata, as an `OptionEditor`. A tool's own types can bring
one too, for options the options don't know how to edit::

    class TagsEditor(OptionEditor):
        def create(self, current, optional, context):
            field = QLineEdit(", ".join(current))
            return Editor(field, lambda: field.text().split(", "))

    tags: Annotated[list[str], TagsEditor()] = []

An empty text or path field shows in gray what it stands for: the field's
default, or for an optional field, what its `Placeholder` says::

    notes_folder: Annotated[Path | None, Placeholder(in_data_dir="notes")] = None
"""

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import NoneType, UnionType
from typing import Annotated, Any, Union, get_args, get_origin

from pydantic.fields import FieldInfo
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QWidget


@dataclass(frozen=True)
class Editor:
    """A widget that edits one option, and how to read its value."""

    widget: QWidget
    value: Callable[[], Any]
    """Returns the option's value as the user set it."""
    buttons: Sequence[QWidget] = ()
    """Shown at the right of the option's heading, for an option that is a
    section of its own, see `OptionEditor.section`, such as one that adds
    an entry to a list."""


@dataclass(frozen=True)
class EditorContext:
    """What poetk tells an editor about its option and the options around it."""

    on_recording: Callable[[bool], None] = lambda recording: None
    """Call with `True` while the editor records keys, e.g. for a hotkey, so
    poetk's hotkeys don't react to them, and with `False` afterwards."""

    data_dir: Path | None = None
    """The data folder of the tool whose options these are, if any."""

    default: Any = None
    """The option's default, `None` if it has none."""


@dataclass(frozen=True)
class Placeholder:
    """Says what an empty option stands for, shown in gray in its field.

    Put it in the metadata of an optional text or path option that falls
    back to something, e.g. ``Annotated[str | None, Placeholder("Everyone")]``.
    """

    text: str = ""
    """Shown in the empty field."""

    in_data_dir: str | None = None
    """A path in the tool's data folder, shown in full instead of ``text``,
    e.g. ``"notes"`` for a folder of notes the tool uses by default."""

    def text_for(self, data_dir: Path | None) -> str:
        """The text to show, for a tool with the data folder ``data_dir``."""
        if self.in_data_dir is not None and data_dir is not None:
            return str(data_dir / self.in_data_dir)
        return self.text


@dataclass(frozen=True)
class Group:
    """Lists an option under a heading, after the options without one.

    Put it in the metadata of each option of the group, e.g.
    ``Annotated[bool, Group("Updates")]``. Groups show in the order of their
    first option, each with its options in the order of their fields.
    """

    name: str
    """The heading."""


class OptionEditor(ABC):
    """Gives an option type its own editor in the options."""

    group: str | None = None
    """Options with a group are listed after the others, under the group's
    name as a heading, e.g. *Hotkeys*."""

    section: bool = False
    """Whether the option is a section of its own, e.g. for a list: its title
    is a heading, with an info icon whose tooltip is its description and the
    editor's `Editor.buttons` at its right, and its editor takes the whole
    width. Sections come last, after the groups."""

    @abstractmethod
    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """Create the editor, showing the ``current`` value.

        Args:
            current: The option's value, `None` if it is optional and unset.
            optional: Whether the option's type allows `None`, as in
                ``Color | None``.
            context: What poetk tells the editor about the options.
        """


@dataclass(frozen=True)
class PercentSlider(OptionEditor):
    """Edits a number option with a slider that shows it in percent.

    Put it in the metadata of a `float` option, with the bounds of the option,
    e.g. ``Annotated[float, Field(ge=0.1, le=1), PercentSlider(0.1, 1)]``.
    """

    minimum: float = 0.0
    """The lowest value, like 0.1 for 10%."""
    maximum: float = 1.0
    """The highest value, like 1 for 100%."""

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """A slider in steps of 1%, with the value in percent beside it."""
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(round(self.minimum * 100), round(self.maximum * 100))
        slider.setPageStep(10)
        slider.setValue(round(current * 100))
        percent = QLabel()
        percent.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        # As wide as the widest value, so the slider doesn't change its width.
        widest = f"{slider.maximum()}%"
        percent.setMinimumWidth(percent.fontMetrics().horizontalAdvance(widest))
        slider.valueChanged.connect(lambda value: percent.setText(f"{value}%"))
        percent.setText(f"{slider.value()}%")
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(slider, stretch=1)
        layout.addWidget(percent)
        return Editor(widget, lambda: slider.value() / 100)


def unwrap_optional(annotation: Any) -> tuple[Any, bool]:
    """Turn ``X | None`` into ``(X, True)`` and anything else into ``(it, False)``."""
    if get_origin(annotation) in (Union, UnionType):
        args = [arg for arg in get_args(annotation) if arg is not NoneType]
        if len(args) == 1:
            return args[0], True
    return annotation, False


def field_title(name: str, field: FieldInfo) -> str:
    """What the options call ``field``: its title, or else its ``name``."""
    return field.title or name.replace("_", " ").capitalize()


def option_editor(field: FieldInfo) -> OptionEditor | None:
    """The editor the type of ``field`` brings, if any."""
    return _find(field, OptionEditor)


def option_group(field: FieldInfo) -> str | None:
    """The heading ``field`` is listed under: its `Group`'s, or its type's."""
    group = _find(field, Group)
    if group is not None:
        return group.name
    editor = option_editor(field)
    return None if editor is None else editor.group


def placeholder(field: FieldInfo) -> Placeholder | None:
    """What an empty ``field`` stands for, if its type or the field says so."""
    return _find(field, Placeholder)


def _find[T](field: FieldInfo, kind: type[T]) -> T | None:
    """The first item of ``kind`` in the metadata of ``field``."""
    # Pydantic moves the metadata of e.g. `ZoneId` into the field's, but
    # keeps it in the annotation of `ZoneId | None`.
    annotation, _optional = unwrap_optional(field.annotation)
    metadata = [*field.metadata]
    if get_origin(annotation) is Annotated:
        metadata += annotation.__metadata__
    return next((item for item in metadata if isinstance(item, kind)), None)
