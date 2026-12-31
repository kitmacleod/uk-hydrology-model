"""Write the data files that the website in `site/` reads.

    python -m ukhydro.website DATA_ROOT RESULTS_DIR OUT_DIR

Re-runs HBV and TOPMODEL with the stored parameters, checks that they reproduce the stored
scores, then writes `catchments.json` and packed daily series for the test period to OUT_DIR.
TOPMODEL needs the table made by `ukhydro.terrain` in DATA_ROOT.

Live flows are not written here: the site reads the file made by `ukhydro.live` as it is.
"""
import argparse
import base64
import json
from pathlib import Path

import jax
import jax.numpy as jnp
import numpy as np
import pandas as pd
import xarray as xr

from ukhydro import __version__
from ukhydro import calibrate as cal
from ukhydro import camels, ensemble
from ukhydro.protocol import PERIODS, select

PERIOD = "test"
# HBV shares a file with the observations. TOPMODEL has its own, read only when it is chosen.
SERIES = {"flows": ["observed", "hbv", "rain"], "flows-topmodel": ["topmodel"]}
MEMBERS = ["hbv", "topmodel"]
MEAN = "mean"  # of the members
PER_SHARD = 10  # catchments in one file

# Values are stored as whole numbers on a log scale, about 0.3% apart.
LOWEST, HIGHEST, STEPS = 0.001, 1000.0, 4095
RATIO = np.log(HIGHEST / LOWEST) / (STEPS - 1)
MISSING = 65535

SCORES = list(cal.SCORES)
TOLERANCE = 0.02  # largest NSE or KGE difference allowed between stored and re-run scores


def encode(x) -> np.ndarray:
    """mm/day to little-endian codes: 0 is below 0.001, 65535 is missing."""
    x = np.asarray(x, float)
    if np.nanmax(x, initial=0) > HIGHEST:
        raise ValueError(f"value above {HIGHEST} mm/day")
    code = 1 + np.rint(np.log(np.clip(x, LOWEST, None) / LOWEST) / RATIO)
    code = np.where(x < LOWEST, 0, code)
    return np.where(np.isnan(x), MISSING, code).astype("<u2")


def _number(x, digits: int):
    return None if pd.isna(x) else round(float(x), digits)


def catchment_records(attrs: pd.DataFrame, scores: dict[str, pd.DataFrame],
                      params: dict[str, pd.DataFrame]) -> list[dict]:
    """One record per catchment. Those that were not modelled have no scores or flow file."""
    out = []
    modelled = {g: i for i, g in enumerate(params["hbv"].index)}
    for g, a in attrs.sort_index().iterrows():
        row = {"id": g, "name": a["gauge_name"], "lat": _number(a["gauge_lat"], 4),
               "lon": _number(a["gauge_lon"], 4), "area": _number(a["area"], 1),
               "elev": _number(a["elev_mean"], 0), "rain": _number(a["p_mean"] * 365.25, 0),
               "bfi": _number(a["baseflow_index_ceh"], 2), "urban": _number(a["urban_perc_2022"], 0),
               "reservoirs": _number(a["num_reservoir"], 0),
               "natural": a["benchmark_catch"] == "Y"}
        if g in modelled:
            row["shard"] = modelled[g] // PER_SHARD
            row["scores"] = {m: {p: [_number(table.loc[(g, p), s], 3) for s in SCORES]
                                 for p in ("train", "validation", "test")}
                             for m, table in scores.items()}
            row["params"] = {m: {k: float(f"{table.loc[g, k]:.4g}") for k in cal.MODELS[m][0].PARAMS}
                             for m, table in params.items()}
            row["at_limit"] = {m: [] if pd.isna(table.loc[g, "at_limit"]) else table.loc[g, "at_limit"].split()
                               for m, table in params.items()}
        out.append(row)
    return out


