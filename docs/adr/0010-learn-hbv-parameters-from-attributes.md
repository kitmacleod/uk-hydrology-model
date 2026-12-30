# 0010. Learn HBV parameters from catchment attributes

**Status:** Accepted by Kit, 30 December 2026

## Context
Extending from gauges to every reach (0002) needs parameters where there is no flow record. The usual simple answer is to copy them from the nearest gauge.

## Decision
- One small network (two hidden layers of 64) maps attributes to HBV parameters and is trained through the model on all catchments together.
- Inputs are topography, soil, 1990 land cover, hydrogeology and climate. Anything calculated from flow is excluded, including baseflow index.
- Climate attributes are worked out from weather up to 1997, because the published ones may use later years.
- Gauge coordinates are excluded, so the network cannot memorise places.
- Held-out skill must beat the nearest gauge, both on five random groups and on ten whole regions. Regions follow hydrometric areas, so no river basin is split. The regional score is the one to quote for ungauged rivers.

## Consequences
- It beats the nearest gauge: median test NSE 0.73 against 0.55 with whole regions held out, and 0.75 against 0.70 with random groups. See [the results](../results/hbv-regional.md).
- It fails in many groundwater-fed catchments, so these need better inputs or another model before ungauged use.
