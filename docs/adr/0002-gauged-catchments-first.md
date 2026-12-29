# 0002. Start with gauged catchments

**Status:** Accepted, 24 December 2026

## Context
Three starting points were considered:

| Option | For | Against |
| --- | --- | --- |
| Gauged catchments | Skill can be tested straight away against published results | No national map at first |
| 1 km grid for the whole country | National coverage from the start | Harder to calibrate; slow to show whether it works |
| One region, end to end | Proves every part early | Few catchments to learn from |

## Decision
Start with the 671 catchments in CAMELS-GB v2. Extend to every river reach once the models are shown to work.

## Consequences
- The first models are lumped: one set of stores per catchment, driven by catchment-average weather.
- Parameters must be learned from catchment attributes, so that they can later be applied where there is no gauge.
- CAMELS-GB v2 has no Northern Ireland catchments. They come later, probably through UK-Flow15.
