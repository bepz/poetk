import json
from collections.abc import Set
from pathlib import Path
from typing import Any

import pytest
import velopack
from PySide6.QtCore import QEvent, QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QPalette, QScreen
from PySide6.QtWidgets import (
    QApplication,
    QKeySequenceEdit,
    QLabel,
    QProxyStyle,
    QPushButton,
    QSlider,
    QWidget,
)
from pytestqt.qtbot import QtBot

from poetk import Tool, theme
from poetk.app.application import Application
from poetk.app.game_focus import GameFocus
from poetk.app.global_config import GlobalConfig
from poetk.app.menus import runner
from poetk.app.menus.config import (
    ChatCommand,
    Menu,
    MenuItem,
    MenusConfig,
    TextHotkey,
    TextHotkeysConfig,
)
from poetk.app.model_form import ModelForm
from poetk.app.startup_notice import StartupNotice
from poetk.app.theme_tiles import ThemeTiles
from poetk.app.updates import INSTALL_BLOCKED, UpdateCheck
from poetk.config import Resolution
from poetk.hotkeys import parse_shortcut
from poetk.overlay import IconBarDirection, OverlayMode
from poetk.overlay._menu import _PanelMenu
from poetk.radial_menu import RadialItem
from poetk.theme import ThemeName
from tests.app.conftest import CounterTool, FakeHotkeyBackend, FakeReleases, FakeRunKey


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    return tmp_path / "config.json"


@pytest.fixture
def messages() -> list[str]:
    """The tray messages shown to the user."""
    return []


