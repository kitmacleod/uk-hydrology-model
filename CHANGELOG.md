# Changelog

What changed in each version, newest first. Versions follow the rules in [docs/contributing.md](docs/contributing.md). Changes since the last version are listed as files in [changes/](changes).

<!-- releases start here -->

## 0.1.0 (2026-12-30)

The first numbered version: HBV on past data, with nothing live yet.

### Added

- Daily HBV model in JAX, calibrated separately for each gauged catchment in CAMELS-GB v2.
- HBV parameters learned from catchment attributes, for rivers without a gauge. Tested with whole regions held out, with bedrock aquifer inputs and an average of four networks.
- Fixed periods for training, validation and testing, with later years locked.
- Interactive website with a map, scores and daily flows. It is not online yet.
- AWS storage, a budget alert and an archive of Met Office ensemble forecasts, copied four times a day.
- Decision records, a methods page, this changelog and version numbers. Score tables and settings in the documentation are generated, and a check fails if they are out of date.
