"""The poetk application: overlay, options panel, tray icon, and tools."""

import json
import logging
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from poetk import theme
from poetk.app.autostart import Autostart
from poetk.app.game_focus import GameFocus
from poetk.app.global_config import GLOBAL_SECTION, GlobalConfig
from poetk.app.hotkey import GlobalHotkeys
from poetk.app.menus.clipboard_import import import_clipboard
from poetk.app.menus.config import (
    HOTKEYS_SECTION,
    MENUS_SECTION,
    MenusConfig,
    TextHotkeysConfig,
)
from poetk.app.menus.runner import Menus
from poetk.app.menus.text_hotkeys import TextHotkeys
from poetk.app.options_panel import HOTKEYS_PAGE, MENUS_PAGE, OptionsPanel
from poetk.app.startup_notice import StartupNotice
from poetk.app.tool_manager import ToolManager
from poetk.app.tray import TrayIcon
from poetk.app.updates import (
    UPDATES_FILE_NAME,
    Releases,
    UpdateMenuEntry,
    UpdatePrompt,
    Updater,
    UpdateState,
)
from poetk.client_log import CLIENT_LOG_CANDIDATES, ClientLog, find_client_log
from poetk.config import (
    ConfigSection,
    ConfigStore,
    Resolution,
)
from poetk.hotkeys import HotkeyError
from poetk.overlay import (
    IconBarDirection,
    Overlay,
    OverlayMode,
    OverlayPanel,
    Position,
    Size,
)
from poetk.state import StateFile
from poetk.tool import Tool

POLL_INTERVAL_MS = 250

LAYOUT_FILE_NAME = "layout.json"
"""Stored next to the configuration file."""

TOOL_DATA_DIR_NAME = "tools"
"""Holds a data folder per tool, next to the configuration file."""

logger = logging.getLogger(__name__)


class OverlayLayout(BaseModel):
    """Where the user moved the overlay's panels to.

    This is state rather than options, so it has its own file and doesn't
    appear in the options panel.
    """

    panel_positions: dict[str, Position] = Field(default_factory=dict)
    panel_sizes: dict[str, Size] = Field(
        default_factory=dict, description="Panels the user resized, by panel id."
    )
    hidden_panels: list[str] = Field(
        default_factory=list, description="Panels hidden in passive mode."
    )
    minimized_panels: list[str] = Field(
        default_factory=list, description="Panels the user minimized."
    )
    icon_bar_position: Position | None = Field(
        default=None, description="Where the user moved the options icon to."
    )
    icon_bar_direction: IconBarDirection = IconBarDirection.LEFT
    options_page_list_width: int | None = Field(
        default=None,
        description="How wide the user made the list of pages in the options. "
        "Without it, the list fits its names.",
    )


