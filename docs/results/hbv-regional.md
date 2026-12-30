# HBV with parameters learned from catchment attributes

29 December 2026. One network sets HBV's 14 parameters from 38 attributes. Fitted on 1988–1997 and scored on 1998–2008. Later years stay locked.

<!-- generated: hbv-regional-scores -->

| Test medians | Calibrated per catchment | Learned, all catchments | Learned, catchment held out | Copied from nearest gauge |
| --- | --- | --- | --- | --- |
| NSE | 0.83 | 0.80 | 0.75 | 0.70 |
| KGE | 0.88 | 0.86 | 0.78 | 0.71 |
| Absolute flow bias | 3.7% | 5.0% | 10.1% | 10.8% |
| Error in yearly peak | -20% | -22% | -20% | -21% |
| Catchments with NSE below 0 | 6 | 13 | 43 | 75 |

<!-- end -->

All columns cover the same 615 catchments. The first two treat a catchment as gauged, the last two as ungauged. The ungauged columns use the same five random groups.

**Where flow was never seen**, learned parameters beat the nearest gauge's in 62% of catchments. The gap in median KGE is 0.06 (95% interval 0.04 to 0.09, from resampling catchments).

**Where it fails: groundwater.** Median NSE by baseflow index, for catchments held out. This note uses the `baseflow_index` attribute of CAMELS-GB throughout, not `baseflow_index_ceh`, which groups catchments differently:

| Baseflow index | Learned | Nearest gauge | Calibrated |
| --- | --- | --- | --- |
| Up to 0.4 | 0.76 | 0.71 | 0.80 |
| 0.4 to 0.6 | 0.78 | 0.73 | 0.84 |
| 0.6 to 0.8 | 0.66 | 0.61 | 0.83 |
| Above 0.8 | 0.20 | -0.72 | 0.81 |

## Whole regions held out

The groups above are random, so most held-out catchments have a trained neighbour. Here Great Britain is split into ten regions along hydrometric area boundaries, and each region in turn is left out of training. The median distance to the nearest usable gauge rises from 9 km to 37 km.

<!-- generated: hbv-region-scores -->

| Test medians | Random groups held out | Regions held out |
| --- | --- | --- |
| Learned: NSE / KGE | 0.75 / 0.78 | 0.73 / 0.74 |
| Nearest gauge: NSE / KGE | 0.70 / 0.71 | 0.55 / 0.60 |
| Learned: catchments with NSE below 0 | 43 | 53 |
| Nearest gauge: catchments with NSE below 0 | 75 | 114 |

<!-- end -->

- Learned parameters lose 0.03 in median KGE when a whole region is missing (95% interval 0.01 to 0.05, from resampling regions). Copying loses far more.
- Learned parameters have a higher NSE than copied ones in 73% of catchments, and a higher median in all ten regions.
- Groundwater remains the failure: above a baseflow index of 0.8, median NSE is -0.65.

| Region | Hydrometric areas | Catchments | Calibrated | Learned | Nearest gauge |
| --- | --- | --- | --- | --- | --- |
| 0 | 1–17, north and east Scotland | 64 | 0.80 | 0.68 | 0.63 |
| 1 | 18–26, Forth to east Yorkshire | 55 | 0.80 | 0.72 | 0.62 |
| 2 | 27–28, Yorkshire Ouse and Trent | 60 | 0.84 | 0.70 | 0.42 |
| 3 | 29–36, Lincolnshire to Suffolk | 62 | 0.77 | 0.61 | 0.21 |
| 4 | 37–39, Essex and Thames | 67 | 0.82 | 0.58 | 0.11 |
| 5 | 40–44 and Isle of Wight, south coast | 59 | 0.81 | 0.57 | 0.33 |
| 6 | 45–53, south-west England and Bristol Avon | 47 | 0.87 | 0.80 | 0.47 |
| 7 | 54–64, Severn, Wye and south Wales | 76 | 0.88 | 0.81 | 0.56 |
| 8 | 65–76 and Anglesey, north Wales to Cumbria | 62 | 0.86 | 0.80 | 0.66 |
| 9 | 77–107, west and north Scotland and islands | 63 | 0.83 | 0.78 | 0.72 |

Values are median test NSE with the region held out, except "Calibrated".

## Bedrock inputs and averaged networks

The failure above was mostly missing information: the published attributes hide Chalk that lies under clay. Adding bedrock shares and averaging four networks ([ADR 0011](../adr/0011-bedrock-inputs-and-averaged-networks.md)) gives, with whole regions held out:

<!-- generated: hbv-averaged-scores -->

| Test medians | One network, old inputs | Four networks, bedrock in two |
| --- | --- | --- |
| Catchments | 615 | 615 |
| NSE | 0.73 | 0.76 |
| KGE | 0.74 | 0.78 |
| Catchments with NSE below 0 | 53 | 36 |
| Error in yearly peak | -22% | -24% |
| Bias on low-flow days | 30% | 36% |

<!-- end -->

The gain in median NSE is 0.04 (95% interval 0.02 to 0.06, from resampling regions), and 72% of catchments improve.

| Baseflow index | Catchments | One network, old inputs | Four networks, bedrock in two | Calibrated |
| --- | --- | --- | --- | --- |
| Up to 0.4 | 45 | 0.76 | 0.75 | 0.80 |
| 0.4 to 0.6 | 357 | 0.77 | 0.79 | 0.84 |
| 0.6 to 0.8 | 174 | 0.61 | 0.70 | 0.83 |
| Above 0.8 | 39 | -0.65 | 0.13 | 0.81 |

**Still failing:** 19 of the 39 catchments above a baseflow index of 0.8 score below zero. Most have the wrong volume of water: the Ver, Mimram and Chess are simulated about 70% to 145% too wet, and the Itchen about 80% too dry. Chalk groundwater crosses surface boundaries, which attributes of the surface catchment cannot show.

The two sections above this one describe the first version.

**Limits**
- Catchments at the edge of a held-out region still have trained neighbours across the border.
- One random seed was used for each run of the first version, and two for each kind of network in the second.

**Reproduce**
```
uv run python -m ukhydro.regional data/camels_gb_v2 results/hbv_local_parameters.csv runs/regional
uv run python -m ukhydro.regional data/camels_gb_v2 results/hbv_local_parameters.csv runs/regions --groups regions --members 4
```
The bedrock shares come from the BGS map, once: `uv run python -m ukhydro.geology MAP.gpkg data/camels_gb_v2`. The first version is commit 2d9f117.
Scores: [all catchments](../../results/hbv_regional_scores.csv), [held out](../../results/hbv_ungauged_scores.csv) (the five fold files joined), [nearest gauge](../../results/hbv_nearest_scores.csv), [region held out](../../results/hbv_ungauged_region_scores.csv), [region held out, averaged networks](../../results/hbv_ungauged_region_averaged_scores.csv), [nearest gauge outside the region](../../results/hbv_nearest_region_scores.csv).
