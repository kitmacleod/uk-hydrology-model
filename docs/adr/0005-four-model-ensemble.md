# 0005. Use a four-model ensemble

**Status:** Proposed, 24 December 2026

## Context
In Great Britain, [an ensemble of four conceptual structures beat each one alone](https://hess.copernicus.org/articles/23/4011/2019/hess-23-4011-2019.html) over 1,013 catchments. [LSTMs reach a median daily NSE of 0.88](https://hess.copernicus.org/articles/25/5517/2021/), but [a 2026 preprint finds an LSTM underestimating flood magnitudes by about 30%](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-5890/egusphere-2026-5890.pdf).

An ensemble helps most when its members fail differently.

## Decision
| Member | Contribution | Order |
| --- | --- | --- |
| HBV-type | Snow, simple storage, cheap | 1 |
| TOPMODEL-type | Saturation-excess runoff driven by topography | 2 |
| LSTM | Accuracy at gauges | Parked |
| Wflow_sbm | Physically based soil moisture and lateral flow | 3 |

The LSTM is parked (Kit, 30 December 2026), because there is no graphics card to train it on yet. Simpler models come first. The next to add will probably be the GR models in [airGR](https://hydrogr.github.io/airGR/), but no work on them has started.

Each member must improve the blend on held-out data to stay.

## Consequences
- Conceptual members share one interface and one set of tests.
- None represents regional Chalk groundwater well. This is the main known gap in the design.
- Grid-to-Grid and SHETRAN are external benchmarks, not members.
