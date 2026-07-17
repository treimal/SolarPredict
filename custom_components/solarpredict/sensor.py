"""Sensor platform for SolarPredict."""
from __future__ import annotations

from datetime import date, timedelta

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import SolarForecastData, SolarPredictCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up SolarPredict sensors from a config entry."""
    coordinator: SolarPredictCoordinator = hass.data[DOMAIN][entry.entry_id]

    async_add_entities(
        [
            SolarPredictCurrentPowerSensor(coordinator, entry),
            SolarPredictDailyEnergySensor(coordinator, entry, day_offset=0),
            SolarPredictDailyEnergySensor(coordinator, entry, day_offset=1),
            SolarPredictForecastSensor(coordinator, entry),
        ]
    )


class SolarPredictEntity(CoordinatorEntity[SolarPredictCoordinator]):
    """Common device grouping for all SolarPredict entities of one entry."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SolarPredictCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="SolarPredict",
            model="Solar forecast",
        )


class SolarPredictCurrentPowerSensor(SolarPredictEntity, SensorEntity):
    """Currently expected solar power (nearest upcoming forecast hour)."""

    _attr_translation_key = "current_power"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "kW"

    def __init__(self, coordinator: SolarPredictCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_current_power"

    @property
    def native_value(self) -> float | None:
        data: SolarForecastData = self.coordinator.data
        point = data.current_point(dt_util.utcnow())
        return round(point.expected_kw, 3) if point else None

    @property
    def extra_state_attributes(self) -> dict[str, float]:
        data: SolarForecastData = self.coordinator.data
        point = data.current_point(dt_util.utcnow())
        if point is None:
            return {}
        return {"min_kw": round(point.min_kw, 3), "max_kw": round(point.max_kw, 3)}


class SolarPredictDailyEnergySensor(SolarPredictEntity, SensorEntity):
    """Expected total energy yield for today or tomorrow.

    No state_class: HA disallows SensorStateClass.MEASUREMENT together with
    SensorDeviceClass.ENERGY (only total/total_increasing/None are valid),
    and a totalizing class would be wrong here anyway — this is a
    re-estimated forecast snapshot on every update, not a monotonically
    increasing meter reading. Feeding the Energy dashboard is handled
    separately via long-term statistics (Phase 2e), not through this state.
    """

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = "kWh"

    def __init__(
        self, coordinator: SolarPredictCoordinator, entry: ConfigEntry, day_offset: int
    ) -> None:
        super().__init__(coordinator, entry)
        self._day_offset = day_offset
        self._attr_translation_key = "energy_today" if day_offset == 0 else "energy_tomorrow"
        self._attr_unique_id = f"{entry.entry_id}_energy_day{day_offset}"

    def _target_day(self) -> date:
        return dt_util.utcnow().date() + timedelta(days=self._day_offset)

    @property
    def native_value(self) -> float | None:
        data: SolarForecastData = self.coordinator.data
        expected, _min, _max = data.energy_kwh(self._target_day())
        return round(expected, 2)

    @property
    def extra_state_attributes(self) -> dict[str, float]:
        data: SolarForecastData = self.coordinator.data
        expected, energy_min, energy_max = data.energy_kwh(self._target_day())
        return {
            "energy_min_kwh": round(energy_min, 2),
            "energy_max_kwh": round(energy_max, 2),
            "energy_expected_kwh": round(expected, 2),
        }


class SolarPredictForecastSensor(SolarPredictEntity, SensorEntity):
    """Carries the full hourly today+tomorrow curve as an attribute, for the
    dashboard card to render."""

    _attr_translation_key = "forecast"
    _attr_entity_registry_enabled_default = True

    def __init__(self, coordinator: SolarPredictCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_forecast"

    @property
    def native_value(self) -> str:
        return dt_util.utcnow().isoformat()

    @property
    def extra_state_attributes(self) -> dict[str, list[dict[str, float | str]]]:
        data: SolarForecastData = self.coordinator.data
        return {
            "forecast": [
                {
                    "time": point.timestamp.isoformat(),
                    "expected_kw": round(point.expected_kw, 3),
                    "min_kw": round(point.min_kw, 3),
                    "max_kw": round(point.max_kw, 3),
                }
                for point in sorted(data.points, key=lambda p: p.timestamp)
            ]
        }
