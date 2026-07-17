"""DataUpdateCoordinator: turns weather forecasts into a SolarPredict power
forecast, using the pure-Python engine in `forecast/`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import aiohttp
from astral import Observer
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .forecast.clearsky import haurwitz_ghi
from .forecast.ensemble import ForecastPoint, combine_ensemble
from .forecast.pv_system import PVSystem, system_dc_power_kw
from .forecast.solar_position import solar_position
from .weather.open_meteo import DEFAULT_MODELS, MultiModelForecast, fetch_multi_model_forecast

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(minutes=30)


def _trapezoidal_kwh(points: list[ForecastPoint], value) -> float:
    """Integrate an hourly power series (kW) into energy (kWh)."""
    energy = 0.0
    for a, b in zip(points, points[1:]):
        hours = (b.timestamp - a.timestamp).total_seconds() / 3600
        energy += hours * (value(a) + value(b)) / 2
    return energy


@dataclass(frozen=True)
class SolarForecastData:
    """Result of one coordinator update: the hourly today+tomorrow curve,
    plus the scalar summaries sensors read from."""

    points: list[ForecastPoint]
    calibration_factor: float

    def points_for_day(self, day: date) -> list[ForecastPoint]:
        return sorted(
            (p for p in self.points if p.timestamp.date() == day),
            key=lambda p: p.timestamp,
        )

    def energy_kwh(self, day: date) -> tuple[float, float, float]:
        """(expected, min, max) daily energy in kWh."""
        day_points = self.points_for_day(day)
        if len(day_points) < 2:
            return 0.0, 0.0, 0.0
        return (
            _trapezoidal_kwh(day_points, lambda p: p.expected_kw),
            _trapezoidal_kwh(day_points, lambda p: p.min_kw),
            _trapezoidal_kwh(day_points, lambda p: p.max_kw),
        )

    def current_point(self, now: datetime) -> ForecastPoint | None:
        upcoming = [p for p in self.points if p.timestamp >= now]
        return min(upcoming, key=lambda p: p.timestamp) if upcoming else None


class SolarPredictCoordinator(DataUpdateCoordinator[SolarForecastData]):
    """Fetches weather data and computes the solar power forecast."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        latitude: float,
        longitude: float,
        elevation: float,
        pv_system: PVSystem,
        calibration_factor: float = 1.0,
        models: tuple[str, ...] = DEFAULT_MODELS,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name="solarpredict",
            update_interval=UPDATE_INTERVAL,
        )
        self._observer = Observer(latitude=latitude, longitude=longitude, elevation=elevation)
        self.pv_system = pv_system
        # Runtime-adjustable (not config-time-only) so a future auto-calibration
        # feature can nudge this without a config entry reload.
        self.calibration_factor = calibration_factor
        self._models = models

    async def _async_update_data(self) -> SolarForecastData:
        session = async_get_clientsession(self.hass)
        try:
            weather = await fetch_multi_model_forecast(
                session,
                latitude=self._observer.latitude,
                longitude=self._observer.longitude,
                models=self._models,
            )
        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Open-Meteo request failed: {err}") from err

        if not weather.models:
            raise UpdateFailed("Open-Meteo returned no usable model data")

        points = self._compute_points(weather)
        if not points:
            raise UpdateFailed("Forecast computation produced no data points")

        return SolarForecastData(points=points, calibration_factor=self.calibration_factor)

    def _compute_points(self, weather: MultiModelForecast) -> list[ForecastPoint]:
        # All models share the same timeline; use any one series for the hours.
        reference_series = next(iter(weather.models.values()))
        points: list[ForecastPoint] = []

        for i, ref_hour in enumerate(reference_series):
            when = ref_hour.timestamp
            position = solar_position(self._observer, when)
            day_of_year = when.timetuple().tm_yday

            clearsky_ghi = haurwitz_ghi(position)
            clearsky_kw = system_dc_power_kw(
                self.pv_system,
                position,
                clearsky_ghi,
                ambient_temp_c=ref_hour.temperature_c,
                day_of_year=day_of_year,
                calibration_factor=self.calibration_factor,
            )

            model_kw: list[float] = []
            for series in weather.models.values():
                if i >= len(series):
                    continue
                hour = series[i]
                model_kw.append(
                    system_dc_power_kw(
                        self.pv_system,
                        position,
                        hour.ghi,
                        ambient_temp_c=hour.temperature_c,
                        day_of_year=day_of_year,
                        calibration_factor=self.calibration_factor,
                    )
                )

            if not model_kw:
                continue

            points.append(combine_ensemble(when, model_kw, clearsky_kw))

        return points
