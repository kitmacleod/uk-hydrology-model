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
