"""Learn HBV's parameters from catchment attributes, training all catchments together.

    python -m ukhydro.regional DATA_ROOT HBV_LOCAL_PARAMETERS OUT_DIR

trains once on every catchment (`hbv_regional`) and once for each fifth held out
(`hbv_ungauged`), and copies parameters from the nearest gauge outside the fold for
comparison (`hbv_nearest`). Each writes a scores table and simulations.

With `--groups regions` whole regions are held out instead of random fifths, which tests
rivers far from any gauge used in training.
"""
import argparse
from dataclasses import dataclass
from pathlib import Path

import jax
import jax.numpy as jnp
import numpy as np
import optax
import pandas as pd
import xarray as xr

from ukhydro import __version__
from ukhydro import calibrate as cal
from ukhydro import camels, geology, hbv
from ukhydro.protocol import PERIODS, folds, regions

# Published attributes that do not depend on flow. Gauge coordinates are left out so that the
# network cannot memorise places. Land cover is from 1990, inside the training period.
STATIC = [
    "area", "dpsbar", "elev_mean", "elev_10", "elev_90",
    "sand_perc", "silt_perc", "clay_perc", "organic_perc", "bulkdens", "tawc", "porosity_cosby",
    "conductivity_cosby", "root_depth", "soil_depth_pelletier",
    *(f"{c}_perc_1990" for c in ("dwood", "ewood", "grass", "shrub", "crop", "urban", "inwater", "bares")),
    "inter_high_perc", "inter_mod_perc", "inter_low_perc", "frac_high_perc", "frac_mod_perc",
    "frac_low_perc", "no_gw_perc", "low_nsig_perc", "nsig_low_perc",
]
LOGGED = ["area", "dpsbar"]
HIDDEN = (64, 64)
CHECK_EVERY = 50


@dataclass
class Model:
    weights: list
    middle: pd.Series
    mean: pd.Series
    std: pd.Series
    validation_kge: float
    steps: int


def attributes(root: Path, gauge_ids: list[str]) -> pd.DataFrame:
    """Network inputs. Climate is worked out from weather up to the end of training only."""
    out = camels.load_attributes(root).loc[gauge_ids, STATIC].astype(float)
    bedrock = pd.read_csv(root / geology.FILE, dtype={"gauge_id": str}).set_index("gauge_id")
    out = out.join(bedrock.loc[gauge_ids, geology.COLUMNS])
    out[LOGGED] = np.log(out[LOGGED].clip(lower=1e-3))
    rows = []
    for g in gauge_ids:
        df = camels.load_daily(root, g).loc[:PERIODS["train"][1]]
        p, pet, t = (df[c] for c in cal.INPUTS)
        rows.append({"p_mean": p.mean(), "pet_mean": pet.mean(), "aridity": pet.mean() / p.mean(),
                     "frac_snow": p[t < 0].sum() / p.sum(),
                     "high_prec_freq": (p >= 5 * p.mean()).mean(), "low_prec_freq": (p < 1).mean()})
    return out.join(pd.DataFrame(rows, index=out.index))


def _network(weights, x):
    for w, b in weights[:-1]:
        x = jnp.tanh(x @ w + b)
    w, b = weights[-1]
    return dict(zip(hbv.PARAMS, (x @ w + b).T))


def _scaled(model: Model, x: pd.DataFrame) -> jax.Array:
    x = x[model.middle.index]  # the inputs this network was trained on
    z = (x.fillna(model.middle) - model.mean) / model.std
    return jnp.asarray(z.to_numpy(), jnp.float32)


def predict(model: Model, x: pd.DataFrame) -> dict[str, jax.Array]:
    """HBV parameters for each row of a table made by `attributes`."""
    return hbv.to_params(_network(model.weights, _scaled(model, x)))


def fit(train_ids: list[str], seed: int, root: Path, steps: int = 1500, batch: int = 100,
        bedrock: bool = True) -> Model:
    """Train on the given catchments only.

    Fitted to 1988-1997 flow. The weights kept are those with the best median KGE over
    1975-1980, checked every 50 steps, on the training catchments with flow then.
    """
    x = attributes(root, train_ids)
    if not bedrock:
        x = x.drop(columns=geology.COLUMNS)
    middle = x.median()
    x = x.fillna(middle)
    std = x.std(ddof=0)
    model = Model([], middle, x.mean(), std.where(std > 0, 1.0), -np.inf, 0)
    z = _scaled(model, x)

    data, dates, weather, obs = cal.load(root, train_ids)
    span, warmup = cal.fit_window(dates)
    f32 = lambda a: jnp.asarray(a, jnp.float32)
    p, pet, t = (f32(a[span]) for a in weather)
    q = obs[span][warmup:]
    seen, q = jnp.asarray(~np.isnan(q)), f32(np.nan_to_num(q))

    has_val = np.array([cal.coverage(d, "validation") >= cal.MIN_COVERAGE for d in data.values()])
    early = np.asarray(dates <= PERIODS["validation"][1])
    val_start = int((dates < PERIODS["validation"][0]).sum())
    vp, vpet, vt = (f32(a[early][:, has_val]) for a in weather)
    vq = obs[early][val_start:, has_val]
    vseen, vq = jnp.asarray(~np.isnan(vq)), f32(np.nan_to_num(vq))

    @jax.jit
    def validation(weights):
        sim, _ = hbv.simulate(hbv.to_params(_network(weights, z[has_val])), vp, vpet, vt)
        return jnp.median(cal.batch_kge(vq, sim[val_start:], vseen))

    tx = optax.chain(optax.clip_by_global_norm(1.0),
                     optax.adamw(optax.cosine_decay_schedule(3e-3, steps, alpha=0.02), weight_decay=1e-2))

    @jax.jit
    def update(weights, state, idx):
        def loss(w):
            raw = _network(w, z[idx])
            return cal.flow_loss(raw, p[:, idx], pet[:, idx], t[:, idx], q[:, idx], seen[:, idx]).mean()
        grads = jax.grad(loss)(weights)
        change, state = tx.update(grads, state, weights)
        return optax.apply_updates(weights, change), state

    rng = np.random.default_rng(seed)
    sizes = (x.shape[1], *HIDDEN, len(hbv.PARAMS))
    weights = [(f32(rng.normal(0, 1 / np.sqrt(a), (a, b))), jnp.zeros(b, jnp.float32))
               for a, b in zip(sizes, sizes[1:])]
    state = tx.init(weights)
    for i in range(1, steps + 1):
        idx = rng.choice(len(train_ids), min(batch, len(train_ids)), replace=False)
        weights, state = update(weights, state, idx)
        if i % CHECK_EVERY == 0 or i == steps:
            kge = float(validation(weights))
            if kge > model.validation_kge:
                model.weights, model.validation_kge, model.steps = weights, kge, i
    if not model.weights:
        raise ValueError("training never gave a usable model")
    return model