def simulate(root: Path, name: str, params: pd.DataFrame) -> xr.Dataset:
    """Run one model for the catchments in a table of parameters."""
    model, describe = cal.MODELS[name]
    ids = list(params.index)
    _, dates, weather, _ = cal.load(root, ids)
    known = [jnp.asarray(x, jnp.float32) for x in (*weather, *describe(root, ids))]
    values = {k: jnp.asarray(params[k].to_numpy(), jnp.float32) for k in model.PARAMS}
    flow = np.asarray(jax.jit(lambda q: model.simulate(q, *known)[0])(values))
    return xr.Dataset({"q_sim": (("gauge_id", "date"), flow.T)}, {"gauge_id": ids, "date": dates.values})


def check_scores(stored: pd.DataFrame, again: pd.DataFrame) -> None:
    """Stop if the stored parameters no longer give the stored scores."""
    gap = (stored[["nse", "kge"]] - again[["nse", "kge"]].reindex(stored.index)).abs()
    if (stored[["nse", "kge"]].isna() != again[["nse", "kge"]].reindex(stored.index).isna()).any(axis=None):
        raise ValueError("stored and re-run scores cover different catchments")
    worst = gap.max(axis=None)
    print(f"largest NSE or KGE difference from the stored scores: {worst:.4f}")
    if worst > TOLERANCE:
        raise ValueError(f"re-run scores differ by up to {worst:.3f}: {gap.max(axis=1).idxmax()}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("results", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()

    text = {"gauge_id": str}
    read = lambda name: pd.read_csv(args.results / f"{name}.csv", dtype=text)
    params = {m: read(f"{m}_local_parameters").set_index("gauge_id").sort_index() for m in MEMBERS}
    ids = list(params["hbv"].index)
    if list(params["topmodel"].index) != ids:
        raise ValueError("the models cover different catchments")
    sims = {m: simulate(args.root, m, params[m]) for m in MEMBERS}
    sims[MEAN] = ensemble.mean([sims[m] for m in MEMBERS])
    scores = {}
    for m, name in {"hbv": "hbv_local", "topmodel": "topmodel_local", MEAN: "hbv_topmodel_mean"}.items():
        scores[m] = read(f"{name}_scores").set_index(["gauge_id", "period"]).sort_index()
        print(m, end=": ")
        check_scores(scores[m], cal.score(sims[m], args.root).sort_index())

    start, end = PERIODS[PERIOD]
    series = {m: sims[m].q_sim.sel(date=slice(start, end)).to_pandas() for m in MEMBERS}
    for folder, names in SERIES.items():
        flows = args.out / folder
        flows.mkdir(parents=True, exist_ok=True)
        for old in flows.glob("*.json"):
            old.unlink()
        for shard, first in enumerate(range(0, len(ids), PER_SHARD)):
            packed = {}
            for g in ids[first:first + PER_SHARD]:
                df = select(camels.load_daily(args.root, g), PERIOD)
                known = {"observed": df[cal.FLOW], "rain": df[cal.INPUTS[0]]}
                codes = np.concatenate([encode(known[n] if n in known else series[n].loc[g]) for n in names])
                packed[g] = base64.b64encode(codes.tobytes()).decode()
            # Text, not binary: web hosts compress JSON on the way to the browser.
            (flows / f"{shard}.json").write_text(json.dumps(packed, indent=0))

    records = catchment_records(camels.load_attributes(args.root), scores, params)
    for r in records:
        if "shard" in r:  # what the map compares live flow with
            r["usual"] = float(f"{series['hbv'].loc[r['id']].mean():.3g}")
    meta = {"version": __version__, "start": start, "days": len(pd.date_range(start, end)), "series": SERIES,
            "lowest": LOWEST, "ratio": float(RATIO), "missing": MISSING, "scores": SCORES,
            "periods": {p: PERIODS[p] for p in ("train", "validation", "test")},
            "ranges": {m: cal.MODELS[m][0].PARAMS for m in MEMBERS}, "catchments": records}
    (args.out / "catchments.json").write_text(json.dumps(meta, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
