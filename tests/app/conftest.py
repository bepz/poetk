"""Sample tools for the application tests."""

from typing import Any

import pytest
from pydantic import BaseModel, Field

from poetk import NoConfig, Tool
from poetk.app import game_focus


@pytest.fixture(autouse=True)
def no_foreground_tracking(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the real foreground window, e.g. the terminal, out of the tests."""
    monkeypatch.setattr(game_focus, "_create_backend", lambda on_change: None)


class CounterConfig(BaseModel):
    label: str = Field(default="Kills", min_length=1, description="Shown in the panel.")
    step: int = Field(default=1, ge=1, le=10)


class CounterTool(Tool[CounterConfig]):
    name = "Counter"
    config_model = CounterConfig

    def start(self) -> None:
        self.context.panel.add_label(self.context.config.label)


class BrokenTool(Tool[NoConfig]):
    name = "Broken"
    config_model = NoConfig

    def start(self) -> None:
        self.context.panel.add_label("half set up")
        raise RuntimeError("broken on purpose")


class DataTool(Tool):
    """Leaves a file in its data folder when it starts."""

    name = "Data"

    def start(self) -> None:
        (self.context.data_dir / "started").touch()


@pytest.fixture
def sample_tools() -> dict[str, type[Tool[Any]]]:
    return {"counter": CounterTool}


@pytest.fixture
def counter_config() -> type[CounterConfig]:
    return CounterConfig


@pytest.fixture
def data_tool() -> type[DataTool]:
    return DataTool


@pytest.fixture
def broken_tool() -> type[BrokenTool]:
    return BrokenTool
