import subprocess
import sys

import jax
import jax.numpy as jnp
import numpy as np
import pytest

from ukhydro import hbv

BASE = dict(tt=0.0, cfmax=3.0, cfr=0.05, cwh=0.1, fc=200.0, lp=0.7, beta=2.0, perc=1.5, uzl=20.0,
            k0=0.4, k1=0.1, k2=0.02, maxbas=2.5, gw_loss=0.0)


@pytest.fixture(autouse=True, scope="module")
def x64():
    jax.config.update("jax_enable_x64", True)
    yield
    jax.config.update("jax_enable_x64", False)


def weather(n, seed=0):
    rng = np.random.default_rng(seed)
    season = np.cos(2 * np.pi * np.arange(n) / 365.25)
    p = rng.gamma(0.4, 8, n) * (rng.random(n) < 0.6)
    return p, 1.3 - 1.2 * season, 6 - 7 * season + rng.normal(0, 3, n)


def params(**kw):
    return {k: jnp.asarray(v) for k, v in (BASE | kw).items()}


@pytest.mark.parametrize("extreme", [{}, dict(k0=0.9, k1=0.4, uzl=0.0, perc=10.0),
                                     dict(fc=50.0, beta=6.0), dict(cfmax=8.0, cwh=0.2, cfr=0.1)])
def test_water_balance(extreme):
    p, pet, t = weather(3653)
    pars = params(**extreme)
    _, out = hbv.simulate(pars, p, pet, t)
    names = ("snow", "liquid", "soil", "upper", "lower")
    store = sum(out[k] for k in names)
    before = sum(hbv.initial(pars).values())
    left = p.sum() - out["unrouted"].sum() - out["evaporation"].sum() - (store[-1] - before)
    assert abs(left) < 0.01
    assert out["snow"].max() > 1  # the snow part was exercised
    assert all(float(out[k].min()) >= 0 for k in names)


def test_groundwater_loss_reduces_flow_and_is_accounted_for():
    p, pet, t = weather(1000)
    a, _ = hbv.simulate(params(), p, pet, t)
    pars = params(gw_loss=0.5)
    b, out = hbv.simulate(pars, p, pet, t)
    assert b.sum() < a.sum()
    store = sum(out[k][-1] for k in ("snow", "liquid", "soil", "upper", "lower"))
    used = sum(out[k].sum() for k in ("unrouted", "evaporation", "gw_loss"))
    assert abs(p.sum() - used - (store - sum(hbv.initial(pars).values()))) < 0.01


def test_no_rain_recession():
    p, pet, t = weather(400)
    p[300:] = 0
    flow, _ = hbv.simulate(params(), p, pet, t * 0 + 10)
    assert flow[303] > 0
    assert (np.diff(flow[303:]) <= 1e-12).all()


def test_snow_delays_runoff():
    n = 60
    p, pet = np.full(n, 10.0), np.zeros(n)
    t = np.where(np.arange(n) < 30, -5.0, 5.0)
    dry, _ = hbv.simulate(params(), 0 * p, pet, t)
    flow, out = hbv.simulate(params(), p, pet, t)
    np.testing.assert_allclose(flow[:30], dry[:30], atol=1e-12)
    assert out["snow"][29] == pytest.approx(300)
    assert flow[40] > dry[40] + 1


def test_routing_spreads_but_keeps_water():
    for maxbas in (1.0, 2.5, 7.0):
        w = hbv.routing_weights(jnp.asarray(maxbas))
        assert float(w.sum()) == pytest.approx(1)
        assert int((w > 1e-12).sum()) == int(np.ceil(maxbas))


def test_gradients_finite():
    n = 200
    p, pet, t = np.zeros(n), np.full(n, 5.0), np.full(n, 15.0)

    def f(raw):
        flow, _ = hbv.simulate(hbv.to_params(raw), p, pet, t)
        return jnp.sqrt(flow + 1e-6).sum()

    for value in (-3.0, 0.0, 3.0):
        g = jax.grad(f)({k: jnp.asarray(value) for k in hbv.PARAMS})
        assert all(np.isfinite(v) for v in g.values()), g


def test_batch_matches_single():
    ws = [weather(500, s) for s in (1, 2)]
    p, pet, t = (np.stack(x, 1) for x in zip(*ws))
    batch = {k: jnp.asarray([v, v * 1.05]) for k, v in BASE.items()}
    both, _ = hbv.simulate(batch, p, pet, t)
    for i in range(2):
        one, _ = hbv.simulate({k: v[i] for k, v in batch.items()}, *ws[i])
        np.testing.assert_allclose(both[:, i], one, rtol=1e-10)


def test_to_params_stays_in_range_and_ordered():
    rng = np.random.default_rng(0)
    raw = {k: jnp.asarray(rng.normal(0, 5, 2000)) for k in hbv.PARAMS}
    out = hbv.to_params(raw)
    for k, (lo, hi) in hbv.PARAMS.items():
        assert out[k].min() >= lo - 1e-9 and out[k].max() <= hi + 1e-9, k
    assert (out["k0"] >= out["k1"]).all() and (out["k1"] >= out["k2"]).all()
    # Groundwater gains must not outrun drainage, or the lower store grows for ever.
    assert (out["k2"] + out["gw_loss"] / 100 > 0).all()


STORES = ("snow", "liquid", "soil", "upper", "lower")


def test_restarting_from_saved_stores_continues_the_run():
    p, pet, t = weather(400)
    whole, out = hbv.simulate(params(), p, pet, t)
    start = {k: out[k][199] for k in STORES}
    rest, again = hbv.simulate(params(), p[200:], pet[200:], t[200:], start=start)
    np.testing.assert_allclose(again["unrouted"], out["unrouted"][200:], rtol=1e-12)
    np.testing.assert_allclose(rest[6:], whole[206:], rtol=1e-12)  # routing looks back six days


def test_numpy_gives_the_same_answer_as_jax():
    ws = [weather(400, s) for s in (1, 2)]
    p, pet, t = (np.stack(x, 1) for x in zip(*ws))
    pars = {k: np.asarray([v, v * 1.05]) for k, v in BASE.items()}
    a, a_out = hbv.simulate(pars, p, pet, t)
    b, b_out = hbv.simulate(pars, p, pet, t, xp=np)
    assert type(b) is np.ndarray
    np.testing.assert_allclose(b, a, rtol=1e-10)
    for k in a_out:
        np.testing.assert_allclose(b_out[k], a_out[k], rtol=1e-10, atol=1e-12)


def test_runs_without_jax_installed():
    code = ("import sys; sys.modules['jax'] = None\n"
            "import numpy as np; from ukhydro import hbv\n"
            f"pars = {{k: np.asarray(float(v)) for k, v in {BASE!r}.items()}}\n"
            "q, _ = hbv.simulate(pars, np.ones(30), np.ones(30), np.ones(30) * 5, xp=np)\n"
            "assert np.isfinite(q).all()")
    subprocess.run([sys.executable, "-c", code], check=True)
