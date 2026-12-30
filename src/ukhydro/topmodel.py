"""TOPMODEL-type daily rainfall-runoff model.

After Beven and Kirkby (1979, Hydrological Sciences Bulletin 24, 43-69). Ground low on the
hillside or gently sloping saturates first. Rain falling there runs off; elsewhere it sinks in
and later drains to the river from a store whose outflow falls off exponentially as it empties.

Choices made here:
- the share of saturated ground comes from each catchment's own topographic index
  distribution (`ukhydro.terrain`), but the unsaturated zone is one store for the catchment;
- the exponential store is solved exactly over each day, so it cannot overshoot;
- snow is the same as in `ukhydro.hbv`, with refreezing and water holding fixed;
- `leak`, which is not in TOPMODEL, lets groundwater leave or enter the catchment.

`xp` chooses the array library, as in `ukhydro.hbv`.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ukhydro.hbv import array_library, route, run, snow_step

if TYPE_CHECKING:
    import jax

PARAMS: dict[str, tuple[float, float]] = {
    "tt": (-2.0, 2.0),  # rain/snow and melt threshold, degC
    "cfmax": (0.5, 8.0),  # melt factor, mm/degC/day
    "srmax": (5.0, 500.0),  # water the root zone holds, mm
    "m": (3.0, 500.0),  # how fast drainage falls as the ground dries, mm
    "qsat": (0.1, 200.0),  # drainage to the river when just saturated, mm/day
    "td": (0.01, 100.0),  # delay in the unsaturated zone, days per 100 mm of deficit
    "leak": (-1.0, 0.9),  # share of drainage lost to groundwater elsewhere; negative is a gain
    "maxbas": (1.0, 7.0),  # triangular routing length, days
}
LOG_SCALED = {"srmax", "m", "qsat", "td"}
STORES = ("snow", "liquid", "root", "drain", "deficit")
SNOW = {"cfr": 0.05, "cwh": 0.1}
INDEX_STEP = 0.25  # spacing of the table of saturated shares


def to_params(raw: dict[str, jax.Array]) -> dict[str, jax.Array]:
    """Map unbounded numbers to parameters inside their ranges."""
    import jax

    out = {}
    for name, (lo, hi) in PARAMS.items():
        x = jax.nn.sigmoid(raw[name])
        out[name] = lo * (hi / lo) ** x if name in LOG_SCALED else lo + (hi - lo) * x
    return out


def initial(params: dict, xp=None) -> dict:
    """Starting stores: no snow, root zone half full, ground draining at about 0.5 mm/day."""
    xp = array_library(xp)
    zero = xp.zeros_like(params["m"])
    return {"snow": zero, "liquid": zero, "root": params["srmax"] / 2, "drain": zero,
            "deficit": params["m"] * xp.log(xp.maximum(params["qsat"] / 0.5, 1))}


def saturated_share(share, x, xp):
    """Read the table at `x` index units above the mean, between its steps."""
    x = xp.clip(x / INDEX_STEP, 0, share.shape[0] - 1.001)
    i = xp.floor(x).astype(int)
    table = xp.broadcast_to(share, (share.shape[0], *x.shape))
    low = xp.take_along_axis(table, i[None], 0)[0]
    high = xp.take_along_axis(table, i[None] + 1, 0)[0]
    return low + (high - low) * (x - i)


def step(c: dict, s: dict, share, p, pet, t, xp=None):
    """One day. Returns the new stores and the day's fluxes, in mm."""
    xp = array_library(xp)
    snow, liquid, water = snow_step(c | SNOW, s["snow"], s["liquid"], p, t, xp)

    overland = water * saturated_share(share, s["deficit"] / c["m"], xp)
    root = s["root"] + water - overland
    excess = xp.maximum(root - c["srmax"], 0)
    root = root - excess
    evaporation = xp.minimum(pet * root / c["srmax"], root)
    root = root - evaporation

    # Drainage through the unsaturated zone is slower where the water table is deep.
    drain = s["drain"] + excess
    delay = c["td"] * xp.maximum(s["deficit"], 1) / 100
    recharge = drain * (1 - xp.exp(-1 / delay))
    drain = drain - recharge

    # Recharge beyond full saturation comes straight back to the surface.
    deficit = s["deficit"] - recharge
    spill = xp.maximum(-deficit, 0)
    deficit = deficit + spill
    # d(deficit)/dt = qsat exp(-deficit / m), solved over one day from the deficit now.
    out = c["m"] * xp.log1p(c["qsat"] / c["m"] * xp.exp(-deficit / c["m"]))
    deficit = deficit + out
    loss = c["leak"] * out

    stores = {"snow": snow, "liquid": liquid, "root": root, "drain": drain, "deficit": deficit}
    return stores, {"unrouted": overland + spill + out - loss, "overland": overland + spill,
                    "evaporation": evaporation, "gw_loss": loss}


def simulate(params: dict, p, pet, t, share, start: dict | None = None, xp=None):
    """Run on time-first daily arrays (mm, mm, degC). Returns flow, and stores with fluxes.

    `share` is the table made by `ukhydro.terrain`: first axis the steps above the mean index,
    then the same trailing dimensions as the weather. `start` works as in `ukhydro.hbv`.
    """
    xp = array_library(xp)
    p, pet, t, share = (xp.asarray(x) for x in (p, pet, t, share))
    shape = np.broadcast_shapes(p.shape[1:], params["m"].shape)
    start = initial(params, xp) if start is None else {k: start[k] for k in STORES}
    start = {k: xp.broadcast_to(xp.asarray(v), shape) for k, v in start.items()}
    out = run(lambda s, *today: step(params, s, share, *today, xp=xp), start, (p, pet, t), xp)
    return route(out["unrouted"], params["maxbas"], xp), out
