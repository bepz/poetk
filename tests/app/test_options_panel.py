import json
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, Field
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage, QKeySequence
from PySide6.QtWidgets import (
    QDialogButtonBox,
    QFormLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QSpinBox,
    QWidget,
)
from pytestqt.qtbot import QtBot

from poetk import Tool, theme
from poetk.actions import Action
from poetk.app.autostart import CANT_START_WITH_WINDOWS
from poetk.app.global_config import GLOBAL_SECTION, GlobalConfig
from poetk.app.hotkey import GlobalHotkeys
from poetk.app.hotkeys_page import TEXT_HEADING, HotkeysPage
from poetk.app.menus.config import (
    HOTKEYS_SECTION,
    MENUS_SECTION,
    ChatCommand,
    Menu,
    MenuItem,
    MenusConfig,
    TextHotkey,
    TextHotkeysConfig,
)
from poetk.app.menus.item_fields import ActionPicker
from poetk.app.menus.page import MenusPage
from poetk.app.menus.runner import Menus
from poetk.app.menus.text_hotkeys import TextHotkeys
from poetk.app.menus.text_hotkeys_editor import TextHotkeysEditor
from poetk.app.model_form import ModelForm
from poetk.app.options_panel import (
    ENABLE_HINT,
    FIX_GENERAL_FIRST,
    GGG_NOTICE,
    HOTKEYS_LINK,
    HOTKEYS_PAGE,
    LICENSE_NOTICE,
    LOCKED_HINT,
    NO_CLIENT_LOG,
    NO_OPTIONS,
    SEPARATOR_ROLE,
    SWITCH_ON_FOR_HOTKEYS,
    TOOL_PAGE_ROLE,
    OptionsPanel,
)
from poetk.app.tool_manager import ToolManager
from poetk.app.updates import CANT_UPDATE, UpdateCheck, Updater, UpdateState
from poetk.client_log import ClientLog
from poetk.config import (
    ConfigSection,
    ConfigStore,
    Resolution,
)
from poetk.hotkeys import Hotkey
from poetk.overlay import Overlay
from poetk.state import StateFile
from tests.app.conftest import CounterTool, FakeReleases

type Resolved = list[tuple[ConfigSection[Any], Resolution]]


@pytest.fixture
def global_config(config_store: ConfigStore) -> ConfigSection[GlobalConfig]:
    return config_store.register(GLOBAL_SECTION, GlobalConfig)


@pytest.fixture
def tools(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    sample_tools: dict[str, type[Tool[Any]]],
    tool_data_root: Path,
) -> ToolManager:
    return ToolManager(config_store, client_log, overlay, sample_tools, tool_data_root)


@pytest.fixture
def hotkeys() -> GlobalHotkeys:
    return GlobalHotkeys()


@pytest.fixture
def menus(
    config_store: ConfigStore,
    overlay: Overlay,
    hotkeys: GlobalHotkeys,
    tools: ToolManager,
) -> Menus:
    section = config_store.register(MENUS_SECTION, MenusConfig)
    return Menus(section, overlay, hotkeys, tools.actions)


@pytest.fixture
def text_hotkeys(
    config_store: ConfigStore, hotkeys: GlobalHotkeys, menus: Menus
) -> TextHotkeys:
    section = config_store.register(HOTKEYS_SECTION, TextHotkeysConfig)
    return TextHotkeys(section, hotkeys, menus)


@pytest.fixture
def resolved() -> Resolved:
    return []


@pytest.fixture
def make_panel(
    qtbot: QtBot,
    global_config: ConfigSection[GlobalConfig],
    menus: Menus,
    text_hotkeys: TextHotkeys,
    resolved: Resolved,
) -> Any:
    def make(tools: ToolManager) -> OptionsPanel:
        def resolve(section: ConfigSection[Any], resolution: Resolution) -> None:
            resolved.append((section, resolution))
            section.resolve(resolution)

        panel = OptionsPanel(global_config, tools, menus, text_hotkeys, resolve)
        qtbot.addWidget(panel)
        panel.refresh()
        return panel

    return make


@pytest.fixture
def panel(make_panel: Any, tools: ToolManager) -> OptionsPanel:
    return make_panel(tools)


def find[W: QWidget](page: QWidget, widget_type: type[W]) -> W:
    widget = page.findChild(widget_type)
    assert isinstance(widget, widget_type)
    return widget


def current_page(panel: OptionsPanel) -> QWidget:
    page = panel.pages.currentWidget()
    assert page is not None
    return page


def button(page: QWidget, text: str) -> QPushButton:
    return next(b for b in page.findChildren(QPushButton) if b.text() == text)


def set_enabled(panel: OptionsPanel, tool_id: str, enabled: bool) -> None:
    """Switch the tool on or off in the page list."""
    panel.tool_item(tool_id).setCheckState(
        Qt.CheckState.Checked if enabled else Qt.CheckState.Unchecked
    )


