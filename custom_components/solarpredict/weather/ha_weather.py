"""Fallback weather source: derive a clear-sky attenuation factor from a
configured HA `weather.*` entity's cloud cover, when Open-Meteo is
unreachable or intentionally disabled.

This only ever yields a single "model" series — the ensemble spread
degrades to zero and the clear-sky estimate becomes the sole upper bound
(see `forecast.ensemble.combine_ensemble`).
"""
from __future__ import annotations


def cloud_cover_to_clear_sky_index(cloud_cover_pct: float) -> float:
    """Empirical attenuation factor (0..1) applied to clear-sky GHI, from
    cloud cover percentage (Kasten/Czeplak-style approximation)."""
    fraction = max(0.0, min(cloud_cover_pct, 100.0)) / 100.0
    return max(0.0, 1 - 0.75 * fraction**3.4)
