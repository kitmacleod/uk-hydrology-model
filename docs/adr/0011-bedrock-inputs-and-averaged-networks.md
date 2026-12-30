# 0011. Add bedrock aquifers and average several networks

**Status:** Accepted by Kit, 30 December 2026. Changes the inputs and the single network in [0010](0010-learn-hbv-parameters-from-attributes.md).

## Context
With a whole region held out, learned parameters failed in groundwater-fed catchments. HBV itself was not the cause: calibrated on local flow it scores 0.81 there. The CAMELS-GB hydrogeology attributes describe the surface layer, so Chalk under clay counts as "no groundwater". For the Mimram at Panshanger Park that is 53% of the catchment, although 97% is on Chalk.

## Decision
- Add eight inputs: the share of each catchment on Chalk and on each other bedrock class, from the [BGS Hydrogeology 625k map](https://www.bgs.ac.uk/datasets/hydrogeology-625k/) (Open Government Licence).
- Average the flows of four networks, two with the bedrock inputs and two without. Bedrock inputs help the Chalk but on their own make some other catchments worse. The two kinds fail in different places.
- HBV's structure does not change.

This was chosen on 1975–1980 flows of held-out catchments, from old inputs, bedrock added, two shorter input sets, and averages of them. The test years were scored once, after the choice.

## Alternatives not used
- Bedrock shares and BFIHOST from the National River Flow Archive. Its licence limits redistribution and must be accepted by the project owner. BFIHOST is also fitted to observed baseflow, which would leak flow data into an ungauged test.

## Consequences
- Median test NSE with a region held out rises from 0.73 to 0.76, and from -0.65 to 0.13 where baseflow index is above 0.8. See [the results](../results/hbv-regional.md).
- Training takes four times as long. It is still under 20 minutes per region on one core.
- Averaging flattens extremes: peaks are now 24% too low instead of 22%.
- The remaining failures are mostly wrong water volume, where groundwater crosses the surface boundary. More attributes of the surface catchment will not fix that.