def click_name(panel: OptionsPanel, item: QListWidgetItem, qtbot: QtBot) -> None:
    """Click the name of ``item`` in the page list."""
    rect = panel.navigation.visualItemRect(item)
    click_list(panel, qtbot, QPoint(rect.left() + 16, rect.center().y()))


def click_end(panel: OptionsPanel, item: QListWidgetItem, qtbot: QtBot) -> None:
    """Click the end of ``item`` in the page list, where a tool has its switch."""
    rect = panel.navigation.visualItemRect(item)
    click_list(panel, qtbot, QPoint(rect.right() - 20, rect.center().y()))


def click_switch(panel: OptionsPanel, tool_id: str, qtbot: QtBot) -> None:
    """Click the switch of the tool's entry in the page list."""
    click_end(panel, panel.tool_item(tool_id), qtbot)


def click_list(panel: OptionsPanel, qtbot: QtBot, position: QPoint) -> None:
    viewport = panel.navigation.viewport()
    qtbot.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=position)


def texts(page: QWidget) -> str:
    return "\n".join(label.text() for label in page.findChildren(QLabel))


def test_has_general_tool_and_about_pages(panel: OptionsPanel) -> None:
    assert panel.page_titles == ["General", "Menus", "Hotkeys", "Counter", "About"]


def test_only_tool_pages_are_marked_as_such(panel: OptionsPanel) -> None:
    navigation = panel.navigation
    marked = [
        navigation.item(row).text()
        for row in range(navigation.count())
        if navigation.item(row).data(TOOL_PAGE_ROLE)
    ]

    assert marked == ["Counter"]


def test_lines_set_the_tools_apart(panel: OptionsPanel) -> None:
    navigation = panel.navigation
    rows = [navigation.item(row) for row in range(navigation.count())]

    entries = ["---" if row.data(SEPARATOR_ROLE) else row.text() for row in rows]

    assert entries == ["General", "Menus", "Hotkeys", "---", "Counter", "---", "About"]
    separators = [row for row in rows if row.data(SEPARATOR_ROLE)]
    assert all(row.flags() == Qt.ItemFlag.NoItemFlags for row in separators)


@pytest.mark.parametrize("selected", ["General", "Counter"])
@pytest.mark.parametrize("enabled", [True, False])
def test_page_list_draws_tool_pages(
    panel: OptionsPanel, selected: str, enabled: bool
) -> None:
    panel.show_page(selected)
    set_enabled(panel, "counter", enabled)

    assert not panel.navigation.grab().isNull()


def test_choosing_a_page_shows_it(panel: OptionsPanel) -> None:
    page = panel.show_page("Counter")

    assert current_page(panel) is page
    assert "Counter" in texts(page)


def test_general_options_are_saved(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
) -> None:
    find(panel.show_page("General"), QSlider).setValue(50)

    assert panel.apply()

    assert global_config.value.overlay_opacity == 0.5


def test_tool_options_are_saved(panel: OptionsPanel, tools: ToolManager) -> None:
    find(panel.show_page("Counter"), QLineEdit).setText("Deaths")

    panel.apply()

    assert tools.sections["counter"].value.label == "Deaths"


def test_tools_are_ticked_when_enabled(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
) -> None:
    assert panel.tool_item("counter").checkState() is Qt.CheckState.Checked

    global_config.update(GlobalConfig(enabled_tools={"counter": False}))
    panel.refresh()

    assert panel.tool_item("counter").checkState() is Qt.CheckState.Unchecked
    assert panel.tool_item("counter").toolTip() == ENABLE_HINT


def test_disabling_a_tool_keeps_its_page_and_is_saved(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
) -> None:
    set_enabled(panel, "counter", False)

    assert "Counter" in panel.page_titles
    panel.apply()
    assert global_config.value.enabled_tools == {"counter": False}


def test_enabling_a_tool_is_saved(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
) -> None:
    global_config.update(GlobalConfig(enabled_tools={"counter": False}))
    panel.refresh()

    set_enabled(panel, "counter", True)
    panel.apply()

    assert global_config.value.enabled_tools == {"counter": True}


def test_clicking_the_switch_toggles_the_tool(
    panel: OptionsPanel, qtbot: QtBot
) -> None:
    panel.show()
    qtbot.waitExposed(panel)
    panel.show_page("General")

    click_switch(panel, "counter", qtbot)

    assert panel.tool_item("counter").checkState() is Qt.CheckState.Unchecked
    assert panel.navigation.currentItem().text() == "General"


def test_space_toggles_the_chosen_tool(panel: OptionsPanel, qtbot: QtBot) -> None:
    panel.show()
    qtbot.waitExposed(panel)
    panel.show_page("Counter")

    qtbot.keyClick(panel.navigation, Qt.Key.Key_Space)

    assert panel.tool_item("counter").checkState() is Qt.CheckState.Unchecked


def test_page_list_draws_a_hovered_tool(panel: OptionsPanel, qtbot: QtBot) -> None:
    panel.show()
    qtbot.waitExposed(panel)
    rect = panel.navigation.visualItemRect(panel.tool_item("counter"))

    qtbot.mouseMove(panel.navigation.viewport(), rect.center())

    assert not panel.navigation.grab().isNull()


