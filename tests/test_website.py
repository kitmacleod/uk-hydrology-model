import numpy as np
import pandas as pd
import pytest

from ukhydro import calibrate as cal
from ukhydro import website


def decode(code):
    return np.where(code == 0, 0, website.LOWEST * np.exp((code - 1.0) * website.RATIO))


def test_encoding_keeps_values_within_a_fifth_of_a_percent():
    x = np.array([0.001, 0.01, 1.0, 37.2, 1000.0])
    np.testing.assert_allclose(decode(website.encode(x)), x, rtol=0.002)


def test_encoding_marks_dry_and_missing_days():
    assert website.encode([0.0, np.nan]).tolist() == [0, website.MISSING]


def test_encoding_refuses_values_off_the_scale():
    with pytest.raises(ValueError, match="above"):
        website.encode([1500.0])


def test_records_hold_scores_and_parameters_for_each_model():
    attrs = pd.DataFrame({c: [1.0, 1.0] for c in ("gauge_lat", "gauge_lon", "area", "elev_mean", "p_mean",
                          "baseflow_index_ceh", "urban_perc_2022", "num_reservoir")}, ["1", "2"])
    attrs["gauge_name"], attrs["benchmark_catch"] = "River", "Y"
    index = pd.MultiIndex.from_product([["1"], ["train", "validation", "test"]])
    tables = {m: pd.DataFrame({s: value for s in website.SCORES}, index)
              for m, value in {"hbv": 0.1, "topmodel": 0.2, "mean": 0.3}.items()}
    params = {m: pd.DataFrame({k: 1.0 for k in cal.MODELS[m][0].PARAMS} | {"at_limit": limit}, ["1"])
              for m, limit in {"hbv": "fc k0", "topmodel": np.nan}.items()}
    fitted, other = website.catchment_records(attrs, tables, params)
    assert {m: s["test"][0] for m, s in fitted["scores"].items()} == {"hbv": 0.1, "topmodel": 0.2, "mean": 0.3}
    assert fitted["at_limit"] == {"hbv": ["fc", "k0"], "topmodel": []}
    assert "srmax" in fitted["params"]["topmodel"] and "scores" not in other


def scores(nse):
    index = pd.MultiIndex.from_tuples([("1", "test"), ("2", "test")], names=["gauge_id", "period"])
    return pd.DataFrame({"nse": nse, "kge": [0.8, 0.8]}, index)


def test_score_check_catches_changed_and_missing_scores():
    website.check_scores(scores([0.7, np.nan]), scores([0.701, np.nan]))
    with pytest.raises(ValueError, match="differ"):
        website.check_scores(scores([0.7, 0.7]), scores([0.7, 0.5]))
    with pytest.raises(ValueError, match="cover"):
        website.check_scores(scores([0.7, 0.7]), scores([0.7, np.nan]))
