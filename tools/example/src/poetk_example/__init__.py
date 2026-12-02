"""Example poetk tool: greets the player and shows their goal and current area."""

from pathlib import Path

from pydantic import BaseModel, Field

from poetk import AreaEntered, Tool

ICON = Path(__file__).with_name("icons") / "hello-world.svg"
"""Shown on the button of the minimized panel."""


class ExampleConfig(BaseModel):
    """Options of the example tool."""

    name: str = Field(
        default="Exile",
        min_length=1,
        title="Name",
        description="Who to greet.",
    )
    target_level: int = Field(
        default=90,
        ge=1,
        le=100,
        title="Target level",
        description="The character level you're working towards.",
    )


class ExampleTool(Tool[ExampleConfig]):
    """Shows a greeting, the target level, and the current area in the overlay."""

    name = "Hello World"
    config_model = ExampleConfig

    def start(self) -> None:
        """Add the labels and keep them up to date."""
        panel = self.context.panel
        panel.set_icon(ICON)
        self._greeting = panel.add_label(greet(self.context.config))
        self._target = panel.add_label(target(self.context.config))
        self._area = panel.add_label("Area: unknown")

        self.context.on_config_changed(self._update_options)
        self.context.subscribe(AreaEntered, self._update_area)

    def _update_options(self, config: ExampleConfig) -> None:
        self._greeting.setText(greet(config))
        self._target.setText(target(config))

    def _update_area(self, event: AreaEntered) -> None:
        self._area.setText(f"Area: {event.name}")


def greet(config: ExampleConfig) -> str:
    """Return the greeting for the configured name."""
    return f"Hello, {config.name}!"


def target(config: ExampleConfig) -> str:
    """Return the text that shows the target level."""
    return f"Target level: {config.target_level}"