@pytest.mark.parametrize("title", ["General", "About"])
def test_pages_without_a_switch_show_wherever_they_are_clicked(
    panel: OptionsPanel, qtbot: QtBot, title: str
) -> None:
    panel.show()
    qtbot.waitExposed(panel)
    panel.show_page("Counter")
    (item,) = panel.navigation.findItems(title, Qt.MatchFlag.MatchExactly)

    click_end(panel, item, qtbot)

    assert panel.navigation.currentItem().text() == title
    assert item.data(Qt.ItemDataRole.CheckStateRole) is None


def test_options_line_up_with_the_page_heading(
    panel: OptionsPanel, qtbot: QtBot
) -> None:
    panel.show()
    qtbot.waitExposed(panel)
    page = panel.show_page("Counter")
    heading = page.findChild(QLabel, "title")
    assert heading is not None
    layout = find(page, ModelForm).layout()
    assert isinstance(layout, QFormLayout)
    row = layout.itemAt(0, QFormLayout.ItemRole.LabelRole)
    assert row is not None
    label = row.widget()
    assert label is not None

    assert label.mapTo(page, QPoint(0, 0)).x() == heading.mapTo(page, QPoint(0, 0)).x()


UPDATE_OPTIONS = ["check_for_updates", "update_check_interval"]


def test_update_options_have_their_own_heading(panel: OptionsPanel) -> None:
    form = find(panel.show_page("General"), ModelForm)
    layout = form.layout()
    assert isinstance(layout, QFormLayout)
    labels = [
        label.text()
        for row in range(layout.rowCount())
        for role in (QFormLayout.ItemRole.LabelRole, QFormLayout.ItemRole.SpanningRole)
        if (item := layout.itemAt(row, role))
        and isinstance(label := item.widget(), QLabel)
    ]

    updates = labels.index("Updates")
    assert labels[updates + 1 : updates + 3] == [
        "Check for updates",
        "Check interval (minutes)",
    ]
    assert "Hotkeys" not in labels  # They are on their own page.


def test_general_page_can_check_for_updates(
    qtbot: QtBot,
    global_config: ConfigSection[GlobalConfig],
    tools: ToolManager,
    menus: Menus,
    text_hotkeys: TextHotkeys,
    releases: FakeReleases,
    tmp_path: Path,
) -> None:
    updater = Updater(releases, StateFile(tmp_path / "updates.json", UpdateState))
    panel = OptionsPanel(
        global_config,
        tools,
        menus,
        text_hotkeys,
        lambda section, resolution: None,
        updater=updater,
    )
    qtbot.addWidget(panel)
    panel.refresh()
    general = panel.show_page("General")

    assert find(general, UpdateCheck).button.isEnabled()
    form = find(general, ModelForm)
    assert all(form.editor(name).widget.isEnabled() for name in UPDATE_OPTIONS)


def test_update_options_are_grayed_out_if_poetk_cant_update_itself(
    make_panel: Any, tools: ToolManager, global_config: ConfigSection[GlobalConfig]
) -> None:
    global_config.update(
        GlobalConfig(check_for_updates=False, update_check_interval=30)
    )
    general = make_panel(tools).show_page("General")

    assert not find(general, UpdateCheck).button.isEnabled()
    assert CANT_UPDATE in texts(general)
    form = find(general, ModelForm)
    assert not any(form.editor(name).widget.isEnabled() for name in UPDATE_OPTIONS)
    assert form.values["check_for_updates"] is False
    assert form.values["update_check_interval"] == 30


def test_start_with_windows_can_be_changed_if_poetk_can_start_with_windows(
    qtbot: QtBot,
    global_config: ConfigSection[GlobalConfig],
    tools: ToolManager,
    menus: Menus,
    text_hotkeys: TextHotkeys,
) -> None:
    panel = OptionsPanel(
        global_config,
        tools,
        menus,
        text_hotkeys,
        lambda section, resolution: None,
        can_start_with_windows=True,
    )
    qtbot.addWidget(panel)
    panel.refresh()
    general = panel.show_page("General")

    assert find(general, ModelForm).editor("start_with_windows").widget.isEnabled()
    assert CANT_START_WITH_WINDOWS not in texts(general)


def test_start_with_windows_is_grayed_out_if_poetk_cant_start_with_windows(
    panel: OptionsPanel,
) -> None:
    general = panel.show_page("General")

    form = find(general, ModelForm)
    assert not form.editor("start_with_windows").widget.isEnabled()
    assert CANT_START_WITH_WINDOWS in texts(general)


def test_clicking_the_name_shows_the_page(panel: OptionsPanel, qtbot: QtBot) -> None:
    panel.show()
    qtbot.waitExposed(panel)
    panel.show_page("General")

    click_name(panel, panel.tool_item("counter"), qtbot)

    assert panel.tool_item("counter").checkState() is Qt.CheckState.Checked
    assert panel.navigation.currentItem().text() == "Counter"


