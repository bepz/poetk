"""Asking the user how to resolve invalid persisted options."""

from typing import Any

from PySide6.QtWidgets import QMessageBox

from poetk.config import ConfigSection, Resolution


class InvalidConfigDialog(QMessageBox):
    """Lists the invalid values of a section and offers ways to resolve them."""

    def __init__(self, title: str, section: ConfigSection[Any]) -> None:
        """Create the dialog for ``section``, which belongs to ``title``."""
        super().__init__()
        self.setIcon(QMessageBox.Icon.Warning)
        self.setWindowTitle("poetk: invalid options")
        self.setText(f"The saved options of {title} are invalid.")
        errors = "\n".join(
            f"• {error.field}: {error.message}" for error in section.errors
        )
        self.setInformativeText(
            f"{errors}\n\nA backup of the options file is made before any change."
        )

        role = QMessageBox.ButtonRole
        self.keep_valid_button = self.addButton("Keep valid values", role.AcceptRole)
        self.reset_button = self.addButton("Reset to defaults", role.DestructiveRole)
        self.leave_button = self.addButton("Leave for now", role.RejectRole)
        self.setDefaultButton(self.keep_valid_button)

    def resolution(self) -> Resolution:
        """The resolution the user chose. `Resolution.LEAVE` if none yet."""
        clicked = self.clickedButton()
        if clicked is self.keep_valid_button:
            return Resolution.KEEP_VALID
        if clicked is self.reset_button:
            return Resolution.RESET_SECTION
        return Resolution.LEAVE


def ask_resolution(title: str, section: ConfigSection[Any]) -> Resolution:
    """Show an `InvalidConfigDialog` and wait for the user's choice."""
    dialog = InvalidConfigDialog(title, section)
    dialog.exec()
    return dialog.resolution()
