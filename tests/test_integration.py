"""End-to-end test: config entry -> coordinator -> sensors, against a
simulated HA core. The Open-Meteo HTTP call is mocked so this stays offline
and deterministic."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.solarpredict.const import DOMAIN
from custom_components.solarpredict.weather.open_meteo import HourlyWeather, MultiModelForecast

ENTRY_DATA = {
    "name": "Test PV",
    "latitude": 52.5,
    "longitude": 13.4,
    "elevation": 34,
    "arrays": [
        {
            "array_name": "South",
            "peak_power_kw": 5.0,
            "tilt_deg": 35,
            "azimuth_deg": 180,
            "temperature_coefficient": -0.0035,
            "noct_celsius": 45,
            "system_loss_factor": 0.14,
            "albedo": 0.2,
        }
    ],
}


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def expected_lingering_threads() -> bool:
    # A background daemon thread ("_run_safe_shutdown_loop") outlives the
    # test after a real config-entry setup runs a coordinator refresh —
    # this is HA-core/test-harness executor bootstrap noise, not anything
    # this integration spawns itself (no thread/executor use anywhere in
    # solarpredict's own code). This overrides the strict default (False)
    # for this module only, same mechanism HA core's own test suite uses
    # for tests with this kind of unavoidable lingering thread.
    return True


def _fake_forecast() -> MultiModelForecast:
    # Anchored to the real current time (not a fixed date) and spanning
    # -6h..+41h so "now" always falls inside the window regardless of when
    # the test actually runs, and both today's and tomorrow's UTC calendar
    # dates are covered either way.
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(
        hours=6
    )
    hours = range(48)

    def series(ghi_base: float, temp: float, cloud: float) -> list[HourlyWeather]:
        return [
            HourlyWeather(
                timestamp=start + timedelta(hours=h),
                ghi=max(0.0, ghi_base * (1 - abs((h % 24) - 13) / 8)),
                temperature_c=temp,
                cloud_cover_pct=cloud,
            )
            for h in hours
        ]

    return MultiModelForecast(
        models={
            "icon_seamless": series(800.0, 20.0, 20.0),
            "gfs_seamless": series(650.0, 19.0, 40.0),
        }
    )


async def test_setup_entry_creates_working_sensors(hass):
    entry = MockConfigEntry(domain=DOMAIN, title="Test PV", data=ENTRY_DATA)
    entry.add_to_hass(hass)

    with patch(
        "custom_components.solarpredict.coordinator.fetch_multi_model_forecast",
        new=AsyncMock(return_value=_fake_forecast()),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)

    def state_for(unique_id_suffix: str):
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_{unique_id_suffix}"
        )
        assert entity_id is not None, f"no entity registered for {unique_id_suffix}"
        state = hass.states.get(entity_id)
        assert state is not None
        return state

    power_state = state_for("current_power")
    assert float(power_state.state) >= 0.0

    today_state = state_for("energy_day0")
    assert float(today_state.state) >= 0.0
    assert "energy_min_kwh" in today_state.attributes
    assert "energy_max_kwh" in today_state.attributes
    assert today_state.attributes["energy_min_kwh"] <= today_state.attributes["energy_max_kwh"]

    tomorrow_state = state_for("energy_day1")
    assert float(tomorrow_state.state) >= 0.0

    forecast_state = state_for("forecast")
    curve = forecast_state.attributes["forecast"]
    assert len(curve) == 48
    for point in curve:
        assert point["min_kw"] <= point["expected_kw"] <= point["max_kw"]

    # Multi-array aggregation itself (combined output > any single array) is
    # covered by test_forecast_engine.py::test_system_dc_power_multi_array_exceeds_single_array
    # against the pure forecast engine directly — no need to duplicate that
    # here through a second live config entry.
