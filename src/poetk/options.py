"""How the options show an option type: editors for the fields of tool options.

The options give each field of a tool's options model an editor that fits
its type. An option type can bring its own editor: put an `OptionEditor` in
its metadata, like `ZoneId` and `Hotkey` do::

    class ColorEditor(OptionEditor):
        def create(self, current, optional, context):
            picker = ColorPicker(current)
            return Editor(picker, picker.color)


    Color = Annotated[str, ColorEditor()]
"""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from types import NoneType, UnionType
from typing import Annotated, Any, Union, get_args, get_origin

from pydantic.fields import FieldInfo
from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class Editor:
    """A widget that edits one option, and how to read its value."""

    widget: QWidget
    value: Callable[[], Any]
    """Returns the option's value as the user set it."""


@dataclass(frozen=True)
class EditorContext:
    """What poetk tells editors about the options they are part of."""

    on_recording: Callable[[bool], None] = lambda recording: None
    """Call with `True` while the editor records keys, e.g. for a hotkey, so
    poetk's hotkeys don't react to them, and with `False` afterwards."""


class OptionEditor(ABC):
    """Gives an option type its own editor in the options."""

    group: str | None = None
    """Options with a group are listed after the others, under the group's
    name as a heading, e.g. *Hotkeys*."""

    @abstractmethod
    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """Create the editor, showing the ``current`` value.

        Args:
            current: The option's value, `None` if it is optional and unset.
            optional: Whether the option's type allows `None`, as in
                ``Color | None``.
            context: What poetk tells the editor about the options.
        """


def unwrap_optional(annotation: Any) -> tuple[Any, bool]:
    """Turn ``X | None`` into ``(X, True)`` and anything else into ``(it, False)``."""
    if get_origin(annotation) in (Union, UnionType):
        args = [arg for arg in get_args(annotation) if arg is not NoneType]
        if len(args) == 1:
            return args[0], True
    return annotation, False


def option_editor(field: FieldInfo) -> OptionEditor | None:
    """The editor the type of ``field`` brings, if any."""
    # Pydantic moves the metadata of e.g. `ZoneId` into the field's, but
    # keeps it in the annotation of `ZoneId | None`.
    annotation, _optional = unwrap_optional(field.annotation)
    metadata = [*field.metadata]
    if get_origin(annotation) is Annotated:
        metadata += annotation.__metadata__
    return next((item for item in metadata if isinstance(item, OptionEditor)), None)
