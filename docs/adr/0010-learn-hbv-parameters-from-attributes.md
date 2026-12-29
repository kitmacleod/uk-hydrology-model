# 0010. Learn HBV parameters from catchment attributes

**Status:** Proposed, 29 December 2026

## Context
Extending from gauges to every reach (0002) needs parameters where there is no flow record. The usual simple answer is to copy them from the nearest gauge.

## Decision
- One small network (two hidden layers of 64) maps attributes to HBV parameters and is trained through the model on all catchments together.
- Inputs are topography, soil, 1990 land cover, hydrogeology and climate. Anything calculated from flow is excluded, including baseflow index.
- Climate attributes are worked out from weather up to 1997, because the published ones may use later years.
- Gauge coordinates are excluded, so the network cannot memorise places.
- Held-out skill is measured on five random groups and must beat the nearest gauge.

## Consequences
- It beats the nearest gauge: median test NSE 0.75 against 0.70. See [the results](../results/hbv-regional.md).
- It fails in many groundwater-fed catchments, so these need better inputs or another model before ungauged use.
- Random groups flatter the score where gauges are close together. A test with whole regions held out is needed before claims about remote rivers.
