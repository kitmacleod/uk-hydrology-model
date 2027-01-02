# Methods

This project is building a near-real-time ensemble of hydrological models for the UK, on open data. Its first two members, an HBV-type and a TOPMODEL-type model, run on past data. Nothing here is live yet.

<!-- generated: version -->

Describes version 0.1.0 of the code.

<!-- end -->

## Model

HBV is a conceptual rainfall–runoff model. Snow, soil and two groundwater stores turn daily rain, potential evaporation and temperature into river flow. Ours follows [Seibert and Vis (2012)](https://hess.copernicus.org/articles/16/3315/2012/), with one addition: groundwater can leave or enter the catchment (`gw_loss`).

<!-- generated: hbv-parameters -->

| Parameter | Meaning | Lowest | Highest |
| --- | --- | --- | --- |
| `tt` | rain/snow and melt threshold, °C | -2 | 2 |
| `cfmax` | melt factor, mm/°C/day | 0.5 | 8 |
| `cfr` | refreezing, fraction of cfmax | 0 | 0.1 |
| `cwh` | water held in snow, fraction of snow | 0 | 0.2 |
| `fc` | soil storage, mm | 50 | 800 |
| `lp` | soil wetness at which evaporation reaches potential | 0.2 | 1 |
| `beta` | recharge shape | 1 | 6 |
| `perc` | percolation to the lower store, mm/day | 0 | 10 |
| `uzl` | upper-store threshold for quick flow, mm | 0 | 100 |
| `k0` | quick flow, per day | 0.05 | 0.9 |
| `k1` | interflow, per day | 0.01 | 0.4 |
| `k2` | baseflow, per day | 0.0005 | 0.1 |
| `maxbas` | triangular routing length, days | 1 | 7 |
| `gw_loss` | groundwater loss, mm/day per 100 mm of lower store | -0.5 | 0.5 |

<!-- end -->

## Second model

The second member is a TOPMODEL-type model ([decision record](adr/0012-topmodel-type-model.md)). Ground that is low or gently sloping saturates first. Rain on saturated ground runs off, and the rest drains slowly to the river. How much ground is saturated on a given day comes from the shape of each catchment's own terrain. Snow and routing are the same as in HBV. So far it runs only where there is a gauge to calibrate on.

<!-- generated: topmodel-parameters -->

| Parameter | Meaning | Lowest | Highest |
| --- | --- | --- | --- |
| `tt` | rain/snow and melt threshold, °C | -2 | 2 |
| `cfmax` | melt factor, mm/°C/day | 0.5 | 8 |
| `srmax` | water the root zone holds, mm | 5 | 500 |
| `m` | how fast drainage falls as the ground dries, mm | 3 | 500 |
| `qsat` | drainage to the river when just saturated, mm/day | 0.1 | 200 |
| `td` | delay in the unsaturated zone, days per 100 mm of deficit | 0.01 | 100 |
| `leak` | share of drainage lost to groundwater elsewhere; negative is a gain | -1 | 0.9 |
| `maxbas` | triangular routing length, days | 1 | 7 |

<!-- end -->

## Data

Rain (CEH-GEAR), evaporation and temperature (CHESS) and observed flow come from CAMELS-GB v2, which covers 671 catchments in Great Britain. It has none in Northern Ireland. Catchments with too little flow in the training period are left out. The terrain for TOPMODEL is Ordnance Survey Terrain 50.

## Periods

<!-- generated: periods -->

| Use | From | To |
| --- | --- | --- |
| Warm-up | 1 October 1970 | 31 December 1974 |
| Validation | 1 January 1975 | 31 December 1980 |
| Train | 1 January 1988 | 31 December 1997 |
| Test | 1 January 1998 | 31 December 2008 |
| Locked | 1 January 2009 | 30 September 2022 |

<!-- end -->

The test years are never used in fitting, so test scores are the ones to judge the model by. The locked years are kept for a final evaluation.

## Setting the parameters

**Where there is a gauge**, each catchment is fitted separately to its own flow in the training years, from many random starts. The start that does best in the validation years is kept, or the best training score where there is too little flow in those years.

**Where there is no gauge**, a small neural network sets HBV's parameters from the catchment's topography, soil, land cover, geology and climate. The flows from several networks are averaged. Some networks also see which aquifers lie beneath the catchment. To test this fairly, Great Britain is split into regions and each region in turn is left out of training.

<!-- generated: settings -->

| Setting | Value |
| --- | --- |
| Flow needed to use or score a period | 80% of days |
| Calibration: random starts per catchment | 16 |
| Calibration: optimiser steps | 300 |
| Learned parameters: most inputs to a network | 46 |
| Learned parameters: hidden layers | 64 and 64 units |

<!-- end -->

## Scores

Medians over the test years:

<!-- generated: summary-scores -->

| River treated as | Catchments | NSE | KGE | Error in yearly peak | Bias on low-flow days | Catchments with NSE below 0 |
| --- | --- | --- | --- | --- | --- | --- |
| Gauged: calibrated on its own flow | 615 | 0.83 | 0.88 | -20% | 25% | 6 |
| Ungauged: learned, whole region held out | 615 | 0.76 | 0.78 | -24% | 36% | 36 |
| Ungauged: copied from the nearest gauge outside the region | 615 | 0.55 | 0.60 | -18% | 29% | 114 |

<!-- end -->

The two models where there is a gauge, and their plain average ([more](results/topmodel-local.md)):

<!-- generated: model-scores -->

| Test medians | HBV | TOPMODEL | Average of both |
| --- | --- | --- | --- |
| Catchments | 615 | 615 | 615 |
| NSE | 0.83 | 0.82 | 0.84 |
| KGE | 0.88 | 0.88 | 0.88 |
| NSE of log flow | 0.85 | 0.82 | 0.88 |
| Flow bias | -0.2% | -1.0% | -0.5% |
| Error in yearly peak | -20% | -16% | -18% |
| Highest 2% of flows, error | -5% | -3% | -5% |
| Slope of flow duration curve, error | -7% | 0% | -4% |
| Lowest 30% of flows, error | 9% | -6% | 5% |
| Catchments with NSE below 0 | 6 | 4 | 4 |

<!-- end -->

<!-- site: measures -->

No measure is enough alone. NSE can be high while low flows are far out, and KGE can hide errors that cancel, so the measures are read side by side. A period is scored only where enough of its days have observed flow. For log NSE and the slope of the flow duration curve, 1% of mean observed flow is added before taking logs, so that dry days count.

CAMELS-GB gives two baseflow indices, made with different methods. The website shows the UKCEH one (`baseflow_index_ceh`) for each catchment. The error above and the groundwater groups in the results use a digital filter (`baseflow_index`), which gives different values.

## Abstractions, discharges and transfers

The models do not represent water that people take out, put back, store or move between rivers. Calibration can hide those effects inside the parameters. CAMELS-GB marks catchments in the UK Benchmark Network, where flow is close to natural, so the website can show them separately. The other catchments are not all heavily affected.

## The daily live run

This has run on AWS since 30 December 2026. Once a day it reads the past day's rain and temperature from the Met Office's UKV forecasts and runs HBV for the calibrated catchments. UKV gives more rain than gauges measure, so its rain is scaled to the Met Office's measured district totals. Evaporation is estimated from temperature. Flows are compared with live gauges in England and Scotland, whose values are provisional.

Live flows are less accurate than the scores above: see [the 2026 check](results/live-inputs.md). The design is in [decision record 0013](adr/0013-daily-live-run-on-aws.md).

The website copies the last 90 days every day, some time after 10:45 UTC and sometimes not until the evening, and shows them as they are. "Latest flow" on the map is the last day's simulated flow, divided by the catchment's average HBV flow in 1998 to 2008. The comparison with gauges uses only days that have a reading, and catchments with at least 30 of them.

## Known weaknesses

- Yearly peaks are usually too low, and low flows too high.
- TOPMODEL gives too much flow in autumn and too little in spring. HBV gets the shape of recessions wrong in drier catchments. See [where each does better](results/compare-models.md).
- Where water crosses the catchment boundary underground, the model can fail. Costa Beck and Elmswell Beck have more runoff than rain.
- Rivers without a gauge do worse than gauged ones, most of all where groundwater feeds the river.
- Neither model has been compared with an independent version of it.

## Data and licence

The code is under the [MIT licence](https://github.com/kitmacleod/uk-hydrology-model/blob/main/LICENSE). The data, and values derived from it, are not: they keep the licences below.

Contains data supplied by UK Centre for Ecology & Hydrology, British Geological Survey, Environment Agency, Natural Resources Wales and Scottish Environmental Protection Agency. Used under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Contains Natural Resources Wales information © Natural Resources Wales and database right. © UK Centre for Ecology & Hydrology. © University of Bristol. Contains OS data © Crown copyright and database right 2026. Contains Environment Agency information © Environment Agency. Derived from UK bedrock hydrogeological mapping and UK superficial productivity mapping, BGS © UKRI. Contains British Geological Survey materials © UKRI.

The live run and its checks use Met Office UKV forecasts from the [Met Office's open data on AWS](https://registry.opendata.aws/met-office-uk-deterministic/), © British Crown copyright, the Met Office, under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). We averaged them over catchments and scaled the rain, and the values derived from them in `src/ukhydro/live_setup.npz` are shared under the same licence. So are the live rain and simulated flows on the website. They also use the Met Office's monthly district rainfall totals, and live river flows from the Environment Agency and the Scottish Environment Protection Agency (SEPA).

Coxon, G. and others (2025). Catchment boundaries, daily and sub-daily hydrometeorological time series, groundwater level time series and attributes for 671 catchments in Great Britain (CAMELS-GB v2). NERC EDS Environmental Information Data Centre. [doi.org/10.5285/9a46d428-958f-4ac1-86eb-94eee70c0955](https://doi.org/10.5285/9a46d428-958f-4ac1-86eb-94eee70c0955)
