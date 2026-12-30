# Live weather and the 2026 flow check

30 December 2026. Can HBV, calibrated on past gauge-based weather, run on live Met Office forecasts? Yes, but only after its rain is corrected.

## Rain
UKV rain was compared with the Met Office's monthly district totals, which come from rain gauges, over our 620 catchments. The latest months of those totals are provisional.

| UKV rain divided by measured | 2025 | January to November 2026 |
| --- | --- | --- |
| Northern Scotland | 1.05 | 1.15 |
| Eastern Scotland | 1.12 | 1.30 |
| Western Scotland | 1.00 | 1.15 |
| East and north-east England | 1.10 | 1.26 |
| North-west England and north Wales | 0.99 | 1.12 |
| Midlands | 1.16 | 1.24 |
| East Anglia | 1.26 | 1.30 |
| South-west England and south Wales | 1.04 | 1.07 |
| South-east and central southern England | 1.17 | 1.11 |

- **The excess grew** in eight of nine districts. UKV's software version changed in early 2026, which may be the cause, but this was not tested.
- **Forecast age explains little.** In January 2026, rain in the first three hours of a forecast was about 7% higher than in hours 4 to 12.
- **Correction.** Each district gets one factor, from the last 12 measured months. The median is 0.89.

## Flow
HBV was run through 2026 with factors from 2025 only, then compared with 212 live gauges: 141 in Scotland and 71 in England. The English ones are those downloaded before the service limited our requests, not a designed sample.

| Median | NSE | KGE | Volume against measured | Catchments with NSE below 0 |
| --- | --- | --- | --- | --- |
| Unadjusted UKV rain | 0.58 | 0.51 | 1.37 | 24 |
| UKV rain with 2025 factors | 0.70 | 0.71 | 1.19 | 8 |
| Same catchments in the 1998–2008 test, past weather | 0.81 | 0.88 | | |

Flows were still 19% too high because the rain excess grew after 2025. With factors taken from 2026 itself, the median volume error fell to 1% in Scotland and 9% in England. That is not a fair test, but it shows that keeping the factors recent matters. Live flow values are provisional.

## Other choices tested
| Choice | Effect on median test NSE, 1998–2008 |
| --- | --- |
| Evaporation from temperature, not CHESS | -0.002 |
| Evaporation as a fixed seasonal cycle | -0.004 |
| HadUK-Grid rain, scaled, not CEH-GEAR | -0.002 |

- **Temperature** needs no correction: UKV district means were within 0.4 °C of measurements.
- **Weather radar** was nearer the measured rain in 2026 (7% high on average, against UKV's 18%), but not in every district: 16% low in the south-west. Averaging it with UKV gave the best fair scores: median NSE 0.72 in Scotland and 0.76 in England, against 0.66 and 0.64 for UKV alone in the same simplified run. It is the most promising next improvement, at four times as many files.

## Not checked
- Anything on AWS.
- Catchment-by-catchment rain factors. HadUK-Grid grids for 2025 would allow them, but need a CEDA login.
- Welsh gauges, which need a registered key.
