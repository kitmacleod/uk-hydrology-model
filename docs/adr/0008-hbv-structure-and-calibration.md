# 0008. HBV structure and per-catchment calibration

**Status:** Accepted by Kit, 30 December 2026

## Context
The first ensemble member (0005) is our own HBV (0006), scored under the protocol in 0007. Building it raised choices that the plan did not settle.

## Decision
**Structure.** Standard HBV after [Seibert and Vis (2012)](https://hess.copernicus.org/articles/16/3315/2012/), with 14 parameters. Differences:
- Recharge is worked out once a day from the soil store at the start of the day.
- Quick flow leaves the upper store before interflow, so no store can go negative.
- Groundwater can leave or enter the catchment. Gains are capped at half of the lower store's drainage, because the range in the build plan would let that store grow for ever when `k2` is small.

**Calibration.** Adam from 16 random starts, 300 steps, on the average KGE of flow and of its square root. Flow is fitted on 1988–1997 after a seven-year run-in from 1981.
- The start with the best validation KGE (1975–1980) is kept. The 136 catchments with flow on under 80% of validation days use the training score instead.
- Catchments need flow on 80% of training days: 620 of 671 qualify.

**Scores.** A period is scored only where flow covers 80% of its days. Peak error skips water years with fewer than 330 observed days.

## Consequences
- Results are in [the benchmark note](../results/hbv-local.md).
- Catchments fed by groundwater from outside their boundary are still under-simulated.
- The comparison with an independent HBV in the build plan has not been done.
