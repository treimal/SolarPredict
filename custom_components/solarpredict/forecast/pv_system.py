"""PV system model: turns plane-of-array irradiance into electrical power.

Supports combining multiple sub-arrays (different roof faces/orientations)
into one system. `calibration_factor` is kept as a separate runtime
multiplier (not baked into `PVArray`) so a future auto-calibration feature
can adjust it without touching the static per-array configuration.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .solar_position import SolarPosition
from .transposition import erbs_decomposition, transpose_to_plane


@dataclass(frozen=True)
class PVArray:
    """One physical sub-array of a PV system (e.g. one roof face)."""

    name: str
    peak_power_kw: float
    tilt_deg: float
    azimuth_deg: float  # compass bearing: 0=N, 90=E, 180=S, 270=W
    temperature_coefficient: float = -0.0035  # fraction per °C above 25°C
    noct_celsius: float = 45.0
    system_loss_factor: float = 0.14  # wiring/soiling/mismatch, 0..1
    albedo: float = 0.2


@dataclass(frozen=True)
class PVSystem:
    """A full PV installation made up of one or more arrays."""

    arrays: tuple[PVArray, ...] = field(default_factory=tuple)

    @property
    def total_peak_power_kw(self) -> float:
        return sum(a.peak_power_kw for a in self.arrays)


def cell_temperature_c(
    ambient_temp_c: float, poa_irradiance: float, noct_celsius: float
) -> float:
    """Module cell temperature via the simplified NOCT model."""
    return ambient_temp_c + (noct_celsius - 20.0) / 800.0 * poa_irradiance


def array_dc_power_kw(
    array: PVArray, poa_irradiance: float, ambient_temp_c: float
) -> float:
    """DC power output of one array in kW, given POA irradiance (W/m^2)."""
    if poa_irradiance <= 0:
        return 0.0

    t_cell = cell_temperature_c(ambient_temp_c, poa_irradiance, array.noct_celsius)
    temp_derate = 1 + array.temperature_coefficient * (t_cell - 25.0)
    loss_derate = 1 - array.system_loss_factor

    power_kw = (
        array.peak_power_kw * (poa_irradiance / 1000.0) * temp_derate * loss_derate
    )
    return max(power_kw, 0.0)


def system_dc_power_kw(
    system: PVSystem,
    position: SolarPosition,
    ghi: float,
    ambient_temp_c: float,
    day_of_year: int,
    calibration_factor: float = 1.0,
) -> float:
    """Aggregate DC power (kW) of all arrays for one timestep.

    `ghi` (W/m^2) is decomposed into DNI/DHI once and transposed per array,
    since each array can have its own tilt/azimuth. Output is clipped at the
    system's total nameplate power as a simplified stand-in for inverter
    clipping.
    """
    if not system.arrays:
        return 0.0

    dni, dhi = erbs_decomposition(ghi, position, day_of_year)

    total_kw = 0.0
    for array in system.arrays:
        poa = transpose_to_plane(
            ghi=ghi,
            dni=dni,
            dhi=dhi,
            position=position,
            tilt_deg=array.tilt_deg,
            plane_azimuth_deg=array.azimuth_deg,
            albedo=array.albedo,
        )
        total_kw += array_dc_power_kw(array, poa.total, ambient_temp_c)

    total_kw *= calibration_factor
    return min(max(total_kw, 0.0), system.total_peak_power_kw)
