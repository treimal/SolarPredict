"""Unit tests for the weather clients (pure parsing/math, no network, no HA)."""
from __future__ import annotations

from custom_components.solarpredict.weather.ha_weather import (
    cloud_cover_to_clear_sky_index,
)
from custom_components.solarpredict.weather.open_meteo import parse_forecast_response


def test_cloud_cover_zero_is_full_clear_sky():
    assert cloud_cover_to_clear_sky_index(0.0) == 1.0


def test_cloud_cover_full_overcast_strongly_attenuates():
    index = cloud_cover_to_clear_sky_index(100.0)
    assert 0.0 <= index < 0.3


def test_cloud_cover_monotonically_decreasing():
    values = [cloud_cover_to_clear_sky_index(p) for p in (0, 25, 50, 75, 100)]
    assert values == sorted(values, reverse=True)


def test_parse_forecast_response_multi_model_reads_suffixed_keys():
    payload = {
        "hourly": {
            "time": ["2026-06-21T10:00", "2026-06-21T11:00"],
            "shortwave_radiation_icon_seamless": [400.0, 600.0],
            "temperature_2m_icon_seamless": [18.0, 20.0],
            "cloud_cover_icon_seamless": [30.0, 10.0],
            "shortwave_radiation_gfs_seamless": [350.0, 550.0],
            "temperature_2m_gfs_seamless": [17.0, 19.0],
            "cloud_cover_gfs_seamless": [40.0, 20.0],
        }
    }
    result = parse_forecast_response(payload, models=["icon_seamless", "gfs_seamless"])

    assert set(result.models) == {"icon_seamless", "gfs_seamless"}
    icon = result.models["icon_seamless"]
    assert len(icon) == 2
    assert icon[0].ghi == 400.0
    assert icon[0].temperature_c == 18.0
    assert icon[0].cloud_cover_pct == 30.0
    assert icon[0].timestamp.tzinfo is not None


def test_parse_forecast_response_single_model_reads_unsuffixed_keys():
    payload = {
        "hourly": {
            "time": ["2026-06-21T10:00"],
            "shortwave_radiation": [500.0],
            "temperature_2m": [19.0],
            "cloud_cover": [15.0],
        }
    }
    result = parse_forecast_response(payload, models=["icon_seamless"])

    assert list(result.models) == ["icon_seamless"]
    assert result.models["icon_seamless"][0].ghi == 500.0


def test_parse_forecast_response_skips_missing_model():
    payload = {
        "hourly": {
            "time": ["2026-06-21T10:00"],
            "shortwave_radiation_icon_seamless": [500.0],
            "temperature_2m_icon_seamless": [19.0],
            "cloud_cover_icon_seamless": [15.0],
            # gfs_seamless variables absent entirely
        }
    }
    result = parse_forecast_response(payload, models=["icon_seamless", "gfs_seamless"])

    assert set(result.models) == {"icon_seamless"}