@pytest.fixture
def make_app(
    qtbot: QtBot,
    config_path: Path,
    client_log_path: Path,
    sample_tools: dict[str, type[Tool[Any]]],
    messages: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> Any:
    def make(log_candidates: list[Path] | None = None) -> Application:
        app = Application(
            config_path,
            sample_tools,
            log_candidates=[client_log_path]
            if log_candidates is None
            else log_candidates,
        )
        monkeypatch.setattr(
            app.tray, "showMessage", lambda _title, text: messages.append(text)
        )
        return app

    return make


@pytest.fixture
def app(make_app: Any) -> Application:
    app = make_app()
    app.start()
    return app


class TestStart:
    def test_shows_overlay_and_starts_tools(self, app: Application) -> None:
        assert app.overlay.window.isVisible()
        assert app.tools.running == {"counter"}
        assert app.poll_timer.isActive()

    def test_keeps_tool_data_next_to_the_config(
        self, config_path: Path, data_tool: type[Tool[Any]]
    ) -> None:
        app = Application(config_path, {"data": data_tool}, log_candidates=[])

        app.start()

        assert (config_path.parent / "tools" / "data" / "started").is_file()

    def test_follows_auto_detected_client_log(
        self, app: Application, client_log_path: Path, messages: list[str]
    ) -> None:
        assert app.client_log.path == client_log_path
        assert messages == []

    def test_follows_configured_client_log(
        self, make_app: Any, config_path: Path, tmp_path: Path
    ) -> None:
        configured = tmp_path / "custom" / "Client.txt"
        configured.parent.mkdir()
        configured.touch()
        config_path.write_text(
            json.dumps({"poetk": {"client_log_path": str(configured)}})
        )
        app = make_app()

        app.start()

        assert app.client_log.path == configured

    def test_tells_user_if_client_log_is_missing(
        self, make_app: Any, messages: list[str]
    ) -> None:
        app = make_app(log_candidates=[])

        app.start()

        assert app.client_log.path is None
        assert "client log was not found" in messages[0]
        assert app.overlay.window.isVisible()

    def test_applies_overlay_opacity(self, make_app: Any, config_path: Path) -> None:
        options = {"overlay_opacity": 0.5, "interactive_opacity": 0.8}
        config_path.write_text(json.dumps({"poetk": options}))
        app = make_app()

        app.start()

        assert app.overlay.passive_background_opacity == 0.5
        assert app.overlay.interactive_background_opacity == 0.8


@pytest.mark.usefixtures("built")
class TestStartWithWindows:
    def test_is_off_by_default(self, app: Application, run_key: FakeRunKey) -> None:
        assert run_key.command is None

    def test_applies_the_saved_choice_on_start(
        self, make_app: Any, config_path: Path, run_key: FakeRunKey
    ) -> None:
        config_path.write_text(json.dumps({"poetk": {"start_with_windows": True}}))
        app = make_app()

        app.start()

        assert app.autostart.enabled

    def test_applies_a_changed_choice_right_away(
        self, app: Application, run_key: FakeRunKey
    ) -> None:
        app.global_config.update(GlobalConfig(start_with_windows=True))
        assert app.autostart.enabled

        app.global_config.update(GlobalConfig(start_with_windows=False))

        assert run_key.command is None

    def test_can_be_changed_in_the_options(self, app: Application) -> None:
        assert start_with_windows_editor(app).isEnabled()


def test_start_with_windows_is_grayed_out_from_source(app: Application) -> None:
    assert not start_with_windows_editor(app).isEnabled()


def start_with_windows_editor(app: Application) -> QWidget:
    app.options.refresh()
    form = app.options.show_page("General").findChild(ModelForm)
    assert form is not None
    return form.editor("start_with_windows").widget


def startup_notices(app: Application) -> list[StartupNotice]:
    return [layer for layer in app.overlay.layers if isinstance(layer, StartupNotice)]


def notice_texts(app: Application) -> list[str]:
    (notice,) = startup_notices(app)
    return [label.text() for label in notice.findChildren(QLabel)]


def notice_keys(app: Application) -> list[str]:
    (notice,) = startup_notices(app)
    return [label.text() for label in notice.findChildren(QLabel, "key")]


class TestStartupNotice:
    def test_shows_when_the_game_has_focus(self, app: Application) -> None:
        assert notice_keys(app) == ["Ctrl", "Shift", "Space"]

    def test_waits_until_the_game_has_focus(self, make_app: Any) -> None:
        app = make_app()
        app.game_focus.changed.emit(False)
        app.start()
        assert startup_notices(app) == []

        app.game_focus.changed.emit(True)

        assert len(startup_notices(app)) == 1

    def test_shows_only_once(self, app: Application) -> None:
        app.game_focus.changed.emit(False)
        app.game_focus.changed.emit(True)

        assert len(startup_notices(app)) == 1

    def test_lists_the_problems(self, make_app: Any) -> None:
        app = make_app(log_candidates=[])

        app.start()

        assert any("client log was not found" in text for text in notice_texts(app))

    def test_shows_the_chosen_shortcut(self, make_app: Any, config_path: Path) -> None:
        config_path.write_text(json.dumps({"poetk": {"toggle_shortcut": "F2"}}))
        app = make_app()

        app.start()

        assert notice_keys(app) == ["F2"]

    def test_can_be_turned_off(self, make_app: Any, config_path: Path) -> None:
        config_path.write_text(json.dumps({"poetk": {"show_startup_notice": False}}))
        app = make_app()

        app.start()

        assert startup_notices(app) == []


class TestMenus:
    @pytest.fixture
    def clipboard(self, config_path: Path) -> None:
        """What the Clipboard, a tool of older versions, left behind."""
        options = {"tools": {"clipboard": {"menu_hotkey": "F2"}}}
        config_path.write_text(json.dumps(options))
        state = config_path.parent / "tools" / "clipboard" / "state.json"
        state.parent.mkdir(parents=True)
        state.write_text(json.dumps({"entries": [{"text": "/hideout", "send": True}]}))

    def test_hotkey_opens_a_saved_menu(
        self,
        make_app: Any,
        config_path: Path,
        hotkey_backends: list[FakeHotkeyBackend],
    ) -> None:
        config = MenusConfig(menus=[Menu(id="main", hotkey="F2")])
        config_path.write_text(json.dumps({"menus": config.model_dump(mode="json")}))
        app = make_app()
        app.start()

        hotkey_backends[0].press("F2")

        assert app.menus.radial_menu("main").is_open

    def test_clipboard_becomes_a_menu(
        self,
        clipboard: None,
        app: Application,
        hotkey_backends: list[FakeHotkeyBackend],
    ) -> None:
        [menu] = app.menus.section.value.menus
        assert menu.items == [MenuItem(action=ChatCommand(text="/hideout"))]

        hotkey_backends[0].press("F2")

        assert app.menus.radial_menu(menu.id).is_open

    def test_clipboard_is_imported_only_once(
        self, clipboard: None, app: Application, make_app: Any
    ) -> None:
        app.menus.section.update(MenusConfig())

        restarted = make_app()
        restarted.start()

        assert restarted.menus.section.value.menus == []

    def test_invalid_menus_are_reported(
        self, make_app: Any, config_path: Path, messages: list[str]
    ) -> None:
        config_path.write_text(json.dumps({"menus": {"menus": "none"}}))

        make_app().start()

        assert messages == [
            "The saved options of Menus are invalid. Open the options to fix them."
        ]


class TestTextHotkeys:
    def test_saved_hotkey_writes_into_the_chat(
        self,
        make_app: Any,
        config_path: Path,
        hotkey_backends: list[FakeHotkeyBackend],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        sent: list[str] = []
        monkeypatch.setattr(runner, "write_to_chat", sent.append)
        hotkey = TextHotkey(hotkey="F5", action=ChatCommand(text="/hideout"))
        config = TextHotkeysConfig(hotkeys=[hotkey])
        config_path.write_text(json.dumps({"hotkeys": config.model_dump(mode="json")}))
        app = make_app()
        app.start()

        hotkey_backends[0].press("F5")

        assert sent == ["/hideout"]

    def test_invalid_hotkeys_are_reported(
        self, make_app: Any, config_path: Path, messages: list[str]
    ) -> None:
        config_path.write_text(json.dumps({"hotkeys": {"hotkeys": "none"}}))

        make_app().start()

        assert messages == [
            "The saved options of Hotkeys are invalid. Open the options to fix them."
        ]


class TestInvalidOptionsOnStart:
    def test_invalid_tool_is_not_started(
        self, make_app: Any, config_path: Path, messages: list[str]
    ) -> None:
        config_path.write_text(json.dumps({"tools": {"counter": {"step": 99}}}))
        app = make_app()

        app.start()

        assert app.tools.running == set()
        assert app.overlay.window.isVisible()
        assert messages == [
            "The saved options of Counter are invalid. Open the options to fix them."
        ]

    def test_resolved_tool_is_started(self, make_app: Any, config_path: Path) -> None:
        config_path.write_text(json.dumps({"tools": {"counter": {"step": 99}}}))
        app = make_app()
        app.start()

        app.resolve(app.tools.sections["counter"], Resolution.KEEP_VALID)

        assert app.tools.running == {"counter"}

    def test_invalid_global_options_use_their_valid_values(
        self, make_app: Any, config_path: Path, messages: list[str]
    ) -> None:
        config_path.write_text(
            json.dumps(
                {"poetk": {"overlay_opacity": 5, "enabled_tools": {"counter": False}}}
            )
        )
        app = make_app()

        app.start()

        assert app.overlay.window.isVisible()
        assert app.overlay.passive_background_opacity == 0.8
        assert app.tools.running == set()
        assert "options of poetk are invalid" in messages[0]

    def test_resolved_global_options_apply(
        self, make_app: Any, config_path: Path
    ) -> None:
        config_path.write_text(json.dumps({"poetk": {"overlay_opacity": 5}}))
        app = make_app()
        app.start()

        app.resolve(app.global_config, Resolution.RESET_SECTION)

        assert app.global_config.value == GlobalConfig()
        assert app.tools.running == {"counter"}

    def test_problems_are_reported_together(
        self, make_app: Any, config_path: Path, messages: list[str]
    ) -> None:
        config_path.write_text(json.dumps({"tools": {"counter": {"step": 99}}}))
        app = make_app(log_candidates=[])

        app.start()

        assert len(messages) == 1
        assert "Counter" in messages[0]
        assert "client log was not found" in messages[0]


class TestPanelLayout:
    @pytest.fixture
    def layout_path(self, config_path: Path) -> Path:
        return config_path.with_name("layout.json")

    def test_moved_panel_is_saved(
        self, app: Application, layout_path: Path, qtbot: QtBot
    ) -> None:
        app.overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(app.overlay.window)
        frame = app.overlay.panels[0].frame
        title = frame.findChild(QLabel, "title")
        assert isinstance(title, QLabel)

        qtbot.mousePress(title, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        qtbot.mouseMove(title, QPoint(305, 205))
        qtbot.mouseRelease(title, Qt.MouseButton.LeftButton, pos=QPoint(305, 205))

        saved = json.loads(layout_path.read_text())
        assert saved["overlay"]["panel_positions"] == {
            "counter": [frame.x(), frame.y()]
        }

    def test_saved_position_is_restored(self, make_app: Any, layout_path: Path) -> None:
        layout_path.write_text(
            json.dumps({"overlay": {"panel_positions": {"counter": [300, 200]}}})
        )
        app = make_app()

        app.start()

        assert app.overlay.panels[0].frame.pos() == QPoint(300, 200)

    def test_resized_panel_is_saved(
        self, app: Application, layout_path: Path, qtbot: QtBot
    ) -> None:
        app.overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(app.overlay.window)
        panel = app.overlay.panels[0]
        QApplication.sendEvent(panel.frame, QEvent(QEvent.Type.Enter))
        menu = app.overlay.window.findChild(_PanelMenu)
        assert menu is not None
        grip = menu.resize_grip

        qtbot.mousePress(grip, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        qtbot.mouseMove(grip, QPoint(105, 85))
        qtbot.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=QPoint(105, 85))

        saved = json.loads(layout_path.read_text())
        size = panel.frame.size()
        assert saved["overlay"]["panel_sizes"] == {
            "counter": [size.width(), size.height()]
        }

    def test_saved_size_is_restored(self, make_app: Any, layout_path: Path) -> None:
        layout_path.write_text(
            json.dumps({"overlay": {"panel_sizes": {"counter": [400, 300]}}})
        )
        app = make_app()

        app.start()

        assert app.overlay.panels[0].frame.size() == QSize(400, 300)

    def test_hidden_panel_is_saved(self, app: Application, layout_path: Path) -> None:
        app.overlay.set_hidden_when_passive(app.overlay.panels[0], True)

        saved = json.loads(layout_path.read_text())
        assert saved["overlay"]["hidden_panels"] == ["counter"]

    def test_hidden_panel_is_restored(self, make_app: Any, layout_path: Path) -> None:
        layout_path.write_text(json.dumps({"overlay": {"hidden_panels": ["counter"]}}))
        app = make_app()

        app.start()

        assert not app.overlay.panels[0].frame.isVisible()

    def test_minimized_panel_is_saved(
        self, app: Application, layout_path: Path
    ) -> None:
        app.overlay.set_minimized(app.overlay.panels[0], True)

        saved = json.loads(layout_path.read_text())
        assert saved["overlay"]["minimized_panels"] == ["counter"]

    def test_minimized_panel_is_restored(
        self, make_app: Any, layout_path: Path
    ) -> None:
        layout_path.write_text(
            json.dumps({"overlay": {"minimized_panels": ["counter"]}})
        )
        app = make_app()

        app.start()

        assert app.overlay.is_minimized(app.overlay.panels[0])

    def test_turned_icon_bar_is_saved(
        self, app: Application, layout_path: Path, qtbot: QtBot
    ) -> None:
        app.overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(app.overlay.window)
        bar_menu = app.overlay.window.findChild(QWidget, "iconBarMenu")
        assert bar_menu is not None
        turn_button = bar_menu.findChild(QPushButton)
        assert turn_button is not None

        turn_button.click()

        saved = json.loads(layout_path.read_text())
        assert saved["overlay"]["icon_bar_direction"] == "down"
        assert saved["overlay"]["icon_bar_position"] is None

    def test_icon_bar_is_restored(self, make_app: Any, layout_path: Path) -> None:
        layout_path.write_text(
            json.dumps(
                {
                    "overlay": {
                        "icon_bar_position": [40, 300],
                        "icon_bar_direction": "up",
                    }
                }
            )
        )
        app = make_app()

        app.start()

        assert app.overlay.icon_bar_position == (40, 300)
        assert app.overlay.icon_bar_direction is IconBarDirection.UP

    def test_width_of_the_page_list_is_saved_and_restored(
        self, make_app: Any, layout_path: Path
    ) -> None:
        app = make_app()
        app.start()
        app.options.page_list_width = 250
        app.options.page_list_resized.emit()

        restarted = make_app()
        restarted.start()

        assert restarted.options.page_list_width == 250

    def test_page_list_is_as_wide_on_the_first_open_as_later(
        self, app: Application, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(CounterTool, "name", "A counter with a long name")
        app.overlay.mode = OverlayMode.INTERACTIVE

        app.open_options()
        first = app.options.navigation.width()
        app.open_options()

        assert app.options.navigation.width() == first

    def test_reset_from_the_options_clears_saved_positions(
        self, make_app: Any, layout_path: Path
    ) -> None:
        layout_path.write_text(
            json.dumps(
                {
                    "overlay": {
                        "panel_positions": {"counter": [300, 200]},
                        "options_page_list_width": 250,
                    }
                }
            )
        )
        app = make_app()
        app.start()

        app.options.reset_positions_requested.emit()

        saved = json.loads(layout_path.read_text())
        assert saved["overlay"]["panel_positions"] == {}
        assert saved["overlay"]["options_page_list_width"] is None
        assert app.overlay.panel_positions == {}
        assert app.options.page_list_width is None

    def test_invalid_layout_is_ignored(
        self, make_app: Any, layout_path: Path, messages: list[str]
    ) -> None:
        layout_path.write_text(
            json.dumps({"overlay": {"panel_positions": "everywhere"}})
        )
        app = make_app()

        app.start()

        assert app.overlay.panel_positions == {}
        assert messages == []

    def test_unreadable_layout_is_backed_up_and_ignored(
        self, make_app: Any, layout_path: Path
    ) -> None:
        layout_path.write_text("this is not JSON {")
        app = make_app()

        app.start()

        assert app.overlay.panel_positions == {}
        assert not layout_path.exists()
        assert len(list(layout_path.parent.glob("layout.json.*.bak"))) == 1


class TestWhileRunning:
    def test_closed_radial_menu_returns_to_the_game(
        self, make_app: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        returns: list[None] = []
        monkeypatch.setattr(
            GameFocus, "return_to_game", lambda self: returns.append(None)
        )
        app = make_app()
        app.start()
        menu = app.overlay.add_radial_menu([RadialItem("Town")], lambda item: None)

        menu.open()
        menu.close()
        app.overlay.remove_radial_menu(menu)

        assert returns == [None]

    def test_shortcut_toggles_overlay_mode(
        self, app: Application, hotkey_backends: list[FakeHotkeyBackend]
    ) -> None:
        hotkey_backends[0].press("Ctrl+Shift+Space")

        assert app.overlay.mode is OverlayMode.INTERACTIVE

    def test_changed_shortcut_replaces_the_old_one(
        self, app: Application, hotkey_backends: list[FakeHotkeyBackend]
    ) -> None:
        app.global_config.update(GlobalConfig(toggle_shortcut="Ctrl+F12"))

        hotkey_backends[0].press("Ctrl+Shift+Space")
        assert app.overlay.mode is OverlayMode.PASSIVE

        hotkey_backends[0].press("Ctrl+F12")
        assert app.overlay.mode is OverlayMode.INTERACTIVE

    def test_shortcut_in_use_is_logged(
        self,
        app: Application,
        caplog: pytest.LogCaptureFixture,
        hotkey_backends: list[FakeHotkeyBackend],
    ) -> None:
        hotkey_backends[0].register(999, parse_shortcut("Ctrl+F12"))  # Elsewhere.

        app.global_config.update(GlobalConfig(toggle_shortcut="Ctrl+F12"))

        assert "Could not set the hotkey to toggle interactive mode" in caplog.text

    def test_tools_can_add_hotkeys(
        self,
        make_app: Any,
        sample_tools: dict[str, type[Tool[Any]]],
        hotkey_tool: type[Tool[Any]],
        hotkey_backends: list[FakeHotkeyBackend],
    ) -> None:
        sample_tools["hotkey"] = hotkey_tool
        app = make_app()
        app.start()

        hotkey_backends[0].press("Ctrl+F1")

        assert "Pressed 1" in [panel.title for panel in app.overlay.panels]

    def test_options_icon_opens_options_on_the_overlay(
        self, app: Application, qtbot: QtBot
    ) -> None:
        app.overlay.mode = OverlayMode.INTERACTIVE
        icon = app.overlay.window.findChild(QPushButton, "optionsButton")
        assert icon is not None

        qtbot.mouseClick(icon, Qt.MouseButton.LeftButton)

        assert app.overlay.options_visible
        assert app.options.window() is app.overlay.window
        assert app.options.page_titles == [
            "General",
            "Menus",
            "Hotkeys",
            "Counter",
            "About",
        ]

    def test_recording_a_hotkey_pauses_the_hotkeys(
        self,
        app: Application,
        qtbot: QtBot,
        hotkey_backends: list[FakeHotkeyBackend],
    ) -> None:
        app.overlay.mode = OverlayMode.INTERACTIVE
        app.open_options()
        qtbot.waitExposed(app.overlay.window)
        field = app.options.findChild(QKeySequenceEdit)
        assert field is not None
        backend = hotkey_backends[0]

        field.setFocus()
        qtbot.waitUntil(lambda: backend.shortcuts == {})

        field.clearFocus()
        qtbot.waitUntil(lambda: backend.shortcuts != {})

    def test_resolving_in_the_options_starts_the_tool(
        self, make_app: Any, config_path: Path
    ) -> None:
        config_path.write_text(json.dumps({"tools": {"counter": {"step": 99}}}))
        app = make_app()
        app.start()
        app.overlay.mode = OverlayMode.INTERACTIVE
        app.open_options()
        page = app.options.show_page("Counter")
        keep = next(
            b for b in page.findChildren(QPushButton) if b.text() == "Keep valid values"
        )

        keep.click()

        assert app.tools.running == {"counter"}

    def test_closing_options_hides_them(self, app: Application) -> None:
        app.overlay.mode = OverlayMode.INTERACTIVE
        app.open_options()

        app.options.closed.emit()

        assert not app.overlay.options_visible

    def test_passive_mode_returns_to_the_game(
        self, app: Application, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        returned: list[bool] = []
        monkeypatch.setattr(
            app.game_focus, "return_to_game", lambda: returned.append(True)
        )
        app.overlay.mode = OverlayMode.INTERACTIVE
        assert returned == []

        app.overlay.mode = OverlayMode.PASSIVE

        assert returned == [True]

    def test_overlay_follows_game_focus(self, app: Application) -> None:
        app.game_focus.changed.emit(False)
        assert not app.overlay.window.isVisible()

        app.game_focus.changed.emit(True)
        assert app.overlay.window.isVisible()

    def test_overlay_moves_to_the_screen_of_the_game(
        self, app: Application, other_screen: QScreen, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(GameFocus, "screen", property(lambda self: other_screen))
        app.game_focus.changed.emit(False)
        assert app.overlay.screen is not other_screen

        app.game_focus.changed.emit(True)

        assert app.overlay.screen is other_screen

    def test_disabling_a_tool_stops_it(self, app: Application) -> None:
        app.global_config.update(GlobalConfig(enabled_tools={"counter": False}))

        assert app.tools.running == set()

    def test_changing_log_path_follows_new_file(
        self, app: Application, tmp_path: Path
    ) -> None:
        other = tmp_path / "Other.txt"

        app.global_config.update(GlobalConfig(client_log_path=other))

        assert app.client_log.path == other

    def test_quit_stops_tools_and_exits(
        self, app: Application, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        exits: list[None] = []
        monkeypatch.setattr(QApplication, "quit", lambda: exits.append(None))

        app.tray.quit_action.trigger()

        assert app.tools.running == set()
        assert exits == [None]


class PlainTool(Tool):
    """A tool without options."""

    name = "Plain"

    def start(self) -> None:
        self.context.panel.add_label("running")


def panel_menu(app: Application) -> _PanelMenu:
    menu = app.overlay.window.findChild(_PanelMenu)
    assert menu is not None
    return menu


def hover(frame: QWidget | None) -> None:
    assert frame is not None
    QApplication.sendEvent(frame, QEvent(QEvent.Type.Enter))


class TestPanelOptions:
    @pytest.fixture
    def interactive(self, app: Application, qtbot: QtBot) -> Application:
        app.overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(app.overlay.window)
        return app

    def test_opens_the_options_of_the_panels_tool(
        self, interactive: Application
    ) -> None:
        hover(interactive.overlay.panels[0].frame)

        panel_menu(interactive).options_button.click()

        assert interactive.overlay.options_visible
        assert interactive.options.navigation.currentItem().text() == "Counter"

    @pytest.mark.parametrize("sample_tools", [{"plain": PlainTool}])
    def test_tool_without_options_has_no_button(self, interactive: Application) -> None:
        hover(interactive.overlay.panels[0].frame)

        assert panel_menu(interactive).options_button.isHidden()

    def test_options_panel_has_no_button(self, interactive: Application) -> None:
        interactive.open_options()

        hover(interactive.options.parentWidget())

        assert panel_menu(interactive).options_button.isHidden()


class TestUpdates:
    @pytest.fixture
    def updating_app(
        self,
        qtbot: QtBot,
        config_path: Path,
        client_log_path: Path,
        releases: FakeReleases,
        sample_tools: dict[str, type[Tool[Any]]],
    ) -> Application:
        """An app installed from a release, so it offers releases."""
        return Application(
            config_path,
            sample_tools,
            log_candidates=[client_log_path],
            releases=releases,
        )

    def test_run_from_source_grays_out_checking(self, app: Application) -> None:
        app.tray.menu.aboutToShow.emit()

        assert app.updater is None
        assert app.tray.update_action.isVisible()
        assert not app.tray.update_action.isEnabled()
        app.options.refresh()
        check = app.options.show_page("General").findChild(UpdateCheck)
        assert isinstance(check, UpdateCheck)
        assert not check.button.isEnabled()

    def test_offers_to_check_in_the_tray_and_the_options(
        self, updating_app: Application
    ) -> None:
        updating_app.tray.menu.aboutToShow.emit()

        assert updating_app.tray.update_action.isEnabled()
        assert updating_app.tray.update_action.text() == "Check for updates"
        updating_app.options.refresh()
        check = updating_app.options.show_page("General").findChild(UpdateCheck)
        assert isinstance(check, UpdateCheck)
        assert check.button.isEnabled()

    def test_checks_as_often_as_the_user_wants(
        self, updating_app: Application, qtbot: QtBot
    ) -> None:
        assert updating_app.updater is not None
        with qtbot.waitSignal(updating_app.updater.found):
            updating_app.start()

        updating_app.global_config.update(GlobalConfig(update_check_interval=5))

        timer = updating_app.updater.findChild(QTimer)
        assert timer is not None
        assert timer.interval() == 5 * 60 * 1000

    def test_offers_a_new_release_on_the_overlay_when_started(
        self, updating_app: Application, qtbot: QtBot
    ) -> None:
        assert updating_app.updater is not None
        with qtbot.waitSignal(updating_app.updater.found):
            updating_app.start()

        assert updating_app.update_prompt.screen is not None
        assert updating_app.overlay.cover is updating_app.update_prompt.screen

    def test_stops_checking_when_the_user_turns_it_off(
        self, updating_app: Application, qtbot: QtBot
    ) -> None:
        assert updating_app.updater is not None
        with qtbot.waitSignal(updating_app.updater.found):
            updating_app.start()

        updating_app.global_config.update(GlobalConfig(check_for_updates=False))

        assert not updating_app.updater.checks_regularly

    def test_installs_the_downloaded_release_and_quits(
        self,
        updating_app: Application,
        qtbot: QtBot,
        releases: FakeReleases,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        exits: list[None] = []
        monkeypatch.setattr(QApplication, "quit", lambda: exits.append(None))
        assert updating_app.updater is not None
        with qtbot.waitSignal(updating_app.updater.found):
            updating_app.start()

        with qtbot.waitSignal(updating_app.updater.downloaded):
            assert updating_app.update_prompt.screen is not None
            updating_app.update_prompt.screen.update_button.click()

        assert releases.installed == "0.3.0"
        assert exits == [None]

    def test_stays_when_windows_blocks_the_installer(
        self,
        updating_app: Application,
        qtbot: QtBot,
        releases: FakeReleases,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        exits: list[None] = []
        monkeypatch.setattr(QApplication, "quit", lambda: exits.append(None))
        releases.install_error = RuntimeError(
            "Win32 error: An Application Control policy has blocked this file. "
            "(0x800711C7)"
        )
        assert updating_app.updater is not None
        with qtbot.waitSignal(updating_app.updater.found):
            updating_app.start()

        with qtbot.waitSignal(updating_app.updater.downloaded):
            assert updating_app.update_prompt.screen is not None
            updating_app.update_prompt.screen.update_button.click()

        assert exits == []
        assert updating_app.tools.running == {"counter"}
        assert updating_app.update_prompt.screen.error.text() == INSTALL_BLOCKED

    def test_stops_the_tools_before_the_installer_starts(
        self,
        updating_app: Application,
        qtbot: QtBot,
        releases: FakeReleases,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        # The installer doesn't always wait for poetk to exit, and stops what
        # still runs, so the tools save their state first.
        monkeypatch.setattr(QApplication, "quit", lambda: None)
        running_at_install: list[Set[str]] = []
        install = releases.wait_exit_then_apply_updates

        def record_running(update: velopack.UpdateInfo, silent: bool) -> None:
            running_at_install.append(updating_app.tools.running)
            install(update, silent=silent)

        monkeypatch.setattr(releases, "wait_exit_then_apply_updates", record_running)
        assert updating_app.updater is not None
        with qtbot.waitSignal(updating_app.updater.found):
            updating_app.start()
        assert updating_app.tools.running == {"counter"}

        with qtbot.waitSignal(updating_app.updater.downloaded):
            assert updating_app.update_prompt.screen is not None
            updating_app.update_prompt.screen.update_button.click()

        assert running_at_install == [set()]


class TestTheme:
    @pytest.fixture
    def theme_choice(self, app: Application) -> ThemeTiles:
        """The theme's tiles in the open options."""
        app.open_options()
        tiles = app.options.show_page("General").findChild(ThemeTiles)
        assert tiles is not None
        return tiles

    def choose_azure(self, theme_choice: ThemeTiles) -> None:
        theme_choice.tiles[ThemeName.AZURE].click()

    def test_shows_the_saved_theme(self, app: Application) -> None:
        app.global_config.update(GlobalConfig(theme=ThemeName.AZURE))

        assert theme.current() == theme.THEMES[ThemeName.AZURE]

    def test_a_chosen_theme_shows_right_away(
        self, app: Application, theme_choice: ThemeTiles
    ) -> None:
        self.choose_azure(theme_choice)

        assert theme.current() == theme.THEMES[ThemeName.AZURE]
        assert app.global_config.value_with_defaults.theme is ThemeName.GOLD

    def test_ok_saves_the_chosen_theme(
        self, app: Application, theme_choice: ThemeTiles
    ) -> None:
        self.choose_azure(theme_choice)

        app.options.accept()

        assert theme.current() == theme.THEMES[ThemeName.AZURE]
        assert app.global_config.value_with_defaults.theme is ThemeName.AZURE

    def test_cancel_goes_back_to_the_saved_theme(
        self, app: Application, theme_choice: ThemeTiles
    ) -> None:
        self.choose_azure(theme_choice)

        app.options.closed.emit()

        assert theme.current() == theme.DEFAULT_THEME

    def test_controls_look_the_same_on_every_windows(self, app: Application) -> None:
        # Qt's Windows styles take the colors of Windows' light or dark mode.
        style = QApplication.style()

        assert isinstance(style, QProxyStyle)
        assert style.baseStyle().name() == "fusion"

    def test_controls_take_the_colors_of_the_theme(
        self, app: Application, theme_choice: ThemeTiles
    ) -> None:
        self.choose_azure(theme_choice)

        palette = QApplication.palette()
        azure = theme.THEMES[ThemeName.AZURE]
        assert palette.color(QPalette.ColorRole.Text).name() == azure.text
        assert palette.color(QPalette.ColorRole.Highlight).name() == azure.accent

    def test_controls_use_the_accent_of_the_theme(
        self, app: Application, theme_choice: ThemeTiles
    ) -> None:
        self.choose_azure(theme_choice)

        accent = QApplication.palette().color(QPalette.ColorRole.Accent)
        assert accent.name() == theme.THEMES[ThemeName.AZURE].accent

    @pytest.mark.parametrize("name", [ThemeName.AZURE, ThemeName.JADE])
    def test_sliders_use_the_accent_of_the_chosen_theme(
        self, app: Application, theme_choice: ThemeTiles, name: ThemeName
    ) -> None:
        theme_choice.tiles[name].click()

        slider = app.options.show_page("General").findChild(QSlider)
        assert slider is not None
        accent = slider.palette().color(QPalette.ColorRole.Accent)
        assert accent.name() == theme.THEMES[name].accent

    def test_reopened_options_show_the_saved_theme(
        self, app: Application, theme_choice: ThemeTiles
    ) -> None:
        self.choose_azure(theme_choice)

        app.open_options()

        assert theme.current() == theme.DEFAULT_THEME
