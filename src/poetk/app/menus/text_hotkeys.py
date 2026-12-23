"""The text hotkeys that the user added, which send or paste a text."""

from collections.abc import Mapping
from functools import partial

from poetk.app.menus.config import TextHotkeysConfig
from poetk.app.menus.runner import HotkeyRegistrations, Menus
from poetk.config import ConfigSection
from poetk.tool import Hotkeys


class TextHotkeys:
    """Does what the user's hotkeys do when they are pressed."""

    def __init__(
        self,
        section: ConfigSection[TextHotkeysConfig],
        hotkeys: Hotkeys,
        menus: Menus,
    ) -> None:
        """Follow the options in ``section``. Call `start` once they are loaded.

        Args:
            section: The hotkeys.
            hotkeys: Registers them.
            menus: Sends and pastes their texts, as for the items of menus.
        """
        self.section = section
        self._menus = menus
        self._hotkeys = HotkeyRegistrations(hotkeys)
        self._config = TextHotkeysConfig()
        section.on_change(self._apply)

    @property
    def hotkey_problems(self) -> Mapping[str, str]:
        """Why a hotkey doesn't work, by the hotkey's id."""
        return self._hotkeys.problems

    def start(self) -> None:
        """Set the hotkeys. Without valid options, there are none."""
        self._apply(self.section.value_with_defaults)

    def set_hotkeys(self) -> None:
        """Set the hotkeys, also those that were in use before."""
        self._hotkeys.clear()
        for hotkey in self._config.hotkeys:
            if hotkey.hotkey is not None and hotkey.action.is_complete:
                run = partial(self._menus.run, hotkey.action)
                self._hotkeys.add(hotkey.id, hotkey.title, hotkey.hotkey, run)

    def _apply(self, config: TextHotkeysConfig) -> None:
        self._config = config
        self.set_hotkeys()
