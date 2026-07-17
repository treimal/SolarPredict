"""Integration tests for the SolarPredict config flow, run against a
simulated HA core via pytest-homeassistant-custom-component."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_ELEVATION, CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.data_entry_flow import FlowResultType

from custom_components.solarpredict.const import CONF_ARRAYS, DOMAIN

ARRAY_INPUT = {
    "array_name": "South",
    "peak_power_kw": 5.0,
    "tilt_deg": 35,
    "azimuth_deg": 180,
    "temperature_coefficient": -0.0035,
    "noct_celsius": 45,
    "system_loss_factor": 0.14,
    "albedo": 0.2,
}


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def _stub_entry_setup():
    """Creating a config entry through the real flow manager also triggers
    its background setup (unlike MockConfigEntry.add_to_hass) — coordinator,
    network call, frontend registration, the works. These tests are only
    about the flow's own steps/validation/output, so stub the whole
    async_setup_entry out rather than mocking each of its dependencies."""
    with patch(
        "custom_components.solarpredict.async_setup_entry",
        new=AsyncMock(return_value=True),
    ):
        yield


async def test_single_array_flow_creates_entry(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NAME: "Test PV",
            CONF_LATITUDE: 52.5,
            CONF_LONGITUDE: 13.4,
            CONF_ELEVATION: 34,
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "array"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**ARRAY_INPUT, "add_another_array": False}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Test PV"
    assert len(result["data"][CONF_ARRAYS]) == 1
    assert result["data"][CONF_ARRAYS][0]["array_name"] == "South"


async def test_multi_array_flow_loops_until_finished(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NAME: "Multi PV",
            CONF_LATITUDE: 52.5,
            CONF_LONGITUDE: 13.4,
            CONF_ELEVATION: 34,
        },
    )

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {**ARRAY_INPUT, "array_name": "East", "azimuth_deg": 90, "add_another_array": True},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "array"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {**ARRAY_INPUT, "array_name": "West", "azimuth_deg": 270, "add_another_array": False},
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    names = [a["array_name"] for a in result["data"][CONF_ARRAYS]]
    assert names == ["East", "West"]


async def test_duplicate_name_aborts(hass):
    first = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    first = await hass.config_entries.flow.async_configure(
        first["flow_id"],
        {CONF_NAME: "Dup PV", CONF_LATITUDE: 52.5, CONF_LONGITUDE: 13.4, CONF_ELEVATION: 34},
    )
    first = await hass.config_entries.flow.async_configure(
        first["flow_id"], {**ARRAY_INPUT, "add_another_array": False}
    )
    await hass.async_block_till_done()
    assert first["type"] is FlowResultType.CREATE_ENTRY

    second = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    second = await hass.config_entries.flow.async_configure(
        second["flow_id"],
        {CONF_NAME: "Dup PV", CONF_LATITUDE: 52.5, CONF_LONGITUDE: 13.4, CONF_ELEVATION: 34},
    )
    assert second["type"] is FlowResultType.ABORT
    assert second["reason"] == "already_configured"
