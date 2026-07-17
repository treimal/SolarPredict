"""Combine several weather-model power estimates plus the clear-sky ceiling
into one (expected, min, max) forecast point.

Min/max comes from the spread across independently-run weather models
(fetched upstream, e.g. via Open-Meteo's multi-model API) rather than an
arbitrary safety margin. The clear-sky estimate acts as the physical ceiling
and as a fallback when no weather-model data is available at all.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import datetime
from typing import Sequence


@dataclass(frozen=True)
class ForecastPoint:
    """One timestamped (expected, min, max) power estimate, in kW."""

    timestamp: datetime
    expected_kw: float
    min_kw: float
    max_kw: float


def combine_ensemble(
    timestamp: datetime,
    model_power_kw: Sequence[float],
    clearsky_power_kw: float,
) -> ForecastPoint:
    """Combine per-model power estimates and the clear-sky ceiling into one point.

    `model_power_kw` must contain at least one value (use a single-element
    sequence — e.g. from a plain HA weather entity's cloud cover — when only
    one weather source is configured; the ensemble spread degrades to zero
    and the clear-sky value becomes the sole upper bound).
    """
    if not model_power_kw:
        raise ValueError("model_power_kw must not be empty")

    expected = statistics.median(model_power_kw)
    lower = min(model_power_kw)
    upper = max(max(model_power_kw), clearsky_power_kw, expected)

    return ForecastPoint(
        timestamp=timestamp,
        expected_kw=min(expected, upper),
        min_kw=min(lower, upper),
        max_kw=upper,
    )
