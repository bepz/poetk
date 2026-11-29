"""The central options panel with global and tool-specific options."""

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ValidationError
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialogButtonBox,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from poetk.app.model_form import ModelForm
from poetk.app.tool_manager import ToolManager
from poetk.config import ConfigSection, GlobalConfig

type Resolve = Callable[[ConfigSection[Any]], None]


class OptionsPanel(QWidget):
    """Shows a General tab for poetk and one tab per installed tool.

    Each tool's tab has a switch to enable the tool and a form generated from
    its configuration model. Changes are validated and saved on OK or Apply.
    """

    closed = Signal()
    """Emitted when the user is done: after a successful OK, or on Cancel."""

    reset_positions_requested = Signal()
    """Emitted when the user wants all panels back in their default places."""

    def __init__(
        self,
        global_config: ConfigSection[GlobalConfig],
        tools: ToolManager,
        resolve: Resolve,
    ) -> None:
        """Create the panel. ``resolve`` is called to fix an invalid section."""
        super().__init__()
        self.setMinimumWidth(480)
        self._global_config = global_config
        self._tools = tools
        self._resolve = resolve

        self.tabs = QTabWidget()
        self.error_label = QLabel()
        self.error_label.setStyleSheet("color: #d9534f;")
        self.error_label.setWordWrap(True)
        self.error_label.hide()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Apply
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.closed)
        self.apply_button = buttons.button(QDialogButtonBox.StandardButton.Apply)
        self.apply_button.clicked.connect(self.apply)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.tabs)
        layout.addWidget(self.error_label)
        layout.addWidget(buttons)

        self._general_form: ModelForm | None = None
        self._tool_forms: dict[str, ModelForm] = {}
        self._enabled_checkboxes: dict[str, QCheckBox] = {}

    def refresh(self) -> None:
        """Rebuild all tabs from the current option values."""
        self.tabs.clear()
        self._tool_forms.clear()
        self._enabled_checkboxes.clear()
        self.error_label.hide()

        self.tabs.addTab(self._general_tab(), "General")
        for tool_id, section in self._tools.sections.items():
            self.tabs.addTab(
                self._tool_tab(tool_id, section), self._tools.name(tool_id)
            )

    def apply(self) -> bool:
        """Validate and save all changes.

        Returns:
            Whether all values were valid and saved. If not, nothing is saved
            and the errors are shown in the panel.
        """
        if self._general_form is None:
            return True

        errors: list[str] = []
        tool_values: dict[str, BaseModel] = {}
        for tool_id, form in self._tool_forms.items():
            section = self._tools.sections[tool_id]
            value = _validate(
                section.model, form.values(), self._tools.name(tool_id), errors
            )
            if value is not None:
                tool_values[tool_id] = value

        current = self._global_config.value
        enabled_tools = dict(current.enabled_tools)
        for tool_id, checkbox in self._enabled_checkboxes.items():
            if checkbox.isChecked() != current.is_tool_enabled(tool_id):
                enabled_tools[tool_id] = checkbox.isChecked()
        global_values = {**self._general_form.values(), "enabled_tools": enabled_tools}
        global_value = _validate(GlobalConfig, global_values, "General", errors)

        if errors or global_value is None:
            self.error_label.setText("\n".join(errors))
            self.error_label.show()
            return False

        self.error_label.hide()
        for tool_id, value in tool_values.items():
            section = self._tools.sections[tool_id]
            if value != section.value:
                section.update(value)
        if global_value != self._global_config.value:
            self._global_config.update(global_value)
        return True

    def accept(self) -> None:
        """Save all changes and close, unless some values are invalid."""
        if self.apply():
            self.closed.emit()

    def _general_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self._general_form = ModelForm(
            GlobalConfig, self._global_config.value, exclude={"enabled_tools"}
        )
        layout.addWidget(self._general_form)

        # Takes effect right away: panel positions aren't an option to apply.
        reset = QPushButton("Reset panel positions")
        reset.setToolTip("Move all panels back to where poetk places them.")
        reset.clicked.connect(self.reset_positions_requested)
        layout.addWidget(reset, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addStretch()
        return tab

    def _tool_tab(self, tool_id: str, section: ConfigSection[Any]) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        enabled = QCheckBox("Enabled")
        enabled.setChecked(self._global_config.value.is_tool_enabled(tool_id))
        self._enabled_checkboxes[tool_id] = enabled
        layout.addWidget(enabled)

        if section.is_valid:
            form = ModelForm(section.model, section.value)
            self._tool_forms[tool_id] = form
            layout.addWidget(form)
            if not section.model.model_fields:
                layout.addWidget(QLabel("This tool has no options."))
        else:
            layout.addWidget(QLabel("The saved options of this tool are invalid."))
            resolve = QPushButton("Resolve...")
            resolve.clicked.connect(lambda: self._resolve_and_refresh(section))
            layout.addWidget(resolve)

        layout.addStretch()
        return tab

    def _resolve_and_refresh(self, section: ConfigSection[Any]) -> None:
        self._resolve(section)
        current_tab = self.tabs.currentIndex()
        self.refresh()
        self.tabs.setCurrentIndex(current_tab)


def _validate[M: BaseModel](
    model: type[M], values: dict[str, Any], title: str, errors: list[str]
) -> M | None:
    """Validate ``values``, adding readable messages to ``errors`` on failure."""
    try:
        return model.model_validate(values)
    except ValidationError as error:
        for details in error.errors():
            field = ".".join(str(part) for part in details["loc"])
            errors.append(f"{title} > {field}: {details['msg']}")
        return None
