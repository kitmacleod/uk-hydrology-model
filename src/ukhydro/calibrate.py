"""Calibrate a model separately for each catchment.

    python -m ukhydro.calibrate DATA_ROOT OUT_DIR --model hbv

writes hbv_local_parameters.csv, hbv_local_scores.csv and hbv_local.nc to OUT_DIR.
`--model topmodel` does the same for TOPMODEL, and needs the table from `ukhydro.terrain`.
"""
import argparse
import subprocess
from functools import partial
from pathlib import Path

import jax
import jax.numpy as jnp
import numpy as np
import optax
import pandas as pd
import xarray as xr

from ukhydro import __version__, camels, hbv, metrics, terrain, topmodel
from ukhydro.protocol import PERIODS, select

INPUTS = ["precipitation_cehgear", "pet_chess", "temperature_chess"]
FLOW = "discharge_spec"
MIN_COVERAGE = 0.8  # share of days with observed flow needed to use a period
FIT_START = "1981-01-01"  # seven years for the stores to settle before training begins
LAST_DAY = PERIODS["test"][1]
SCORES = {name: getattr(metrics, name) for name in (
    "nse", "kge", "pbias", "peak_error", "low_flow_bias", "kge_r", "kge_alpha", "kge_beta",
    "log_nse", "fdc_high", "fdc_mid", "fdc_low", "bfi_error", "peak_timing")}

# Each model, and what it needs to know about the catchments besides their weather.
MODELS = {"hbv": (hbv, lambda root, gauge_ids: ()),
          "topmodel": (topmodel, lambda root, gauge_ids: (terrain.shares(root, gauge_ids),))}


def batch_kge(obs, sim, seen):
    """KGE (2009) over the time axis, for days where `seen` is true."""
    n = seen.sum(0)
    mean = lambda x: jnp.where(seen, x, 0).sum(0) / n
    mo, ms = mean(obs), mean(sim)
    so = jnp.sqrt(mean((obs - mo) ** 2) + 1e-12)
    ss = jnp.sqrt(mean((sim - ms) ** 2) + 1e-12)
    r = mean((obs - mo) * (sim - ms)) / (so * ss)
    return 1 - jnp.sqrt((r - 1) ** 2 + (ss / so - 1) ** 2 + (ms / mo - 1) ** 2 + 1e-12)


def flow_loss(raw, p, pet, t, obs, seen, model=hbv, fixed=()):
    """Average of 1 - KGE on flow and on the square root of flow, per catchment and start."""
    sim, _ = model.simulate(model.to_params(raw), p, pet, t, *fixed)
    sim = sim[-obs.shape[0]:]
    root = jnp.sqrt(sim + 1e-6)
    return 1 - (batch_kge(obs, sim, seen) + batch_kge(jnp.sqrt(obs), root, seen)) / 2


@partial(jax.jit, static_argnames=("steps", "model"))
def _optimise(raw, p, pet, t, obs, seen, steps, model, fixed):
    tx = optax.adam(optax.cosine_decay_schedule(0.1, steps, alpha=0.05))

    def update(carry, _):
        raw, state = carry
        # Starts do not interact, so one gradient of the sum serves them all.
        grads = jax.grad(lambda x: flow_loss(x, p, pet, t, obs, seen, model, fixed).sum())(raw)
        change, state = tx.update(grads, state)
        return (optax.apply_updates(raw, change), state), None

    (raw, _), _ = jax.lax.scan(update, (raw, tx.init(raw)), None, length=steps)
    return raw, flow_loss(raw, p, pet, t, obs, seen, model, fixed)


def fit(p, pet, t, obs, warmup: int, seed: int, starts: int = 16, steps: int = 300, model=hbv,
        fixed=()):
    """Fit arrays shaped (day, catchment). Returns parameters and loss, shaped (catchment, start).

    The first `warmup` days are simulated but not scored. Missing flow is ignored.
    `fixed` holds what the model needs besides weather, with catchment as the last dimension.
    """
    p, pet, t, *fixed = (jnp.asarray(x, jnp.float32)[..., None] for x in (p, pet, t, *fixed))
    obs = np.asarray(obs)[warmup:, :, None]
    seen = jnp.asarray(~np.isnan(obs))
    obs = jnp.asarray(np.nan_to_num(obs), jnp.float32)
    rng = np.random.default_rng(seed)
    u = rng.uniform(0.1, 0.9, (len(model.PARAMS), p.shape[1], starts))
    raw = {k: jnp.asarray(np.log(x / (1 - x)), jnp.float32) for k, x in zip(model.PARAMS, u)}
    raw, loss = _optimise(raw, p, pet, t, obs, seen, steps, model, tuple(fixed))
    return model.to_params(raw), loss


def coverage(df: pd.DataFrame, period: str) -> float:
    return float(select(df, period)[FLOW].notna().mean())


def load(root: Path, gauge_ids: list[str]):
    """Tables by gauge, dates, [rain, evaporation, temperature] and flow as (day, catchment).

    Nothing after the test period is ever read into a calibration.
    """
    data = {g: camels.load_daily(root, g).loc[:LAST_DAY] for g in gauge_ids}
    for g, df in data.items():
        if df[INPUTS].isna().any(axis=None):
            raise ValueError(f"gauge {g}: weather inputs have gaps")
    stack = lambda col: np.stack([data[g][col].to_numpy() for g in gauge_ids], 1)
    return data, data[gauge_ids[0]].index, [stack(c) for c in INPUTS], stack(FLOW)


