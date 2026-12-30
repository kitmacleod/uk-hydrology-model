# UK hydrology model

An hourly, near-real-time ensemble of hydrological models for the UK, built on open data.
It starts with the 671 gauged catchments in CAMELS-GB v2 and extends to every river reach.

**Status:** two models (HBV and TOPMODEL) running on past data. Results: [HBV per catchment](docs/results/hbv-local.md), [TOPMODEL and the average of both](docs/results/topmodel-local.md), [HBV learned from attributes](docs/results/hbv-regional.md). Nothing runs in real time yet.

- [What we tried and learned](docs/tried.qmd): readable as a website, see below
- [Methods](docs/methods.md): how the model works and how well it does, kept in step with the code
- [Changelog](CHANGELOG.md)
- [How to change the code, docs and version](docs/contributing.md)
- [Original plan](https://claude.ai/artifact/Ac4Ck9gKCuG3vGiTLou3nZ), December 2026 (private document, not updated)
- [Decision records](docs/adr/README.md)
- [First build plan: daily benchmark](docs/plans/2026-12-24-daily-benchmark.md)
- [AWS setup](docs/aws-setup.md)
- [Website](site/README.md): map, scores and daily flows for each catchment

## Documentation site

The pages in `docs/` are built with [Quarto](https://quarto.org) 1.11.10 into `_site/docs/`, beside the map:

```
uv run --group docs quarto preview docs
```

Pull requests build it as a check. A push to `main` publishes it only once GitHub Pages is switched on, which has not been done.

This is a research project. It does not replace official flood warnings.

Contains data supplied by UK Centre for Ecology & Hydrology.
Contains British Geological Survey materials © UKRI, under the Open Government Licence.
