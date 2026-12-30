# UK hydrology model

An hourly, near-real-time ensemble of hydrological models for the UK, built on open data.
It starts with the 671 gauged catchments in CAMELS-GB v2 and extends to every river reach.

**See it:** [map and scores](https://kitmacleod.github.io/uk-hydrology-model/) and [documentation](https://kitmacleod.github.io/uk-hydrology-model/docs/).

**Status:** two models (HBV and TOPMODEL) running on past data. Results: [HBV per catchment](docs/results/hbv-local.md), [TOPMODEL and the average of both](docs/results/topmodel-local.md), [HBV learned from attributes](docs/results/hbv-regional.md). HBV also runs once a day on live weather, but those flows are not on the website yet.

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

Pull requests build it as a check. A push to `main` publishes both to <https://kitmacleod.github.io/uk-hydrology-model/>.

This is a research project. It does not replace official flood warnings.

**Licence:** the code is under the [MIT licence](LICENSE). That does not cover the data in this repository, or values derived from it, which keep the licences of their sources. These are listed with their credits under [Data and licence](docs/methods.md#data-and-licence).
