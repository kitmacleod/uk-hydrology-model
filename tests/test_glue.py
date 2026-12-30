import numpy as np
import pytest

from ukhydro import glue, hbv, topmodel


@pytest.mark.parametrize("model", [hbv, topmodel])
def test_samples_fill_the_ranges(model):
    s = glue.sample(model, 4000, seed=0)
    for k, (lo, hi) in model.PARAMS.items():
        u = glue.position(model, k, s[k])
        assert s[k].min() >= lo and s[k].max() <= hi
        np.testing.assert_allclose(np.quantile(u, [0.25, 0.5, 0.75]), [0.25, 0.5, 0.75], atol=0.03)


def test_identifiability_separates_a_parameter_that_matters():
    rng = np.random.default_rng(0)
    u = rng.random((2, 20000))
    good = (abs(u[0] - 0.5) < 0.05)
    assert glue.distance(u[0], good) > 0.4
    assert glue.distance(u[1], good) < 0.05


def test_weighted_limits():
    flows = np.arange(100.0)[None, :]  # one day, one hundred sets
    lo, hi = glue.limits(flows, np.ones(100), (0.05, 0.95))
    assert lo[0] == pytest.approx(5, abs=1) and hi[0] == pytest.approx(95, abs=1)
    weights = np.where(np.arange(100) < 50, 1.0, 0.0)
    assert glue.limits(flows, weights, (0.05, 0.95))[1][0] < 50
