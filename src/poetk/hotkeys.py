"""Keyboard shortcuts for global hotkeys, and the `Hotkey` option type.

A shortcut is written like ``"Ctrl+Shift+Space"``: optional modifiers plus
a letter, digit, Space, or F1 to F24. A global hotkey takes its keys away
from every other program, so a plain letter, digit or Space no longer
reaches the game while poetk runs; see `Shortcut.blocks_typing`.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, override

from pydantic import AfterValidator
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QFocusEvent, QKeySequence
from PySide6.QtWidgets import (
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk.options import Editor, EditorContext, OptionEditor

_ICONS = Path(__file__).parent / "icons"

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

    @property
    def blocks_typing(self) -> bool:
        """Whether the hotkey takes a key the game needs, like a plain S.

        Without a modifier, a letter, digit or Space no longer reaches the
        game, not even in chat, while the hotkey is registered.
        """
        return not self.modifiers and not self.is_function_key


def parse_shortcut(text: str) -> Shortcut:
    """Parse a shortcut like ``"Ctrl+Shift+Space"`` for a global hotkey.

    Raises:
        HotkeyError: If ``text`` isn't a single supported key combination.
    """
    sequence = QKeySequence(text)
    if sequence.count() != 1:
        raise HotkeyError(f"Invalid shortcut {text!r}.")

    combination = sequence[0]  # ty: ignore[not-subscriptable] - missing in PySide6 stubs
    modifiers = 0
    for qt_modifier, win_modifier in _MODIFIERS.items():
        if combination.keyboardModifiers() & qt_modifier:
            modifiers |= win_modifier
    return Shortcut(modifiers, _virtual_key(combination.key(), text))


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
        """A key recorder that rejects keys that can't be a hotkey.

        Below it, a warning shows while the hotkey blocks a key the game
        needs, like a plain S. A hotkey with a default shows an arrow at the
        end of the field while it is another, which brings the default back.
        """
        edit = _HotkeyEdit(current or "", context.on_recording)
        edit.setMaximumSequenceLength(1)
        edit.setClearButtonEnabled(optional)
        warning = QLabel()
        warning.setObjectName("hotkeyWarning")
        warning.setWordWrap(True)
        theme.style_dim(warning)
        accepted = current or ""

        def warn() -> None:
            text = _text(edit)
            blocks = bool(text) and parse_shortcut(text).blocks_typing
            warning.setText(
                f"{text} alone won't reach the game while poetk runs." if blocks else ""
            )
            warning.setVisible(blocks)

        def check() -> None:
            # Keys that can't be a hotkey bring back the hotkey from before.
            nonlocal accepted
            text = _text(edit)
            if (text or not optional) and not is_usable(text):
                edit.setKeySequence(QKeySequence(accepted))
            else:
                accepted = text
            warn()

        edit.editingFinished.connect(check)

        default = context.default or ""
        if default:
            reset = QAction(
                theme.icon(_ICONS / "reset.svg"), f"Reset to {default}", edit
            )
            reset.setObjectName("resetHotkey")
            _line_edit(edit).addAction(reset, QLineEdit.ActionPosition.TrailingPosition)

            def reset_to_default() -> None:
                edit.setKeySequence(QKeySequence(default))
                check()

            def show_reset() -> None:
                reset.setVisible(_text(edit) != default)

            reset.triggered.connect(reset_to_default)
            edit.keySequenceChanged.connect(show_reset)
            show_reset()

        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(edit)
        layout.addWidget(warning)
        # Only once it's in the editor: shown before, the warning would be a
        # window of its own, which takes the foreground from the game.
        warn()

        def value() -> str | None:
            text = _text(edit)
            return None if optional and not text else text

        return Editor(widget, value)


def is_usable(text: str) -> bool:
    """Whether ``text`` is a shortcut that works as a global hotkey."""
    try:
        parse_shortcut(text)
    except HotkeyError:
        return False
    return True


def _line_edit(edit: QKeySequenceEdit) -> QLineEdit:
    """The field in which ``edit`` shows the keys."""
    line = edit.findChild(QLineEdit)
    assert line is not None  # QKeySequenceEdit always has one.
    return line


def _text(edit: QKeySequenceEdit) -> str:
    return edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)


Hotkey = Annotated[str, AfterValidator(_check), HotkeyEditor()]
"""A keyboard shortcut like ``"Ctrl+F1"``, as an option.

Options of this type must be shortcuts `parse_shortcut` accepts. The options
list hotkeys on their own page, *Hotkeys*, under the tool's name, and record
them as the user presses the keys::

    class MyConfig(BaseModel):
        start_hotkey: Hotkey | None = None
"""
