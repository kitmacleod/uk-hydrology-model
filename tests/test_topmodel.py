import jax
import jax.numpy as jnp
import numpy as np
import pytest

from ukhydro import terrain, topmodel as tm

BASE = dict(tt=0.0, cfmax=3.0, srmax=60.0, m=30.0, qsat=8.0, td=2.0, leak=0.0, maxbas=2.0)
SHARE = np.exp(-terrain.STEPS / 2) * 0.35  # like a typical catchment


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


def held(out, day=-1):
    # The deficit is water missing from the ground, so it counts against the total.
    return sum(out[k][day] for k in ("snow", "liquid", "root", "drain")) - out["deficit"][day]


@pytest.mark.parametrize("extreme", [{}, dict(m=300.0, td=50.0), dict(m=5.0, qsat=100.0, srmax=10.0),
                                     dict(leak=0.5), dict(leak=-1.0), dict(m=5.0, qsat=0.1)])
def test_water_balance(extreme):
    p, pet, t = weather(3653)
    pars = params(**extreme)
    _, out = tm.simulate(pars, p, pet, t, SHARE)
    start = tm.initial(pars)
    before = held({k: v[None] for k, v in start.items()})
    used = sum(out[k].sum() for k in ("unrouted", "evaporation", "gw_loss"))
    assert abs(p.sum() - used - (held(out) - before)) < 0.01
    assert all(float(out[k].min()) >= -1e-9 for k in tm.STORES)
    assert out["unrouted"].min() >= 0


def test_wetter_ground_sheds_more_rain():
    p, pet, t = np.array([20.0]), np.zeros(1), np.full(1, 10.0)
    flows = []  # a dry root zone, so that no rain gets through to fill the ground
    for deficit in (200.0, 60.0, 5.0):
        start = tm.initial(params()) | {"deficit": jnp.asarray(deficit), "root": jnp.asarray(0.0)}
        _, out = tm.simulate(params(), p, pet, t, SHARE, start=start)
        flows.append(float(out["overland"][0]))
    assert flows[0] < flows[1] < flows[2]
    assert flows[2] == pytest.approx(20 * np.interp(5 / 30, terrain.STEPS, SHARE), rel=0.01)


def test_catchment_with_more_wet_ground_is_flashier():
    p, pet, t = weather(2000)
    a, _ = tm.simulate(params(), p, pet, t, SHARE)
    b, _ = tm.simulate(params(), p, pet, t, np.minimum(SHARE * 2, 1))
    assert b.std() > a.std()


def test_recession_follows_the_exponential_store():
    n = 60
    dry = np.zeros(n)
    start = tm.initial(params()) | {"deficit": jnp.asarray(20.0), "drain": jnp.asarray(0.0)}
    _, out = tm.simulate(params(), dry, dry, dry + 10, SHARE, start=start)
    # Flow from an exponential store: 1/q grows by dt/m each day (Beven and Kirkby, 1979).
    q = BASE["qsat"] * np.exp(-np.asarray(out["deficit"]) / BASE["m"])
    np.testing.assert_allclose(np.diff(1 / q), 1 / BASE["m"], rtol=1e-6)


def test_table_spacing_matches_the_terrain_file():
    assert np.diff(terrain.STEPS) == pytest.approx(tm.INDEX_STEP)


def test_gradients_finite():
    n = 200
    p, pet, t = np.zeros(n), np.full(n, 5.0), np.full(n, 15.0)

    def f(raw):
        return jnp.sqrt(tm.simulate(tm.to_params(raw), p, pet, t, SHARE)[0] + 1e-6).sum()

    for value in (-3.0, 0.0, 3.0):
        g = jax.grad(f)({k: jnp.asarray(value) for k in tm.PARAMS})
        assert all(np.isfinite(v) for v in g.values()), g


def test_batch_matches_single_and_numpy_matches_jax():
    ws = [weather(400, s) for s in (1, 2)]
    p, pet, t = (np.stack(x, 1) for x in zip(*ws))
    shares = np.stack([SHARE, SHARE * 1.5], 1)
    batch = {k: np.asarray([v, v * 1.05]) for k, v in BASE.items()}
    both, _ = tm.simulate(batch, p, pet, t, shares)
    plain, _ = tm.simulate(batch, p, pet, t, shares, xp=np)
    np.testing.assert_allclose(plain, both, rtol=1e-9)
    for i in range(2):
        one, _ = tm.simulate({k: v[i] for k, v in batch.items()}, *ws[i], shares[:, i])
        np.testing.assert_allclose(both[:, i], one, rtol=1e-9)
    # as calibration uses it: (day, catchment, 1) weather with (catchment, start) parameters
    wide = {k: np.stack([v, v], 1) for k, v in batch.items()}
    many, _ = tm.simulate(wide, *(x[:, :, None] for x in (p, pet, t)), shares[:, :, None])
    np.testing.assert_allclose(many[:, :, 1], both, rtol=1e-9)


def test_to_params_stays_in_range():
    rng = np.random.default_rng(0)
    out = tm.to_params({k: jnp.asarray(rng.normal(0, 5, 2000)) for k in tm.PARAMS})
    for k, (lo, hi) in tm.PARAMS.items():
        assert out[k].min() >= lo - 1e-9 and out[k].max() <= hi + 1e-9, k


def test_restart_continues_the_same_run():
    p, pet, t = weather(500)
    pars = params()
    whole, out = tm.simulate(pars, p, pet, t, SHARE)
    stores = {k: out[k][299] for k in tm.STORES}
    _, later = tm.simulate(pars, p[300:], pet[300:], t[300:], SHARE, start=stores)
    for k in (*tm.STORES, "unrouted"):
        np.testing.assert_allclose(later[k], out[k][300:], rtol=1e-9)
