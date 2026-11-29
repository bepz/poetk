"""The central options panel with global and tool-specific options."""

from collections.abc import Callable
from importlib.metadata import version
from typing import Any

from pydantic import BaseModel, ValidationError
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from poetk.app.model_form import ModelForm
from poetk.app.tool_manager import ToolManager
from poetk.config import ConfigSection, GlobalConfig, Resolution

type Resolve = Callable[[ConfigSection[Any], Resolution], None]

_ERROR_STYLE = "color: #d9534f;"
_NAVIGATION_WIDTH = 180


class OptionsPanel(QWidget):
    """Options on pages that the user picks from a list on the left.

    The pages are *General* for poetk itself, *Tools* to enable or disable
    each tool, one page for each enabled tool that has options, and *About*.
    Changes are validated and saved on OK or Apply. A page whose saved options
    are invalid shows the problems and offers to resolve them.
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
        self.setMinimumSize(760, 460)
        self._global_config = global_config
        self._tools = tools
        self._resolve = resolve

        self.navigation = QListWidget()
        self.navigation.setFixedWidth(_NAVIGATION_WIDTH)
        self.pages = QStackedWidget()
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)

        self.error_label = QLabel()
        self.error_label.setStyleSheet(_ERROR_STYLE)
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

        body = QHBoxLayout()
        body.addWidget(self.navigation)
        body.addWidget(self.pages, stretch=1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(body, stretch=1)
        layout.addWidget(self.error_label)
        layout.addWidget(buttons)

        self._general_form: ModelForm | None = None
        self._tool_forms: dict[str, ModelForm] = {}
        self._enabled_checkboxes: dict[str, QCheckBox] = {}
        self._tool_items: dict[str, QListWidgetItem] = {}

    def refresh(self) -> None:
        """Rebuild all pages from the current option values."""
        self.navigation.clear()
        while (page := self.pages.widget(0)) is not None:
            self.pages.removeWidget(page)
            page.deleteLater()
        self._general_form = None
        self._tool_forms.clear()
        self._enabled_checkboxes.clear()
        self._tool_items.clear()
        self.error_label.hide()

        self._add_page("General", self._general_page())
        self._add_page("Tools", self._tools_page())
        for tool_id, section in self._tools.sections.items():
            if section.model.model_fields:
                name = self._tools.name(tool_id)
                item = self._add_page(name, self._tool_page(name, tool_id, section))
                self._tool_items[tool_id] = item
                item.setHidden(not self._enabled_checkboxes[tool_id].isChecked())
        self._add_page("About", self._about_page())
        self.navigation.setCurrentRow(0)

    def page_titles(self) -> list[str]:
        """The titles of the pages the user can choose, in order."""
        items = (self.navigation.item(row) for row in range(self.navigation.count()))
        return [item.text() for item in items if not item.isHidden()]

    def show_page(self, title: str) -> QWidget:
        """Show the page called ``title`` and return it."""
        row = next(
            row
            for row in range(self.navigation.count())
            if self.navigation.item(row).text() == title
        )
        self.navigation.setCurrentRow(row)
        page = self.pages.widget(row)
        assert page is not None, "Every entry in the list has a page."
        return page

    def apply(self) -> bool:
        """Validate and save all changes.

        Invalid saved options that the user hasn't resolved stay as they are.

        Returns:
            Whether all values were valid and saved. If not, nothing is saved
            and the errors are shown in the panel.
        """
        errors: list[str] = []
        tool_values: dict[str, BaseModel] = {}
        for tool_id, form in self._tool_forms.items():
            section = self._tools.sections[tool_id]
            value = _validate(
                section.model, form.values(), self._tools.name(tool_id), errors
            )
            if value is not None:
                tool_values[tool_id] = value

        global_value: GlobalConfig | None = None
        if self._general_form is not None:
            global_value = _validate(
                GlobalConfig, self._global_values(self._general_form), "General", errors
            )

        if errors:
            self.error_label.setText("\n".join(errors))
            self.error_label.show()
            return False

        self.error_label.hide()
        for tool_id, value in tool_values.items():
            section = self._tools.sections[tool_id]
            if value != section.value:
                section.update(value)
        if global_value is not None and global_value != self._global_config.value:
            self._global_config.update(global_value)
        return True

    def accept(self) -> None:
        """Save all changes and close, unless some values are invalid."""
        if self.apply():
            self.closed.emit()

    def _add_page(self, title: str, page: QWidget) -> QListWidgetItem:
        item = QListWidgetItem(title)
        self.navigation.addItem(item)
        self.pages.addWidget(page)
        return item

    def _global_values(self, form: ModelForm) -> dict[str, Any]:
        enabled_tools = dict(self._global_config.value.enabled_tools)
        for tool_id, checkbox in self._enabled_checkboxes.items():
            if checkbox.isChecked() != self._global_config.value.is_tool_enabled(
                tool_id
            ):
                enabled_tools[tool_id] = checkbox.isChecked()
        return {**form.values(), "enabled_tools": enabled_tools}

    def _general_page(self) -> QWidget:
        page, layout = _page("General")
        if self._global_config.is_valid:
            self._general_form = ModelForm(
                GlobalConfig, self._global_config.value, exclude={"enabled_tools"}
            )
            layout.addWidget(self._general_form)
        else:
            layout.addWidget(self._resolution(self._global_config))

        # Takes effect right away: panel positions aren't an option to apply.
        reset = QPushButton("Reset panel positions")
        reset.setToolTip("Move all panels back to where poetk places them.")
        reset.clicked.connect(self.reset_positions_requested)
        layout.addWidget(reset, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()
        return page

    def _tools_page(self) -> QWidget:
        page, layout = _page("Tools")
        enabled = self._global_config.value_with_defaults
        for tool_id in self._tools.sections:
            checkbox = QCheckBox(self._tools.name(tool_id))
            checkbox.setChecked(enabled.is_tool_enabled(tool_id))
            # Enabled tools are saved with poetk's own options.
            checkbox.setEnabled(self._global_config.is_valid)
            checkbox.toggled.connect(
                lambda checked, tool_id=tool_id: self._show_tool_page(tool_id, checked)
            )
            self._enabled_checkboxes[tool_id] = checkbox
            layout.addWidget(checkbox)
        if not self._global_config.is_valid:
            note = QLabel("Fix poetk's options on the General page to change these.")
            note.setWordWrap(True)
            layout.addWidget(note)
        layout.addStretch()
        return page

    def _show_tool_page(self, tool_id: str, visible: bool) -> None:
        item = self._tool_items.get(tool_id)
        if item is not None:
            item.setHidden(not visible)

    def _tool_page(
        self, name: str, tool_id: str, section: ConfigSection[Any]
    ) -> QWidget:
        page, layout = _page(name)
        if section.is_valid:
            form = ModelForm(section.model, section.value)
            self._tool_forms[tool_id] = form
            layout.addWidget(form)
        else:
            layout.addWidget(self._resolution(section))
        layout.addStretch()
        return page

    def _about_page(self) -> QWidget:
        page, layout = _page("About")
        layout.addWidget(QLabel(f"poetk {version('poetk')}"))
        description = QLabel(
            "Path of Exile Toolkit: an in-game overlay for Path of Exile 2, "
            "and a framework for the tools that run in it."
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        layout.addStretch()
        return page

    def _resolution(self, section: ConfigSection[Any]) -> QWidget:
        """Explain what is invalid about ``section`` and offer to resolve it."""
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)

        problems = "\n".join(
            f"• {error.field}: {error.message}" for error in section.errors
        )
        summary = QLabel(f"The saved options are invalid:\n{problems}")
        summary.setStyleSheet(_ERROR_STYLE)
        summary.setWordWrap(True)
        layout.addWidget(summary)
        layout.addWidget(QLabel("A backup of the options file is made first."))

        buttons = QHBoxLayout()
        for text, resolution in (
            ("Keep valid values", Resolution.KEEP_VALID),
            ("Reset to defaults", Resolution.RESET_SECTION),
        ):
            button = QPushButton(text)
            button.clicked.connect(
                lambda _=False, resolution=resolution: self._resolve_and_refresh(
                    section, resolution
                )
            )
            buttons.addWidget(button)
        buttons.addStretch()
        layout.addLayout(buttons)
        return box

    def _resolve_and_refresh(
        self, section: ConfigSection[Any], resolution: Resolution
    ) -> None:
        self._resolve(section, resolution)
        current = self.navigation.currentItem().text()
        self.refresh()
        self.show_page(current)


def _page(title: str) -> tuple[QWidget, QVBoxLayout]:
    """Create an empty page with ``title`` as its heading."""
    page = QWidget()
    layout = QVBoxLayout(page)
    heading = QLabel(title)
    heading.setObjectName("title")
    layout.addWidget(heading)
    return page, layout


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
