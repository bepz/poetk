import tomllib
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QLabel
from pytestqt.qtbot import QtBot

from poetk import Tool
from poetk.app.application import Application
from poetk.config import ConfigSection, GlobalConfig, Resolution
from poetk.overlay import OverlayMode


class FakeUser:
    """Answers the invalid-options dialog and records tray messages."""

    def __init__(self, resolution: Resolution = Resolution.LEAVE) -> None:
        self.resolution = resolution
        self.asked: list[str] = []
        self.messages: list[str] = []

    def ask(self, title: str, section: ConfigSection[Any]) -> Resolution:
        self.asked.append(title)
        return self.resolution


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    return tmp_path / "config.toml"


@pytest.fixture
def user() -> FakeUser:
    return FakeUser()


@pytest.fixture
def make_app(
    qtbot: QtBot,
    config_path: Path,
    client_log_path: Path,
    sample_tools: dict[str, type[Tool[Any]]],
    user: FakeUser,
    monkeypatch: pytest.MonkeyPatch,
) -> Any:
    def make(log_candidates: list[Path] | None = None) -> Application:
        app = Application(
            config_path,
            sample_tools,
            log_candidates=[client_log_path]
            if log_candidates is None
            else log_candidates,
            ask=user.ask,
        )
        monkeypatch.setattr(
            app.tray, "showMessage", lambda _title, text: user.messages.append(text)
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

    def test_follows_auto_detected_client_log(
        self, app: Application, client_log_path: Path, user: FakeUser
    ) -> None:
        assert app.client_log.path == client_log_path
        assert user.messages == []

    def test_follows_configured_client_log(
        self, make_app: Any, config_path: Path, tmp_path: Path
    ) -> None:
        configured = tmp_path / "custom" / "Client.txt"
        configured.parent.mkdir()
        configured.touch()
        config_path.write_text(f"[poetk]\nclient_log_path = '{configured}'\n")
        app = make_app()

        app.start()

        assert app.client_log.path == configured

    def test_tells_user_if_client_log_is_missing(
        self, make_app: Any, user: FakeUser
    ) -> None:
        app = make_app(log_candidates=[])

        app.start()

        assert app.client_log.path is None
        assert "client log was not found" in user.messages[0]
        assert app.overlay.window.isVisible()

    def test_applies_overlay_opacity(self, make_app: Any, config_path: Path) -> None:
        config_path.write_text("[poetk]\noverlay_opacity = 0.5\n")
        app = make_app()

        app.start()

        assert app.overlay.window.windowOpacity() == pytest.approx(0.5, abs=0.01)


class TestInvalidOptionsOnStart:
    def test_invalid_tool_is_not_started_if_left(
        self, make_app: Any, config_path: Path, user: FakeUser
    ) -> None:
        config_path.write_text("[tools.counter]\nstep = 99\n")
        app = make_app()

        app.start()

        assert user.asked == ["Counter"]
        assert app.tools.running == set()
        assert app.overlay.window.isVisible()

    def test_resolved_tool_is_started(
        self, make_app: Any, config_path: Path, user: FakeUser
    ) -> None:
        config_path.write_text("[tools.counter]\nstep = 99\n")
        user.resolution = Resolution.KEEP_VALID
        app = make_app()

        app.start()

        assert app.tools.running == {"counter"}

    def test_invalid_global_options_disable_the_overlay(
        self, make_app: Any, config_path: Path, user: FakeUser
    ) -> None:
        config_path.write_text("[poetk]\noverlay_opacity = 5\n")
        app = make_app()

        app.start()

        assert user.asked == ["poetk"]
        assert not app.overlay.window.isVisible()
        assert app.tools.running == set()
        assert "overlay is disabled" in user.messages[0]

    def test_resolved_global_options_enable_the_overlay(
        self, make_app: Any, config_path: Path, user: FakeUser
    ) -> None:
        config_path.write_text("[poetk]\noverlay_opacity = 5\n")
        user.resolution = Resolution.RESET_SECTION
        app = make_app()

        app.start()

        assert app.overlay.window.isVisible()
        assert app.tools.running == {"counter"}


class TestPanelLayout:
    @pytest.fixture
    def layout_path(self, config_path: Path) -> Path:
        return config_path.with_name("layout.toml")

    def test_moved_panel_is_saved(
        self, app: Application, layout_path: Path, qtbot: QtBot
    ) -> None:
        app.overlay.set_mode(OverlayMode.INTERACTIVE)
        qtbot.waitExposed(app.overlay.window)
        frame = app.overlay.panels[0].frame
        title = frame.findChild(QLabel, "title")
        assert isinstance(title, QLabel)

        qtbot.mousePress(title, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        qtbot.mouseMove(title, QPoint(305, 205))
        qtbot.mouseRelease(title, Qt.MouseButton.LeftButton, pos=QPoint(305, 205))

        saved = tomllib.loads(layout_path.read_text())
        assert saved["overlay"]["panel_positions"] == {
            "counter": [frame.x(), frame.y()]
        }

    def test_saved_position_is_restored(self, make_app: Any, layout_path: Path) -> None:
        layout_path.write_text("[overlay.panel_positions]\ncounter = [300, 200]\n")
        app = make_app()

        app.start()

        assert app.overlay.panels[0].frame.pos() == QPoint(300, 200)

    def test_hidden_panel_is_saved(self, app: Application, layout_path: Path) -> None:
        app.overlay.set_hidden_when_passive(app.overlay.panels[0], True)

        saved = tomllib.loads(layout_path.read_text())
        assert saved["overlay"]["hidden_panels"] == ["counter"]

    def test_hidden_panel_is_restored(self, make_app: Any, layout_path: Path) -> None:
        layout_path.write_text("[overlay]\nhidden_panels = ['counter']\n")
        app = make_app()

        app.start()

        assert not app.overlay.panels[0].frame.isVisible()

    def test_reset_from_the_options_clears_saved_positions(
        self, make_app: Any, layout_path: Path
    ) -> None:
        layout_path.write_text("[overlay.panel_positions]\ncounter = [300, 200]\n")
        app = make_app()
        app.start()

        app.options.reset_positions_requested.emit()

        saved = tomllib.loads(layout_path.read_text())
        assert saved["overlay"]["panel_positions"] == {}
        assert app.overlay.panel_positions == {}

    def test_invalid_layout_is_ignored(
        self, make_app: Any, layout_path: Path, user: FakeUser
    ) -> None:
        layout_path.write_text("[overlay]\npanel_positions = 'everywhere'\n")
        app = make_app()

        app.start()

        assert app.overlay.panel_positions == {}
        assert user.asked == []

    def test_unreadable_layout_is_backed_up_and_ignored(
        self, make_app: Any, layout_path: Path
    ) -> None:
        layout_path.write_text("this is not TOML [")
        app = make_app()

        app.start()

        assert app.overlay.panel_positions == {}
        assert not layout_path.exists()
        assert len(list(layout_path.parent.glob("layout.toml.*.bak"))) == 1


class TestWhileRunning:
    def test_shortcut_toggles_overlay_mode(self, app: Application) -> None:
        app.hotkey.activated.emit()

        assert app.overlay.mode is OverlayMode.INTERACTIVE

    def test_options_icon_opens_options_on_the_overlay(self, app: Application) -> None:
        app.overlay.set_mode(OverlayMode.INTERACTIVE)

        app.open_options()

        assert app.overlay.options_visible
        assert app.options.window() is app.overlay.window
        assert app.options.tabs.count() == 2

    def test_closing_options_hides_them(self, app: Application) -> None:
        app.overlay.set_mode(OverlayMode.INTERACTIVE)
        app.open_options()

        app.options.closed.emit()

        assert not app.overlay.options_visible

    def test_overlay_follows_game_focus(self, app: Application) -> None:
        app.game_focus.changed.emit(False)
        assert not app.overlay.window.isVisible()

        app.game_focus.changed.emit(True)
        assert app.overlay.window.isVisible()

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
