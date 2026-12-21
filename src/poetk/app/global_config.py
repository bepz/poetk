"""poetk's own options, stored in the ``poetk`` section of the options file."""

from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field

from poetk.app.theme_tiles import ThemeChoice
from poetk.hotkeys import Hotkey
from poetk.leagues import League, LeagueId, bundled_leagues
from poetk.options import Group, PercentSlider
from poetk.theme import ThemeName

GLOBAL_SECTION = "poetk"


_Opacity = Annotated[float, Field(ge=0.0, le=1.0), PercentSlider()]


class GlobalConfig(BaseModel):
    """Options that configure poetk itself."""

    league: LeagueId | None = Field(
        default=None,
        title="League",
        description="The league you play in, for the tools. The current one "
        "changes when a new challenge league starts and poetk is updated.",
    )
    client_log_path: Path | None = Field(
        default=None,
        title="Client log path",
        description="Path to the game's Client.txt. Leave empty to auto-detect.",
    )
    # The names are from when these set the opacity of the whole overlay, so
    # that saved values still load.
    overlay_opacity: _Opacity = Field(
        default=0.8,
        title="Background opacity in passive mode",
        description="How opaque the panels' backgrounds are while you play. "
        "Their text always shows in full.",
    )
    interactive_opacity: _Opacity = Field(
        default=0.9,
        title="Background opacity in interactive mode",
        description="How opaque the panels' backgrounds are while you use them, "
        "also on a temporary panel like that of Craft assist.",
    )
    theme: Annotated[ThemeName, ThemeChoice()] = Field(
        default=ThemeName.GOLD,
        title="Theme",
        description="How the overlay looks. Applies as soon as you choose one.",
    )
    show_startup_notice: bool = Field(
        default=True,
        title="Startup notification",
        description=(
            "When you switch to the game the first time, show that poetk is "
            "ready, and any problems it found."
        ),
    )
    start_with_windows: bool = Field(
        default=False,
        title="Start with Windows",
        description="Start poetk when you sign in to Windows.",
    )
    # Listed under their own heading, after the other options.
    check_for_updates: Annotated[bool, Group("Updates")] = Field(
        default=True,
        title="Check for updates",
        description="Look for new poetk releases on GitHub and offer to install them.",
    )
    update_check_interval: Annotated[int, Group("Updates")] = Field(
        default=60,
        ge=5,
        le=24 * 60,
        title="Check interval (minutes)",
        description="How long poetk waits between two checks for updates.",
    )
    toggle_shortcut: Hotkey = Field(
        default="Ctrl+Shift+Space",
        title="Toggle interactive mode",
        description="Switches the overlay between passive and interactive mode.",
    )
    enabled_tools: dict[str, bool] = Field(
        default_factory=dict,
        title="Enabled tools",
        description="Tools that are not listed are enabled.",
    )

    @property
    def played_league(self) -> League:
        """The league that the user chose, or the current one.

        A league that ended isn't in poetk's list anymore, but stays chosen.
        """
        leagues = bundled_leagues()
        if self.league is None:
            return leagues.current
        return leagues.league(self.league) or League(id=self.league, name=self.league)

    def is_tool_enabled(self, tool_id: str) -> bool:
        """Whether the tool with ``tool_id`` should run."""
        return self.enabled_tools.get(tool_id, True)