def fit_window(dates: pd.DatetimeIndex) -> tuple[np.ndarray, int]:
    """Days to simulate when fitting, and how many of them are run-in."""
    span = np.asarray((dates >= FIT_START) & (dates <= PERIODS["train"][1]))
    return span, int((dates[span] < PERIODS["train"][0]).sum())


def at_limit(params: dict, model=hbv) -> list[str]:
    """Names of parameters within 1% of the end of their range."""
    out = []
    for name, (lo, hi) in model.PARAMS.items():
        x = params[name]
        if name in model.LOG_SCALED:
            lo, hi, x = np.log(lo), np.log(hi), np.log(x)
        if not 0.01 < (x - lo) / (hi - lo) < 0.99:
            out.append(name)
    return out


def calibrate(gauge_ids: list[str], seed: int, root: Path, starts: int = 16,
              steps: int = 300, model: str = "hbv") -> tuple[pd.DataFrame, xr.Dataset]:
    """Best parameters for each catchment, and its simulation from October 1970 to 2008.

    The start with the best validation KGE is kept. Where validation flow covers less than
    80% of days the training loss decides instead, and `chosen_on` says so.
    """
    model, describe = MODELS[model]
    fixed = describe(root, gauge_ids)
    data, dates, weather, obs = load(root, gauge_ids)
    for g, df in data.items():
        if coverage(df, "train") < MIN_COVERAGE:
            raise ValueError(f"gauge {g}: too little flow in the training period")
    span, warmup = fit_window(dates)
    params, loss = fit(*(x[span] for x in weather), obs[span], warmup, seed, starts, steps,
                       model, fixed)

    known = [jnp.asarray(x, jnp.float32)[..., None] for x in (*weather, *fixed)]
    sims = np.asarray(jax.jit(lambda q: model.simulate(q, *known)[0])(params))
    loss = np.asarray(loss)
    rows, kept = [], []
    for i, g in enumerate(gauge_ids):
        if coverage(data[g], "validation") >= MIN_COVERAGE:
            chosen_on = "validation"
            flow = select(data[g], "validation")[FLOW]
            score = [metrics.kge(flow, pd.Series(sims[:, i, j], dates)) for j in range(starts)]
        else:
            chosen_on, score = "train", -loss[i]
        score = np.where(np.isfinite(score), score, -np.inf)
        if score.max() == -np.inf:
            raise ValueError(f"gauge {g}: every start failed")
        j = int(np.argmax(score))
        best = {k: float(v[i, j]) for k, v in params.items()}
        limits = at_limit(best, model)
        rows.append({"gauge_id": g} | best | {"chosen_on": chosen_on, "at_limit": " ".join(limits)})
        kept.append(sims[:, i, j])
    out = xr.Dataset({"q_sim": (("gauge_id", "date"), np.stack(kept))},
                     {"gauge_id": gauge_ids, "date": dates.values})
    out.q_sim.attrs["units"] = "mm/day"
    return pd.DataFrame(rows).set_index("gauge_id"), out


def score(sims: xr.Dataset, root: Path, periods=("train", "validation", "test")) -> pd.DataFrame:
    """Every score for every catchment; NaN where flow covers less than 80% of the period."""
    rows = []
    for g in sims.gauge_id.values:
        df = camels.load_daily(root, g)
        sim = sims.q_sim.sel(gauge_id=g).to_series()
        for period in periods:
            enough = coverage(df, period) >= MIN_COVERAGE
            obs = select(df, period)[FLOW]
            rows.append({"gauge_id": g, "period": period} | {
                k: f(obs, sim) if enough else np.nan for k, f in SCORES.items()})
    return pd.DataFrame(rows).set_index(["gauge_id", "period"])


def git_commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def trainable(root: Path) -> list[str]:
    """Catchments with enough training flow to be fitted."""
    return [g for g in camels.gauge_ids(root)
            if coverage(camels.load_daily(root, g), "train") >= MIN_COVERAGE]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--model", choices=MODELS, default="hbv")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--batch", type=int, default=40, help="catchments fitted together")
    ap.add_argument("--part", default="0/1", help="i/n: fit only every n-th batch, from the i-th")
    args = ap.parse_args()
    i, n = map(int, args.part.split("/"))
    ids = trainable(args.root)
    batches = [ids[k:k + args.batch] for k in range(0, len(ids), args.batch)]
    name = f"{args.model}_local"
    done = []
    for k in range(i, len(batches), n):
        done.append(calibrate(batches[k], args.seed + k, args.root, model=args.model))
        print(f"batch {k + 1} of {len(batches)} done", flush=True)
    table = pd.concat([t for t, _ in done])
    sims = xr.concat([s for _, s in done], "gauge_id")
    sims.attrs = {"model": name, "split": "local", "git_commit": git_commit(),
                  "version": __version__}
    args.out.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.out / f"{name}_parameters.csv", float_format="%.6g")
    sims.to_netcdf(args.out / f"{name}.nc")
    score(sims, args.root).to_csv(args.out / f"{name}_scores.csv", float_format="%.4f")


if __name__ == "__main__":
    main()
