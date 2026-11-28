"""Example poetk tool: greets the player and shows the current area."""

from pydantic import BaseModel, Field

from poetk import AreaEntered, Tool


class ExampleConfig(BaseModel):
    """Options of the example tool."""

    name: str = Field(
        default="Exile",
        min_length=1,
        title="Name",
        description="Who to greet.",
    )


class ExampleTool(Tool[ExampleConfig]):
    """Shows a greeting and the current area in the overlay."""

    name = "Hello World"
    config_model = ExampleConfig

    def start(self) -> None:
        """Add the labels and keep them up to date."""
        panel = self.context.panel
        self._greeting = panel.add_label(greet(self.context.config))
        self._area = panel.add_label("Area: unknown")

        self.context.on_config_changed(self._update_greeting)
        self.context.subscribe(AreaEntered, self._update_area)

    def _update_greeting(self, config: ExampleConfig) -> None:
        self._greeting.setText(greet(config))

    def _update_area(self, event: AreaEntered) -> None:
        self._area.setText(f"Area: {event.name}")


def greet(config: ExampleConfig) -> str:
    """Return the greeting for the configured name."""
    return f"Hello, {config.name}!"
