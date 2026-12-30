import numpy as np
import pytest
import xarray as xr

from ukhydro import ensemble


def sims(values, gauges=("1", "2")):
    return xr.Dataset({"q_sim": (("gauge_id", "date"), np.asarray(values, float))},
                      {"gauge_id": list(gauges), "date": np.arange(2)})


def test_mean_matches_gauges_by_name():
    a, b = sims([[1, 2], [3, 4]]), sims([[30, 40], [10, 20]], ("2", "1"))
    out = ensemble.mean([a, b])
    np.testing.assert_allclose(out.q_sim.sel(gauge_id="1"), [5.5, 11])
    np.testing.assert_allclose(out.q_sim.sel(gauge_id="2"), [16.5, 22])


def test_different_catchments_are_refused():
    with pytest.raises(ValueError):
        ensemble.mean([sims([[1, 2], [3, 4]]), sims([[1, 2], [3, 4]], ("1", "3"))])
