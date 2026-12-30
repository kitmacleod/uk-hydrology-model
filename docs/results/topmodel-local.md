# TOPMODEL-type model calibrated separately for each catchment

30 December 2026. The same 620 catchments, periods and fitting method as [HBV](hbv-local.md). The model was settled on 1975–1980 before the test years were scored, once. Later years stay locked.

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

**TOPMODEL is slightly behind HBV, and the plain average of the two beats both.** On its own, TOPMODEL has the higher NSE in 39% of catchments. The average beats HBV in 83% of catchments and beats both models in 72%. Its gain in median NSE over HBV is 0.01 (95% interval 0.01 to 0.02, from resampling catchments), so it is steady but small. Median NSE by baseflow index:

| Baseflow index | Catchments | HBV | TOPMODEL | Average of both |
| --- | --- | --- | --- | --- |
| Up to 0.4 | 45 | 0.80 | 0.80 | 0.80 |
| 0.4 to 0.6 | 357 | 0.84 | 0.83 | 0.85 |
| 0.6 to 0.8 | 174 | 0.83 | 0.82 | 0.86 |
| Above 0.8 | 39 | 0.81 | 0.79 | 0.84 |

[Where each model does better or worse](compare-models.md) looks behind these medians.

**Weaknesses**
- Yearly peaks are too low in both models. TOPMODEL is a little closer (-16% against -20%), and the average falls between them.
- Four catchments score below zero in both models: Costa Beck, Elmswell Beck, the Gypsey Race and the Stour at Kedington. The first two have more runoff than rain, so water reaches them from outside the boundary.
- On the Gypsey Race and the Stour, TOPMODEL is much worse than HBV. On the Idle and Brompton Beck it is much better.
- 85 catchments have a parameter at the end of its range, most often `cfmax` (36) and `qsat` (33).
- Similar scores say little about whether the structure is right. Many parameter sets fit almost equally well.
- Our TOPMODEL has not been compared with another implementation.

**Reproduce**
```
uv run python -m ukhydro.terrain terr50_gagg_gb.zip data/camels_gb_v2
uv run python -m ukhydro.calibrate data/camels_gb_v2 runs --model topmodel
uv run python -m ukhydro.calibrate data/camels_gb_v2 runs --model hbv
uv run python -m ukhydro.ensemble data/camels_gb_v2 results/hbv_topmodel_mean_scores.csv runs/hbv_local.nc runs/topmodel_local.nc
```
Tables: [scores](../../results/topmodel_local_scores.csv), [parameters](../../results/topmodel_local_parameters.csv), [scores of the average](../../results/hbv_topmodel_mean_scores.csv). The calibration ran as four parts with `--part`, joined, at commit d22ed1d.
