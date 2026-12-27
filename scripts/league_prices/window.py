"""The window that compares the prices of leagues."""

from pathlib import Path

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from league_prices.comparison import ComparisonChoice, LeagueComparison
from league_prices.history_loader import HistoryLoader
from poetk import StateFile, theme

STATE_FILE_NAME = "choice.json"
"""Keeps what the user compares, in the window's data folder."""

HISTORY_FOLDER_NAME = "history"
"""Holds the prices of days since the history that comes with the code."""

SIZE = (1200, 750)


class LeaguePricesWindow(QWidget):
    """Shows the comparison, and loads the latest prices when it opens."""

    def __init__(self, data_dir: Path) -> None:
        """Keep the user's choice and downloaded prices in ``data_dir``."""
        super().__init__()
        self.setWindowTitle("League prices")
        self.resize(*SIZE)
        state_file = StateFile(data_dir / STATE_FILE_NAME, ComparisonChoice)
        self.comparison = LeagueComparison(state_file.load())
        self.comparison.choice_changed.connect(
            lambda: state_file.save(self.comparison.choice)
        )
        self.status = QLabel()
        theme.style_dim(self.status)
        layout = QVBoxLayout(self)
        layout.addWidget(self.comparison, stretch=1)
        layout.addWidget(self.status)

        self._loader = HistoryLoader(data_dir / HISTORY_FOLDER_NAME, self._show_history)
        self._show_history()
        self._loader.update()

    def stop(self) -> None:
        """Cancel the downloads, before the program ends."""
        self._loader.close()

    def _show_history(self) -> None:
        history = self._loader.history
        self.comparison.show_history(history)
        status = f"Prices up to {history.through:%d %B %Y}."
        if self._loader.missing_days:
            status += f" Loading {self._loader.missing_days} more days…"
        elif self._loader.error is not None:
            status += f" Can't load newer ones: {self._loader.error}."
        self.status.setText(status)
