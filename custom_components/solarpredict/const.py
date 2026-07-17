"""Constants for the SolarPredict integration.

No top-level `homeassistant` import — see the note in __init__.py: this
keeps the forecast engine importable without a HA installation present.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.const import Platform

DOMAIN = "solarpredict"

# Platform.SENSOR is a str-enum ("sensor"); using the plain string here keeps
# this module importable without a `homeassistant` install (see __init__.py).
PLATFORMS: "list[Platform]" = ["sensor"]

# Config entry keys. CONF_NAME/CONF_LATITUDE/CONF_LONGITUDE/CONF_ELEVATION are
# not redefined here — config_flow.py imports HA's own constants for those.
CONF_ARRAYS = "arrays"
CONF_ARRAY_NAME = "array_name"
CONF_PEAK_POWER_KW = "peak_power_kw"
CONF_TILT = "tilt_deg"
CONF_AZIMUTH = "azimuth_deg"
CONF_TEMP_COEFFICIENT = "temperature_coefficient"
CONF_NOCT = "noct_celsius"
CONF_SYSTEM_LOSS = "system_loss_factor"
CONF_ALBEDO = "albedo"
CONF_ADD_ANOTHER_ARRAY = "add_another_array"
CONF_CALIBRATION_FACTOR = "calibration_factor"

DEFAULT_TEMP_COEFFICIENT = -0.0035
DEFAULT_NOCT_CELSIUS = 45.0
DEFAULT_SYSTEM_LOSS = 0.14
DEFAULT_ALBEDO = 0.2
