import gzip
import json
from datetime import UTC, date, datetime

from league_prices.history import (
    DIVINE,
    EXALTED,
    PriceHistory,
    day_url,
    load_bundled_history,
)
from update_price_history import history_file, update_history

from poetk import PriceUnit


def test_adds_the_days_since_the_last_update_in_order() -> None:
    history = PriceHistory(through=date(2026, 1, 10))

    def download(day: date) -> bytes:
        volumes = {EXALTED: day.day * 10, DIVINE: 1}
        market = {"league": "Fate of the Vaal", "volume_traded": volumes}
        next_hour = int(day_url(day).rpartition("/")[2]) + 3600
        return json.dumps({"next_change_id": next_hour, "markets": [market]}).encode()

    count = update_history(history, datetime(2026, 1, 13, 20, tzinfo=UTC), download)

    assert count == 3
    assert history.through == date(2026, 1, 13)
    prices = history.series("Fate of the Vaal", DIVINE, PriceUnit.EXALTED)
    assert [round(price) for _day, price in prices] == [110, 120, 130]


def test_the_shipped_history_is_written_by_the_script() -> None:
    written = PriceHistory.model_validate_json(
        gzip.decompress(history_file(load_bundled_history()))
    )

    assert written == load_bundled_history()
