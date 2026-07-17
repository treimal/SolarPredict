"""Clear-sky irradiance model.

Uses Haurwitz rather than Ineichen: Ineichen needs a Linke-turbidity lookup
table (an external dataset), which would break the "pure, self-contained
model" this engine is built around. Haurwitz only needs the solar zenith
angle and is still a standard reference model.
"""
from __future__ import annotations

import math

from .solar_position import SolarPosition


def haurwitz_ghi(position: SolarPosition) -> float:
    """Clear-sky global horizontal irradiance (W/m^2) via the Haurwitz model."""
    cos_zenith = position.cos_zenith
    if cos_zenith <= 0:
        return 0.0
    return max(0.0, 1098.0 * cos_zenith * math.exp(-0.059 / cos_zenith))
