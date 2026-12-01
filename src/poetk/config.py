"""Central configuration management based on Pydantic models.

Every part of poetk that has options registers a Pydantic model as a named
section of one JSON file. The application registers ``poetk`` for the global
options, and each tool gets a ``tools.<tool id>`` section:

```json
{
  "poetk": {
    "overlay_opacity": 0.8
  },
  "tools": {
    "example": {
      "name": "Kitava"
    }
  }
}
```

Sections nobody registered (e.g. of an uninstalled tool) are kept as they are.
"""

import json
import os
import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, Field, ValidationError

GLOBAL_SECTION = "poetk"

type Table = dict[str, Any]


class HotkeyMarker:
    """Marks `Hotkey` fields, so the options record them from the keyboard."""


Hotkey = Annotated[str, HotkeyMarker()]
"""A keyboard shortcut like ``"Ctrl+F1"``, as an option.

The options list hotkeys apart from the other options, under *Hotkeys*, and
record them as the user presses the keys::

    class MyConfig(BaseModel):
        start_hotkey: Hotkey | None = None
"""


class GlobalConfig(BaseModel):
    """Options that configure poetk itself."""

    client_log_path: Path | None = Field(
        default=None,
        title="Client log path",
        description="Path to the game's Client.txt. Leave empty to auto-detect.",
    )
    toggle_shortcut: Hotkey = Field(
        default="Ctrl+Shift+Space",
        title="Mode toggle",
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

    def is_tool_enabled(self, tool_id: str) -> bool:
        """Whether the tool with ``tool_id`` should run."""
        return self.enabled_tools.get(tool_id, True)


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


class InvalidConfigError(Exception):
    """Raised when reading a section whose persisted values are invalid."""


class ConfigSection[M: BaseModel]:
    """One named, validated section of the configuration file.

    Until the store is loaded, the section holds the model's defaults.
    """

    def __init__(self, store: ConfigStore, name: str, model: type[M]) -> None:
        """Create a section. Use `ConfigStore.register` instead of calling this."""
        self.store = store
        self.name = name
        self.model = model
        self._value = model()
        self._persisted: Table = {}
        self._errors: list[FieldError] = []
        self._handlers: list[Callable[[M], None]] = []

    @property
    def value(self) -> M:
        """The current, validated values of this section.

        Raises:
            InvalidConfigError: If the persisted values are invalid and have not
                been resolved yet.
        """
        if self._errors:
            raise InvalidConfigError(f"Section [{self.name}] has invalid values.")
        return self._value

    @property
    def value_with_defaults(self) -> M:
        """The current values, with invalid persisted ones replaced by defaults.

        Unlike `value`, this also works while the section is invalid.
        """
        invalid_fields = {error.field.split(".")[0] for error in self._errors}
        valid = {
            key: value
            for key, value in self._persisted.items()
            if key not in invalid_fields
        }
        return self.model.model_validate(valid)

    @property
    def errors(self) -> Sequence[FieldError]:
        """Validation errors of the persisted values. Empty if they are valid."""
        return list(self._errors)

    @property
    def is_valid(self) -> bool:
        """Whether the persisted values passed validation."""
        return not self._errors

    def update(self, value: M) -> None:
        """Replace the values of this section and save them to disk."""
        self._value = value
        self._errors = []
        self._persisted = value.model_dump(mode="json")
        self.store.save_section(self.name, self._persisted)
        for handler in list(self._handlers):
            handler(value)

    def resolve(self, resolution: Resolution) -> None:
        """Resolve invalid persisted values.

        A backup of the configuration file is written before anything changes.
        """
        if resolution is Resolution.LEAVE:
            return

        self.store.backup()
        if resolution is Resolution.KEEP_VALID:
            self.update(self.value_with_defaults)
        else:
            self.update(self.model())

    def on_change(self, handler: Callable[[M], None]) -> Callable[[], None]:
        """Call ``handler`` with the new values whenever they change.

        Returns:
            A function that removes the handler again.
        """
        self._handlers.append(handler)
        return lambda: self._handlers.remove(handler)

    def load(self, persisted: Table) -> None:
        """Validate ``persisted`` values. Called by `ConfigStore.load`."""
        self._persisted = persisted
        try:
            self._value = self.model.model_validate(persisted)
            self._errors = []
        except ValidationError as error:
            self._errors = [
                FieldError(
                    ".".join(str(part) for part in details["loc"]), details["msg"]
                )
                for details in error.errors()
            ]


class ConfigStore:
    """Loads, validates, and saves all configuration sections in one JSON file."""

    def __init__(self, path: Path) -> None:
        """Create a store backed by the JSON file at ``path``."""
        self.path = path
        self._sections: list[ConfigSection[Any]] = []

    def register[M: BaseModel](self, name: str, model: type[M]) -> ConfigSection[M]:
        """Register ``model`` as the section called ``name``."""
        section = ConfigSection(self, name, model)
        self._sections.append(section)
        return section

    def load(self) -> Sequence[ConfigSection[Any]]:
        """Read the file and validate every registered section.

        A missing file is not an error: every section uses its defaults.

        Returns:
            The sections whose persisted values are invalid.
        """
        document = self._read()
        for section in self._sections:
            section.load(_get_table(document, section.name))
        return [section for section in self._sections if not section.is_valid]

    def save_section(self, name: str, values: Table) -> None:
        """Write ``values`` as the section called ``name``, keeping all others."""
        document = self._read()
        _set_table(document, name, values)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    def backup(self) -> None:
        """Copy the file to ``<name>.<timestamp>.bak`` next to it."""
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy(self.path, self.path.with_name(f"{self.path.name}.{timestamp}.bak"))

    def _read(self) -> Table:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8"))


def _get_table(document: Table, dotted_name: str) -> Table:
    table = document
    for key in dotted_name.split("."):
        table = table.get(key, {})
    return table


def _set_table(document: Table, dotted_name: str, values: Table) -> None:
    *parents, name = dotted_name.split(".")
    table = document
    for key in parents:
        table = table.setdefault(key, {})
    table[name] = values


def default_config_path() -> Path:
    """Return the path of the configuration file: ``%APPDATA%/poetk/config.json``.

    Outside Windows, ``~/.config`` is used instead of ``%APPDATA%``.
    """
    config_dir = os.environ.get("APPDATA") or Path.home() / ".config"
    return Path(config_dir) / "poetk" / "config.json"