def test_unchanged_options_are_not_saved_again(
    panel: OptionsPanel, config_store: ConfigStore
) -> None:
    panel.apply()

    assert not config_store.path.exists()


def test_invalid_values_are_shown_and_nothing_is_saved(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
) -> None:
    find(panel.show_page("General"), QSlider).setValue(50)
    find(panel.show_page("Counter"), QLineEdit).setText("Monsters slain")

    assert not panel.apply()

    assert "Counter > label: String should have at most 12 characters" in (
        panel.error_label.text()
    )
    assert global_config.value.overlay_opacity == 0.8


def test_about_shows_the_version(panel: OptionsPanel) -> None:
    assert f"poetk {version('poetk')}" in texts(panel.show_page("About"))


@pytest.mark.parametrize("notice", [LICENSE_NOTICE, GGG_NOTICE])
def test_about_shows_the_notices(panel: OptionsPanel, notice: str) -> None:
    assert notice in texts(panel.show_page("About"))


@pytest.fixture
def closes(panel: OptionsPanel) -> list[None]:
    closes: list[None] = []
    panel.closed.connect(lambda: closes.append(None))
    return closes


def click(
    panel: OptionsPanel, standard_button: QDialogButtonBox.StandardButton
) -> None:
    find(panel, QDialogButtonBox).button(standard_button).click()


def test_ok_saves_and_closes(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig], closes: list[None]
) -> None:
    find(panel.show_page("General"), QSlider).setValue(50)

    click(panel, QDialogButtonBox.StandardButton.Ok)

    assert closes == [None]
    assert global_config.value.overlay_opacity == 0.5


def test_ok_with_invalid_values_stays_open(
    panel: OptionsPanel, closes: list[None]
) -> None:
    find(panel.show_page("Counter"), QLineEdit).setText("Monsters slain")

    click(panel, QDialogButtonBox.StandardButton.Ok)

    assert closes == []


def test_empty_fields_show_what_they_stand_for(
    panel: OptionsPanel, tool_data_root: Path
) -> None:
    fields = panel.show_page("Counter").findChildren(QLineEdit)

    placeholders = {field.placeholderText() for field in fields}

    assert {"Kills", str(tool_data_root / "counter" / "logs")} <= placeholders


def general_placeholders(panel: OptionsPanel) -> set[str]:
    fields = panel.show_page("General").findChildren(QLineEdit)
    return {field.placeholderText() for field in fields}


def test_empty_client_log_path_says_none_was_found(panel: OptionsPanel) -> None:
    assert NO_CLIENT_LOG in general_placeholders(panel)


def test_empty_client_log_path_shows_the_detected_log(
    qtbot: QtBot,
    global_config: ConfigSection[GlobalConfig],
    tools: ToolManager,
    menus: Menus,
    text_hotkeys: TextHotkeys,
    tmp_path: Path,
) -> None:
    detected = tmp_path / "Client.txt"
    panel = OptionsPanel(
        global_config,
        tools,
        menus,
        text_hotkeys,
        lambda section, resolution: None,
        detect_client_log=lambda: detected,
    )
    qtbot.addWidget(panel)
    panel.refresh()

    assert str(detected) in general_placeholders(panel)


def test_cancel_closes_without_saving(
    panel: OptionsPanel, config_store: ConfigStore, closes: list[None]
) -> None:
    find(panel.show_page("General"), QSlider).setValue(50)

    click(panel, QDialogButtonBox.StandardButton.Cancel)

    assert closes == [None]
    assert not config_store.path.exists()


def test_reset_positions_button_requests_reset(
    panel: OptionsPanel, closes: list[None]
) -> None:
    requests: list[None] = []
    panel.reset_positions_requested.connect(lambda: requests.append(None))

    button(panel.show_page("General"), "Reset panel positions").click()

    assert requests == [None]
    assert closes == []


class ToolWithoutOptions(Tool):
    name = "Without options"
    icon = Path(theme.__file__).with_name("icons") / "gear.svg"

    def start(self) -> None:
        pass


def test_tool_without_options_says_so(
    make_panel: Any,
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    tool_data_root: Path,
) -> None:
    tools = ToolManager(
        config_store, client_log, overlay, {"plain": ToolWithoutOptions}, tool_data_root
    )
    panel = make_panel(tools)

    set_enabled(panel, "plain", False)

    assert panel.page_titles == [
        "General",
        "Menus",
        "Hotkeys",
        "Without options",
        "About",
    ]
    assert NO_OPTIONS in texts(panel.show_page("Without options"))
    assert panel.apply()


def test_tool_shows_its_icon(
    make_panel: Any,
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    tool_data_root: Path,
) -> None:
    tools = ToolManager(
        config_store, client_log, overlay, {"plain": ToolWithoutOptions}, tool_data_root
    )
    panel = make_panel(tools)

    set_enabled(panel, "plain", False)

    assert not panel.tool_item("plain").icon().isNull()
    assert not panel.navigation.grab().isNull()  # Draws the icon, faded.


class LongNamedTool(ToolWithoutOptions):
    name = "Runic Remnant Checker of Everything"