class Application:
    """Connects the overlay, options panel, tray icon, client log, and tools."""

    def __init__(
        self,
        config_path: Path,
        tools: Mapping[str, type[Tool[Any]]],
        *,
        log_candidates: Iterable[Path] = CLIENT_LOG_CANDIDATES,
        releases: Releases | None = None,
    ) -> None:
        """Create all components. Call `start` to load options and show them.

        Args:
            config_path: The options file. poetk's other files go next to it.
            tools: The tools to run, by id.
            log_candidates: Where to look for the game's client log.
            releases: poetk's releases to update from, if this poetk was
                installed from one, see `find_releases`.
        """
        self._log_candidates = list(log_candidates)

        self.store = ConfigStore(config_path)
        self.global_config = self.store.register(GLOBAL_SECTION, GlobalConfig)
        self.layout_store = ConfigStore(config_path.with_name(LAYOUT_FILE_NAME))
        self.layout = self.layout_store.register("overlay", OverlayLayout)
        self.client_log = ClientLog()
        self.overlay = Overlay()
        self.autostart = Autostart()
        self.hotkeys = GlobalHotkeys()
        self._remove_toggle_hotkey: Callable[[], None] = lambda: None
        self._tools_dir = config_path.with_name(TOOL_DATA_DIR_NAME)
        self.tools = ToolManager(
            self.store,
            self.client_log,
            self.overlay,
            tools,
            self._tools_dir,
            self.hotkeys,
        )
        self.menus = Menus(
            self.store.register(MENUS_SECTION, MenusConfig),
            self.overlay,
            self.hotkeys,
            self.tools.actions,
        )
        self.text_hotkeys = TextHotkeys(
            self.store.register(HOTKEYS_SECTION, TextHotkeysConfig),
            self.hotkeys,
            self.menus,
        )
        self.tray = TrayIcon(on_quit=self.quit)
        self.updater: Updater | None = None
        if releases is not None:
            updates_file = config_path.with_name(UPDATES_FILE_NAME)
            updater = Updater(releases, StateFile(updates_file, UpdateState))
            self.update_prompt = UpdatePrompt(
                self.overlay, updater, lambda: self._install_update(updater)
            )
            self.update_entry = UpdateMenuEntry(
                self.tray.update_action, updater, self.update_prompt, self.tray.notify
            )
            self.tray.menu.aboutToShow.connect(self.update_entry.refresh)
            self.updater = updater
        self.options = OptionsPanel(
            self.global_config,
            self.tools,
            self.menus,
            self.text_hotkeys,
            self.resolve,
            on_recording=self._pause_hotkeys,
            detect_client_log=lambda: find_client_log(self._log_candidates),
            updater=self.updater,
            can_start_with_windows=self.autostart.available,
        )
        self.game_focus = GameFocus()
        self.poll_timer = QTimer()
        self.poll_timer.setInterval(POLL_INTERVAL_MS)

        self.poll_timer.timeout.connect(self.client_log.poll)
        self._game_focus_changed(self.game_focus.focused)
        self.game_focus.changed.connect(self._game_focus_changed)
        self.overlay.on_mode_changed(self._return_to_game_when_passive)
        # A radial menu takes the foreground while it shows.
        self.overlay.on_menu_closed(self.game_focus.return_to_game)
        self.overlay.on_options_requested(self.open_options)
        self.overlay.panel_options = self._panel_options
        self.options.closed.connect(self.overlay.hide_options)
        # A theme the user chose shows right away; Cancel goes back to the
        # saved one, OK or Apply saves it.
        self.options.theme_previewed.connect(theme._set_current)
        theme._use_in_qt()
        self.options.closed.connect(self._show_saved_theme)
        self.overlay.on_panels_moved(lambda positions: self._save_layout())
        self.overlay.on_panels_resized(lambda sizes: self._save_layout())
        self.overlay.on_panels_hidden(lambda hidden: self._save_layout())
        self.overlay.on_panels_minimized(lambda minimized: self._save_layout())
        self.overlay.on_icon_bar_moved(self._save_layout)
        self.options.page_list_resized.connect(self._save_layout)
        self.options.reset_positions_requested.connect(self._reset_layout)
        self.global_config.on_change(self._apply_global_config)

    def start(self) -> None:
        """Load the options, and start the overlay and tools.

        Tools with invalid options don't start until the user resolves them in
        the options. While poetk's own options are invalid, their valid values
        and the defaults for the invalid ones are used.
        """
        self.tray.show()
        self._restore_layout()
        invalid = self.store.load()
        self._import_clipboard()

        self._apply_global_config(self.global_config.value_with_defaults)
        self.menus.start()
        self.text_hotkeys.start()
        self.overlay.show()
        self.poll_timer.start()

        problems: list[str] = []
        if invalid:
            names = ", ".join(self._section_title(section) for section in invalid)
            problems.append(
                f"The saved options of {names} are invalid. "
                "Open the options to fix them."
            )
        if self.client_log.path is None or not self.client_log.path.exists():
            problems.append(
                "The game's client log was not found. "
                "Set the path to Client.txt in the options."
            )
        if problems:
            self.tray.showMessage("poetk", "\n".join(problems))
        if self.global_config.value_with_defaults.show_startup_notice:
            self._show_startup_notice_in_game(problems)

    def _import_clipboard(self) -> None:
        if self.menus.section.is_saved:
            return
        menu = import_clipboard(self.store.path, self._tools_dir)
        if menu is not None:
            self.menus.section.update(MenusConfig(menus=[menu]))

    def _show_startup_notice_in_game(self, problems: Sequence[str]) -> None:
        # The tray's notifications don't show over a game in fullscreen.
        def show() -> None:
            shortcut = self.global_config.value_with_defaults.toggle_shortcut
            StartupNotice(shortcut, problems).show_on(self.overlay)

        if self.overlay.game_focused:
            show()
            return

        def show_when_focused(focused: bool) -> None:
            # The game has no focus yet, so its first change gives it focus.
            remove_handler()
            show()

        remove_handler = self.overlay.on_game_focus_changed(show_when_focused)

    def resolve(self, section: ConfigSection[Any], resolution: Resolution) -> None:
        """Resolve the invalid ``section`` and start what it kept from running."""
        section.resolve(resolution)
        self.tools.sync(self.global_config.value_with_defaults)

    def _section_title(self, section: ConfigSection[Any]) -> str:
        if section is self.global_config:
            return "poetk"
        if section is self.menus.section:
            return MENUS_PAGE
        if section is self.text_hotkeys.section:
            return HOTKEYS_PAGE
        return self.tools.name(self.tools.tool_id_of(section))

    def open_options(self, page: str | None = None) -> None:
        """Show the options on the overlay with the current values.

        Args:
            page: The title of the page to show, e.g. a tool's name. Defaults
                to the first page.
        """
        self._show_saved_theme()
        self.options.refresh()
        if page is not None:
            self.options.show_page(page)
        self.overlay.show_options(self.options)

    def quit(self) -> None:
        """Stop all tools and exit poetk."""
        self.tools.close()
        QApplication.quit()

    def _show_saved_theme(self) -> None:
        theme._set_current(theme.THEMES[self.global_config.value_with_defaults.theme])

    def _install_update(self, updater: Updater) -> None:
        # The installer doesn't always manage to wait for poetk to exit, and
        # then stops it, so the tools save their state first.
        self.tools.stop_all()
        if updater.install():
            self.quit()
        else:  # The update screen says why.
            self.tools.sync(self.global_config.value_with_defaults)

    def _panel_options(self, panel: OverlayPanel) -> Callable[[], None] | None:
        tool_id = self.tools.tool_of_panel(panel)
        if tool_id is None or not self.tools.sections[tool_id].model.model_fields:
            return None
        return lambda: self.open_options(self.tools.name(tool_id))

    def _pause_hotkeys(self, paused: bool) -> None:
        self.hotkeys.paused = paused

    def _game_focus_changed(self, focused: bool) -> None:
        screen = self.game_focus.screen
        if focused and screen is not None:
            self.overlay.screen = screen  # The overlay covers the game.
        self.overlay.game_focused = focused

    def _return_to_game_when_passive(self, mode: OverlayMode) -> None:
        # A click on the overlay's background takes the foreground from the
        # game, so the next click would only bring the game back.
        if mode is OverlayMode.PASSIVE:
            self.game_focus.return_to_game()

    def _restore_layout(self) -> None:
        # A broken layout isn't worth asking the user about: the panels just
        # start at their default places.
        try:
            self.layout_store.load()
        except json.JSONDecodeError:
            logger.warning(
                "Ignoring unreadable %s, a backup is kept.", self.layout_store.path
            )
            self.layout_store.backup()
            self.layout_store.path.unlink()
            return
        if self.layout.is_valid:
            layout = self.layout.value
            self.overlay.restore_panel_positions(layout.panel_positions)
            self.overlay.restore_panel_sizes(layout.panel_sizes)
            self.overlay.restore_hidden_panels(layout.hidden_panels)
            self.overlay.restore_minimized_panels(layout.minimized_panels)
            self.overlay.icon_bar_direction = layout.icon_bar_direction
            self.overlay.icon_bar_position = layout.icon_bar_position
            self.options.page_list_width = layout.options_page_list_width

    def _reset_layout(self) -> None:
        self.options.page_list_width = None
        self.overlay.reset_panel_positions()
        self._save_layout()

    def _save_layout(self) -> None:
        self.layout.update(
            OverlayLayout(
                panel_positions=dict(self.overlay.panel_positions),
                panel_sizes=dict(self.overlay.panel_sizes),
                hidden_panels=sorted(self.overlay.hidden_panels),
                minimized_panels=sorted(self.overlay.minimized_panels),
                icon_bar_position=self.overlay.icon_bar_position,
                icon_bar_direction=self.overlay.icon_bar_direction,
                options_page_list_width=self.options.page_list_width,
            )
        )

    def _set_toggle_shortcut(self, shortcut: str) -> None:
        self._remove_toggle_hotkey()
        try:
            self._remove_toggle_hotkey = self.hotkeys.add(
                shortcut, self.overlay.toggle_mode
            )
        except HotkeyError as error:
            self._remove_toggle_hotkey = lambda: None
            logger.warning(
                "Could not set the hotkey to toggle interactive mode: %s", error
            )

    def _apply_global_config(self, config: GlobalConfig) -> None:
        theme._set_current(theme.THEMES[config.theme])
        self.overlay.passive_background_opacity = config.overlay_opacity
        self.overlay.interactive_background_opacity = config.interactive_opacity
        self.autostart.enabled = config.start_with_windows
        self._set_toggle_shortcut(config.toggle_shortcut)
        log_path = config.client_log_path or find_client_log(self._log_candidates)
        if log_path != self.client_log.path:
            self.client_log.follow(log_path)
        self.tools.sync(config)
        if self.updater is not None:
            self.updater.check_interval_minutes = config.update_check_interval
            self.updater.checks_regularly = config.check_for_updates
