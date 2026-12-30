import numpy as np
import pandas as pd
import pytest

from ukhydro import compare

DAYS = pd.date_range("1980-01-01", periods=400)


def series(x):
    return pd.Series(np.asarray(x, float), DAYS[:len(x)])


@pytest.mark.parametrize("b", [1.0, 1.5, 2.0])
def test_recession_exponent_is_recovered(b):
    # -dq/dt = a q^b from several starting flows, one recession each
    q = []
    for start in (20, 8, 3, 1.5):
        x = start
        for _ in range(100):
            for _ in range(50):
                x -= 0.005 * x**b / 50  # slow enough that a day is a small step
            q.append(x)
    assert compare.recession_exponent(series(q), series(np.zeros(400))) == pytest.approx(b, abs=0.1)


def test_recession_ignores_wet_days_and_short_records():
    q = series(np.exp(-np.arange(400) / 50))
    assert np.isnan(compare.recession_exponent(q, series(np.full(400, 3.0))))


def test_day_classes():
    q = series([1, 2, 2.01, 1.5, 0.5, 0.4])
    rain, pet = series([0] * 6), series([1] * 6)
    c = compare.day_classes(q, rain, pet)
    assert list(c.phase[1:]) == ["rising", "falling, high", "falling, high", "falling, low", "falling, low"]
    assert set(c.season) == {"winter"}


def test_wetness_uses_only_earlier_weather():
    rain, pet = series(np.tile([5.0, 0], 200)), series(np.ones(400))
    q = series(np.ones(400))
    before = compare.day_classes(q, rain, pet).wetness
    rain.iloc[300] += 1000
    after = compare.day_classes(q, rain, pet).wetness
    # the storm raises later days' rank but its own day keeps the wetness it had before
    assert after.iloc[300] != "wet" or before.iloc[300] == "wet"
    assert after.iloc[301] == "wet"


def test_class_errors():
    obs, sim = series([1, 1, 4, 4]), series([2, 2, 4, 4])
    out = compare.class_errors(obs, sim, pd.Series(["a", "a", "b", "b"], obs.index))
    assert out.loc["a", "bias"] == pytest.approx(100)
    assert out.loc["b", "error"] == 0
    assert out.loc["a", "share"] == pytest.approx(1)
