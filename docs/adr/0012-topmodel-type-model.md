# 0012. TOPMODEL-type model as the second ensemble member

**Status:** Proposed, 30 December 2026. Kit asked for a simpler model such as TOPMODEL before the LSTM. The choices below are not yet confirmed.

## Context
The second member of the ensemble (0005) should turn rain into flow in a different way from HBV. In [TOPMODEL](https://doi.org/10.1080/02626667909491834) (Beven and Kirkby, 1979), ground that is low or gently sloping saturates first, and rain falling there runs straight off.

## Decision
- **One set of stores per catchment**, not one per slope class. It is cheap and can be fitted the same way as HBV. Each catchment's topographic index still sets how much ground is saturated.
- **Topographic index from [OS Terrain 50](https://osdatahub.os.uk/downloads/open/Terrain50)** (Open Government Licence), sharing water between all lower neighbours ([Quinn et al., 1991](https://doi.org/10.1002/hyp.3360050106)). A 50 m grid is coarse for hillslopes, but it is free and covers Great Britain.
- **Snow, routing and calibration are shared with HBV**, so differences in score come from how the ground is modelled.
- **Groundwater can leave or enter the catchment**, as in our HBV. This is not in TOPMODEL.
- Eight parameters are fitted. HBV has 14.
- **The two models are averaged with equal weights.** Fitted weights can wait until there are more members.

## Consequences
- TOPMODEL alone scores slightly below HBV. The average beats both in most catchments, by a small margin, so it meets the test in 0005 for staying in the ensemble. See [the results](../results/topmodel-local.md).
- Peaks stay too low, so the ensemble still needs a member or a correction that addresses them.
- It only runs where there is a gauge to calibrate on. Learning its parameters for ungauged rivers, as in 0010, has not been done.
- It can start from saved stores and run without JAX, like HBV, so the live run can use it.
