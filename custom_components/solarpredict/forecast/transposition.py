"""Decompose horizontal irradiance and transpose it onto a tilted PV plane.

Pipeline: GHI (horizontal) --Erbs--> DNI/DHI --isotropic transposition--> POA.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .solar_position import SolarPosition

SOLAR_CONSTANT_W_M2 = 1361.0


def extraterrestrial_ghi(position: SolarPosition, day_of_year: int) -> float:
    """Top-of-atmosphere horizontal irradiance (W/m^2), used as the Erbs
    clearness-index reference."""
    if position.cos_zenith <= 0:
        return 0.0
    eccentricity_correction = 1 + 0.033 * math.cos(2 * math.pi * day_of_year / 365)
    return SOLAR_CONSTANT_W_M2 * eccentricity_correction * position.cos_zenith


def erbs_decomposition(
    ghi: float, position: SolarPosition, day_of_year: int
) -> tuple[float, float]:
    """Split horizontal GHI into (DNI, DHI) in W/m^2 using the Erbs correlation."""
    if ghi <= 0 or position.cos_zenith <= 0:
        return 0.0, 0.0

    ghi_extra = extraterrestrial_ghi(position, day_of_year)
    if ghi_extra <= 0:
        return 0.0, 0.0

    kt = min(ghi / ghi_extra, 1.0)

    if kt <= 0.22:
        diffuse_fraction = 1 - 0.09 * kt
    elif kt <= 0.80:
        diffuse_fraction = (
            0.9511
            - 0.1604 * kt
            + 4.388 * kt**2
            - 16.638 * kt**3
            + 12.336 * kt**4
        )
    else:
        diffuse_fraction = 0.165

    diffuse_fraction = min(max(diffuse_fraction, 0.0), 1.0)
    dhi = diffuse_fraction * ghi
    dni = (ghi - dhi) / position.cos_zenith
    return max(dni, 0.0), max(dhi, 0.0)


@dataclass(frozen=True)
class PlaneOfArrayIrradiance:
    """Irradiance components on a tilted plane, in W/m^2."""

    direct: float
    sky_diffuse: float
    ground_diffuse: float

    @property
    def total(self) -> float:
        return self.direct + self.sky_diffuse + self.ground_diffuse


def angle_of_incidence(
    position: SolarPosition, tilt_deg: float, plane_azimuth_deg: float
) -> float:
    """Angle (degrees) between the sun and a tilted plane's normal."""
    zenith = math.radians(position.zenith_deg)
    tilt = math.radians(tilt_deg)
    delta_azimuth = math.radians(position.azimuth_deg - plane_azimuth_deg)

    cos_aoi = math.cos(zenith) * math.cos(tilt) + math.sin(zenith) * math.sin(
        tilt
    ) * math.cos(delta_azimuth)
    cos_aoi = min(max(cos_aoi, -1.0), 1.0)
    return math.degrees(math.acos(cos_aoi))


def transpose_to_plane(
    ghi: float,
    dni: float,
    dhi: float,
    position: SolarPosition,
    tilt_deg: float,
    plane_azimuth_deg: float,
    albedo: float = 0.2,
) -> PlaneOfArrayIrradiance:
    """Isotropic-sky transposition of horizontal irradiance onto a tilted plane.

    `plane_azimuth_deg` uses compass bearing (0=N, 90=E, 180=S, 270=W), matching
    `SolarPosition.azimuth_deg`.
    """
    if position.cos_zenith <= 0:
        return PlaneOfArrayIrradiance(0.0, 0.0, 0.0)

    tilt = math.radians(tilt_deg)
    aoi_deg = angle_of_incidence(position, tilt_deg, plane_azimuth_deg)
    cos_aoi = math.cos(math.radians(aoi_deg))

    direct = max(dni * cos_aoi, 0.0)
    sky_diffuse = dhi * (1 + math.cos(tilt)) / 2
    ground_diffuse = ghi * albedo * (1 - math.cos(tilt)) / 2

    return PlaneOfArrayIrradiance(direct, sky_diffuse, ground_diffuse)
