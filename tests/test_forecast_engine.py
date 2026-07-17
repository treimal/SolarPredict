"""Unit tests for the pure-Python forecast engine (no HA involved)."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from astral import Observer

from custom_components.solarpredict.forecast.clearsky import haurwitz_ghi
from custom_components.solarpredict.forecast.ensemble import combine_ensemble
from custom_components.solarpredict.forecast.pv_system import (
    PVArray,
    PVSystem,
    array_dc_power_kw,
    system_dc_power_kw,
)
from custom_components.solarpredict.forecast.solar_position import solar_position
from custom_components.solarpredict.forecast.transposition import (
    angle_of_incidence,
    erbs_decomposition,
    extraterrestrial_ghi,
    transpose_to_plane,
)

BERLIN = Observer(latitude=52.52, longitude=13.405, elevation=34)
NOON_SUMMER = datetime(2026, 6, 21, 11, 0, tzinfo=timezone.utc)  # ~13:00 local, near solar noon
MIDNIGHT = datetime(2026, 6, 21, 23, 0, tzinfo=timezone.utc)


def test_solar_position_sun_above_horizon_at_summer_noon():
    pos = solar_position(BERLIN, NOON_SUMMER)
    assert pos.elevation_deg > 45
    assert 0 <= pos.azimuth_deg < 360
    assert pos.cos_zenith > 0


def test_solar_position_sun_below_horizon_at_night():
    pos = solar_position(BERLIN, MIDNIGHT)
    assert pos.elevation_deg < 0
    assert pos.cos_zenith <= 0


def test_haurwitz_ghi_zero_at_night():
    pos = solar_position(BERLIN, MIDNIGHT)
    assert haurwitz_ghi(pos) == 0.0


def test_haurwitz_ghi_plausible_at_summer_noon():
    pos = solar_position(BERLIN, NOON_SUMMER)
    ghi = haurwitz_ghi(pos)
    # Clear-sky GHI near solar noon in summer should be in a realistic band.
    assert 700 < ghi < 1100


def test_erbs_decomposition_zero_ghi_returns_zero():
    pos = solar_position(BERLIN, NOON_SUMMER)
    dni, dhi = erbs_decomposition(0.0, pos, day_of_year=172)
    assert dni == 0.0
    assert dhi == 0.0


def test_erbs_decomposition_clear_sky_is_mostly_direct():
    pos = solar_position(BERLIN, NOON_SUMMER)
    ghi = haurwitz_ghi(pos)
    dni, dhi = erbs_decomposition(ghi, pos, day_of_year=172)
    # Under a clear sky, the beam (direct) component should dominate.
    assert dni > 0
    assert dhi > 0
    assert dni * pos.cos_zenith > dhi


def test_extraterrestrial_ghi_exceeds_surface_clear_sky_ghi():
    pos = solar_position(BERLIN, NOON_SUMMER)
    assert extraterrestrial_ghi(pos, day_of_year=172) > haurwitz_ghi(pos)


def test_angle_of_incidence_zero_for_sun_facing_perpendicular_plane():
    # A plane tilted to zenith angle and pointed straight at the sun's
    # azimuth should have ~0 deg angle of incidence.
    pos = solar_position(BERLIN, NOON_SUMMER)
    aoi = angle_of_incidence(pos, tilt_deg=pos.zenith_deg, plane_azimuth_deg=pos.azimuth_deg)
    assert aoi == pytest.approx(0.0, abs=1e-6)


def test_transpose_to_plane_south_tilted_receives_more_than_flat_in_morning():
    morning = datetime(2026, 6, 21, 6, 0, tzinfo=timezone.utc)
    pos = solar_position(BERLIN, morning)
    ghi = haurwitz_ghi(pos)
    dni, dhi = erbs_decomposition(ghi, pos, day_of_year=172)

    flat = transpose_to_plane(ghi, dni, dhi, pos, tilt_deg=0, plane_azimuth_deg=180)
    east_tilted = transpose_to_plane(ghi, dni, dhi, pos, tilt_deg=35, plane_azimuth_deg=90)

    assert east_tilted.total > flat.total


def test_array_dc_power_zero_when_dark():
    array = PVArray(name="south", peak_power_kw=5.0, tilt_deg=35, azimuth_deg=180)
    assert array_dc_power_kw(array, poa_irradiance=0.0, ambient_temp_c=15.0) == 0.0


def test_array_dc_power_below_nameplate_under_stc_like_conditions():
    array = PVArray(name="south", peak_power_kw=5.0, tilt_deg=35, azimuth_deg=180)
    power = array_dc_power_kw(array, poa_irradiance=1000.0, ambient_temp_c=25.0)
    # At 1000 W/m^2 and 25°C ambient, losses still apply, so power < nameplate.
    assert 0 < power < 5.0


def test_system_dc_power_multi_array_exceeds_single_array():
    pos = solar_position(BERLIN, NOON_SUMMER)
    ghi = haurwitz_ghi(pos)

    east = PVArray(name="east", peak_power_kw=3.0, tilt_deg=30, azimuth_deg=90)
    west = PVArray(name="west", peak_power_kw=3.0, tilt_deg=30, azimuth_deg=270)

    single = PVSystem(arrays=(east,))
    combined = PVSystem(arrays=(east, west))

    single_power = system_dc_power_kw(single, pos, ghi, ambient_temp_c=20.0, day_of_year=172)
    combined_power = system_dc_power_kw(
        combined, pos, ghi, ambient_temp_c=20.0, day_of_year=172
    )

    assert combined_power > single_power
    assert combined_power <= combined.total_peak_power_kw


def test_system_dc_power_respects_nameplate_clipping():
    pos = solar_position(BERLIN, NOON_SUMMER)
    array = PVArray(name="south", peak_power_kw=1.0, tilt_deg=0, azimuth_deg=180)
    system = PVSystem(arrays=(array,))

    # Force a very high calibration factor to check the clip, not the physics.
    power = system_dc_power_kw(
        system, pos, ghi=1200.0, ambient_temp_c=25.0, day_of_year=172,
        calibration_factor=10.0,
    )
    assert power == pytest.approx(system.total_peak_power_kw)


def test_system_dc_power_empty_system_is_zero():
    pos = solar_position(BERLIN, NOON_SUMMER)
    assert system_dc_power_kw(PVSystem(), pos, ghi=800.0, ambient_temp_c=20.0, day_of_year=172) == 0.0


def test_combine_ensemble_expected_is_median_and_bounds_are_respected():
    ts = NOON_SUMMER
    point = combine_ensemble(ts, model_power_kw=[2.0, 3.0, 5.0], clearsky_power_kw=6.0)
    assert point.expected_kw == 3.0
    assert point.min_kw == 2.0
    assert point.max_kw == 6.0


def test_combine_ensemble_single_model_degrades_gracefully():
    point = combine_ensemble(NOON_SUMMER, model_power_kw=[4.0], clearsky_power_kw=5.0)
    assert point.expected_kw == 4.0
    assert point.min_kw == 4.0
    assert point.max_kw == 5.0


def test_combine_ensemble_rejects_empty_models():
    with pytest.raises(ValueError):
        combine_ensemble(NOON_SUMMER, model_power_kw=[], clearsky_power_kw=5.0)
