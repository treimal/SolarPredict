"""Config flow for SolarPredict.

Two-stage flow: location once, then one-or-more PV arrays collected in a
loop (`async_step_array` re-shows itself as long as "add another array" is
checked) so multi-orientation systems (e.g. east/west roof) are a first-class
setup path, not an afterthought bolted on via options later.
"""
from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_ELEVATION, CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_ADD_ANOTHER_ARRAY,
    CONF_ALBEDO,
    CONF_ARRAY_NAME,
    CONF_ARRAYS,
    CONF_AZIMUTH,
    CONF_NOCT,
    CONF_PEAK_POWER_KW,
    CONF_SYSTEM_LOSS,
    CONF_TEMP_COEFFICIENT,
    CONF_TILT,
    DEFAULT_ALBEDO,
    DEFAULT_NOCT_CELSIUS,
    DEFAULT_SYSTEM_LOSS,
    DEFAULT_TEMP_COEFFICIENT,
    DOMAIN,
)


def _array_schema(array_index: int) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_ARRAY_NAME, default=f"Array {array_index}"): str,
            vol.Required(CONF_PEAK_POWER_KW): vol.All(
                vol.Coerce(float), vol.Range(min=0.01, max=1000)
            ),
            vol.Required(CONF_TILT, default=35): vol.All(
                vol.Coerce(float), vol.Range(min=0, max=90)
            ),
            vol.Required(CONF_AZIMUTH, default=180): vol.All(
                vol.Coerce(float), vol.Range(min=0, max=360)
            ),
            vol.Optional(
                CONF_TEMP_COEFFICIENT, default=DEFAULT_TEMP_COEFFICIENT
            ): vol.All(vol.Coerce(float), vol.Range(min=-0.01, max=0)),
            vol.Optional(CONF_NOCT, default=DEFAULT_NOCT_CELSIUS): vol.All(
                vol.Coerce(float), vol.Range(min=20, max=60)
            ),
            vol.Optional(CONF_SYSTEM_LOSS, default=DEFAULT_SYSTEM_LOSS): vol.All(
                vol.Coerce(float), vol.Range(min=0, max=0.6)
            ),
            vol.Optional(CONF_ALBEDO, default=DEFAULT_ALBEDO): vol.All(
                vol.Coerce(float), vol.Range(min=0, max=1)
            ),
            vol.Required(CONF_ADD_ANOTHER_ARRAY, default=False): bool,
        }
    )


class SolarPredictConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for SolarPredict."""

    VERSION = 1

    def __init__(self) -> None:
        self._location_data: dict[str, object] = {}
        self._arrays: list[dict[str, object]] = []

    async def async_step_user(
        self, user_input: dict[str, object] | None = None
    ) -> FlowResult:
        """Step 1: name + location."""
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_NAME])
            self._abort_if_unique_id_configured()
            self._location_data = user_input
            return await self.async_step_array()

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default="SolarPredict"): str,
                vol.Required(
                    CONF_LATITUDE, default=self.hass.config.latitude
                ): vol.Coerce(float),
                vol.Required(
                    CONF_LONGITUDE, default=self.hass.config.longitude
                ): vol.Coerce(float),
                vol.Required(
                    CONF_ELEVATION, default=self.hass.config.elevation
                ): vol.Coerce(float),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_array(
        self, user_input: dict[str, object] | None = None
    ) -> FlowResult:
        """Step 2..N: one PV array per submission, looped while requested."""
        errors: dict[str, str] = {}

        if user_input is not None:
            add_another = user_input.pop(CONF_ADD_ANOTHER_ARRAY)
            self._arrays.append(user_input)

            if add_another:
                return self.async_show_form(
                    step_id="array",
                    data_schema=_array_schema(len(self._arrays) + 1),
                    errors=errors,
                )

            return self.async_create_entry(
                title=self._location_data[CONF_NAME],
                data={**self._location_data, CONF_ARRAYS: self._arrays},
            )

        return self.async_show_form(
            step_id="array",
            data_schema=_array_schema(len(self._arrays) + 1),
            errors=errors,
        )
