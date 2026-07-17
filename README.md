# SolarPredict

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A Home Assistant custom integration that computes a next-day (and today) solar
power forecast from a transparent, self-contained math model — not a
black-box third-party API. It combines your own clear-sky calculation with a
free multi-model weather forecast to produce an expected power curve plus a
statistically grounded min/max band, supports combining multiple PV
sub-arrays (e.g. east/west roof faces) into one system, and ships a Lovelace
dashboard card to visualize it.

> **Status: work in progress.** The forecast engine, sensors, Energy
> dashboard integration, and dashboard card are implemented and tested. An
> automation-queue feature (schedule automations against expected solar
> surplus) is planned but not yet built — see [Roadmap](#roadmap).

## Features

- **Self-computed forecast model** — solar position, a Haurwitz clear-sky
  model, Erbs decomposition, and isotropic plane-of-array transposition are
  all computed from scratch (see [`forecast/`](custom_components/solarpredict/forecast/)),
  not fetched from an opaque external forecasting service.
- **Ensemble min/max band** — the *expected* curve and its *min/max* range
  come from combining several independent weather models (via
  [Open-Meteo](https://open-meteo.com/), free, no API key) with the
  clear-sky calculation as the physical ceiling, rather than an arbitrary
  safety margin.
- **Multi-array systems** — combine any number of PV sub-arrays (different
  tilt/azimuth/peak power each) into one aggregate forecast, set up directly
  in the config flow.
- **Home Assistant native** — a `DataUpdateCoordinator`-based integration
  with proper sensors, config flow, and (optional) long-term statistics for
  the Energy dashboard.
- **Dashboard card** — a self-contained Lovelace card (no external chart
  library) showing the power curve with a shaded min/max band, current/today/
  tomorrow stat tiles, and a data table for accessibility.

## Installation

### Via HACS (custom repository)

This integration isn't in the default HACS store yet. Add it as a custom
repository:

1. HACS → the "⋮" menu (top right) → **Custom repositories**
2. Repository: `https://github.com/treimal/SolarPredict`, category: **Integration**
3. Install "SolarPredict" from HACS, then restart Home Assistant

### Manual

Copy `custom_components/solarpredict` into your Home Assistant
`config/custom_components/` directory and restart Home Assistant.

## Configuration

Settings → Devices & Services → **Add Integration** → search for
"SolarPredict".

1. **Location** — name, latitude/longitude/elevation (defaults are pulled
   from your Home Assistant configuration).
2. **PV array(s)** — add one array (a roof face) at a time: name, peak power
   (kWp), tilt, azimuth (180° = south), plus optional loss/temperature
   parameters. Check "add another array" to add more before finishing —
   there's no limit on how many.

Weather data comes from Open-Meteo automatically; no API key or further
setup is needed.

## Entities

Each configured instance creates:

| Entity | Description |
|---|---|
| `sensor.<name>_current_power` | Currently expected solar power (kW), with `min_kw`/`max_kw` attributes |
| `sensor.<name>_energy_today` | Expected total yield today (kWh), with `energy_min_kwh`/`energy_max_kwh` attributes |
| `sensor.<name>_energy_tomorrow` | Same, for tomorrow |
| `sensor.<name>_forecast_curve` | Carries the full hourly today+tomorrow curve as a `forecast` attribute, for the dashboard card |

If the `recorder` integration is loaded, the expected-energy forecast is also
published as [external long-term statistics](https://developers.home-assistant.io/docs/core/entity/sensor/#long-term-statistics)
(`solarpredict:<entry>_energy_forecast`), so it can be picked as a comparison
series alongside your actual production.

## Dashboard card

The card registers itself automatically — no manual "Add resource" step. Add
it to a dashboard:

```yaml
type: custom:solarpredict-card
entity: sensor.your_instance_forecast_curve
```

That's the only required option; current power and today/tomorrow totals are
derived from the same entity's forecast curve.

## Roadmap

Ideas already scoped but not yet built (see the architecture discussion this
project started from):

- **Automation queue** — register automations/scripts with a time window,
  duration, and expected power draw; a scheduler places them against the
  forecast surplus, recomputed on every change and periodically.
- **Auto-calibration** against an actual-yield sensor
- **Load forecasting** for net-surplus-aware scheduling
- **Battery/storage** integration
- **Dynamic tariff** (e.g. Tibber/aWATTar) aware scheduling
- **Anomaly alerts**, **shading profiles**, **backtesting/simulation mode**

The data model (e.g. the job queue's `priority` field, the pluggable
"available power" abstraction) is already designed so these don't require a
rework later.

## Development

The forecast engine (`custom_components/solarpredict/forecast/` and
`weather/`) is plain Python with no Home Assistant dependency, so it's
unit-testable on its own:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements_test.txt   # astral only, for these tests
.venv/bin/pytest tests/test_forecast_engine.py tests/test_weather.py
```

The HA-integration-level tests (config flow, sensor setup, statistics) need
`pytest-homeassistant-custom-component`, which depends on `homeassistant`
core — and `homeassistant/runner.py` imports the Unix-only `fcntl` module
unconditionally, so those tests only run on Linux/macOS (WSL2, a container,
or CI), not native Windows:

```bash
pip install pytest-homeassistant-custom-component
pip install aiohttp astral
pytest tests/
```
(Installed in that order — resolving all of it in one `pip install -r` can
make pip's resolver backtrack into old, incompatible package versions.)

### Commits & releases

This repo uses [Conventional Commits](https://www.conventionalcommits.org/)
(`feat:`, `fix:`, `docs:`, `chore:`, …) and [Commitizen](https://commitizen-tools.github.io/commitizen/)
for version bumps:

```bash
pip install commitizen
cz commit   # interactive conventional-commit prompt
cz bump     # bumps custom_components/solarpredict/manifest.json + CHANGELOG.md + tags
```

## License

[MIT](LICENSE)
