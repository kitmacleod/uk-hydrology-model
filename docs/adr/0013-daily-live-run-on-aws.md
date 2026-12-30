# 0013. Daily live run on AWS

**Status:** Proposed, 30 December 2026

## Context
Kit wants a live proof of concept on AWS, at the lowest cost (0004). HBV runs daily for 620 gauged catchments, but it was calibrated on CEH-GEAR rain and CHESS temperature and evaporation, which end in 2019. Live inputs differ, and the model's soil and groundwater stores need realistic starting levels.

## Decision
**Weather.** Rain and temperature come from the first six hours of successive UKV forecasts, for days running from 09:00 to 09:00 UTC. They are averaged to catchments using weights worked out in advance.

**Evaporation** is estimated from temperature with the Oudin formula, scaled by month to CHESS. Reading radiation, wind and humidity from UKV would add several times more data for little gain (see below).

**Matching the calibration data.** UKV is adjusted to HadUK-Grid over 2025, and HadUK-Grid to CEH-GEAR and CHESS over 1988–1997. Rain gets one factor per catchment. Temperature gets a monthly shift.

**Starting levels.** HBV is run from 1990 on HadUK-Grid, then on UKV from January 2026. Its stores on 30 September 2026 are saved with the code.

**The daily job** keeps all weather since 1 October 2026 and re-runs HBV over the whole period each day. No model state passes from one day to the next, so a failed day repairs itself and a repeated run gives the same answer.

**Hosting.** One Lambda function runs at 10:30 UTC. It saves the results as JSON in the private bucket, with the version and git commit that made them. An alarm emails if a run fails, falls behind or does not happen. GitHub deploys the code from `main`.

**Measured flows** come from the Environment Agency's and SEPA's live services, for comparison only. If one is down, the run continues and says so. SEPA does not publish the gauge numbers CAMELS-GB uses, so its series were matched by location and by agreement of a past year's flows (`ukhydro.sepa`).

## Alternatives not used
- **Radar rain:** 96 files a day against 24, and it needs correcting against gauges. Worth testing later.
- **JAX on Lambda:** its library alone is 294 MB, over the 250 MB limit for a zip package. The same equations run on numpy instead. A container would also work, but adds an image store to pay for and look after.
- **Saving model state each day:** less computing, but one bad day would carry forward.
- **Running on GitHub's machines:** free, but not on AWS, where the project is to be hosted (0003).

## Consequences
- The weather is a short forecast, not a measurement, so local storms can be misplaced.
- One year of overlap sets the rain factors, so they include some of 2025's particular weather.
- The start date should move forward about once a year, by running `ukhydro.live_setup` again.
- Catchments wholly in Wales have simulated flows but no live gauges: Natural Resources Wales needs a registered key.
