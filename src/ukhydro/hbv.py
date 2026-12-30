"""HBV-type daily rainfall-runoff model in JAX.

Follows the standard HBV structure in Seibert and Vis (2012, HESS 16, 3315-3325), with
these choices:
- recharge is worked out once per day from the soil store at the start of the day;
- quick flow leaves the upper store before interflow, so no store can go negative;
- `gw_loss`, which is not in standard HBV, lets groundwater leave or enter the catchment.

The equations take the array library as `xp`. It is JAX unless told otherwise. With
`xp=numpy` everything but `to_params` runs where JAX is not installed.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    import jax

PARAMS: dict[str, tuple[float, float]] = {
    "tt": (-2.0, 2.0),  # rain/snow and melt threshold, degC
    "cfmax": (0.5, 8.0),  # melt factor, mm/degC/day
    "cfr": (0.0, 0.1),  # refreezing, fraction of cfmax
    "cwh": (0.0, 0.2),  # water held in snow, fraction of snow
    "fc": (50.0, 800.0),  # soil storage, mm
    "lp": (0.2, 1.0),  # soil wetness at which evaporation reaches potential
    "beta": (1.0, 6.0),  # recharge shape
    "perc": (0.0, 10.0),  # percolation to the lower store, mm/day
    "uzl": (0.0, 100.0),  # upper-store threshold for quick flow, mm
    "k0": (0.05, 0.9),  # quick flow, per day
    "k1": (0.01, 0.4),  # interflow, per day
    "k2": (0.0005, 0.1),  # baseflow, per day
    "maxbas": (1.0, 7.0),  # triangular routing length, days
    "gw_loss": (-0.5, 0.5),  # groundwater loss, mm/day per 100 mm of lower store
}
LOG_SCALED = {"fc", "k0", "k1", "k2"}
STORES = ("snow", "liquid", "soil", "upper", "lower")
MAX_ROUTING_DAYS = 7
# Most that groundwater gains may offset drainage of the lower store. Without a limit the
# store would grow for ever; at one half, gains can at most double baseflow.
MAX_GAIN = 0.5


def array_library(xp=None):
    if xp is None:
        import jax.numpy as xp
    return xp


def to_params(raw: dict[str, jax.Array]) -> dict[str, jax.Array]:
    """Map unbounded numbers to parameters inside their ranges, with k0 > k1 > k2."""
    import jax
    import jax.numpy as jnp

    out: dict[str, jax.Array] = {}
    for name in ("k2", "k1", "k0", *(n for n in PARAMS if n not in ("k0", "k1", "k2"))):
        lo, hi = PARAMS[name]
        if name == "k1":
            lo = jnp.maximum(lo, out["k2"])
        elif name == "k0":
            lo = jnp.maximum(lo, out["k1"])
        elif name == "gw_loss":
            lo = jnp.maximum(lo, -100 * MAX_GAIN * out["k2"])
        x = jax.nn.sigmoid(raw[name])
        out[name] = lo * (hi / lo) ** x if name in LOG_SCALED else lo + (hi - lo) * x
    return out


def initial(params: dict[str, jax.Array], xp=None) -> dict[str, jax.Array]:
    """Starting stores: no snow, soil half full, lower store near balance."""
    xp = array_library(xp)
    zero = xp.zeros_like(params["fc"])
    drain = params["k2"] + params["gw_loss"] / 100
    return {"snow": zero, "liquid": zero, "soil": params["fc"] / 2, "upper": zero,
            "lower": xp.minimum(params["perc"], 0.5) / drain}


def routing_weights(maxbas: jax.Array, xp=None) -> jax.Array:
    """Share of a day's runoff leaving on each of the next days, from a triangle `maxbas` long."""
    xp = array_library(xp)
    edges = xp.arange(MAX_ROUTING_DAYS + 1, dtype=maxbas.dtype)
    x = xp.clip(edges.reshape((-1,) + (1,) * maxbas.ndim) / maxbas, 0, 1)
    cumulative = xp.where(x < 0.5, 2 * x**2, 1 - 2 * (1 - x) ** 2)
    return xp.diff(cumulative, axis=0)


