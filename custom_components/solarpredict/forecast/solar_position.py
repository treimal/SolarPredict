"""Sun position (elevation/azimuth) for a location and instant in time.

Delegates the astronomy to `astral` (small, pure-Python, already a proven
dependency in the Home Assistant ecosystem) rather than reimplementing solar
ephemeris math. Everything built on top of this (clear-sky, transposition,
PV output) is our own model.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

from astral import Observer
from astral.sun import azimuth as _astral_azimuth
from astral.sun import elevation as _astral_elevation


@dataclass(frozen=True)
class SolarPosition:
    """Sun position at one instant, in degrees."""

    elevation_deg: float
    azimuth_deg: float

    @property
    def zenith_deg(self) -> float:
        return 90.0 - self.elevation_deg

    @property
    def cos_zenith(self) -> float:
        """Cosine of the zenith angle; <= 0 means the sun is below the horizon."""
        return math.cos(math.radians(self.zenith_deg))


def solar_position(observer: Observer, when: datetime) -> SolarPosition:
    """Sun elevation/azimuth for a location at a specific instant.

    `when` must be timezone-aware (UTC recommended) — astral requires it.
    """
    return SolarPosition(
        elevation_deg=_astral_elevation(observer, when),
        azimuth_deg=_astral_azimuth(observer, when),
    )
