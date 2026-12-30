"""The central options panel with global and tool-specific options."""

from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path
from typing import Any, override

from pydantic import BaseModel, ValidationError
from PySide6.QtCore import (
    QAbstractItemModel,
    QEvent,
    QModelIndex,
    QPersistentModelIndex,
    QRect,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPalette, QShowEvent
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk.app.autostart import CANT_START_WITH_WINDOWS
from poetk.app.global_config import GLOBAL_SECTION, GlobalConfig
from poetk.app.hotkeys_page import (
    TEXT_GROUP,
    HotkeyGroup,
    HotkeysPage,
    hotkey_options,
)
from poetk.app.menus.config import MenusConfig, TextHotkeysConfig
from poetk.app.menus.page import MenusPage
from poetk.app.menus.runner import Menus
from poetk.app.menus.text_hotkeys import TextHotkeys
from poetk.app.menus.text_hotkeys_editor import TextHotkeysEditor
from poetk.app.model_form import ModelForm
from poetk.app.theme_tiles import ThemeTiles
from poetk.app.tool_manager import ToolManager
from poetk.app.updates import UpdateCheck, Updater
from poetk.config import ConfigSection, Resolution
from poetk.theme import ICON_SIZE

type Resolve = Callable[[ConfigSection[Any], Resolution], None]

_NAVIGATION_WIDTH = 180
"""How wide the page list is at least, unless the user makes it narrower. It is
wider where a name needs it."""

_MIN_NAVIGATION_WIDTH = 100
"""How narrow the user can make the page list."""

_DIVIDER_WIDTH = 8
"""How wide the area is that drags the line beside the page list."""

TOOL_PAGE_ROLE = Qt.ItemDataRole.UserRole
"""Marks the entries of the page list that belong to a tool."""

SEPARATOR_ROLE = Qt.ItemDataRole.UserRole + 1
"""Marks the lines in the page list that set the tool pages apart."""

_PAGE_INDEX_ROLE = Qt.ItemDataRole.UserRole + 2

_ITEM_PADDING = 10
"""Space between an entry's switch and the list's right edge."""
_SWITCH_WIDTH = 26
_SWITCH_HEIGHT = 14
_SWITCH_GAP = 8
"""Space between an entry's name and its switch."""
_SWITCH_MARGIN = 4
"""Clicks this close to the switch count as clicks on it."""
_SWITCH_OFF_ALPHA = 60
_KNOB_INSET = 2
_DISABLED_TOOL_ALPHA = 120
_ICON_GAP = 6
"""Space between a page's icon and its name."""
_ICONS = Path(__file__).parent.parent / "icons"
GENERAL_ICON = _ICONS / "sliders.svg"
MENUS_ICON = _ICONS / "menus.svg"
HOTKEYS_ICON = _ICONS / "hotkey.svg"
ABOUT_ICON = _ICONS / "info.svg"
_SEPARATOR_HEIGHT = 13
_SEPARATOR_ALPHA = 100

MENUS_PAGE = "Menus"
"""The title of the page with the user's menus."""

HOTKEYS_PAGE = "Hotkeys"
"""The title of the page with the hotkeys of poetk and the tools, and the user's."""

HOTKEYS_LINK = 'Set the hotkeys on the <a href="hotkeys">Hotkeys</a> page.'
"""Shown on the pages whose hotkeys the Hotkeys page lists."""

SWITCH_ON_FOR_HOTKEYS = "Switch the tool on to set its hotkeys."
"""Shown instead of `HOTKEYS_LINK` on the page of a tool that is off."""

FIX_GENERAL_FIRST = "Fix poetk's options on the General page to set its hotkeys."

ENABLE_HINT = "Switch on to enable the tool, off to disable it."
LOCKED_HINT = "Fix poetk's options on the General page to enable or disable tools."
NO_OPTIONS = "This tool has no options."

NO_CLIENT_LOG = "Not found: enter the path to Client.txt"
"""Shown in the empty client log path when auto-detect finds no log."""

LICENSE_NOTICE = (
    "poetk is free software under the MIT License. It uses Qt and Qt for "
    "Python under the GNU LGPLv3, and other open-source software. The Windows "
    "build lists them all, with their licenses and where to get their source, "
    "in THIRD-PARTY-NOTICES.txt next to poetk.exe."
)

GGG_NOTICE = (
    "This product isn't affiliated with or endorsed by Grinding Gear Games in any way."
)
"""The notice Grinding Gear Games asks every Path of Exile tool to show."""


_NAVIGATION_STYLE = (
    "QListWidget { border: none; } QListWidget::item { padding: 6px 0; }"
)
"""The delegate draws the entries: their padding only sets their height. The
line at the right is the `_Divider`."""


class _PageListDelegate(QStyledItemDelegate):
    """Draws the separator lines, and the pages' icons and names, tools with a switch.

    The icons start at the list's left edge, so they line up with the panel's
    title: no box shows the chosen page, only its color. A tool without an
    icon keeps its space. The switch behind a tool's name enables or disables
    the tool; the rest of the entry chooses its page.
    """

    @override
    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        if index.data(SEPARATOR_ROLE):
            self._paint_separator(painter, option)
        else:
            self._paint_page(painter, option, index)

    def _paint_separator(self, painter: QPainter, option: QStyleOptionViewItem) -> None:
        line = QColor(option.palette.color(QPalette.ColorRole.HighlightedText))
        line.setAlpha(_SEPARATOR_ALPHA)
        rect = option.rect
        painter.save()
        painter.setPen(line)
        y = rect.center().y()
        painter.drawLine(rect.left(), y, rect.right() - _ITEM_PADDING, y)
        painter.restore()

    def _paint_page(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        item = QStyleOptionViewItem(option)
        self.initStyleOption(item, index)
        colors = theme.current()
        if item.state & QStyle.StateFlag.State_Selected:
            text_color = QColor(colors.accent)
        elif item.state & QStyle.StateFlag.State_MouseOver:
            text_color = QColor(colors.text)
        else:
            text_color = QColor(colors.dim)
        name_rect = QRectF(item.rect)
        name_rect.setLeft(name_rect.left() + ICON_SIZE.width() + _ICON_GAP)
        switch = _switch_rect(item.rect)
        is_tool = bool(index.data(TOOL_PAGE_ROLE))
        if is_tool:
            name_rect.setRight(switch.left() - _SWITCH_GAP)
            if not _is_checked(index):
                text_color.setAlpha(_DISABLED_TOOL_ALPHA)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not item.icon.isNull():
            painter.setOpacity(text_color.alphaF())
            item.icon.paint(painter, _icon_rect(item.rect))
            painter.setOpacity(1)
        painter.setPen(text_color)
        painter.setFont(item.font)
        name = painter.fontMetrics().elidedText(
            item.text, Qt.TextElideMode.ElideRight, int(name_rect.width())
        )
        painter.drawText(name_rect, Qt.AlignmentFlag.AlignVCenter, name)
        if is_tool:
            _paint_switch(painter, switch, _is_checked(index))
        painter.restore()

    @override
    def editorEvent(
        self,
        event: QEvent,
        model: QAbstractItemModel,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> bool:
        """Toggle a tool when its switch is clicked, or Space pressed on it."""
        if not isinstance(event, QMouseEvent):
            return super().editorEvent(event, model, option, index)
        on_switch = (
            index.data(Qt.ItemDataRole.CheckStateRole) is not None
            and event.button() is Qt.MouseButton.LeftButton
            and _switch_rect(option.rect)
            .adjusted(-_SWITCH_MARGIN, -_SWITCH_MARGIN, _SWITCH_MARGIN, _SWITCH_MARGIN)
            .contains(event.position())
        )
        if not on_switch:
            # Not Qt's own handling: it would toggle a tool on a click at the
            # start of its name, where Qt puts a checkbox.
            return False
        switchable = bool(index.flags() & Qt.ItemFlag.ItemIsUserCheckable)
        if switchable and event.type() is QEvent.Type.MouseButtonRelease:
            state = (
                Qt.CheckState.Unchecked if _is_checked(index) else Qt.CheckState.Checked
            )
            model.setData(index, state, Qt.ItemDataRole.CheckStateRole)
        # Clicks on the switch don't choose the page.
        return True


class _Divider(QFrame):
    """The line between the page list and the page. Dragging it moves it."""

    grabbed = Signal()

    dragged = Signal(int)
    """Emitted with how far to the right the mouse is from where it grabbed it."""

    released = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setFixedWidth(_DIVIDER_WIDTH)
        self.setCursor(Qt.CursorShape.SplitHCursor)
        theme.style(self, _divider_style)
        self._grabbed_at: float | None = None

    @override
    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() is Qt.MouseButton.LeftButton:
            # On the screen, as the divider moves along with the mouse.
            self._grabbed_at = event.globalPosition().x()
            self.grabbed.emit()

    @override
    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._grabbed_at is not None:
            self.dragged.emit(round(event.globalPosition().x() - self._grabbed_at))

    @override
    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._grabbed_at is not None:
            self._grabbed_at = None
            self.released.emit()


class OptionsPanel(QWidget):
    """Options on pages that the user picks from a list on the left.

    The pages are *General* for poetk itself, *Menus* for the user's menus,
    *Hotkeys* for the hotkeys of poetk and every tool and those the user adds,
    one page for each tool, and *About*. A switch behind each tool's entry
    enables or disables it. Changes are validated and saved on OK or Apply. A page whose
    saved options are invalid shows the problems and offers to resolve them.
    """

    closed = Signal()
    """Emitted when the user is done: after a successful OK, or on Cancel."""

    reset_positions_requested = Signal()
    """Emitted when the user wants all panels back in their default places."""

    page_list_resized = Signal()
    """Emitted when the user changed `page_list_width`."""

    theme_previewed = Signal(object)
    """Emitted with the `Theme` the user chose, to show it before it's saved."""

    def __init__(
        self,
        global_config: ConfigSection[GlobalConfig],
        tools: ToolManager,
        menus: Menus,
        text_hotkeys: TextHotkeys,
        resolve: Resolve,
        on_recording: Callable[[bool], None] = lambda recording: None,
        detect_client_log: Callable[[], Path | None] = lambda: None,
        updater: Updater | None = None,
        can_start_with_windows: bool = False,
    ) -> None:
        """Create the panel.

        ``resolve`` is called to fix an invalid section, and ``on_recording``
        when a hotkey field starts or stops recording keys.
        ``detect_client_log`` finds the client log poetk uses while the
        option for its path is empty. ``updater`` checks for updates right
        away from the options; without one, poetk can't update itself, and
        its update options are grayed out. So is the option to start with
        Windows unless ``can_start_with_windows``.
        """
        super().__init__()
        self._on_recording = on_recording
        self._detect_client_log = detect_client_log
        self._updater = updater
        self._can_start_with_windows = can_start_with_windows
        self.setMinimumSize(760, 460)
        self._global_config = global_config
        self._tools = tools
        self._menus = menus
        self._text_hotkeys = text_hotkeys
        self._resolve = resolve

        self.navigation = QListWidget()
        self.navigation.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff  # Long names end with "…".
        )
        self.navigation.setItemDelegate(_PageListDelegate(self.navigation))
        self.navigation.setMouseTracking(True)  # Hovered names light up.
        self.navigation.setStyleSheet(_NAVIGATION_STYLE)
        self._page_list_width: int | None = None
        self.divider = _Divider()
        self._width_when_grabbed = 0
        self.divider.grabbed.connect(self._grab_divider)
        self.divider.dragged.connect(self._drag_divider)
        self.divider.released.connect(self.page_list_resized)
        self.pages = QStackedWidget()
        self.navigation.currentItemChanged.connect(
            lambda current, previous: self._show_page_of(current)
        )

        self.error_label = QLabel()
        _style_error(self.error_label)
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
        body.setSpacing(0)  # The divider has the space.
        body.addWidget(self.navigation)
        body.addWidget(self.divider)
        body.addWidget(self.pages, stretch=1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(body, stretch=1)
        layout.addWidget(self.error_label)
        layout.addWidget(buttons)

        self._general_form: ModelForm | None = None
        self._menus_page: MenusPage | None = None
        self._hotkeys_page: HotkeysPage | None = None
        self._text_editor: TextHotkeysEditor | None = None
        self._tool_forms: dict[str, ModelForm] = {}
        self._tool_items: dict[str, QListWidgetItem] = {}
        self._hotkey_links: dict[str, QLabel] = {}
        self.navigation.itemChanged.connect(lambda item: self._show_tool_hotkeys())
        menus.actions.on_changed(self._show_actions)

    def refresh(self) -> None:
        """Rebuild all pages from the current option values."""
        self.navigation.clear()
        while (page := self.pages.widget(0)) is not None:
            self.pages.removeWidget(page)
            page.deleteLater()
        self._general_form = None
        self._menus_page = None
        self._hotkeys_page = None
        self._text_editor = None
        self._tool_forms.clear()
        self._tool_items.clear()
        self._hotkey_links.clear()
        self.error_label.hide()

        general = self._add_page("General", self._general_page())
        general.setIcon(theme.icon(GENERAL_ICON))
        menus = self._add_page(MENUS_PAGE, self._menus_section_page())
        menus.setIcon(theme.icon(MENUS_ICON))
        hotkeys = self._add_page(HOTKEYS_PAGE, self._hotkeys_section_page())
        hotkeys.setIcon(theme.icon(HOTKEYS_ICON))
        self._add_separator()
        enabled = self._global_config.value_with_defaults
        for tool_id, section in self._tools.sections.items():
            name = self._tools.name(tool_id)
            item = self._add_page(name, self._tool_page(name, tool_id, section))
            item.setData(TOOL_PAGE_ROLE, True)
            if (icon := self._tools.icon(tool_id)) is not None:
                item.setIcon(theme.icon(icon))
            item.setCheckState(
                Qt.CheckState.Checked
                if enabled.is_tool_enabled(tool_id)
                else Qt.CheckState.Unchecked
            )
            if not self._global_config.is_valid:
                # Enabled tools are saved with poetk's own options.
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            item.setToolTip(
                ENABLE_HINT if self._global_config.is_valid else LOCKED_HINT
            )
            self._tool_items[tool_id] = item
        self._add_separator()
        about = self._add_page("About", self._about_page())
        about.setIcon(theme.icon(ABOUT_ICON))
        self._show_tool_hotkeys()
        self._size_navigation()
        self.navigation.setCurrentRow(0)

    @override
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        # Only now has the scroll bar the width that the overlay's style gives it.
        self._size_navigation()

    @property
    def page_list_width(self) -> int | None:
        """How wide the user made the page list, or `None` to fit its names."""
        return self._page_list_width

    @page_list_width.setter
    def page_list_width(self, width: int | None) -> None:
        self._page_list_width = width
        self._size_navigation()

    @property
    def page_titles(self) -> list[str]:
        """The titles of the pages the user can choose, in order."""
        return [item.text() for item in self._page_items()]

    def tool_item(self, tool_id: str) -> QListWidgetItem:
        """The entry of the tool ``tool_id`` in the page list."""
        return self._tool_items[tool_id]

    def show_page(self, title: str) -> QWidget:
        """Show the page called ``title`` and return it."""
        item = next(item for item in self._page_items() if item.text() == title)
        self.navigation.setCurrentItem(item)
        page = self.pages.widget(item.data(_PAGE_INDEX_ROLE))
        assert page is not None, "Every page entry in the list has a page."
        return page

    @property
    def hotkeys_page(self) -> HotkeysPage | None:
        """The page with all hotkeys, once the pages are built."""
        return self._hotkeys_page

    def show_hotkeys(self, key: str) -> None:
        """Show the Hotkeys page at the group ``key``, like a tool's id."""
        self.show_page(HOTKEYS_PAGE)
        assert self._hotkeys_page is not None  # Shown, so built.
        self._hotkeys_page.show_group(key)

    def apply(self) -> bool:
        """Validate and save all changes.

        Invalid saved options that the user hasn't resolved stay as they are.

        Returns:
            Whether all values were valid and saved. If not, nothing is saved
            and the errors are shown in the panel.
        """
        errors: list[str] = []
        tool_values: dict[str, BaseModel] = {}
        for tool_id, section in self._tools.sections.items():
            values = self._tool_values(tool_id)
            if values is None:
                continue
            value = _validate(section.model, values, self._tools.name(tool_id), errors)
            if value is not None:
                tool_values[tool_id] = value

        menus_value: MenusConfig | None = None
        if self._menus_page is not None:
            menus_value = _validate(
                MenusConfig, self._menus_page.values, MENUS_PAGE, errors
            )

        text_value: TextHotkeysConfig | None = None
        if self._text_editor is not None:
            text_value = _validate(
                TextHotkeysConfig, self._text_editor.values, HOTKEYS_PAGE, errors
            )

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
        if menus_value is not None and menus_value != self._menus.section.value:
            self._menus.section.update(menus_value)
        text_section = self._text_hotkeys.section
        if text_value is not None and text_value != text_section.value:
            text_section.update(text_value)
        if global_value is not None and global_value != self._global_config.value:
            self._global_config.update(global_value)
        # The other options may just have let go of the keys.
        for hotkeys in (self._menus, self._text_hotkeys):
            if hotkeys.hotkey_problems:
                hotkeys.set_hotkeys()
        self._show_hotkey_problems()
        return True

    def accept(self) -> None:
        """Save all changes and close, unless some values are invalid.

        If the hotkey of a menu or one of the user's turns out to be in use, the
        panel stays open once, on the page that says so.
        """
        menus_before = self._menus.hotkey_problems
        text_before = self._text_hotkeys.hotkey_problems
        if not self.apply():
            return
        menus = self._menus.hotkey_problems
        problems = self._text_hotkeys.hotkey_problems
        if self._menus_page is not None and menus and menus != menus_before:
            self.show_page(MENUS_PAGE)
            self._menus_page.select_menu(next(iter(menus)))
        elif self._text_editor is not None and problems and problems != text_before:
            self.show_hotkeys(TEXT_GROUP)
            self._text_editor.select(next(iter(problems)))
        else:
            self.closed.emit()

    def _tool_values(self, tool_id: str) -> dict[str, Any] | None:
        """The options of a tool as edited, on its page and the Hotkeys page.

        `None` if neither edits them, e.g. while they are invalid.
        """
        form = self._tool_forms.get(tool_id)
        hotkeys = self._hotkeys_page.values_of(tool_id) if self._hotkeys_page else {}
        if form is None and not hotkeys:
            return None
        return {**(form.values if form else {}), **hotkeys}

    def _add_page(self, title: str, page: QWidget) -> QListWidgetItem:
        item = QListWidgetItem(title)
        item.setData(_PAGE_INDEX_ROLE, self.pages.addWidget(page))
        self.navigation.addItem(item)
        return item

    def _grab_divider(self) -> None:
        self._width_when_grabbed = self.navigation.width()

    def _drag_divider(self, distance: int) -> None:
        # The page can't get smaller than its content.
        widest = self.width() - _DIVIDER_WIDTH - self.pages.minimumSizeHint().width()
        width = min(self._width_when_grabbed + distance, widest)
        self.page_list_width = max(width, _MIN_NAVIGATION_WIDTH)

    def _size_navigation(self) -> None:
        self.navigation.setFixedWidth(self._page_list_width or self._fitting_width())

    def _fitting_width(self) -> int:
        """How wide the page list has to be for its longest name.

        Each entry has room for an icon and a switch, and the list for its
        scroll bar, in case its pages don't fit in its height.
        """
        metrics = self.navigation.fontMetrics()
        name = max(
            (metrics.horizontalAdvance(item.text()) for item in self._page_items()),
            default=0,  # The pages aren't built yet.
        )
        entry = (
            ICON_SIZE.width()
            + _ICON_GAP
            + name
            + _SWITCH_GAP
            + _SWITCH_WIDTH
            + _ITEM_PADDING
        )
        scroll_bar = self.navigation.verticalScrollBar().sizeHint().width()
        frame = 2 * self.navigation.frameWidth()
        return max(_NAVIGATION_WIDTH, entry + scroll_bar + frame)

    def _add_separator(self) -> None:
        item = QListWidgetItem()
        item.setFlags(Qt.ItemFlag.NoItemFlags)  # The user can't select it.
        item.setData(SEPARATOR_ROLE, True)
        item.setSizeHint(QSize(0, _SEPARATOR_HEIGHT))
        self.navigation.addItem(item)

    def _page_items(self) -> list[QListWidgetItem]:
        items = (self.navigation.item(row) for row in range(self.navigation.count()))
        return [item for item in items if not item.data(SEPARATOR_ROLE)]

    def _show_page_of(self, item: QListWidgetItem | None) -> None:
        if item is not None:  # None while the list is rebuilt.
            self.pages.setCurrentIndex(item.data(_PAGE_INDEX_ROLE))

    def _global_values(self, form: ModelForm) -> dict[str, Any]:
        enabled_tools = dict(self._global_config.value.enabled_tools)
        for tool_id, item in self._tool_items.items():
            checked = item.checkState() is Qt.CheckState.Checked
            if checked != self._global_config.value.is_tool_enabled(tool_id):
                enabled_tools[tool_id] = checked
        hotkeys = (
            self._hotkeys_page.values_of(GLOBAL_SECTION) if self._hotkeys_page else {}
        )
        return {**form.values, **hotkeys, "enabled_tools": enabled_tools}

    def _preview_themes(self, form: ModelForm) -> None:
        tiles = form.editor("theme").widget
        assert isinstance(tiles, ThemeTiles)  # The theme's own editor
        tiles.chosen.connect(lambda name: self.theme_previewed.emit(theme.THEMES[name]))

    def _add_update_check(self, form: ModelForm) -> None:
        form.add_row_below("update_check_interval", UpdateCheck(self._updater))
        if self._updater is None:
            # Shown as saved, so they still apply to an installed poetk.
            for name in ("check_for_updates", "update_check_interval"):
                form.editor(name).widget.setEnabled(False)

    def _gray_out_start_with_windows(self, form: ModelForm) -> None:
        if not self._can_start_with_windows:
            # Shown as saved, so it still applies to an installed poetk.
            form.editor("start_with_windows").widget.setEnabled(False)
            form.add_row_below("start_with_windows", QLabel(CANT_START_WITH_WINDOWS))

    def _general_page(self) -> QWidget:
        page, layout = _page("General")
        if self._global_config.is_valid:
            self._general_form = ModelForm(
                GlobalConfig,
                self._global_config.value,
                exclude={"enabled_tools", *hotkey_options(GlobalConfig)},
                on_recording=self._on_recording,
                placeholders={"client_log_path": self._detected_client_log()},
            )
            layout.addWidget(self._general_form)
            self._preview_themes(self._general_form)
            self._add_update_check(self._general_form)
            self._gray_out_start_with_windows(self._general_form)
            layout.addWidget(self._hotkeys_link(GLOBAL_SECTION))
        else:
            layout.addWidget(self._resolution(self._global_config))

        # Takes effect right away: panel positions aren't an option to apply.
        reset = QPushButton("Reset panel positions")
        reset.setToolTip(
            "Move all panels back to where poetk places them, at their own size."
        )
        reset.clicked.connect(self.reset_positions_requested)
        layout.addWidget(reset, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()
        return page

    def _menus_section_page(self) -> QWidget:
        page, layout = _page(MENUS_PAGE)
        section = self._menus.section
        if section.is_valid:
            self._menus_page = MenusPage(
                section.value.menus,
                self._menus.actions.all,
                on_recording=self._on_recording,
            )
            layout.addWidget(self._menus_page, stretch=1)
        else:
            layout.addWidget(self._resolution(section))
            layout.addStretch()
        return page

    def _hotkeys_section_page(self) -> QWidget:
        page, layout = _page(HOTKEYS_PAGE)
        groups = [self._poetk_hotkeys()]
        for tool_id, section in self._tools.sections.items():
            if hotkey_options(section.model):
                groups.append(self._tool_hotkeys(tool_id, section))
        text_section = self._text_hotkeys.section
        text_hotkeys: QWidget
        if text_section.is_valid:
            self._text_editor = TextHotkeysEditor(
                text_section.value.hotkeys, on_recording=self._on_recording
            )
            text_hotkeys = self._text_editor
        else:
            text_hotkeys = self._resolution(text_section)
        self._hotkeys_page = HotkeysPage(groups, text_hotkeys, self._on_recording)
        self._show_hotkey_problems()
        layout.addWidget(self._hotkeys_page, stretch=1)
        return page

    def _poetk_hotkeys(self) -> HotkeyGroup:
        if self._global_config.is_valid:
            value = self._global_config.value
            return HotkeyGroup(GLOBAL_SECTION, "poetk", GENERAL_ICON, value)
        return HotkeyGroup(
            GLOBAL_SECTION, "poetk", GENERAL_ICON, None, problem=FIX_GENERAL_FIRST
        )

    def _tool_hotkeys(self, tool_id: str, section: ConfigSection[Any]) -> HotkeyGroup:
        name = self._tools.name(tool_id)
        icon = self._tools.icon(tool_id)
        if section.is_valid:
            return HotkeyGroup(tool_id, name, icon, section.value)
        problem = f"Fix the options of {name} on its page to set its hotkeys."
        return HotkeyGroup(tool_id, name, icon, None, problem=problem)

    def _hotkeys_link(self, key: str) -> QLabel:
        link = QLabel(HOTKEYS_LINK)
        link.linkActivated.connect(lambda href: self.show_hotkeys(key))
        return link

    def _show_tool_hotkeys(self) -> None:
        """Show the hotkeys of the tools whose switch is on, and only those.

        The switches take effect on OK or Apply, their hotkeys right away.
        """
        for tool_id, item in self._tool_items.items():
            on = item.checkState() is Qt.CheckState.Checked
            has_hotkeys = hotkey_options(self._tools.sections[tool_id].model)
            if self._hotkeys_page is not None and has_hotkeys:
                self._hotkeys_page.set_shown(tool_id, on)
            if (link := self._hotkey_links.get(tool_id)) is not None:
                link.setText(HOTKEYS_LINK if on else SWITCH_ON_FOR_HOTKEYS)

    def _show_actions(self) -> None:
        actions = self._menus.actions.all
        if self._menus_page is not None:
            self._menus_page.show_actions(actions)

    def _show_hotkey_problems(self) -> None:
        if self._menus_page is not None:
            self._menus_page.show_hotkey_problems(self._menus.hotkey_problems)
        if self._text_editor is not None:
            problems = self._text_hotkeys.hotkey_problems
            self._text_editor.show_hotkey_problems(problems)

    def _detected_client_log(self) -> str:
        """What an empty client log path stands for: the log poetk finds."""
        found = self._detect_client_log()
        return NO_CLIENT_LOG if found is None else str(found)

    def _tool_page(
        self, name: str, tool_id: str, section: ConfigSection[Any]
    ) -> QWidget:
        page, layout = _page(name)
        hotkeys = hotkey_options(section.model)
        if not section.model.model_fields:
            layout.addWidget(QLabel(NO_OPTIONS))
        elif section.is_valid:
            if len(hotkeys) < len(section.model.model_fields):
                form = ModelForm(
                    section.model,
                    section.value,
                    exclude=set(hotkeys),
                    on_recording=self._on_recording,
                    data_dir=self._tools.data_dir(tool_id),
                )
                self._tool_forms[tool_id] = form
                layout.addWidget(form)
            if hotkeys:
                self._hotkey_links[tool_id] = self._hotkeys_link(tool_id)
                layout.addWidget(self._hotkey_links[tool_id])
        else:
            layout.addWidget(self._resolution(section))
        layout.addStretch()
        return page

    def _about_page(self) -> QWidget:
        page, layout = _page("About")
        layout.addWidget(QLabel(f"poetk {version('poetk')}"))
        for text in (
            "Path of Exile Toolkit: an in-game overlay for Path of Exile 2, "
            "and a framework for the tools that run in it.",
            LICENSE_NOTICE,
            GGG_NOTICE,
        ):
            label = QLabel(text)
            label.setWordWrap(True)
            layout.addWidget(label)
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
        _style_error(summary)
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


def _icon_rect(rect: QRect) -> QRect:
    """Where the icon of a tool's entry in the page list is: at its start."""
    top = rect.top() + (rect.height() - ICON_SIZE.height()) // 2
    return QRect(rect.left(), top, ICON_SIZE.width(), ICON_SIZE.height())


def _switch_rect(rect: QRect) -> QRectF:
    """Where the switch of a tool's entry in the page list is: at its end."""
    return QRectF(
        rect.right() + 1 - _ITEM_PADDING - _SWITCH_WIDTH,
        rect.top() + (rect.height() - _SWITCH_HEIGHT) / 2,
        _SWITCH_WIDTH,
        _SWITCH_HEIGHT,
    )


def _paint_switch(painter: QPainter, rect: QRectF, on: bool) -> None:
    """Draw an on/off switch: a track, with its knob at the right when on."""
    colors = theme.current()
    track = QColor(colors.accent)
    if not on:
        track.setAlpha(_SWITCH_OFF_ALPHA)
    radius = rect.height() / 2
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(track)
    painter.drawRoundedRect(rect, radius, radius)
    knob_size = rect.height() - 2 * _KNOB_INSET
    knob_left = (
        rect.right() - _KNOB_INSET - knob_size if on else rect.left() + _KNOB_INSET
    )
    painter.setBrush(QColor(colors.background if on else colors.dim))
    painter.drawEllipse(
        QRectF(knob_left, rect.top() + _KNOB_INSET, knob_size, knob_size)
    )


def _is_checked(index: QModelIndex | QPersistentModelIndex) -> bool:
    """Whether a tool's entry in the page list is ticked."""
    state = index.data(Qt.ItemDataRole.CheckStateRole)
    return Qt.CheckState(state) is Qt.CheckState.Checked


def _style_error(label: QLabel) -> None:
    theme.style(label, lambda colors: f"color: {colors.error};")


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


def _divider_style(colors: theme.Theme) -> str:
    line = theme.translucent(colors.accent, _SEPARATOR_ALPHA)
    return f"""
QFrame {{ border: none; border-left: 1px solid {line}; }}
QFrame:hover {{ border-left-color: {colors.accent}; }}
"""
