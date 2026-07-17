"""Weather data sources feeding the forecast engine.

`open_meteo` is the primary source (free multi-model radiation forecast,
gives real ensemble spread). `ha_weather` is the degraded fallback used when
Open-Meteo is unreachable — a single HA `weather.*` entity's cloud cover,
turned into a clear-sky attenuation factor.
"""
