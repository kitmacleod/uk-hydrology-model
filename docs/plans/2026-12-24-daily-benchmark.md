# Daily benchmark implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: use superpowers:subagent-driven-development or superpowers:executing-plans to work through this plan task by task.

**Goal:** Train an HBV-type model and an LSTM on daily CAMELS-GB v2 data, blend them, and report skill against published results.

**Architecture:** Raw CSVs become one NetCDF file per catchment. Both models read those files and write simulated flow in one shared format. Evaluation reads only that format, so later models plug in unchanged.

**Tech stack:** Python 3.12, uv, xarray, pandas, JAX, optax, NeuralHydrology 1.13, pytest.

**Spec:** [overall plan](https://claude.ai/artifact/Ac4Ck9gKCuG3vGiTLou3nZ) and [ADRs 0002 to 0007](../adr/README.md).

## Scope

This covers phase 2 of the overall plan at a daily step. Hourly models, live data and the TOPMODEL-type model each get their own plan. The live archive is separate and already drafted in `infra/bootstrap.yaml`.

Done when:
- The LSTM's median test NSE is within 0.03 of the 0.88 in Lees et al. (2021), or the gap is explained.
- The blend beats both members on median KGE over the test period.
- HBV with learned parameters beats nearest-neighbour parameter transfer on held-out catchments.

## Global constraints

- No paid services. Data and training stay off AWS.
- Periods exactly as in [ADR 0007](../adr/0007-evaluation-protocol.md). Code must refuse to read the locked period (from 1 January 2009) unless given `unlock=True`.
- Flow is in mm/day. Missing flow stays `NaN` and is never filled.
- Catchment ids are strings everywhere.
- No raw or derived data in git.
- Do not copy code from mhpi/dhbv2 (non-commercial licence).

## Facts about the data

Checked against the downloaded daily files on 25 December 2026.

| Check | Result |
| --- | --- |
| Catchments | 671, each with 18,993 days from 1 October 1970 to 30 September 2022 |
| At least 80% of training days have flow | 620 catchments |
| At least 80% of test days have flow | 662 catchments |
| Negative flows | None |
| CEH-GEAR rain, CHESS evaporation and temperature | End on 31 December 2019 |
| HadUK-Grid rain and temperature, Hydro-PE | Complete for the whole record |
| `hydrometry_attributes.csv` | Rows for gauges 27038 and 42010 have unquoted commas in the last column, which breaks a normal CSV read |

The daily files and attributes are about 0.8 GB. The hourly files take the full dataset to 11.4 GB and are not needed here.

## Review focus

1. The two malformed attribute rows must load with every catchment present, not be dropped.
2. A catchment with no flow in a period must score `NaN` and be counted, not crash or score zero.
3. A dry spell must not produce `NaN` gradients in HBV when a store reaches zero.
4. Scaling values must come from training days and training catchments only.
5. A partly downloaded file must fail its checksum, not be read.

## Files

| File | Responsibility |
| --- | --- |
| `src/ukhydro/camels.py` | Download, verify and load CAMELS-GB v2 |
| `src/ukhydro/protocol.py` | Periods, catchment folds, the lock |
| `src/ukhydro/metrics.py` | Scores |
| `src/ukhydro/hbv.py` | HBV-type model |
| `src/ukhydro/regional.py` | Learn HBV parameters from attributes |
| `src/ukhydro/lstm.py` | Write NeuralHydrology inputs and configs; read results |
| `src/ukhydro/blend.py` | Combine simulations |
| `src/ukhydro/report.py` | Tables and maps |

**Shared simulation format:** a NetCDF file with variable `q_sim` (mm/day) on dimensions `gauge_id` (string) and `date`, and attributes `model`, `split` and `git_commit`.

---

### Task 1: Load the data

**Files:** create `pyproject.toml`, `src/ukhydro/camels.py`, `tests/test_camels.py`, `.gitignore`, `.github/workflows/test.yml`

**Produces:**
- `download(dest: Path, include_hourly: bool = False) -> None`
- `load_attributes(root: Path) -> pd.DataFrame`, indexed by string `gauge_id`
- `load_daily(root: Path, gauge_id: str) -> pd.DataFrame`, indexed by `date`

- [ ] Write failing tests:
    - `test_malformed_rows_kept`: a 33-column fixture with an extra comma in the last field loads with the text rejoined.
    - `test_ids_are_strings`: ids come back as `"27038"`, not `27038`.
    - `test_bad_checksum_rejected`: a truncated file raises `ValueError` and leaves nothing at the final path.
- [ ] Run `uv run pytest tests/test_camels.py`. Expect import failures.
- [ ] Implement. File names and SHA-256 values come from `ro-crate-metadata.json` in the [supporting information](https://data-package.ceh.ac.uk/sd/9a46d428-958f-4ac1-86eb-94eee70c0955.zip); files come from the [EIDC datastore](https://catalogue.ceh.ac.uk/datastore/eidchub/9a46d428-958f-4ac1-86eb-94eee70c0955/). Use at most 4 connections.
- [ ] Run the tests, then run the real download and assert 671 catchments. Commit.

### Task 2: Fix the evaluation protocol

**Files:** create `src/ukhydro/protocol.py`, `src/ukhydro/metrics.py`, `tests/test_protocol.py`, `tests/test_metrics.py`

**Produces:**
- `PERIODS: dict[str, tuple[str, str]]` with keys `warmup`, `validation`, `train`, `test`, `locked`
- `select(df, period: str, unlock: bool = False) -> pd.DataFrame`
- `folds(gauge_ids: list[str], k: int = 5, seed: int = 2026) -> dict[str, int]`
- `nse(obs, sim)`, `kge(obs, sim)`, `pbias(obs, sim)`, `peak_error(obs, sim)`, `low_flow_bias(obs, sim)`, each returning `float`

- [ ] Write failing tests:
    - `test_locked_period_refused`: `select(df, "locked")` raises `PermissionError`.
    - `test_periods_do_not_overlap`.
    - `test_folds_stable`: the same ids in any order give the same folds.
    - `test_perfect_scores`: NSE and KGE are 1, and the biases are 0.
    - `test_mean_flow_nse_is_zero`.
    - `test_no_observations_gives_nan`.
- [ ] Implement. KGE is the 2009 form. `peak_error` is the median percentage error over each water year's largest observed flow, comparing the largest simulated value within one day either side. `low_flow_bias` is the percentage bias over days at or below the observed flow exceeded 90% of the time.
- [ ] Run the tests. Commit.

### Task 3: HBV-type model

**Files:** create `src/ukhydro/hbv.py`, `tests/test_hbv.py`

**Produces:**
- `PARAMS: dict[str, tuple[float, float]]`
- `simulate(params: dict[str, Array], p: Array, pet: Array, t: Array) -> tuple[Array, dict[str, Array]]`, for time-first arrays with any trailing dimensions; returns flow and stores

| Parameter | Range | Meaning |
| --- | --- | --- |
| `tt` | -2 to 2 °C | Rain/snow and melt threshold |
| `cfmax` | 0.5 to 8 mm/°C/day | Melt factor |
| `cfr`, `cwh` | 0 to 0.1, 0 to 0.2 | Refreezing, snow water holding |
| `fc` | 50 to 800 mm | Soil storage |
| `lp` | 0.2 to 1 | Soil wetness at which evaporation reaches potential |
| `beta` | 1 to 6 | Recharge shape |
| `perc` | 0 to 10 mm/day | Percolation to the lower store |
| `uzl` | 0 to 100 mm | Quick-flow threshold |
| `k0` > `k1` > `k2` | 0.05–0.9, 0.01–0.4, 0.0005–0.1 per day | Recession rates |
| `maxbas` | 1 to 7 days | Triangular routing length |
| `gw_loss` | -0.5 to 0.5 mm/day per 100 mm of lower store | Groundwater leaving or entering the catchment |

The ranges are starting values set for this plan. Widen one if many catchments sit at its limit. `gw_loss` is not in standard HBV. It is there because seven CAMELS-GB v2 catchments have runoff ratios above one, and many Chalk catchments do not close their water balance.

- [ ] Write failing tests:
    - `test_water_balance`: with `gw_loss = 0`, precipitation equals flow, evaporation and storage change to within 0.01 mm over 10 years, before routing.
    - `test_no_rain_recession`: flow never rises without rain or melt.
    - `test_snow_delays_runoff`: rain at -5 °C gives no flow until temperatures rise.
    - `test_gradients_finite`: after 200 dry days at 5 mm/day evaporation, every gradient is finite.
    - `test_batch_matches_single`.
- [ ] Implement with `jax.lax.scan`, following [Seibert and Vis (2012)](https://hess.copernicus.org/articles/16/3315/2012/hess-16-3315-2012.pdf). Reparameterise so that `k0 > k1 > k2` always holds. Use 64-bit floats in tests.
- [ ] Compare with an independent HBV on three catchments with identical parameters and `gw_loss = 0`. Differences should come only from documented choices, such as the order of updates.
- [ ] Run the tests. Commit.

### Task 4: Calibrate HBV per catchment

**Files:** create `src/ukhydro/calibrate.py`, `tests/test_calibrate.py`

**Consumes:** `simulate`, `select`, `kge`. **Produces:** `calibrate(gauge_ids: list[str], seed: int) -> pd.DataFrame` of parameters.

- [ ] Write failing test `test_recovers_known_flow`: calibrating on flow made by the model itself reaches KGE above 0.99.
- [ ] Implement with Adam from 16 random starts per catchment, all catchments batched. The loss is the average of `1 - KGE` on flow and on the square root of flow. Choose the start with the best validation KGE.
- [ ] Run for all catchments with enough data. Record how many parameters sit at a limit. Save `hbv_local` simulations. Commit code and the summary table.

### Task 5: Learn HBV parameters from catchment attributes

**Files:** create `src/ukhydro/regional.py`, `tests/test_regional.py`

**Produces:** `fit(train_ids, seed) -> Model`; `predict(model, attributes) -> dict[str, Array]`

- [ ] Write failing tests:
    - `test_scaling_uses_training_catchments_only`.
    - `test_flow_derived_attributes_excluded`: the inputs contain no column from the hydrologic attributes file, since those are calculated from the flow being predicted.
    - `test_parameters_within_ranges`.
- [ ] Implement a network with two hidden layers of 64 units, from topography, climate, soil, land cover and hydrogeology attributes to HBV parameters. Train all catchments together with the Task 4 loss.
- [ ] Run once on all catchments and once per fold. Compare the folds with copying `hbv_local` parameters from the nearest training gauge. Commit.

### Task 6: LSTM

**Parked, 30 December 2026.** Needs a graphics card.

**Files:** create `src/ukhydro/lstm.py`, `configs/lstm_daily.yml`, `tests/test_lstm.py`

**Produces:** `export_generic_dataset(root, out)` and `import_results(run_dirs) -> xr.Dataset` in the shared format

NeuralHydrology's CAMELS-GB loader expects the version 1 folder layout, so export to its generic dataset format instead.

Settings from Lees et al. (2021): hidden size 64, sequence length 365, dropout 0.4, 30 epochs, basin-averaged NSE loss, eight seeds. Learning rate 0.001 and batch size 256 are choices made here.

- [ ] Write failing tests: `test_export_round_trip`, and `test_config_periods_match_protocol`, which compares the YAML dates with `PERIODS`.
- [ ] Implement. Smoke-test with 10 catchments and 1 epoch on CPU.
- [ ] Train eight seeds on a GPU, then one seed per fold. On a 4-core CPU one seed would take about 73 hours, estimated from 40 timed steps. Commit code, configs and scores, not weights.

### Task 7: Blend

**Files:** create `src/ukhydro/blend.py`, `tests/test_blend.py`

**Produces:** `fit_weights(sims, obs) -> xr.DataArray`; `blend(sims, weights) -> xr.Dataset`

- [ ] Write failing tests: `test_weights_sum_to_one`, `test_weights_not_negative`, and `test_equal_when_no_validation_flow`.
- [ ] Implement three versions: equal weights, one national weight, and weights per catchment. Fit on the validation period only.
- [ ] Choose the version by cross-validation inside the validation period. Commit.

### Task 8: Report

**Files:** create `src/ukhydro/report.py`, `docs/results/daily-benchmark.md`, `tests/test_report.py`

- [ ] Write failing test `test_missing_scores_are_counted`: the table states how many catchments have a score and how many do not.
- [ ] Produce, for the test period: median and quartiles for each score and model; the share of catchments with NSE above 0.5; maps of KGE; and results split by baseflow index, by the UK Benchmark Network flag and by reservoir influence.
- [ ] Compare with Lees et al. (2021) on NSE. State that their 518 benchmark catchments and version 1 data differ from ours.
- [ ] Update ADRs 0005 and 0006 if the results contradict them. Commit.

The locked period stays closed until the results have been reviewed.
