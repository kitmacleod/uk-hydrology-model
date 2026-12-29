# HBV with parameters learned from catchment attributes

29 December 2026. One network sets HBV's 14 parameters from 38 attributes. Fitted on 1988–1997 and scored on 1998–2008. Later years stay locked.

| Test medians | Calibrated per catchment | Learned, all catchments | Learned, catchment held out | Copied from nearest gauge |
| --- | --- | --- | --- | --- |
| Treats the catchment as | gauged | gauged | ungauged | ungauged |
| NSE | 0.83 | 0.80 | 0.75 | 0.70 |
| KGE | 0.88 | 0.86 | 0.78 | 0.71 |
| Absolute flow bias | 3.7% | 5.0% | 10.1% | 10.8% |
| Error in yearly peak | -20% | -22% | -20% | -21% |
| Catchments with NSE below 0 | 6 | 13 | 43 | 75 |

All columns cover the same 615 catchments. The two ungauged columns use the same five random groups.

**Where flow was never seen**, learned parameters beat the nearest gauge's in 62% of catchments. The gap in median KGE is 0.06 (95% interval 0.04 to 0.09, from resampling catchments).

**Where it fails: groundwater.** Median NSE by baseflow index, for catchments held out:

| Baseflow index | Learned | Nearest gauge | Calibrated |
| --- | --- | --- | --- |
| Up to 0.4 | 0.76 | 0.71 | 0.80 |
| 0.4 to 0.6 | 0.78 | 0.73 | 0.84 |
| 0.6 to 0.8 | 0.66 | 0.61 | 0.83 |
| Above 0.8 | 0.20 | -0.72 | 0.81 |

**Limits**
- Groups are random, so a held-out catchment can have a neighbour or a gauge on the same river in training. Rivers far from any gauge will do worse than this.
- One random seed was used for each run.

**Reproduce**
```
uv run python -m ukhydro.regional data/camels_gb_v2 results/hbv_local_parameters.csv runs/regional
```
Scores: [all catchments](../../results/hbv_regional_scores.csv), [held out](../../results/hbv_ungauged_scores.csv) (the five fold files joined), [nearest gauge](../../results/hbv_nearest_scores.csv).
