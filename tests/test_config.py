import json
from pathlib import Path

import pytest
from pydantic import BaseModel, Field

from poetk.app.global_config import GLOBAL_SECTION, GlobalConfig
from poetk.config import (
    ConfigStore,
    FieldError,
    InvalidConfigError,
    Resolution,
    default_config_path,
)
from poetk.leagues import League, bundled_leagues


class SampleConfig(BaseModel):
    volume: int = Field(default=50, ge=0, le=100)
    nickname: str = "exile"


def test_missing_file_uses_defaults(config_store: ConfigStore) -> None:
    section = config_store.register("tools.sample", SampleConfig)

    invalid = config_store.load()

    assert invalid == []
    assert section.value == SampleConfig()


def test_global_options_have_documented_defaults(config_store: ConfigStore) -> None:
    section = config_store.register(GLOBAL_SECTION, GlobalConfig)
    config_store.load()

    assert section.value.toggle_shortcut == "Ctrl+Shift+Space"
    assert section.value.client_log_path is None
    assert section.value.played_league == bundled_leagues().current


def test_played_league_is_the_chosen_one_even_after_it_ended() -> None:
    standard = GlobalConfig(league="Standard").played_league
    ended = GlobalConfig(league="Settlers").played_league

    assert standard.name == "Standard"
    assert ended == League(id="Settlers", name="Settlers")


def test_updated_values_survive_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    first_run = ConfigStore(path)
    first_run.register("tools.sample", SampleConfig).update(SampleConfig(volume=80))

    second_run = ConfigStore(path)
    section = second_run.register("tools.sample", SampleConfig)
    second_run.load()

    assert section.value.volume == 80


def test_failed_save_keeps_the_values_saved_before(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    store = ConfigStore(path)
    section = store.register("tools.sample", SampleConfig)
    section.update(SampleConfig(volume=80))
    (tmp_path / "config.json.tmp").mkdir()  # Can't be written.

    with pytest.raises(OSError):
        section.update(SampleConfig(volume=20))

    assert json.loads(path.read_text())["tools"]["sample"]["volume"] == 80


def test_sections_are_stored_as_nested_objects(config_store: ConfigStore) -> None:
    config_store.register("tools.sample", SampleConfig).update(SampleConfig(volume=80))

    saved = json.loads(config_store.path.read_text())
    assert saved == {"tools": {"sample": {"volume": 80, "nickname": "exile"}}}


class OptionalConfig(BaseModel):
    limit: int | None = 5


def test_none_survives_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    ConfigStore(path).register("tools.sample", OptionalConfig).update(
        OptionalConfig(limit=None)
    )

    second_run = ConfigStore(path)
    section = second_run.register("tools.sample", OptionalConfig)
    second_run.load()

    assert section.value.limit is None


def test_change_handlers_receive_new_values(config_store: ConfigStore) -> None:
    section = config_store.register("tools.sample", SampleConfig)
    config_store.load()
    received: list[SampleConfig] = []
    section.on_change(received.append)

    section.update(SampleConfig(volume=10))

    assert received == [SampleConfig(volume=10)]


class TestInvalidConfig:
    @pytest.fixture
    def store(self, config_store: ConfigStore) -> ConfigStore:
        config_store.path.write_text(
            json.dumps({"tools": {"sample": {"volume": 500, "nickname": "Kitava"}}}),
            encoding="utf-8",
        )
        return config_store

    def test_load_reports_invalid_sections(self, store: ConfigStore) -> None:
        section = store.register("tools.sample", SampleConfig)

        invalid = store.load()

        assert invalid == [section]
        assert not section.is_valid
        assert section.errors == [
            FieldError("volume", "Input should be less than or equal to 100")
        ]

    def test_invalid_section_value_cannot_be_read(self, store: ConfigStore) -> None:
        section = store.register("tools.sample", SampleConfig)
        store.load()

        with pytest.raises(InvalidConfigError):
            _ = section.value

    def test_keep_valid_resets_only_invalid_fields(self, store: ConfigStore) -> None:
        section = store.register("tools.sample", SampleConfig)
        store.load()

        section.resolve(Resolution.KEEP_VALID)

        assert section.value == SampleConfig(volume=50, nickname="Kitava")

    def test_value_with_defaults_replaces_only_invalid_fields(
        self, store: ConfigStore
    ) -> None:
        section = store.register("tools.sample", SampleConfig)
        original = store.path.read_text()
        store.load()

        assert section.value_with_defaults == SampleConfig(volume=50, nickname="Kitava")
        assert not section.is_valid
        assert store.path.read_text() == original

    def test_reset_section_restores_all_defaults(self, store: ConfigStore) -> None:
        section = store.register("tools.sample", SampleConfig)
        store.load()

        section.resolve(Resolution.RESET_SECTION)

        assert section.value == SampleConfig()

    def test_leave_keeps_file_and_section_invalid(self, store: ConfigStore) -> None:
        section = store.register("tools.sample", SampleConfig)
        store.load()
        original = store.path.read_text()

        section.resolve(Resolution.LEAVE)

        assert not section.is_valid
        assert store.path.read_text() == original

    def test_resolving_writes_a_backup_first(self, store: ConfigStore) -> None:
        section = store.register("tools.sample", SampleConfig)
        store.load()
        original = store.path.read_text()

        section.resolve(Resolution.RESET_SECTION)

        backups = list(store.path.parent.glob("config.json.*.bak"))
        assert [backup.read_text() for backup in backups] == [original]

    def test_other_sections_stay_usable(self, store: ConfigStore) -> None:
        store.register("tools.sample", SampleConfig)
        global_section = store.register(GLOBAL_SECTION, GlobalConfig)

        store.load()

        assert global_section.value == GlobalConfig()


def test_tools_are_enabled_unless_disabled() -> None:
    config = GlobalConfig(enabled_tools={"example": False})

    assert not config.is_tool_enabled("example")
    assert config.is_tool_enabled("other")


def test_unregistered_sections_are_kept(config_store: ConfigStore) -> None:
    config_store.path.write_text(json.dumps({"tools": {"uninstalled": {"key": "v"}}}))

    config_store.register("tools.sample", SampleConfig).update(SampleConfig())

    saved = json.loads(config_store.path.read_text())
    assert saved["tools"]["uninstalled"] == {"key": "v"}


def test_default_config_path_is_in_appdata(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))

    assert default_config_path() == tmp_path / "poetk" / "config.json"


def test_default_config_path_falls_back_to_home_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("APPDATA", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    assert default_config_path() == tmp_path / ".config" / "poetk" / "config.json"