def test_page_list_fits_long_names(
    make_panel: Any,
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    tool_data_root: Path,
) -> None:
    tools = ToolManager(
        config_store, client_log, overlay, {"long": LongNamedTool}, tool_data_root
    )
    panel = make_panel(tools)
    navigation = panel.navigation

    name = navigation.fontMetrics().horizontalAdvance(LongNamedTool.name)

    assert navigation.width() > name
    assert (
        navigation.horizontalScrollBarPolicy() is Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )


def test_page_list_keeps_its_width_with_short_names(panel: OptionsPanel) -> None:
    assert panel.navigation.width() == 180


def drag_divider(qtbot: QtBot, panel: OptionsPanel, distance: int) -> None:
    start = QPoint(3, 50)
    end = start + QPoint(distance, 0)
    qtbot.mousePress(panel.divider, Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(panel.divider, end)
    qtbot.mouseRelease(panel.divider, Qt.MouseButton.LeftButton, pos=start)


def test_dragging_the_divider_resizes_the_page_list(
    qtbot: QtBot, panel: OptionsPanel
) -> None:
    panel.resize(1600, 700)
    panel.show()

    with qtbot.waitSignal(panel.page_list_resized):
        drag_divider(qtbot, panel, 40)
    assert panel.page_list_width == panel.navigation.width() == 220

    panel.refresh()
    assert panel.navigation.width() == 220

    panel.page_list_width = None
    assert panel.navigation.width() == 180


def test_dragging_the_divider_stops_at_the_smallest_sizes(
    qtbot: QtBot, panel: OptionsPanel
) -> None:
    panel.resize(1600, 700)
    panel.show()

    drag_divider(qtbot, panel, 5000)
    qtbot.waitUntil(
        lambda: panel.pages.width() == panel.pages.minimumSizeHint().width()
    )
    assert panel.width() == 1600

    drag_divider(qtbot, panel, -5000)
    assert panel.navigation.width() == 100


def test_only_the_left_mouse_button_drags_the_divider(
    qtbot: QtBot, panel: OptionsPanel
) -> None:
    with qtbot.assertNotEmitted(panel.page_list_resized):
        qtbot.mousePress(panel.divider, Qt.MouseButton.RightButton)
        qtbot.mouseMove(panel.divider, QPoint(50, 0))
        qtbot.mouseRelease(panel.divider, Qt.MouseButton.RightButton)

    assert panel.page_list_width is None


def test_names_that_dont_fit_end_with_an_ellipsis(panel: OptionsPanel) -> None:
    item = panel.tool_item("counter")
    panel.page_list_width = 120

    def drawn(name: str) -> QImage:
        item.setText(name)
        return panel.navigation.grab().toImage()

    name = "Counter of many things"
    shortened = [f"{name[:length]}…" for length in range(len(name))]
    assert drawn(name) in [drawn(short) for short in shortened]


@pytest.mark.parametrize("name", ["General", "Menus", "About"])
def test_poetks_own_pages_have_an_icon(panel: OptionsPanel, name: str) -> None:
    (item,) = panel.navigation.findItems(name, Qt.MatchFlag.MatchExactly)

    assert not item.icon().isNull()


def test_tool_without_an_icon_has_none(panel: OptionsPanel) -> None:
    assert panel.tool_item("counter").icon().isNull()


def test_apply_before_refresh_saves_nothing(
    qtbot: QtBot,
    global_config: ConfigSection[GlobalConfig],
    tools: ToolManager,
    menus: Menus,
    text_hotkeys: TextHotkeys,
    config_store: ConfigStore,
) -> None:
    panel = OptionsPanel(
        global_config, tools, menus, text_hotkeys, lambda section, resolution: None
    )
    qtbot.addWidget(panel)

    assert panel.apply()
    assert not config_store.path.exists()


class TestInvalidToolOptions:
    @pytest.fixture
    def panel(
        self, make_panel: Any, tools: ToolManager, config_store: ConfigStore
    ) -> OptionsPanel:
        config_store.path.write_text(
            json.dumps({"tools": {"counter": {"label": "Deaths", "step": 99}}})
        )
        config_store.load()
        return make_panel(tools)

    def test_page_shows_the_problems_instead_of_the_form(
        self, panel: OptionsPanel
    ) -> None:
        page = panel.show_page("Counter")

        assert page.findChild(QLineEdit) is None
        assert "step: Input should be less than or equal to 10" in texts(page)

    @pytest.mark.parametrize(
        ("choice", "resolution", "label"),
        [
            ("Keep valid values", Resolution.KEEP_VALID, "Deaths"),
            ("Reset to defaults", Resolution.RESET_SECTION, "Kills"),
        ],
    )
    def test_resolving_shows_the_form(
        self,
        panel: OptionsPanel,
        tools: ToolManager,
        resolved: Resolved,
        choice: str,
        resolution: Resolution,
        label: str,
    ) -> None:
        button(panel.show_page("Counter"), choice).click()

        assert resolved == [(tools.sections["counter"], resolution)]
        page = current_page(panel)
        assert "Counter" in texts(page)
        assert find(page, QLineEdit).text() == label

    def test_other_options_can_still_be_saved(
        self, panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
    ) -> None:
        find(panel.show_page("General"), QSlider).setValue(50)

        assert panel.apply()

        assert global_config.value.overlay_opacity == 0.5


class TestInvalidGlobalOptions:
    @pytest.fixture
    def panel(
        self,
        make_panel: Any,
        tools: ToolManager,
        config_store: ConfigStore,
        global_config: ConfigSection[GlobalConfig],
    ) -> OptionsPanel:
        config_store.path.write_text(json.dumps({"poetk": {"overlay_opacity": 5}}))
        config_store.load()
        return make_panel(tools)

    def test_general_page_shows_the_problems(self, panel: OptionsPanel) -> None:
        page = panel.show_page("General")

        assert page.findChild(QSlider) is None
        assert "overlay_opacity" in texts(page)

    def test_tools_cannot_be_switched_until_resolved(
        self, panel: OptionsPanel, qtbot: QtBot
    ) -> None:
        item = panel.tool_item("counter")
        panel.show()
        qtbot.waitExposed(panel)

        click_switch(panel, "counter", qtbot)

        assert not item.flags() & Qt.ItemFlag.ItemIsUserCheckable
        assert item.checkState() is Qt.CheckState.Checked
        assert item.toolTip() == LOCKED_HINT

    def test_tool_options_can_still_be_saved(
        self,
        panel: OptionsPanel,
        tools: ToolManager,
        global_config: ConfigSection[GlobalConfig],
    ) -> None:
        find(panel.show_page("Counter"), QLineEdit).setText("Deaths")

        assert panel.apply()

        assert tools.sections["counter"].value.label == "Deaths"
        assert not global_config.is_valid

    def test_resolving_shows_the_form(
        self, panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
    ) -> None:
        button(panel.show_page("General"), "Reset to defaults").click()

        assert global_config.value == GlobalConfig()
        assert find(current_page(panel), QSlider).value() == 80
        assert panel.tool_item("counter").flags() & Qt.ItemFlag.ItemIsUserCheckable


def test_opacities_are_sliders_in_percent(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
) -> None:
    page = panel.show_page("General")
    passive, interactive = page.findChildren(QSlider)

    interactive.setValue(75)

    assert "75%" in texts(page)
    assert (passive.minimum(), passive.maximum()) == (0, 100)
    assert panel.apply()
    assert global_config.value.interactive_opacity == 0.75


class TestMenus:
    MAIN = Menu(id="main", name="Main", items=[MenuItem(action=ChatCommand(text="hi"))])

    @pytest.fixture
    def panel(
        self,
        make_panel: Any,
        tools: ToolManager,
        menus: Menus,
        text_hotkeys: TextHotkeys,
    ) -> OptionsPanel:
        """A panel that shows the page of the menus, with one menu."""
        menus.section.update(MenusConfig(menus=[self.MAIN]))
        panel: OptionsPanel = make_panel(tools)
        panel.show_page("Menus")
        return panel

    @staticmethod
    def set_hotkey(panel: OptionsPanel, hotkey: str) -> None:
        edit = find(current_page(panel), QKeySequenceEdit)
        edit.setKeySequence(QKeySequence(hotkey))

    def test_changes_are_saved(self, panel: OptionsPanel, menus: Menus) -> None:
        page = find(current_page(panel), MenusPage)
        page.new.click()
        self.set_hotkey(panel, "F2")
        assert menus.section.value.menus == [self.MAIN]

        assert panel.apply()

        main, new = menus.section.value.menus
        assert main == self.MAIN.model_copy(update={"hotkey": "F2"})
        assert new.items == []

    def test_offers_the_hotkeys_of_tools_that_start(
        self, panel: OptionsPanel, tools: ToolManager
    ) -> None:
        picker = find(current_page(panel), MenusPage).editors.findChild(ActionPicker)
        assert picker is not None

        tools.actions.add(Action("stats.reset", "Stats", "Reset", lambda: None))

        assert picker.findText("  Reset") != -1

    def test_actions_before_the_first_refresh_are_fine(
        self,
        qtbot: QtBot,
        global_config: ConfigSection[GlobalConfig],
        tools: ToolManager,
        menus: Menus,
        text_hotkeys: TextHotkeys,
    ) -> None:
        panel = OptionsPanel(
            global_config,
            tools,
            menus,
            text_hotkeys,
            lambda section, resolution: None,
        )
        qtbot.addWidget(panel)

        tools.actions.add(Action("stats.reset", "Stats", "Reset", lambda: None))

        panel.refresh()
        assert "Menus" in panel.page_titles

    def test_ok_shows_once_that_a_hotkey_is_in_use(
        self,
        panel: OptionsPanel,
        hotkeys: GlobalHotkeys,
        closes: list[None],
    ) -> None:
        hotkeys.add("F2", lambda: None)
        self.set_hotkey(panel, "F2")
        panel.show_page("General")

        click(panel, QDialogButtonBox.StandardButton.Ok)
        assert closes == []
        assert "Menus" in texts(current_page(panel))
        assert "The shortcut 'F2' is already in use." in texts(current_page(panel))

        click(panel, QDialogButtonBox.StandardButton.Ok)
        assert closes == [None]

    def test_hotkey_that_another_option_lets_go_of_works_right_away(
        self,
        panel: OptionsPanel,
        global_config: ConfigSection[GlobalConfig],
        menus: Menus,
        text_hotkeys: TextHotkeys,
        hotkeys: GlobalHotkeys,
    ) -> None:
        remove = hotkeys.add("F2", lambda: None)
        global_config.on_change(lambda config: remove())
        self.set_hotkey(panel, "F2")
        find(panel.show_page("General"), QSlider).setValue(50)

        assert panel.apply()

        assert menus.hotkey_problems == {}

    def test_invalid_menus_can_be_resolved(
        self,
        make_panel: Any,
        tools: ToolManager,
        menus: Menus,
        text_hotkeys: TextHotkeys,
    ) -> None:
        menus.section.store.path.write_text(json.dumps({"menus": {"menus": "none"}}))
        menus.section.store.load()
        panel = make_panel(tools)
        page = panel.show_page("Menus")
        assert page.findChild(MenusPage) is None

        button(page, "Reset to defaults").click()

        assert menus.section.is_valid
        assert current_page(panel).findChild(MenusPage) is not None


class TimerConfig(BaseModel):
    split: Hotkey = Field(default="F1", title="Split")
    laps: int = 3


class TimerTool(Tool[TimerConfig]):
    name = "Timer"
    config_model = TimerConfig

    def start(self) -> None:
        pass


class KeysConfig(BaseModel):
    """Options that are hotkeys only."""

    go: Hotkey = "F3"


class KeysTool(Tool[KeysConfig]):
    name = "Keys"
    config_model = KeysConfig

    def start(self) -> None:
        pass


class TestHotkeys:
    @pytest.fixture
    def tools(
        self,
        config_store: ConfigStore,
        client_log: ClientLog,
        overlay: Overlay,
        tool_data_root: Path,
    ) -> ToolManager:
        tools = {"counter": CounterTool, "timer": TimerTool, "keys": KeysTool}
        return ToolManager(config_store, client_log, overlay, tools, tool_data_root)

    @staticmethod
    def hotkeys_page(panel: OptionsPanel) -> HotkeysPage:
        panel.show_page(HOTKEYS_PAGE)
        assert panel.hotkeys_page is not None
        return panel.hotkeys_page

    @staticmethod
    def text_hotkeys(panel: OptionsPanel) -> TextHotkeysEditor:
        editor = TestHotkeys.hotkeys_page(panel).text_hotkeys
        assert isinstance(editor, TextHotkeysEditor)
        return editor

    @staticmethod
    def press(page: QWidget, keys: str, row: int = 0) -> None:
        page.findChildren(QKeySequenceEdit)[row].setKeySequence(QKeySequence(keys))

    @staticmethod
    def follow_link(page: QWidget) -> None:
        link = next(
            label for label in page.findChildren(QLabel) if label.text() == HOTKEYS_LINK
        )
        link.linkActivated.emit("hotkeys")

    def test_lists_the_hotkeys_of_poetk_and_the_tools(
        self, panel: OptionsPanel
    ) -> None:
        page = self.hotkeys_page(panel)

        assert page.group_titles == ["poetk", "Timer", "Keys", TEXT_HEADING]
        assert "Toggle interactive mode" in texts(page)

    def test_hides_the_hotkeys_of_a_tool_while_it_is_switched_off(
        self, panel: OptionsPanel
    ) -> None:
        page = self.hotkeys_page(panel)

        set_enabled(panel, "timer", False)
        assert page.group_titles == ["poetk", "Keys", TEXT_HEADING]

        set_enabled(panel, "timer", True)
        assert page.group_titles == ["poetk", "Timer", "Keys", TEXT_HEADING]

    def test_lists_no_hotkeys_of_tools_that_are_off(
        self,
        make_panel: Any,
        tools: ToolManager,
        global_config: ConfigSection[GlobalConfig],
    ) -> None:
        global_config.update(GlobalConfig(enabled_tools={"keys": False}))

        page = self.hotkeys_page(make_panel(tools))

        assert page.group_titles == ["poetk", "Timer", TEXT_HEADING]

    def test_keeps_the_hotkeys_of_a_tool_that_is_switched_off(
        self, panel: OptionsPanel, tools: ToolManager
    ) -> None:
        self.press(self.hotkeys_page(panel), "F9", row=1)
        set_enabled(panel, "timer", False)

        assert panel.apply()

        assert "F9" in tools.sections["timer"].value.model_dump().values()

    def test_page_of_a_tool_that_is_off_says_to_switch_it_on_for_hotkeys(
        self, panel: OptionsPanel
    ) -> None:
        set_enabled(panel, "timer", False)
        page = panel.show_page("Timer")

        assert SWITCH_ON_FOR_HOTKEYS in texts(page)
        assert HOTKEYS_LINK not in texts(page)

    @pytest.mark.parametrize(
        ("title", "key"), [("General", GLOBAL_SECTION), ("Timer", "timer")]
    )
    def test_pages_link_to_their_hotkeys(
        self, panel: OptionsPanel, title: str, key: str
    ) -> None:
        page = panel.show_page(title)
        assert page.findChild(QKeySequenceEdit) is None

        self.follow_link(page)

        assert panel.page_titles[panel.pages.currentIndex()] == HOTKEYS_PAGE

    def test_page_of_a_tool_with_only_hotkeys_links_to_them(
        self, panel: OptionsPanel
    ) -> None:
        page = panel.show_page("Keys")

        assert page.findChild(ModelForm) is None
        assert HOTKEYS_LINK in texts(page)

    def test_hotkeys_are_saved_with_the_options(
        self,
        panel: OptionsPanel,
        tools: ToolManager,
        global_config: ConfigSection[GlobalConfig],
    ) -> None:
        find(panel.show_page("Timer"), QSpinBox).setValue(5)
        page = self.hotkeys_page(panel)
        self.press(page, "Ctrl+F9", row=0)
        self.press(page, "F6", row=1)
        self.press(page, "F7", row=2)

        assert panel.apply()

        assert global_config.value.toggle_shortcut == "Ctrl+F9"
        assert tools.sections["timer"].value == TimerConfig(split="F6", laps=5)
        assert tools.sections["keys"].value == KeysConfig(go="F7")

    def test_text_hotkeys_are_saved(
        self, panel: OptionsPanel, text_hotkeys: TextHotkeys
    ) -> None:
        editor = self.text_hotkeys(panel)
        editor.new.click()
        assert editor.current is not None
        self.press(editor.current, "F5")
        editor.current.fields.text.setText("/hideout")
        editor.current.fields.text.textEdited.emit("/hideout")

        assert panel.apply()

        [hotkey] = text_hotkeys.section.value.hotkeys
        assert hotkey.hotkey == "F5"
        assert hotkey.action == ChatCommand(text="/hideout")

    def test_invalid_options_say_where_to_fix_them(
        self, make_panel: Any, tools: ToolManager, config_store: ConfigStore
    ) -> None:
        config_store.path.write_text(
            json.dumps(
                {
                    "poetk": {"overlay_opacity": 5},
                    "tools": {"timer": {"laps": "x"}},
                }
            )
        )
        config_store.load()
        panel = make_panel(tools)

        page = self.hotkeys_page(panel)

        assert FIX_GENERAL_FIRST in texts(page)
        assert "Fix the options of Timer on its page" in texts(page)
        assert panel.apply()
        assert "Keys" in page.group_titles

    def test_invalid_text_hotkeys_can_be_resolved(
        self, make_panel: Any, tools: ToolManager, text_hotkeys: TextHotkeys
    ) -> None:
        store = text_hotkeys.section.store
        store.path.write_text(json.dumps({"hotkeys": {"hotkeys": "none"}}))
        store.load()
        panel = make_panel(tools)
        page = panel.show_page(HOTKEYS_PAGE)
        assert page.findChild(TextHotkeysEditor) is None

        button(page, "Reset to defaults").click()

        assert text_hotkeys.section.is_valid
        assert current_page(panel).findChild(TextHotkeysEditor) is not None

    def test_ok_shows_once_that_a_text_hotkey_is_in_use(
        self,
        panel: OptionsPanel,
        hotkeys: GlobalHotkeys,
        closes: list[None],
    ) -> None:
        hotkeys.add("F5", lambda: None)
        editor = self.text_hotkeys(panel)
        editor.new.click()
        assert editor.current is not None
        self.press(editor.current, "F5")
        editor.current.fields.text.setText("/hideout")
        editor.new.click()
        panel.show_page("General")

        click(panel, QDialogButtonBox.StandardButton.Ok)
        assert closes == []
        assert panel.page_titles[panel.pages.currentIndex()] == HOTKEYS_PAGE
        assert editor.current is editor.editors[0]
        assert editor.current.problem.text() == "The shortcut 'F5' is already in use."

        click(panel, QDialogButtonBox.StandardButton.Ok)
        assert closes == [None]

    def test_text_hotkey_that_another_option_lets_go_of_works_right_away(
        self,
        panel: OptionsPanel,
        global_config: ConfigSection[GlobalConfig],
        text_hotkeys: TextHotkeys,
        hotkeys: GlobalHotkeys,
    ) -> None:
        remove = hotkeys.add("F5", lambda: None)
        global_config.on_change(lambda config: remove())
        text_hotkeys.section.update(
            TextHotkeysConfig(
                hotkeys=[TextHotkey(hotkey="F5", action=ChatCommand(text="/hideout"))]
            )
        )
        assert text_hotkeys.hotkey_problems
        find(panel.show_page("General"), QSlider).setValue(50)

        assert panel.apply()

        assert text_hotkeys.hotkey_problems == {}
