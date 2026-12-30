"""Which parameters can the flow record identify? GLUE after Beven and Binley (1992).

    python -m ukhydro.glue DATA_ROOT OUT_DIR --model topmodel --part 0/4

Runs many parameter sets, drawn evenly across their ranges, for the near-natural catchments of
the UK Benchmark Network. A set is kept as behavioural if its score on the training years is
within `MARGIN` of the best one found for that catchment. The margin is a judgement, as every
GLUE threshold is, so results are also given for half and twice as much.

Writes, for each catchment, how far the kept values of each parameter differ from the values
tried, and how much of the observed flow of 1975-1980 falls inside the 5-95% limits.
"""
import argparse
from functools import partial
from pathlib import Path

import jax
import jax.numpy as jnp
import numpy as np
import pandas as pd

from ukhydro import calibrate as cal
from ukhydro import camels
from ukhydro.protocol import PERIODS

MARGIN = 0.1
KEEP = 300  # behavioural sets used for the limits, at most


def sample(model, n: int, seed: int) -> dict[str, np.ndarray]:
    """Parameter sets spread evenly over each range, on a log scale where calibration uses one."""
    rng = np.random.default_rng(seed)
    out = {}
    for name, (lo, hi) in model.PARAMS.items():
        u = (rng.permutation(n) + rng.random(n)) / n  # one value in each of n equal steps
        out[name] = lo * (hi / lo) ** u if name in model.LOG_SCALED else lo + (hi - lo) * u
        out[name] = np.clip(out[name], lo, hi)
    return out


def position(model, name: str, x):
    """Where a value lies in its range, from 0 to 1."""
    lo, hi = model.PARAMS[name]
    if name in model.LOG_SCALED:
        lo, hi, x = np.log(lo), np.log(hi), np.log(x)
    return (x - lo) / (hi - lo)


def distance(u: np.ndarray, good: np.ndarray) -> float:
    """Largest gap between the distributions of kept and of all values: 0 if they match."""
    kept = np.sort(u[good])
    n = len(kept)
    return float(max((np.arange(1, n + 1) / n - kept).max(), (kept - np.arange(n) / n).max()))


def limits(flows: np.ndarray, weights: np.ndarray, levels=(0.05, 0.95)) -> tuple[np.ndarray, ...]:
    """Weighted quantiles on each day, for flows shaped (day, set)."""
    order = np.argsort(flows, axis=1)
    ranked = np.take_along_axis(flows, order, 1)
    total = np.cumsum(weights[order], 1) / weights.sum()
    return tuple(np.take_along_axis(ranked, (total >= q).argmax(1)[:, None], 1)[:, 0] for q in levels)


@partial(jax.jit, static_argnames="model")
def _score(params, weather, fixed, obs, seen, model):
    sim = model.simulate(params, *weather, *fixed)[0][-obs.shape[0]:]
    root = jnp.sqrt(sim + 1e-6)
    return (cal.batch_kge(obs, sim, seen) + cal.batch_kge(jnp.sqrt(obs), root, seen)) / 2


@partial(jax.jit, static_argnames="model")
def _flow(params, weather, fixed, model):
    return model.simulate(params, *weather, *fixed)[0]


def study(root: Path, name: str, gauge_ids: list[str], n: int, seed: int, batch: int = 250) -> pd.DataFrame:
    model, describe = cal.MODELS[name]
    data, dates, weather, obs = cal.load(root, gauge_ids)
    fixed = describe(root, gauge_ids)
    span, warmup = cal.fit_window(dates)
    wide = lambda x: jnp.asarray(x, jnp.float32)[..., None]
    target = obs[span][warmup:]
    train = [wide(x[span]) for x in weather], [wide(x) for x in fixed]
    seen, target = jnp.asarray(~np.isnan(target))[..., None], wide(np.nan_to_num(target))
    sets = sample(model, n, seed)
    pick = lambda i: {k: jnp.asarray(np.broadcast_to(v[i], (len(gauge_ids), len(v[i]))), jnp.float32)
                      for k, v in sets.items()}
    scores = np.concatenate([np.asarray(_score(pick(np.arange(i, i + batch)), *train, target, seen, model))
                             for i in range(0, n, batch)], 1)
    scores = np.where(np.isfinite(scores), scores, -np.inf)

    rows = []
    a, b = (np.searchsorted(dates, np.datetime64(d)) for d in PERIODS["validation"])
    for j, g in enumerate(gauge_ids):
        best = scores[j].max()
        row = {"gauge_id": g, "model": name, "best": best}
        for label, margin in (("half", MARGIN / 2), ("", MARGIN), ("twice", 2 * MARGIN)):
            good = scores[j] >= best - margin
            tail = f"_{label}" if label else ""
            row[f"kept{tail}"] = int(good.sum())
            for k, v in sets.items():
                row[f"d_{k}{tail}"] = distance(position(model, k, v), good)
        good = np.flatnonzero(scores[j] >= best - MARGIN)
        for k, v in sets.items():
            row[f"lo_{k}"], row[f"hi_{k}"] = np.quantile(v[good], [0.05, 0.95])
        if cal.coverage(data[g], "validation") >= cal.MIN_COVERAGE:
            some = good[np.argsort(-scores[j][good])] if len(good) <= KEEP else np.random.default_rng(seed).choice(good, KEEP, replace=False)
            # Always KEEP columns, so that one compiled version serves every catchment.
            chosen = np.resize(some, KEEP)
            weights = np.where(np.arange(KEEP) < len(some), scores[j][chosen] - (best - MARGIN) + 1e-9, 0)
            params = {k: jnp.asarray(v[chosen][None], jnp.float32) for k, v in sets.items()}
            flows = np.asarray(_flow(params, [wide(x[:, [j]]) for x in weather], [wide(x[:, [j]]) for x in fixed], model))[a:b + 1, 0]
            o = obs[a:b + 1, j]
            low, high = limits(flows, weights)
            ok = ~np.isnan(o)
            row |= {"inside": float(((o >= low) & (o <= high))[ok].mean()), "above": float((o > high)[ok].mean()),
                    "below": float((o < low)[ok].mean()), "width": float((high - low)[ok].mean() / o[ok].mean())}
        rows.append(row)
    return pd.DataFrame(rows).set_index("gauge_id")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--model", choices=cal.MODELS, required=True)
    ap.add_argument("--sets", type=int, default=50000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--part", default="0/1", help="i/n: only every n-th catchment, from the i-th")
    args = ap.parse_args()
    i, n = map(int, args.part.split("/"))
    natural = camels.load_attributes(args.root).benchmark_catch == "Y"
    ids = [g for g in cal.trainable(args.root) if natural[g]][i::n]
    args.out.mkdir(parents=True, exist_ok=True)
    done = [study(args.root, args.model, ids[k:k + 10], args.sets, args.seed) for k in range(0, len(ids), 10)]
    pd.concat(done).to_csv(args.out / f"glue_{args.model}_{i}.csv", float_format="%.4g")


if __name__ == "__main__":
    main()
