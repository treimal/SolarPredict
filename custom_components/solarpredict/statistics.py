"""Publish the expected hourly forecast as Home Assistant long-term
statistics (an external statistics source, not a regular entity state), so
it can be picked as a production/comparison source in dashboards including
the Energy dashboard.

Why external statistics and not just a `total_increasing` sensor: the
forecast is recomputed on every coordinator update and can revise
already-elapsed hours (new weather data arrives), which a monotonically
increasing sensor state can't represent — external statistics are upserted
by their `start` timestamp instead, so a revision simply overwrites that
hour's entry.
"""
from __future__ import annotations

from datetime import datetime, timezone

from homeassistant.components.recorder.models import StatisticData, StatisticMetaData
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    statistics_during_period,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import SolarForecastData

STATISTIC_NAME_PREFIX = "SolarPredict Forecast"


def statistic_id(entry: ConfigEntry) -> str:
    # Same character rules as an entity_id: lowercase only. Real ConfigEntry
    # ids (uuid4().hex) are already lowercase, but normalize explicitly
    # rather than relying on that — test doubles and future HA versions
    # aren't guaranteed to match.
    return f"{DOMAIN}:{entry.entry_id.lower()}_energy_forecast"


# statistics_during_period's `start_time` is required (not Optional) and is
# used directly in the query, so "no lower bound" has to be a real early
# datetime rather than None — the epoch predates any real HA statistics.
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


async def _sum_before(hass: HomeAssistant, stat_id: str, before: datetime) -> float:
    """Look up the running sum just before `before`, to anchor this update's
    sum onto whatever was already recorded prior to the window we're about
    to (re)publish. Defaults to 0.0 for a never-published statistic."""
    result = await hass.async_add_executor_job(
        lambda: statistics_during_period(
            hass, _EPOCH, before, {stat_id}, "hour", None, {"sum"}
        )
    )
    rows = result.get(stat_id, [])
    return rows[-1]["sum"] if rows else 0.0


async def async_publish_forecast_statistics(
    hass: HomeAssistant, entry: ConfigEntry, data: SolarForecastData
) -> None:
    """Push the current hourly expected-energy forecast as external statistics."""
    points = sorted(data.points, key=lambda p: p.timestamp)
    if len(points) < 2:
        return

    stat_id = statistic_id(entry)
    running_sum = await _sum_before(hass, stat_id, points[0].timestamp)

    stats: list[StatisticData] = []
    for a, b in zip(points, points[1:]):
        hours = (b.timestamp - a.timestamp).total_seconds() / 3600
        energy_kwh = hours * (a.expected_kw + b.expected_kw) / 2
        running_sum += energy_kwh
        stats.append(StatisticData(start=a.timestamp, state=energy_kwh, sum=running_sum))

    metadata = StatisticMetaData(
        has_mean=False,
        has_sum=True,
        name=f"{STATISTIC_NAME_PREFIX}: {entry.title}",
        source=DOMAIN,
        statistic_id=stat_id,
        unit_of_measurement="kWh",
    )
    async_add_external_statistics(hass, metadata, stats)
