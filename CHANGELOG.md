# Changelog

## 0.1.0 — Initial release

- Self-contained solar forecast engine: solar position, Haurwitz clear-sky
  model, Erbs decomposition, isotropic plane-of-array transposition, and a
  multi-array PV power model.
- Ensemble min/max forecast band from Open-Meteo's multi-model weather API,
  combined with the clear-sky calculation as the physical ceiling.
- Config flow supporting one or more PV arrays per instance.
- Sensors: current power, today's/tomorrow's expected energy (with min/max
  attributes), and the full hourly forecast curve.
- Optional long-term statistics publishing for the Energy dashboard.
- Self-contained Lovelace dashboard card (`solarpredict-card`) with a
  min/max band chart, stat tiles, hover tooltips, and a data table.
