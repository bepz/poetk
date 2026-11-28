"""Example poetk tool: greets the player by name."""

from pydantic import BaseModel, Field

from poetk import Tool


class ExampleConfig(BaseModel):
    """Options of the example tool."""

    name: str = Field(
        default="Exile",
        min_length=1,
        title="Name",
        description="Who to greet.",
    )


class ExampleTool(Tool[ExampleConfig]):
    """Shows a greeting in the overlay."""

    name = "Hello World"
    config_model = ExampleConfig

    def start(self) -> None:
        """Add the greeting and update it when the name option changes."""
        self._greeting = self.context.panel.add_label(greet(self.context.config))
        self.context.on_config_changed(self._update_greeting)

    def _update_greeting(self, config: ExampleConfig) -> None:
        self._greeting.setText(greet(config))


def greet(config: ExampleConfig) -> str:
    """Return the greeting for the configured name."""
    return f"Hello, {config.name}!"