def fit_members(train_ids: list[str], members: int, seed: int, root: Path, **kw) -> list[Model]:
    """Several networks to average, taking turns with and without the bedrock inputs.

    The two kinds fail in different places, so together they beat either kind alone.
    """
    return [fit(train_ids, seed + m // 2, root, bedrock=m % 2 == 0, **kw) for m in range(members)]


def nearest_donor(xy: pd.DataFrame, fold: dict[str, int], donors: list[str]) -> dict[str, str]:
    """For each gauge in `xy`, the closest donor gauge in a different fold."""
    pos = xy[["gauge_easting", "gauge_northing"]].astype(float)
    out = {}
    for g in xy.index:
        others = [d for d in donors if fold[d] != fold[g]]
        out[g] = ((pos.loc[others] - pos.loc[g]) ** 2).sum(axis=1).idxmin()
    return out


def simulate(root: Path, gauge_ids: list[str], params: dict) -> xr.Dataset:
    _, dates, weather, _ = cal.load(root, gauge_ids)
    flow, _ = jax.jit(hbv.simulate)({k: jnp.asarray(v, jnp.float32) for k, v in params.items()},
                                    *(jnp.asarray(a, jnp.float32) for a in weather))
    out = xr.Dataset({"q_sim": (("gauge_id", "date"), np.asarray(flow).T)},
                     {"gauge_id": gauge_ids, "date": dates.values})
    out.q_sim.attrs["units"] = "mm/day"
    return out


def simulate_members(root: Path, gauge_ids: list[str], models: list[Model]) -> xr.Dataset:
    """Mean flow of several trained networks."""
    x = attributes(root, gauge_ids)
    sims = [simulate(root, gauge_ids, predict(m, x)) for m in models]
    return xr.concat(sims, "member").mean("member", keep_attrs=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("local", type=Path, help="hbv_local_parameters.csv")
    ap.add_argument("out", type=Path)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--members", type=int, default=4, help="networks trained and averaged")
    ap.add_argument("--groups", choices=["folds", "regions"], default="folds")
    ap.add_argument("--only", help="all, nearest or a group number: run one piece, so that "
                                   "pieces can run side by side")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    ids = cal.trainable(args.root)
    fold = {"folds": folds, "regions": regions}[args.groups](camels.gauge_ids(args.root))
    pieces = ["all", "nearest", *map(str, sorted(set(fold.values())))]
    if args.only and args.only not in pieces:
        ap.error(f"--only must be one of {', '.join(pieces)}")

    def save(name, split, sims):
        sims.attrs = {"model": name, "split": split, "git_commit": cal.git_commit(),
                      "version": __version__}
        sims.to_netcdf(args.out / f"{name}_{split}.nc")
        cal.score(sims, args.root).to_csv(args.out / f"{name}_{split}_scores.csv", float_format="%.4f")

    for piece in [args.only] if args.only else pieces:
        if piece == "nearest":
            local = pd.read_csv(args.local, dtype={"gauge_id": str}).set_index("gauge_id")
            donor = nearest_donor(camels.load_attributes(args.root).loc[ids], fold, ids)
            table = local.loc[[donor[g] for g in ids]]
            params = {k: table[k].to_numpy() for k in hbv.PARAMS}
            save("hbv_nearest", args.groups, simulate(args.root, ids, params))
            continue
        inside = ids if piece == "all" else [g for g in ids if fold[g] != int(piece)]
        scored = ids if piece == "all" else [g for g in ids if fold[g] == int(piece)]
        models = fit_members(inside, args.members, args.seed, args.root)
        for m in models:
            print(f"{piece}: validation KGE {m.validation_kge:.3f} at step {m.steps}", flush=True)
        name, split = ("hbv_regional", "all") if piece == "all" else ("hbv_ungauged", f"{args.groups}{piece}")
        save(name, split, simulate_members(args.root, scored, models))


if __name__ == "__main__":
    main()
