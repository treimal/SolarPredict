"""Serve the SolarPredict Lovelace card and auto-load it as a frontend
module, so users don't need a manual "Add resource" step in
Settings -> Dashboards -> Resources.
"""
from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

URL_BASE = "/solarpredict_static"
# Bump when solarpredict-card.js changes, to bust browser caching.
CARD_VERSION = "1"
CARD_URL = f"{URL_BASE}/solarpredict-card.js?v={CARD_VERSION}"

_REGISTERED_FLAG = "solarpredict_frontend_registered"


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Idempotently register the card's static path and auto-load it.

    No-ops if the `http`/frontend stack isn't loaded (e.g. minimal test
    harnesses, or an unusual headless setup) — the rest of the integration
    doesn't depend on the dashboard card being registered.
    """
    if hass.http is None:
        return
    if hass.data.get(_REGISTERED_FLAG):
        return
    hass.data[_REGISTERED_FLAG] = True

    www_dir = Path(__file__).parent / "www"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_BASE, str(www_dir), cache_headers=True)]
    )
    add_extra_js_url(hass, CARD_URL)
