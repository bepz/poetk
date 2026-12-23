"""Starting and stopping the installed tools."""

import logging
from collections.abc import Mapping, Set
from pathlib import Path
from typing import Any

from poetk.actions import Actions
from poetk.app.global_config import GlobalConfig
from poetk.client_log import ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.leagues import PlayedLeague
from poetk.overlay import Overlay, OverlayPanel
from poetk.prices import Prices
from poetk.tool import Hotkeys, Tool, ToolContext

logger = logging.getLogger(__name__)

PRICES_CACHE = "prices"
"""Where poe.ninja's answers are kept, next to the tools' data folders."""


class ToolManager:
    """Runs the installed tools that are enabled and have valid options.

    A tool that raises while starting or stopping is logged and skipped, so
    one broken tool can't take poetk down.
    """

    def __init__(
        self,
        store: ConfigStore,
        client_log: ClientLog,
        overlay: Overlay,
        tools: Mapping[str, type[Tool[Any]]],
        data_root: Path,
        hotkeys: Hotkeys | None = None,
    ) -> None:
        """Register a configuration section for each tool in ``tools``.

        Each tool's data folder is ``data_root / <tool id>``. Tools add their
        global hotkeys to ``hotkeys``. The prices that the tools share keep
        poe.ninja's answers in a folder next to ``data_root``.
        """
        self._client_log = client_log
        self._data_root = data_root
        self._hotkeys = hotkeys
        self.actions = Actions()
        """What the hotkeys of the running tools do."""
        self._league = PlayedLeague()
        self.prices = Prices(self._league, data_root.with_name(PRICES_CACHE))
        """The prices that the tools share."""
        self._overlay = overlay
        self._tools = dict(tools)
        self.sections: Mapping[str, ConfigSection[Any]] = {
            tool_id: store.register(f"tools.{tool_id}", tool.config_model)
            for tool_id, tool in self._tools.items()
        }
        self._running: dict[str, tuple[Tool[Any], ToolContext[Any]]] = {}

    @property
    def running(self) -> Set[str]:
        """The ids of the tools that are currently running."""
        return set(self._running)

    def name(self, tool_id: str) -> str:
        """The human-readable name of the tool with ``tool_id``."""
        return self._tools[tool_id].name

    def icon(self, tool_id: str) -> Path | None:
        """The icon of the tool with ``tool_id``, if it has one."""
        return self._tools[tool_id].icon

    def data_dir(self, tool_id: str) -> Path:
        """The data folder of the tool with ``tool_id``."""
        return self._data_root / tool_id

    def tool_id_of(self, section: ConfigSection[Any]) -> str:
        """The id of the tool that owns ``section``."""
        return next(
            tool_id for tool_id, owned in self.sections.items() if owned is section
        )

    def tool_of_panel(self, panel: OverlayPanel) -> str | None:
        """The id of the running tool that made ``panel``, if a tool made it."""
        return next(
            (
                tool_id
                for tool_id, (_tool, context) in self._running.items()
                if context._owns(panel)
            ),
            None,
        )

    def sync(self, config: GlobalConfig) -> None:
        """Start and stop tools so exactly the enabled, valid ones run.

        Also tells them which league the user plays in.
        """
        self._league.league = config.played_league
        for tool_id in self._tools:
            should_run = (
                config.is_tool_enabled(tool_id) and self.sections[tool_id].is_valid
            )
            if should_run and tool_id not in self._running:
                self._start(tool_id)
            elif not should_run and tool_id in self._running:
                self._stop(tool_id)

    def stop_all(self) -> None:
        """Stop every running tool."""
        for tool_id in list(self._running):
            self._stop(tool_id)

    def close(self) -> None:
        """Stop every running tool, and cancel the downloads of the prices.

        No tool can start after.
        """
        self.stop_all()
        self.prices.close()

    def _start(self, tool_id: str) -> None:
        tool_class = self._tools[tool_id]
        context = ToolContext(
            tool_class.name,
            self.sections[tool_id],
            self._client_log,
            self._overlay,
            tool_id=tool_id,
            data_dir=self.data_dir(tool_id),
            hotkeys=self._hotkeys,
            actions=self.actions,
            league=self._league,
            prices=self.prices,
        )
        tool = tool_class(context)
        try:
            tool.start()
        except Exception:
            logger.exception("Tool %r failed to start.", tool_id)
            context._close()
            return
        self._running[tool_id] = (tool, context)
        logger.info("Tool %r started.", tool_id)

    def _stop(self, tool_id: str) -> None:
        tool, context = self._running.pop(tool_id)
        try:
            tool.stop()
        except Exception:
            logger.exception("Tool %r failed to stop cleanly.", tool_id)
        finally:
            context._close()
