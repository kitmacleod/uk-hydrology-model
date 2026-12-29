import jax.numpy as jnp
import numpy as np
import pandas as pd
import pytest

from ukhydro import camels, geology, hbv, regional as r
from test_calibrate import flow_from, weather

DATES = pd.date_range("1970-10-01", "2010-12-31", name="date")
IDS = [str(1001 + i) for i in range(6)]


def edit_daily(root, gid, change):
    path = next((root / camels.DAILY).glob(f"*_{gid}_*"))
    df = pd.read_csv(path, index_col="date")
    change(df)
    df.to_csv(path)


@pytest.fixture
def root(tmp_path):
    folder = tmp_path / camels.DAILY
    folder.mkdir(parents=True)
    for i, gid in enumerate(IDS):
        p, pet, t = weather(DATES, i)
        pd.DataFrame({"precipitation_cehgear": p, "pet_chess": pet, "temperature_chess": t,
                      "discharge_spec": flow_from(p, pet, t)}, index=DATES
                     ).to_csv(folder / f"camels_gb_v2_hydromet_daily_timeseries_{gid}_x.csv")
    rng = np.random.default_rng(0)
    static = pd.DataFrame(rng.random((6, len(r.STATIC))), IDS, r.STATIC).rename_axis("gauge_id")
    static["q_mean"] = 1.0
    (tmp_path / "Catchment_Attributes").mkdir()
    static.to_csv(tmp_path / "Catchment_Attributes/a.csv")
    shares = pd.DataFrame(rng.random((6, len(geology.COLUMNS))), IDS, geology.COLUMNS)
    (tmp_path / geology.FILE).parent.mkdir()
    shares.rename_axis("gauge_id").to_csv(tmp_path / geology.FILE)
    return tmp_path


def test_bedrock_is_a_network_input(root):
    assert set(geology.COLUMNS) <= set(r.attributes(root, IDS).columns)


def test_members_are_averaged_as_flows(root):
    models = [r.fit(IDS[:4], seed=s, root=root, steps=2, batch=2) for s in (0, 1)]
    x = r.attributes(root, IDS)
    alone = [r.simulate(root, IDS, r.predict(m, x)).q_sim for m in models]
    both = r.simulate_members(root, IDS, models)
    np.testing.assert_allclose(both.q_sim, (alone[0] + alone[1]) / 2, rtol=1e-5)


def test_flow_derived_attributes_excluded(root):
    before = r.attributes(root, IDS)
    assert "q_mean" not in before
    edit_daily(root, "1001", lambda df: df.__setitem__("discharge_spec", 5.0))
    pd.testing.assert_frame_equal(before, r.attributes(root, IDS))


def test_climate_attributes_ignore_later_years(root):
    before = r.attributes(root, IDS)
    edit_daily(root, "1001", lambda df: df.__setitem__(
        "precipitation_cehgear", df.precipitation_cehgear.where(df.index < "1998", 50)))
    pd.testing.assert_frame_equal(before, r.attributes(root, IDS))


def test_scaling_uses_training_catchments_only(root):
    a = r.fit(IDS[:4], seed=0, root=root, steps=2, batch=2)
    edit_daily(root, "1006", lambda df: df.__setitem__("discharge_spec", 99.0))
    static = pd.read_csv(root / "Catchment_Attributes/a.csv", dtype={"gauge_id": str}).set_index("gauge_id")
    static.loc["1006"] = 1e6
    static.to_csv(root / "Catchment_Attributes/a.csv")
    b = r.fit(IDS[:4], seed=0, root=root, steps=2, batch=2)
    x = r.attributes(root, IDS[:4])
    for k, v in r.predict(a, x).items():
        np.testing.assert_array_equal(v, r.predict(b, x)[k])


def test_parameters_within_ranges(root):
    model = r.fit(IDS[:4], seed=0, root=root, steps=2, batch=2)
    x = r.attributes(root, IDS)
    x.iloc[5] *= 1000  # unlike anything seen in training
    x.iloc[4, 0] = np.nan  # a missing attribute
    out = r.predict(model, x)
    for k, (lo, hi) in hbv.PARAMS.items():
        assert out[k].shape == (6,)
        assert (out[k] >= lo * (1 - 1e-5) - 1e-6).all() and (out[k] <= hi * (1 + 1e-5) + 1e-6).all(), k


def test_training_improves_the_fit(root):
    few = r.fit(IDS, seed=0, root=root, steps=1, batch=6)
    more = r.fit(IDS, seed=0, root=root, steps=60, batch=6)
    assert more.validation_kge > few.validation_kge + 0.05


def test_nearest_donor_is_never_from_the_same_fold():
    xy = pd.DataFrame({"gauge_easting": [0, 1, 10, 50], "gauge_northing": 0}, ["a", "b", "c", "d"])
    donors = r.nearest_donor(xy, {"a": 0, "b": 0, "c": 1, "d": 2}, donors=["a", "b", "c", "d"])
    assert donors == {"a": "c", "b": "c", "c": "b", "d": "c"}


def test_members_alternate_with_and_without_bedrock(root):
    models = r.fit_members(IDS[:4], 3, seed=5, root=root, steps=2, batch=2)
    has = [set(geology.COLUMNS) <= set(m.middle.index) for m in models]
    assert has == [True, False, True]
    x = r.attributes(root, IDS)
    alone = r.fit(IDS[:4], seed=5, root=root, steps=2, batch=2, bedrock=False)
    np.testing.assert_array_equal(r.predict(alone, x)["fc"], r.predict(models[1], x)["fc"])
    assert not np.array_equal(r.predict(models[0], x)["fc"], r.predict(models[2], x)["fc"])


def test_model_without_bedrock_ignores_it(root):
    model = r.fit(IDS[:4], seed=0, root=root, steps=2, batch=2, bedrock=False)
    x = r.attributes(root, IDS)
    y = x.copy()
    y[geology.COLUMNS] = 0.0
    np.testing.assert_array_equal(r.predict(model, x)["fc"], r.predict(model, y)["fc"])
