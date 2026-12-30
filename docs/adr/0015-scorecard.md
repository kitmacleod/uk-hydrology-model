# 0015. Judge models by a scorecard

**Status:** Proposed, 30 December 2026. The project owner agreed the list of measures; the definitions below are proposed.

## Context
NSE alone hides much of how a model behaves: high flows dominate it. KGE can score well while errors cancel. Models in the ensemble (0005) are meant to fail differently, which one number cannot show.

## Decision
Every model gets the same measures from `ukhydro.metrics`, for each catchment and period, grouped by question:

| Question | Measures |
| --- | --- |
| Overall | KGE, NSE |
| Timing | KGE correlation; average days between observed and simulated yearly peak, searched within a week |
| Variability | KGE ratio of standard deviations; slope of the log flow duration curve, 20% to 70% exceedance |
| Volume | KGE ratio of means, shown as percentage bias |
| High flows | Yearly peak error; bias of the highest 2% of flows |
| Low flows | NSE of log flow; bias on the driest tenth of days; bias of the lowest 30% of flows; baseflow index error |

- 1% of mean observed flow is added before taking logs, so that dry days count.
- `fdc_low` is a plain volume bias, not the log form of Yilmaz et al. (2008), so its sign reads like the other errors: positive is too much water.
- Baseflow uses the Lyne and Hollick filter (0.925, three passes) on unbroken runs of at least 90 days.
- Medians are also given separately for catchments in the UK Benchmark Network, where flow is close to natural.

## Consequences
- No overall grade is made from the measures: the weights would be arbitrary.
- Catchments outside the Benchmark Network are not all heavily influenced. Grading the influence needs abstraction and discharge data, which CAMELS-GB v2 gives for England only.
- Calibration (0008) still uses KGE of flow and of its square root.
- Forecast scores will need their own record.
