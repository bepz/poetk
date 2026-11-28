"""Central configuration management based on Pydantic models.

Every part of poetk that has options registers a Pydantic model as a named
section of one TOML file. The application registers ``poetk`` for the global
options, and each tool gets a ``tools.<tool id>`` section:

```toml
[poetk]
overlay_opacity = 0.8

[tools.example]
show_area_level = false
```
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

GLOBAL_SECTION = "poetk"


class GlobalConfig(BaseModel):
    """Options that configure poetk itself."""

    client_log_path: Path | None = Field(
        default=None,
        title="Client log path",
        description="Path to the game's Client.txt. Leave empty to auto-detect.",
    )
    toggle_shortcut: str = Field(
        default="Ctrl+Shift+Space",
        title="Mode toggle shortcut",
        description="Switches the overlay between passive and interactive mode.",
    )
    overlay_opacity: float = Field(
        default=0.9,
        ge=0.1,
        le=1.0,
        title="Overlay opacity",
    )
    enabled_tools: dict[str, bool] = Field(
        default_factory=dict,
        title="Enabled tools",
        description="Tools that are not listed are enabled.",
    )


class NoConfig(BaseModel):
    """Configuration model for tools that have no options."""


class Resolution(Enum):
    """How to resolve a section whose persisted values failed validation."""

    KEEP_VALID = auto()
    """Keep the valid values and reset the invalid ones to their defaults."""

    RESET_SECTION = auto()
    """Reset the whole section to its defaults."""

    LEAVE = auto()
    """Leave the persisted values untouched. The section stays invalid."""


@dataclass(frozen=True)
class FieldError:
    """A persisted value that failed validation."""

    field: str
    message: str


class ConfigSection[M: BaseModel]:
    """One named, validated section of the configuration file."""

    def __init__(self, store: ConfigStore, name: str, model: type[M]) -> None:
        """Create a section. Use `ConfigStore.register` instead of calling this."""
        self.store = store
        self.name = name
        self.model = model

    @property
    def value(self) -> M:
        """The current, validated values of this section.

        Raises:
            InvalidConfigError: If the persisted values are invalid and have not
                been resolved yet.
        """
        raise NotImplementedError

    @property
    def errors(self) -> Sequence[FieldError]:
        """Validation errors of the persisted values. Empty if they are valid."""
        raise NotImplementedError

    @property
    def is_valid(self) -> bool:
        """Whether the persisted values passed validation."""
        raise NotImplementedError

    def update(self, value: M) -> None:
        """Replace the values of this section and save them to disk."""
        raise NotImplementedError

    def resolve(self, resolution: Resolution) -> None:
        """Resolve invalid persisted values.

        A backup of the configuration file is written before anything changes.
        """
        raise NotImplementedError

    def on_change(self, handler: Callable[[M], None]) -> Callable[[], None]:
        """Call ``handler`` with the new values whenever they change.

        Returns:
            A function that removes the handler again.
        """
        raise NotImplementedError


class InvalidConfigError(Exception):
    """Raised when reading a section whose persisted values are invalid."""


class ConfigStore:
    """Loads, validates, and saves all configuration sections in one TOML file."""

    def __init__(self, path: Path) -> None:
        """Create a store backed by the TOML file at ``path``."""
        self.path = path

    def register[M: BaseModel](self, name: str, model: type[M]) -> ConfigSection[M]:
        """Register ``model`` as the section called ``name``."""
        raise NotImplementedError

    def load(self) -> Sequence[ConfigSection[Any]]:
        """Read the file and validate every registered section.

        A missing file is not an error: every section uses its defaults.

        Returns:
            The sections whose persisted values are invalid.
        """
        raise NotImplementedError


def default_config_path() -> Path:
    """Return the path of the configuration file: ``%APPDATA%/poetk/config.toml``."""
    raise NotImplementedError
