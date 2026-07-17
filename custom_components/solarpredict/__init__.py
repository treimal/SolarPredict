"""The SolarPredict integration.

Note: no top-level `homeassistant` imports here. That keeps
`custom_components.solarpredict.forecast` importable (and unit-testable)
without a Home Assistant installation present — only these two entry-point
functions need HA at all, so their imports are deferred into the function
bodies.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from .const import (
    CONF_ALBEDO,
    CONF_ARRAY_NAME,
    CONF_ARRAYS,
    CONF_AZIMUTH,
    CONF_NOCT,
    CONF_PEAK_POWER_KW,
    CONF_SYSTEM_LOSS,
    CONF_TEMP_COEFFICIENT,
    CONF_TILT,
    DOMAIN,
    PLATFORMS,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


def _build_pv_system(entry: "ConfigEntry"):
    from .forecast.pv_system import PVArray, PVSystem

    arrays = tuple(
        PVArray(
            name=array[CONF_ARRAY_NAME],
            peak_power_kw=array[CONF_PEAK_POWER_KW],
            tilt_deg=array[CONF_TILT],
            azimuth_deg=array[CONF_AZIMUTH],
            temperature_coefficient=array[CONF_TEMP_COEFFICIENT],
            noct_celsius=array[CONF_NOCT],
            system_loss_factor=array[CONF_SYSTEM_LOSS],
            albedo=array[CONF_ALBEDO],
        )
        for array in entry.data[CONF_ARRAYS]
    )
    return PVSystem(arrays=arrays)


async def async_setup_entry(hass: "HomeAssistant", entry: "ConfigEntry") -> bool:
    """Set up SolarPredict from a config entry."""
    from homeassistant.const import CONF_ELEVATION, CONF_LATITUDE, CONF_LONGITUDE

    from .coordinator import SolarPredictCoordinator

    coordinator = SolarPredictCoordinator(
        hass,
        latitude=entry.data[CONF_LATITUDE],
        longitude=entry.data[CONF_LONGITUDE],
        elevation=entry.data[CONF_ELEVATION],
        pv_system=_build_pv_system(entry),
    )
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    _register_statistics_publisher(hass, entry, coordinator)

    from .frontend import async_register_frontend

    await async_register_frontend(hass)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _register_statistics_publisher(hass: "HomeAssistant", entry: "ConfigEntry", coordinator) -> None:
    """Push forecast data into long-term statistics on every update, but only
    if the `recorder` integration is actually loaded — statistics are an
    enhancement, not a hard requirement for the rest of the integration."""
    if "recorder" not in hass.config.components:
        return

    from .statistics import async_publish_forecast_statistics

    def _publish() -> None:
        hass.async_create_task(
            async_publish_forecast_statistics(hass, entry, coordinator.data)
        )

    _publish()
    entry.async_on_unload(coordinator.async_add_listener(_publish))


async def async_unload_entry(hass: "HomeAssistant", entry: "ConfigEntry") -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unloaded