def route(runoff: jax.Array, maxbas: jax.Array, xp=None) -> jax.Array:
    """Spread each day's runoff over the following days."""
    xp = array_library(xp)
    w = routing_weights(maxbas, xp)
    n, lag = runoff.shape[0], MAX_ROUTING_DAYS - 1
    # Runoff before the first day is taken as equal to the first day's.
    padded = xp.concatenate([xp.repeat(runoff[:1], lag, axis=0), runoff])
    return sum(w[i] * padded[lag - i:lag - i + n] for i in range(MAX_ROUTING_DAYS))


def snow_step(c: dict, snow, liquid, p, t, xp):
    """Rain, snowfall, melt and refreezing. Returns snow, liquid water in it, and water let go."""
    cold = t <= c["tt"]
    melt = xp.minimum(c["cfmax"] * xp.maximum(t - c["tt"], 0), snow)
    freeze = xp.minimum(c["cfr"] * c["cfmax"] * xp.maximum(c["tt"] - t, 0), liquid)
    snow = snow + xp.where(cold, p, 0) + freeze - melt
    liquid = liquid + xp.where(cold, 0, p) + melt - freeze
    out = xp.maximum(liquid - c["cwh"] * snow, 0)
    return snow, liquid - out, out


def step(c: dict[str, jax.Array], s: dict[str, jax.Array], p, pet, t, xp=None):
    """One day. Returns the new stores and the day's fluxes, in mm."""
    xp = array_library(xp)
    snow, liquid, to_soil = snow_step(c, s["snow"], s["liquid"], p, t, xp)

    # The lower limit keeps the gradient with respect to beta finite when the soil is dry.
    wetness = xp.clip(s["soil"] / c["fc"], 1e-6, 1)
    recharge = to_soil * wetness ** c["beta"]
    soil = s["soil"] + to_soil - recharge
    spill = xp.maximum(soil - c["fc"], 0)
    soil = soil - spill
    evaporation = xp.minimum(pet * xp.minimum(soil / (c["lp"] * c["fc"]), 1), soil)
    soil = soil - evaporation

    upper = s["upper"] + recharge + spill
    perc = xp.minimum(c["perc"], upper)
    upper = upper - perc
    q0 = c["k0"] * xp.maximum(upper - c["uzl"], 0)
    upper = upper - q0
    q1 = c["k1"] * upper
    upper = upper - q1

    lower = s["lower"] + perc
    q2 = c["k2"] * lower
    loss = c["gw_loss"] / 100 * lower
    lower = lower - q2 - loss

    stores = {"snow": snow, "liquid": liquid, "soil": soil, "upper": upper, "lower": lower}
    return stores, {"unrouted": q0 + q1 + q2, "evaporation": evaporation, "gw_loss": loss}


def run(step, start: dict, weather: tuple, xp) -> dict:
    """Apply `step` day by day. Returns the stores and fluxes, each with time first."""
    def day(stores, today):
        stores, fluxes = step(stores, *today)
        return stores, stores | fluxes

    if xp is np:
        days = []
        for today in zip(*weather):
            start, out = day(start, today)
            days.append(out)
        return {k: np.stack([d[k] for d in days]) for k in days[0]}

    import jax
    return jax.lax.scan(day, start, weather)[1]


def simulate(params: dict[str, jax.Array], p, pet, t, start: dict[str, jax.Array] | None = None,
             xp=None) -> tuple[jax.Array, dict[str, jax.Array]]:
    """Run the model on time-first daily arrays (mm, mm, degC) with any trailing dimensions.

    Returns routed flow in mm/day, and a dictionary holding each store at the end of each
    day plus the daily fluxes `unrouted`, `evaporation` and `gw_loss`.
    Inputs must have no gaps: a missing value makes everything after it NaN.

    `start` holds the five stores to begin from, such as the last day of an earlier run, in
    place of `initial`. Routing does not remember earlier runoff, so the first six days of
    routed flow are approximate either way.
    """
    xp = array_library(xp)
    p, pet, t = (xp.asarray(x) for x in (p, pet, t))
    shape = np.broadcast_shapes(p.shape[1:], params["fc"].shape)
    start = initial(params, xp) if start is None else {k: start[k] for k in STORES}
    start = {k: xp.broadcast_to(xp.asarray(v), shape) for k, v in start.items()}
    out = run(lambda s, *today: step(params, s, *today, xp=xp), start, (p, pet, t), xp)
    return route(out["unrouted"], params["maxbas"], xp), out
