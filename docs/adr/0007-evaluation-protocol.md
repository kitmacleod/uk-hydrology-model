# 0007. Daily benchmark first, with fixed test periods

**Status:** Proposed, 24 December 2026

## Context
The live system will be hourly, but most published British results are daily. Starting hourly would leave no way to tell a coding error from a hard problem. CAMELS-GB v2 also has no hourly evaporation.

[Lees et al. (2021)](https://hess.copernicus.org/articles/25/5517/2021/) state 1988–1997 for training, 1975–1980 for validation and 1998–2008 for testing. Their conceptual benchmarks were calibrated on data that included the test period, so those scores are flattering.

## Decision
| Use | Period |
| --- | --- |
| Warm-up | 1 October 1970 to 31 December 1974 |
| Validation | 1 January 1975 to 31 December 1980 |
| Training | 1 January 1988 to 31 December 1997 |
| Test | 1 January 1998 to 31 December 2008 |
| Locked | 1 January 2009 to 30 September 2022 |

- The daily benchmark uses CEH-GEAR rainfall and CHESS evaporation and temperature, the same family as Lees et al. (2021).
- The locked period is opened once, for the final version of each model.
- One fifth of catchments are also held out entirely, for testing ungauged prediction.
- Every score is reported per catchment as well as by median, with the number of catchments.

## Consequences
- CEH-GEAR and CHESS end in 2019, so locked-period runs need HadUK-Grid and Hydro-PE inputs. The change of inputs must be tested separately from the models.
- Our conceptual scores may be lower than published ones, because ours never see the test period.
- An hourly protocol needs its own record.
