# UK hydrology model

An hourly, near-real-time ensemble of hydrological models for the UK, built on open data.
It starts with the 671 gauged catchments in CAMELS-GB v2 and extends to every river reach.

**Status:** first model (HBV) running on past data. Results: [calibrated per catchment](docs/results/hbv-local.md), [learned from attributes](docs/results/hbv-regional.md). Nothing runs in real time yet.

- [Methods](docs/methods.md): how the model works and how well it does, kept in step with the code
- [Changelog](CHANGELOG.md)
- [How to change the code, docs and version](docs/contributing.md)
- [Original plan](https://claude.ai/artifact/Ac4Ck9gKCuG3vGiTLou3nZ), December 2026 (private document, not updated)
- [Decision records](docs/adr/README.md)
- [First build plan: daily benchmark](docs/plans/2026-12-24-daily-benchmark.md)
- [AWS setup](docs/aws-setup.md)
- [Website](site/README.md): map, scores and daily flows for each catchment

This is a research project. It does not replace official flood warnings.

Contains data supplied by UK Centre for Ecology & Hydrology.
Contains British Geological Survey materials © UKRI, under the Open Government Licence.
