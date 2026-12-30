# Where HBV and TOPMODEL do better or worse

30 December 2026. The aim here is to learn from the errors, not to raise a score. Patterns were looked for in 1975–1980, which includes the 1976 drought, then checked in 1998–2008. Both models use their calibrated parameters from 1988–1997. Later years stay locked.

**In short**
- **TOPMODEL is as good as HBV where its assumptions should hold:** in wet, near-natural catchments the median test NSE is 0.86 for both, with 8 parameters against 14. It has the smaller error in winter and after wet weather.
- **It falls behind when the ground is wetting up**, most of all in autumn and in drier catchments.
- **HBV's better scores in drier catchments are partly for the wrong reasons.** Its recessions there have the wrong shape.
- **Flow identifies about 5 of TOPMODEL's 8 parameters and 6 of HBV's 14.** HBV's extra parameters are mostly not something the flow record can tell us about.

## When each model has the smaller error

![Share of catchments where TOPMODEL has the smaller error, by season, wetness and limb of the hydrograph.](figures/who-is-better.png)

Error is the mean squared error of the square root of flow. The two dots are the two periods. "Wet" catchments have potential evaporation below 0.45 of rain and "dry" ones above 0.7. "Chalk" means that Chalk underlies more than half the catchment. Neighbouring gauges are not independent, so differences of a few percent mean little.

The errors behind this are consistent. TOPMODEL gives too much flow in autumn (+8% in 1975–1980, +5% in 1998–2008) and too little in spring (-10%, -9%). HBV is within 2% in both seasons. HBV's own clear bias is at low flow: 13% too much on falling days below the median, against 4% for TOPMODEL.

This pattern is what the theory would lead one to expect. TOPMODEL treats the water table as a series of steady states, with the whole hillslope connected. That is reasonable in a wet winter and poor when a dry catchment is wetting up. We have not shown that this is the cause.

**One cause ruled out.** Evaporation in our TOPMODEL falls in proportion to the water left in the root zone. Too little drying in summer would explain wet autumns. So we recalibrated it with evaporation at the full potential rate until the root zone empties. Autumn got worse (+10%), and median validation NSE fell from 0.78 to 0.76. The original rule stays.

## The shape of recessions

On days after dry weather, -dQ/dt = aQ^b ([Brutsaert and Nieber, 1977](https://doi.org/10.1029/WR013i003p00637)). A linear store has b = 1 and TOPMODEL's exponential store has b = 2. Medians for 1998–2008:

| Catchments | Observed | HBV | TOPMODEL | TOPMODEL closer to observed |
| --- | --- | --- | --- | --- |
| Wet | 1.6 | 2.0 | 1.9 | 71% |
| Middling | 1.4 | 2.0 | 1.5 | 76% |
| Dry, not Chalk | 1.3 | 2.8 | 1.2 | 93% |
| Chalk | 0.7 | 1.7 | 1.0 | 96% |

- TOPMODEL is closer in 81% of catchments, and in 68% in 1975–1980. HBV has the smaller error on falling flows in dry catchments, yet the wrong curvature.
- Observed Chalk recessions have b below 1. Neither structure represents that well.
- We expected TOPMODEL to score better where observed b is close to 2. It does not (rank correlation with its NSE advantage -0.23 in 1975–1980).
- Daily flows, gauge resolution and evaporation all affect b, so compare the columns rather than reading each value on its own.

## Which parameters the flow identifies

This follows GLUE ([Beven and Binley, 1992](https://doi.org/10.1002/hyp.3360060305)). For 132 near-natural catchments we ran 50,000 parameter sets of each model, spread evenly over the ranges. We kept the sets that scored within 0.1 of the best one found, on the same measure as calibration. The figure shows how far the kept values differ from the values tried (the Kolmogorov–Smirnov distance).

![How far each parameter is narrowed by the flow record, by type of catchment.](figures/identifiability.png)

Median distance, with the number of catchments in brackets.

- **`m` is identified**, most clearly in drier catchments. It controls how fast drainage falls as the ground dries, and it is the heart of TOPMODEL.
- **`srmax` cannot be identified in wet catchments**, where the root zone seldom dries. It can in dry ones and on the Chalk.
- **The snow parameters are not identified in either model.**
- **`leak` is among the best identified in TOPMODEL.** That is a warning. It closes the water balance, so it can also absorb errors in rain, evaporation and flow.
- **`td` is weakly identified**, so it is a candidate to fix or remove.
- Good parameter sets are easy to find. The median catchment keeps 354 of 50,000 for TOPMODEL and 428 for HBV, and the best random set scores about the same in both (0.91). A single "best" set is therefore not something to interpret.
- The 5–95% limits from the kept sets contain 84% of observed days for TOPMODEL and 90% for HBV in 1975–1980.

The threshold is a judgement. With half the margin, 6 of 8 and 7 of 14 parameters pass a distance of 0.2; with twice the margin, 3 and 4 do. The order of the parameters changes little (rank correlation 0.8 or more). Where few sets are kept, distances come out too high.

## What this suggests
1. Trim before adding. Fixing the snow parameters, and perhaps `td`, would leave TOPMODEL with about five parameters.
2. Look at autumn wetting-up as a question of structure, for example by letting only part of the hillslope connect when dry, as in Dynamic TOPMODEL ([Beven and Freer, 2001](https://doi.org/10.1002/hyp.252)). Test it in the drier catchments.
3. Use hourly data to judge the timing of peaks. Daily data cannot.

**Limits**
- These are daily, lumped models with one set of stores. A TOPMODEL solved by topographic class could behave differently.
- The 1975–1980 years also chose between calibration starts, so they are not fully independent. 1998–2008 is.
- Observed flow was taken as true. The rating uncertainty that CAMELS-GB gives for some gauges was not used, and it matters most for high flows.
- The code is reviewed only by its author.

**Reproduce**
```
uv run python -m ukhydro.compare data/camels_gb_v2 results/compare_test.csv test runs/hbv_local.nc runs/topmodel_local.nc
uv run python -m ukhydro.glue data/camels_gb_v2 runs/glue --model topmodel
uv run python docs/results/figures/compare_models.py
```
Tables: [1975–1980](../../results/compare_validation.csv), [1998–2008](../../results/compare_test.csv), [TOPMODEL parameters](../../results/glue_topmodel.csv), [HBV parameters](../../results/glue_hbv.csv). GLUE ran in four parts with `--part`, joined, with the catchment group added. The evaporation test was a one-line change and is not in the code.
