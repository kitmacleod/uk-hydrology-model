# 0013. Daily live run on AWS

**Status:** Proposed, 30 December 2026

## Context
Kit wants a live proof of concept on AWS, at the lowest cost (0004). HBV runs daily for 620 gauged catchments, but it was calibrated on CEH-GEAR rain and CHESS temperature and evaporation, which end in 2019. Live inputs differ, and the model's soil and groundwater stores need realistic starting levels.

## Decision
**Weather.** Rain and temperature come from the first six hours of successive UKV forecasts, for days running from 09:00 to 09:00 UTC. They are averaged to catchments using weights worked out in advance.

**Evaporation** is estimated from temperature with the Oudin formula, scaled by month to CHESS. Reading radiation, wind and humidity from UKV would add several times more data for little gain (see below).

**Matching the calibration data.** UKV gives more rain than gauges measure: 18% more over our catchments in 2026. Each of nine Met Office districts gets one rain factor, from the last 12 months of measured totals. A second factor per catchment matches HadUK-Grid to CEH-GEAR.

**Starting levels.** HBV is run from 1990 on the HadUK-Grid weather in CAMELS-GB. From October 2022 until UKV's archive begins in December 2024, it uses the weather of four years earlier with each month's rain scaled to the measured district total. UKV follows, scaled the same way. The stores on 30 September 2026 are saved with the code.

**The daily job** keeps all weather since 1 October 2026 and re-runs HBV over the whole period each day. No model state passes from one day to the next, so a failed day repairs itself and a repeated run gives the same answer.

**Hosting.** One Lambda function runs at 10:30 UTC. It saves the results as JSON in the private bucket, with the version and git commit that made them. An alarm emails if a run fails, falls behind or does not happen. GitHub deploys the code from `main`.

**Measured flows** come from the Environment Agency's and SEPA's live services, for comparison only. If one is down, the run continues and says so. SEPA does not publish the gauge numbers CAMELS-GB uses, so its series were matched by location and by agreement of a past year's flows (`ukhydro.sepa`).

## Alternatives not used
- **Radar rain:** averaging it with UKV scored better in 2026, but needs four times as many rain files. It is the first improvement to make once this runs.
- **HadUK-Grid grids for the gap:** they would give a factor per catchment, but need a CEDA login that lasts three days. District totals are open and updated monthly.
- **JAX on Lambda:** its library alone is 294 MB, over the 250 MB limit for a zip package. The same equations run on numpy instead. A container would also work, but adds an image store to pay for and look after.
- **Saving model state each day:** less computing, but one bad day would carry forward. See 0017 for the costs, and a safer design for slower models.
- **Running on GitHub's machines:** free, but not on AWS, where the project is to be hosted (0003).

## Consequences
- The weather is a short forecast, not a measurement, so local storms can be misplaced.
- **The rain factors go out of date** when the Met Office changes UKV. `ukhydro.live_setup` should be run again every few months, which also moves the start date forward.
- In a fair test on 2026, median NSE was 0.70, against 0.81 for the same catchments on past weather. See [the results](../results/live-inputs.md).
- Catchments wholly in Wales have simulated flows but no live gauges: Natural Resources Wales needs a registered key.
