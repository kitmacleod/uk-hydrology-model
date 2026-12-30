import numpy as np
import pandas as pd
import pytest

from ukhydro import metrics as m

DATES = pd.date_range("1990-10-01", "1995-09-30")


@pytest.fixture
def obs():
    rng = np.random.default_rng(0)
    return pd.Series(rng.gamma(0.5, 4, len(DATES)) + 0.1, DATES)


def test_perfect_scores(obs):
    assert m.nse(obs, obs) == pytest.approx(1)
    assert m.kge(obs, obs) == pytest.approx(1)
    for f in (m.pbias, m.peak_error, m.low_flow_bias):
        assert f(obs, obs) == pytest.approx(0)


def test_mean_flow_nse_is_zero(obs):
    assert m.nse(obs, obs * 0 + obs.mean()) == pytest.approx(0)


def test_doubled_flow(obs):
    sim = 2 * obs
    assert m.kge(obs, sim) == pytest.approx(1 - np.sqrt(2))  # r=1, alpha=beta=2
    for f in (m.pbias, m.peak_error, m.low_flow_bias):
        assert f(obs, sim) == pytest.approx(100)


def test_no_observations_gives_nan(obs):
    for f in (m.nse, m.kge, m.pbias, m.peak_error, m.low_flow_bias):
        assert np.isnan(f(obs * np.nan, obs))


def test_gaps_are_skipped_but_missing_simulation_is_not_hidden(obs):
    gappy = obs.copy()
    gappy.iloc[::7] = np.nan
    assert m.kge(gappy, obs) == pytest.approx(1)
    assert np.isnan(m.kge(obs, gappy))


def test_peak_may_be_a_day_out(obs):
    assert m.peak_error(obs, obs.shift(1).bfill()) == pytest.approx(0)
    assert m.peak_error(obs, obs.shift(3).bfill()) < -20


def test_peak_ignores_years_mostly_unobserved(obs):
    gappy = obs.copy()
    gappy.loc["1990-10-01":"1994-09-30"] = np.nan  # leaves one whole year
    gappy.loc["1990-10-01":"1990-10-20"] = 0.1  # twenty days are not a year's peak
    sim = obs.copy()
    sim.loc[:"1994-09-30"] = 50
    assert m.peak_error(gappy, sim) == pytest.approx(0)


ZERO_WHEN_PERFECT = (m.fdc_high, m.fdc_mid, m.fdc_low, m.bfi_error, m.peak_timing)


def test_new_measures_are_perfect_for_a_perfect_simulation(obs):
    for f in (m.kge_r, m.kge_alpha, m.kge_beta, m.log_nse):
        assert f(obs, obs) == pytest.approx(1)
    for f in ZERO_WHEN_PERFECT:
        assert f(obs, obs) == pytest.approx(0)


def test_new_measures_are_blank_without_observations(obs):
    for f in (m.kge_r, m.kge_alpha, m.kge_beta, m.log_nse, *ZERO_WHEN_PERFECT):
        assert np.isnan(f(obs * np.nan, obs))


def test_doubled_flow_changes_volume_not_shape(obs):
    sim = 2 * obs
    assert (m.kge_r(obs, sim), m.kge_alpha(obs, sim), m.kge_beta(obs, sim)) == pytest.approx((1, 2, 2))
    assert m.fdc_high(obs, sim) == pytest.approx(100)
    assert m.fdc_low(obs, sim) == pytest.approx(100)
    assert m.bfi_error(obs, sim) == pytest.approx(0)
    assert m.peak_timing(obs, sim) == 0


def test_log_nse_notices_low_flows_that_nse_does_not(obs):
    low = obs < obs.quantile(0.3)
    sim = obs.where(~low, obs * 4)
    assert m.nse(obs, sim) > 0.95
    assert m.log_nse(obs, sim) < 0.9


def test_duration_curve_slope_shows_a_flashier_river(obs):
    assert m.fdc_mid(obs, obs ** 1.5) > 20


def test_smoother_flow_has_more_baseflow(obs):
    assert m.bfi_error(obs, obs.rolling(20, min_periods=1).mean()) > 0.1


def test_baseflow_never_exceeds_flow(obs):
    q = obs.to_numpy()
    base = m._baseflow(q)
    assert len(base) == len(q)
    assert (base <= q + 1e-9).all()


def test_baseflow_index_skips_gaps_in_both_series(obs):
    gappy = obs.copy()
    gappy.iloc[400:420] = np.nan
    sim = obs.copy()
    sim.iloc[405:415] = 500  # only where nothing was observed
    assert m.bfi_error(gappy, sim) == pytest.approx(0)


def test_peak_timing_counts_days_either_way(obs):
    assert m.peak_timing(obs, obs.shift(2).bfill()) == pytest.approx(2, abs=0.5)
    assert m.peak_timing(obs, obs.shift(-2).ffill()) == pytest.approx(2, abs=0.5)
