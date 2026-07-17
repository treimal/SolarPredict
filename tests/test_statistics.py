"""Tests for the long-term statistics publisher, against a simulated HA core
+ recorder (via pytest-homeassistant-custom-component's `recorder_mock`)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from homeassistant.components.recorder.statistics import statistics_during_period
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.solarpredict.coordinator import SolarForecastData
from custom_components.solarpredict.forecast.ensemble import ForecastPoint
from custom_components.solarpredict.statistics import (
    async_publish_forecast_statistics,
    statistic_id,
)

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)

# No `enable_custom_integrations` fixture here on purpose: it depends on
# `hass`, and pulling it in (even just via an autouse wrapper) instantiates
# `hass` before `recorder_mock` gets to run — which trips recorder_mock's own
# "hass not set up yet" assertion. These tests call
# async_publish_forecast_statistics directly rather than loading the
# integration through hass.config_entries, so it isn't needed anyway.


def _forecast(base: datetime) -> SolarForecastData:
    points = [
        ForecastPoint(base + timedelta(hours=i), expected_kw=2.0, min_kw=1.0, max_kw=3.0)
        for i in range(4)
    ]
    return SolarForecastData(points=points, calibration_factor=1.0)


async def test_publish_creates_monotonic_sum(recorder_mock, hass):
    entry = MockConfigEntry(domain="solarpredict", title="Test PV", data={})
    entry.add_to_hass(hass)

    base = datetime(2026, 6, 21, 8, tzinfo=timezone.utc)
    await async_publish_forecast_statistics(hass, entry, _forecast(base))
    await async_wait_recording_done(hass)

    stat_id = statistic_id(entry)
    result = await hass.async_add_executor_job(
        lambda: statistics_during_period(
            hass, _EPOCH, None, {stat_id}, "hour", None, {"sum", "state"}
        )
    )
    rows = result[stat_id]
    assert len(rows) == 3  # 4 points -> 3 hourly intervals
    sums = [r["sum"] for r in rows]
    assert sums == sorted(sums)
    assert sums[-1] == pytest.approx(3 * 2.0)  # 3 hours at a constant 2 kW


async def test_publish_is_idempotent_on_rerun(recorder_mock, hass):
    entry = MockConfigEntry(domain="solarpredict", title="Test PV", data={})
    entry.add_to_hass(hass)

    base = datetime(2026, 6, 21, 8, tzinfo=timezone.utc)
    data = _forecast(base)
    await async_publish_forecast_statistics(hass, entry, data)
    await async_wait_recording_done(hass)
    await async_publish_forecast_statistics(hass, entry, data)
    await async_wait_recording_done(hass)

    stat_id = statistic_id(entry)
    result = await hass.async_add_executor_job(
        lambda: statistics_during_period(
            hass, _EPOCH, None, {stat_id}, "hour", None, {"sum"}
        )
    )
    rows = result[stat_id]
    # Re-publishing the identical window must not double the running sum.
    assert len(rows) == 3
    assert rows[-1]["sum"] == pytest.approx(3 * 2.0)
