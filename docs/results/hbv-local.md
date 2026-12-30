# HBV calibrated separately for each catchment

29 December 2026. 620 catchments fitted on 1988–1997. Test period 1998–2008, never used in fitting. Later years stay locked.

<!-- generated: hbv-local-scores -->

| Median | Train | Validation | Test |
| --- | --- | --- | --- |
| Catchments | 620 | 484 | 615 |
| NSE | 0.84 | 0.81 | 0.83 |
| KGE | 0.92 | 0.87 | 0.88 |
| Flow bias | 0.3% | -0.1% | -0.2% |
| Error in yearly peak | -18% | -17% | -20% |
| Bias on low-flow days | 17% | 16% | 25% |

<!-- end -->

**Scorecard.** Test medians. No single score shows how a model behaves, so these are read together. Near-natural means in the UK Benchmark Network.

<!-- generated: hbv-local-scorecard -->

| Test medians | All | Near-natural | Other |
| --- | --- | --- | --- |
| Catchments | 615 | 132 | 483 |
| KGE: timing (correlation) | 0.92 | 0.92 | 0.91 |
| KGE: variability ratio | 0.96 | 0.95 | 0.96 |
| KGE: volume ratio | 1.00 | 0.98 | 1.00 |
| NSE of log flow | 0.85 | 0.87 | 0.84 |
| Highest 2% of flows, error | -5% | -6% | -4% |
| Slope of flow duration curve, error | -7% | -7% | -8% |
| Lowest 30% of flows, error | 9% | 6% | 10% |
| Baseflow index, error | 0.003 | 0.003 | 0.004 |
| Yearly peak timing, days out | 0.6 | 0.6 | 0.6 |

<!-- end -->

The highest 2% of flows are much closer in volume than the yearly peaks, so the largest single days are what the model flattens most. Near-natural catchments score only slightly better, so abstractions and storage do not show strongly in the medians. That does not rule them out: calibration may be hiding them, and single catchments may be badly affected.

**Against published results.** [Lees et al. (2021)](https://hess.copernicus.org/articles/25/5517/2021/) report test medians of 0.88 for an LSTM and about 0.78 to 0.81 for four conceptual models, read from the differences quoted in their text. This is a rough comparison: they score 518 catchments, and the conceptual models were calibrated over years that include the test period.

**Weaknesses**
- Yearly peaks are about 20% too low and low flows about 25% too high.
- Six catchments score below zero. The worst, Costa Beck (27038) and Elmswell Beck (26006), have more runoff than rain, so water reaches them from outside the boundary.
- `cwh` sits at a limit in 110 catchments, which is expected where snow is rare. `k0` does in 64.

**Is the fit settled?** On eight catchments, three times as many steps or a different random seed changed median test NSE by at most 0.001. Median test KGE moved by up to 0.012 with the seed.

**Reproduce**
```
uv run python -m ukhydro.camels data/camels_gb_v2
uv run python -m ukhydro.calibrate data/camels_gb_v2 results
```
Tables: [scores](../../results/hbv_local_scores.csv), [parameters](../../results/hbv_local_parameters.csv). These were made in four parts with `--part` and joined.
