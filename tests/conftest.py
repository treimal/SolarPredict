"""Shared pytest configuration.

Only tests that actually need a simulated HA core (config flow, sensor
setup) pull this plugin in; the pure `forecast/`/`weather` unit tests run
fine without it too, since they never import `homeassistant`.
"""
pytest_plugins = "pytest_homeassistant_custom_component"
