"""Keyboard shortcuts for global hotkeys, and the `Hotkey` option type.

A shortcut is written like ``"Ctrl+Shift+Space"``: modifiers plus a letter,
digit, Space, or F1 to F24. Letters, digits and Space need a modifier, or
the hotkey would take the key away from the game.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, override

from pydantic import AfterValidator
from PySide6.QtCore import Qt
from PySide6.QtGui import QFocusEvent, QKeySequence
from PySide6.QtWidgets import QKeySequenceEdit

from poetk.options import Editor, EditorContext, OptionEditor

# Modifier flags of the Win32 RegisterHotKey function.
MOD_ALT = 0x1
MOD_CONTROL = 0x2
MOD_SHIFT = 0x4
MOD_WIN = 0x8

_MODIFIERS = {
    Qt.KeyboardModifier.AltModifier: MOD_ALT,
    Qt.KeyboardModifier.ControlModifier: MOD_CONTROL,
    Qt.KeyboardModifier.ShiftModifier: MOD_SHIFT,
    Qt.KeyboardModifier.MetaModifier: MOD_WIN,
}

_VK_F1 = 0x70
"""The Win32 virtual key of F1; F2 to F24 follow it."""


class HotkeyError(ValueError):
    """A shortcut can't be a global hotkey. The message says why."""


@dataclass(frozen=True)
class Shortcut:
    """A key combination in Win32 terms."""

    modifiers: int
    virtual_key: int

    @property
    def is_function_key(self) -> bool:
        """Whether the key is one of F1 to F24."""
        return _VK_F1 <= self.virtual_key < _VK_F1 + 24


def parse_shortcut(text: str) -> Shortcut:
    """Parse a shortcut like ``"Ctrl+Shift+Space"`` for a global hotkey.

    Raises:
        HotkeyError: If ``text`` isn't a single supported key combination, or
            is a letter, digit or Space without a modifier.
    """
    sequence = QKeySequence(text)
    if sequence.count() != 1:
        raise HotkeyError(f"Invalid shortcut {text!r}.")

    combination = sequence[0]  # ty: ignore[not-subscriptable] - missing in PySide6 stubs
    modifiers = 0
    for qt_modifier, win_modifier in _MODIFIERS.items():
        if combination.keyboardModifiers() & qt_modifier:
            modifiers |= win_modifier
    shortcut = Shortcut(modifiers, _virtual_key(combination.key(), text))
    if not shortcut.modifiers and not shortcut.is_function_key:
        raise HotkeyError(
            f"The shortcut {text!r} needs a modifier like Ctrl, "
            "so the game still gets the key."
        )
    return shortcut


def _virtual_key(key: Qt.Key, text: str) -> int:
    code = key.value
    is_letter = Qt.Key.Key_A.value <= code <= Qt.Key.Key_Z.value
    is_digit = Qt.Key.Key_0.value <= code <= Qt.Key.Key_9.value
    if is_letter or is_digit or key == Qt.Key.Key_Space:
        return code  # Qt and Win32 use the same codes for these keys.
    if Qt.Key.Key_F1.value <= code <= Qt.Key.Key_F24.value:
        return _VK_F1 + code - Qt.Key.Key_F1.value
    raise HotkeyError(
        f"Invalid shortcut {text!r}: use a letter, digit, Space or F1 to F24."
    )


def _check(text: str) -> str:
    parse_shortcut(text)
    return text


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


class HotkeyEditor(OptionEditor):
    """Records a `Hotkey` option as the user presses the keys."""

    group = "Hotkeys"

    def create(self, current: Any, optional: bool, context: EditorContext) -> Editor:
        """A key recorder that rejects keys that can't be a hotkey."""
        edit = _HotkeyEdit(current or "", context.on_recording)
        edit.setMaximumSequenceLength(1)
        edit.setClearButtonEnabled(optional)
        accepted = current or ""

        def check() -> None:
            # Keys that can't be a hotkey bring back the hotkey from before.
            nonlocal accepted
            text = _text(edit)
            if (text or not optional) and not is_usable(text):
                edit.setKeySequence(QKeySequence(accepted))
            else:
                accepted = text

        edit.editingFinished.connect(check)

        def value() -> str | None:
            text = _text(edit)
            return None if optional and not text else text

        return Editor(edit, value)


def is_usable(text: str) -> bool:
    """Whether ``text`` is a shortcut that works as a global hotkey."""
    try:
        parse_shortcut(text)
    except HotkeyError:
        return False
    return True


def _text(edit: QKeySequenceEdit) -> str:
    return edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)


Hotkey = Annotated[str, AfterValidator(_check), HotkeyEditor()]
"""A keyboard shortcut like ``"Ctrl+F1"``, as an option.

Options of this type must be shortcuts `parse_shortcut` accepts. The options
list hotkeys apart from the other options, under *Hotkeys*, and record them
as the user presses the keys::

    class MyConfig(BaseModel):
        start_hotkey: Hotkey | None = None
"""
