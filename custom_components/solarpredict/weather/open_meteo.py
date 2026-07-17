"""Open-Meteo weather client: multi-model radiation forecast.

Free, no API key. When `models` contains more than one entry, Open-Meteo
suffixes each hourly variable with the model id (e.g.
`shortwave_radiation_icon_seamless`), so every model's series can be read out
independently — that per-model spread is what feeds the ensemble min/max in
`forecast.ensemble`.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Sequence

import aiohttp

API_URL = "https://api.open-meteo.com/v1/forecast"

DEFAULT_MODELS: tuple[str, ...] = (
    "icon_seamless",
    "gfs_seamless",
    "ecmwf_ifs025",
    "meteofrance_seamless",
)

_HOURLY_VARIABLES: tuple[str, ...] = (
    "shortwave_radiation",
    "temperature_2m",
    "cloud_cover",
)


@dataclass(frozen=True)
class HourlyWeather:
    """One hour's weather from one model run."""

    timestamp: datetime
    ghi: float  # shortwave_radiation, W/m^2
    temperature_c: float
    cloud_cover_pct: float


@dataclass(frozen=True)
class MultiModelForecast:
    """Per-model hourly series, keyed by model id. Models the upstream API
    didn't return data for (e.g. unsupported in this region) are omitted."""

    models: dict[str, list[HourlyWeather]]


async def fetch_multi_model_forecast(
    session: aiohttp.ClientSession,
    latitude: float,
    longitude: float,
    models: Sequence[str] = DEFAULT_MODELS,
    forecast_days: int = 2,
) -> MultiModelForecast:
    """Fetch hourly radiation/temperature/cloud-cover forecast for several
    independent weather models in a single request."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(_HOURLY_VARIABLES),
        "models": ",".join(models),
        "timezone": "UTC",
        "forecast_days": forecast_days,
    }

    async with session.get(API_URL, params=params) as response:
        response.raise_for_status()
        payload = await response.json()

    return parse_forecast_response(payload, models)


def parse_forecast_response(
    payload: dict[str, Any], models: Sequence[str]
) -> MultiModelForecast:
    """Pure parsing step, split out from the network call so it can be unit
    tested against a fixture payload without any I/O."""
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    suffixed = len(models) > 1

    per_model: dict[str, list[HourlyWeather]] = {}

    for model in models:
        suffix = f"_{model}" if suffixed else ""
        ghi_series = hourly.get(f"shortwave_radiation{suffix}")
        temp_series = hourly.get(f"temperature_2m{suffix}")
        cloud_series = hourly.get(f"cloud_cover{suffix}")

        if ghi_series is None or temp_series is None or cloud_series is None:
            continue

        series = [
            HourlyWeather(
                timestamp=datetime.fromisoformat(t).replace(tzinfo=timezone.utc),
                ghi=ghi_series[i] or 0.0,
                temperature_c=temp_series[i],
                cloud_cover_pct=cloud_series[i] or 0.0,
            )
            for i, t in enumerate(times)
            if i < len(ghi_series) and i < len(temp_series) and i < len(cloud_series)
        ]
        per_model[model] = series

    return MultiModelForecast(models=per_model)
