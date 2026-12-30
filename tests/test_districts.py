import numpy as np
import pandas as pd
import pytest

from ukhydro import districts, live_setup

FILE = """England rain
Areal values

year jan feb mar apr may jun jul aug sep oct nov dec win spr sum aut ann
2024 1.0 2.0 3.0 4.0 5.0 6.0 7.0 8.0 9.0 10.0 11.0 12.0 --- 12.0 21.0 30.0 78.0
2025 5.5 6.5 --- --- --- --- --- --- --- --- --- --- 24.0
"""


def test_parse_ignores_seasons_and_missing_months():
    s = districts.parse(FILE)
    assert len(s) == 14
    assert s[pd.Period("2024-12")] == 12 and s[pd.Period("2025-02")] == 6.5


@pytest.fixture
def world():
    """Two districts. Our catchments get 1.5 and 0.5 times their district's rain."""
    day = np.arange(np.datetime64("2010-01-01"), np.datetime64("2012-01-01"))
    rng = np.random.default_rng(0)
    a, b = rng.gamma(0.5, 6, (2, len(day)))
    rain = np.stack([1.4 * a, 1.6 * a, 0.5 * b], 1)
    month = pd.DatetimeIndex(day).to_period("M")
    table = pd.DataFrame({"A": a, "B": b}).groupby(month).sum()
    return day, rain, table


def test_factors_recover_a_known_bias(world):
    day, rain, table = world
    gauged = districts.monthly(day, rain)
    member = districts.assign(gauged, table)
    assert member.tolist() == ["A", "A", "B"]
    wanted = districts.expected(gauged, table, member)
    live = districts.monthly(day[400:], rain[400:] * [1.25, 1.25, 0.8])
    assert districts.factors(live, wanted, member) == pytest.approx([0.8, 0.8, 1.25])


def test_only_whole_months_count(world):
    day, rain, _ = world
    assert districts.monthly(day[5:-1], rain[5:-1]).index[[0, -1]].astype(str).tolist() == ["2010-02", "2011-11"]


def test_stand_in_rain_has_the_measured_monthly_totals(world):
    day, rain, table = world
    gauged = districts.monthly(day, rain)
    member = districts.assign(gauged, table)
    wanted = districts.expected(gauged, table, member)
    other = np.random.default_rng(1).gamma(0.5, 6, rain.shape)
    out = live_setup.fit_months(other, day, wanted, member)
    assert districts.monthly(day, out).loc[:, 2].to_numpy() == pytest.approx(wanted["B"].to_numpy())
    # A month that is only partly covered gets its share of the total.
    out = live_setup.fit_months(other[:10], day[:10], wanted, member)
    assert out[:, 2].sum() == pytest.approx(wanted["B"].iloc[0] * 10 / 31)
