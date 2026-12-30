import jax.numpy as jnp
import numpy as np
import pandas as pd
import pytest

from ukhydro import calibrate as c
from ukhydro import camels, hbv, metrics, terrain, topmodel

TRUE = dict(tt=0.3, cfmax=3.0, cfr=0.05, cwh=0.1, fc=250.0, lp=0.7, beta=2.5, perc=1.2, uzl=15.0,
            k0=0.4, k1=0.12, k2=0.02, maxbas=2.5, gw_loss=0.05)


def weather(dates, seed=0):
    rng = np.random.default_rng(seed)
    n = len(dates)
    season = np.cos(2 * np.pi * np.arange(n) / 365.25)
    return (rng.gamma(0.4, 8, n) * (rng.random(n) < 0.6), 1.3 - 1.2 * season,
            9 - 6 * season + rng.normal(0, 3, n))


def flow_from(p, pet, t):
    return np.asarray(hbv.simulate({k: jnp.asarray(v) for k, v in TRUE.items()}, p, pet, t)[0])


def test_kge_matches_reported_score():
    rng = np.random.default_rng(1)
    o, s = rng.gamma(1, 2, (2, 400))
    o[::9] = np.nan
    want = metrics.kge(pd.Series(o), pd.Series(s))
    got = c.batch_kge(jnp.nan_to_num(o)[:, None], jnp.asarray(s)[:, None], ~np.isnan(o)[:, None])
    assert float(got[0]) == pytest.approx(want, abs=1e-4)


def test_recovers_known_flow():
    dates = pd.date_range("1990-01-01", periods=1500)
    w = weather(dates)
    q = flow_from(*w)
    params, _ = c.fit(*(x[:, None] for x in w), q[:, None], warmup=300, seed=0, starts=8, steps=400)
    best = max(metrics.kge(pd.Series(q[300:]), pd.Series(np.asarray(
        hbv.simulate({k: v[0, i] for k, v in params.items()}, *w)[0])[300:])) for i in range(8))
    assert best > 0.99


@pytest.fixture
def root(tmp_path):
    folder = tmp_path / camels.DAILY
    folder.mkdir(parents=True)
    dates = pd.date_range("1970-10-01", "2010-12-31", name="date")
    for gid, seed in (("1001", 1), ("1002", 2)):
        p, pet, t = weather(dates, seed)
        df = pd.DataFrame({"precipitation_cehgear": p, "pet_chess": pet, "temperature_chess": t,
                           "discharge_spec": flow_from(p, pet, t)}, index=dates)
        if gid == "1002":
            df.loc["1975":"1980", "discharge_spec"] = np.nan
        df.to_csv(folder / f"camels_gb_v2_hydromet_daily_timeseries_{gid}_x.csv")
    return tmp_path


def test_start_is_chosen_on_validation_where_there_is_any(root):
    table, sims = c.calibrate(["1001", "1002"], seed=0, root=root, starts=3, steps=3)
    assert table.chosen_on.to_dict() == {"1001": "validation", "1002": "train"}
    assert set(hbv.PARAMS) <= set(table.columns)
    assert sims.q_sim.sizes == {"gauge_id": 2, "date": 13972}
    assert str(sims.date.values[-1])[:10] == "2008-12-31"


def test_later_flows_cannot_influence_calibration(root):
    before, _ = c.calibrate(["1001"], seed=0, root=root, starts=2, steps=2)
    path = next((root / camels.DAILY).glob("*_1001_*"))
    df = pd.read_csv(path, index_col="date")
    df.loc["1998-01-01":, "discharge_spec"] = 99.0  # test and locked periods
    df.to_csv(path)
    after, _ = c.calibrate(["1001"], seed=0, root=root, starts=2, steps=2)
    pd.testing.assert_frame_equal(before, after)


def test_too_little_training_flow_is_refused(root):
    path = next((root / camels.DAILY).glob("*_1001_*"))
    df = pd.read_csv(path, index_col="date")
    df.loc["1988":"1997", "discharge_spec"] = np.nan
    df.to_csv(path)
    with pytest.raises(ValueError, match="1001"):
        c.calibrate(["1001"], seed=0, root=root, starts=2, steps=2)


def test_topmodel_uses_each_catchments_own_index(root):
    with pytest.raises(FileNotFoundError):
        c.calibrate(["1001"], seed=0, root=root, starts=2, steps=2, model="topmodel")
    share = {g: np.exp(-terrain.STEPS / 2) * top for g, top in (("1001", 0.2), ("1002", 0.6))}
    (root / terrain.FILE).parent.mkdir()
    pd.DataFrame([{"gauge_id": g, "ti_mean": 8.0} | {f"above_{x:g}": v for x, v in zip(terrain.STEPS, s)}
                  for g, s in share.items()]).to_csv(root / terrain.FILE, index=False)
    table, sims = c.calibrate(["1002", "1001"], seed=0, root=root, starts=2, steps=2, model="topmodel")
    assert set(topmodel.PARAMS) <= set(table.columns)
    dates = pd.date_range("1970-10-01", "2008-12-31")
    w = weather(pd.date_range("1970-10-01", "2010-12-31"), seed=2)
    params = {k: jnp.asarray(table.loc["1002", k]) for k in topmodel.PARAMS}
    own, _ = topmodel.simulate(params, *(x[:len(dates)] for x in w), share["1002"])
    np.testing.assert_allclose(sims.q_sim.sel(gauge_id="1002"), own, rtol=0.01, atol=0.01)
